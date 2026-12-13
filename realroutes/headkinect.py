"""The Xbox 360 Kinect as the head tracker's camera: what its depth sensor adds to the face model.

The face model guesses the head's place from the size of the face and assumes a lens the Kinect does not have. Here the
place is measured: the depth at the bridge of the nose gives the distance, and the point followed is the middle of the
head behind it, so turning the head on the spot does not count as leaning. The rotation is corrected for the real lens,
which otherwise reads a lean as a small turn. When the face is turned too far to be found, the depth still shows the
head: the view is held and the place keeps updating, instead of snapping back to the centre. In a dark room the picture
comes from the infrared camera. The motor tilts the sensor until the face is in the middle of the picture; poses are
given in the room's directions, so its angle does not show in the view.

The driver is tacet_kinect.py (libfreenect), looked for beside this file and in ~/.local/share/tacet-hands. Without it
the Kinect is an ordinary webcam. Units and axes are those of headtrack.py: centimetres, y up, z towards the screen's viewer.
"""
import importlib.util
import math
import os
import sys
import threading
import time

import cv2
import numpy as np

NAME = "Xbox 360 Kinect"
KERNEL_NAMES = ("kinect", "gspca main driver")        # how the plain webcam driver calls it
MODEL_FOCAL = 240 / math.tan(math.radians(63 / 2))    # the lens the face model assumes, pixels at 480 rows
BRIDGE = (151, 9, 8, 168, 6, 197, 195, 5)             # landmarks down the middle of the face, forehead to nose
BEHIND = 10.0                                         # cm from the bridge of the nose to the middle of the head
DARK = 14                                             # mean brightness (0..255) under which infrared takes over
SLOW = 0.045                                          # seconds between colour pictures: in dim light the camera halves its rate
HOLD = 8.0                                            # seconds the view is held while only the depth sees the head


