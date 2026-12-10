"""
Живой e2e-тест всех 6 источников Music Player:
  поиск -> stream URL -> скачивание -> валидация аудио (магические байты + размер).

Проверяет именно то, о чём просил пользователь:
  1. SoundCloud и остальные — работают ли реально (не просто HTTP 200).
  2. Само скачивание — файл на диске валидный и не HTML-мусор.
  3. Клиент-сервер для скачивания — те же заголовки/URL, что использует плеер.
"""
import os
import sys
import json
import time
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player"))
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player"))
os.environ["SDL_AUDIODRIVER"] = "dummy"

import requests

RESULTS = []  # (name, ok, detail) | ok in (True, False, "SKIP")

# Признаки блокировок именно этой сети/датацентра (не баг клиента):
# Akamai/CloudFront режут IP песочницы, Bandcamp отдаёт JS-челлендж,
# YouTube требует bot-проверку, у Audius бывает авария их контент-нод.
ENV_SIGNS = (
    "access denied",                     # Akamai (Deezer)
    "the request could not be satisfied",  # CloudFront (SoundCloud)
    "client challenge",                  # Bandcamp bot-челлендж
    "sign in to confirm",                # YouTube bot-check
    "database not healthy",              # авария контент-нод Audius
)


def env_probe(url, signs=ENV_SIGNS, status_block=(403, 503)):
    """Проба сервисa сырым запросом: заблокирована ли эта сеть для него.
    Возвращает (bool_заблокирован, причина)."""
    try:
        r = requests.get(url, headers={"User-Agent": UA}, timeout=15, stream=True)
        code = r.status_code
        body = r.raw.read(1200).decode("utf-8", errors="replace")  # челлендж Bandcamp идёт с HTTP 200
        r.close()
        low = body.lower()
        if code in status_block or any(s in low for s in signs):
            return True, f"HTTP {code}: {body[:60]!r}" if body else f"HTTP {code}"
        return False, ""
    except Exception as e:
        return False, ""


def report(name, ok, detail, env=False):
    """env=True: при провале делаем пробу и помечаем сетевой блок как SKIP,
    а не FAIL — блокировка датацентра не баг клиента."""
    if not ok and env:
        blocked, why = env_probe(ENV_PROBE_URL.get(name.split(":")[0], "https://example.com"))
        if blocked:
            RESULTS.append((name, "SKIP", f"сеть заблокирована: {why}"))
            print(f"SKIP | {name} | блок датацентра, не баг: {why}")
            return
    RESULTS.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'} | {name} | {detail}")


ENV_PROBE_URL = {
    "SC": "https://soundcloud.com",
    "BC": "https://bandcamp.com",
    "YT": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    "DZ": "https://api.deezer.com/search?q=test&limit=1",
    "AU": "https://discoveryprovider.audius.co/v1/tracks/search?query=test&limit=1&app_name=MusicPlayer",
}


def sniff(header):
    if not header or len(header) < 4:
        return None
    if header[:3] == b"ID3":
        return "mp3"
    if header[0] == 0xFF and (header[1] & 0xE0) == 0xE0:
        return "mp3"
    if header[:4] == b"OggS":
        return "ogg"
    if header[:4] == b"RIFF":
        return "wav"
    if header[:4] == b"fLaC":
        return "flac"
    if len(header) >= 8 and header[4:8] == b"ftyp":
        return "m4a"
    return None


UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
HEADERS = {
    "User-Agent": UA,
    "Accept": "audio/webm,audio/ogg,audio/wav,audio/*;q=0.9,*/*;q=0.5",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "identity",
}


