#!/usr/bin/env python3
"""Build a single-file Windows executable for Number Rush.

Requires PyInstaller:
    python -m pip install pyinstaller

Then run:
    python build_exe.py

The result is NumberRush.exe beside this script. No Python installation is
needed on the computer that runs the .exe.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXE = HERE / "NumberRush.exe"


def main() -> None:
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--console",
        "--clean",
        "--noconfirm",
        "--name", "NumberRush",
        "--distpath", str(HERE),
        "--workpath", str(HERE / "build"),
        "--specpath", str(HERE),
        str(HERE / "game.py"),
    ]
    print("Building", EXE)
    subprocess.run(cmd, cwd=HERE, check=True)
    print()
    print(f"Done: {EXE}")
    print("Share this file. Save data is created beside it on first run.")


if __name__ == "__main__":
    main()
