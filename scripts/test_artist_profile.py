"""
Тесты ПРОФИЛЯ АРТИСТА (v1.3.22).

Часть A (без сети): диспетчер ArtistProfiles — маршрутизация по источнику,
отказы (не поддерживается / нет id / сетевой сбой), фильтрация мусорных
записей; парсинг artist_id в выдаче поиска каждого источника (моки HTTP);
новые методы get_user_tracks/get_artist_tracks/get_artist_top/get_artist_songs
на моках ответов API; live-проверки Audius и YouTube-канала (SKIP без сети).

Часть B (под Xvfb): окно профиля артиста из полного плеера — открытие из
поиска (ПКМ и двойной клик по колонке «Артист»), фоновая загрузка на
инъецированном фейке, заполнение списка, двойной клик = очередь, ПКМ ->
в избранное, перекраска темой, статус для неподдерживаемого источника.

Запуск: DISPLAY=:99 SDL_AUDIODRIVER=dummy python3 scripts/test_artist_profile.py
"""
import os
import sys
import json
import tempfile
import threading
import time

PROJ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, PROJ)
os.chdir(PROJ)
os.environ["SDL_AUDIODRIVER"] = "dummy"

from artist_profile import (ArtistProfiles, SUPPORTED_SOURCES,
                            REASON_UNSUPPORTED, REASON_NO_ID, REASON_ERROR)
import soundcloud_api as SC
import audius_api as AU
import hearthis_api as HT
import deezer_api as DZ
import itunes_api as IT

PASS, FAIL, SKIP = [], [], []


def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS " if cond else "FAIL ") + name + (f" | {extra}" if extra and not cond else ""))


def skip(name, extra=""):
    SKIP.append(name)
    print(f"SKIP {name}" + (f" | {extra}" if extra else ""))


def trk(i, src, artist=None, **kw):
    return {"id": f"{i}", "source": src, "title": f"Track {i}",
            "artist": artist or f"A{i}", "duration": 120000, "duration_str": "2:00",
            "artwork_url": "", **kw}


# ============================================================
# Часть A1: диспетчер (фейковые API)
# ============================================================
print("--- Часть A: диспетчер ---")

class FakeAPI:
    def __init__(self, result=None, fail=False):
        self.result = result if result is not None else [trk(1, "x")]
        self.fail = fail
        self.calls = []

    def method(self, ident, limit=50):
        self.calls.append((ident, limit))
        if self.fail:
            raise RuntimeError("datacenter block")
        return list(self.result)

def make_dispatcher():
    fy = FakeAPI([trk(1, "youtube", artist_id="UCj3Qk532kdxmb6ISv1zTUFg")])
    fs = FakeAPI([trk(2, "soundcloud")])
    fa = FakeAPI([trk(3, "audius")])
    fh = FakeAPI([trk(4, "hearthis")])
    fd = FakeAPI([trk(5, "deezer")])
    fi = FakeAPI([trk(6, "itunes")])
    ap = ArtistProfiles(
        yt_api=type("Y", (), {"get_channel_tracks": fy.method})(),
        sc_api=type("S", (), {"get_user_tracks": fs.method})(),
        au_api=type("A", (), {"get_artist_tracks": fa.method})(),
        hh_api=type("H", (), {"get_user_tracks": fh.method})(),
        dz_api=type("D", (), {"get_artist_top": fd.method})(),
        it_api=type("I", (), {"get_artist_songs": fi.method})(),
    )
    return ap, (fy, fs, fa, fh, fd, fi)

ap, fakes = make_dispatcher()

check("A: поддерживаются 6 источников",
      SUPPORTED_SOURCES == ("youtube", "soundcloud", "audius", "hearthis", "deezer", "itunes"),
      str(SUPPORTED_SOURCES))
for src in SUPPORTED_SOURCES:
    check(f"A: is_supported({src})", ap.is_supported({"source": src, "artist_id": "x"}))
