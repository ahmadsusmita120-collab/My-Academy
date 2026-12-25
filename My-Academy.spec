# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[('assets', 'assets')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter'],
    module_collection_mode={'PySide6': 'py', 'shiboken6': 'py', 'jalali_core': 'py'},
    noarchive=False,
    optimize=0,
)
# Use the host Windows UCRT and VC++ runtime. This raster UI does not need Mesa.
from pathlib import Path
def include(item):
    name = Path(item[0]).name.lower()
    return not (name.endswith('.dll') and name.startswith((
        'api-ms-win-', 'ucrtbase', 'msvcp', 'vcruntime', 'concrt', 'opengl32sw'
    )))
a.binaries = [item for item in a.binaries if include(item)]
a.datas = [item for item in a.datas if include(item)]
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='My-Academy',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version='tools/version_info.txt',
    icon=['assets/academy.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='My-Academy',
)
