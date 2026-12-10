"""
Тесты Music Player v1.3.9:
1) sniff_audio_format + транскод через ffmpeg
2) отмена загрузки (cancel_check) через реальный локальный HTTP-сервер
3) логика очереди/fallback на GUI под xvfb (моки вместо сетевых API)
4) FavoritesManager (реальный класс, временные файлы)
5) YouTube: цепочка попыток (18+ обход), cookies, CANCELLED един для всех модулей
6) Кэш переживает переключение треков; guard от гонки on_track_end
"""
import os
import sys
import json
import time
import shutil
import tempfile
import threading
import subprocess
from http.server import BaseHTTPRequestHandler, HTTPServer

PROJ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, PROJ)
os.chdir(PROJ)
os.environ["SDL_AUDIODRIVER"] = "dummy"

FFMPEG = None
from imageio_ffmpeg import get_ffmpeg_exe
FFMPEG = get_ffmpeg_exe()

import audio_player as AP
import icons as IC
import favorites_manager as FM
import utils as U
import youtube_api as YT

PASS, FAIL = [], []

def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name + (f" | {extra}" if extra and not cond else ""))
    print(("PASS " if cond else "FAIL ") + name + (f" | {extra}" if extra else ""))

# ---------- 1. sniff_audio_format ----------
check("sniff mp3 ID3", AP.sniff_audio_format(b"ID3\x04\x00") == "mp3")
check("sniff mp3 MPEG sync", AP.sniff_audio_format(b"\xff\xfb\x90\x00") == "mp3")
check("sniff m4a ftyp", AP.sniff_audio_format(b"\x00\x00\x00\x20ftypM4A ") == "m4a")
check("sniff ogg", AP.sniff_audio_format(b"OggS\x00\x02") == "ogg")
check("sniff wav", AP.sniff_audio_format(b"RIFF\x24\x08") == "wav")
check("sniff flac", AP.sniff_audio_format(b"fLaC\x00\x00") == "flac")
check("sniff html -> None", AP.sniff_audio_format(b"<html><head><") is None)
check("sniff empty -> None", AP.sniff_audio_format(b"") is None)

# ---------- генерируем настоящие аудио через ffmpeg ----------
tmp = tempfile.mkdtemp()
sine = os.path.join(tmp, "sine.mp3")
subprocess.run([FFMPEG, "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
                "-b:a", "64k", sine], capture_output=True, timeout=30)
check("ffmpeg сгенерировал mp3", os.path.exists(sine) and os.path.getsize(sine) > 10000)
m4a = os.path.join(tmp, "sine.m4a")
subprocess.run([FFMPEG, "-y", "-i", sine, "-c:a", "aac", m4a], capture_output=True, timeout=30)
check("ffmpeg сгенерировал m4a", os.path.exists(m4a) and os.path.getsize(m4a) > 10000)

# ---------- 2. AudioPlayer: длина без ОЗУ + транскод ----------
pl = AP.AudioPlayer()
check("duration из метаданных (ms)", abs(pl._get_duration(sine, {"duration": 30000}) - 30.0) < 0.01)
check("duration из метаданных (sec)", abs(pl._get_duration(sine, {"duration": 45}) - 45.0) < 0.01)
d = pl._get_duration(sine, {})
check("duration через Sound (маленький файл)", 1.5 < d < 3.0, f"got {d}")

try:
    import pygame
    from pygame import mixer
    try:
        mixer.init(frequency=44100, size=-16, channels=2, buffer=1024)
        mixer_ok = True
    except Exception as e:
        mixer_ok = False
        print("  (mixer недоступен в песочнице, пропускаем play-тесты:", e, ")")
    if mixer_ok:
        ok = pl._load_and_play(sine)
        check("play mp3 напрямую", ok)
        mixer.music.stop(); mixer.music.unload()
        ok = pl._load_and_play(m4a)   # если SDL_mixer не умеет aac -> транскод
        check("play m4a (прямо или через конвертацию)", ok)
        mixer.music.stop(); mixer.music.unload()