check("A: bandcamp не поддерживается", not ap.is_supported({"source": "bandcamp", "artist_id": 1}))
check("A: ccmixter не поддерживается", not ap.is_supported({"source": "ccmixter", "artist_id": 1}))
check("A: не-словарь -> не поддерживается", not ap.is_supported(None))

routing = [
    ("youtube", "youtube", 0), ("soundcloud", "soundcloud", 1),
    ("audius", "audius", 2), ("hearthis", "hearthis", 3),
    ("deezer", "deezer", 4), ("itunes", "itunes", 5),
]
for src, _, fi in routing:
    tracks, reason = ap.get_tracks({"source": src, "artist_id": "ID42"}, limit=7)
    ok = tracks and reason is None and fakes[fi].calls == [("ID42", 7)]
    check(f"A: маршрутизация {src} (limit доходит)", ok,
          f"tracks={tracks} reason={reason} calls={fakes[fi].calls}")

# лимит по умолчанию 50
tracks, _ = ap.get_tracks({"source": "youtube", "artist_id": "ID1"})
check("A: дефолтный лимит 50", fakes[0].calls[-1] == ("ID1", 50), str(fakes[0].calls[-1]))

# отказы
tracks, reason = ap.get_tracks({"source": "bandcamp", "artist_id": 1})
check("A: bandcamp -> REASON_UNSUPPORTED", reason == REASON_UNSUPPORTED and tracks == [],
      f"{reason} {tracks}")
tracks, reason = ap.get_tracks({"source": "youtube"})
check("A: без artist_id -> REASON_NO_ID", reason == REASON_NO_ID and tracks == [], f"{reason}")
ap_err, _ = make_dispatcher()
ap_err._fetch_youtube = lambda i, l: (_ for _ in ()).throw(RuntimeError("boom"))
tracks, reason = ap_err.get_tracks({"source": "youtube", "artist_id": "UC"})
check("A: сетевой сбой -> REASON_ERROR (не краш)", reason == REASON_ERROR and tracks == [],
      f"{reason}")

# мусорные записи отбрасываются
ap_trash = ArtistProfiles(yt_api=type("Y", (), {"get_channel_tracks":
    staticmethod(lambda i, limit=50: [trk(1, "youtube"), {"title": "без id"}, {"id": "2"}, None, "мусор"])})())
tracks, reason = ap_trash.get_tracks({"source": "youtube", "artist_id": "UC"})
check("A: записи без id/названия отброшены", len(tracks) == 1 and reason is None,
      f"{len(tracks)} {reason}")

# ============================================================
# Часть A2: artist_id в выдаче поиска источников (моки HTTP/ответов)
# ============================================================
print("--- Часть A: artist_id в выдаче поиска ---")

class FakeResp:
    def __init__(self, body, status=200):
        self._body = body
        self.status_code = status
    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")
    def json(self):
        return self._body

# SoundCloud: search + get_user_tracks через мок сессии
sc = SC.SoundCloudAPI.__new__(SC.SoundCloudAPI)
sc.client_id = "fake_cid"
sc.s = type("Sess", (), {"get": staticmethod(
    lambda url, params=None, timeout=None: FakeResp({"collection": [
        {"kind": "track", "id": 777, "title": "SC T", "user": {"id": 555, "username": "Автор"},
         "genre": "House", "duration": 200000, "artwork_url": None}]},
    ))})()
res = sc.search("q", limit=5)
check("A/SC: search несёт artist_id", res and res[0].get("artist_id") == 555, str(res)[:100])
check("A/SC: artist в выдаче", res[0].get("artist") == "Автор", str(res[0].get("artist")))
sc.s = type("Sess", (), {"get": staticmethod(
    lambda url, params=None, timeout=None: FakeResp([
        {"kind": "track", "id": 1, "title": "U1", "user": {"id": 555, "username": "Автор"},
         "duration": 1000, "artwork_url": None}]),
    )})()
res = sc.get_user_tracks(555, limit=10)
check("A/SC: get_user_tracks парсит треки", len(res) == 1 and res[0]["id"] == 1 and res[0]["artist_id"] == 555,
      str(res)[:100])
