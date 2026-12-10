#!/usr/bin/env python3
"""Создаёт релиз v1.3.24 через GitHub API (тег v1.3.24 создаётся на HEAD main).

Тело релиза в стиле репо (ru). Ассет MusicPlayer_v1.3.24_win64_portable.zip
дописывает workflow release_exe.yml после сборки (softprops/action-gh-release
ищет релиз по tag_name v1.3.24 — см. commit d8d31be).
"""
import io
import json
import sys
import urllib.request

TOKEN = io.open("/tmp/.ghtoken", encoding="ascii").read().strip()
REPO = "project1rebirth/music-player-sc-yt-for-low-end-pc"
TAG = "v1.3.24"
API = "https://api.github.com"

BODY = """**Portable EXE для Windows** — скачал зип, распаковал, запустил `MusicPlayer.exe`. Python, pip и отдельный ffmpeg не нужны: всё встроено (yt-dlp собран целиком, ffmpeg — из imageio-ffmpeg).

## Что нового
- **Portable EXE** — GitHub Actions собирает `MusicPlayer.exe` (PyInstaller на windows-latest, триггер — пуш тега `v*`): скачал-распаковал-запустил.
- **Поративные данные** — `config.json` / `favorites.json` / `history.json` / `player.log` / `cache/` создаются рядом с exe (`utils.APP_DIR` учитывает `sys.frozen`): папку плеера можно целиком носить на флешке.
- **Воркер внутри exe** — в portable-сборке yt-dlp-воркер запускается тем же exe с флагом `--yt-worker` (протокол прежний: JSON в stdin, `@@RESULT@` в stdout); при запуске из исходников — как раньше, через `yt_worker.py`.
- Кнопка «Обновить yt-dlp (pip)» скрыта в portable — pip внутри exe нет, обновление yt-dlp возможно только новой версией самого плеера; живая версия встроенного yt-dlp остаётся видна в ⚙.
- Консольное окно у exe отключено (`console=False`) — весь лог в `player.log` рядом с программой.

## Запуск (Windows)
1. Скачай `MusicPlayer_v1.3.24_win64_portable.zip` из этого релиза.
2. Распакуй в любую папку.
3. Запусти `MusicPlayer.exe`. SmartScreen при первом запуске: «Подробнее» → «Выполнить в любом случае» (подписи нет, приложение открытое).

Запуск из исходников по-прежнему: `pip install -r requirements.txt` → `python music_player/main.py`.

## Проверено
Локальная Linux-сборка PyInstaller 6.22.3: воркер в exe отвечает `@@RESULT@{"status":"ok"}`; GUI-смоук под Xvfb — рядом с exe появились `config.json` + `player.log` + `cache/`, 0 Traceback. Регресс зелёный: player_logic 88/0, metadata_units, ui_smoke, ui_family, settings ALL PASSED, startup_subprocess PASS, recommendations 61/0, history 26/0, themes_units 69/0, lyrics_ui 36/0, wizard 36/0.

## Файлы
- `MusicPlayer_v1.3.24_win64_portable.zip` — переносимая сборка. Прикрепляется автоматически: сборка идёт на GitHub Actions и появляется в релизе через несколько минут после создания релиза.
- Source code (zip / tar.gz) — исходники, авто-ссылки GitHub.

## Детали
Спецификация сборки: `packaging/music_player.spec`; workflow: `.github/workflows/release_exe.yml`. Полные примечания — [music_player/README.md](music_player/README.md), краткий список — [CHANGELOG.md](CHANGELOG.md).
"""

data = json.dumps({
    "tag_name": TAG,
    "target_commitish": "main",
    "name": "v1.3.24 — переносимая сборка Windows (MusicPlayer.exe)",
    "body": BODY,
    "draft": False,
    "prerelease": False,
}).encode("utf-8")

req = urllib.request.Request(
    f"{API}/repos/{REPO}/releases",
    data=data,
    headers={
        "Authorization": f"Bearer {TOKEN}",
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/json",
    },
    method="POST",
)
try:
    with urllib.request.urlopen(req) as r:
        rel = json.load(r)
        print("RELEASE CREATED:", rel["id"], rel["tag_name"], "| html:", rel["html_url"])
except urllib.error.HTTPError as e:
    print("HTTP ERROR:", e.code, e.read().decode()[:400])
    sys.exit(1)
