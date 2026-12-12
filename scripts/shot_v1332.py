"""Скриншоты v1.3.32: три вида интерфейса — Default / Spotify / Nuclear.
PNG в /tmp/render/. Запуск:
DISPLAY=:98 SDL_AUDIODRIVER=dummy MP_SETUP=0 python3 scripts/shot_v1332.py
"""
import os
import sys
import json

MUSIC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, MUSIC)
os.chdir(MUSIC)
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["MP_SETUP"] = "0"

OUT = "/tmp/render"
os.makedirs(OUT, exist_ok=True)

import tkinter as tk
import main as M

# --- конфиг-песочница: старт в default, dark-тема ---
CFG = os.path.join(MUSIC, "config.json")
bak = open(CFG, "rb").read() if os.path.exists(CFG) else None
with open(CFG, "w", encoding="utf-8") as f:
    json.dump({"lang": "en", "ui": {"theme": "dark", "icon_mode": "emoji", "layout": "default"},
               "cache_limit_mb": 500, "setup_done": True}, f)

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

    def get_progress(self):
        return 42.7, 272.0

    def play_file(self, path, track=None):
        return False

    def play_url(self, url, track=None, **kw):
        return False


M.AudioPlayer = FakeAudioPlayer

from PIL import ImageGrab


def shot(name):
    root.update()
    x = root.winfo_rootx(); y = root.winfo_rooty()
    w = root.winfo_width(); h = root.winfo_height()
    img = ImageGrab.grab(bbox=(x, y, x + w, y + h))
    img.save(os.path.join(OUT, name))
    print("скриншот:", name, img.size)


root = tk.Tk()
root.geometry("960x800+0+0")
mp = M.LRed(root)
root.attributes("-topmost", True)
root.update()

# фейковая выдача: списки и Очередь Nuclear выглядят живыми
queue = [
    {"artist": "Rammstein", "title": "Sonne", "source": "sc", "id": "1", "duration_str": "4:32"},
    {"artist": "Linkin Park", "title": "Numb", "source": "yt", "id": "2", "duration_str": "3:07"},
    {"artist": "Evanescence", "title": "Bring Me to Life", "source": "dz", "id": "3", "duration_str": "3:57"},
    {"artist": "Depeche Mode", "title": "Enjoy the Silence", "source": "sc", "id": "4", "duration_str": "4:15"},
]
mp._show_results(queue, "SoundCloud")
mp.current_track_idx = 0
mp.player.is_playing = True
mp._apply_metadata({"artist": "Rammstein", "title": "Sonne", "album": "Mutter",
                    "genre": "Neue Deutsche Härte", "year": "2001"}, with_cover=False)
root.update()

# 1) Default
mp._apply_interface("default", save=False)
root.update()
shot("v1332_default.png")

# 2) Spotify (сайдбар + player-бар)
mp._apply_interface("spotify", save=False)
root.update()
shot("v1332_spotify.png")

# 3) Spotify: медиатека через навигацию
mp._nav_to("fav")
root.update()
shot("v1332_spotify_library.png")

# 4) Nuclear (рейка + баннер + Очередь)
mp._apply_interface("nuclear", save=False)
root.update()
shot("v1332_nuclear.png")

root.destroy()
if bak is not None:
    open(CFG, "wb").write(bak)
else:
    os.remove(CFG)
print("OK")
