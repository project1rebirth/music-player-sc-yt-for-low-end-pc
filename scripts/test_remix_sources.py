"""
Unit-тесты v1.3.20 (без живой сети — сеть через локальный HTTP-мок):
1) HearThis: парсинг выдачи, duration в секундах, лимит API -> HearThisRateLimited,
   get_stream_url по /tracks/{id}, фолбэк track["stream_url"] в play-воркере.
2) ccMixter: выбор mp3-файла из files[], q-поиск, ids= по карточке, отсев загрузок
   без mp3, заголовки CCMIXTER_HEADERS (Referer!) в реальном play_url.
3) CacheManager: LRU-вытеснение по всем каталогам сразу, лимит, защита играющего
   файла, EQ/конверт-варианты удаляются вместе с оригиналом, clear(), stats().
4) TTL-кэш результатов поиска: hit/протухание/LRU-капа.
5) Совместимость utils.cleanup_cache/get_cache_size_mb с менеджером.
6) Wizard-юниты: needs_setup, клампинг лимита в _collect.
Запуск: python3 scripts/test_remix_sources.py
"""
import os
import sys
import json
import time
import shutil
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

PROJ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, PROJ)
os.chdir(PROJ)
os.environ["SDL_AUDIODRIVER"] = "dummy"

import utils as U
import cache_manager as CM
import hearthis_api as HH
import ccmixter_api as CC
import audio_player as AP
import main as MAIN

PASS, FAIL = [], []


def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS " if cond else "FAIL ") + name + (f" | {extra}" if extra and not cond else ""))


# ============================================================
# 1. HearThis
# ============================================================
print("--- HearThis ---")
hh = HH.HearThisAPI.__new__(HH.HearThisAPI)  # без __init__ (не сетевой тест)
hh.s = None

feed_item = {
    "id": 14795420,
    "title": "Track (Artist Remix)",
    "duration": 218,
    "stream_url": "https://hearthis.app/xxx/yyy/listen/?s=vZT",
    "permalink_url": "https://hearthis.at/xxx/yyy/",
    "artwork_url": "https://img.hearthis.at/x/y/image_track.jpg",
    "genre": "Electro House",
    "user": {"username": "DroVerGaDe", "permalink": "dvgdprojects"},
}

calls = {"n": 0}
def fake_get(endpoint, params=None, timeout=15):
    calls["n"] += 1
    calls["endpoint"] = endpoint
    calls["params"] = params
    if endpoint == "/search/" and calls.get("limited"):
        return {"success": False, "message": "limit reached", "timestamp": 123}
    if endpoint == "/search/":
        return [dict(feed_item), dict(feed_item, id=2, duration=95)]
    if endpoint == "/tracks/14795420/":
        return dict(feed_item)
    return None
hh._get = fake_get

tracks = hh.search("remix", limit=10)
check("HH search: 2 трека", len(tracks) == 2, f"got {len(tracks)}")
t = tracks[0]
check("HH track поля", t["source"] == "hearthis" and t["id"] == "14795420"
      and t["artist"] == "DroVerGaDe" and t["title"] == "Track (Artist Remix)",
      json.dumps(t, ensure_ascii=False)[:120])
check("HH duration в СЕКУНДАХ (218)", t["duration"] == 218 and t["duration_str"] == "3:38",
      f"{t['duration']} / {t['duration_str']}")
check("HH search params", calls["params"].get("type") == "track"
      and calls["params"].get("count") == 10, str(calls["params"]))

su = hh.get_stream_url("14795420")
check("HH get_stream_url -> stream_url из /tracks/{id}", su == feed_item["stream_url"], str(su))

# Лимит API -> HearThisRateLimited (мок имитирует поведение реального _get:
# success:false поднимает исключение, а не возвращает словарь)
calls["limited"] = True
try:
    hh.search("remix", limit=5)
    check("HH лимит -> исключение", False, "исключения не было")
