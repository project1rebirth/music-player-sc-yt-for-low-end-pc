"""Быстрый смоук галереи тем и чипов настроек (v1.3.17)."""
import os, sys, time
PROJ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, PROJ)
os.chdir(PROJ)
os.environ["SDL_AUDIODRIVER"] = "dummy"

import tkinter as tk
import main as M
from themes import THEMES, THEME_ORDER

class FakeSC:
    client_id = None
    def search(self, q, limit=20): return []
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
    def play_file(self, path, track): return True
    def play_url(self, url, track, progress_callback=None, cancel_check=None): return True
    def pause(self): pass
    def stop(self): pass
    def set_volume(self, v): pass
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

root = tk.Tk(); root.withdraw()
mp = M.MusicPlayer(root)

def pump(sec=0.3):
    end = time.time() + sec
    while time.time() < end:
        root.update(); time.sleep(0.02)

pump()

fails = []
def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + (f" | {extra}" if extra and not cond else ""))
    if not cond: fails.append(name)

# --- галерея ---
# v1.3.23+: хук 🔁-кнопки (_apply_repeat_btn) в реестре ПОСТОЯННЫЙ — количества
# галереи считаем относительно базы, а не от нуля.
hooks_base = len(mp._theme_ui_hooks)
mp._open_theme_picker(); pump(0.4)
check("picker открылся", mp._theme_win is not None and mp._theme_win.winfo_exists())
check("хук галереи зарегистрирован", len(mp._theme_ui_hooks) == hooks_base + 1,
      str(len(mp._theme_ui_hooks)))
theme_before = mp.theme_key
mp._theme_preview("latte"); pump(0.2)
check("предпросмотр latte применился", mp.theme_key == "latte")
check("root bg = latte", root.cget("bg") == THEMES["latte"]["bg"])
check("конфиг НЕ сохранён при предпросмотре", mp.config.get("ui", {}).get("theme") != "latte")
check("статус показал имя темы", "Латте" in mp.status_label.cget("text"))
mp._theme_preview("cyber"); pump(0.2)
check("предпросмотр cyber", mp.theme_key == "cyber" and root.cget("bg") == THEMES["cyber"]["bg"])
# двойной клик = применить и закрыть
mp._theme_preview("gta6"); pump(0.1)
mp._picker_apply(); pump(0.3)
check("apply: тема gta6", mp.theme_key == "gta6")
check("apply: конфиг сохранён", mp.config.get("ui", {}).get("theme") == "gta6")
check("apply: окно закрылось", mp._theme_win is None)
check("apply: хук снят", len(mp._theme_ui_hooks) == hooks_base, str(len(mp._theme_ui_hooks)))

# повторное открытие не плодит окон
theme_before2 = mp.theme_key  # к чему должна вернуться отмена этого окна
mp._open_theme_picker(); pump(0.2)
mp._open_theme_picker(); pump(0.2)
wins = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]
check("повторное открытие: одно окно", len(wins) == 1, str(len(wins)))
# отмена возвращает тему к состоянию на момент открытия окна
mp._theme_preview("light"); pump(0.1)
mp._picker_cancel(); pump(0.3)
check("cancel: тема вернулась", mp.theme_key == theme_before2, mp.theme_key)
check("cancel: хук снят", len(mp._theme_ui_hooks) == hooks_base, str(len(mp._theme_ui_hooks)))

# --- чипы настроек ---
mp._open_settings(); pump(0.4)
chips = getattr(mp, "_settings_chips", None)
check("чипы найдены", isinstance(chips, dict) and len(chips) == len(THEME_ORDER))
settings_theme_before = mp.theme_key
mp._theme_preview("ocean"); pump(0.2)
check("чипы: предпросмотр ocean", mp.theme_key == "ocean")
check("чипы: конфиг не сохранён", mp.config.get("ui", {}).get("theme") != "ocean")
# закрытие настроек через отмену возвращает тему
# найдём кнопку отмены
cancel_btn = None
for tl in root.winfo_children():
    if isinstance(tl, tk.Toplevel):
        for f in tl.winfo_children():
            for b in (f.winfo_children() if isinstance(f, tk.Frame) else []):
                if isinstance(b, tk.Button) and b.cget("text") == mp.t("set_cancel"):
                    cancel_btn = b
if cancel_btn:
    cancel_btn.invoke(); pump(0.3)
    check("настройки: отмена вернула тему", mp.theme_key == settings_theme_before, mp.theme_key)
check("настройки: хуки сняты", len(mp._theme_ui_hooks) == hooks_base)
check("реестр без мёртвых", all(w.winfo_exists() for w, _ in mp._themed))

# Ctrl+T циклит по 9 темам
order = list(THEME_ORDER)
cur = mp.theme_key
mp._hotkey_next_theme(); pump(0.2)
nxt = order[(order.index(cur) + 1) % len(order)]
check("Ctrl+T: следующая по порядку", mp.theme_key == nxt, f"{cur} -> {mp.theme_key} (ожидался {nxt})")

root.destroy()
print("\n===== SMOKE:", "FAIL " + str(fails) if fails else "ALL OK", "=====")
sys.exit(1 if fails else 0)
