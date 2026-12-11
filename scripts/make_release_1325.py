"""Релиз v1.3.25: создание через API + dispatch сборки exe (workflow release_exe.yml)."""
import json
import os
import urllib.error
import urllib.request

REPO = "project1rebirth/music-player-sc-yt-for-low-end-pc"
TOKEN = open("/tmp/.ghtoken").read().strip()
H = {
    "Authorization": "Bearer " + TOKEN,
    "Accept": "application/vnd.github+json",
    "User-Agent": "release-script",
    "Content-Type": "application/json",
}


def api(method, url, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=H, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
        return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        print("HTTP", e.code, e.read()[:300])
        raise


body = """## Что нового

Тема релиза — фичи больше не умирают вместе с источником трека: у части пользователей SoundCloud заблокирован на уровне провайдера (РКН, с 2022), Deezer гео-блокирует РФ, YouTube замедлен — раньше «Профиль артиста» для трека с мёртвого источника не открывался вообще, а лента молчала без объяснений.

- **Профиль артиста с фолбэком** — если источник трека недоступен целиком или у трека нет id артиста (старое избранное), профиль собирается **по имени артиста** с других источников (Audius → HearThis → ccMixter → iTunes): грубое совпадение имени отсекает однофамильцев, дедуп, в статус-баре честная пометка «собрано по имени с других источников». Каждый трек играет обычным путём своего источника.
- **Лента рекомендаций объясняет пустоту** — «Лента пуста: источники трендов недоступны (проверьте сеть)» вместо немого пустого списка, если Audius недоступен.
- **Audius устойчивее** — реестр api.audius.co теперь отдаёт единственный шлюз; пустой ответ трендов/андиграунда = автоматический перебор хостов (реестр + discoveryprovider{1,2,3}).
- **Текст песни (просмотр и синхронизация)** — User-Agent теперь с контактом проекта (LRCLIB etiquette — страховка от анти-бот фильтров по анонимным UA); один ретрай через 0.5 с на сетевых флэпах домашней сети (DNS/Wi-Fi); 5xx ретраится, 4xx — нет; версия UA синхронизирована с версией плеера.

## Скачать (Windows 10/11, x64)

1. Скачай `MusicPlayer_v1.3.25_win64_portable.zip` внизу (раздел **Assets**).
2. Распакуй в любую папку (правой кнопкой → «Извлечь всё»).
3. Запусти `MusicPlayer.exe`. Установка не нужна, Python не нужен — всё встроено (yt-dlp, ffmpeg, tcl/tk); данные (config, избранное, история, кэш) лежат рядом с exe — папку можно носить на флешке.

Если SmartScreen предупреждает: «Подробнее» → «Выполнить в любом случае». Сборка не подписана сертификатом (для OSS это платно), весь код открыт: [репозиторий](https://github.com/project1rebirth/music-player-sc-yt-for-low-end-pc).

## Проверки

- Полный регресс CI: 21 тест-скрипт зелёный (player_logic 88, artist_profile 66, recommendations 65, lyrics_units 54, sync_eq 76, themes_units 69, themes_ui 42, wizard 36, yt_hook 52, startup 9/9, lowend 9, smokes ALL OK).
- Живые пробы эндпоинтов: LRCLIB get/search — 200, Audius trending/underground/search — 200, SoundCloud client_id жив (из датацентра; дома зависит от провайдера).

## Если что-то не работает

Всё рядом с exe: `config.json`, `favorites.json`, `history.json`, `player.log`, `cache/`. Открой `player.log` — там точные причины: какой источник и почему молчит (РКН-блок, гео-блок, бот-стена или сеть). И помни природу источников: Deezer/iTunes дают 30-сек превью, полные треки — SoundCloud/Bandcamp/YouTube/Audius/HearThis/ccMixter.
"""

# Если релиз/тег уже есть — не дублируем
try:
    rel = api("GET", f"https://api.github.com/repos/{REPO}/releases/tags/v1.3.25")
    print("release already exists:", rel.get("id"), rel.get("html_url"))
except urllib.error.HTTPError as e:
    if e.code != 404:
        raise
    rel = api("POST", f"https://api.github.com/repos/{REPO}/releases", {
        "tag_name": "v1.3.25",
        "target_commitish": "main",
        "name": "v1.3.25 — фичи выживают на плохой сети",
        "body": body,
        "draft": False,
        "prerelease": False,
    })
    print("release created:", rel.get("id"), rel.get("html_url"))

api("POST", f"https://api.github.com/repos/{REPO}/actions/workflows/release_exe.yml/dispatches",
    {"ref": "main"})
print("dispatch sent (release_exe.yml @ main)")
