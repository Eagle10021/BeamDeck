"""Horror mode for Real Routes: something follows the driver, and Rides turns into an evacuation.

The entity is simulated here, in the helper, in the same latitude / longitude (or game metres on a regular
map) as the rides. It is never on a road: it closes in on a straight line, slower than a car at speed, faster
than a parked one. The tablet draws it on the map once it is near, and Rides (rides.py) asks Horror how close
it is to give the evacuees something to be afraid of.

Levels (from the distance): 0 far, 1 near (icon on the map), 2 close, 3 critical, then caught.
"""
import heapq, json, math, os, random, time
from collections import deque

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
    "scared": ["It flinched. That bought you a moment.", "It's backing off. Not far, though.", "It doesn't like the noise. It won't stay away."],
}
REV_FRAC = 0.55                    # revving in neutral: this share of the engine's top rpm, pedal down
REV_HOLD_S = 0.6                   # held this long
HORN_HOLD_S = 0.15                 # the horn works at any time
SCARE_COOLDOWN_S = 12.0            # it is only a little afraid: noise buys a short pause, not safety
RETREAT_M = (12, 26)               # how far noise drives it back
RETREAT_MS = 9.0
FAIRY_GAP_S = 11                   # between her lines, except when it is right on top of the car
                   # between her lines, except when it is right on top of the car


