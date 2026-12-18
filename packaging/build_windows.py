"""Run with the Python environment containing .[windows] from the repo root."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys

from PIL import Image, ImageDraw
from privacyshot import __version__


def icon(path):
    image = Image.new("RGBA", (288, 288))
    pen = ImageDraw.Draw(image)
    pen.rounded_rectangle((0, 0, 287, 287), 65, "#002FA7")
    for x, dx in [(60, 48), (228, -48)]:
        for y, dy in [(66, 42), (222, -42)]:
            pen.line([(x, y + dy), (x, y), (x + dx, y)], "#ffffff", 21)
    pen.rectangle((48, 117, 240, 171), fill="#10151f")
    image.save(path, sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--onefile", action="store_true", help="comparison build only")
    args = parser.parse_args()
    os.chdir(Path(__file__).resolve().parents[1])
    name = "PrivacyShot-onefile" if args.onefile else "PrivacyShot"
    Path("build").mkdir(exist_ok=True)
    icon("build/PrivacyShot.ico")
    subprocess.run([
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--noupx",
        "--onefile" if args.onefile else "--onedir",
        "--specpath", "build", "--name", name, "--icon", str(Path("build/PrivacyShot.ico").resolve()),
        "--collect-data", "rapidocr_onnxruntime", "--collect-data", "privacyshot",
        "--collect-binaries", "onnxruntime", "--exclude-module", "tkinter",
        "--exclude-module", "pytest", "--exclude-module", "pytesseract",
        "packaging/launcher.py",
    ], check=True)
    if not args.onefile:
        dest = Path("dist") / name
        shutil.copy2("LICENSE", dest)
        for lang in ("README.md", "README.zh-CN.md"):
            shutil.copy2(lang, dest)
        base = f"dist/PrivacyShot-v{__version__}-windows-x64"
        archive = Path(shutil.make_archive(base, "zip", "dist", name))
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        print(f"{digest}  {archive.name}")
        Path(base + ".zip.sha256").write_text(f"{digest}  {archive.name}\n", encoding="ascii")


if __name__ == "__main__":
    main()
