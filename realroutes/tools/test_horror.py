#!/usr/bin/env python3
"""Offline checks for horror mode (horror.py + the evacuee rides in rides.py), on a fake clock.
Run: python3 realroutes/tools/test_horror.py"""
import math, os, random, sys, tempfile, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import horror, rides

clock = [1_000_000.0]
time.time = lambda: clock[0]

sent = []
failed = []


def check(name, ok, extra=""):
    print(("PASS " if ok else "FAIL ") + name + (f"  {extra}" if extra else ""))
    if not ok:
        failed.append(name)


def pose(lat, lon, speed, heading=0.0):
    return {"lat": lat, "lon": lon, "speed": speed, "heading": heading, "gx": 0, "gy": 0, "limit": None}


def metres(a, b):
    return rides.dist_m(a, b)


def make():
    d = tempfile.mkdtemp()
    r = rides.Rides(lambda cmds: sent.extend(cmds), d)
    r.horror = horror.Horror(lambda cmds: sent.extend(cmds), note=r.note)
    return r


def place(i, east, north, name=None):
    return {"id": f"p{i}", "name": name or f"Place {i}", "lat": north / 110574, "lon": east / 111320,
            "category": "park"}


random.seed(7)

# ---- the entity alone ----
r = make()
h = r.horror
h.set_on(True)
me = (0.0, 0.0)
h.update(pose(*me, 0.0))
check("spawns 850-1100 m away", h.pos is not None and 840 < metres(me, h.pos) < 1110, f"{metres(me, h.pos):.0f} m")
d0 = metres(me, h.pos)
for _ in range(600):                     # a parked car for a minute: it creeps in
    clock[0] += 0.1
    h.update(pose(*me, 0.0))
check("closes in on a parked car", (h.dist or 0) < d0 - 150, f"{d0:.0f} -> {h.dist and round(h.dist)}")
check("map icon only when near", h.view()["show"] == (h.dist is not None and h.dist <= horror.SHOW_M))

# a paused game freezes it
r = make()
h = r.horror
h.set_on(True)
h.update(pose(0, 0, 0))
before = h.pos
for _ in range(200):
    clock[0] += 0.1
    h.update(dict(pose(0, 0, 0), paused=True))
check("does not move while the game is paused", h.pos == before)

# it follows roads: an L-shaped road, car at the far end of the second leg
import json as _j
rf = os.path.join(tempfile.mkdtemp(), "roads.json")
pts = [(0, 0)] + [(0, e) for e in range(100, 1301, 100)] + [(n, 1300) for n in range(100, 1301, 100)]   # (north m, east m)
segs = [[a[0] / 110574, a[1] / 111320, b[0] / 110574, b[1] / 111320, 1.0] for a, b in zip(pts, pts[1:])]
_j.dump({"segs": segs}, open(rf, "w"))
r = make()
h = r.horror
h.road_file = rf
h.set_on(True)
carp = (1300 / 110574, 1300 / 111320)
h.update(dict(pose(*carp, 0.0)))
start = h.pos
check("spawns on the road", any(abs(start[0] - sg[0]) < 2e-5 and abs(start[1] - sg[1]) < 2e-5 or (abs(start[0] - sg[2]) < 2e-5 and abs(start[1] - sg[3]) < 2e-5) for sg in segs))
off = []
closest = 1e9
for _ in range(5000):
    clock[0] += 0.1
    h.update(dict(pose(*carp, 0.0)))
    if h.dist:
        closest = min(closest, h.dist)
    if h.pos and h.dist and h.dist > 60:
        # distance from the road (the L): north line at east=1300, east line at north=0
        n, e = h.pos[0] * 110574, h.pos[1] * 111320
        off.append(min(abs(n), abs(e - 1300)) if (n <= 1 or e >= 1299) else 9999)
check("stays on the road while it walks", off and max(off) < 8, f"max {max(off) if off else None:.1f} m off")
check("arrives along the road", closest < 40, f"closest {closest:.0f} m")

# noise: horn, and revving in neutral, push it back; revving in gear does not
def after(extra, secs=4.0):
    random.seed(3)
    rr = make(); hh = rr.horror
    hh.set_on(True)
    hh.update(pose(0, 0, 0))
    hh.pos = (150 / 110574, 0.0); hh.mode, hh.mode_until = "stalk", clock[0] + 1e6
    for _ in range(5):
        clock[0] += 0.1; hh.update(pose(0, 0, 0))
    seen = False
    for _ in range(int(secs * 10)):
        clock[0] += 0.1
        hh.update(dict(pose(0, 0, 0), **extra))
        seen = seen or hh.scared
    return hh.dist, seen


