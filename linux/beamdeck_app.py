"""Entry point of the Linux AppImage (built by build.py), run by its AppRun with the Python inside it:

    BeamDeck-x86_64.AppImage                     open BeamDeck (it runs until its window is closed)
    BeamDeck-x86_64.AppImage --add-to-menu       add BeamDeck to the application menu
    BeamDeck-x86_64.AppImage --remove-from-menu
    BeamDeck-x86_64.AppImage --run-at-login      keep the helper running from login (for the tablet console and
    BeamDeck-x86_64.AppImage --no-run-at-login   Live GPS while the window is closed)
    BeamDeck-x86_64.AppImage --get-android-auto  download Google's head unit and adb
    BeamDeck-x86_64.AppImage --server            the helper alone, without a window
    BeamDeck-x86_64.AppImage --selftest          check that everything the app needs is in the package
"""
import hashlib
import importlib
import io
import os
import pathlib
import runpy
import shutil
import stat
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

APP = pathlib.Path(__file__).resolve().parent          # <AppDir>/usr/app
APPDIR = APP.parent.parent
HOME = pathlib.Path.home()
DATA = pathlib.Path(os.environ.get("XDG_DATA_HOME") or HOME / ".local/share") / "beamdeck"
DHU_URL = "https://dl.google.com/android/repository/desktop-head-unit-linux-x64_r02.1.zip"
DHU_SHA1 = "5d87eb87a1421e59d528eac1f5cdd406c0b39f51"
ADB_URL = "https://dl.google.com/android/repository/platform-tools-latest-linux.zip"
CERTIFICATES = ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt", "/etc/ssl/ca-bundle.pem",
                "/etc/ssl/cert.pem")


def prepare():
    """The environment BeamDeck's scripts and the programs they start run in."""
    os.environ["BEAMDECK_PACKAGED"] = "appimage"
    # yt-dlp updates itself, which it cannot do inside the read-only image: it is run from a copy
    bin_dir = DATA / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    bundled, copy = APPDIR / "usr/bin/yt-dlp", bin_dir / "yt-dlp"
    if bundled.exists() and (not copy.exists() or copy.stat().st_mtime < bundled.stat().st_mtime):
        shutil.copyfile(bundled, copy)
        copy.chmod(0o755)
    # the system's own ffmpeg comes first where there is one (it matches the system's sound server); the bundled
    # one is the fallback
    os.environ["PATH"] = os.pathsep.join([str(bin_dir), os.environ.get("PATH", os.defpath), str(APPDIR / "usr/bin")])
    if not os.environ.get("SSL_CERT_FILE"):
        found = next((c for c in CERTIFICATES if os.path.exists(c)), None)
        if found:
            os.environ["SSL_CERT_FILE"] = found


def download(url, sha1=None):
    with urllib.request.urlopen(url, timeout=120) as r:
        data = r.read()
    if sha1 and hashlib.sha1(data).hexdigest() != sha1:
        raise SystemExit("The download didn't match Google's checksum.")
    return zipfile.ZipFile(io.BytesIO(data))


def unpack(archive, folder):
    """Extracts a zip archive, keeping the programs in it runnable."""
    archive.extractall(folder)
    for info in archive.infolist():
        mode = info.external_attr >> 16
        if mode & stat.S_IXUSR and not info.is_dir():
            (pathlib.Path(folder) / info.filename).chmod(0o755)


def get_android_auto():
    if not (DATA / "dhu/desktop-head-unit").exists():
        print("Downloading Google's head unit…", flush=True)
        unpack(download(DHU_URL, DHU_SHA1), DATA / "dhu")
        (DATA / "dhu/desktop-head-unit").chmod(0o755)
    if not shutil.which("adb") and not (DATA / "platform-tools/adb").exists():
        print("Downloading adb…", flush=True)
        unpack(download(ADB_URL), DATA)
    missing = [name for name in ("Xvfb", "xdotool") if not shutil.which(name)]
    print("Done." if not missing else "Done. Also install with your package manager: " + ", ".join(missing)
          + " (and libc++).")


def image_file():
    image = os.environ.get("APPIMAGE")
    if not image:
        raise SystemExit("This works when BeamDeck is started from the AppImage file.")
    return image


def quoted(path):
    """A path as one word of a desktop entry's or a service's command line."""
    return '"' + path.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%") + '"'


