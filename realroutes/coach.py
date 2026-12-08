"""Coach: an intercity bus service on BeamNG.Earth, like the express coaches between Toronto, Kingston and Ottawa.
A line is a handful of stops tens to hundreds of kilometres apart. The coach waits at each stop for its scheduled
departure (a few minutes, a longer rest stop on the long lines): booked passengers are waiting, more walk up while
the coach stands there, the odd one comes running at the last moment, and at a rest stop everyone gets off to stretch
their legs and has to be back on board before the coach leaves. Leave early and people are left behind.

There is no baked road shape between towns, so the coach works stop to stop: BeamNG.Earth's planner routes each
leg (gpsTo), its answer gives the leg's road end and the expected driving time, and the coach is at a stop once it
stands within ARRIVE_M of either.

States: boarding/at_stop (standing at a stop) -> to_stop (driving the next leg) -> ... -> done
"""
import json, math, random, time

ARRIVE_M = 75            # at the stop: this close to it (or to where the planned route reaches it)
DEPART_M = 110           # left the stop: this far away
STOPPED_MS = 1.0
ROAD = 1.22              # road distance / straight line between the corridor towns
KMH = 86                 # average leg speed for the timetable (highway, plus the town streets at each end)
TOWN_S = 240             # extra seconds per leg for getting in and out of town
BOARD_S, BAGS_S, ALIGHT_S = 3.5, 2.5, 2.5     # seconds per passenger at the door (ticket scan; bags into the bay)
CAPACITY = 56
JOLT, THROW = 4.2, 7.5   # m/s² felt by passengers (a coach is driven more gently than a city bus)
STOP_LENGTH = {"short": 0.35, "normal": 1.0, "long": 1.6}
LATE_RUNNER = 0.06       # chance a booked passenger turns up after the departure time
TICKET_BASE, TICKET_PER_KM, TICKET_MIN = 4.0, 0.105, 9.0
DRIVER_SHARE = 0.35       # the driver's pay: a share of each ticket (the rest is the coach company's)
NOW = time.monotonic

# Stops: (name, lat, lon, minutes standing there, kind). kind: terminal (start / end), stop, rest (everyone gets off).
# The points are close to each town's coach stop; BeamNG.Earth's planner snaps them to the nearest road.
S = {
    "tor":   ("Toronto Union Station Bus Terminal", 43.6446, -79.3792, 6, "terminal"),
    "stc":   ("Scarborough Town Centre", 43.7757, -79.2579, 3, "stop"),
    "osh":   ("Oshawa Station", 43.8709, -78.8842, 3, "stop"),
    "cob":   ("Cobourg Station", 43.9615, -78.1666, 3, "stop"),
    "bel":   ("Belleville Station", 44.1813, -77.3758, 10, "rest"),
    "kgn":   ("Kingston Bus Terminal", 44.2559, -76.5161, 15, "rest"),
    "kgnT":  ("Kingston Bus Terminal", 44.2559, -76.5161, 6, "terminal"),
    "gan":   ("Gananoque, King Street", 44.3305, -76.1617, 3, "stop"),
    "bro":   ("Brockville Station", 44.5977, -75.6981, 4, "stop"),
    "kem":   ("Kemptville Park & Ride", 45.0090, -75.6436, 3, "stop"),
    "pre":   ("Prescott, King Street", 44.7096, -75.5175, 3, "stop"),
    "ottS":  ("Ottawa Train Station", 45.4166, -75.6517, 4, "stop"),
    "ott":   ("Ottawa Rideau Centre", 45.4257, -75.6917, 6, "terminal"),
    "kan":   ("Kanata, Eagleson Park & Ride", 45.3044, -75.8860, 3, "stop"),
}
LINES = [
    {"id": "X1", "name": "401 Express", "color": "c2185b", "stops": ["tor", "stc", "kgn", "ottS", "ott"],
     "about": "Toronto to Ottawa on the 401 and 416, one 15-minute rest stop in Kingston"},
    {"id": "L2", "name": "Lakeshore", "color": "6a1b9a", "stops": ["tor", "stc", "osh", "cob", "bel", "kgnT"],
     "about": "Toronto to Kingston, every town along the lake, a 10-minute break in Belleville"},
    {"id": "S3", "name": "St. Lawrence", "color": "00796b", "stops": ["kgnT", "gan", "bro", "kem", "ottS", "ott"],
     "about": "Kingston to Ottawa by the river towns, then up the 416"},
    {"id": "B5", "name": "Brockville Link", "color": "1565c0", "stops": ["ott", "ottS", "kem", "pre", "bro"],
     "about": "Ottawa to Brockville: down the 416, through Prescott, then the 401 west"},
    {"id": "C4", "name": "Capital Shuttle", "color": "ef6c00", "stops": ["ott", "ottS", "kan"],
     "about": "A short one across Ottawa: about half an hour"},
]
FIRST_DEP, LAST_DEP, EVERY = 6 * 3600, 22 * 3600, 2 * 3600