res = sc.get_user_tracks(None)
check("A/SC: пустой user_id -> []", res == [], str(res))

# Audius: search/_track_from_audius/get_artist_tracks через мок _request
au = AU.AudiusAPI.__new__(AU.AudiusAPI)
sample_au = {"id": "t1", "title": "AU T", "user": {"id": "LWVvn", "name": "Rezz"},
             "genre": "Techno", "release_date": "2024-01-05", "duration": 180, "artwork": None}
au._request = lambda path, params=None: ({"data": [sample_au]} if "/tracks/search" in path
                                         else {"data": [sample_au, sample_au]})
res = au.search("Rezz", limit=5)
check("A/AU: search несёт artist_id", res and res[0].get("artist_id") == "LWVvn", str(res)[:100])
res = au.get_artist_tracks("LWVvn", limit=2)
check("A/AU: get_artist_tracks парсит", len(res) == 2 and res[0]["artist_id"] == "LWVvn", str(res)[:100])
res = au.get_artist_tracks("", limit=2)
check("A/AU: пустой id -> []", res == [], str(res))

# HearThis: search/get_user_tracks через мок _get
ht = HT.HearThisAPI.__new__(HT.HearThisAPI)
sample_ht = {"id": 9, "title": "HT Remix", "user": {"id": 124, "username": "remixer"},
             "genre": "Bootleg", "duration": 300, "artwork_url": "",
             "permalink_url": "https://hearthis.at/x/", "stream_url": ""}
ht._get = lambda endpoint, params=None, timeout=15: ([sample_ht] if isinstance(endpoint, str) else {})
res = ht.search("q", limit=5)
check("A/HT: search несёт artist_id", res and res[0].get("artist_id") == 124, str(res)[:100])
res = ht.get_user_tracks(124, limit=5)
check("A/HT: get_user_tracks парсит", len(res) == 1 and res[0]["artist_id"] == 124, str(res)[:100])
try:
    ht.get_user_tracks("")
    check("A/HT: пустой id -> исключение", False)
except ValueError:
    check("A/HT: пустой id -> исключение", True)

# Deezer: search/get_artist_top через мок _fetch
dz = DZ.DeezerAPI.__new__(DZ.DeezerAPI)
sample_dz = {"id": 3, "title": "DZ T", "artist": {"id": 27, "name": "Imagine Dragons"},
             "album": {"title": "Origins", "cover_big": "", "cover": ""},
             "duration": 210, "preview": ""}
dz._fetch = lambda endpoint, params=None: ({"data": [sample_dz]} if "/search/" in endpoint
                                           else {"data": [sample_dz, sample_dz]})
res = dz.search("q", limit=5)
check("A/DZ: search несёт artist_id", res and res[0].get("artist_id") == 27, str(res)[:100])
res = dz.get_artist_top(27, limit=10)
check("A/DZ: get_artist_top парсит", len(res) == 2 and res[0]["artist_id"] == 27, str(res)[:100])
res = dz.get_artist_top(None)
check("A/DZ: пустой id -> []", res == [], str(res))

# iTunes: search/get_artist_songs через мок _fetch
it = IT.iTunesAPI.__new__(IT.iTunesAPI)
sample_it = {"wrapperType": "track", "trackId": 5, "trackName": "iT T", "artistName": "Jack Johnson",
             "artistId": 909253, "collectionName": "Album", "releaseDate": "2020-02-01",
             "primaryGenreName": "Rock", "trackTimeMillis": 150000, "artworkUrl100": "",
             "previewUrl": ""}
it._fetch = lambda params: ({"results": [sample_it]} if "term" in params
                            else {"results": [{"wrapperType": "artist", "artistName": "Jack Johnson"},
                                              sample_it, sample_it]})
res = it.search("q", limit=5)
check("A/IT: search несёт artist_id", res and res[0].get("artist_id") == 909253, str(res)[:100])
res = it.get_artist_songs(909253, limit=10)
check("A/IT: get_artist_songs фильтрует карточку артиста",
      len(res) == 2 and all(t["artist_id"] == 909253 for t in res), str(len(res)))