except HH.HearThisRateLimited:
    check("HH лимит -> исключение", True)
except Exception as e:
    check("HH лимит -> исключение", False, f"не тот класс: {type(e).__name__}")

# Защита на будущее: если словарь-лимит всё же вернулся из _get — search()
# сам поднимает HearThisRateLimited (не KeyError на data[:limit])
def fake_get_dict(endpoint, params=None, timeout=15):
    if endpoint == "/search/":
        return {"success": False, "message": "limit reached", "timestamp": 123}
    return None
hh._get = fake_get_dict
try:
    hh.search("remix", limit=5)
    check("HH лимит-словарь -> исключение (страховка)", False, "исключения не было")
except HH.HearThisRateLimited:
    check("HH лимит-словарь -> исключение (страховка)", True)
except Exception as e:
    check("HH лимит-словарь -> исключение (страховка)", False, f"не тот класс: {type(e).__name__}")

# play-воркер: приоритет track["stream_url"] над запросом карточки
calls2 = {"n": 0}
def fake_get2(endpoint, params=None, timeout=15):
    calls2["n"] += 1
    return dict(feed_item)
hh._get = fake_get2
track_like = dict(t)
url = track_like.get("stream_url") or hh.get_stream_url(track_like["id"])
check("HH play-воркер берёт stream_url без сети", url == feed_item["stream_url"] and calls2["n"] == 0,
      f"calls={calls2['n']}")

# ============================================================
# 2. ccMixter
# ============================================================
print("--- ccMixter ---")
ccm = CC.CcMixterAPI.__new__(CC.CcMixterAPI)
ccm.s = None

upload = {
    "upload_id": 71544,
    "upload_name": "yume89 (A Midnight Remix)",
    "user_name": "madi",
    "file_page_url": "https://ccmixter.org/files/madi/71544",
    "upload_extra": {"usertags": "electronic,remix,bpm_085_090"},
    "files": [
        {"file_name": "madi_-_yume89_1.zip",
         "file_format_info": {"media-type": "archive", "default-ext": "zip"},
         "download_url": "https://ccmixter.org/content/madi/x.zip"},
        {"file_name": "madi_-_yume89_2.mp3",
         "file_format_info": {"media-type": "audio", "default-ext": "mp3"},
         "download_url": "https://ccmixter.org/content/madi/madi_-_yume89_2.mp3"},
        {"file_name": "madi_-_yume89_3.mp3",
         "file_format_info": {"media-type": "audio", "default-ext": "mp3"},
         "download_url": "https://ccmixter.org/content/madi/madi_-_yume89_3.mp3"},
    ],
}

cc_calls = {"params": None}
def fake_query(params, timeout=15):
    cc_calls["params"] = params
    if params.get("q") == "remix":
        return [dict(upload), dict(upload, upload_id=2, files=[])]  # второй без mp3
    if params.get("ids"):
        return [dict(upload)]
    return []
ccm._query = fake_query

ct = ccm.search("remix", limit=10)
check("CC search: без-mp3 загрузки отсеяны", len(ct) == 1, f"got {len(ct)}")
t = ct[0]
check("CC track поля", t["source"] == "ccmixter" and t["id"] == "71544"
      and t["artist"] == "madi" and t["url"].endswith("yume89_2.mp3")
      and t["genre"] == "electronic" and t["duration_str"] == "",
      json.dumps(t, ensure_ascii=False)[:140])
check("CC search: параметр q", cc_calls["params"].get("q") == "remix", str(cc_calls["params"]))

su = ccm.get_stream_url("71544")
check("CC get_stream_url по ids=", su == "https://ccmixter.org/content/madi/madi_-_yume89_2.mp3", str(su))
check("CC get_stream_url: params ids=", cc_calls["params"].get("ids") == "71544", str(cc_calls["params"]))