def menu_entry():
    data = pathlib.Path(os.environ.get("XDG_DATA_HOME") or HOME / ".local/share")
    return data / "applications/beamdeck.desktop", data / "icons/hicolor/scalable/apps/beamdeck.svg"


def service_file():
    config = pathlib.Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config")
    return config / "systemd/user/beamdeck.service"


def run_at_login():
    image, unit = image_file(), service_file()
    unit.parent.mkdir(parents=True, exist_ok=True)
    unit.write_text("[Unit]\nDescription=BeamDeck helper (AppImage)\n\n"
                    f"[Service]\nEnvironment=BEAMDECK_SERVICE={unit.name}\nExecStart={quoted(image)} --server\n"
                    "Restart=on-failure\nRestartSec=3\n\n[Install]\nWantedBy=default.target\n")
    for command in (["daemon-reload"], ["enable", unit.name], ["restart", unit.name]):
        subprocess.run(["systemctl", "--user", *command], check=True)
    print("BeamDeck's helper now runs from login. Run this again if you move the file.")


def no_run_at_login():
    unit = service_file()
    if unit.exists() and "(AppImage)" in unit.read_text():
        subprocess.run(["systemctl", "--user", "disable", "--now", unit.name], check=False)
        unit.unlink()
        subprocess.run(["systemctl", "--user", "daemon-reload"], check=False)
    print("BeamDeck now runs only while it is open.")


def add_to_menu():
    image = image_file()
    entry, icon = menu_entry()
    entry.parent.mkdir(parents=True, exist_ok=True)
    icon.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(APP / "beamdeck-icon.svg", icon)
    entry.write_text("[Desktop Entry]\nType=Application\nName=BeamDeck\n"
                     "Comment=Videos, music and Android Auto in any BeamNG car\n"
                     f"Exec={quoted(image)}\nIcon=beamdeck\nCategories=AudioVideo;Game;\nStartupWMClass=BeamDeck\n")
    print("Added BeamDeck to the application menu. Run this again if you move the file.")


def selftest():
    """Exit code 0 when the package holds what the app needs; with --require-all also speech and head tracking."""
    failed = []

    def check(name, test, required=True):
        try:
            test()
            print("ok      ", name, flush=True)
        except BaseException as e:               # noqa: BLE001 - every failure is reported
            print("FAILED  " if required else "missing ", name, "-", repr(e)[:300], flush=True)
            if required:
                failed.append(name)

    bundled = APPDIR / "usr/bin"
    for tool, flag in (("ffmpeg", "-version"), ("ffprobe", "-version"), ("yt-dlp", "--version"), ("deno", "--version")):
        check("bundled " + tool, lambda t=tool, f=flag: subprocess.run([str(bundled / t), f], check=True,
                                                                      capture_output=True, timeout=120))

    def capture_devices():
        out = subprocess.run([str(bundled / "ffmpeg"), "-hide_banner", "-devices"], check=True, capture_output=True,
                             text=True, timeout=60).stdout
        assert "pulse" in out and "x11grab" in out, "no pulse or x11grab input"

    check("bundled ffmpeg can record sound and the screen", capture_devices)
    for rel in ("beamdeck-server.py", "beamdeck-launch.py", "beamdeck-ui.html", "VERSION",
                "mod/lua/ge/extensions/beamdeck.lua", "realroutes/console.html"):
        check(rel, lambda r=rel: open(APP / r, "rb").close())

    def real_routes():
        os.environ["BEAMDECK_ROUTES_UDP"] = "0"          # any free port: a running BeamDeck keeps its own
        sys.path.insert(0, str(APP / "realroutes"))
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
    prepare()
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "--selftest":
        sys.exit(selftest())
    if mode == "--get-android-auto":
        return get_android_auto()
    if mode == "--add-to-menu":
        return add_to_menu()
    if mode == "--remove-from-menu":
        entry, icon = menu_entry()
        if entry.exists() and ".AppImage" in entry.read_text():
            entry.unlink()
            icon.unlink(missing_ok=True)
        return print("Removed BeamDeck from the application menu.")
    if mode == "--run-at-login":
        return run_at_login()
    if mode == "--no-run-at-login":
        return no_run_at_login()
    if mode in ("--help", "-h"):
        return print(__doc__)
    script = APP / ("beamdeck-server.py" if mode == "--server" else "beamdeck-launch.py")
    sys.argv = [str(script)]
    sys.path.insert(0, str(APP))
    runpy.run_path(str(script), run_name="__main__")


if __name__ == "__main__":
    main()
