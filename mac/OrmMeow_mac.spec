# -*- mode: python ; coding: utf-8 -*-
# Orm喵 Mac 版打包設定（在 Mac 上執行：pyinstaller --noconfirm OrmMeow_mac.spec）
# 產生 dist/OrmMeow.app

a = Analysis(
    ['pet.pyw'],
    pathex=[],
    binaries=[],
    datas=[('doll.png', '.'), ('frames', 'frames'), ('wear', 'wear'), ('guest', 'guest')],
    hiddenimports=['AppKit'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['numpy', 'scipy', 'skimage', 'unittest', 'pydoc_data', 'sqlite3', '_sqlite3', 'lib2to3',
              'xmlrpc', 'http.server', 'pyinstaller', 'setuptools', 'pip'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='OrmMeow',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='OrmMeow')
app = BUNDLE(
    coll,
    name='OrmMeow.app',
    icon='OrmMeow.icns',
    bundle_identifier='app.ormmeow.pet',
    info_plist={
        'CFBundleName': 'Orm Meow',
        'CFBundleDisplayName': 'Orm Meow',
        'CFBundleShortVersionString': '2.0',
        'CFBundleVersion': '2.0',
        'NSHighResolutionCapable': True,
        'LSMinimumSystemVersion': '11.0',
    },
)
