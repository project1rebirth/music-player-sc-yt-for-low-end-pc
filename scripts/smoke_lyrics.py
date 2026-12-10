"""Смоук «Текст песни как в Spotify» (v1.3.18): панель 🎤/Ctrl+L, синхронизация,
клик-перемотка, follow, темы, язык, переключение трека, конфиг."""
import os, sys, time, tempfile
PROJ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, PROJ)
os.chdir(PROJ)
os.environ["SDL_AUDIODRIVER"] = "dummy"

import tkinter as tk
import main as M
from themes import THEMES, apply_theme

class FakeSC:
    client_id = None
    def search(self, q, limit=20): return []
    def get_related(self, tid, limit=5): return []
    def get_stream_url(self, tid): return "http://f/" + str(tid)
    def download_cover(self, url): return None
class FakeBC:
    def search(self, q, limit=20): return []
    def get_stream_url(self, url): return "http://f/bc"
    def download_cover(self, url): return None
class FakeYT:
    def search(self, q, limit=15): return []
    def download_track(self, url, p, **k): return None
class FakeDZ:
    def search(self, q, limit=20): return []
    def get_stream_url(self, tid): return "http://f/dz"
    def download_cover(self, url): return None
class FakeIT:
    def search(self, q, limit=20): return []
    def get_stream_url(self, tid): return "http://f/it"
    def download_cover(self, url): return None
class FakeAU:
    def search(self, q, limit=20): return []
    def get_stream_url(self, tid): return "http://f/au"
    def download_cover(self, url): return None

class FakePlayer:
    def __init__(self):
        self.is_playing = False; self.is_paused = False
        self.current_track = None; self.on_track_end = None
        self.eq_enabled = False; self.eq_preset = "Off"
        self.volume = 0.7; self.duration = 0; self.position = 0
        self._current_file = None
        self.seeks = []
    def play_file(self, path, track): return True
    def play_url(self, url, track, progress_callback=None, cancel_check=None): return True
    def pause(self): pass
    def stop(self): pass
    def set_volume(self, v): pass
    def seek(self, p): self.seeks.append(p)
    def get_progress(self): return self.position, self.duration
    def get_position(self):
        pos, _ = self.get_progress()
        return pos
    def get_progress_str(self): return "0:00 / 0:00"
    def cleanup_all(self): pass
    def cleanup(self): pass
class FakeFav:
    def __init__(self): self._t = []
    def add(self, tr): return True
    def remove(self, i): return True
    def remove_by_track(self, tr): return True
    def get_all(self): return []
    def is_favorite(self, tr): return False
class FakeMeta:
    def fetch(self, *a, **k): return {}

M.SoundCloudAPI = FakeSC; M.BandcampAPI = FakeBC; M.YouTubeAPI = FakeYT
M.DeezerAPI = FakeDZ; M.iTunesAPI = FakeIT; M.AudiusAPI = FakeAU
M.AudioPlayer = FakePlayer; M.FavoritesManager = FakeFav; M.MetadataFetcher = FakeMeta

root = tk.Tk()
mp = M.MusicPlayer(root)

def pump(sec=0.3):
    end = time.time() + sec
    while time.time() < end:
        root.update(); time.sleep(0.02)

fails = []
def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + (f" | {extra}" if extra and not cond else ""))
    if not cond: fails.append(name)

pump(0.3)

# --- 1. старт: панель закрыта ---
check("старт: панель закрыта", not mp._lyrics_open and mp.lyrics_panel is None)

# --- 2. открытие без трека ---
mp._show_lyrics_panel(); pump(0.3)
check("панель открылась", mp._lyrics_open and mp.lyrics_panel is not None)
check("панель в дереве", mp.lyrics_panel.winfo_exists())
check("конфиг сохранил lyrics_open=True", mp.config.get("ui", {}).get("lyrics_open") is True)
check("сообщение «включите трек»", mp.t("lyrics_no_track") in mp.lyrics_panel.lbl_state.cget("text"),
      mp.lyrics_panel.lbl_state.cget("text"))

# --- 3. повторное открытие не плодит панелей ---
mp._show_lyrics_panel(); pump(0.2)
check("повторное открытие: одна панель", mp.lyrics_panel is not None and mp.lyrics_panel.winfo_exists())

# --- 4. Ctrl+L закрывает панель ---
mp._hotkey_toggle_lyrics(); pump(0.3)
check("Ctrl+L закрыл панель", not mp._lyrics_open and mp.lyrics_panel is None)
check("конфиг сохранил lyrics_open=False", mp.config.get("ui", {}).get("lyrics_open") is False)

# --- 5. фейковый играющий трек + стаб фетчера ---
LYRICS = [
    (0.0, "Первый куплет — первая строка"),
    (4.0, "Вторая строка куплета"),
    (8.0, "Начинается припев, мы вместе поём его"),
    (12.0, "И припев продолжается"),
    (16.0, "Второй куплет начинается"),
    (20.0, "Финальная строка песни"),
]
class StubFetcher:
    def __init__(self): self.calls = []
    def fetch(self, artist, title, duration=None, audio_path=None):
        self.calls.append((artist, title, duration, audio_path))
        return {"kind": "synced", "lines": LYRICS, "plain": None,
                "source": "lrclib", "instrumental": False}

track = {"source": "soundcloud", "id": "1", "artist": "Тест Артист",
         "title": "Тестовая песня", "duration": 24000, "url": "http://x"}
mp.current_results = [track]
mp.current_track_idx = 0
mp.player.is_playing = True
mp.player.duration = 24.0
mp.player.position = 0.0
mp._lyrics_fetcher = StubFetcher()

