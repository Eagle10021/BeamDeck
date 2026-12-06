"""Builds BeamDeck-x86_64.AppImage. Run on x86-64 Linux with uv installed (https://docs.astral.sh/uv/):

    python3 linux/build.py

Result: linux/dist/BeamDeck-x86_64.AppImage. The image holds a relocatable Python with the speech and head tracking
libraries, BeamDeck's own files, and ffmpeg, yt-dlp and Deno from their release pages, checked against the published
checksums. Building on an older distribution gives an image that runs on more systems.
"""
import hashlib
import io
import os
import pathlib
import shutil
import subprocess
import tarfile
import urllib.request
import zipfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = HERE / "build"
DIST = HERE / "dist"
APPDIR = WORK / "BeamDeck.AppDir"
CACHE = HERE / "downloads"
PYTHON = "3.12"
PACKAGES = ["piper-tts", "kokoro-onnx", "mediapipe"]   # mediapipe brings OpenCV; kokoro-onnx is Fairy's voice (horror mode)

FFMPEG = "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/"
FFMPEG_NAME = "ffmpeg-master-latest-linux64-gpl-shared.tar.xz"   # shared: ffmpeg and ffprobe use one set of libraries
YTDLP = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/"
DENO = "https://github.com/denoland/deno/releases/latest/download/deno-x86_64-unknown-linux-gnu.zip"
APPIMAGETOOL = "https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage"
APPIMAGETOOL_SHA256 = "ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0"


def fetch(url):
    CACHE.mkdir(parents=True, exist_ok=True)
    target = CACHE / url.rsplit("/", 1)[1]
    if not target.exists():
        print("downloading", url, flush=True)
        part = target.with_name(target.name + ".part")
        request = urllib.request.Request(url, headers={"User-Agent": "BeamDeck-build"})
        with urllib.request.urlopen(request, timeout=600) as r, open(part, "wb") as f:
            shutil.copyfileobj(r, f)
        part.replace(target)
    return target.read_bytes()


def checked(url, sums_url):
    """A download that must appear, by SHA-256, in its project's checksum file."""
    data = fetch(url)
    if hashlib.sha256(data).hexdigest() not in fetch(sums_url).decode("utf-8", "replace").lower():
        raise SystemExit(f"checksum mismatch for {url}")
    return data


def program(path, data):
    path.write_bytes(data)
    path.chmod(0o755)


def python():
    """A relocatable CPython (python-build-standalone, through uv) with the packages installed into it."""
    store = WORK / "python"
    subprocess.run(["uv", "python", "install", PYTHON, "--install-dir", str(store), "--no-bin"], check=True)
    source = max((p for p in store.glob(f"cpython-{PYTHON}.*") if p.is_dir() and not p.is_symlink()),
                 key=lambda p: [int(x) for x in p.name.split("-")[1].split(".")])
    target = APPDIR / "usr/python"
    shutil.copytree(source, target, symlinks=True)
    subprocess.run(["uv", "pip", "install", "--python", str(target / "bin/python3"), "--break-system-packages",
                    "--link-mode", "copy", *PACKAGES], check=True)
    # mediapipe asks for OpenCV with its window toolkit; the headless build is the same library without it, so the
    # image is smaller and needs no graphics libraries from the system
    pip = ["uv", "pip"]
    where = ["--python", str(target / "bin/python3"), "--break-system-packages"]
    subprocess.run([*pip, "uninstall", *where, "opencv-contrib-python"], check=True)
    subprocess.run([*pip, "install", *where, "--link-mode", "copy", "--no-deps", "opencv-contrib-python-headless"],
                   check=True)
    # nothing in the image compiles extensions or uses Tk
    unused = [target / "include", target / "share/man", *target.glob("lib/tcl*"), *target.glob("lib/tk*"),
              *target.glob("lib/python*/tkinter"), *target.glob("lib/python*/idlelib"),
              *target.glob("lib/python*/site-packages/pip"), *target.rglob("__pycache__")]
    for folder in unused:
        shutil.rmtree(folder, ignore_errors=True)


def files():
    app = APPDIR / "usr/app"
    app.mkdir(parents=True)
    for name in ("beamdeck-server.py", "beamdeck-launch.py", "beamdeck-ui.html", "beamdeck-icon.svg", "VERSION", "LICENSE"):
        shutil.copy(ROOT / name, app / name)
    skip = shutil.ignore_patterns("__pycache__", "*.pyc", "tools")
    shutil.copytree(ROOT / "mod", app / "mod", ignore=skip)
    shutil.copytree(ROOT / "realroutes", app / "realroutes", ignore=skip)
    shutil.copy(HERE / "beamdeck_app.py", app / "beamdeck_app.py")
    program(APPDIR / "AppRun", (HERE / "AppRun").read_bytes())
    shutil.copy(HERE / "beamdeck.desktop", APPDIR / "beamdeck.desktop")
    shutil.copy(ROOT / "beamdeck-icon.svg", APPDIR / "beamdeck.svg")


def tools():
    bin_dir = APPDIR / "usr/bin"
    licences = APPDIR / "usr/licences"
    bin_dir.mkdir(parents=True)
    licences.mkdir()
    # ffmpeg and ffprobe look for their libraries in ../lib, beside their own folder
    lib_dir = APPDIR / "usr/lib"
    lib_dir.mkdir()
    with tarfile.open(fileobj=io.BytesIO(checked(FFMPEG + FFMPEG_NAME, FFMPEG + "checksums.sha256")), mode="r:xz") as t:
        for member in t.getmembers():
            parts = member.name.split("/")
            if len(parts) == 3 and parts[1] == "bin" and parts[2] in ("ffmpeg", "ffprobe"):
                program(bin_dir / parts[2], t.extractfile(member).read())
            elif len(parts) == 3 and parts[1] == "lib" and ".so" in parts[2]:
                if member.issym():
                    (lib_dir / parts[2]).symlink_to(member.linkname)
                elif member.isfile():
                    program(lib_dir / parts[2], t.extractfile(member).read())
            elif parts[-1] == "LICENSE.txt":
                (licences / "ffmpeg-LICENSE.txt").write_bytes(t.extractfile(member).read())
    program(bin_dir / "yt-dlp", checked(YTDLP + "yt-dlp_linux", YTDLP + "SHA2-256SUMS"))
    with zipfile.ZipFile(io.BytesIO(checked(DENO, DENO + ".sha256sum"))) as z:
        program(bin_dir / "deno", z.read("deno"))
    shutil.copy(HERE / "THIRD-PARTY.txt", licences)


def image():
    tool = CACHE / "appimagetool-x86_64.AppImage"
    if hashlib.sha256(fetch(APPIMAGETOOL)).hexdigest() != APPIMAGETOOL_SHA256:
        raise SystemExit("appimagetool didn't match its checksum")
    tool.chmod(0o755)
    DIST.mkdir(exist_ok=True)
    out = DIST / "BeamDeck-x86_64.AppImage"
    env = dict(os.environ, ARCH="x86_64", VERSION=(ROOT / "VERSION").read_text().strip())
    # --appimage-extract-and-run: the tool is itself an AppImage, and build machines often lack FUSE
    subprocess.run([str(tool), "--appimage-extract-and-run", "--no-appstream", str(APPDIR), str(out)], check=True, env=env)
    return out


if __name__ == "__main__":
    shutil.rmtree(APPDIR, ignore_errors=True)
    APPDIR.mkdir(parents=True)
    files()
    tools()
    python()
    print("done:", image())