def dist_m(a, b):
    la = math.radians((a[0] + b[0]) / 2)
    return math.hypot((a[0] - b[0]) * 110574, (a[1] - b[1]) * 111320 * math.cos(la))


def bearing(a, b):
    y = (b[1] - a[1]) * math.cos(math.radians(a[0]))
    return (math.degrees(math.atan2(y, b[0] - a[0])) + 360) % 360


def hhmm(sec):
    sec = int(sec) % 86400
    return f"{sec // 3600:02d}:{sec // 60 % 60:02d}"


# where each stop really is on the road (the stop list's points are approximate, some inside a station building):
# learned from BeamNG.Earth's planner, which ends a route on the road nearest the stop. By stop name; saved in SPOTS_FILE.
SPOTS, SPOTS_FILE = {}, None
GOTO_WAIT_S = 15           # how long a teleport waits for the planner to find the first stop's road
SPOT_MAX_M = 450            # a route ending further than this from the stop is a different road, not the stop's


def load_spots(path):
    global SPOTS_FILE
    SPOTS_FILE = path
    try:
        with open(path) as f:
            SPOTS.update({k: tuple(v) for k, v in json.load(f).items()})
    except (OSError, ValueError):
        pass


def learn_spot(name, pt):
    if SPOTS.get(name) and dist_m(SPOTS[name], pt) < 5:
        return
    SPOTS[name] = (round(pt[0], 6), round(pt[1], 6))
    if SPOTS_FILE:
        try:
            with open(SPOTS_FILE, "w") as f:
                json.dump(SPOTS, f, indent=1)
        except OSError:
            pass


def stops_of(line, rev):
    keys = list(reversed(line["stops"])) if rev else list(line["stops"])
    out = []
    for n, k in enumerate(keys):
        name, lat, lon, mins, kind = S[k]
        if n in (0, len(keys) - 1):
            kind = "terminal"
        lat, lon = SPOTS.get(name, (lat, lon))
        out.append({"name": name, "lat": lat, "lon": lon, "mins": mins, "kind": kind})
    return out


def timetable(stops, dep0, mult=1.0):
    """Scheduled arrival / departure (seconds of the day) at each stop. The first stop's 'arrival' is when boarding
    opens; the last stop has no departure."""
    arr, dep, t = [], [], dep0
    for k, st in enumerate(stops):
        stand = round(st["mins"] * 60 * mult)
        if k == 0:
            arr.append(dep0 - stand); dep.append(dep0)
            continue
        a, b = stops[k - 1], st
        t += dist_m((a["lat"], a["lon"]), (b["lat"], b["lon"])) * ROAD / (KMH / 3.6) + TOWN_S
        arr.append(round(t))
        t += 0 if k == len(stops) - 1 else stand
        dep.append(round(t))
    return arr, dep


