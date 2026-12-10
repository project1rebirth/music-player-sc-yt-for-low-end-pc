# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec: переносимая сборка Music Player для Windows (v1.3.24).

Запуск: pyinstaller --noconfirm --clean packaging/music_player.spec
Результат: dist/MusicPlayer/ — портативная папка (exe + _internal);
config.json / player.log / cache/ создаются рядом с exe (см. utils.APP_DIR).
ffmpeg берётся из imageio-ffmpeg (уже в requirements.txt) — отдельные
бинарники скачивать не нужно. yt-dlp собирается целиком (collect_all),
воркер поиска/скачивания живёт в том же exe через флаг --yt-worker.
"""
import os
from PyInstaller.utils.hooks import collect_all

HERE = SPECPATH                     # каталог этого spec-файла (задаёт PyInstaller)
ROOT = os.path.dirname(HERE)        # корень репозитория
APP = os.path.join(ROOT, "music_player")

datas, binaries, hiddenimports = [], [], []
for _pkg in ("yt_dlp", "imageio_ffmpeg"):
    _d, _b, _h = collect_all(_pkg)
    datas += _d
    binaries += _b
    hiddenimports += _h

a = Analysis(
    [os.path.join(APP, "main.py")],
    pathex=[APP],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "matplotlib", "numpy", "IPython", "pytest",
        "PyQt5", "PyQt6", "PySide2", "PySide6", "scipy", "pandas",
    ],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="MusicPlayer",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,      # GUI-приложение: консольное окно не нужно, лог — в player.log
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="MusicPlayer",
)
