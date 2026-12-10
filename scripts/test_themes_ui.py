"""
UI-тесты тем (под xvfb): живая смена без рестарта, галерея карточек на кнопке 🎨
(предпросмотр/двойной клик/отмена), чипы-свотчи в настройках, Ctrl+T,
сохранение в config, реестр виджетов не протекает.
"""
import os
import sys
import time
import tempfile
import shutil

PROJ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, PROJ)
os.chdir(PROJ)
os.environ["SDL_AUDIODRIVER"] = "dummy"

# Тест меняет config.json (ui.theme) — сохраняем копию и возвращаем в конце
_cfg_backup = None
_cfg_path = os.path.join(PROJ, "config.json")
if os.path.exists(_cfg_path):
    _cfg_backup = tempfile.mktemp(suffix=".json")
    shutil.copy2(_cfg_path, _cfg_backup)

def _restore_config():
    if _cfg_backup:
        shutil.copy2(_cfg_backup, _cfg_path)

import atexit
atexit.register(_restore_config)

PASS, FAIL = [], []

def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS " if cond else "FAIL ") + name + (f" | {extra}" if extra and not cond else ""))

# глушим модальные диалоги
import tkinter as tk
from tkinter import ttk
import json as _json
# тест ждёт СТАРТ с dark: текущий config.json мог остаться от мастера/других тестов
try:
    _cur = _json.load(open(_cfg_path, encoding="utf-8")) if os.path.exists(_cfg_path) else {}
except Exception:
    _cur = {}
_cur.setdefault("ui", {})["theme"] = "dark"
_cur["setup_done"] = True  # v1.3.20: без мастера
with open(_cfg_path, "w", encoding="utf-8") as _f:
    _json.dump(_cur, _f, ensure_ascii=False)

import main as M
M.messagebox.showerror = lambda *a, **k: None
M.messagebox.showwarning = lambda *a, **k: None
M.messagebox.askyesno = lambda *a, **k: False

from themes import THEMES, THEME_ORDER

# --- фейки (как в test_player_logic) ---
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
    def __init__(self): pass
    def search(self, q, limit=15): return []
    def download_track(self, url, p, **kwargs): return None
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
root.withdraw()
mp = M.MusicPlayer(root)

def pump(sec=0.35):
    end = time.time() + sec
    while time.time() < end:
        root.update()
        time.sleep(0.02)

pump()

# 1. Стартовая тема — dark по умолчанию
check("старт: theme_key=dark", mp.theme_key == "dark")
check("старт: root bg = dark bg", root.cget("bg") == THEMES["dark"]["bg"])
check("старт: play_btn акцентный", mp.play_btn.cget("bg") == THEMES["dark"]["accent"])
check("старт: кнопка темы есть", getattr(mp, "theme_btn", None) is not None)

# 2. Реестр: ни один тематический виджет не потерян
check("реестр: >= 50 виджетов", len(mp._themed) >= 50, str(len(mp._themed)))
check("реестр: root зарегистрирован", any(w is root for w, _ in mp._themed))

# 3. Живое переключение во все темы подряд — ни один виджет не упал
for key in THEME_ORDER:
    ok = mp._set_theme(key, save=False)
    pump(0.25)
    ok_root = root.cget("bg") == THEMES[key]["bg"]
    ok_entry = mp.search_entry.cget("bg") == THEMES[key]["bg_tertiary"]
    ok_status = mp.status_label.cget("fg") == THEMES[key]["fg_secondary"]
    check(f"переключение {key}", ok and ok_root and ok_entry and ok_status,
          f"root={root.cget('bg')} entry={mp.search_entry.cget('bg')}")

# 4. Прогресс-бар перекрашивается
mp._set_theme("ocean", save=False); pump(0.2)
check("прогресс: fill = акцент темы", mp.progress_bar._fill_color == THEMES["ocean"]["progress_fill"])
check("прогресс: bg дорожки", mp.progress_bar._bg_color == THEMES["ocean"]["progress_bg"])

# 5. Зебра-теги перекрашиваются под тему
mp.current_results = [{"id": i, "source": "deezer", "title": f"T{i}", "artist": f"A{i}",
                       "duration": 1000, "duration_str": "0:01"} for i in range(6)]
mp._show_results(mp.current_results, "Deezer")
pump()
items = mp.tree.get_children()
tags0 = mp.tree.item(items[0], "tags")
tags1 = mp.tree.item(items[1], "tags")
check("зебра: теги even/odd расставлены", "even" in tags0 and "odd" in tags1, f"{tags0} {tags1}")
even_bg = mp.tree.tag_configure("even")["background"]
check("зебра: цвет тега = цвет темы", even_bg == THEMES["ocean"]["zebra"], str(even_bg))

