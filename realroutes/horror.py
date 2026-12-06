"""Horror mode for Real Routes: something follows the driver, and Rides turns into an evacuation.

The entity is simulated here, in the helper, in the same latitude / longitude (or game metres on a regular
map) as the rides. It is never on a road: it closes in on a straight line, slower than a car at speed, faster
than a parked one. The tablet draws it on the map once it is near, and Rides (rides.py) asks Horror how close
it is to give the evacuees something to be afraid of.

Levels (from the distance): 0 far, 1 near (icon on the map), 2 close, 3 critical, then caught.
"""
import math, random, time

CAUGHT_M = 22                      # closer than this: it has them
LEVELS = [(90, 3), (220, 2), (520, 1)]
SHOW_M = 520                       # the map icon appears from here
SPAWN_M = (850, 1100)              # where it first appears, and where it comes back after losing the car
LOST_M = 1700                      # farther than this: it gives up and starts again somewhere else
CREEP_MS = 5.5                     # m/s while the car stands still: waiting for a passenger is a risk
FOLLOW = 0.9                       # share of the car's speed it keeps when the car is moving
MIN_CHASE, MAX_CHASE = 6.0, 24.0   # m/s


# What Fairy whispers into the driver's headphones (BeamDeck plays them straight, not through the car)
FAIRY = {
    "on": ["I'm here. If it gets close, I'll tell you.", "Stay on the road. I'll keep watch.",
           "Something's out there tonight. Keep your lights on."],
    "level1": ["Don't look now, but something is behind you.", "I'm picking something up. Keep driving.",
               "It's following you. Not fast. Not yet."],
    "level2": ["It's closing in. Don't stop.", "It's close. Please don't stop.", "Faster. It's right there in the mirror."],
    "level3": ["Run. Please. Run!", "It's on you! Drive!", "No, no, no, keep going!"],
    "caught": ["...No.", "I couldn't warn you in time.", "It got them."],
    "saved": ["You did it. For now.", "They're safe. It's still out there, though.", "Good. Keep your eyes on the road."],
    "boarding": ["Hurry, they're waiting.", "Get them in. It's coming."],
}
FAIRY_GAP_S = 11                   # between her lines, except when it is right on top of the car


def _flat(a, b):
    """Metres east and north from a to b."""
    la = math.radians((a[0] + b[0]) / 2)
    return (b[1] - a[1]) * 111320 * math.cos(la), (b[0] - a[0]) * 110574


def _offset(p, east, north):
    la = math.radians(p[0])
    return (p[0] + north / 110574, p[1] + east / (111320 * max(0.2, math.cos(la))))