res = it.get_artist_songs("")
check("A/IT: пустой id -> []", res == [], str(res))

# ============================================================
# Часть A3: живые проверки (SKIP в датацентре — дома работают)
# ============================================================
print("--- Часть A: живые ---")
try:
    au_live = AU.AudiusAPI()
    found = au_live.search("Rezz", limit=1)
    if not found or not found[0].get("artist_id"):
        raise RuntimeError("поиск не отдал artist_id")
    tracks, reason = ap.get_tracks(found[0], limit=10)
    check("live/AU: треки артиста Audius", reason is None and len(tracks) >= 1,
          f"n={len(tracks)} reason={reason}")
except Exception as e:
    skip("live/AU: треки артиста Audius", str(e)[:80])

try:
    import yt_worker
    sys.path.insert(0, PROJ)
    from youtube_api import YouTubeAPI
    ytl = YouTubeAPI()
    tracks = ytl.get_channel_tracks("UCj3Qk532kdxmb6ISv1zTUFg", limit=5)
    check("live/YT: видео канала через воркер", len(tracks) >= 1 and all(t.get("url") for t in tracks),
          f"n={len(tracks)}")
except Exception as e:
    skip("live/YT: видео канала через воркер", str(e)[:80])

# ============================================================
# Часть B: окно профиля артиста в полном плеере (Xvfb)
# ============================================================
print("--- Часть B: окно профиля ---")
import tkinter as tk
import main as M

# Песочница: конфиг с setup_done (мастер не мешает), бэкапы файлов плеера
CONFIG = os.path.join(PROJ, "config.json")
FAV = os.path.join(PROJ, "favorites.json")
FAV_BAK = FAV + ".bak"
HIST = os.path.join(PROJ, "history.json")
cfg_bak = open(CONFIG, "rb").read() if os.path.exists(CONFIG) else None
fav_bak = open(FAV, "rb").read() if os.path.exists(FAV) else None
hist_bak = open(HIST, "rb").read() if os.path.exists(HIST) else None
sandbox = {"lang": "ru", "ui": {"theme": "dark", "icon_mode": "emoji"},
           "setup_done": True, "cache_limit_mb": 500,
           "soundcloud": {"client_id": "test-cid"}, "feed": {}}
with open(CONFIG, "w", encoding="utf-8") as f:
    json.dump(sandbox, f)
# Чистые favorites/history на время теста (бэкапы восстановим в конце);
# без этого накопленный мусор прошлых запусков ломает проверки избранного
with open(FAV, "w", encoding="utf-8") as f:
    f.write("[]")
with open(HIST, "w", encoding="utf-8") as f:
    f.write("[]")
for p_f in (FAV_BAK, HIST + ".tmp"):
    if os.path.exists(p_f):
        os.remove(p_f)

app = None
try:
    root = tk.Tk()
    root.geometry("960x820+20+20")
    app = M.MusicPlayer(root)
except Exception as e:
    skip("Часть B: приложение не поднялось", str(e)[:120])

