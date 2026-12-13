#!/usr/bin/env python3
"""Tests of headkinect.py without a Kinect: a round head painted into a depth map with what the face model would report
for it, and a pretend tilt motor. Needs numpy, opencv and mediapipe (BeamDeck's head tracking environment)."""
import math
import os
import sys
import threading
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import headkinect as k
import headtrack as h

F = 525.0
bad = 0


def ok(cond, name):
    global bad
    bad += not cond
    print("ok  " if cond else "FAIL", name)


def scene(centre, yaw, hole=False):
    a = math.radians(yaw)
    rot = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
    depth = np.full((480, 640), 2000, np.uint16)
    vv, uu = np.mgrid[0:480, 0:640]
    rays = np.stack([(uu - 320) / F, -(vv - 240) / F, -np.ones_like(uu, float)], -1)
    b, q = rays @ centre, (rays ** 2).sum(-1)
    disc = b * b - q * (centre @ centre - 100.0)
    if not hole:
        depth[disc > 0] = ((b - np.sqrt(np.maximum(disc, 0))) / q * 10)[disc > 0].astype(np.uint16)
    else:
        depth[disc > 0] = 0
    front = centre + rot[:, 2] * 10
    x, y = front[0] / -front[2], front[1] / -front[2]
    assumed = np.array([x * F / k.MODEL_FOCAL, y * F / k.MODEL_FOCAL, -1.0])
    m = np.eye(4)
    m[:3, :3] = k.turn_between(np.array([x, y, -1.0]), assumed) @ rot
    m[:3, 3] = assumed * (-front[2] * k.MODEL_FOCAL / F) * 1.1          # a face a tenth smaller than the model's
    return m, [(x * F / 640 + 0.5, -y * F / 480 + 0.5)] * 478, depth


for x, y, z, yaw in ((0, 0, -80, 0), (0, 0, -80, 25), (15, 0, -80, 0), (15, 5, -80, -20), (-20, -5, -95, 30), (0, 0, -65, 0)):
    got = h.pose_from_matrix(k.HeadDepth(F).face(*scene(np.array([x, y, z], float), yaw), 1.0).tolist())
    err = max(abs(-got["yaw"] - yaw), abs(-got["x"] - x), abs(got["y"] - y), abs(got["z"] - z))
    ok(err < 0.3, f"a head at {x}, {y}, {z} turned {yaw} is measured there ({err:.2f} off)")

head, still = k.HeadDepth(F), np.array([0, 0, -75.0])
for i in range(60):
    head.face(*scene(still, 0), i / 30)
ok(abs(head.face(*scene(still, 0, hole=True), 2)[2, 3] + 75) < 1, "a hole in the depth keeps the learned distance")
head.face(*scene(still, 0), 2)
for i in range(30):
    held = head.hold(scene(np.array([i * 0.2, 0, -75.0]), 70)[2], 2 + i / 30)
ok(held is not None and 4 < held[0, 3] < 6.5, "turned away: the view is held and the place still follows")
ok(head.hold(np.full((480, 640), 2000, np.uint16), 3) is None, "an empty seat is not held")
ok(head.hold(scene(still, 70)[2], 20) is None, "the hold ends")
up = np.eye(4)
up[:3, 3] = 0, 0, -80
ok(np.allclose(k.level(up, 20)[:3, 3], (0, 27.36, -75.18), atol=0.1), "a sensor tilted up sees a higher head straight ahead")


class Motor:
    def __init__(self, at):
        self.at = self.goal = at
        self.t, self.log = time.time(), []

    def run(self):
        now = time.time()
        step = (now - self.t) * 60
        self.t = now
        self.at += max(-step, min(step, self.goal - self.at))

    def status(self):
        self.run()
        moving = abs(self.goal - self.at) > 0.2
        return (None if moving else self.at), moving

    def tilt(self, degrees):
        self.run()
        self.goal = degrees
        self.log.append(round(degrees))


def sit(start, face, secs, later=None):
    motor = Motor(start)
    aim, t = k.Aim(motor), time.monotonic()
    while time.monotonic() - t < secs:
        now = time.monotonic()
        at = later[1] if later and now - t > later[0] else face
        if not aim.moving:
            below = None if at is None else motor.at - at
            aim.step(below if below is not None and abs(below) < 21 else None, now)
        time.sleep(0.02)
    return motor.log, aim.centred


cases = {"a face already in the middle: no move": ((12.5, 10, 4), ([], True)),
         "a face out of the picture is looked for, then centred": ((27, -12, 9), ([0, -12], True)),
         "nobody there: looks around once and goes back": ((12.5, None, 16), ([0, -20, 12], False)),
         "a small change later does not move it": ((0, 0, 9, (3, 9)), ([], True)),
         "a face near the edge later is centred again": ((0, 0, 20, (2, 18)), ([18], True))}
results = {}
threads = [threading.Thread(target=lambda n=n, a=a: results.__setitem__(n, sit(*a))) for n, (a, _) in cases.items()]
[t.start() for t in threads]
[t.join() for t in threads]
for n, (_, want) in cases.items():
    ok(results[n] == want, n + ("" if results[n] == want else f" {results[n]}"))
sys.exit(bool(bad))