mp._hotkey_toggle_lyrics(); pump(0.4)
check("Ctrl+L открыл панель с треком", mp._lyrics_open and mp.lyrics_panel is not None)
check("фетч вызван один раз", len(mp._lyrics_fetcher.calls) == 1, str(mp._lyrics_fetcher.calls))
c_artist, c_title, c_dur, c_audio = mp._lyrics_fetcher.calls[0]
check("фетч получил артиста/тайтл", c_artist == "Тест Артист" and c_title == "Тестовая песня")
check("фетч получил длительность из плеера", abs(c_dur - 24.0) < 0.5, str(c_dur))
check("строки отрисованы", len(mp.lyrics_panel._chunks) >= len(LYRICS), str(len(mp.lyrics_panel._chunks)))
check("статус «синхронизировано»", "синхронизировано" in mp.lyrics_panel.lbl_state.cget("text"))

# --- 6. тик позиции подсвечивает текущую строку ---
mp.player.position = 9.0
mp._schedule_ui_update(); pump(0.25)
check("позиция 9с -> строка 2 (припев 8с)", mp.lyrics_panel._cur == 2, str(mp.lyrics_panel._cur))
mp.player.position = 21.0
mp._schedule_ui_update(); pump(0.25)
check("позиция 21с -> строка 5", mp.lyrics_panel._cur == 5, str(mp.lyrics_panel._cur))

# --- 7. клик по строке = seek (учитывая скролл-офсет канваса) ---
mp.player.seeks.clear()
content_y = mp.lyrics_panel._chunks[2][0]
window_y = content_y - mp.lyrics_panel.canvas.canvasy(0)
mp.lyrics_panel._on_click(type("E", (), {"x": 60, "y": int(window_y)})())
pump(0.1)
check("клик по строке 2 -> seek(8.0)", 8.0 in mp.player.seeks, str(mp.player.seeks))

# --- 8. смена темы при открытой панели ---
mp._set_theme("latte", save=False); pump(0.3)
fill_dim, fill_cur = None, None
for (_, cid, role) in mp.lyrics_panel._chunks:
    tags = mp.lyrics_panel.canvas.gettags(cid)
    if role == "dim" and tags[0] == "line":
        if int(tags[1]) == 5:
            fill_cur = mp.lyrics_panel.canvas.itemcget(cid, "fill")
        elif int(tags[1]) == 0:
            fill_dim = mp.lyrics_panel.canvas.itemcget(cid, "fill")
check("тема latte: текущая = fg", fill_cur == THEMES["latte"]["fg"], str(fill_cur))
check("тема latte: прочие = fg_secondary", fill_dim == THEMES["latte"]["fg_secondary"], str(fill_dim))
check("панель фон = bg latte", mp.lyrics_panel.cget("bg") == THEMES["latte"]["bg"])
mp._set_theme("dark", save=False); pump(0.2)

# --- 9. смена языка при открытой панели ---
mp._set_lang("en"); pump(0.3)
check("панель на английском", "Lyrics" in mp.lyrics_panel.lbl_title.cget("text"),
      mp.lyrics_panel.lbl_title.cget("text"))
mp._set_lang("ru"); pump(0.3)
check("панель снова на русском", "Текст песни" in mp.lyrics_panel.lbl_title.cget("text"))

# --- 10. смена трека при открытой панели: сброс в loading + новый фетч ---
track2 = {"source": "youtube", "id": "2", "artist": "Другой Артист",
          "title": "Другая песня", "duration": 30000, "url": "http://y"}
mp.current_results = [track, track2]
mp.current_track_idx = 1
mp._lyrics_on_track_start(track2); pump(0.4)
check("смена трека: второй фетч", len(mp._lyrics_fetcher.calls) == 2, str(len(mp._lyrics_fetcher.calls)))
check("смена трека: результат второго показан", mp.lyrics_panel._cur >= 0 or mp.lyrics_panel._lines)

# --- 11. закрытие панели: подчистка ---
mp._hide_lyrics_panel(); pump(0.3)
check("панель закрыта и уничтожена", not mp._lyrics_open and mp.lyrics_panel is None)
check("конфиг lyrics_open=False", mp.config.get("ui", {}).get("lyrics_open") is False)

# --- 12. панель не открывается повторно через toggle после закрытия ---
mp._toggle_lyrics(); pump(0.3)
check("toggle: панель снова открыта", mp._lyrics_open and mp.lyrics_panel is not None)
mp._toggle_lyrics(); pump(0.3)
check("toggle: панель снова закрыта", not mp._lyrics_open)

# --- 12b. ✕ в шапке панели закрывает панель, ровно один вызов on_close ---
mp._toggle_lyrics(); pump(0.4)
p = mp.lyrics_panel
orig_close = p._on_close
calls = {"n": 0}
def _wrapped_close():
    calls["n"] += 1
    orig_close()
p._on_close = _wrapped_close
p._close_clicked(); pump(0.3)
check("✕ в шапке: on_close вызван один раз", calls["n"] == 1, str(calls["n"]))
check("✕ в шапке: панель закрыта", not mp._lyrics_open and mp.lyrics_panel is None)

# --- скриншот для визуальной проверки ---
mp._toggle_lyrics(); pump(0.5)
mp.player.position = 9.0
mp._schedule_ui_update(); pump(0.5)
try:
    from PIL import ImageGrab
    img = ImageGrab.grab(xdisplay=":99")
    img.save("/tmp/lyrics_panel.png")
    print("PASS скриншот сохранён /tmp/lyrics_panel.png")
except Exception as e:
    print("SKIP скриншот:", e)

root.destroy()
print("\n===== SMOKE:", "FAIL " + str(fails) if fails else "ALL OK", "=====")
sys.exit(1 if fails else 0)