# Play-воркер: приоритет track["url"] (поиск уже дал mp3-url)
u2 = t.get("url") or ccm.get_stream_url(t["id"])
check("CC play-воркер берёт url без сети", u2 == t["url"])

# Заголовки для стрима ccMixter в audio_player
check("CCMIXTER_HEADERS: Referer ccmixter.org",
      AP.CCMIXTER_HEADERS.get("Referer") == "https://ccmixter.org/"
      and AP.CCMIXTER_HEADERS.get("Sec-Fetch-Site") == "same-origin",
      str(AP.CCMIXTER_HEADERS.get("Referer")))

# Реальный play_url против локального сервера: Referer реально уходит,
# файл кладётся в кэш как ccmixter_<id>.mp3
class RefHandler(BaseHTTPRequestHandler):
    seen = {}
    BODY = None  # живой mp3, генерится ниже
    def do_GET(self):
        RefHandler.seen["referer"] = self.headers.get("Referer", "")
        self.send_response(200)
        self.send_header("Content-Type", "audio/mpeg")
        self.send_header("Content-Length", str(len(RefHandler.BODY)))
        self.end_headers()
        self.wfile.write(RefHandler.BODY)
    def log_message(self, *a):
        pass

# Настоящий mp3 >= 100KB (MIN_SIZE play_url отсекает меньшее):
# 15 сек sine при 64k ≈ 120 KB
from imageio_ffmpeg import get_ffmpeg_exe
import subprocess as sp
tmpmp3 = os.path.join(tempfile.mkdtemp(), "silence.mp3")
sp.run([get_ffmpeg_exe(), "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=15",
        "-b:a", "64k", tmpmp3], stdout=sp.DEVNULL, stderr=sp.DEVNULL, timeout=30)
RefHandler.BODY = open(tmpmp3, "rb").read()
assert len(RefHandler.BODY) >= 100 * 1024, f"mp3 слишком мал: {len(RefHandler.BODY)}"

srv = HTTPServer(("127.0.0.1", 0), RefHandler)
port = srv.server_address[1]
th = threading.Thread(target=srv.serve_forever, daemon=True)
th.start()

pl = AP.AudioPlayer()
tmp_cache = tempfile.mkdtemp()
pl.cache_dir = tmp_cache
got = pl.play_url(f"http://127.0.0.1:{port}/track.mp3",
                  {"source": "ccmixter", "id": "cc1", "title": "t", "artist": "a", "duration": 1000})
check("CC play_url: скачивание/игра True", got is True, f"got {got}")
check("CC play_url: сервер получил Referer", RefHandler.seen.get("referer") == "https://ccmixter.org/",
      str(RefHandler.seen))
check("CC play_url: файл в кэше ccmixter_cc1.mp3",
      os.path.exists(os.path.join(tmp_cache, "ccmixter_cc1.mp3")))
# Защита играющего файла: CacheManager.protect вызван для текущего файла
# (проверяем ДО pl.stop() — стоп снимает защиту)
cm = pl._cache_mgr()
check("play_url: играющий файл защищён в CacheManager",
      os.path.join(tmp_cache, "ccmixter_cc1.mp3") in cm._protected, str(cm._protected)[:80])
pl.stop()
check("stop: защита снята", not cm._protected, str(cm._protected)[:80])
srv.shutdown()

# ============================================================
# 3. CacheManager
# ============================================================
print("--- CacheManager ---")
tmp = tempfile.mkdtemp()
dA = os.path.join(tmp, "audio"); dB = os.path.join(tmp, "covers"); dC = os.path.join(tmp, "lyrics")
for d in (dA, dB, dC):
    os.makedirs(d)
# MIN_LIMIT_MB=50 не даёт менеджеру лимит меньше 50 МБ — для теста вытеснения
# на маленьких файлах временно снимаем нижнюю границу и возвращаем после.
_real_min = CM.MIN_LIMIT_MB
CM.MIN_LIMIT_MB = 0
cm2 = CM.CacheManager(limit_mb=1)
cm2.DIRS = {"audio": dA, "covers": dB, "lyrics": dC}  # подмена каталогов на тестовые