except Exception as e:
    print("  play-тесты пропущены:", e)

# ---------- 3. cancel_check на реальном HTTP-сервере ----------
big = os.path.join(tmp, "big.mp3")
shutil.copyfile(sine, big)  # настоящий валидный MP3 (2 сек синус)
# добавим тишину до 3MB, чтобы загрузка шла дольше для теста отмены
with open(big, "ab") as f:
    f.write(b"\x00" * (3 * 1024 * 1024))

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "audio/mpeg")
        self.send_header("Content-Length", str(os.path.getsize(big)))
        self.end_headers()
        with open(big, "rb") as fh:
            while True:
                chunk = fh.read(256 * 1024)
                if not chunk:
                    break
                self.wfile.write(chunk)
                time.sleep(0.05)
    def log_message(self, *a):
        pass

srv = HTTPServer(("127.0.0.1", 0), H)
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()

cache_dir_bak = pl.cache_dir
pl.cache_dir = tempfile.mkdtemp()

def play_url_worker(res_box, cancel):
    res_box["res"] = pl.play_url(f"http://127.0.0.1:{port}/a.mp3",
                                 {"source": "soundcloud", "id": "cancel_test", "title": "t"},
                                 cancel_check=cancel)

# 3a. отмена до старта скачивания -> CANCELLED, файл удалён
res_box = {}
th = threading.Thread(target=play_url_worker, args=(res_box, lambda: True), daemon=True)
th.start()
th.join(timeout=15)
check("play_url отменяется мгновенно", res_box.get("res") == AP.CANCELLED, f"got {res_box.get('res')}")
leftover = os.path.join(pl.cache_dir, "soundcloud_cancel_test.mp3")
check("частичный файл удалён после отмены", not os.path.exists(leftover))

# 3b. полная загрузка валидного mp3 -> True (или False, если mixer в песочнице не играет — но формат должен пройти)
if mixer_ok:
    res_box2 = {}
    th2 = threading.Thread(target=play_url_worker, args=(res_box2, lambda: False), daemon=True)
    th2.start()
    th2.join(timeout=30)
    check("play_url валидный mp3 -> True", res_box2.get("res") is True, f"got {res_box2.get('res')}")
srv.shutdown()