ctl, _ = after({})
d, sc = after({"hn": 1})
check("the horn backs it off a little", sc and d > ctl + 4, f"{ctl:.0f} -> {d:.0f}")
d, sc = after({"rpm": 4000, "mxr": 6500, "thr": 1, "gear": 0})
check("revving in neutral backs it off", sc and d > ctl + 4, f"{ctl:.0f} -> {d:.0f}")
d, sc = after({"rpm": 4000, "mxr": 6500, "thr": 1, "gear": 2})
check("revving in gear does nothing", not sc and abs(d - ctl) < 1, f"{ctl:.0f} -> {d:.0f}")
d, sc = after({"rpm": 4000, "mxr": 6500, "thr": 1, "gear": "N"})
check("an automatic in N counts as neutral", sc)
d, sc = after({"hn": 1})
check("only a little: under 40 m", d - ctl < 40, f"{d - ctl:.0f} m")

# the way to the shelter leads away from it: a T of roads, car at the junction, entity up the north arm
tf = os.path.join(tempfile.mkdtemp(), "roads.json")
pts2 = [(n, 0) for n in range(-1500, 1501, 100)]                       # north-south road
pts3 = [(0, e) for e in range(100, 1501, 100)] + [(0, -e) for e in range(100, 1501, 100)]   # east-west road
segs2 = [[a[0] / 110574, a[1] / 111320, b[0] / 110574, b[1] / 111320, 1.0] for a, b in zip(pts2, pts2[1:])]
segs2 += [[0, 0, 0, 100 / 111320, 1.0], [0, 0, 0, -100 / 111320, 1.0]]
segs2 += [[a[0] / 110574, a[1] / 111320, b[0] / 110574, b[1] / 111320, 1.0] for a, b in zip(pts3[:14], pts3[1:14])]
_j.dump({"segs": segs2}, open(tf, "w"))
r = make()
h = r.horror
h.road_file = tf
h.set_on(True)
h.update(pose(0, 0, 0))
h.pos = (500 / 110574, 0.0)                                              # 500 m up the north arm
north_shelter, south_shelter = (-1200 / 110574, 0.0), (1200 / 110574, 0.0)
check("a shelter toward it is rejected", not h.route_clear((0, 0), south_shelter))
check("a shelter away from it is accepted", h.route_clear((0, 0), north_shelter))
random.seed(5)
for _ in range(10):
    h.haunt((0, 0), north_shelter)
    check_pos = h.pos
    if h._gap(check_pos, h._route((0, 0), north_shelter), skip=120) < 300:
        failed.append("haunt placed it on the way to the shelter")
        break
else:
    print("PASS haunt keeps it off the way to the shelter")

# Rides' clock stands still while the game is paused: an offer does not run out
r = make()
r.state = "online"
r.pose = pose(0, 0, 0)
r.horror.set_on(False)
r.req = {"name": "T", "offered_at": horror.gclock(), "mood": {}, "pickup": {"lat": 0, "lon": 0}, "dest": {"lat": 0.01, "lon": 0},
         "party": [], "km": 1, "fare": 5, "avatar": None, "mins": 3, "rating": 4.8, "surge": 1.0, "pickup_m": 100,
         "credit": None, "rides": 10, "since": "2020", "jolts": 0, "crash": 0, "speeding_s": 0.0, "_danger": 0.0}
r.state = "offered"
left0 = r.view()["req"]["left_s"] if r.view().get("req") else None
for _ in range(300):                     # 30 s paused
    clock[0] += 0.1
    r.update(dict(pose(0, 0, 0), paused=True))
left1 = r.view()["req"]["left_s"] if r.view().get("req") else None
check("an offer's countdown stands still while paused", left0 is not None and left0 == left1, f"{left0} -> {left1}")
horror.PAUSED[0] = 0.0

# rider taste in cars
import taste
check("pink paint is named pink", taste.colour_name((0.96, 0.82, 0.81))[0] == "pink")
check("a rider's taste is stable", taste.taste("Ava") == taste.taste("Ava"))
car = {"name": "Covet", "rgb": (0.96, 0.82, 0.81), "skin": "requiem_of_tides"}
random.seed(2)
said = [taste.remark(n, car)[0] for n in ["A", "B", "C", "D", "E", "F", "G", "H"]]
check("some riders comment on the car", any(said), str([x for x in said if x][:2]))
check("no car info means no remark", taste.remark("A", {})[0] is None)
check("a liking raises the tip, not the rating", taste.goodbye("A", car, 1.0) is not None and taste.goodbye("A", car, 0.0) is None)

# a car at speed outruns it
r = make()
h = r.horror
h.set_on(True)
lat = 0.0
h.update(pose(lat, 0, 25))
start = metres((lat, 0), h.pos)
for _ in range(1200):                    # two minutes at 25 m/s heading north
    clock[0] += 0.1
    lat += 25 * 0.1 / 110574
    h.update(pose(lat, 0, 25, 0.0))
