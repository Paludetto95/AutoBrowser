# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

ctk_datas, ctk_bins, ctk_hidden = collect_all('customtkinter')
pw_datas, pw_bins, pw_hidden = collect_all('playwright')

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=ctk_bins + pw_bins,
    datas=ctk_datas + pw_datas,
    hiddenimports=ctk_hidden + pw_hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['pytest', 'IPython', 'notebook'],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='AutoBrowser',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
)