def mkfile(d, name, size_kb=10, age_days=0):
    p = os.path.join(d, name)
    with open(p, "wb") as f:
        f.write(b"x" * size_kb * 1024)
    stamp = time.time() - age_days * 86400
    os.utime(p, (stamp, stamp))
    return p

# --- вытеснение с вариантами: лимит 1MB, файлы суммарно 1820KB ---
old = mkfile(dA, "soundcloud_1.mp3", 400, age_days=10)
conv_of_old = mkfile(dA, "soundcloud_1_c.mp3", 400, age_days=10)
newer = mkfile(dA, "soundcloud_2.mp3", 300, age_days=5)
eq_of_newer = mkfile(dA, "soundcloud_2_eqb5f80w80m0t2L.mp3", 300, age_days=5)
newest = mkfile(dB, "cover.jpg", 300, age_days=1)
lyr = mkfile(dC, "abc.json", 120, age_days=3)

st = cm2.stats(force=True)
check("stats: lyrics учитывается", st["lyrics"] >= 0.1 and st["total"] > 1.0, str(st))
cm2.cleanup(force=True)
check("LRU: самый старый (10 дней) вытеснен", not os.path.exists(old))
check("LRU: конверт-вариант старого трека удалён вместе с оригиналом",
      not os.path.exists(conv_of_old))
check("LRU: EQ-вариант ЖИВОГО трека не тронут", os.path.exists(eq_of_newer))
check("LRU: более новые файлы живы",
      os.path.exists(newer) and os.path.exists(newest) and os.path.exists(lyr))

# --- защита играющего файла: старый, но защищённый не вытесняется ---
prot = mkfile(dA, "audius_9.mp3", 500, age_days=30)
room = mkfile(dA, "itunes_9.mp3", 500, age_days=29)
cm2.protect(prot)
cm2.cleanup(force=True)
check("Защита: играющий файл пережил LRU", os.path.exists(prot))
check("Защита: незащищённый вытеснен первым", not os.path.exists(room))
cm2.unprotect_all()

# --- clear() ---
mb = cm2.clear()
check("clear: всё удалено, вернулись MB", mb > 0 and cm2.stats(force=True)["total"] == 0, f"{mb}")

# Клампинг лимита (нижняя граница возвращена)
CM.MIN_LIMIT_MB = _real_min
cm2.set_limit(99999)
check("set_limit клампится до 5000", cm2.limit_mb == 5000)
cm2.set_limit(-3)
check("set_limit клампится до 50 снизу", cm2.limit_mb == 50)

# Варианты: _variants_of находит всё семейство
fam_dir = tempfile.mkdtemp()
base = os.path.join(fam_dir, "itunes_777")
for suffix in (".mp3", "_c.mp3", "_eqb5f80w80m0t2.mp3", "_c_eqb5f80w80m0t2L.mp3"):
    mkfile(fam_dir, "itunes_777" + suffix, 5)
vars_ = CM.CacheManager._variants_of(base + ".mp3")
check("Варианты: найдено 3 брата (c, eq, c_eq)", len(vars_) == 3, str(vars_))

# ============================================================
# 4. TTL-кэш результатов поиска
# ============================================================
print("--- TTL-кэш поиска ---")
mp = MAIN.MusicPlayer.__new__(MAIN.MusicPlayer)
mp._search_cache = {}
key = MAIN.MusicPlayer._search_cache_key("HearThis", "  Test REMIX  ", 15)
check("ключ поиска нормализован", key == ("HearThis", "test remix", 15), str(key))
mp._search_cache_put(key, [{"id": 1}])
hit = mp._search_cache_get(key)
check("TTL: попадание", hit is not None and hit[0][0]["id"] == 1, str(hit))
# протухание
mp._search_cache[key] = (time.time() - MAIN.SEARCH_TTL_SEC - 5, [{"id": 2}])
check("TTL: запись протухла -> None", mp._search_cache_get(key) is None)
# LRU-капа
mp._search_cache = {}
for i in range(MAIN.SEARCH_CACHE_MAX + 3):
    k = ("src", f"q{i}", 15)
    mp._search_cache_put(k, [])
