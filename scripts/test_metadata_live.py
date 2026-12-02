"""
Живая проверка метаданных у реальных API (нужен интернет).
Запуск: python3 scripts/test_metadata_live.py
"""
import sys

sys.path.insert(0, "/home/z/my-project/music_player")

FAILS = []


def check(name, cond, extra=""):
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
    check("Deezer: выдача не пуста", bool(res))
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
    check("Wikipedia: био получено", bool(bio), (bio or "")[:80])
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
    check("fetch: био собрано", bool(meta.get("bio")))
    print(f"       fetch: tags={meta.get('tags')} year={meta.get('year')} album={meta.get('album')} src={meta.get('source_used')}")
except Exception as e:
    check("MetadataFetcher live", False, repr(e))

print()
if FAILS:
    print(f"ПРОВАЛЕНО: {FAILS}")
    sys.exit(1)
print("ЖИВЫЕ ПРОВЕРКИ ПРОЙДЕНЫ")