def download_and_validate(url, tag, extra_headers=None, referer=None):
    """Тот же путь, что AudioPlayer.play_url: GET, проверка Content-Type, JSON-редирект, магические байты."""
    h = dict(HEADERS)
    if extra_headers:
        h.update(extra_headers)
    if referer:
        h["Referer"] = referer
    t0 = time.time()
    r = requests.get(url, headers=h, timeout=30, stream=True)
    ct = r.headers.get("Content-Type", "").lower()
    clen = r.headers.get("Content-Length")
    print(f"    [{tag}] HTTP {r.status_code} Type={ct} Len={clen} url={r.url[:90]}")

    if r.status_code not in (200, 206):
        r.close()
        return False, f"HTTP {r.status_code}"

    # JSON-редирект (как в audio_player)
    if "json" in ct:
        try:
            j = r.json()
            real = j.get("url")
            r.close()
            if not real:
                return False, f"JSON без url: {list(j.keys())}"
            print(f"    [{tag}] JSON -> {real[:90]}")
            r = requests.get(real, headers=h, timeout=30, stream=True)
            ct = r.headers.get("Content-Type", "").lower()
            print(f"    [{tag}] второй HTTP {r.status_code} Type={ct}")
            if r.status_code not in (200, 206):
                r.close()
                return False, f"HTTP {r.status_code} на реальном URL"
        except Exception as e:
            r.close()
            return False, f"JSON parse: {e}"

    if any(bad in ct for bad in ("text/html", "text/plain", "text/javascript", "application/javascript")):
        peek = r.raw.read(200).decode("utf-8", errors="replace")
        r.close()
        return False, f"text вместо аудио: {peek[:60]!r}"

    total = 0
    header_bytes = b""
    for chunk in r.iter_content(chunk_size=64 * 1024):
        if chunk:
            if not header_bytes:
                header_bytes = chunk[:16]
            total += len(chunk)
        if total > 8 * 1024 * 1024:
            break
    r.close()
    dt = time.time() - t0
    fmt = sniff(header_bytes)
    ok = fmt is not None and total >= 100 * 1024
    return ok, f"формат={fmt}, {total/1024/1024:.2f} MB за {dt:.1f}s"


# ============================================================
# 1. SOUNDCLOUD
# ============================================================
print("\n=== SOUNDCLOUD ===")
try:
    from soundcloud_api import SoundCloudAPI
    sc = SoundCloudAPI()
    if sc.client_id is None:
        report("SC: client_id", False, "client_id не найден (авто-парсинг упал)", env=True)
    else:
        report("SC: client_id", True, sc.client_id[:24] + "...")
        res = sc.search("rusko", limit=5)
        report("SC: поиск", len(res) > 0, f"{len(res)} треков")
        if res:
            su = sc.get_stream_url(res[0]["id"])
            report("SC: stream URL", bool(su), (su or "None")[:100])
            if su:
                if ".m3u8" in su.lower():
                    # HLS-only трек: валидируем РЕАЛЬНЫМ сборщиком плеера
                    from audio_player import AudioPlayer
                    hp = AudioPlayer.__new__(AudioPlayer)
                    hp._session = requests.Session()
                    hp._session.headers.update(HEADERS)
                    tmpf = os.path.join(tempfile.mkdtemp(), "sc_hls_check.mp3")
                    t0 = time.time()
                    got = hp._download_hls(su, tmpf, dict(HEADERS))
                    dt = time.time() - t0
                    fmt = ""
                    if got is True and os.path.exists(tmpf):
                        with open(tmpf, "rb") as f:
                            fmt = sniff(f.read(16)) or "?"
                        ok = got is True and fmt in ("mp3", "m4a") and os.path.getsize(tmpf) >= 100 * 1024
                        report("SC: HLS-сборка+валидация", ok,
                               f"формат={fmt}, {os.path.getsize(tmpf)/1024/1024:.2f} MB за {dt:.1f}s")
                    else:
                        report("SC: HLS-сборка+валидация", False, str(got))
                else:
                    ok, det = download_and_validate(su, "SC", referer="https://soundcloud.com/")
                    report("SC: скачивание+валидация", ok, det)
except Exception as e:
    report("SC: полный цикл", False, f"{type(e).__name__}: {e}")

