"""Скриншоты v1.3.29: панель управления с 🔀/⏱ + диалог таймера сна + карточка
«Продолжить: …» возобновления. PNG в /tmp/render/. Запуск:
DISPLAY=:99 SDL_AUDIODRIVER=dummy python3 scripts/shot_v1329.py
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

# --- конфиг-песочница: возобновление с треком на 42-й секунде ---
CFG = os.path.join(MUSIC, "config.json")
bak = open(CFG, "rb").read() if os.path.exists(CFG) else None
with open(CFG, "w", encoding="utf-8") as f:
    json.dump({"lang": "ru", "ui": {"theme": "dark", "icon_mode": "emoji"},
               "cache_limit_mb": 500, "setup_done": True,
               "playback": {"resume": True,
                            "last": {"track": {"id": "dz_1", "source": "deezer",
                                               "artist": "Rammstein", "title": "Sonne",
                                               "duration": 272, "duration_str": "4:32",
                                               "url": "https://ex/sonne"},
                                     "position": 42.7}}}, f)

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


def shot(name, widget=None):
    root.update()
    x = root.winfo_rootx(); y = root.winfo_rooty()
    w = root.winfo_width(); h = root.winfo_height()
    if widget is not None:
        x = widget.winfo_rootx(); y = widget.winfo_rooty()
        w = widget.winfo_width(); h = widget.winfo_height()
    img = ImageGrab.grab(bbox=(x, y, x + w, y + h))
    img.save(os.path.join(OUT, name))
    print("скриншот:", name, img.size)


root = tk.Tk()
root.geometry("960x800+0+0")
mp = M.LRed(root)
# панель текста закрыта, окно поверх
root.attributes("-topmost", True)
root.update()

# 1) главное окно: карточка «Продолжить: …» + новый ряд кнопок с 🔀 и ⏱
shot("v1329_main.png")

# 2) панель управления крупно
shot("v1329_controls.png", widget=mp.play_btn.master)

# 3) диалог таймера сна
mp._open_sleep_dialog()
root.update()
for w in root.winfo_children():
    if isinstance(w, tk.Toplevel) and w.title() == mp.t("sleep_title"):
        w.attributes("-topmost", True)
        w.update()
        shot("v1329_sleep.png", widget=w)
        w.destroy()

# 4) 🔀 включён: подсветка + отсчёт таймера 15 мин
mp._toggle_shuffle()
mp._set_sleep_timer(15)
root.update()
shot("v1329_shuffle_sleep.png", widget=mp.play_btn.master)
mp._cancel_sleep()
mp._toggle_shuffle()

root.destroy()

# восстановить конфиг
if bak is not None:
    open(CFG, "wb").write(bak)
else:
    os.remove(CFG)
print("OK")
