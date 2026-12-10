"""
Скриншот карточки метаданных + окна «О треке» под Xvfb (визуальная проверка UI).
Запуск: DISPLAY=:99 python3 scripts/test_ui_screenshot.py
"""
import os
import sys

MUSIC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, MUSIC)
os.chdir(MUSIC)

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

import tkinter as tk
import main as m


# Заглушка AudioPlayer (в песочнице нет звуковой карты)
class FakeAudioPlayer:
    def __init__(self):
        self.current_track = None
        self.is_playing = False
        self.is_paused = False
        self.cache_dir = os.path.join(MUSIC, "cache", "audio")
        os.makedirs(self.cache_dir, exist_ok=True)
        self.on_track_end = None
        self.volume = 0.7
        self.eq_enabled = False
        self.eq_preset = "Off"
        self.eq_bass_gain = 5.0
        self.eq_bass_freq = 80
        self.eq_bass_width = 80
        self.eq_mid_gain = 0.0
        self.eq_treble_gain = 2.0

    def get_progress(self):
        return 0.0, 0.0

    def get_position(self):
        pos, _ = self.get_progress()
        return pos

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
        return False

    def play_url(self, url, track=None, **kw):
        return False

    def cleanup_all(self):
        pass

    def cleanup(self):
        pass


m.AudioPlayer = FakeAudioPlayer

OUT = "/tmp/render"
os.makedirs(OUT, exist_ok=True)

root = tk.Tk()
root.geometry("960x780+0+0")
mp = m.MusicPlayer(root)

# Заполняем поиск «реалистичной» выдачей с метаданными
results = [
    {"id": "1", "source": "soundcloud", "artist": "Daft Punk", "title": "One More Time (Radio Edit)",
     "album": "Discovery", "year": "2001", "genre": "French House",
     "duration": 320000, "duration_str": "5:20", "artwork_url": ""},
    {"id": "2", "source": "itunes", "artist": "Daft Punk", "title": "Get Lucky (feat. Pharrell Williams)",
     "album": "Random Access Memories", "year": "2013", "genre": "Dance",
     "duration": 369000, "duration_str": "6:09", "artwork_url": ""},
    {"id": "3", "source": "youtube", "artist": "Daft Punk", "title": "Around the World / Harder Better Faster Stronger",
     "duration": 254000, "duration_str": "4:14", "artwork_url": ""},
]
mp._show_results(results, "SoundCloud")

# Карточка: «играющий» трек с метаданными
mp._set_source_badge("soundcloud", active=True)
mp.track_label.configure(text="One More Time (Radio Edit)")
mp.artist_label.configure(text=mp._artist_line(results[0]))
meta = {"tags": ["French House", "Electronic"], "bio":
        "Daft Punk — французский электронный дуэт, образованный в 1993 году Томом Бангальтером и Ги-Мануэлем де Омем-Кристо. "
        "Считается одной из самых влиятельных групп в истории танцевальной музыки.",
        "album": "Discovery", "year": "2001", "album_image": None, "artist_image": None,
        "source_used": ["itunes", "musicbrainz"]}
mp._apply_metadata(meta)
mp.tree.selection_set(mp.tree.get_children()[0])
root.update()
root.after(600, lambda: None)
root.update()
root.grab_set()
try:
    from PIL import ImageGrab
    img = ImageGrab.grab(xdisplay=":99")
    img.save(os.path.join(OUT, "ui_main.png"))
    print("saved ui_main.png", img.size)
except Exception as e:
    print("grab main failed:", e)
root.grab_release()

# Окно «О треке»
mp.meta_fetcher.fetch = lambda *a, **k: {
    "tags": ["French House", "Electronic"],
    "bio": "Daft Punk — французский электронный дуэт из Парижа, образованный в 1993 году. "
           "Дуэт достиг международной популярности благодаря альбомам Homework, Discovery и Random Access Memories.",
    "album": "Discovery", "year": "2001", "album_image": None, "artist_image": None,
    "source_used": ["itunes"],
}
mp._show_info_from_search()
root.update()
root.after(700, lambda: None)
root.update()
try:
    from PIL import ImageGrab
    img = ImageGrab.grab(xdisplay=":99")
    img.save(os.path.join(OUT, "ui_info.png"))
    print("saved ui_info.png", img.size)
except Exception as e:
    print("grab info failed:", e)

root.destroy()
os._exit(0)