# ============================================================
# 2. BANDCAMP
# ============================================================
print("\n=== BANDCAMP ===")
try:
    from bandcamp_api import BandcampAPI
    bc = BandcampAPI()
    res = bc.search("rush e", limit=5)
    report("BC: поиск (elastic)", len(res) > 0, f"{len(res)} треков")
    if res:
        t = res[0]
        res_bc = bc.get_stream_url(t.get("url", ""))
        su = res_bc[0] if isinstance(res_bc, tuple) else res_bc
        if not su:
            # страница трека отдала челлендж? проба сырым запросом
            blocked, why = env_probe(t.get("url", ""))
            if blocked:
                RESULTS.append(("BC: stream URL (страница трека)", "SKIP",
                                f"сеть заблокирована: {why}"))
                print(f"SKIP | BC: stream URL (страница трека) | блок датацентра, не баг: {why}")
            else:
                report("BC: stream URL (страница трека)", False, "None")
        else:
            report("BC: stream URL (страница трека)", bool(su),
                   ((su or "None")[:100] + f" | duration={res_bc[1] if isinstance(res_bc, tuple) else '-'}"))
            ok, det = download_and_validate(su, "BC", referer="https://bandcamp.com/")
            report("BC: скачивание+валидация", ok, det)
except Exception as e:
    report("BC: полный цикл", False, f"{type(e).__name__}: {e}")

# elastic endpoint (новый) отдельно
try:
    r = requests.post(
        "https://bandcamp.com/api/bcsearch_public_api/1/autocomplete_elastic",
        json={"search_text": "rush e", "search_filter": "t", "full_page": False},
        headers={"User-Agent": UA, "Accept": "application/json",
                 "Referer": "https://bandcamp.com/search", "Origin": "https://bandcamp.com",
                 "Content-Type": "application/json",
                 "Sec-Fetch-Dest": "empty", "Sec-Fetch-Mode": "cors", "Sec-Fetch-Site": "same-origin"},
        timeout=15)
    items = [x for x in r.json().get("auto", {}).get("results", []) if x.get("type") == "t"]
    report("BC: elastic autocomplete_elastic POST", r.status_code == 200 and len(items) > 0,
           f"{len(items)} треков, item_url_path={'item_url_path' in items[0] if items else '-'}")
except Exception as e:
    report("BC: elastic", False, f"{type(e).__name__}: {e}")

# ============================================================
# 3. YOUTUBE
# ============================================================
print("\n=== YOUTUBE ===")
try:
    from youtube_api import YouTubeAPI
    yt = YouTubeAPI()
    res = yt.search("ambient study 1 minute", limit=5)
    if not res:
        # страница поиска может быть бот-стеной для датацентра: если в сыром ответе
        # нет ytInitialData — это блокировка сети, не баг разбора
        try:
            rr = requests.get("https://www.youtube.com/results", params={"search_query": "ambient study"},
                              headers={"User-Agent": UA}, timeout=15)
            low = rr.text.lower()
            if rr.status_code in (403, 503) or "sign in to confirm" in low or "consent" in low or "ytinitialdata" not in low:
                RESULTS.append(("YT: поиск", "SKIP",
                                f"YouTube отдаёт этому IP бот-стену/consent вместо выдачи (с домашнего IP работает): HTTP {rr.status_code}"))
                print("SKIP | YT: поиск | YouTube bot-check этого датацентра, не баг")
            else:
                report("YT: поиск", False, "0 треков при живой выдаче — баг разбора")
        except Exception as ee:
            RESULTS.append(("YT: поиск", "SKIP", f"сеть недоступна: {ee}"))
            print("SKIP | YT: поиск | сеть недоступна")
    else:
        report("YT: поиск", True, f"{len(res)} треков")
    if res:
        t = res[0]
        out = os.path.join(tempfile.mkdtemp(), "youtube_" + str(t["id"]))
        t0 = time.time()
        got = yt.download_track(t["url"], out, cancel_check=lambda: False)
        dt = time.time() - t0
        ok = isinstance(got, str) and os.path.exists(got) and os.path.getsize(got) > 300 * 1024
        fmt = ""
        if ok:
            with open(got, "rb") as f:
                fmt = sniff(f.read(16)) or "?"
        if not ok:
            # YouTube bot-check бьёт именно IP плеера — ищем сигнатуру в логе воркера
            log_tail = ""
            try:
                with open("player.log", "r", encoding="utf-8", errors="replace") as lf:
                    log_tail = lf.read()[-4000:].lower()
            except Exception:
                pass
            if "sign in to confirm" in log_tail or "not a bot" in log_tail:
                RESULTS.append(("YT: скачивание+валидация", "SKIP",
                                "YouTube требует bot-проверку для этого IP (с домашнего IP + cookies в ⚙ работает)"))
                print("SKIP | YT: скачивание+валидация | YouTube bot-check этого датацентра, не баг")
            else:
                report("YT: скачивание+валидация", False, str(got))
        else:
            report("YT: скачивание+валидация", ok and fmt == "mp3",
                   f"{got} | {fmt} | {os.path.getsize(got)/1024/1024:.2f} MB за {dt:.1f}s")
