#!/usr/bin/env python3
"""Build the Android APK for Number Rush.

Stages mobile/main.py and game.py into a clean folder, then runs the Flet CLI.
The final APK is copied to NumberRush.apk beside this script.

Requirements:
    python -m pip install flet
    Java 17 + Android SDK (Flet/Flutter will prompt to install missing pieces)
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STAGE = HERE / "mobile_build" / "stage"
OUTPUT = HERE / "mobile_build" / "output"
APK = HERE / "NumberRush.apk"


def flet_exe() -> str:
    found = shutil.which("flet")
    if found:
        return found
    scripts = Path(os.environ.get("APPDATA", "")) / "Python" / f"Python{sys.version_info.major}{sys.version_info.minor}" / "Scripts" / "flet.exe"
    if scripts.exists():
        return str(scripts)
    raise SystemExit("flet CLI not found. Install it with: python -m pip install flet")


def main() -> None:
    if STAGE.exists():
        shutil.rmtree(STAGE)
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    STAGE.mkdir(parents=True)
    OUTPUT.mkdir(parents=True)

    shutil.copy2(HERE / "mobile" / "main.py", STAGE / "main.py")
    shutil.copy2(HERE / "game.py", STAGE / "core.py")
    print(f"Staged sources in {STAGE}")

    cmd = [
        flet_exe(), "build", "apk", str(STAGE),
        "--module-name", "main",
        "--project", "NumberRush",
        "--product", "NumberRush",
        "--artifact", "NumberRush",
        "--org", "com.pratikachar",
        "--bundle-id", "com.pratikachar.numberrush",
        "--build-version", "2.0.0",
        "--build-number", "1",
        "--split-per-abi",
        "--android-legacy-packaging",
        "--output", str(OUTPUT),
        "--yes",
        "--no-rich-output",
        "--skip-flutter-doctor",
    ]
    print("Building APK...")
    subprocess.run(cmd, cwd=STAGE, check=True)

    apks = sorted(OUTPUT.rglob("*.apk"))
    if not apks:
        raise SystemExit(f"Build finished but no APK found in {OUTPUT}")
    chosen = next((p for p in apks if "arm64" in p.name.lower()), apks[0])
    shutil.copy2(chosen, APK)
    print()
    print(f"Done: {APK}")
    print(f"Source artifact: {chosen.name}")
    print(f"Size: {APK.stat().st_size / 1024 / 1024:.1f} MB")
    print("Share this APK. Progress is stored inside the app on each device.")


if __name__ == "__main__":
    main()
