#!/usr/bin/env python3
"""Тело релиза v1.3.27 (ренейм LRed) через API + SHA256/структура ассета."""
import hashlib
import io
import json
import urllib.request
import zipfile

REPO = "project1rebirth/LRed-Music-Player"
TOK = open("/tmp/.ghtoken").read().strip()

BODY = """**LRed (LowRamed Music Player) v1.3.27 — ренейм проекта**

Проект теперь называется **LRed** (расшифровка — LowRamed). Код-логика не менялась — только имя, ссылки и версия: окно, трей, мастер первого запуска — «LRed»; User-Agent всех API — `LRed/<версия>`; класс плеера — `LRed`.

- **Portable EXE** — `LRed_v1.3.27_win64_portable.zip`: скачал, распаковал, запустил `LRed.exe`. Python, pip и отдельный ffmpeg не нужны: yt-dlp собран целиком, ffmpeg встроенный (imageio-ffmpeg).
- Данные (config, избранное, история, кэш) лежат рядом с exe — папку можно целиком носить на флешке.
- 8 источников без API-ключей: SoundCloud, Bandcamp, YouTube, Deezer/iTunes (30-сек превью), Audius, HearThis, ccMixter. Синхронный текст как в Spotify, эквалайзер, 9 тем, лента рекомендаций, профиль артиста.
- Репозиторий: `project1rebirth/LRed-Music-Player` — старые ссылки GitHub редиректит автоматически.

**Как запустить**
1. Скачай `LRed_v1.3.27_win64_portable.zip` внизу (раздел **Assets**).
2. Распакуй в любую папку.
3. Запусти `LRed.exe`. SmartScreen при первом запуске: «Подробнее» → «Выполнить в любом случае» (подписи нет, приложение открытое).

**Ассеты**
- `LRed_v1.3.27_win64_portable.zip` — переносимая сборка Windows (GitHub Actions, PyInstaller). SHA256 — в `SHA256.txt` ниже.

**Обновление с прошлых версий**: config/избранное/история подхватятся — просто распакуй новую папку рядом и запусти `LRed.exe` (в portable-сборке данные лежат рядом с exe; при переносе скопируй их из старой папки `MusicPlayer`)."""


def api(method, url, payload=None):
    data = json.dumps(payload).encode() if payload else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": "Bearer " + TOK,
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/json",
        "User-Agent": "LRed-release"})
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read()
        return json.loads(raw) if raw else {}


rel = api("GET", f"https://api.github.com/repos/{REPO}/releases/tags/v1.3.27")
print("release:", rel["id"], rel["name"])
api("PATCH", f"https://api.github.com/repos/{REPO}/releases/{rel['id']}",
    {"name": "v1.3.27 — ренейм: LRed (LowRamed Music Player)", "body": BODY})
print("тело релиза обновлено")

# --- ассет: скачать, SHA256, структура верхнего уровня ---
asset = next(a for a in rel["assets"] if a["name"].endswith(".zip"))
print("asset:", asset["name"], round(asset["size"] / 1048576, 1), "MB")
req = urllib.request.Request(asset["browser_download_url"],
                             headers={"User-Agent": "LRed-release"})
buf = io.BytesIO()
with urllib.request.urlopen(req, timeout=180) as r:
    while True:
        chunk = r.read(1 << 20)
        if not chunk:
            break
        buf.write(chunk)
data = buf.getvalue()
sha = hashlib.sha256(data).hexdigest()
print("SHA256:", sha)
zf = zipfile.ZipFile(buf)
names = zf.namelist()
top = sorted({n.split("/", 1)[0] for n in names})
print("top-level:", top)
exes = [n for n in names if n.endswith(".exe")]
print("exe-файлы:", exes)
print("internal есть:", any("_internal" in n for n in names))

# SHA256.txt как второй ассет
api("PATCH", f"https://api.github.com/repos/{REPO}/releases/{rel['id']}",
    {"body": BODY.replace("SHA256 — в `SHA256.txt` ниже.",
                          f"SHA256: `{sha}`")})
print("тело с SHA256 записано")