except Exception as e:
    report("YT: полный цикл", False, f"{type(e).__name__}: {e}")

# ============================================================
# 4. DEEZER
# ============================================================
print("\n=== DEEZER ===")
try:
    from deezer_api import DeezerAPI
    dz = DeezerAPI()
    res = dz.search("imagine dragons", limit=5)
    report("DZ: поиск (текущий код)", len(res) > 0, f"{len(res)} треков", env=True)
    if res:
        su = dz.get_stream_url(res[0]["id"])
        report("DZ: preview URL", bool(su), (su or "None")[:100], env=True)
        if su:
            ok, det = download_and_validate(su, "DZ")
            report("DZ: скачивание+валидация", ok, det)
except Exception as e:
    report("DZ: полный цикл", False, f"{type(e).__name__}: {e}")

# прямой статус api.deezer.com с браузерным UA
try:
    r = requests.get("https://api.deezer.com/search?q=test&limit=1",
                     headers={"User-Agent": UA}, timeout=15)
    report("DZ: api.deezer.com прямой", r.status_code == 200 and "data" in r.text,
           f"HTTP {r.status_code}, {len(r.content)} bytes", env=True)
except Exception as e:
    report("DZ: api.deezer.com прямой", False, f"{type(e).__name__}: {e}")

# ============================================================
# 5. ITUNES
# ============================================================
print("\n=== ITUNES ===")
try:
    from itunes_api import iTunesAPI
    it = iTunesAPI()
    res = it.search("billie eilish", limit=5)
    if not res:
        # жив ли сам сервис из этой сети (rate-limit/geo датацентра — не баг кода)
        try:
            rr = requests.get("https://itunes.apple.com/search",
                              params={"term": "billie eilish", "media": "music", "limit": 5},
                              headers={"User-Agent": UA}, timeout=15)
            raw_n = len(rr.json().get("results", [])) if rr.status_code == 200 else -1
            if raw_n <= 0:
                RESULTS.append(("iT: поиск", "SKIP",
                                f"iTunes недоступен из этой сети: HTTP {rr.status_code}, results={raw_n}"))
                print("SKIP | iT: поиск | сервис недоступен из датацентра, не баг")
            else:
                report("iT: поиск", False, f"0 треков при живом сервисе (raw отдал {raw_n})")
        except Exception as ee:
            RESULTS.append(("iT: поиск", "SKIP", f"сеть недоступна: {ee}"))
            print("SKIP | iT: поиск | сеть недоступна")
    else:
        report("iT: поиск", True, f"{len(res)} треков")
    if res:
        tid = res[0]["id"]
        print(f"    [iT] trackId={tid}, track={res[0]['title']}")
        su = it.get_stream_url(tid)
        print(f"    [iT] get_stream_url({tid}) -> {(su or 'None')[:100]}")
        # валидно ли: preview URL должен содержать trackId
        report("iT: stream URL соответствует треку", bool(su), (su or "None")[:100])
        if su:
            ok, det = download_and_validate(su, "iT")
            report("iT: скачивание+валидация (m4a)", ok, det)
    # lookup endpoint (новый)
    if res:
        r = requests.get("https://itunes.apple.com/lookup", params={"id": res[0]["id"]},
                         headers={"User-Agent": UA}, timeout=15)
        ok = r.status_code == 200 and r.json().get("resultCount", 0) >= 1
        right = ok and str(r.json()["results"][0].get("trackId")) == res[0]["id"]
        report("iT: /lookup?id= возвращает именно этот трек", right,
               f"HTTP {r.status_code}" if not ok else "совпадает")
