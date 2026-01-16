# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['secure_wiper.py'],
    pathex=[],
    binaries=[],
    datas=[('Lexend-Regular.ttf', '.'), ('Elements.ttf', '.'), ('en.json', '.'), ('ta.json', '.'), ('hi.json', '.'), ('settings.json', '.'), ('wipe_history.db', '.')],
    hiddenimports=['fontTools.ttLib', 'fontTools.ttLib.tables._n_a_m_e'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='secure_wiper',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['my_app_icon.ico'],
)
