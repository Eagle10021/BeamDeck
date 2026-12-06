"""UI check of horror mode: python3 tools/ui_test_horror.py OUTDIR  (fake game + real helper and console, headless Edge)"""
import json, math, os, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fake_game as FG
from cdp_shot import Browser

out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/horror-ui"
os.makedirs(out, exist_ok=True)
BASE = f"http://127.0.0.1:{FG.H.HTTP_PORT}/"
h, g, srv = FG.start()
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m) or (c or (_ for _ in ()).throw(SystemExit(1)))


def get(p):
    return json.loads(urllib.request.urlopen(BASE + p, timeout=10).read())


def post(p, body):
    r = urllib.request.Request(BASE + p, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(r, timeout=10).read())


def until(cond, secs=15):
    t = time.time()
    while time.time() - t < secs:
        if cond():
            return True
        time.sleep(0.15)
    return False


ok(until(lambda: get("api/state")["game"]["connected"]), "fake game connected")
post("api/prefs", {"mode": "rides"})
ok(post("api/rides", {"action": "horror", "on": True}).get("ok"), "horror turned on through the API")
st = get("api/state")["rides"]
ok(st["horror"]["on"], "state says horror is on")

B = Browser(1334, 800)
B.__enter__()
B.goto(BASE + "#rides"); B.wait(4)


def place(dist_m, bearing_deg):
    """Put the entity dist_m from the car, bearing from north, and pin it there for a moment."""
    pose = h.game
    lat, lon = pose["lat"], pose["lon"]
    la = lat + dist_m * math.cos(math.radians(bearing_deg)) / 110574
    lo = lon + dist_m * math.sin(math.radians(bearing_deg)) / (111320 * math.cos(math.radians(lat)))
    with h.lock:
        z = h.rides.horror
        z.pos, z.mode, z.mode_until, z.t = (la, lo), "lurk", time.time() + 60, None


for name, d, b in (("1_far", 900, 200), ("2_near", 420, 200), ("3_close", 180, 200), ("4_critical", 70, 180)):
    place(d, b); time.sleep(1.6)
    B.shot(os.path.join(out, name + ".png"))
    v = get("api/state")["rides"]["horror"]
    print("  ", name, v)
    if B.errors:
        print("   JS ERRORS:", B.errors[-5:]); B.errors.clear()
    if name == "2_near":
        ok(v["show"], "the icon is shown when near")
    if name == "1_far":
        ok(not v["show"], "no icon when far")
btn = B.js("document.querySelector('#rHorror').textContent")
ok(btn == "Horror: on", f"button label is '{btn}'")
banner = B.js("document.querySelector('.ov-hor.on') ? document.querySelector('.ov-hor div').textContent : ''")
ok(banner == "IT IS RIGHT BEHIND YOU", f"banner reads '{banner}'")
B.__exit__(None, None, None)
print("done")
os._exit(0)
