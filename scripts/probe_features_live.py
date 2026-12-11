"""Живая проверка эндпоинтов, на которых стоят профиль/текст/рекомендации (v1.3.25 prep)."""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

UA_PLAYER = "MusicPlayer/1.3.19 (desktop player; low-end friendly)"
UA_CONTACT = ("MusicPlayer/1.3.25 (github.com/project1rebirth/"
              "music-player-sc-yt-for-low-end-pc)")
UA_BROWSER = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


def probe(name, url, ua=UA_PLAYER, headers=None, timeout=15):
    h = {"User-Agent": ua}
    if headers:
        h.update(headers)
    try:
        req = urllib.request.Request(url, headers=h)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read(400)
            try:
                j = json.loads(body.decode("utf-8", "replace")) if body[:1] in (b"{", b"[") else None
            except Exception:
                j = None
            size = r.headers.get("Content-Length", "?")
            print(f"[OK ] {name}: HTTP {r.status}, len={size}, ua={ua[:28]}...")
            if j is not None:
                s = json.dumps(j)[:150]
                print("      json:", s)
            else:
                print("      body:", body[:100])
            return r.status, body
    except urllib.error.HTTPError as e:
        body = e.read(200)
        print(f"[HTTP{e.code}] {name}: ua={ua[:28]}... body={body[:120]!r}")
        return e.code, body
    except Exception as e:
        print(f"[ERR] {name}: {type(e).__name__}: {e}")
        return None, b""


print("========== LRCLIB (текст песни: просмотр + синхронизация) ==========")
q = urllib.parse.urlencode({"artist_name": "Radiohead", "track_name": "Creep"})
probe("lrc get (UA плеера)", f"https://lrclib.net/api/get?{q}", ua=UA_PLAYER)
probe("lrc get (UA contact)", f"https://lrclib.net/api/get?{q}", ua=UA_CONTACT)
probe("lrc get (UA браузер)", f"https://lrclib.net/api/get?{q}", ua=UA_BROWSER)
qs = urllib.parse.urlencode({"q": "Radiohead Creep"})
probe("lrc search (UA плеера)", f"https://lrclib.net/api/search?{qs}", ua=UA_PLAYER)
probe("lrc search (UA contact)", f"https://lrclib.net/api/search?{qs}", ua=UA_CONTACT)

print("========== AUDIUS (рекомендации: тренды/андиграунд/профиль) ==========")
st, body = probe("audius реестр", "https://api.audius.co", ua=UA_BROWSER)
hosts = []
try:
    hosts = json.loads(body.decode())["data"]
except Exception:
    hosts = []
ep = hosts[0] if hosts else "https://api.audius.co"
print("      hosts:", hosts[:3])
probe("audius trending/week", f"{ep}/v1/tracks/trending?time=week&limit=3&app_name=MusicPlayer", ua=UA_BROWSER)
probe("audius underground", f"{ep}/v1/tracks/trending/underground?limit=3&app_name=MusicPlayer", ua=UA_BROWSER)
probe("audius search", f"{ep}/v1/tracks/search?query=test&limit=2&app_name=MusicPlayer", ua=UA_BROWSER)

print("========== SOUNDCLOUD (профиль SC + related для ленты) ==========")
probe("sc главная (парсинг cid)", "https://soundcloud.com", ua=UA_BROWSER)

print("========== HEARTHIS / CCMIXTER / iTUNES (профиль) ==========")
probe("hearthis search", "https://api.hearthis.at/search/?q=test&type=tracks&limit=2", ua=UA_BROWSER)
probe("ccmixter search", "https://ccmixter.org/api/query?f=json&tags=&sinces=&licenses=%5B%5D&limit=2", ua=UA_BROWSER)
probe("itunes search", "https://itunes.apple.com/search?term=ocean+eyes&entity=song&limit=2", ua=UA_BROWSER)
probe("itunes lookup artist", "https://itunes.apple.com/lookup?id=1440899467&entity=song&limit=3", ua=UA_BROWSER)
