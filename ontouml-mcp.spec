# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller onefile spec for ontouml-mcp."""

from pathlib import Path

block_cipher = None
ROOT = Path(SPECPATH)
SRC = ROOT / "src"

a = Analysis(
    [str(SRC / "ontouml_bridge" / "entry.py")],
    pathex=[str(SRC)],
    binaries=[],
    datas=[],
    hiddenimports=[
        "ontouml_bridge",
        "ontouml_bridge.model",
        "ontouml_bridge.dsl",
        "ontouml_bridge.xmi_parser",
        "ontouml_bridge.xmi_builder",
        "ontouml_bridge.ston_parser",
        "ontouml_bridge.ston_builder",
        "ontouml_bridge.converter",
        "ontouml_bridge.antipatterns",
        "ontouml_bridge.prompts",
        "ontouml_bridge.live_client",
        "ontouml_bridge.mcp_server",
        "ontouml_bridge.cli",
        "ontouml_bridge.entry",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="ontouml-mcp",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
