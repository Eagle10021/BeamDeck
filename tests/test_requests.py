"""Starts the helper with throw-away folders and spare ports, and checks which requests it accepts.

    python3 tests/test_requests.py
"""
import base64
import http.client
import json
import os
import pathlib
import socket
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
PORT = 47630

home = tempfile.mkdtemp(prefix="beamdeck-test-")
env = dict(os.environ, HOME=home, XDG_CONFIG_HOME=home + "/config", XDG_CACHE_HOME=home + "/cache",
           XDG_DATA_HOME=home + "/data", APPDATA=home + "/config", LOCALAPPDATA=home + "/data",
           BEAMDECK_PORT=str(PORT), BEAMDECK_UDP="47631", BEAMDECK_GAME_PORT="47632",
           BEAMDECK_FRAME_PORT="47633", BEAMDECK_ROUTES_UDP="47634", PYTHONDONTWRITEBYTECODE="1")
server = subprocess.Popen([sys.executable, str(ROOT / "beamdeck-server.py")], env=env, cwd=home,
                          stdout=open(os.path.join(home, "helper.log"), "w"))


def ask(path, method="GET", body=None, **headers):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=20)
    headers = {k.replace("_", "-"): v for k, v in headers.items()}
    headers.setdefault("Host", f"127.0.0.1:{PORT}")
    c.putrequest(method, path, skip_host=True)
    for k, v in headers.items():
        c.putheader(k, v)
    data = body.encode() if body else b""
    if method == "POST":
        c.putheader("Content-Length", str(len(data)))
    c.endheaders(data or None)
    response = c.getresponse()
    status = response.status
    response.read()
    c.close()
    return status


def websocket(origin):
    s = socket.create_connection(("127.0.0.1", PORT), timeout=10)
    key = base64.b64encode(os.urandom(16)).decode()
    s.sendall((f"GET /ws HTTP/1.1\r\nHost: 127.0.0.1:{PORT}\r\nOrigin: {origin}\r\nUpgrade: websocket\r\n"
               f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
    status = int(s.recv(64).split()[1])
    s.close()
    return status


try:
    for _ in range(100):
        try:
            ask("/config")
            break
        except OSError:
            time.sleep(0.1)
    own = f"http://127.0.0.1:{PORT}"
    evil = "https://evil.example"
    attack = json.dumps({"browser": "/bin/false", "livegps": {"enabled": True, "script": "/tmp/x.py"}})
    cases = [
        ("own window reads settings", ask("/config"), 200),
        ("own window saves settings", ask("/config", "POST", "{}", Origin=own), 200),
        ("window opened as localhost", ask("/config", "POST", "{}", Host=f"localhost:{PORT}",
                                           Origin=f"http://localhost:{PORT}"), 200),
        ("Edge's trailing slash", ask("/config", "POST", "{}", Origin=own + "/"), 200),
        ("program without Origin (scripts)", ask("/config", "POST", "{}"), 200),
        ("typed address / app window", ask("/", Sec_Fetch_Site="none", Sec_Fetch_Mode="navigate"), 200),
        ("link from another site to the page", ask("/", Sec_Fetch_Site="cross-site", Sec_Fetch_Mode="navigate"), 200),
        ("website changes settings", ask("/config", "POST", attack, Origin=evil, Content_Type="text/plain"), 403),
        ("website with Origin null", ask("/config", "POST", attack, Origin="null"), 403),
        ("other local web app", ask("/config", "POST", attack, Origin="http://127.0.0.1:9999"), 403),
        ("website picture tag: download", ask("/fetch?src=x", Sec_Fetch_Site="cross-site", Sec_Fetch_Mode="no-cors"), 403),
        ("website picture tag: open folder", ask("/openfolder", Sec_Fetch_Site="cross-site", Sec_Fetch_Mode="no-cors"), 403),
        ("website frames the settings", ask("/config", Sec_Fetch_Site="cross-site", Sec_Fetch_Mode="navigate"), 403),
        ("DNS rebinding", ask("/config", Host=f"evil.example:{PORT}"), 403),
        ("DNS rebinding of the console", ask("/routes/api/state", Host="evil.example"), 403),
        ("settings through the console's proxy name", ask("/config", Host="pc.tail1234.ts.net"), 403),
        ("website opens a websocket", websocket(evil), 403),
        ("own window's websocket", websocket(own), 101),
        ("console on the PC", ask("/routes/api/state"), 200),
        ("console over Tailscale Serve", ask("/routes/api/theme", "POST", '{"seed": "#ff99aa"}',
                                             Host="pc.tail1234.ts.net:8447", Origin="https://pc.tail1234.ts.net:8447"), 200),
        ("console over a LAN proxy", ask("/routes/api/theme", "POST", '{"seed": "#ff99aa"}', Host=f"127.0.0.1:{PORT}",
                                         Origin="http://192.168.1.20:8080"), 200),
        ("console over a LAN address", ask("/routes/api/state", Host="192.168.1.20:8080"), 200),
        ("Android Auto app", ask("/routes/api/state?from=aa", Host="pc.tail1234.ts.net:8447"), 200),
        ("website posts to the console", ask("/routes/api/theme", "POST", '{"seed": "#000000"}', Origin=evil), 403),
        ("website with a look-alike tailnet", ask("/routes/api/theme", "POST", "{}",
                                                  Origin="https://evil.tail9999.ts.net"), 403),
    ]
    bad = [(name, got, want) for name, got, want in cases if got != want]
    for name, got, want in cases:
        print("ok  " if got == want else "FAIL", f"{got} {name}")
    saved = json.loads(pathlib.Path(home, "config", "beamdeck", "config.json").read_text()) if os.name != "nt" else {}
    assert saved.get("browser", "") == "", "a refused request changed the settings"
    assert server.poll() is None, "the helper stopped"
    print("passed" if not bad else f"{len(bad)} FAILED")
    if bad:
        print(pathlib.Path(home, "helper.log").read_text()[-1500:])
    sys.exit(1 if bad else 0)
finally:
    server.terminate()
    server.wait(10)
