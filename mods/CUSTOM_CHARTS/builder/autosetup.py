"""First-run setup: installs the Python packages and, on Windows, FFmpeg."""

from __future__ import annotations

import hashlib
import importlib
import importlib.metadata
import importlib.util
import os
import site
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

import deps

FFMPEG_URL = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"


def packages_missing() -> bool:
    for pip_name, module, minimum in deps.PACKAGES:
        if importlib.util.find_spec(module) is None:
            return True
        if minimum is None:
            continue
        try:
            installed = importlib.metadata.version(pip_name)
        except importlib.metadata.PackageNotFoundError:
            return True
        if deps._version(installed) < minimum:
            return True
    return False


def install_packages() -> None:
    print("Installing Python packages (first run only)...", flush=True)
    requirements = os.path.join(deps.HERE, "requirements.txt")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-U", "-r", requirements])
    # a user site folder created just now is not on sys.path yet
    if site.ENABLE_USER_SITE:
        site.addsitedir(site.getusersitepackages())
    importlib.invalidate_caches()


def _download(url: str, dst: str) -> str:
    """Save `url` to `dst` and return its SHA-256."""
    digest = hashlib.sha256()
    with urllib.request.urlopen(url, timeout=60) as r, open(dst, "wb") as f:
        while chunk := r.read(1 << 20):
            digest.update(chunk)
            f.write(chunk)
    return digest.hexdigest()


def install_ffmpeg(folder: str = deps.HERE) -> None:
    print("Downloading FFmpeg (first run only, this can take a few minutes)...", flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        archive = os.path.join(tmp, "ffmpeg.zip")
        actual = _download(FFMPEG_URL, archive)
        with urllib.request.urlopen(FFMPEG_URL + ".sha256", timeout=60) as r:
            expected = r.read().decode("ascii").split()[0].lower()
        if actual != expected:
            raise RuntimeError("the FFmpeg download is corrupted (checksum mismatch)")
        with zipfile.ZipFile(archive) as z:
            for wanted in ("ffmpeg.exe", "ffprobe.exe"):
                member = next(n for n in z.namelist() if n.endswith("/bin/" + wanted))
                part = os.path.join(folder, wanted + ".part")
                with z.open(member) as src, open(part, "wb") as out:
                    while chunk := src.read(1 << 20):
                        out.write(chunk)
                os.replace(part, os.path.join(folder, wanted))


def run() -> None:
    """Fetch what is missing. Failures are printed; deps.problems() reports what is left."""
    try:
        if packages_missing():
            install_packages()
    except Exception as e:
        print(f"Could not install the Python packages: {e}")
    try:
        if os.name == "nt" and not (deps.FFMPEG and deps.FFPROBE):
            install_ffmpeg()
            deps.FFMPEG = deps.find_tool("ffmpeg")
            deps.FFPROBE = deps.find_tool("ffprobe")
    except Exception as e:
        print(f"Could not download FFmpeg: {e}")