if app is not None:
    class FakeProfiles:
        """Подмена диспетчера: отвечает треками артиста."""
        def __init__(self, tracks=None, reason=None):
            self.tracks = tracks if tracks is not None else [
                trk(10 + i, "soundcloud", artist="Fake Artist") for i in range(3)]
            self.reason = reason
            self.calls = []
        def is_supported(self, track):
            return isinstance(track, dict) and track.get("source") in SUPPORTED_SOURCES
        def get_tracks(self, track, limit=50):
            self.calls.append((track.get("artist_id"), limit))
            if self.reason:
                return [], self.reason
            return list(self.tracks), None

    def pump(sec=0.4):
        end = time.time() + sec
        while time.time() < end:
            root.update()
            time.sleep(0.02)

    # Настоящее воспроизведение в оффлайн-тесте не нужно: подменяем
    # воркер воспроизведения (сеть/ffmpeg/очередь fallback) на маркер.
    def _fake_play_worker(idx, depth=0, seq=None):
        app.current_track_idx = idx
        app.player.is_playing = True
    app._play_track_worker = _fake_play_worker

    seed = {"id": "1", "source": "soundcloud", "title": "Seed", "artist": "Fake Artist",
            "artist_id": 555, "duration": 120000, "duration_str": "2:00", "artwork_url": ""}

    fake = FakeProfiles()
    app.artist_profiles = fake
    app.current_results = [seed]
    # Строка в дереве поиска (tags[0] — индекс в current_results), как после поиска
    row = app.tree.insert("", tk.END, values=("1", "Fake Artist", "Seed", "2:00", "SC", ""))
    app.tree.item(row, tags=("0",))
    app.tree.selection_set(row)
    app._open_artist_from_search()
    pump(0.5)   # ждём фоновую загрузку + _ui очередь

    st = app._artist_win
    if not st or not st.get("window"):
        check("B: окно профиля открылось из поиска", False, "нет окна")
        check("B: треки загрузились в окно", False)
        check("B: диспетчер получил artist_id и лимит 50", False)
        check("B: двойной клик = очередь артиста", False)
        check("B: PKM в избранное", False)
        check("B: перекраска темой", False)
        check("B: окно закрыто -> состояние сброшено", False)
    else:
        check("B: окно профиля открылось из поиска", st["window"].winfo_exists())
        check("B: треки загрузились в окно", len(st["tracks"]) == 3 and len(st["tree"].get_children()) == 3,
              f"tracks={len(st['tracks'])} rows={len(st['tree'].get_children())}")
        check("B: диспетчер получил artist_id и лимит 50", fake.calls == [(555, 50)], str(fake.calls))

        # двойной клик по строке -> трек становится очередью артиста
        st["tree"].selection_set(st["tree"].get_children()[1])
        app._artist_win_play()
        pump(0.2)
        check("B: двойной клик = очередь артиста",
              app.playlist_context == "search" and len(app.current_results) == 3
              and app.current_track_idx == 1, f"ctx={app.playlist_context} idx={app.current_track_idx}")

        # ПКМ: в избранное
        app._artist_win_fav()
        fav = app.fav_mgr.get_all()
        check("B: PKM в избранное добавил трек артиста",
              any(t.get("id") == "11" and t.get("source") == "soundcloud" for t in fav),
              str(len(fav)))
        app.fav_mgr.remove_by_track(st["tracks"][1])

        # перекраска: смена темы не падает и не трогает зебру окна
        before = st["tree"].item(st["tree"].get_children()[0], "tags")
        app._set_theme("cyber")
        after = st["tree"].item(st["tree"].get_children()[0], "tags")
        check("B: перекраска темой (окно живо, зебра на месте)",
              st["window"].winfo_exists() and before[0] == "0" and after[0] == "0",
              f"{before} {after}")
        app._set_theme("dark")

        # закрытие окна -> состояние сбрасывается
        st["window"].destroy()
        pump(0.15)
        check("B: окно закрыто -> состояние сброшено", app._artist_win is None)

    # неподдерживаемый источник: окно не открывается, статус-бар объясняет
    app.artist_profiles = ArtistProfiles()
    bad = {"id": "9", "source": "bandcamp", "title": "BC", "artist": "BC Artist", "artist_id": 1}
    app._open_artist_profile(bad)
    pump(0.15)   # статус-бар обновляется через _ui-очередь
    check("B: bandcamp -> окно не открылось, статус объясняет",
          app._artist_win is None and "Bandcamp" in app.status_label.cget("text"),
          app.status_label.cget("text"))
    noid = {"id": "9", "source": "youtube", "title": "YT", "artist": "YT Artist"}
    app._open_artist_profile(noid)
    pump(0.35)
    # v1.3.25: трек без artist_id, но С именем — окно открывается: профиль
    # может спасти фолбэк-поиск по имени. Все API в диспетчере пусты ->
    # статус-бар честно объясняет «нет id», окно остаётся пустым.
    st_noid = app._artist_win
    ok_noid = (st_noid is not None and st_noid.get("window") is not None
               and "нет id артиста" in app.status_label.cget("text"))
    check("B: без artist_id, но с именем -> окно открылось, статус объясняет",
          ok_noid, app.status_label.cget("text"))
    if st_noid and st_noid.get("window"):
        st_noid["window"].destroy()
        pump(0.15)
    # полностью без id и имени — окно по-прежнему не открывается
    noname = {"id": "9", "source": "youtube", "title": "YT"}
    app._open_artist_profile(noname)
    check("B: без id и имени -> окно не открылось", app._artist_win is None)

    # сборка ленты: история прослушиваний попадает в семена и исключения
    hist_seed = {"id": "500", "source": "audius", "title": "Исторический", "artist": "Hist A",
                 "duration": 90000, "duration_str": "1:30", "artwork_url": ""}
    app.hist_mgr.add(hist_seed)
    app.fav_mgr.add(hist_seed)   # тот же трек и в избранном — дедуп семян
    seeds, exclude = app._feed_seeds_and_exclude()
    check("B: история в семенах ленты", any(t.get("id") == "500" for t in seeds), str(seeds)[:120])
    check("B: дедуп семян (избранное+история)", len(seeds) == len({(t['source'], str(t['id'])) for t in seeds}),
          str(seeds)[:120])
    check("B: избранное и история в исключениях", ("audius", "500") in exclude, str(exclude)[:120])
    check("B: семян не больше MAX_SEEDS", len(seeds) <= M.MAX_SEEDS, str(len(seeds)))

    root.destroy()

