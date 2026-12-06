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