class Horror:
    def __init__(self, send, note=None):
        self.send = send
        self.note = note or (lambda kind, text: None)
        self.on = False
        self.pos = None                # (lat, lon)
        self.mode = "stalk"            # stalk | lurk | surge
        self.mode_until = 0.0
        self.level = 0
        self.dist = None
        self.bearing = None            # degrees from north, from the car to it
        self.t = None
        self.caught_at = 0.0
        self.pending_caught = False
        self.heat = 0.0                # grows with each evacuation: it gets bolder
        self._sent = (None, 0.0)
        self.events = []               # level changes since the last take(): (old, new)
        self.on_change = None          # called with (on, level) when either changes: BeamDeck's radio static follows it
        self._told = (False, 0)
        self._fairy_at = 0.0
        self._fairy_last = {}

    def _tell(self):
        now = (self.on, self.level if self.dist is not None else 0)
        if now != self._told:
            self._told = now
            if self.on_change:
                try:
                    self.on_change(*now)
                except Exception:
                    pass

    def set_on(self, on, pose=None):
        on = bool(on)
        if on == self.on:
            return
        self.on = on
        self.pos, self.level, self.dist, self.bearing, self.t = None, 0, None, None, None
        self.pending_caught = False
        self.events = []
        self.send([{"cmd": "horror", "on": on, "level": 0}])
        self._tell()
        self.note("warn" if on else "ok", "Horror mode on: something is out there" if on else "Horror mode off")

    def _spawn(self, pose, behind=True):
        me = (pose["lat"], pose["lon"])
        hd = math.radians(pose.get("heading") or 0)
        ang = hd + math.pi + random.uniform(-0.9, 0.9) if behind else random.uniform(0, 2 * math.pi)
        d = random.uniform(*SPAWN_M)
        self.pos = _offset(me, d * math.sin(ang), d * math.cos(ang))
        self.mode, self.mode_until = "stalk", time.time() + random.uniform(10, 25)

    def update(self, pose, now=None):
        """Move it one step toward the car. Called with every pose (10 a second)."""
        if not self.on:
            return
        now = now or time.time()
        me = (pose["lat"], pose["lon"])
        if self.pos is None:
            self._spawn(pose)
        dt = min(0.5, now - self.t) if self.t else 0.1
        self.t = now
        east, north = _flat(self.pos, me)
        dist = math.hypot(east, north)
        speed = pose.get("speed", 0)
        # its mood changes now and then: it hangs back, then lunges
        if now > self.mode_until:
            roll = random.random()
            if dist > 600 and roll < 0.35:
                self.mode, self.mode_until = "lurk", now + random.uniform(15, 35)
            elif dist > 160 and roll < 0.6:
                self.mode, self.mode_until = "surge", now + random.uniform(6, 11)
            else:
                self.mode, self.mode_until = "stalk", now + random.uniform(15, 30)
        if speed > 3:
            v = min(MAX_CHASE, max(MIN_CHASE, speed * FOLLOW))
        else:
            v = CREEP_MS
        v *= {"stalk": 1.0, "lurk": 0.25, "surge": 1.6}[self.mode] * (1 + 0.25 * min(self.heat, 4))
        step = min(v * dt, dist)
        if dist > 0.1:
            self.pos = _offset(self.pos, east / dist * step, north / dist * step)
        east, north = _flat(self.pos, me)
        self.dist = math.hypot(east, north)
        self.bearing = math.degrees(math.atan2(-east, -north)) % 360     # from the car to it
        if self.dist > LOST_M:
            self._spawn(pose, behind=random.random() < 0.6)
            self.dist, self.level = None, 0
            self._tell()
            return
        lvl = next((l for d, l in LEVELS if self.dist < d), 0)
        if lvl != self.level:
            self.events.append((self.level, lvl))
            self.level = lvl
        if self.dist < CAUGHT_M and now - self.caught_at > 8:
            self.caught_at, self.pending_caught = now, True
            self._spawn(pose, behind=False)          # it moves off after it has taken them
            self.dist, self.level = None, 0
        self._tell()
        # the game only needs to know about it about once a second
        if now - self._sent[1] > 1.0 or self._sent[0] != self.level:
            self._sent = (self.level, now)
            if self.dist is not None:
                self.send([{"cmd": "horror", "on": True, "level": self.level, "dist": round(self.dist),
                            "bearing": round(self.bearing or 0)}])

    def haunt(self, me, toward, d=None):
        """It turns up d metres from the car, on the side away from `toward` (the shelter): an evacuee is waiting."""
        d = d or random.uniform(300, 450)
        east, north = _flat(me, toward)
        away = math.atan2(-east, -north) + random.uniform(-0.6, 0.6)     # bearing from the car, pointing away
        self.pos = _offset(me, d * math.sin(away), d * math.cos(away))
        self.mode, self.mode_until = "stalk", time.time() + random.uniform(20, 35)
        self.t = None
        self.level, self.dist = 0, None
        self.events = []

    def fairy_line(self, key, force=False):
        """One of Fairy's lines for this moment, or None when she spoke a moment ago."""
        now = time.time()
        if not force and now - self._fairy_at < FAIRY_GAP_S:
            return None
        pool = FAIRY.get(key) or []
        if not pool:
            return None
        pick = [x for x in pool if x != self._fairy_last.get(key)] or pool
        line = random.choice(pick)
        self._fairy_last[key] = line
        self._fairy_at = now
        return line

    def take_events(self):
        ev, self.events = self.events, []
        return ev

    def take_caught(self):
        c, self.pending_caught = self.pending_caught, False
        return c

    def far_from(self, place, m):
        """Is a place at least m metres from the entity (true when it is not out yet)?"""
        if not self.on or self.pos is None:
            return True
        e, n = _flat(self.pos, (place["lat"], place["lon"]))
        return math.hypot(e, n) >= m

    def view(self):
        shown = self.on and self.pos is not None and self.dist is not None
        return {"on": self.on, "level": self.level if shown else 0, "dist": round(self.dist) if shown else None,
                "bearing": round(self.bearing) if shown and self.bearing is not None else None,
                "show": bool(shown and self.dist <= SHOW_M),
                "lat": self.pos[0] if shown and self.dist <= SHOW_M else None,
                "lon": self.pos[1] if shown and self.dist <= SHOW_M else None,
                "mode": self.mode if shown else None}