# ============================================================
# Часть A3 (v1.3.25): фолбэк профиля ПО ИМЕНИ артиста
# ============================================================
print("--- Часть A: фолбэк по имени (v1.3.25) ---")

class FakeSearchAPI:
    """Источник фолбэк-цепочки: search() + счётчик вызовов."""
    def __init__(self, result=None, fail=False):
        self.result = result if result is not None else []
        self.fail = fail
        self.calls = []
    def search(self, query, limit=20):
        self.calls.append((query, limit))
        if self.fail:
            raise RuntimeError("blocked (RKN)")
        return [dict(t) for t in self.result]

def _sc_boom(ident, limit=50):
    raise RuntimeError("SC blocked (RKN)")

def make_fb(au=None, hh=None, cc=None, it=None):
    """Диспетчер с мёртвым SoundCloud (реальный кейс: РКН-блок) и фейковыми
    фолбэк-источниками."""
    return ArtistProfiles(
        sc_api=type("S", (), {"get_user_tracks": staticmethod(_sc_boom)})(),
        au_api=au, hh_api=hh, cc_api=cc, it_api=it,
    )

good_au = FakeSearchAPI([trk(10, "audius", artist="Nirvana")])
good_hh = FakeSearchAPI([trk(11, "hearthis", artist="Nirvana Tribute")])
good_cc = FakeSearchAPI([trk(12, "ccmixter", artist="nirvana-cc")])
good_it = FakeSearchAPI([trk(13, "itunes", artist="Nirvana (preview)")])

ap_fb = make_fb(au=good_au, hh=good_hh, cc=good_cc, it=good_it)
tracks, reason = ap_fb.get_tracks({"source": "soundcloud", "artist_id": 123,
                                   "artist": "Nirvana"}, limit=20)
check("fb: сбой SC -> фолбэк собрал треки", tracks and reason is None,
      f"reason={reason} n={len(tracks)}")
check("fb: треки помечены profile_fallback",
      tracks and all(t.get("profile_fallback") for t in tracks), str(tracks)[:80])
check("fb: фолбэк прошёл по всей цепочке", len(tracks) == 4,
      str([t.get("source") for t in tracks]))
check("fb: поиск шёл по имени семени", good_au.calls and good_au.calls[0][0] == "Nirvana",
      str(good_au.calls))