class RoadNet:
    """The level's roads (the segments the game mod writes) as a graph: the entity walks along them, so it turns
    corners with the road instead of cutting across everything. Segments are [lat, lon, lat, lon, drivability]."""

    def __init__(self):
        self.file, self.mtime = None, 0
        self.nodes, self.adj, self.grid = [], [], {}

    def load(self, f):
        if not (f and os.path.exists(f)):
            return False
        mt = os.path.getmtime(f)
        if f == self.file and mt == self.mtime and self.nodes:
            return True
        try:
            segs = (json.load(open(f)) or {}).get("segs") or []
        except (OSError, ValueError):
            return False
        ids, nodes, adj = {}, [], []

        def nid(la, lo):
            k = (round(la, 6), round(lo, 6))
            i = ids.get(k)
            if i is None:
                i = ids[k] = len(nodes)
                nodes.append((la, lo))
                adj.append([])
            return i
        for sg in segs:
            if len(sg) < 4:
                continue
            a, b = nid(sg[0], sg[1]), nid(sg[2], sg[3])
            if a != b:
                d = math.hypot(*_flat(nodes[a], nodes[b]))
                adj[a].append((b, d))
                adj[b].append((a, d))
        self.file, self.mtime, self.nodes, self.adj = f, mt, nodes, adj
        self.grid = {}
        for i, (la, lo) in enumerate(nodes):
            self.grid.setdefault((int(la * 110574 // 150), int(lo * 111320 // 150)), []).append(i)
        return bool(nodes)

    def nearest(self, p, within=None):
        """(node, metres) closest to p, searching rings of grid cells outward."""
        cy, cx = int(p[0] * 110574 // 150), int(p[1] * 111320 // 150)
        best, bd = None, 1e18
        for r in range(0, 40):
            for gy in range(cy - r, cy + r + 1):
                for gx in range(cx - r, cx + r + 1):
                    if max(abs(gy - cy), abs(gx - cx)) != r:
                        continue
                    for i in self.grid.get((gy, gx), ()):
                        d = math.hypot(*_flat(p, self.nodes[i]))
                        if d < bd:
                            best, bd = i, d
            if best is not None and bd <= r * 150:
                break
            if within and r * 150 > within:
                break
        return (best, bd) if best is not None else (None, None)

    def ring(self, centre, lo, hi, tries=60):
        """A random node between lo and hi metres from centre (None if the roads don't reach that far)."""
        for _ in range(tries):
            i = random.randrange(len(self.nodes))
            d = math.hypot(*_flat(centre, self.nodes[i]))
            if lo <= d <= hi:
                return i
        return None

    def path(self, a, b, cap=6000):
        """Node ids from a to b by the shortest way (Dijkstra), or None."""
        if a == b:
            return [a]
        dist, prev, heap = {a: 0.0}, {}, [(0.0, a)]
        goal = self.nodes[b]
        while heap:
            d, u = heapq.heappop(heap)
            if u == b:
                out = [b]
                while out[-1] != a:
                    out.append(prev[out[-1]])
                return out[::-1]
            if d > dist.get(u, 1e18) or d > cap * 4:
                continue
            for v, w in self.adj[u]:
                nd = d + w
                if nd < dist.get(v, 1e18):
                    dist[v], prev[v] = nd, u
                    heapq.heappush(heap, (nd + 0.0, v))
        return None


PAUSED = [0.0]                     # seconds the game has spent paused: Rides' clock stands still for them


def gclock():
    """Time as the game sees it: the wall clock minus the time spent paused."""
    return time.time() - PAUSED[0]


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
        self.roads = None              # RoadNet on a regular map with roads; None: it walks straight (BeamNG.Earth)
        self.road_file = None          # where the helper can load the roads from
        self.path = []                 # node ids ahead of it along the roads
        self.prev = None               # the node it just left
        self.goal = None
        self.repath_at = 0.0
        self.trail = deque(maxlen=200) # where it has been, every few metres: a rev sends it back along this
        self.retreat_m = 0.0
        self.rev_since = None
        self.rev_ready_at = 0.0
        self.scared = False            # a rev just drove it back (rides.py has Fairy say so)
        self.rpm_peak = 0.0

    def _tell(self):
        now = (self.on, self.level if self.dist is not None else 0)
        if now != self._told:
            self._told = now
            if self.on_change:
                try:
                    self.on_change(*now)
                except Exception:
                    pass

    def _net(self):
        """The road graph when the level has one."""
        if self.road_file:
            if self.roads is None:
                self.roads = RoadNet()
            if self.roads.load(self.road_file):
                return self.roads
        return None

    def set_on(self, on, pose=None):
        on = bool(on)
        if on == self.on:
            return
        self.on = on
        self.pos, self.level, self.dist, self.bearing, self.t = None, 0, None, None, None
        self.path, self.prev, self.trail, self.retreat_m = [], None, deque(maxlen=200), 0.0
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
        self._to_road(me, d)
        self.mode, self.mode_until = "stalk", gclock() + random.uniform(10, 25)

    def _to_road(self, me, d):
        """Puts it on a road about d metres from the car (when the level has roads)."""
        net = self._net()
        self.path, self.prev, self.trail = [], None, deque(maxlen=200)
        if not net:
            return
        i = net.ring(me, d * 0.75, d * 1.3) if d > 0 else None
        if i is None:
            i, _ = net.nearest(self.pos)
        if i is not None:
            self.pos = net.nodes[i]
            self.prev = i
        self.repath_at = 0.0

    def update(self, pose, now=None):
        """Move it one step toward the car. Called with every pose (10 a second)."""
        if not self.on:
            return
        if pose.get("paused"):                   # the game is paused: it waits too
            self.t = None
            self._fairy_at = gclock()
            return
        now = now or gclock()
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
        self._rev(pose, me, now)
        if self.retreat_m > 0:
            self._retreat(me, dt)
        else:
            self._advance(me, v * dt, dist, now)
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

    def _rev(self, pose, me, now):
        """Noise makes it back off a little: the horn, or revving the engine while the car is in neutral (a manual
        car out of gear, an automatic in N). Revving in gear is just driving and does nothing."""
        rpm, mx, thr = pose.get("rpm") or 0, pose.get("mxr") or 0, pose.get("thr")
        self.rpm_peak = max(self.rpm_peak * 0.9995, rpm)
        top = mx if mx and mx > 1000 else max(self.rpm_peak, 4500)
        neutral = str(pose.get("gear")).strip().upper() in ("0", "0.0", "N")
        revving = neutral and rpm >= REV_FRAC * top and (thr is None or thr > 0.5)
        horn = bool(pose.get("hn"))
        noise = horn or revving
        if noise and self.level >= 1:
            self.rev_since = self.rev_since or now
            if now - self.rev_since >= (HORN_HOLD_S if horn else REV_HOLD_S) and now >= self.rev_ready_at:
                self.rev_ready_at = now + SCARE_COOLDOWN_S
                self.retreat_m = random.uniform(*RETREAT_M)
                self.mode, self.mode_until = "lurk", now + random.uniform(5, 9)
                self.scared = True
        else:
            self.rev_since = None

    def _retreat(self, me, dt):
        """Back along the way it came (the roads), or straight away from the car when it has no trail."""
        step = min(RETREAT_MS * dt, self.retreat_m)
        self.retreat_m -= step
        while step > 0 and self.trail:
            tx, ty = _flat(self.pos, self.trail[-1])
            d = math.hypot(tx, ty)
            if d <= step:
                self.pos = self.trail.pop()
                step -= d
                self.path = []
            else:
                self.pos = _offset(self.pos, tx / d * step, ty / d * step)
                step = 0
        if step > 0:
            e, n = _flat(self.pos, me)
            d = math.hypot(e, n) or 1
            self.pos = _offset(self.pos, -e / d * step, -n / d * step)
        self.repath_at = 0.0

    def _advance(self, me, step, dist, now):
        """One step toward the car: along the roads while there are any, then straight for the last stretch."""
        net = self._net()
        if net and dist > 45:
            if now >= self.repath_at or not self.path:
                self.repath_at = now + 2.5
                goal, gd = net.nearest(me, 400)
                if goal is not None and gd < 400:
                    start = self.path[0] if self.path else net.nearest(self.pos)[0]
                    path = net.path(start, goal) if start is not None else None
                    if path:
                        if self.prev is not None and len(path) > 1 and path[1] == self.prev and path[0] != self.prev:
                            path = path[1:]                  # the way on is back the way it came: turn round now
                        self.path = path
            while step > 0 and self.path:
                nx, ny = _flat(self.pos, net.nodes[self.path[0]])
                d = math.hypot(nx, ny)
                if d <= step:
                    self.pos = net.nodes[self.path[0]]
                    self.prev = self.path.pop(0)
                    step -= d
                else:
                    self.pos = _offset(self.pos, nx / d * step, ny / d * step)
                    step = 0
        else:
            east, north = _flat(self.pos, me)
            d = math.hypot(east, north)
            if d > 0.1:
                s = min(step, d)
                self.pos = _offset(self.pos, east / d * s, north / d * s)
        if not self.trail or math.hypot(*_flat(self.trail[-1], self.pos)) > 5:
            self.trail.append(self.pos)

    def _route(self, a, b):
        """The drive from a to b as points: along the roads when there are any, else a straight line."""
        net = self._net()
        if net:
            i, di = net.nearest(a, 600)
            j, dj = net.nearest(b, 600)
            if i is not None and j is not None:
                path = net.path(i, j)
                if path:
                    return [a] + [net.nodes[n] for n in path] + [b]
        return [a, b]

    @staticmethod
    def _gap(p, pts, skip=0.0):
        """Metres from p to the nearest point of a route, ignoring the first `skip` metres of it."""
        best, run = 1e9, 0.0
        for i, q in enumerate(pts):
            if i:
                run += math.hypot(*_flat(pts[i - 1], q))
            if run < skip:
                continue
            best = min(best, math.hypot(*_flat(p, q)))
            if i:                                      # and along the leg
                a = pts[i - 1]
                e, n = _flat(a, q)
                L = math.hypot(e, n)
                if L > 1:
                    pe, pn = _flat(a, p)
                    t = max(0.0, min(1.0, (pe * e + pn * n) / (L * L)))
                    best = min(best, math.hypot(pe - t * e, pn - t * n))
        return best

    def route_clear(self, a, b, clear=350):
        """Is the drive from a to b well away from where it is (it must not lead the driver toward it)?"""
        if not self.on or self.pos is None:
            return True
        pts = self._route(a, b)
        return self._gap(self.pos, pts, skip=0) >= clear

    def haunt(self, me, toward, d=None):
        """It turns up d metres from the car, on the side away from `toward` (the shelter): an evacuee is waiting.
        With roads it is put on a road that is nowhere near the way to the shelter, so the drive leads away from it."""
        net = self._net()
        if net:
            pts = self._route(me, toward)
            for _ in range(120):
                i = net.ring(me, 250, 450, tries=20)
                if i is not None and self._gap(net.nodes[i], pts, skip=120) >= 300:
                    self.pos = net.nodes[i]
                    self.prev, self.path, self.trail = i, [], deque(maxlen=200)
                    self.repath_at = 0.0
                    self.mode, self.mode_until = "stalk", gclock() + random.uniform(20, 35)
                    self.t = None
                    self.level, self.dist = 0, None
                    self.events = []
                    return
        d = d or random.uniform(300, 450)
        east, north = _flat(me, toward)
        away = math.atan2(-east, -north) + random.uniform(-0.6, 0.6)     # bearing from the car, pointing away
        self.pos = _offset(me, d * math.sin(away), d * math.cos(away))
        self._to_road(me, d)
        self.mode, self.mode_until = "stalk", gclock() + random.uniform(20, 35)
        self.t = None
        self.level, self.dist = 0, None
        self.events = []

    def fairy_line(self, key, force=False):
        """One of Fairy's lines for this moment, or None when she spoke a moment ago."""
        now = gclock()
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

    def take_scared(self):
        s, self.scared = self.scared, False
        return s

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