check("a moving car pulls away or it gives up and re-spawns", h.dist is None or h.dist > start * 0.8,
      f"{start:.0f} -> {h.dist and round(h.dist)}")

# levels and events, caught
r = make()
h = r.horror
h.set_on(True)
h.update(pose(0, 0, 0))
h.pos = (400 / 110574, 0.0)
h.mode, h.mode_until = "stalk", clock[0] + 1e6
seen = []
for _ in range(3000):
    clock[0] += 0.1
    h.update(pose(0, 0, 0))
    seen += h.take_events()
    if h.take_caught():
        seen.append("caught")
        break
check("passes through levels 1, 2 and 3", [e for e in seen if e != "caught"][:3] == [(0, 1), (1, 2), (2, 3)], str(seen))
check("then catches", seen and seen[-1] == "caught")

# ---- evacuee rides ----
r = make()
r.horror.set_on(True)
r.state = "online"
r.pose = pose(0, 0, 0)
r.places = [place(i, random.uniform(-1500, 1500), random.uniform(-1500, 1500)) for i in range(60)]
r.far = [place(100 + i, random.uniform(-6000, 6000), random.uniform(-6000, 6000)) for i in range(40)]
r.places_at = (0, 0)
r.horror.set_on(False)
r.horror.set_on(True)
r.horror.pos = (-1500 / 110574, 0.0)
r.horror.t = clock[0]
made = r._make_request()
req = r.req or {}
check("makes an evacuee request", made and req.get("mood", {}).get("evacuee"))
check("destination is a shelter", req.get("dest", {}).get("name", "").startswith("Shelter: "), req.get("dest", {}).get("name", ""))
if req:
    dp = (req["dest"]["lat"], req["dest"]["lon"])
    check("shelter is far from it", metres(dp, r.horror.pos) >= 1100, f"{metres(dp, r.horror.pos):.0f} m")
    check("fare has the evacuation bonus", req["fare"] > 0)

# full run: accept, board, drive to the shelter with it behind, finish
r.accept()
check("accepted", r.state == "to_pickup", r.state)
pk = (req["pickup"]["lat"], req["pickup"]["lon"])
r.pose = pose(*pk, 0)
for _ in range(400):
    clock[0] += 0.1
    r.update(pose(pk[0], pk[1], 0))
    if r.state == "on_trip":
        break
check("boards and starts the trip", r.state == "on_trip", r.state)
if r.state == "on_trip":
    dp = (req["dest"]["lat"], req["dest"]["lon"])
    cur = list(pk)
    r.req["trip_est"] = 600
    for _ in range(20000):
        clock[0] += 0.1
        dx, dy = (dp[1] - cur[1]) * 111320, (dp[0] - cur[0]) * 110574
        n = math.hypot(dx, dy)
        sp = 22.0
        if n < 40:
            sp = 0.0
        else:
            cur[1] += dx / n * sp * 0.1 / 111320
            cur[0] += dy / n * sp * 0.1 / 110574
        r.update(pose(cur[0], cur[1], sp, math.degrees(math.atan2(dx, dy))))
        if r.state == "online":
            break
    check("trip ends (delivered or caught)", r.state == "online", r.state)
    check("a result was recorded", bool(r.last) or (r.stats["history"] and r.stats["history"][0].get("caught")))
    if r.last:
        check("rating has danger info", "danger_s" in r.last, str(r.last.get("danger_s")))
        check("evacuee stars 1-5", 1 <= r.last["stars"] <= 5, str(r.last["stars"]))

# caught on the trip fails the evacuation
r = make()
r.horror.set_on(True)
r.state = "on_trip"
r.pose = pose(0, 0, 10)
r.req = {"name": "Test", "avatar": None, "pickup": {"name": "a", "lat": 0, "lon": 0}, "dest": {"name": "b", "lat": 0.01, "lon": 0},
         "km": 1.0, "fare": 10.0, "mood": {"evacuee": True, "hurry": True}, "start_at": clock[0], "party": [],
         "jolts": 0, "crash": 0, "speeding_s": 0.0, "_danger": 0.0, "accepted_at": clock[0], "mins": 3}
r.horror.pos = (5 / 110574, 0.0)
r.horror.t = clock[0]
for _ in range(50):
    clock[0] += 0.1
    r.update(pose(0, 0, 0))
check("caught on a trip fails it", r.state == "online" and r.stats["history"] and r.stats["history"][0].get("caught"))

# view is JSON-safe
import json
check("view serialises", bool(json.dumps(r.view())))
print("\n%s" % ("ALL PASSED" if not failed else "FAILED: " + ", ".join(failed)))
sys.exit(1 if failed else 0)
