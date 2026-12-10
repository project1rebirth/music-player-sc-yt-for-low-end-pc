"""
Unit-тесты метаданных v1.3.11 (без сети): моки API + логика плеера.
Запуск: python3 scripts/test_metadata_units.py
"""
import os
import sys
import tempfile

MUSIC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, MUSIC)
os.chdir(MUSIC)

import requests
import favorites_manager as fm
from itunes_api import iTunesAPI
from soundcloud_api import SoundCloudAPI
from audius_api import AudiusAPI

FAILS = []


def check(name, cond, extra=""):
    status = "OK  " if cond else "FAIL"
    print(f"[{status}] {name}" + (f"  ({extra})" if extra and not cond else ""))
    if not cond:
        FAILS.append(name)


# ============================================================
# 1. iTunes: год и жанр больше не теряются
# ============================================================
class FakeResp:
    def __init__(self, obj):
        self._obj = obj

    def json(self):
        return self._obj


ITUNES_PAYLOAD = {
    "results": [{
        "trackId": 123,
        "trackName": "One More Time",
        "artistName": "Daft Punk",
        "collectionName": "Discovery",
        "releaseDate": "2001-03-07T07:00:00Z",
        "primaryGenreName": "Electronic",
        "trackTimeMillis": 320000,
        "artworkUrl100": "https://x/100x100bb.jpg",
        "previewUrl": "https://x/preview.m4a",
    }]
}

it = iTunesAPI()
it._fetch = lambda params: ITUNES_PAYLOAD
res = it.search("daft punk one more time", limit=1)
check("iTunes search: трек найден", len(res) == 1)
check("iTunes search: year из releaseDate", res[0].get("year") == "2001", str(res[0].get("year")))
check("iTunes search: genre из primaryGenreName", res[0].get("genre") == "Electronic", str(res[0].get("genre")))
check("iTunes search: album сохранён", res[0].get("album") == "Discovery")

meta = it.get_metadata("Daft Punk", "One More Time")
check("iTunes get_metadata: year", meta and meta.get("year") == "2001", str(meta))
check("iTunes get_metadata: genre", meta and meta.get("genre") == "Electronic", str(meta))


# ============================================================
# 2. SoundCloud: genre из выдачи
# ============================================================
def _sc_stub(self):
    self.client_id = "fake_client_id"
    self.s = requests.Session()


SoundCloudAPI._init_client_id = _sc_stub

sc = SoundCloudAPI()
SC_PAYLOAD = {"collection": [{
    "kind": "track", "id": 42, "title": "Test Track",
    "user": {"username": "Test Artist"},
    "genre": "Techno", "duration": 123000,
    "artwork_url": "https://a-v2.sndcdn.com/art.jpg-large",
}]}


class FakeRequestsResp:
    def __init__(self, obj):
        self._obj = obj

    def json(self):
        return self._obj

    def raise_for_status(self):
        pass


sc.s.get = lambda *a, **k: FakeRequestsResp(SC_PAYLOAD)
tracks = sc.search("techno", limit=5)
check("SC search: трек найден", len(tracks) == 1)
check("SC search: genre", tracks[0].get("genre") == "Techno", str(tracks[0].get("genre")))

rel = sc.get_related(42, limit=3)
check("SC related: genre", rel and rel[0].get("genre") == "Techno", str(rel))


# ============================================================
# 3. Audius: genre + year из выдачи
# ============================================================
def _au_stub(self):
    self._active_endpoint = None


AudiusAPI._select_endpoint = _au_stub

au = AudiusAPI()
AU_PAYLOAD = {"data": [{
    "id": "au1", "title": "Audius Track",
    "user": {"name": "AU Artist"},
    "genre": "House", "release_date": "2022-05-01T00:00:00Z",
    "duration": 200, "artwork": {"480x480": "https://au/img.jpg"},
}]}
au._request = lambda path, params=None: AU_PAYLOAD
au_tracks = au.search("house", limit=5)
check("Audius search: трек найден", len(au_tracks) == 1)
check("Audius search: genre", au_tracks[0].get("genre") == "House", str(au_tracks[0].get("genre")))
check("Audius search: year из release_date", au_tracks[0].get("year") == "2022", str(au_tracks[0].get("year")))


# ============================================================
# 4. Избранное: genre/year сохраняются (в tmp, не трогаем favorites.json)
# ============================================================
tmpdir = tempfile.mkdtemp()
fm.FAVORITES_FILE = os.path.join(tmpdir, "favorites.json")
fm.FAVORITES_BACKUP = os.path.join(tmpdir, "favorites.json.bak")

mgr = fm.FavoritesManager()
track = {
    "id": "777", "source": "soundcloud", "title": "Keep Me", "artist": "Someone",
    "album": "LP", "genre": "Drum & Bass", "year": "2024",
    "duration": 213000, "duration_str": "3:33", "artwork_url": "",
}
check("favorites: add вернул True", mgr.add(track))
saved = mgr.get_all()[0]
check("favorites: genre сохранён", saved.get("genre") == "Drum & Bass", str(saved.get("genre")))
check("favorites: year сохранён", saved.get("year") == "2024", str(saved.get("year")))
check("favorites: album сохранён", saved.get("album") == "LP")

# и после перезагрузки из файла
mgr2 = fm.FavoritesManager()
saved2 = mgr2.get_all()
check("favorites: genre пережил перезагрузку", saved2 and saved2[0].get("genre") == "Drum & Bass")
mgr.clear()


