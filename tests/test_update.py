"""Checks how the helper picks, downloads and verifies an update, without touching the network.

    python3 tests/test_update.py
"""
import hashlib
import io
import os
import pathlib
import runpy
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
home = tempfile.mkdtemp(prefix="beamdeck-update-")
os.environ.update(HOME=home, XDG_CONFIG_HOME=home + "/config", XDG_CACHE_HOME=home + "/cache",
                  XDG_DATA_HOME=home + "/data", APPDATA=home + "/config", LOCALAPPDATA=home + "/data", BEAMDECK_UDP="0")
server = runpy.run_path(str(ROOT / "beamdeck-server.py"), run_name="beamdeck_test")
newest = server["newest_release"]
BASE = "https://github.com/Eagle10021/BeamDeck/releases/download/"
PAYLOAD = b"pretend setup" * 1000


def release(tag, *, name="BeamDeck-Setup.exe", digest=None, url=None, **flags):
    return {"tag_name": tag, **flags, "assets": [{
        "name": name, "size": len(PAYLOAD), "browser_download_url": url or f"{BASE}{tag}/{name}",
        "digest": "sha256:" + hashlib.sha256(PAYLOAD).hexdigest() if digest is None else digest}]}


def picked(releases, current="1.0.1"):
    r = newest(releases, current)
    return r and r["version"]


assert picked([release("v1.0.2")]) == "1.0.2"
assert picked([release("v1.0.2"), release("v1.10.0"), release("v1.9.9")]) == "1.10.0", "numbers, not text"
assert picked([release("v1.0.1"), release("v1.0.0")]) is None, "same or older"
assert picked([release("v2.0.0-realroutes", name="RealRoutes-Auto.apk"), release("v2.0.0-realroutes")]) is None
assert picked([release("v2.0.0", draft=True), release("v2.0.0", prerelease=True)]) is None
assert picked([release("v2.0.0", digest="")]) is None, "no checksum"
assert picked([release("v2.0.0", url="https://example.com/BeamDeck-Setup.exe")]) is None, "other address"
assert picked([release("v2.0.0", url=BASE.replace("BeamDeck", "Other") + "v2/BeamDeck-Setup.exe")]) is None
assert picked([release("v2.0.0", name="other.exe")]) is None
assert picked([release("v2.0.0")], current="") is None, "unknown own version"

good = newest([release("v1.0.2")], "1.0.1")
server["urllib"].request.urlopen = lambda *a, **k: io.BytesIO(PAYLOAD)
path = server["download_setup"](good)
assert pathlib.Path(path).read_bytes() == PAYLOAD
os.remove(path)
server["urllib"].request.urlopen = lambda *a, **k: io.BytesIO(PAYLOAD + b"changed")
try:
    server["download_setup"](good)
    raise AssertionError("a changed download was accepted")
except OSError as e:
    assert "checksum" in str(e)
assert not os.path.exists(path) and not os.path.exists(path + ".part")

# outside the packaged app nothing is checked or installed
assert server["update_check"](force=True)["supported"] is False
assert server["update_install"]()["state"] == "idle"
print("update tests passed")