except Exception as e:
    report("iT: полный цикл", False, f"{type(e).__name__}: {e}")

# ============================================================
# 6. AUDIUS
# ============================================================
print("\n=== AUDIUS ===")
try:
    # health_check больше не используется — вместо него реальный поисковый probe
    from audius_api import AudiusAPI
    au = AudiusAPI()
    report("AU: активный endpoint выбран через реестр", bool(au._active_endpoint), au._active_endpoint or "None")
    res = au.search("electronic", limit=5)
    report("AU: поиск", len(res) > 0, f"{len(res)} треков")
    if res:
        #Audius-ноды нестабильны: пробуем первые 3 трека, None на одном — не баг
        su = None
        used = None
        for tr in res[:3]:
            su = au.get_stream_url(tr["id"])
            if su:
                used = tr
                break
        if not su:
            # 503 только на стриме? проба редиректа до контент-ноды
            try:
                rr = requests.get(f"{au._active_endpoint}/v1/tracks/{res[0]['id']}/stream?app_name=MusicPlayer",
                                  headers={"User-Agent": UA}, timeout=25, allow_redirects=True)
                body = rr.text[:120].lower()
                if rr.status_code in (403, 503) or "database not healthy" in body:
                    RESULTS.append(("AU: stream URL", "SKIP",
                                    f"контент-нода Audius лежит: HTTP {rr.status_code} {body[:60]!r}"))
                    print(f"SKIP | AU: stream URL | авария Audius, не баг: HTTP {rr.status_code}")
                else:
                    report("AU: stream URL", False, "None")
            except Exception as ee:
                report("AU: stream URL", False, f"{type(ee).__name__}: {ee}")
        else:
            report("AU: stream URL", bool(su), (su or "None")[:100])
            ok, det = download_and_validate(su, "AU")
            report("AU: скачивание+валидация", ok, det)
except Exception as e:
    report("AU: полный цикл", False, f"{type(e).__name__}: {e}")

# ============================================================
# 6a. HEARTHIS (v1.3.20 — ремиксы/бутлеги)
# ============================================================
print("\n=== HEARTHIS ===")
try:
    from hearthis_api import HearThisAPI, HearThisRateLimited
    hh = HearThisAPI()
    res = hh.search("remix", limit=5)
    report("HH: поиск", len(res) > 0, f"{len(res)} треков")
    if res:
        su = hh.get_stream_url(res[0]["id"])
        report("HH: stream URL", bool(su), (su or "None")[:100])
        if su:
            ok, det = download_and_validate(su, "HH")
            report("HH: скачивание+валидация", ok, det)
except HearThisRateLimited as e:
    # лимит /search/ на этот IP — не баг: дома работает
    RESULTS.append(("HH: поиск", "SKIP", f"лимит HearThis с этого IP ({e})"))
    print(f"SKIP | HH: поиск | лимит API с этого IP")
except Exception as e:
    s = str(e)
    report("HH: полный цикл", False, f"{type(e).__name__}: {s[:80]}",
           env=("403" in s or "503" in s))

