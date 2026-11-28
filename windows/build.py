"""Builds the Windows app and its installer. Run on Windows with Python 3.12:

    py -m pip install pyinstaller piper-tts mediapipe opencv-python-headless
    py windows/build.py

Result: windows/dist/BeamDeck/ (the app) and, when Inno Setup is installed, windows/dist/BeamDeck-Setup.exe.
The tools BeamDeck needs (ffmpeg, yt-dlp, deno) are downloaded from their own release pages, checked against the
published checksums and placed in the app's bin folder. Without piper or mediapipe installed the app is built
without speech or head tracking; it then uses the tablet's voice and the browser tracker.
"""
import ast
import hashlib
import io
import os
import pathlib
import shutil
import subprocess
import sys
import urllib.request
import zipfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = HERE / "build"
DIST = HERE / "dist"
APP = DIST / "BeamDeck"
CACHE = HERE / "downloads"

FFMPEG = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
YTDLP = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/"
DENO = "https://github.com/denoland/deno/releases/latest/download/deno-x86_64-pc-windows-msvc.zip"
OPTIONAL = ("piper", "onnxruntime", "mediapipe", "cv2")
# modules that scripts run through the helper may use, beyond those BeamDeck itself imports (the Live GPS script)
EXTRA = ["csv", "unicodedata", "uuid", "xml.etree.ElementTree", "xml.sax.saxutils", "http.client", "wave"]


def fetch(url):
    CACHE.mkdir(parents=True, exist_ok=True)
    target = CACHE / url.rsplit("/", 1)[1]
    if not target.exists():
        print("downloading", url, flush=True)
        request = urllib.request.Request(url, headers={"User-Agent": "BeamDeck-build"})
        with urllib.request.urlopen(request, timeout=600) as r:
            target.with_suffix(".part").write_bytes(r.read())
        target.with_suffix(".part").replace(target)
    return target.read_bytes()


def checked(url, sums_url):
    """A download that must appear, by SHA-256, in its project's checksum file."""
    data = fetch(url)
    digest = hashlib.sha256(data).hexdigest()
    sums = fetch(sums_url).decode("utf-8-sig", "replace").lower()
    if digest not in sums:
        raise SystemExit(f"checksum mismatch for {url}")
    return data


def imports():
    """Every module BeamDeck's shipped scripts import, for PyInstaller (it only sees the entry file)."""
    local = {p.stem for p in (ROOT / "realroutes").glob("*.py")}
    scripts = [ROOT / "beamdeck-server.py", ROOT / "beamdeck-launch.py", *(ROOT / "realroutes").glob("*.py")]
    found = set(EXTRA)
    for script in scripts:
        if script.name == "make_avatars.py":      # a command-line tool with its own requirements
            continue
        for node in ast.walk(ast.parse(script.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                found.update(a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                found.add(node.module)
    return sorted(m for m in found if m.split(".")[0] in sys.stdlib_module_names and m.split(".")[0] not in local)


def stage():
    """The files the app ships next to its code."""
    out = WORK / "app"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    for name in ("beamdeck-server.py", "beamdeck-launch.py", "beamdeck-ui.html", "beamdeck-icon.svg", "VERSION", "LICENSE"):
        shutil.copy(ROOT / name, out / name)
    skip = shutil.ignore_patterns("__pycache__", "*.pyc", "tools")
    shutil.copytree(ROOT / "mod", out / "mod", ignore=skip)
    shutil.copytree(ROOT / "realroutes", out / "realroutes", ignore=skip)
    return out


def pyinstaller(app_files):
    import importlib.util
    present = [m for m in OPTIONAL if importlib.util.find_spec(m)]
    print("optional parts included:", ", ".join(present) or "none", flush=True)
    spec = WORK / "beamdeck.spec"
    spec.write_text(f"""
from PyInstaller.utils.hooks import collect_all
datas = [({str(app_files)!r}, "app")]
binaries = []
hidden = {imports()!r}
for package in {present!r}:
    d, b, h = collect_all(package)
    datas += d; binaries += b; hidden += h
a = Analysis([{str(HERE / "beamdeck_app.py")!r}], datas=datas, binaries=binaries, hiddenimports=hidden,
             excludes=["tkinter", "torch", "tensorflow"])
pyz = PYZ(a.pure)
window = EXE(pyz, a.scripts, [], exclude_binaries=True, name="BeamDeck", console=False, upx=False,
             icon={str(HERE / "beamdeck.ico")!r})
helper = EXE(pyz, a.scripts, [], exclude_binaries=True, name="BeamDeckHelper", console=True, upx=False,
             icon={str(HERE / "beamdeck.ico")!r})
COLLECT(window, helper, a.binaries, a.datas, upx=False, name="BeamDeck")
""", encoding="utf-8")
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--distpath", str(DIST),
                    "--workpath", str(WORK / "pyinstaller"), str(spec)], check=True)


def tools():
    bin_dir = APP / "bin"
    licences = APP / "licences"
    bin_dir.mkdir(exist_ok=True)
    licences.mkdir(exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(checked(FFMPEG, FFMPEG + ".sha256"))) as z:
        for member in z.namelist():
            name = member.rsplit("/", 1)[-1]
            if name in ("ffmpeg.exe", "ffprobe.exe"):
                (bin_dir / name).write_bytes(z.read(member))
            elif name in ("LICENSE", "README.txt"):
                (licences / ("ffmpeg-" + name)).write_bytes(z.read(member))
    (bin_dir / "yt-dlp.exe").write_bytes(checked(YTDLP + "yt-dlp.exe", YTDLP + "SHA2-256SUMS"))
    with zipfile.ZipFile(io.BytesIO(checked(DENO, DENO + ".sha256sum"))) as z:
        (bin_dir / "deno.exe").write_bytes(z.read("deno.exe"))
    shutil.copy(HERE / "THIRD-PARTY.txt", licences)


def installer():
    candidates = [shutil.which("iscc"), r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
                  r"C:\Program Files\Inno Setup 6\ISCC.exe",
                  os.path.expandvars(r"%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe")]
    iscc = next((c for c in candidates if c and os.path.exists(c)), None)
    if not iscc:
        print("Inno Setup wasn't found: the app is in", APP, "(install Inno Setup 6 to build the installer)")
        return
    version = (ROOT / "VERSION").read_text().strip()
    subprocess.run([iscc, f"/DAppVersion={version}", str(HERE / "beamdeck.iss")], check=True)


if __name__ == "__main__":
    shutil.rmtree(APP, ignore_errors=True)
    pyinstaller(stage())
    tools()
    if "--no-installer" not in sys.argv:
        installer()
    print("done:", DIST)