def catalogue(mult=1.0):
    """The lines for the console: both directions, distance, time, and today's departures."""
    out = []
    for ln in LINES:
        dirs = []
        for rev in (False, True):
            st = stops_of(ln, rev)
            arr, _ = timetable(st, 0, mult)
            km = sum(dist_m((st[k]["lat"], st[k]["lon"]), (st[k + 1]["lat"], st[k + 1]["lon"]))
                     for k in range(len(st) - 1)) * ROAD / 1000
            dirs.append({"rev": rev, "headsign": st[-1]["name"], "from": st[0]["name"], "km": round(km),
                         "minutes": round(arr[-1] / 60), "stops": [{"name": s["name"], "kind": s["kind"],
                                                                    "mins": round(s["mins"] * mult, 1)} for s in st],
                         "departures": [hhmm(d) for d in range(FIRST_DEP, LAST_DEP + 1, EVERY)]})
        out.append({"id": ln["id"], "name": ln["name"], "color": ln["color"], "about": ln["about"], "dirs": dirs})
    return out


class Coach:
    def __init__(self, line_id, rev, dep="now", stop_length="normal", seed=None):
        self.line = next(ln for ln in LINES if ln["id"] == line_id)
        self.rev = bool(rev)
        self.mult = STOP_LENGTH.get(stop_length, 1.0)
        self.stops = stops_of(self.line, self.rev)
        self.n = len(self.stops)
        self.headsign = self.stops[-1]["name"]
        lt = time.localtime()
        nowsec = lt.tm_hour * 3600 + lt.tm_min * 60 + lt.tm_sec
        if dep == "now" or dep is None:
            # the coach's own clock: boarding is open now, it leaves once the first stop's time is up
            self.dep0 = nowsec + round(self.stops[0]["mins"] * 60 * self.mult)
        else:
            h, m = (int(x) for x in str(dep).split(":"))
            self.dep0 = h * 3600 + m * 60
        self.sched_arr, self.sched_dep = timetable(self.stops, self.dep0, self.mult)
        # the coach's own clock: it starts at the scheduled boarding time, whatever the time of day
        self.clock0 = self.sched_arr[0]
        self.t0 = NOW()
        self.paused_s, self._paused_at = 0.0, 0.0
        self.rng = random.Random(seed if seed is not None else f"{line_id}{rev}{self.dep0}{time.time()}")
        self.leg_km = [0.0] + [dist_m((self.stops[k - 1]["lat"], self.stops[k - 1]["lon"]),
                                      (self.stops[k]["lat"], self.stops[k]["lon"])) * ROAD / 1000 for k in range(1, self.n)]
        # who is booked from each stop, and when each turns up (seconds relative to the scheduled departure)
        self.waiting = []
        for i in range(self.n):
            self.waiting.append([] if i == self.n - 1 else self._booked(i))
        self.onboard = []           # [{dest, bags, fare}]
        self.on_break = []          # rest stop: passengers off the coach, each with when they are back
        self.i = 0                  # the stop the coach is at, or driving to
        self.state = "to_stop"      # to_stop | at_stop | done (it starts by pulling up at the first stop)
        self.at = {"since": 0, "boarded": 0, "alighted": 0, "work": 0.0}
        self.spot = None            # where the planned route reaches the next stop
        self.leg_eta = None         # the planner's driving time for this leg (s), and when it was asked
        self.await_route = True
        self.results = []
        self.carried, self.left_behind, self.stranded, self.missed = 0, 0, 0, 0
        self.fares, self.fare_n, self.held, self.pay = 0.0, 0, 0, 0.0
        self.comfort, self.jolts, self.throws, self._jolt_at = 100.0, 0, 0, 0.0
        self.speeding_s = 0.0
        self.events, self.finished, self.recorded = [], None, False
        self.announce = lambda text, kind="pa", who=None: None
        self.earn = None
        self.speed, self.doors, self.pos = 0.0, False, None
        self._said = set()
        self.note("ok", f"{self.line['id']} {self.line['name']} to {self.headsign}: boarding at {self.stops[0]['name']}")

    # ---- passengers ----
    def _booked(self, i):
        st = self.stops[i]
        busy = 2.6 if i == 0 else 1.4 if st["kind"] == "rest" else 1.0
        hour = (self.sched_dep[i] // 3600) % 24
        rush = 1.4 if hour in (7, 8, 16, 17, 18) else 0.6 if hour >= 21 or hour < 6 else 1.0
        k = max(0, round(self.rng.gauss(7 * busy * rush, 3)))
        stand = max(60, self.sched_dep[i] - self.sched_arr[i])
        out = []
        for _ in range(k):
            later = list(range(i + 1, self.n))
            w = [1.0 + (2.5 if self.stops[j]["kind"] == "terminal" else 1.2 if self.stops[j]["kind"] == "rest" else 0.6)
                 for j in later]
            dest = self.rng.choices(later, weights=w)[0]
            r = self.rng.random()
            if r < LATE_RUNNER:
                when = self.rng.uniform(15, 100)                  # comes running after the departure time
            elif r < 0.35:
                when = -self.rng.uniform(0, stand * 0.6)          # walks up while the coach stands there
            else:
                when = -stand - self.rng.uniform(0, 600)          # already waiting when it pulls in
            km = sum(self.leg_km[i + 1:dest + 1])
            fare = round(max(TICKET_MIN, TICKET_BASE + TICKET_PER_KM * km)) - 0.01
            out.append({"dest": dest, "when": when, "bags": self.rng.random() < 0.7, "fare": fare})
        return sorted(out, key=lambda p: p["when"])

    # ---- time ----
    def clock(self):
        t = NOW()
        paused = self.paused_s + (t - self._paused_at if self._paused_at else 0.0)
        return self.clock0 + (t - self.t0) - paused

    def note(self, kind, text):
        self.events.append({"t": round(time.time(), 1), "kind": kind, "text": text})
        self.events = self.events[-30:]

    def _say(self, key, text, kind="pa"):
        if key not in self._said:
            self._said.add(key)
            self.announce(text, kind)

    # ---- game commands ----
    def line_cmd(self):
        return {"cmd": "line", "routeID": self.line["id"], "direction": self.headsign, "routeColor": "#" + self.line["color"],
                "tasklist": [[f"rr_{k}", s["name"]] for k, s in enumerate(self.stops)]}

    def gps_cmd(self):
        if self.state == "done":
            return {"cmd": "gpsClear"}
        nxt = self.stops[min(self.i + (1 if self.state == "at_stop" else 0), self.n - 1)]
        return {"cmd": "gpsTo", "lat": nxt["lat"], "lon": nxt["lon"], "name": nxt["name"]}

    def markers_cmd(self):
        k = min(self.i + (1 if self.state == "at_stop" else 0), self.n - 1)
        s = self.stops[k]
        return {"cmd": "markers", "stops": [{"lat": s["lat"], "lon": s["lon"], "name": s["name"], "code": self.line["id"],
                                             "next": True}]}

    def goto_cmd(self):
        a, b = self.stops[0], self.stops[1]
        return {"cmd": "goto", "lat": a["lat"], "lon": a["lon"], "heading": bearing((a["lat"], a["lon"]), (b["lat"], b["lon"])),
                "name": a["name"], "bus": getattr(self, "bus", True)}

    def start_cmds(self, go=True):
        """The trip's first commands. Teleporting to a stop whose road spot is not known yet waits for the planner's
        route to it (its end is on the road; the stop's listed point can be inside the station building)."""
        rest = [self.line_cmd(), self.gps_cmd(), self.markers_cmd()]
        if not go:
            return rest
        if self.stops[0]["name"] in SPOTS:
            return [self.goto_cmd()] + rest
        self._goto_wait = NOW() + GOTO_WAIT_S
        self.await_route = True
        return rest

    def on_route(self, route):
        """BeamNG.Earth planned the current leg: where it reaches the stop, and how long it should take."""
        if not self.await_route or not route.get("points"):
            return
        pts = route["points"]
        k = min(self.i + (1 if self.state == "at_stop" else 0), self.n - 1)
        tgt = (self.stops[k]["lat"], self.stops[k]["lon"])
        end = (pts[-1][0], pts[-1][1])
        if dist_m(end, tgt) < 1500:            # the route for this leg, not something older
            self.spot = end
            if dist_m(end, tgt) < SPOT_MAX_M:  # the stop's own road: the stop (and its pin) goes there
                learn_spot(self.stops[k]["name"], end)
                if dist_m(end, tgt) > 8:
                    self.stops[k]["lat"], self.stops[k]["lon"] = end
                    self._resend_marker = True
            if getattr(self, "_goto_wait", 0) and k == 0:
                self._goto_wait = 0
                self._goto_now = True
                self.await_route = True          # the route from the new place, for the leg's timing
            if route.get("dur"):
                self.leg_eta = (route["dur"] * 1.1, self.clock(), k)
            self.await_route = False

    # ---- the driving loop (10 Hz) ----
    def update(self, m):
        if self.state == "done":
            return []
        if m.get("paused"):
            if not self._paused_at:
                self._paused_at = NOW()
            return []
        if self._paused_at:
            self.paused_s += NOW() - self._paused_at
            self._paused_at = 0.0
        cmds = []
        if getattr(self, "_resend_marker", False):
            self._resend_marker = False
            cmds.append(self.markers_cmd())
        if getattr(self, "_goto_wait", 0) and NOW() > self._goto_wait:   # no route came: the listed point after all
            self._goto_wait, self._goto_now = 0, True
        if getattr(self, "_goto_now", False):
            self._goto_now = False
            cmds += [self.goto_cmd(), self.gps_cmd()]
        me = (m["lat"], m["lon"])
        self.pos = me
        self.speed = speed = m.get("speed", 0) or 0
        self.doors = bool(m.get("doors"))
        doors_ok = self.doors or not m.get("bus")        # a coach without door controls boards when it stands still
        now = self.clock()
        # comfort and speeding: only with people aboard
        g = math.hypot(m.get("gx", 0) or 0, m.get("gy", 0) or 0)
        if self.onboard and g > JOLT and NOW() - self._jolt_at > 2.0:
            self._jolt_at = NOW()
            if g > THROW:
                self.throws += 1; self.comfort -= 6
                self.note("bad", f"Passengers thrown about ({g / 9.81:.1f} g)")
            else:
                self.jolts += 1; self.comfort -= 1.5
                self.note("warn", f"Rough ride ({g / 9.81:.1f} g)")
            self.comfort = max(0.0, self.comfort)
        lim = m.get("limit")
        if self.onboard and lim and speed > lim + 20 / 3.6:
            self.speeding_s += 0.1
            if int(self.speeding_s * 10) % 300 == 0:
                self.comfort = max(0.0, self.comfort - 2)
                self.note("warn", "Speeding with passengers aboard")

        if self.state == "at_stop":
            i, a = self.i, self.at
            st = self.stops[i]
            # left once well away from the stop and from where the coach stood (creeping up to the bay is fine)
            away = all(dist_m(me, p) > DEPART_M for p in ((st["lat"], st["lon"]), self.spot_at, a.get("pos")) if p)
            if away:
                cmds += self._depart(now)
                return cmds
            if speed < STOPPED_MS and doors_ok:
                prev = a["work"]
                a["work"] += 0.1
                # off first: those for this stop, and at a rest stop everyone else for a break
                off = [p for p in self.onboard if p["dest"] == i]
                if off:
                    need = ALIGHT_S + (BAGS_S * 0.6 if off[0]["bags"] else 0)
                    if a["work"] - a.get("last", 0) >= need:
                        a["last"] = a["work"]
                        self.onboard.remove(off[0]); a["alighted"] += 1; self.carried += 1
                    return cmds
                if st["kind"] == "rest" and not a.get("break_out") and self.onboard:
                    a["break_out"] = True
                    stand = self.sched_dep[i] - now
                    for p in self.onboard:
                        r = self.rng.random()
                        back = self.sched_dep[i] + (self.rng.uniform(10, 90) if r < 0.05 else -self.rng.uniform(30, max(60, stand * 0.8)))
                        self.on_break.append(p | {"back": back})
                    self.onboard = []
                    self.note("ok", f"Rest stop: {len(self.on_break)} passengers off for a break until {hhmm(self.sched_dep[i])}")
                    self.announce(f"This is a rest stop. We leave at {self._spoken(self.sched_dep[i])}. "
                                  "Please be back on board by then.", "stop")
                # back from the break
                back = [p for p in self.on_break if now >= p["back"]]
                for p in back:
                    self.on_break.remove(p)
                    self.onboard.append({k: v for k, v in p.items() if k != "back"})
                # boarding: the next passenger who is here
                here = [p for p in self.waiting[i] if now - self.sched_dep[i] >= p["when"]]
                if here and len(self.onboard) < CAPACITY:
                    p = here[0]
                    need = BOARD_S + (BAGS_S if p["bags"] else 0)
                    if a["work"] - a.get("last", 0) >= need:
                        a["last"] = a["work"]
                        self.waiting[i].remove(p)
                        if p["when"] > 0:                 # turned up after the departure time: the driver waited
                            self.held += 1
                            self.note("ok", "Waited for a late passenger")
                        self.onboard.append({"dest": p["dest"], "bags": p["bags"], "fare": p["fare"]})
                        a["boarded"] += 1
                        self.fares += p["fare"]; self.fare_n += 1
                        self.pay += p["fare"] * DRIVER_SHARE
                        if self.earn:
                            self.earn("bus", round(p["fare"] * DRIVER_SHARE, 2), "Coach ticket (driver's share)")
                if i == self.n - 1 and not any(p["dest"] == i for p in self.onboard) and not self.on_break:
                    return cmds + self._finish()
            # reminders at the stop
            left = self.sched_dep[i] - now
            if i < self.n - 1 and 0 < left <= 60:
                self._say(f"1min{i}", f"The coach to {self.headsign} leaves in one minute.", "route")
            return cmds

        # driving to stop i
        i = self.i
        st = self.stops[i]
        d = dist_m(me, (st["lat"], st["lon"]))
        ds = dist_m(me, self.spot) if self.spot else 1e9
        if 600 < min(d, ds) < 2500:
            kind = st["kind"]
            extra = (f" This is a {st['mins'] * self.mult:.0f} minute rest stop." if kind == "rest" else
                     " This is the last stop." if i == self.n - 1 else "")
            self._say(f"near{i}", f"We are arriving at {st['name']}.{extra}", "stop")
        # a later stop reached first: the ones in between were missed
        for k in range(i + 1, self.n):
            sk = self.stops[k]
            if dist_m(me, (sk["lat"], sk["lon"])) < ARRIVE_M and speed < STOPPED_MS:
                for j in range(i, k):
                    self._miss(j)
                self.i = i = k
                st, d, ds = sk, 0, 0
                break
        if min(d, ds) < ARRIVE_M and speed < STOPPED_MS:
            late = now - self.sched_arr[i]
            self.results.append({"i": i, "arr": now, "late_arr": late})
            self.state = "at_stop"
            self.spot_at = self.spot
            self.at = {"since": now, "boarded": 0, "alighted": 0, "work": 0.0, "pos": me}
            lt = "on time" if abs(late) < 120 else (f"{round(late / 60)} min late" if late > 0 else f"{round(-late / 60)} min early")
            self.note("ok" if abs(late) < 300 else "warn", f"Arrived at {st['name']} ({lt})")
            cmds.append({"cmd": "atStop", "trigger": f"rr_{i}"})
            if i < self.n - 1:
                cmds.append({"cmd": "notify", "text": f"{st['name']}: departs {hhmm(self.sched_dep[i])}", "secs": 5})
            if i == 0:
                self.announce(f"Now boarding: the {self.line['id']} {self.line['name']} to {self.headsign}, "
                              f"leaving at {self._spoken(self.sched_dep[0])}.", "route")
        return cmds

    spot_at = None

    @staticmethod
    def _dur(mins):
        mins = max(1, mins)
        h, m = divmod(mins, 60)
        mm = f"{m} minute{'s' if m != 1 else ''}"
        return (f"{h} hour{'s' if h != 1 else ''}" + (f" {mm}" if m else "")) if h else mm

    def _spoken(self, sec):
        h, m = (int(sec) // 3600) % 24, (int(sec) // 60) % 60
        ap = "a.m." if h < 12 else "p.m."
        return f"{h % 12 or 12}:{m:02d} {ap}"[:-1] if m else f"{h % 12 or 12} {ap}"[:-1]

    def _miss(self, j):
        want_off = [p for p in self.onboard if p["dest"] == j]
        waiting = len(self.waiting[j])
        self.missed += 1
        self.left_behind += waiting
        for p in want_off:
            p["dest"] = j + 1                     # they get off at the next one
        self.waiting[j] = []
        self.results.append({"i": j, "skipped": True})
        self.note("bad", f"Missed {self.stops[j]['name']}" + (f": {waiting} left waiting" if waiting else ""))

    def _depart(self, now):
        i = self.i
        if i >= self.n - 1:                       # drove off from the last stop: the trip is over
            return self._finish()
        r = next((x for x in self.results if x["i"] == i and "arr" in x), None)
        early = self.sched_dep[i] - now
        if r is not None:
            r["dep"], r["late_dep"] = now, now - self.sched_dep[i]
        if self.waiting[i]:
            n = len(self.waiting[i])
            self.left_behind += n
            self.note("bad", f"Left {n} booked passenger{'s' if n > 1 else ''} behind at {self.stops[i]['name']}")
            self.waiting[i] = []
        if self.on_break:
            n = len(self.on_break)
            self.stranded += n
            self.note("bad", f"Drove off with {n} passenger{'s' if n > 1 else ''} still on their break!")
            self.on_break = []
        off = [p for p in self.onboard if p["dest"] == i]
        if off:
            for p in off:
                p["dest"] = i + 1
            self.note("bad", f"{len(off)} couldn't get off at {self.stops[i]['name']}")
        if early > 60:
            self.note("warn", f"Left {self.stops[i]['name']} {round(early / 60)} min early")
        self.state = "to_stop"
        self.i += 1
        self.spot, self.leg_eta, self.await_route = None, None, True
        nxt = self.stops[self.i]
        mins = round((self.sched_arr[self.i] - now) / 60)
        self.announce(f"This is the {self.line['id']} {self.line['name']} to {self.headsign}. "
                      f"Next stop: {nxt['name']}, in about {self._dur(mins)}.", "route")
        return [{"cmd": "departed", "trigger": f"rr_{i}"}, self.gps_cmd(), self.markers_cmd()]

    def _finish(self):
        self.state = "done"
        self.finished = self.summary()
        s = self.finished
        self.note("ok", f"Arrived at {self.headsign}: score {s['score']}")
        self.announce(f"We have arrived at {self.headsign}. Thank you for travelling with us.", "stop")
        return [{"cmd": "notify", "text": f"Trip done! Score {s['score']}", "secs": 6}, {"cmd": "markers", "stops": []},
                {"cmd": "gpsClear"}]

    def summary(self):
        arr = [r for r in self.results if "late_arr" in r and r["i"] > 0]
        deps = [r for r in self.results if "late_dep" in r]
        on_time = [r for r in arr if -180 <= r["late_arr"] <= 600]          # coaches: 3 early .. 10 late
        not_early = [r for r in deps if r["late_dep"] >= -30]
        pct = round(100 * len(on_time) / len(arr)) if arr else 100
        dpct = round(100 * len(not_early) / len(deps)) if deps else 100
        score = max(0, round(pct * 0.35 + dpct * 0.2 + self.comfort * 0.3 + 15
                             - 4 * self.missed - 2 * self.left_behind - 6 * self.stranded))
        return {"on_time_pct": pct, "departures_pct": dpct, "comfort": round(self.comfort), "jolts": self.jolts,
                "throws": self.throws, "missed": self.missed, "left_behind": self.left_behind, "stranded": self.stranded,
                "carried": self.carried, "fares": round(self.fares, 2), "tickets": self.fare_n, "pay": round(self.pay, 2), "score": min(100, score),
                "km": round(sum(self.leg_km)), "held": self.held}

    # ---- for the console ----
    def view(self):
        now = self.clock()
        i = self.i
        nxt = []
        for k in range(i, self.n):
            s = self.stops[k]
            nxt.append({"i": k, "name": s["name"], "kind": s["kind"], "lat": s["lat"], "lon": s["lon"], "arr": hhmm(self.sched_arr[k]),
                        "dep": hhmm(self.sched_dep[k]) if k < self.n - 1 else None,
                        "mins": round(s["mins"] * self.mult, 1), "booked": len(self.waiting[k]),
                        "off": sum(1 for p in self.onboard if p["dest"] == k)})
        dist = None
        if self.pos:
            tgt = self.stops[i]
            dist = round(dist_m(self.pos, (tgt["lat"], tgt["lon"])))
        eta = dev = None
        if self.state == "to_stop":
            if self.leg_eta and self.leg_eta[2] == i:
                total, asked, _ = self.leg_eta
                # the planner's time for the leg, scaled by how much of the straight distance is left
                left = max(0.0, total - (now - asked))
                if dist is not None:
                    left = min(left * 1.5, max(left * 0.5, total * dist / max(1.0, self.leg_km[i] * 1000 / ROAD)))
                eta = now + left
            elif dist is not None:
                eta = now + dist * ROAD / (KMH / 3.6) + 60
            dev = round(eta - self.sched_arr[i]) if eta else None
        at = None
        if self.state == "at_stop":
            here = [p for p in self.waiting[i] if now - self.sched_dep[i] >= p["when"]]
            coming = len(self.waiting[i]) - len(here)
            off = sum(1 for p in self.onboard if p["dest"] == i)
            left_s = round(self.sched_dep[i] - now) if i < self.n - 1 else None
            ready = not here and not off and not self.on_break and (left_s is None or left_s <= 0)
            at = {"name": self.stops[i]["name"], "kind": self.stops[i]["kind"], "dep": hhmm(self.sched_dep[i]),
                  "left_s": left_s, "boarded": self.at["boarded"], "alighted": self.at["alighted"], "here": len(here),
                  "coming": coming, "off": off, "on_break": len(self.on_break), "ready": ready,
                  "late_runner": bool(coming and left_s is not None and left_s <= 0)}
        return {"line": self.line["id"], "name": self.line["name"], "color": self.line["color"], "headsign": self.headsign,
                "from": self.stops[0]["name"], "state": self.state, "clock": hhmm(now), "index": i, "total": self.n,
                "next": nxt, "dist": dist, "eta": hhmm(eta) if eta else None, "deviation": dev, "at": at,
                "onboard": len(self.onboard), "capacity": CAPACITY, "fares": round(self.fares, 2), "tickets": self.fare_n,
                "pay": round(self.pay, 2), "on_break": len(self.on_break),
                "comfort": round(self.comfort), "speed": round(self.speed * 3.6), "doors": self.doors,
                "km_total": round(sum(self.leg_km)), "km_left": round(sum(self.leg_km[i + 1:]) + (dist or 0) * ROAD / 1000)
                if self.state == "to_stop" else round(sum(self.leg_km[i + 1:])),
                "events": self.events[-8:], "summary": self.finished, "dep0": hhmm(self.dep0)}
