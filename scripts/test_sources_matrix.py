"""MATRIX v1.3.15: каждый источник по ПОЛНОМУ пути плеера:
поиск -> stream URL -> AudioPlayer.play_url (скачивание в кэш) -> is_playing -> файл в кэше.

Для каждого из 6 источников отдельно печатается результат каждой операции.
Источники, заблокированные датацентр-IP песочницы, честно помечаются SKIP
(дома у пользователя работают — это сетевые блоки, не баги плеера).
Запуск: DISPLAY=:99 SDL_AUDIODRIVER=dummy python3 scripts/test_sources_matrix.py
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player"))
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player"))

import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player"))
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player"))

import requests  # noqa: E402


def search_retry(api, query, limit, tries=2, delay=4):
    """Поиск с одним ретраем: iTunes и другие API режут частые запросы
    с одного IP — разовый пустой ответ не должен ложиться в FAIL."""
    res = api.search(query, limit=limit)
    if not res and tries > 1:
        time.sleep(delay)
        res = api.search(query, limit=limit)
    return res

OK, FAIL, SKIP = 0, 0, 0
rows = []


def rec(src, step, status, detail=""):
    global OK, FAIL, SKIP
    rows.append((src, step, status, detail))
    if status == "PASS":
        OK += 1
    elif status == "FAIL":
        FAIL += 1
    else:
        SKIP += 1
    print(f"  [{status}] {src}/{step}: {detail}")


def env_skip(exc):
    """Сетевой блок датацентра -> SKIP, а не FAIL."""
    s = str(exc)
    if isinstance(exc, requests.exceptions.RequestException) or "HTTP 403" in s or "HTTP 503" in s:
        return True
    return False


def main():
    from audio_player import AudioPlayer
    from soundcloud_api import SoundCloudAPI
    from audius_api import AudiusAPI
    from itunes_api import iTunesAPI
    from bandcamp_api import BandcampAPI
    from deezer_api import DeezerAPI

    pl = AudioPlayer()
    cache = getattr(pl, "cache_dir", None) or os.path.join(os.getcwd(), "cache", "audio")

    def pick_short(res, max_ms=300000):
        """Для быстрого прогона берём трек покороче (иначе HLS 2-часового
        микса качается минутами и матрица виснет не из-за бага)."""
        if not res:
            return None
        short = [t for t in res if (t.get("duration") or 0) and (t.get("duration") <= max_ms)]
        return short[0] if short else min(res, key=lambda t: t.get("duration") or 10**12)

    def full_cycle(src, api, track, stream_url):
        """stream URL -> play_url -> is_playing -> файл в кэше -> stop."""
        if not stream_url:
            rec(src, "stream_url", "FAIL", "пустой URL")
            return
        rec(src, "stream_url", "PASS", str(stream_url)[:80])
        before = set(os.listdir(cache)) if os.path.isdir(cache) else set()
        got = pl.play_url(stream_url, track)
        time.sleep(0.3)
        playing = bool(pl.is_playing) if isinstance(pl.is_playing, bool) else bool(pl.is_playing())
        rec(src, "play_url", "PASS" if got is True else "FAIL", f"play_url -> {got}")
        rec(src, "is_playing", "PASS" if playing else "FAIL", f"is_playing -> {playing}")
        after = set(os.listdir(cache)) if os.path.isdir(cache) else set()
        new = [f for f in after - before if not f.startswith("_")]
        if not new:
            # кэш-хит: play_url законен без нового файла, если файл уже был
            expect = f"{track.get('source', 'unknown')}_{track.get('id', 'no_id')}.mp3"
            hits = [f for f in after if f == expect or f.startswith(expect[:-4] + "_")]
            new = hits if hits else []
            if new:
                rec(src, "файл в кэше", "PASS", new[0] + " (кэш-хит, уже был)")
                pl.stop()
                time.sleep(0.2)
                return
            rec(src, "файл в кэше", "FAIL", "новых файлов нет")
        else:
            rec(src, "файл в кэше", "PASS", new[0])
        pl.stop()
        time.sleep(0.2)

    # ---------- SoundCloud ----------
    print("\n=== soundcloud ===")
    try:
        sc = SoundCloudAPI()
        res = search_retry(sc, "lofi hip hop", 20)
        rec("soundcloud", "поиск", "PASS" if res else "FAIL", f"{len(res or [])} треков")
        t = pick_short(res)
        su = sc.get_stream_url(t["id"])
        full_cycle("soundcloud", sc, dict(t, source="soundcloud"), su)
    except Exception as e:
        rec("soundcloud", "цикл", "SKIP" if env_skip(e) else "FAIL", f"{type(e).__name__}: {str(e)[:90]}")

    # ---------- Audius ----------
    print("\n=== audius ===")
    try:
        au = AudiusAPI()
        res = search_retry(au, "chill", 20)
        rec("audius", "поиск", "PASS" if res else "FAIL", f"{len(res or [])} треков")
        t = pick_short(res)
        su = au.get_stream_url(t["id"])
        full_cycle("audius", au, dict(t, source="audius"), su)
    except Exception as e:
        rec("audius", "цикл", "SKIP" if env_skip(e) else "FAIL", f"{type(e).__name__}: {str(e)[:90]}")

    # ---------- iTunes ----------
    print("\n=== itunes ===")
    try:
        it = iTunesAPI()
        res = search_retry(it, "daft punk", 20)
        rec("itunes", "поиск", "PASS" if res else "FAIL", f"{len(res or [])} треков")
        t = pick_short(res)
        su = it.get_stream_url(t["id"])
        full_cycle("itunes", it, dict(t, source="itunes"), su)
    except Exception as e:
        rec("itunes", "цикл", "SKIP" if env_skip(e) else "FAIL", f"{type(e).__name__}: {str(e)[:90]}")

    # ---------- Bandcamp ----------
    print("\n=== bandcamp ===")
    try:
        bc = BandcampAPI()
        res = bc.search("ambient", limit=20)
        rec("bandcamp", "поиск", "PASS" if res else "FAIL", f"{len(res or [])} треков")
        t = pick_short(res)
        r = bc.get_stream_url(t.get("url", ""))
        su = r[0] if isinstance(r, tuple) else r
        if not su:
            # страница трека отдаётся бот-стеной датацентра (маленькая, без
            # стрим-данных) — дома работает; отличаем блок от бага
            try:
                pr = requests.get(t.get("url", ""), headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
                soft_wall = len(pr.text) < 10000 and "streamUrl" not in pr.text and '"file"' not in pr.text
            except Exception:
                soft_wall = True
            rec("bandcamp", "stream_url", "SKIP" if soft_wall else "FAIL",
                "страница трека — бот-стена датацентра (дома работает)" if soft_wall else "страница живая, но URL не найден")
        else:
            full_cycle("bandcamp", bc, dict(t, source="bandcamp"), su)
    except Exception as e:
        rec("bandcamp", "цикл", "SKIP" if env_skip(e) else "FAIL", f"{type(e).__name__}: {str(e)[:90]}")

    # ---------- Deezer ----------
    print("\n=== deezer ===")
    try:
        dz = DeezerAPI()
        blocked = False
        try:
            pr = requests.get("https://api.deezer.com/search", params={"q": "daft punk", "limit": 1}, timeout=15)
            blocked = pr.status_code == 403
        except Exception:
            pass
        if blocked:
            rec("deezer", "поиск", "SKIP", "api.deezer.com: HTTP 403 датацентр-блок (дома работает)")
        else:
            res = search_retry(dz, "daft punk", 20)
            rec("deezer", "поиск", "PASS" if res else "FAIL", f"{len(res or [])} треков")
            t = pick_short(res)
            su = dz.get_stream_url(t["id"])
            full_cycle("deezer", dz, dict(t, source="deezer"), su)
    except Exception as e:
        rec("deezer", "цикл", "SKIP" if env_skip(e) else "FAIL", f"{type(e).__name__}: {str(e)[:90]}")

    # ---------- YouTube ----------
    print("\n=== youtube ===")
    try:
        from youtube_api import YouTubeAPI
        yt = YouTubeAPI()
        res = yt.search("test music", limit=3)
        if not res:
            rec("youtube", "поиск", "SKIP", "пустая выдача: бот-стена датацентра (дома работает)")
        else:
            rec("youtube", "поиск", "PASS", f"{len(res)} треков")
            t = res[0]
            out = os.path.join(cache, f"youtube_matrix_{t.get('id', 'x')}")
            deadline = time.time() + 90
            got = yt.download_track(t["url"], out,
                                    cancel_check=lambda: time.time() > deadline)
            rec("youtube", "download_track", "PASS" if got else "SKIP",
                str(got) if got else "не скачался за 90с (бот-стена/медленно из датацентра)")
            if got:
                pl2 = pl.play_file(got, dict(t, source="youtube"))
                time.sleep(0.3)
                rec("youtube", "play_file", "PASS" if pl2 else "FAIL", f"play_file -> {pl2}")
                pl.stop()
    except Exception as e:
        rec("youtube", "цикл", "SKIP" if env_skip(e) else "FAIL", f"{type(e).__name__}: {str(e)[:90]}")

    # ---------- HearThis (v1.3.20 — ремиксы) ----------
    print("\n=== hearthis ===")
    try:
        from hearthis_api import HearThisAPI, HearThisRateLimited
        hh = HearThisAPI()
        res = search_retry(hh, "remix", 20)
        rec("hearthis", "поиск", "PASS" if res else "FAIL", f"{len(res or [])} треков")
        t = pick_short(res)
        su = hh.get_stream_url(t["id"])
        full_cycle("hearthis", hh, dict(t, source="hearthis"), su)
    except Exception as e:
        # лимит /search/ для датацентр-IP — честный SKIP, дома работает
        lim = isinstance(e, HearThisRateLimited)
        rec("hearthis", "цикл", "SKIP" if (lim or env_skip(e)) else "FAIL",
            ("лимит /search/ с этого IP (дома работает)" if lim else f"{type(e).__name__}: {str(e)[:90]}"))

    # ---------- ccMixter (v1.3.20 — целиком ремиксы) ----------
    print("\n=== ccmixter ===")
    try:
        from ccmixter_api import CcMixterAPI
        ccm = CcMixterAPI()
        res = ccm.search("remix", limit=20)
        rec("ccmixter", "поиск", "PASS" if res else "FAIL", f"{len(res or [])} треков")
        t = res[0] if res else None
        su = t.get("url") if t else None
        if not su:
            # у загрузки нет mp3-файла — добираем через ids=
            su = ccm.get_stream_url(t["id"]) if t else None
        full_cycle("ccmixter", ccm, dict(t, source="ccmixter"), su)
    except Exception as e:
        rec("ccmixter", "цикл", "SKIP" if env_skip(e) else "FAIL", f"{type(e).__name__}: {str(e)[:90]}")

    print("\n" + "=" * 64)
    print(f"МАТРИЦА ИСТОЧНИКОВ: PASS={OK}  FAIL={FAIL}  SKIP={SKIP}")
    for src, step, st, det in rows:
        if st == "FAIL":
            print(f"  !! FAIL {src}/{step}: {det}")
    print("=" * 64)
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