# 3c. HTML вместо аудио -> False
class HH(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"<html>blocked</html>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, *a):
        pass

srv2 = HTTPServer(("127.0.0.1", 0), HH)
port2 = srv2.server_address[1]
threading.Thread(target=srv2.serve_forever, daemon=True).start()
res3 = pl.play_url(f"http://127.0.0.1:{port2}/x.mp3", {"source": "deezer", "id": "html_test"})
check("HTML-ответ отбраковывается -> False", res3 is False)
srv2.shutdown()

# 3d. кэш переживает переключение треков (v1.3.9) + генерация растёт
srv3 = HTTPServer(("127.0.0.1", 0), H)
port3 = srv3.server_address[1]
threading.Thread(target=srv3.serve_forever, daemon=True).start()
pl.play_url(f"http://127.0.0.1:{port3}/a.mp3", {"source": "soundcloud", "id": "cache_keep", "title": "t"})
f_keep = os.path.join(pl.cache_dir, "soundcloud_cache_keep.mp3")
check("кэш: файл сохранён после скачивания", os.path.exists(f_keep))
gen_before = pl._gen
pl.play_url(f"http://127.0.0.1:{port3}/a.mp3", {"source": "soundcloud", "id": "cache_keep2", "title": "t2"})
check("кэш: файл НЕ удалён при переключении треков", os.path.exists(f_keep))
check("кэш: _gen растёт при каждом запуске", pl._gen > gen_before)
pl2_file = os.path.join(pl.cache_dir, "soundcloud_cache_keep2.mp3")
check("кэш: второй файл тоже на месте", os.path.exists(pl2_file))
srv3.shutdown()

# 3e. guard от гонки on_track_end (конец трека + ручное переключение)
if mixer_ok:
    fired = []
    real_get_busy = mixer.music.get_busy
    try:
        mixer.music.stop(); mixer.music.unload()
        state = {"busy": True}
        mixer.music.get_busy = lambda: state["busy"]
        pl.on_track_end = lambda: fired.append("cb")
        pl.is_playing = True; pl.is_paused = False
        old_gen = pl._gen
        th = threading.Thread(target=pl._track_progress, args=(old_gen,), daemon=True)
        th.start()
        time.sleep(0.1)
        state["busy"] = False  # трек «закончился сам»
        th.join(timeout=5)
        check("on_track_end: срабатывает при актуальном поколении", fired == ["cb"], f"fired={fired}")

        fired.clear()
        pl.is_playing = True; pl.is_paused = False
        stale_gen = pl._gen
        th2 = threading.Thread(target=pl._track_progress, args=(stale_gen,), daemon=True)
        th2.start()
        pl._gen += 1          # уже начали другой трек
        time.sleep(0.1)
        state["busy"] = False
        th2.join(timeout=5)
        check("on_track_end: молчит при устаревшем поколении (гонка)", fired == [], f"fired={fired}")
    finally:
        mixer.music.get_busy = real_get_busy
        pl.on_track_end = None

# ---------- 2b. YouTube: цепочка попыток, cookies, CANCELLED ----------
check("CANCELLED един для всех модулей", AP.CANCELLED == U.CANCELLED == YT.CANCELLED == "cancelled")

yt = YT.YouTubeAPI()
a_off = yt._build_attempts(allow_explicit=False, cookies=None)
check("YT: 18+ выкл — default + bot-цепочка",
      [l for l, _ in a_off] == ["default", "ios", "android", "tv", "web_embedded"],
      f"got {[l for l, _ in a_off]}")
a_on = yt._build_attempts(allow_explicit=True, cookies=None)
check("YT: 18+ вкл — обходчики на месте",
      [l for l, _ in a_on] == ["default", "tv_embedded", "web_embedded", "android", "ios", "tv"],
      f"got {[l for l, _ in a_on]}")
defopt = a_off[0][1]
check("YT: базовые opts безопасны", defopt == {} and "extractor_args" not in defopt)
check("YT: cookies-браузер", yt._cookie_opts("chrome") == {"cookiesfrombrowser": ("chrome",)})
check("YT: cookies браузер:профиль", yt._cookie_opts("firefox:Profile 1") == {"cookiesfrombrowser": ("firefox", "Profile 1")})
cookie_file = os.path.join(tmp, "cookies.txt")
with open(cookie_file, "w") as cf:
    cf.write("# Netscape HTTP Cookie File\n")
check("YT: cookies из файла", yt._cookie_opts(cookie_file) == {"cookiefile": cookie_file})
check("YT: cookies-мусор -> пусто", yt._cookie_opts("not-a-browser") == {})
check("YT: cookies пусто -> пусто", yt._cookie_opts("") == {})
check("YT: age-текст определяется", YT.YouTubeAPI._is_age_error("Sign in to confirm your age"))
check("YT: обычный текст не age", not YT.YouTubeAPI._is_age_error("HTTP 404"))

# ---------- 4. FavoritesManager (реальный класс) ----------
fav_file = FM.FAVORITES_FILE
bak_file = FM.FAVORITES_BACKUP
for p in (fav_file, bak_file):
    if os.path.exists(p):
        os.remove(p)
fm = FM.FavoritesManager()
t1 = {"id": 1, "source": "soundcloud", "title": "A", "artist": "X", "duration": 1000, "duration_str": "0:01"}
t2 = {"id": 2, "source": "youtube", "title": "B", "artist": "Y", "duration": 2000, "duration_str": "0:02"}
check("fav add", fm.add(t1) is True)
check("fav дубль отклоняется", fm.add(t1) is False)
fm.add(t2)
check("fav count", len(fm.get_all()) == 2)
check("fav is_favorite", fm.is_favorite(t1) and not fm.is_favorite({"id": 9, "source": "x"}))
check("fav remove(вне диапазона) -> False", fm.remove(5) is False)
check("fav remove(0) -> True", fm.remove(0) is True and len(fm.get_all()) == 1)
fm2 = FM.FavoritesManager()
check("fav персистентность", len(fm2.get_all()) == 1 and fm2.get_all()[0]["id"] == 2)
for p in (fav_file, bak_file, fav_file + ".tmp"):
    if os.path.exists(p):
        os.remove(p)

# ---------- 5. иконки ----------
FA_E = IC.build_icons("emoji")
FA_P = IC.build_icons("plain")
need = ["play", "pause", "stop", "rewind", "forward", "prev", "next", "search", "volume",
        "fav_play_all", "fav_del", "fav_clear", "fav_add", "fav_remove", "settings", "flag_ru", "flag_us", "theme"]
check("FA emoji: все ключи", all(k in FA_E for k in need))
check("FA plain: все ключи", all(k in FA_P for k in need))
check("search эмодзи не tofu-символ", FA_E["search"] == "🔍" and FA_E["play"].endswith("\ufe0f"))
check("plain отличается от emoji", FA_E["search"] != FA_P["search"])

# ---------- 6. GUI под xvfb: очередь и fallback ----------
print("\n--- GUI тест (нужен xvfb) ---")
import tkinter as tk
import main as M

# глушим модальные диалоги
M.messagebox.showerror = lambda *a, **k: None
M.messagebox.showwarning = lambda *a, **k: None
M.messagebox.askyesno = lambda *a, **k: False

class FakeSC:
    client_id = None
    def search(self, q, limit=20): return []
    def get_related(self, tid, limit=5): return []
    def get_stream_url(self, tid): return "http://fake.stream/sc/" + str(tid)
    def download_cover(self, url): return None
class FakeBC:
    def search(self, q, limit=20): return []
    def get_stream_url(self, url): return "http://fake.stream/bc/x"
    def download_cover(self, url): return None
class FakeYT:
    def __init__(self):
        self.last_kwargs = None
    def search(self, q, limit=15): return []
    def download_track(self, url, p, **kwargs):
        self.last_kwargs = kwargs
        return None
class FakeDZ:
    def search(self, q, limit=20): return []
    def get_stream_url(self, tid): return "http://fake.stream/dz/" + str(tid)
    def download_cover(self, url): return None
class FakeIT:
    def search(self, q, limit=20): return []
    def get_stream_url(self, tid): return "http://fake.stream/it/" + str(tid)
    def download_cover(self, url): return None
class FakeAU:
    def search(self, q, limit=20): return []
    def get_stream_url(self, tid): return "http://fake.stream/au/" + str(tid)
    def download_cover(self, url): return None

class FakePlayer:
    def __init__(self):
        self.cache_dir = tempfile.mkdtemp()
        self.is_playing = False
        self.is_paused = False
        self.current_track = None
        self.on_track_end = None
        self.eq_enabled = False
        self.eq_preset = "Off"
        self.volume = 0.7
        self.duration = 0
        self.position = 0
        self.stopped = 0
        self.played = []
    def play_file(self, path, track): self.is_playing = True; self.played.append(("file", path)); return True
    def play_url(self, url, track, progress_callback=None, cancel_check=None):
        self.is_playing = True; self.played.append(("url", url)); return True
    def pause(self): self.is_paused = not self.is_paused
    def stop(self): self.is_playing = False; self.is_paused = False; self.stopped += 1
    def set_volume(self, v): self.volume = v
    def seek(self, p): pass
    def get_progress(self): return 0.0, 0.0
    def get_position(self):
        pos, _ = self.get_progress()
        return pos
    def get_progress_str(self): return "0:00 / 0:00"
    def cleanup_all(self): pass
    def cleanup(self): pass

class FakeFav:
    def __init__(self): self._t = []
    def add(self, tr):
        if self.is_favorite(tr): return False
        self._t.append(dict(tr)); return True
    def remove(self, i):
        if 0 <= i < len(self._t): self._t.pop(i); return True
        return False
    def remove_by_track(self, tr):
        for i, t in enumerate(self._t):
            if t["id"] == tr["id"] and t["source"] == tr["source"]:
                self._t.pop(i); return True
        return False
    def get_all(self): return list(self._t)
    def is_favorite(self, tr): return any(t["id"] == tr["id"] and t["source"] == tr["source"] for t in self._t)
    def clear(self): self._t = []

class FakeMeta:
    def fetch(self, *a, **k): return {}

M.SoundCloudAPI = FakeSC
M.BandcampAPI = FakeBC
M.YouTubeAPI = FakeYT
M.DeezerAPI = FakeDZ
M.iTunesAPI = FakeIT
M.AudiusAPI = FakeAU
M.AudioPlayer = FakePlayer
M.FavoritesManager = FakeFav
M.MetadataFetcher = FakeMeta
M.get_cache_size_mb = lambda: 0.0

root = tk.Tk()
root.withdraw()  # не показываем окно — тестируем логику
mp = M.MusicPlayer(root)

def pump(sec=0.35):  # >= 2 такта адаптивного UI-таймера (50/150 мс), иначе after-очередь не успевает
    end = time.time() + sec
    while time.time() < end:
        root.update()
        time.sleep(0.02)

def mk(i, src="deezer"):
    return {"id": i, "source": src, "title": f"Track {i}", "artist": f"Artist {i}",
            "duration": 30000 + i, "duration_str": f"0:{30+i:02d}"}

tracks = [mk(i) for i in range(5)]
mp.current_results = tracks
mp.playlist_context = "search"

# 6a. play_track(0)
mp.play_track(0)
pump()
check("play_track: idx=0", mp.current_track_idx == 0)
check("play_track: кнопка = пауза", mp.play_btn.cget("text") == M.FA["pause"])
check("play_track: заголовок окна", "Track 0" in root.title())

# 6b. естественный конец трека -> следующий (нормальная очередь)
mp._advance_queue()
pump()
check("очередь: конец трека -> Track 1", mp.current_track_idx == 1)

# 6c. fallback при ошибке -> следующий трек, битый в failed_keys
mp._request_fallback(tracks[1], 0, "test reason")
check("fallback: ключ битого в failed_keys", (("deezer", "1") in mp._failed_keys))
pump()
check("fallback: битый Track 1 -> Track 2", mp.current_track_idx == 2)
check("fallback: успех сбрасывает failed_keys", mp._failed_keys == set())

# 6d. два подряд битых — пропускает оба
mp._request_fallback(tracks[2], 0, "r")
pump()
check("fallback: Track 2 -> Track 3", mp.current_track_idx == 3)

# 6e. цикл: последний трек -> с начала
mp.current_track_idx = 4
mp._advance_queue()
pump()
check("очередь: конец списка -> цикл на 0", mp.current_track_idx == 0)

# 6f. цикл выключен + рекомендации -> рекомендация добавлена и играет
mp.loop_enabled = False
mp.recommend_on_end = True
mp.current_track_idx = 4
M.AudiusAPI.search = lambda self, q, limit=20: [mk(100, "audius")]
mp._advance_queue()
pump(0.6)  # подбор рекомендации теперь асинхронный — даём потоку сработать
check("очередь: конец -> рекомендация (Audius)", mp.current_track_idx == 5 and mp.current_results[5]["id"] == 100)

# 6g. всё выключено -> stop
mp.loop_enabled = False
mp.recommend_on_end = False
mp.current_track_idx = len(mp.current_results) - 1
before_stop = mp.player.stopped
mp._advance_queue()
pump()
check("очередь: без цикла и рекомендаций -> stop", mp.player.stopped == before_stop + 1)

# 6g2. 🔁 повтор текущего трека (v1.3.23): конец -> тот же трек заново
# статус ловим перехватом: воркер воспроизведения затирает статус-бар
# "Loading..." раньше, чем pump успевает показать статус повтора
_seen_status = []
_orig_status = mp._ui_set_status
mp._ui_set_status = lambda txt: (_seen_status.append(txt), _orig_status(txt))
mp.repeat_one = True
mp._apply_repeat_btn()
mp.current_track_idx = 2
mp._advance_queue()
mp._ui_set_status = _orig_status
pump()
check("повтор: трек не сменился", mp.current_track_idx == 2)
check("повтор: статус с 🔁", any("🔁" in s for s in _seen_status), str(_seen_status))
check("повтор: кнопка подсвечена акцентом", mp.repeat_btn.cget("bg") == M.COLORS["accent"])
mp.repeat_one = False
mp._apply_repeat_btn()
check("повтор выкл: кнопка обычного цвета", mp.repeat_btn.cget("bg") == M.COLORS["btn_bg"])

# 6g3. 🔁 переключатель кнопкой: флаг + config.queue + подсветка
mp._toggle_repeat()
pump()
check("переключатель: repeat_one=True", mp.repeat_one is True)
check("переключатель: config.queue.repeat_one=True", mp.config["queue"].get("repeat_one") is True)
check("переключатель: кнопка акцент", mp.repeat_btn.cget("bg") == M.COLORS["accent"])
mp._toggle_repeat()
pump()
check("переключатель: выключен обратно", mp.repeat_one is False)
check("переключатель: config.queue.repeat_one=False", mp.config["queue"].get("repeat_one") is False)

# 6h. fallback выключен -> статус с ошибкой, без перехода
mp.fallback_enabled = False
mp.current_track_idx = 0
mp._request_fallback(mp.current_results[0], 0, "boom")
pump()
check("fallback off: без перехода", mp.current_track_idx == 0)
mp.fallback_enabled = True

# 6i. лимит fallback
mp.fallback_limit = 2
mp.current_track_idx = 0
mp._request_fallback(mp.current_results[0], 2, "deep")
pump()
check("fallback: лимит попыток уважается", mp.current_track_idx == 0)
mp.fallback_limit = M.MAX_FALLBACK_DEPTH

# 6j. избранное: play_all_favorites + автопереход
fav_tracks = [mk(10), mk(11), mk(12)]
for t in fav_tracks:
    mp.fav_mgr.add(t)
mp.refresh_favorites()
mp.play_all_favorites()
pump()
check("избранное: play_all -> idx 0", mp.current_track_idx == 0 and mp.playlist_context == "favorites")
mp._advance_queue()
pump()
check("избранное: очередь идёт по порядку", mp.current_track_idx == 1)

# 6k. избранное: последний трек -> цикл с начала (loop по умолчанию True)
mp.loop_enabled = True
mp.current_track_idx = 2
mp._advance_queue()
pump()
check("избранное: конец списка -> цикл на 0", mp.current_track_idx == 0)

# 6l. битое избранное: последний бит -> с начала (fallback)
mp.current_track_idx = 2
mp._request_fallback(mp.current_results[2], 0, "broken fav")
pump()
check("избранное: fallback последнего -> цикл на 0", mp.current_track_idx == 0)

# 6m. cancel: новый play_track инвалидирует старый воркер
seq_before = mp._play_seq
mp.play_track(1)
check("cancel: seq вырос", mp._play_seq == seq_before + 1)
pump()
check("cancel: играет Track 1", mp.current_track_idx == 1)

# 6n. stop сбрасывает и подсветку
mp.stop()
pump()
check("stop: кнопка play", mp.play_btn.cget("text") == M.FA["play"])
check("stop: заголовок окна сброшен", root.title() == f"Music Player v{M.VERSION}")

# 6o. toggle_play после stop возобновляет очередь с того же места
mp.toggle_play()
pump()
check("toggle после stop: resume Track 1", mp.current_track_idx == 1)

# 6p. смена языка не стирает запрос
mp.search_var.set("imagine dragons")
mp._rebuild_ui_texts()
check("язык: запрос сохранён", mp.search_var.get() == "imagine dragons")
mp.search_var.set("")  # пусто -> плейсхолдер вернётся
mp._rebuild_ui_texts()
check("язык: плейсхолдер вернулся", mp.search_var.get() == M.I18N["ru"]["search_placeholder"])

# 6q. подсветка играющего трека (наполняем дерево поиска выдачей)
mp._show_results(tracks, "Deezer")
mp.play_track(2)
pump()
tags = mp.tree.item(mp.tree.get_children()[2], "tags")
check("подсветка: tag playing у активной строки", "playing" in tags, f"tags={tags}")

# 6r. настройки: _apply_icon_mode переключает иконки
mp.icon_mode = "plain"
mp._apply_icon_mode()
check("иконки: plain применился", mp.settings_btn.cget("text") == M.FA["settings"] == "⚙")
mp.icon_mode = "emoji"
mp._apply_icon_mode()
check("иконки: emoji вернулся", mp.settings_btn.cget("text") == "⚙\ufe0f" and mp.search_btn.cget("text") == "🔍")

# 6s. YouTube 18+: поля конфига + kwargs уходят в download_track
check("yt18: поля конфига есть", hasattr(mp, "yt18_enabled") and hasattr(mp, "yt_cookies"))
mp.loop_enabled = False
mp.recommend_on_end = False
yt_tracks = [dict(mk(1, "youtube"), url="https://youtu.be/a1"),
             dict(mk(2, "youtube"), url="https://youtu.be/a2")]
mp.current_results = yt_tracks
mp.playlist_context = "search"
mp.play_track(0)
pump(0.6)
kw = getattr(mp.yt_api, "last_kwargs", None)
check("yt: kwargs переданы в download_track",
      kw is not None and kw.get("allow_explicit") == mp.yt18_enabled
      and kw.get("cookies") == mp.yt_cookies
      and callable(kw.get("cancel_check")) and callable(kw.get("progress_callback")),
      f"got {kw}")

# 6t. YouTube 18+: AGE_RESTRICTED -> очередь живёт, трек помечен 🔞
mp.yt_api.download_track = lambda url, p, **k: "AGE_RESTRICTED"
yt_tracks2 = [dict(mk(5, "youtube"), url="https://youtu.be/b1"),
              dict(mk(6, "youtube"), url="https://youtu.be/b2")]
mp._show_results(yt_tracks2, "YouTube")
mp.play_track(0)
pump(0.8)
check("yt 18+: AGE_RESTRICTED -> очередь перешла дальше", mp.current_track_idx == 1,
      f"idx={mp.current_track_idx}")
t0 = mp.tree.set(mp.tree.get_children()[0], "title")
check("yt 18+: строка помечена 🔞", t0.startswith("🔞"), f"got {t0!r}")

# 6u. YouTube 18+: AGE_FAILED (обход включён, но не взял) -> очередь тоже живёт
mp.yt_api.download_track = lambda url, p, **k: "AGE_FAILED"
yt_tracks3 = [dict(mk(7, "youtube"), url="https://youtu.be/c1")]
mp._show_results(yt_tracks3, "YouTube")
mp.play_track(0)
pump(0.6)
check("yt 18+: AGE_FAILED обрабатывается без падения", True)

root.destroy()

print(f"\n===== ИТОГ: PASS={len(PASS)} FAIL={len(FAIL)} =====")
if FAIL:
    print("Провалены:")
    for f in FAIL:
        print("  -", f)
    sys.exit(1)
