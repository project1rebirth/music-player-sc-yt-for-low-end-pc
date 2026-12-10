#!/usr/bin/env python3
"""Публикация v1.3.23 на GitHub: force push полной истории + описание/топики
репозитория + релиз v1.3.23 с зипом-ассетом.
Токен читается из /tmp/.ghtoken (в репо и в логи не попадает)."""
import json
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

REPO = "project1rebirth/music-player-sc-yt-for-low-end-pc"
TOKEN = Path("/tmp/.ghtoken")
RELEASE_ZIP = Path("/home/z/my-project/download/music_player_v1.3.23_repeat_fix.zip")
REMOTE_SHA = "67f8739f4cf11cc765860ea2b3c82a912fc44515"  # прежняя «первая версия»

BODY = """## 🔁 Кнопка повтора трека + тихие метаданные

- **Новая кнопка 🔁** рядом с ⏭ — трек играет по кругу, пока не выключишь; активная кнопка подсвечена акцентом темы и перекрашивается на лету, состояние переживает перезапуск.
- **Fix** `'MusicPlayer' object has no attribute '_rec_feed'` — исключение при старте каждого трека: история писалась, но кэш ленты не сбрасывался.
- **Wikipedia 404 больше не ошибка** — «артиста нет в вики» больше не ретраится и не спамит лог (было до 4 строк `[ERROR] Wiki` на трек).
- Чистый выход из плеера: никаких трейсбеков `Variable.__del__` в консоли (актуально для сборок старее v1.3.15).

**Установка:** `pip install -r requirements.txt` → `python music_player/main.py`
**Портативно:** скачать `music_player_v1.3.23_repeat_fix.zip`, распаковать, запустить `main.py`.
"""


def gh(url, method="GET", payload=None, ctype="application/json", raw=None):
    req = urllib.request.Request(url, method=method)
    req.add_header("Authorization", f"Bearer {TOKEN.read_text().strip()}")
    req.add_header("Accept", "application/vnd.github+json")
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
    elif raw is not None:
        data = raw
    if data is not None:
        req.add_header("Content-Type", ctype)
    try:
        with urllib.request.urlopen(req, data) as resp:
            body = resp.read()
            return resp.status, (json.loads(body) if body and "json" in ctype else body)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:300]


def main() -> int:
    # 1) force push полной истории (вместо единственного "Add files via upload")
    r = subprocess.run(
        ["git", "-c", "credential.helper=/tmp/.ghcred.sh", "push",
         f"--force-with-lease=main:{REMOTE_SHA}", "origin", "main"],
        cwd="/home/z/my-project", capture_output=True, text=True)
    tail = (r.stdout + r.stderr)[-400:]
    print("PUSH:", "OK" if r.returncode == 0 else "FAILED", tail.strip())
    if r.returncode != 0:
        return 1

    # 2) описание репозитория (best effort: нужно Administration write)
    st, _ = gh(f"https://api.github.com/repos/{REPO}", "PATCH", {
        "description": "Легковесный музыкальный плеер для low-end ПК (2-4 ГБ ОЗУ): "
                       "8 источников без API-ключей, синхронный текст как в Spotify, "
                       "9 тем, эквалайзер, профиль артиста, лента рекомендаций",
    })
    print("DESCRIPTION:", st)
    st, _ = gh(f"https://api.github.com/repos/{REPO}/topics", "PUT", {
        "names": ["python", "tkinter", "pygame", "music-player", "yt-dlp",
                  "low-end", "soundcloud", "youtube", "audius", "windows"],
    })
    print("TOPICS:", st)

    # 3) релиз v1.3.23 + зип-ассет
    st, rel = gh(f"https://api.github.com/repos/{REPO}/releases", "POST", {
        "tag_name": "v1.3.23",
        "target_commitish": "main",
        "name": "v1.3.23 — кнопка повтора трека 🔁 + тихие метаданные",
        "body": BODY,
    })
    if st not in (200, 201):
        print("RELEASE FAILED:", st, rel)
        return 1
    upload_url = rel["upload_url"].split("{")[0] + f"?name={RELEASE_ZIP.name}"
    st, up = gh(upload_url, "POST", ctype="application/zip",
                raw=RELEASE_ZIP.read_bytes())
    print("ASSET:", st, RELEASE_ZIP.name, RELEASE_ZIP.stat().st_size // 1024, "KB")
    print("RELEASE URL:", rel.get("html_url"))
    return 0 if st in (200, 201) else 1


if __name__ == "__main__":
    sys.exit(main())