ap_fb2 = make_fb(au=FakeSearchAPI([trk(14, "audius", artist="Rezz")]))
tracks, reason = ap_fb2.get_tracks({"source": "soundcloud", "artist": "Rezz"})
check("fb: нет artist_id, есть имя -> фолбэк", tracks and reason is None and
      tracks[0].get("source") == "audius", f"reason={reason} tracks={tracks[:1]}")

ap_fb3 = make_fb(au=FakeSearchAPI([trk(15, "audius", artist="Pendulum")]))
tracks, reason = ap_fb3.get_tracks({"source": "soundcloud", "artist_id": 5, "artist": "Nirvana"})
check("fb: однофамильцы отфильтрованы", tracks == [] and reason == REASON_ERROR,
      f"reason={reason} tracks={tracks}")

ap_fb4 = make_fb(au=FakeSearchAPI(fail=True), hh=FakeSearchAPI(fail=True),
                 cc=FakeSearchAPI(fail=True), it=FakeSearchAPI(fail=True))
tracks, reason = ap_fb4.get_tracks({"source": "soundcloud", "artist_id": 5, "artist": "Nirvana"})
check("fb: всё недоступно -> REASON_ERROR", tracks == [] and reason == REASON_ERROR, str(reason))

ap_fb5 = ArtistProfiles(
    sc_api=type("S", (), {"get_user_tracks": staticmethod(lambda i, limit=50: [])})(),
)
tracks, reason = ap_fb5.get_tracks({"source": "soundcloud", "artist_id": 5, "artist": "Nirvana"})
check("fb: источник ответил пусто и фолбэк пуст -> ([], None)",
      tracks == [] and reason is None, f"reason={reason}")

dup_src = FakeSearchAPI([trk(16, "audius", artist="Nirvana"), trk(16, "audius", artist="Nirvana")])
ap_fb6 = make_fb(au=dup_src)
tracks, _ = ap_fb6.get_tracks({"source": "soundcloud", "artist_id": 5, "artist": "Nirvana"})
check("fb: дедуп по (source, id)", len(tracks) == 1, str(len(tracks)))

ap_fb7 = make_fb(au=FakeSearchAPI(fail=True), hh=FakeSearchAPI(fail=True),
                 cc=FakeSearchAPI([trk(17, "ccmixter", artist="Nirvana")]))
tracks, reason = ap_fb7.get_tracks({"source": "soundcloud", "artist_id": 5, "artist": "Nirvana"})
check("fb: au/hh упали -> спасает ccMixter", tracks and tracks[0].get("source") == "ccmixter"
      and reason is None, f"reason={reason} tracks={tracks[:1]}")

tracks, reason = ap_fb.get_tracks({"source": "soundcloud", "artist_id": 5})
check("fb: нет имени -> прежний REASON_ERROR", tracks == [] and reason == REASON_ERROR, str(reason))
tracks, reason = ap_fb.get_tracks({"source": "bandcamp", "artist": "Nirvana"})
check("fb: bandcamp по-прежнему REASON_UNSUPPORTED", reason == REASON_UNSUPPORTED, str(reason))
tracks, reason = make_fb().get_tracks({"source": "youtube"})
check("fb: нет id и имени -> REASON_NO_ID", reason == REASON_NO_ID, str(reason))

# Восстановление файлов плеера (песочница не должна пачкать репо)
try:
    if cfg_bak is not None:
        open(CONFIG, "wb").write(cfg_bak)
    else:
        os.remove(CONFIG)
except Exception as e:
    print("config restore:", e)
try:
    if fav_bak is not None:
        open(FAV, "wb").write(fav_bak)
    else:
        for p in (FAV, FAV_BAK):
            if os.path.exists(p):
                os.remove(p)
except Exception as e:
    print("favorites restore:", e)
try:
    if hist_bak is not None:
        open(HIST, "wb").write(hist_bak)
    elif os.path.exists(HIST):
        os.remove(HIST)
except Exception as e:
    print("history restore:", e)

print(f"\nИТОГ: PASS={len(PASS)} FAIL={len(FAIL)} SKIP={len(SKIP)}")
sys.exit(1 if FAIL else 0)