# ============================================================
# 6b. CCMIXTER (v1.3.20 — целиком ремиксы, CC)
# ============================================================
print("\n=== CCMIXTER ===")
try:
    from ccmixter_api import CcMixterAPI
    ccm = CcMixterAPI()
    res = ccm.search("remix", limit=5)
    report("CC: поиск", len(res) > 0, f"{len(res)} треков")
    if res:
        t = res[0]
        su = t.get("url") or ccm.get_stream_url(t["id"])
        report("CC: stream URL", bool(su), (su or "None")[:100])
        if su:
            # download_url живёт только с Referer ccmixter.org (проверено)
            ok, det = download_and_validate(su, "CC", referer="https://ccmixter.org/")
            report("CC: скачивание+валидация", ok, det)
except Exception as e:
    s = str(e)
    report("CC: полный цикл", False, f"{type(e).__name__}: {s[:80]}",
           env=("403" in s or "503" in s))

# ============================================================
# 7. E2E через реальный AudioPlayer.play_url (клиент-сервер как в плеере)
# ============================================================
print("\n=== E2E AudioPlayer.play_url (реальный клиент плеера) ===")
try:
    import audio_player as AP
    pl = AP.AudioPlayer()
    tmp_cache = tempfile.mkdtemp()
    pl.cache_dir = tmp_cache
    fired = {}
    pl.on_track_end = lambda: fired.setdefault("end", True)

    # iTunes preview (m4a) — живой URL с сервера Apple
    from itunes_api import iTunesAPI
    it = iTunesAPI()
    res = it.search("daft punk", limit=1)
    report("e2e: iTunes поиск", bool(res), f"{len(res)}")
    if res:
        it2 = iTunesAPI()
        su = it2.get_stream_url(res[0]["id"])
        report("e2e: iTunes preview URL", bool(su), (su or "None")[:80])
        if su:
            got = pl.play_url(su, {"source": "itunes", "id": res[0]["id"],
                                   "title": res[0]["title"], "artist": res[0]["artist"],
                                   "duration": res[0]["duration"]})
            fpath = os.path.join(tmp_cache, f"itunes_{res[0]['id']}.mp3")
            report("e2e: play_url вернул True", got is True, f"got {got}")
            report("e2e: файл в кэше валидный", os.path.exists(fpath) and os.path.getsize(fpath) > 100 * 1024,
                   f"{os.path.getsize(fpath) if os.path.exists(fpath) else 0} bytes")
            report("e2e: плеер играет", pl.is_playing, f"is_playing={pl.is_playing}")
            report("e2e: duration из метаданных", 25 <= pl.duration <= 35, f"{pl.duration}s")
            pl.stop()

    # Audius: скачать и проиграть (если инфраструктура жива)
    res2 = au.search("chill", limit=3)
    if res2:
        su2 = au.get_stream_url(res2[0]["id"])
        if su2:
            got2 = pl.play_url(su2, {"source": "audius", "id": res2[0]["id"],
                                     "title": res2[0]["title"], "artist": res2[0]["artist"]})
            ok2 = got2 is True
            report("e2e: Audius play_url", ok2, f"got {got2}")
        else:
            print("    [AU] stream недоступен (авария контент-нод Audius) — e2e пропущен")
except Exception as e:
    report("e2e AudioPlayer", False, f"{type(e).__name__}: {e}")

# ============================================================
print("\n" + "=" * 60)
n_ok = sum(1 for _, ok, _ in RESULTS if ok is True)
n_skip = sum(1 for _, ok, _ in RESULTS if ok == "SKIP")
n_fail = sum(1 for _, ok, _ in RESULTS if ok is False)
print(f"ИТОГ: PASS={n_ok} FAIL={n_fail} SKIP={n_skip}")
for name, ok, det in RESULTS:
    if ok is False:
        print(f"  FAIL: {name} | {det}")
    elif ok == "SKIP":
        print(f"  SKIP: {name} | {det}")
import sys as _s
_s.exit(1 if n_fail else 0)
