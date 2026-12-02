#!/usr/bin/env python3
"""Cross-platform build script for ontouml-mcp artifacts.

Supports:
  --target zipapp       Builds standalone stdlib dist/ontouml-mcp.pyz
  --target wheel        Builds dist/ontouml_mcp-*.whl via pip wheel
  --target pyinstaller  Builds standalone native binary dist/ontouml-mcp[.exe]
  --target all          Builds all three targets
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import zipapp
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_PKG = ROOT / "src" / "ontouml_bridge"
DIST_DIR = ROOT / "dist"


def build_zipapp() -> Path:
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    out_path = DIST_DIR / "ontouml-mcp.pyz"

    with tempfile.TemporaryDirectory() as tmp_dir:
        stage = Path(tmp_dir) / "stage"
        pkg_dest = stage / "ontouml_bridge"
        shutil.copytree(
            SRC_PKG,
            pkg_dest,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
        )
        zipapp.create_archive(
            source=stage,
            target=out_path,
            interpreter="/usr/bin/env python3",
            main="ontouml_bridge.entry:main_mcp",
            compressed=True,
        )

    if os.name != "nt":
        out_path.chmod(0o755)
    print(f"Built zipapp: {out_path}")
    return out_path


def build_wheel() -> None:
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable,
        "-m",
        "pip",
        "wheel",
        "--no-deps",
        "--no-build-isolation",
        "-w",
        str(DIST_DIR),
        str(ROOT),
    ]
    subprocess.run(cmd, check=True)
    print(f"Built wheel in: {DIST_DIR}")


def build_pyinstaller() -> Path:
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    spec_file = ROOT / "ontouml-mcp.spec"
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--clean",
        "--noconfirm",
        "--distpath",
        str(DIST_DIR),
        "--workpath",
        str(ROOT / "build" / "pyinstaller"),
        str(spec_file),
    ]
    subprocess.run(cmd, check=True)
    exe_name = "ontouml-mcp.exe" if sys.platform.startswith("win") else "ontouml-mcp"
    out_path = DIST_DIR / exe_name
    print(f"Built PyInstaller binary: {out_path}")
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Build ontouml-mcp distributables")
    parser.add_argument(
        "--target",
        choices=["zipapp", "wheel", "pyinstaller", "all"],
        default="zipapp",
        help="Artifact target to build",
    )
    args = parser.parse_args()

    if args.target in ("zipapp", "all"):
        build_zipapp()
    if args.target in ("wheel", "all"):
        build_wheel()
    if args.target in ("pyinstaller", "all"):
        build_pyinstaller()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