# 6. Кнопка 🎨 открывает галерею тем: карточки, живой предпросмотр, отмена/применение
check("кнопка темы есть", getattr(mp, "theme_btn", None) is not None)
first = mp.theme_key
# v1.3.23+: хук 🔁-кнопки (_apply_repeat_btn) живёт в реестре ПОСТОЯННО по дизайну
# (перекраска повтор-кнопки при каждой смене темы), поэтому количества галереи
# считаем ОТНОСИТЕЛЬНО базы, а не от нуля.
hooks_base = len(mp._theme_ui_hooks)
mp._open_theme_picker(); pump(0.4)
check("галерея: открылась", mp._theme_win is not None and mp._theme_win.winfo_exists())
check("галерея: хук рамки зарегистрирован", len(mp._theme_ui_hooks) == hooks_base + 1,
      str(len(mp._theme_ui_hooks)))
mp._theme_preview("latte"); pump(0.3)
check("галерея: предпросмотр latte применился", mp.theme_key == "latte")
check("галерея: предпросмотр НЕ сохранён", mp.config.get("ui", {}).get("theme") != "latte")
mp._picker_cancel(); pump(0.3)
check("галерея: отмена вернула тему", mp.theme_key == first, mp.theme_key)
check("галерея: окно закрылось", mp._theme_win is None)
check("галерея: хук снят", len(mp._theme_ui_hooks) == hooks_base, str(len(mp._theme_ui_hooks)))
# двойной клик по карточке = применить и сохранить в конфиг
mp._open_theme_picker(); pump(0.3)
mp._theme_preview("cyber"); pump(0.2)
mp._picker_apply(); pump(0.3)
check("галерея: apply применил и сохранил",
      mp.theme_key == "cyber" and mp.config.get("ui", {}).get("theme") == "cyber")
check("галерея: apply закрыл окно", mp._theme_win is None)
check("галерея: apply снял хук", len(mp._theme_ui_hooks) == hooks_base, str(len(mp._theme_ui_hooks)))
# повторный вызов не плодит окон
mp._open_theme_picker(); pump(0.2)
mp._open_theme_picker(); pump(0.2)
_tops = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]
check("галерея: повторное открытие — одно окно", len(_tops) == 1, str(len(_tops)))
mp._picker_cancel(); pump(0.2)

# 7. Ctrl+T тоже циклит (слепой перебор остался как быстрый путь)
before = mp.theme_key
mp._hotkey_next_theme()
pump(0.2)
check("Ctrl+T: тема сменилась", mp.theme_key != before)
check("Ctrl+T: конфиг сохранён", mp.config.get("ui", {}).get("theme") == mp.theme_key)

# 8. Настройки: чипы-свотчи вместо комбобокса — предпросмотр и отмена возвращают тему
theme_before = mp.theme_key
mp._open_settings()
pump(0.4)
check("настройки: окно открылось", getattr(mp, "_dialog_themed", None) is not None)
chips = getattr(mp, "_settings_chips", None)
check("настройки: 9 чипов тем", isinstance(chips, dict) and len(chips) == len(THEME_ORDER),
      str(type(chips)) + str(len(chips) if chips else 0))
if chips:
    mp._theme_preview("light"); pump(0.3)
    check("чипы: предпросмотр применился", mp.theme_key == "light")
    check("чипы: предпросмотр НЕ сохранён", mp.config.get("ui", {}).get("theme") != "light")
    # отмена — тема возвращается
    cancel_btn = None
    for tl2 in root.winfo_children():
        if isinstance(tl2, tk.Toplevel):
            for w2 in tl2.winfo_children():
                if isinstance(w2, tk.Frame):
                    for b in w2.winfo_children():
                        if isinstance(b, tk.Button) and b.cget("text") == mp.t("set_cancel"):
                            cancel_btn = b
    if cancel_btn:
        cancel_btn.invoke()
        pump(0.3)
        check("чипы: отмена вернула тему", mp.theme_key == theme_before, mp.theme_key)
    else:
        check("чипы: кнопка отмены найдена", False)

# 9. Реестр чист: умершие диалоги выкинуты, хуки выбора тем сняты
dead = [w for w, _ in mp._themed if not w.winfo_exists()]
check("реестр: без мёртвых виджетов", len(dead) == 0, str(len(dead)))
check("хуки выбора тем сняты", len(mp._theme_ui_hooks) == hooks_base, str(len(mp._theme_ui_hooks)))

# 10. Светлая тема: Play-кнопка остаётся акцентной и читаемой
mp._set_theme("light", save=False); pump(0.2)
check("light: play_btn акцент", mp.play_btn.cget("bg") == THEMES["light"]["accent"])
check("light: play_btn текст белым", mp.play_btn.cget("fg") == THEMES["light"]["accent_fg"])

root.destroy()
print(f"\n===== ИТОГ: PASS={len(PASS)} FAIL={len(FAIL)} =====")
for f in FAIL:
    print("  FAIL:", f)
sys.exit(1 if FAIL else 0)
