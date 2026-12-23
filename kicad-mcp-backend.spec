import sys, os
site_pkgs = os.path.abspath('.venv/Lib/site-packages')
if site_pkgs not in sys.path:
    sys.path.insert(0, site_pkgs)
# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import copy_metadata

datas = [('src/kicad_mcp', 'kicad_mcp')]
datas += copy_metadata('fastmcp')
datas += copy_metadata('fastapi')


a = Analysis(
    ['run_server.py'],
    pathex=[],
    
    binaries=[],
    
    datas=datas,
    hiddenimports=['uvicorn.logging',
    "_strptime",
],
hookspath=[],
    
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=True,
    optimize=0,
)
# The package folder is copied as data: leave editor backups and bytecode out.
a.datas = [d for d in a.datas if '.bak' not in d[0] and '__pycache__' not in d[0]]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    
    name='kicad-mcp-backend',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)