check("TTL: капа SEARCH_CACHE_MAX", len(mp._search_cache) <= MAIN.SEARCH_CACHE_MAX,
      str(len(mp._search_cache)))
# первый вытеснен, последний жив
check("TTL: вытеснение по LRU", mp._search_cache_get(("src", "q0", 15)) is None
      and mp._search_cache_get(("src", f"q{MAIN.SEARCH_CACHE_MAX + 2}", 15)) is not None)

# ============================================================
# 5. Совместимость utils
# ============================================================
print("--- utils совместимость ---")
check("utils.cleanup_cache -> CacheManager.cleanup без ошибок", U.cleanup_cache() is None)
mb_size = U.get_cache_size_mb()
check("utils.get_cache_size_mb -> float >= 0", isinstance(mb_size, float) and mb_size >= 0, str(mb_size))
check("utils.get_cache_manager возвращает singleton", U.get_cache_manager() is CM.cache_manager)
check("sync_cache_limit_from_config читает конфиг", U.sync_cache_limit_from_config({"cache_limit_mb": 300}) == 300
      and CM.cache_manager.limit_mb == 300)
CM.cache_manager.set_limit(500)

# Дефолты конфига: изолируем CONFIG_FILE в пустой temp — load_config на
# свежем файле обязан вернуть чистые дефолты (в живом config.json эти
# значения уже могли быть переопределены мастером/настройками)
from pathlib import Path as _P
_real_cfg = U.CONFIG_FILE
U.CONFIG_FILE = _P(tempfile.mkdtemp()) / "config.json"
cfg_defaults = U.load_config()
U.CONFIG_FILE = _real_cfg
check("config defaults: setup_done=False", cfg_defaults.get("setup_done") is False)
check("config defaults: cache.keep_audio_on_exit=True",
      cfg_defaults.get("cache", {}).get("keep_audio_on_exit") is True)
check("config defaults: лимит кэша 500", cfg_defaults.get("cache_limit_mb") == 500)

# ============================================================
# 6. Wizard-юниты (без окна)
# ============================================================
print("--- Wizard юниты ---")
import wizard
check("needs_setup: свежий конфиг", wizard.needs_setup({}) is True)
check("needs_setup: setup_done=True", wizard.needs_setup({"setup_done": True}) is False)
check("master L() локализация", wizard.SetupWizard.L(type("W", (), {"lang": "en"})(), "back") == "← Back")
# SOURCES-реестр
check("SOURCES: 8 источников", len(MAIN.SOURCES) == 8, str(len(MAIN.SOURCES)))
check("SOURCES: hearthis/ccmixter в реестре",
      "hearthis" in MAIN.SOURCE_KEYS and "ccmixter" in MAIN.SOURCE_KEYS)
check("бейджи: HT/CC присутствуют", MAIN.SOURCE_LABELS.get("hearthis") == "HT"
      and MAIN.SOURCE_LABELS.get("ccmixter") == "CC")
badges = MAIN.src_badges()
check("src_badges: hearthis/ccmixter с палитрой",
      badges["hearthis"][0] == "HearThis" and badges["ccmixter"][0] == "ccMixter"
      and badges["hearthis"][1] == MAIN.COLORS["accent_hh"])

print("\n" + "=" * 64)
print(f"REMIX SOURCES + CACHE: {len(PASS)} OK, {len(FAIL)} FAIL из {len(PASS) + len(FAIL)}")
if FAIL:
    for name in FAIL:
        print("  FAIL:", name)
print("=" * 64)
sys.exit(1 if FAIL else 0)
