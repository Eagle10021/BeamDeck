"""Entry point of the packaged Windows app, built twice from this one file (see build.py):

BeamDeck.exe        opens BeamDeck: starts the helper if needed, then the window (beamdeck-launch.py)
BeamDeckHelper.exe  the same program with a console, started without a visible window:
    --server                  the helper (beamdeck-server.py)
    --run <script> [args]     one of BeamDeck's scripts (speech, head tracking, Live GPS)
    --install-mod             copy the game mod into BeamNG's user folder
    --remove-mod              take it out again (uninstall)
    --get-android-auto        download Google's head unit and adb
    --selftest                check that everything the app needs is in the package

BeamDeck's own scripts are shipped as files (<app>/_internal/app) and run as they are, so the packaged app and
the script install behave the same.
"""
import hashlib
import importlib
import io
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

INSTALL = os.path.dirname(os.path.abspath(sys.executable))
APP = os.path.join(getattr(sys, "_MEIPASS", INSTALL), "app")
DATA = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "BeamDeck")
SERVER = os.path.join(APP, "beamdeck-server.py")

DHU_URL = "https://dl.google.com/android/repository/desktop-head-unit-windows-x64_r02.1.zip"
DHU_SHA1 = "c27bf84e59dda7b79315b6ca2a314063feffd6ac"
ADB_URL = "https://dl.google.com/android/repository/platform-tools-latest-windows.zip"


def run(script, args):
    sys.argv = [script, *args]
    sys.path.insert(0, os.path.dirname(script))
    runpy.run_path(script, run_name="__main__")


def message(text, error=False):
    print(text, flush=True)
    if os.name == "nt":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, text, "BeamDeck", 0x10 if error else 0x40)


def server_namespace():
    """The helper's functions without starting it (for finding BeamNG's folder the same way)."""
    os.environ["BEAMDECK_UDP"] = "0"             # any free port: a running helper keeps its own
    return runpy.run_path(SERVER, run_name="beamdeck_helper_tools")


def download(url, sha1=None):
    with urllib.request.urlopen(url, timeout=120) as r:
        data = r.read()
    if sha1 and hashlib.sha1(data).hexdigest() != sha1:
        raise OSError("the download didn't match Google's checksum")
    return zipfile.ZipFile(io.BytesIO(data))


def get_android_auto():
    if not os.path.exists(os.path.join(DATA, "dhu", "desktop-head-unit.exe")):
        download(DHU_URL, DHU_SHA1).extractall(os.path.join(DATA, "dhu"))
    if not os.path.exists(os.path.join(DATA, "platform-tools", "adb.exe")):
        download(ADB_URL).extractall(DATA)       # the archive holds a platform-tools folder


def selftest():
    """Exit code 0 when the core works. The optional parts (speech, head tracking) are reported; with
    --require-all they must work too."""
    failed = []

    def check(name, test, required=True):
        try:
            test()
            print("ok      ", name, flush=True)
        except BaseException as e:               # noqa: BLE001 - every failure is reported
            print("FAILED  " if required else "missing ", name, "-", repr(e)[:300], flush=True)
            if required:
                failed.append(name)

    for tool, flag in (("ffmpeg", "-version"), ("ffprobe", "-version"), ("yt-dlp", "--version"), ("deno", "--version")):
        check(tool, lambda t=tool, f=flag: subprocess.run([t, f], check=True, capture_output=True, timeout=120))
    for rel in ("beamdeck-server.py", "beamdeck-launch.py", "beamdeck-ui.html", "VERSION",
                "mod/lua/ge/extensions/beamdeck.lua", "realroutes/console.html", "realroutes/realroutes_helper.py"):
        check(rel, lambda r=rel: open(os.path.join(APP, r), "rb").close())

    def real_routes():
        os.environ["BEAMDECK_ROUTES_UDP"] = "0"          # any free port: a running BeamDeck keeps its own
        sys.path.insert(0, os.path.join(APP, "realroutes"))
        for name in ("realroutes_helper", "bake_routes"):
            importlib.import_module(name)
        importlib.import_module("realroutes_helper").Helper(tempfile.mkdtemp())

    check("Real Routes", real_routes)
    everything = "--require-all" in sys.argv
    check("speech (piper)", lambda: importlib.import_module("piper"), everything)

    def head_tracking():
        for name in ("cv2", "mediapipe", "mediapipe.tasks.python.vision"):
            importlib.import_module(name)

    check("head tracking (mediapipe)", head_tracking, everything)
    return 1 if failed else 0


def main():
    os.environ["PATH"] = os.pathsep.join([os.path.join(INSTALL, "bin"), os.environ.get("PATH", "")])
    # yt-dlp.exe is a PyInstaller program too, and refuses to start if it inherits this program's unpacking state
    os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    helper = os.path.splitext(os.path.basename(sys.executable))[0].lower().endswith("helper")
    args = sys.argv[1:]
    if not args:
        return run(os.path.join(APP, "beamdeck-launch.py"), [])
    mode, rest = args[0], args[1:]
    if mode == "--server":
        return run(SERVER, rest)
    if mode == "--run" and rest:
        return run(rest[0], rest[1:])
    if mode == "--selftest":
        sys.exit(selftest())
    try:
        if mode == "--install-mod":
            server_namespace()["install_mod"]()
        elif mode == "--remove-mod":
            shutil.rmtree(server_namespace()["MOD"], ignore_errors=True)
        elif mode == "--get-android-auto":
            get_android_auto()
        elif helper:
            print("Unknown option:", mode)
            sys.exit(2)
    except Exception as e:                       # noqa: BLE001 - setup steps run hidden, so errors need a window
        what = "Android Auto's files couldn't be downloaded" if mode == "--get-android-auto" else mode + " failed"
        message(f"{what}:\n{e}", error=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