def driver():
    for folder in (os.path.dirname(os.path.abspath(__file__)), os.path.expanduser("~/.local/share/tacet-hands")):
        path = os.path.join(folder, "tacet_kinect.py")
        if os.path.exists(path) and os.path.exists(os.path.join(folder, "lib", "libfreenect.so.0")):
            spec = importlib.util.spec_from_file_location("tacet_kinect", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    return None


def available():
    if not sys.platform.startswith("linux"):
        return False
    try:
        d = driver()
        return bool(d) and d.present()
    except Exception:
        return False


def is_kinect(name):
    return any(k in str(name or "").lower() for k in KERNEL_NAMES)


def turn_between(a, b):
    """The smallest rotation that takes direction a to direction b."""
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    v, c = np.cross(a, b), float(a @ b)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k / (1 + c)


class HeadDepth:
    """Turns the face model's matrix and a depth map into a measured head pose."""

    def __init__(self, focal):
        self.focal = focal
        self.ratio = 1.0              # measured distance / distance guessed from the size of this face
        self.blob, self.offset = None, None
        self.matrix, self.centre, self.seen = None, None, None

    def space(self, u, v, z):
        """Pixel (from the picture's middle, y down) and distance in cm to a point."""
        return np.array([u * z / self.focal, -v * z / self.focal, -z])

    def bridge(self, depth, pts):
        h, w = depth.shape
        out = []
        for i in BRIDGE:
            x, y = int(pts[i][0] * w), int(pts[i][1] * h)
            patch = depth[max(0, y - 2):y + 3, max(0, x - 2):x + 3]
            patch = patch[patch > 0]
            if x >= 0 and y >= 0 and patch.size >= 8:
                out.append(self.space(pts[i][0] * w - w / 2, pts[i][1] * h - h / 2, float(np.median(patch)) / 10))
        return np.median(np.array(out), axis=0) if len(out) >= 4 else None

    def head_blob(self, depth, centre):
        """Middle of what the depth map shows within a head's size of a point, and how much there is of it."""
        h, w = depth.shape
        z = -centre[2]
        if z < 30:
            return None, 0
        for _ in range(2):                    # the window follows the head
            u, v, r = centre[0] * self.focal / z + w / 2, -centre[1] * self.focal / z + h / 2, 13 * self.focal / z
            x0, x1, y0, y1 = max(0, int(u - r)), min(w, int(u + r)), max(0, int(v - r)), min(h, int(v + r * 0.9))
            if x1 - x0 < 8 or y1 - y0 < 8:
                return None, 0
            cut = depth[y0:y1:2, x0:x1:2].astype(np.float32) / 10
            ys, xs = np.nonzero((cut > z - 22) & (cut < z + 6))
            if len(xs) < 60:
                return None, 0
            zs = cut[ys, xs]
            mid = self.space(float(xs.mean()) * 2 + x0 - w / 2, float(ys.mean()) * 2 + y0 - h / 2, float(np.median(zs)))
            centre = np.array([mid[0], mid[1], centre[2]])
        return mid, len(xs) * 4 * (z / self.focal) ** 2          # cm²

    def face(self, matrix, pts, depth, now):
        """The pose as a 4x4 matrix: rotation for the real lens, place of the middle of the head."""
        m = np.asarray(matrix, dtype=float)
        place, guess = m[:3, 3], -m[2, 3] * self.focal / MODEL_FOCAL
        rot = m[:3, :3] / np.linalg.norm(m[:3, 2])
        ray = np.array([place[0] / -place[2] * MODEL_FOCAL / self.focal, place[1] / -place[2] * MODEL_FOCAL / self.focal, -1.0])
        rot = turn_between(place, ray) @ rot
        front = self.bridge(depth, pts)
        if front is not None and 0.6 < -front[2] / guess < 1.6:
            self.ratio += 0.05 * (-front[2] / guess - self.ratio) if self.seen else -front[2] / guess - self.ratio
        else:                                 # too close for the sensor (under half a metre) or a hole in the depth
            h, w = depth.shape
            mid = np.mean([pts[i] for i in BRIDGE], axis=0)
            front = self.space(mid[0] * w - w / 2, mid[1] * h - h / 2, guess * self.ratio)
        centre = front - rot[:, 2] * BEHIND
        blob, size = self.head_blob(depth, centre)
        if blob is not None:
            self.offset = centre - blob if self.offset is None else self.offset + 0.2 * (centre - blob - self.offset)
            self.blob = size
        out = np.eye(4)
        out[:3, :3], out[:3, 3] = rot, centre
        self.matrix, self.centre, self.seen = out, centre, now
        return out

    def hold(self, depth, now):
        """The pose while the face cannot be found but the head is still there; None when it is gone."""
        if self.seen is None or self.blob is None or now - self.seen > HOLD:
            return None
        blob, size = self.head_blob(depth, self.centre)
        if blob is None or size < 0.45 * self.blob:
            return None
        centre = blob + self.offset
        if np.linalg.norm(centre - self.centre) > 12:         # a jump is something else passing by
            return None
        self.centre = self.centre + 0.4 * (centre - self.centre)
        out = self.matrix.copy()
        out[:3, 3] = self.centre
        return out

    def lost(self):
        self.seen, self.blob, self.offset = None, None, None


def level(matrix, tilt):
    """A pose seen by a camera tilted up by tilt degrees, in the directions of the room."""
    c, s = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    return np.array([[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0], [0, 0, 0, 1]]) @ matrix


class Aim:
    """Decides when the motor moves. Looks up and down for a face after a start, puts it in the middle once, and after
    that only moves when the face stays near the edge of the picture."""

    LOWEST, HIGHEST = -27, 27

    def __init__(self, motor):
        self.motor = motor                    # .status() -> (degrees, moving), .tilt(degrees)
        self.angle, self.moving, self.works = 0.0, False, True
        self.since, self.off, self.last = None, None, -99.0
        self.centred, self.plan, self.recentre = False, None, False
        try:
            self.angle = float(motor.status()[0] or 0)
        except OSError:
            self.works = False

    def search(self):
        """Starts again, as after a start."""
        self.centred, self.plan, self.since, self.off = False, None, None, None

    def _move(self, degrees, wait=True):
        self.moving = True
        self.since = self.off = None

        def work():
            try:
                self.motor.tilt(degrees)
                end = time.monotonic() + 6
                time.sleep(0.25)
                while time.monotonic() < end:
                    angle, moving = self.motor.status()
                    if not moving and angle is not None:
                        break
                    time.sleep(0.1)
                time.sleep(0.3)               # the head swings a little after it stops
                angle = self.motor.status()[0]
                self.angle = float(degrees if angle is None else angle)
            except OSError as e:
                print("kinect motor:", e, file=sys.stderr, flush=True)
                self.works = False
            self.last = time.monotonic()
            self.moving = False
        threading.Thread(target=work, daemon=True).start()

    def step(self, below, now):
        """below: degrees the face is under the middle of the picture, None without a face. True when it starts a move."""
        if self.moving or not self.works:
            return False
        if below is None:
            self.off = None
            if self.centred:
                return False
            self.since = self.since or now
            if now - self.since < 2.0:
                return False
            if self.plan is None:             # the places to look, the nearest first, then back to the start
                start = self.angle
                self.plan = [p for p in sorted((-20, 0, 20), key=lambda p: abs(p - start)) if abs(p - start) > 8] + [start]
            if not self.plan:
                return False
            self._move(self.plan.pop(0))
            return True
        self.since = None
        limit, patience, rest = (14, 3.0, 10.0) if self.centred else (4, 0.7, 0.0)
        if abs(below) < limit:
            self.off = None
            if not self.centred:
                self.centred = self.recentre = True
            return False
        self.off = self.off or now
        if now - self.off < patience or now - self.last < rest:
            return False
        target = max(self.LOWEST, min(self.HIGHEST, self.angle - below))
        self.off = None
        if abs(target - self.angle) < 3:      # as far as it goes
            if not self.centred:
                self.centred = self.recentre = True
            return False
        self._move(target)
        return True


class Motor:
    def __init__(self, drv):
        self.drv = drv

    def status(self):
        s = self.drv.tilt_status()
        return s["tilt"], s["moving"]

    def tilt(self, degrees):
        self.drv.tilt(degrees)


class KinectCapture:
    """Opens like cv2.VideoCapture (read, release); read() keeps the matching depth map in .depth."""

    def __init__(self, options=None):
        self.options = options or {}          # tilt: follow the face with the motor; light: auto, color or ir
        self.driver = driver()
        self.kinect, self.depth, self.head = None, None, None
        self.gain, self.dark_since, self.looked = None, None, time.monotonic()
        self.ok = bool(self.driver) and self._open("ir" if self.options.get("light") == "ir" else "color")
        self.aim = Aim(Motor(self.driver)) if self.ok else None

    def isOpened(self):
        return self.ok

    @property
    def infrared(self):
        return bool(self.kinect) and self.kinect.source == "ir"

    def _open(self, source):
        self.release()
        for _ in range(2):                    # the first start after plugging in can come up without frames
            try:
                self.kinect = self.driver.Kinect(source)
            except OSError as e:
                print("kinect:", e, file=sys.stderr, flush=True)
                self.kinect = None
                return False
            if self.kinect.read(4) is not None:
                self.head = HeadDepth(self.kinect.focal)
                self.looked, self.dark_since, self.before, self.pace = time.monotonic(), None, None, 1 / 30
                return True
            self.release()
        return False

    @property
    def moving(self):
        return bool(self.aim) and self.aim.moving

    def level(self, pose):
        return level(pose, self.aim.angle) if self.aim.works else pose

    def follow(self, below):
        """Lets the motor follow the face (degrees under the middle, or None); waits while the light is being judged."""
        if self.options.get("tilt", True) and not self.dark_since and self.aim.step(below, time.monotonic()):
            self.head.lost()

    def recheck(self):
        """With nobody in an infrared picture: looks at the colour picture again now and then, for a light switched on."""
        if self.infrared and not self.moving and self.options.get("light", "auto") == "auto" and time.monotonic() - self.looked > 60:
            self.ok = self._open("color")

    def _clean(self, ir):
        """The infrared picture is lit by the sensor's laser dots: these are blurred away and the contrast stretched."""
        g = cv2.GaussianBlur(cv2.medianBlur(ir[:, :, 0].copy(), 5), (0, 0), 1.2)
        top = max(float(np.percentile(g[::8, ::8], 99)), 12.0)
        self.gain = top if self.gain is None else self.gain + 0.1 * (top - self.gain)
        table = (np.clip(np.arange(256) / self.gain, 0, 1) ** 0.6 * 255).astype(np.uint8)
        return cv2.cvtColor(table[g], cv2.COLOR_GRAY2BGR)

    def read(self):
        light = self.options.get("light", "auto")
        if light in ("ir", "color") and self.kinect and self.kinect.source != light and not self._open(light):
            return False, None
        got = self.kinect.read() if self.kinect else None
        if got is None:
            return False, None
        picture, self.depth = got
        if self.infrared:
            return True, self._clean(picture)
        now = time.monotonic()
        if self.before is not None:
            self.pace += 0.1 * (min(now - self.before, 0.2) - self.pace)
        self.before = now
        if light == "color" or picture[::8, ::8].mean() >= DARK and self.pace < SLOW:
            self.dark_since = None
        elif self.dark_since is None:
            self.dark_since = now
        elif now - self.dark_since > 1.5 and not self._open("ir"):
            return False, None
        return True, cv2.cvtColor(picture, cv2.COLOR_RGB2BGR)

    def release(self):
        if self.kinect:
            self.kinect.close()
            self.kinect = None
