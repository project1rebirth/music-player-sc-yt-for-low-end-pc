"""
Живая проверка метаданных у реальных API (нужен интернет).
Запуск: python3 scripts/test_metadata_live.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player"))

FAILS = []
SKIPS = []

# Сетевые блоки этой сети (не баг клиента): Deezer режет датацентр (Akamai 403),
# Wikimedia душит 429/403 "Too Many Requests".
ENV_SIGNS = ("access denied", "too many requests", "too many reqs", "429", "403")


def check(name, cond, extra=""):
    if not cond and extra and any(s in str(extra).lower() for s in ENV_SIGNS):
        SKIPS.append(f"{name} | сеть: {extra}")
        print(f"[SKIP] {name}  -> блок/лимит этой сети, не баг: {extra}")
        return
    print(f"[{'OK  ' if cond else 'FAIL'}] {name}" + (f"  -> {extra}" if extra else ""))
    if not cond:
        FAILS.append(name)


# --- iTunes: год и жанр в живой выдаче ---
from itunes_api import iTunesAPI

try:
    it = iTunesAPI()
    res = it.search("daft punk one more time", limit=3)
    check("iTunes: выдача не пуста", bool(res))
    if res:
        t = res[0]
        check("iTunes: альбом в выдаче", bool(t.get("album")), t.get("album"))
        check("iTunes: год в выдаче (releaseDate)", bool(t.get("year")), t.get("year"))
        check("iTunes: жанр в выдаче (primaryGenreName)", bool(t.get("genre")), t.get("genre"))
        print(f"       iTunes: {t.get('artist')} — {t.get('title')} | {t.get('album')} | {t.get('year')} | {t.get('genre')}")
        meta = it.get_metadata("Daft Punk", "One More Time")
        check("iTunes get_metadata: год", bool(meta and meta.get("year")), str(meta and meta.get("year")))
        check("iTunes get_metadata: жанр", bool(meta and meta.get("genre")), str(meta and meta.get("genre")))
except Exception as e:
    check("iTunes live", False, repr(e))

# --- Deezer: альбом в выдаче ---
from deezer_api import DeezerAPI

try:
    dz = DeezerAPI()
    res = dz.search("daft punk get lucky", limit=3)
    if res:
        check("Deezer: выдача не пуста", True, f"{len(res)} треков")
    else:
        import requests as _rq
        pr = _rq.get("https://api.deezer.com/search?q=test&limit=1",
                     headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        check("Deezer: выдача не пуста", False, f"HTTP {pr.status_code} от api.deezer.com")
    if res:
        t = res[0]
        check("Deezer: альбом в выдаче", bool(t.get("album")), t.get("album"))
        print(f"       Deezer: {t.get('artist')} — {t.get('title')} | {t.get('album')}")
except Exception as e:
    check("Deezer live", False, repr(e))

# --- SoundCloud: genre в выдаче (client_id может не спарситься — это не падение теста) ---
from soundcloud_api import SoundCloudAPI

try:
    sc = SoundCloudAPI()
    if sc.client_id:
        res = sc.search("camelphat cola", limit=5)
        check("SoundCloud: выдача не пуста", bool(res))
        if res:
            genres = [t.get("genre") for t in res]
            check("SoundCloud: поле genre присутствует", all("genre" in t for t in res), str(genres))
            print(f"       SC genres: {genres}")
    else:
        print("[SKIP] SoundCloud: client_id не получен (нужен свой в настройках)")
except Exception as e:
    check("SoundCloud live", False, repr(e))

# --- Audius: genre/year в выдаче ---
from audius_api import AudiusAPI

try:
    au = AudiusAPI()
    res = au.search("nina kraviz", limit=5)
    check("Audius: выдача не пуста", bool(res))
    if res:
        check("Audius: поле genre присутствует", all("genre" in t for t in res))
        check("Audius: поле year присутствует", all("year" in t for t in res))
        print(f"       Audius: {res[0].get('artist')} — {res[0].get('title')} | {res[0].get('genre')} | {res[0].get('year')}")
except Exception as e:
    check("Audius live", False, repr(e))

# --- Wikipedia: био живая ---
from metadata_api import WikipediaAPI

try:
    wiki = WikipediaAPI()
    bio = wiki.get_summary("Daft Punk", lang="ru")
    if bio:
        check("Wikipedia: био получено", True, bio[:80])
    else:
        import requests as _rq
        pr = _rq.get("https://ru.wikipedia.org/api/rest_v1/page/summary/Daft_Punk",
                     headers={"User-Agent": "MusicPlayer/1.0 (test)"}, timeout=10)
        check("Wikipedia: био получено", bool(bio), f"HTTP {pr.status_code} от Wikipedia")
except Exception as e:
    check("Wikipedia live", False, repr(e))

# --- Полный фетч: карточка получит всё вместе ---
from metadata_api import MetadataFetcher

try:
    mf = MetadataFetcher()
    meta = mf.fetch("Daft Punk", "One More Time", source="auto")
    check("fetch: жанры собраны", bool(meta.get("tags")), str(meta.get("tags")))
    check("fetch: год собран", bool(meta.get("year")), str(meta.get("year")))
    check("fetch: альбом собран", bool(meta.get("album")), str(meta.get("album")))
    check("fetch: обложка собрана", bool(meta.get("album_image")))
    if meta.get("bio"):
        check("fetch: био собрано", True, meta.get("bio", "")[:60])
    else:
        import requests as _rq
        pr = _rq.get("https://ru.wikipedia.org/api/rest_v1/page/summary/Daft_Punk",
                     headers={"User-Agent": "MusicPlayer/1.0 (test)"}, timeout=10)
        check("fetch: био собрано", False, f"HTTP {pr.status_code} от Wikipedia")
    print(f"       fetch: tags={meta.get('tags')} year={meta.get('year')} album={meta.get('album')} src={meta.get('source_used')}")
except Exception as e:
    check("MetadataFetcher live", False, repr(e))

print()
if FAILS:
    print(f"ПРОВАЛЕНО: {FAILS}")
    sys.exit(1)
if SKIPS:
    print(f"ПРОПУЩЕНО (сеть): {len(SKIPS)}")
    for s in SKIPS:
        print(f"  SKIP: {s}")
print("ЖИВЫЕ ПРОВЕРКИ ПРОЙДЕНЫ")
