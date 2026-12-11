"""Скриншоты v1.3.28: вкладка «♦ Плейлисты» (импорт + подбор) и диалог импорта.
PNG в /tmp/render/ и docs/screenshots/. Запуск:
DISPLAY=:99 SDL_AUDIODRIVER=dummy python3 scripts/shot_v1328.py
"""
import os
import sys
import json
import time

MUSIC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, MUSIC)
os.chdir(MUSIC)
os.environ["SDL_AUDIODRIVER"] = "dummy"

OUT = "/tmp/render"
os.makedirs(OUT, exist_ok=True)

import tkinter as tk
import main as M

# --- конфиг-песочница ---
CFG = os.path.join(MUSIC, "config.json")
PL = os.path.join(MUSIC, "playlists.json")
PLBAK = PL + ".bak"
bak = open(CFG, "rb").read() if os.path.exists(CFG) else None
pl_bak = open(PL, "rb").read() if os.path.exists(PL) else None
plbak_bak = open(PLBAK, "rb").read() if os.path.exists(PLBAK) else None
with open(CFG, "w", encoding="utf-8") as f:
    json.dump({"lang": "ru", "ui": {"theme": "dark", "icon_mode": "emoji"},
               "cache_limit_mb": 500, "setup_done": True}, f)
for p in (PL, PLBAK):
    if os.path.exists(p):
        os.remove(p)

import requests
from soundcloud_api import SoundCloudAPI
from audius_api import AudiusAPI

def _sc_stub(self):
    self.client_id = None
    self.s = requests.Session()

def _au_stub(self):
    self._active_endpoint = None

SoundCloudAPI._init_client_id = _sc_stub
AudiusAPI._select_endpoint = _au_stub


class FakeAudioPlayer(M.AudioPlayer):
    def __init__(self):
        real = object.__new__(M.AudioPlayer)
        self.__dict__.update({k: v for k, v in real.__dict__.items()})
        self.current_track = None
        self.is_playing = False
        self.is_paused = False
        self.cache_dir = os.path.join(MUSIC, "cache", "audio")
        os.makedirs(self.cache_dir, exist_ok=True)
        self.on_track_end = None
        self.volume = 0.7
        self.duration = 0.0

    def get_progress(self):
        return 0.0, 0.0

    def get_position(self):
        return 0.0

    def get_progress_str(self):
        return "0:00 / 0:00"

    def seek(self, pos):
        pass

    def pause(self):
        pass

    def stop(self):
        pass

    def set_volume(self, v):
        self.volume = v

    def play_file(self, path, track=None):
        return True

    def play_url(self, url, track=None, **kw):
        return True

    def cleanup_all(self):
        pass

    def cleanup(self):
        pass


M.AudioPlayer = FakeAudioPlayer

# фейковый YT-поиск: часть треков «находится», часть — нет (честный вид вкладки)
class FakeYT:
    FOUND = {
        "Get Lucky": {"id": "yt1", "source": "youtube", "title": "Daft Punk - Get Lucky (Official Audio)",
                      "artist": "Daft Punk", "url": "https://youtu.be/1", "duration": 249000,
                      "duration_str": "4:09", "artwork_url": ""},
        "Monster": {"id": "yt2", "source": "youtube", "title": "Skillet - Monster",
                    "artist": "Skillet", "url": "https://youtu.be/2", "duration": 192000,
                    "duration_str": "3:12", "artwork_url": ""},
        "Blinding Lights": {"id": "yt3", "source": "youtube",
                            "title": "The Weeknd - Blinding Lights",
                            "artist": "The Weeknd", "url": "https://youtu.be/3",
                            "duration": 200000, "duration_str": "3:20", "artwork_url": ""},
    }

    def search(self, q, limit=5):
        for k, v in self.FOUND.items():
            if k.lower() in q.lower():
                return [v]
        return []

    def download_track(self, url, output_path, **kw):
        return None


def shot(widget, name):
    out = os.path.join(OUT, name)
    try:
        from PIL import ImageGrab
        widget.update_idletasks()
        x, y = widget.winfo_rootx(), widget.winfo_rooty()
        w_, h_ = widget.winfo_width(), widget.winfo_height()
        img = ImageGrab.grab(xdisplay=os.environ.get("DISPLAY", ":99"),
                             bbox=(x, y, x + w_, y + h_))
        img.save(out)
        print("shot:", out, img.size)
    except Exception as e:
        print("shot fail:", name, e)


root = tk.Tk()
root.geometry("960x820+0+0")
mp = M.LRed(root)


def pump(sec=0.4):
    end = time.time() + sec
    while time.time() < end:
        root.update()
        time.sleep(0.02)


pump(0.5)

# ---------- импорт реалистичного плейлиста текстом ----------
pid = mp.pl_mgr.create("Rock Classics 2025", [
    {"artist": "Daft Punk", "title": "Get Lucky", "duration": 249000, "duration_str": "4:09"},
    {"artist": "Skillet", "title": "Monster", "duration": 192000, "duration_str": "3:12"},
    {"artist": "The Weeknd", "title": "Blinding Lights", "duration": 200000, "duration_str": "3:20"},
    {"artist": "Imagine Dragons", "title": "Bones", "duration": 166000, "duration_str": "2:46"},
    {"artist": "Måneskin", "title": "Zitti e buoni", "duration": 194000, "duration_str": "3:14"},
], source="spotify", source_url="https://open.spotify.com/playlist/37i9dQZF1DX0XUsuxWHRQd")
mp._pl_selected_id = pid
mp.refresh_playlists()
mp.notebook.select(3)
pump(0.3)

# диалог импорта поверх вкладки
mp._open_pl_import_dialog()
pump(0.4)
shot(root, "pl_dialog_dark.png")
# закрываем диалог
for w in root.winfo_children():
    if isinstance(w, tk.Toplevel):
        w.destroy()
mp._dialog_themed = []
pump(0.2)

# ---------- подбор в фоне (фейковый YT: 3 из 5 нашлись) ----------
mp.yt_api = FakeYT()
mp._pl_toggle_match()
deadline = time.time() + 15
while mp._pl_matching and time.time() < deadline:
    root.update()
    time.sleep(0.05)
pump(0.5)
shot(root, "playlists_dark.png")

# ---------- восстановление ----------
mp.pl_mgr.delete(pid)
try:
    root.destroy()
except Exception:
    pass
if bak is None:
    if os.path.exists(CFG):
        os.remove(CFG)
else:
    open(CFG, "wb").write(bak)
for path, old in ((PL, pl_bak), (PLBAK, plbak_bak)):
    if old is None:
        if os.path.exists(path):
            os.remove(path)
    else:
        open(path, "wb").write(old)

# копия в docs/screenshots
DOCS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "docs", "screenshots")
os.makedirs(DOCS, exist_ok=True)
import shutil
for name in ("playlists_dark.png", "pl_dialog_dark.png"):
    srcp = os.path.join(OUT, name)
    if os.path.exists(srcp):
        shutil.copy2(srcp, os.path.join(DOCS, name))
        print("copied ->", os.path.join(DOCS, name))