# ============================================================
# 5. Логика плеера без Tk: merge + строки карточки
# ============================================================
import main as m

dummy = object.__new__(m.MusicPlayer)
dummy.t = lambda key, *a: {"dash": "—"}.get(key, key)

meta = {"tags": [], "album": "", "year": "", "bio": "", "source_used": []}
track2 = {"album": "Discovery", "year": "2001", "genre": "House"}
m.MusicPlayer._merge_track_meta(dummy, meta, track2)
check("merge: album подставлен", meta["album"] == "Discovery")
check("merge: year подставлен", meta["year"] == "2001")
check("merge: genre -> tags", meta["tags"] == ["House"])

meta2 = {"tags": ["Pop"], "album": "X", "year": "", "bio": "", "source_used": []}
m.MusicPlayer._merge_track_meta(dummy, meta2, {"album": "Y", "year": "1999", "genre": "Rock"})
check("merge: не перетирает заполненное", meta2["album"] == "X" and meta2["tags"] == ["Pop"])
check("merge: добирает только пустое", meta2["year"] == "1999")

line = m.MusicPlayer._track_meta_line(dummy, {"album": "Discovery", "year": "2001", "genre": "House"})
check("tooltip line: все три части", "Discovery" in line and "2001" in line and "House" in line, line)
check("tooltip line: пусто для пустого", m.MusicPlayer._track_meta_line(dummy, {}) == "")

aline = m.MusicPlayer._artist_line(dummy, {"artist": "Daft Punk", "genre": "House"})
check("artist line: с жанром", aline == "Daft Punk  •  House", aline)
aline2 = m.MusicPlayer._artist_line(dummy, {"artist": "Daft Punk"})
check("artist line: без жанра — без хвоста", aline2 == "Daft Punk", aline2)

check("src_badges(): 8 источников", len(m.src_badges()) == 8)
check("src_badges(): цвета из ТЕКУЩЕЙ палитры",
      m.src_badges()["bandcamp"][1] == m.COLORS["accent_bc"])
check("VERSION актуальна", m.VERSION.startswith("1.3."), m.VERSION)

ds = m.MusicPlayer._track_duration_str(dummy, {"duration": 300000, "duration_str": ""})
check("duration: ms -> 5:00", ds == "5:00", ds)
ds2 = m.MusicPlayer._track_duration_str(dummy, {"duration": 90, "duration_str": ""})
check("duration: sec -> 1:30", ds2 == "1:30", ds2)
ds3 = m.MusicPlayer._track_duration_str(dummy, {"duration_str": "2:22"})
check("duration: duration_str приоритет", ds3 == "2:22", ds3)

# ============================================================
# 6. Wikipedia: 404 «артиста нет в вики» — не ошибка, без ретрая (v1.3.23)
# ============================================================
import urllib.error
from unittest import mock
import metadata_api as md


def _http_err(code):
    return urllib.error.HTTPError("https://ru.wikipedia.org/wiki/x", code, "Err", None, None)


md.META_CACHE._cache.clear()
wiki = md.WikipediaAPI()
calls, sleeps, errs = [], [], []


def _fake_404(req, timeout=10):
    calls.append(req.full_url)
    raise _http_err(404)


with mock.patch("urllib.request.urlopen", side_effect=_fake_404), \
     mock.patch("time.sleep", side_effect=lambda s: sleeps.append(s)), \
     mock.patch.object(md, "log_error", side_effect=lambda *a, **k: errs.append(a)):
    res = wiki.get_summary("Ghost Artist Xyz", lang="ru")

check("wiki 404: пустая био без исключения", res == "")
check("wiki 404: ровно 2 запроса (ru+en, без ретрая)", len(calls) == 2, str(len(calls)))
check("wiki 404: без пауз", sleeps == [], str(sleeps))
check("wiki 404: без [ERROR] в логе", errs == [], str(errs))
check("wiki 404: закэширован", md.META_CACHE.get("wiki_ru_ghost artist xyz") == "")
with mock.patch("urllib.request.urlopen", side_effect=AssertionError("404 должен браться из кэша")):
    res2 = wiki.get_summary("Ghost Artist Xyz", lang="ru")
check("wiki 404: повтор из кэша, сеть не дёргается", res2 == "")

# 500 — настоящая сетевая беда: как и раньше, ретраится и логируется
md.META_CACHE._cache.clear()
calls5, sleeps5 = [], []


def _fake_500(req, timeout=10):
    calls5.append(req.full_url)
    raise _http_err(500)


with mock.patch("urllib.request.urlopen", side_effect=_fake_500), \
     mock.patch("time.sleep", side_effect=lambda s: sleeps5.append(s)):
    res5 = wiki.get_summary("Ghost Artist Xyz", lang="ru")

check("wiki 500: пусто без исключения", res5 == "")
check("wiki 500: ретраи работают (2 языка x 2 попытки)", len(calls5) == 4, str(len(calls5)))
check("wiki 500: паузы между ретраями", len(sleeps5) == 2, str(len(sleeps5)))
check("wiki 500: не кэшируется (сеть может ожить)",
      md.META_CACHE.get("wiki_ru_ghost artist xyz") is None)

print()
if FAILS:
    print(f"ПРОВАЛЕНО: {len(FAILS)} -> {FAILS}")
    sys.exit(1)
print("ВСЕ UNIT-ТЕСТЫ ПРОЙДЕНЫ")
