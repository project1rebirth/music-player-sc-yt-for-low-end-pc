"""Скриншоты тем: dark / light / ocean / sunset — для визуальной проверки."""
import os, sys, time, tempfile
PROJ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, PROJ)
os.chdir(PROJ)
os.environ["SDL_AUDIODRIVER"] = "dummy"

import tkinter as tk
from tkinter import ttk
import main as M

class FakeSC:
    client_id = None
    def search(self, q, limit=20): return []
    def get_related(self, tid, limit=5): return []
    def get_stream_url(self, tid): return "http://x"
    def download_cover(self, url): return None
class FakeBC:
    def search(self, q, limit=20): return []
    def get_stream_url(self, url): return "http://x"
    def download_cover(self, url): return None
class FakeYT:
    def __init__(self): pass
    def search(self, q, limit=15): return []
    def download_track(self, url, p, **k): return None
class FakeDZ:
    def search(self, q, limit=20): return []
    def get_stream_url(self, tid): return "http://x"
    def download_cover(self, url): return None
class FakeIT:
    def search(self, q, limit=20): return []
    def get_stream_url(self, tid): return "http://x"
    def download_cover(self, url): return None
class FakeAU:
    def search(self, q, limit=20): return []
    def get_stream_url(self, tid): return "http://x"
    def download_cover(self, url): return None
class FakePlayer:
    def __init__(self):
        self.cache_dir = tempfile.mkdtemp()
        self.is_playing = True; self.is_paused = False
        self.current_track = None; self.on_track_end = None
        self.eq_enabled = False; self.eq_preset = "Off"
        self.volume = 0.7; self.duration = 30; self.position = 8
    def play_file(self, p, t): return True
    def play_url(self, *a, **k): return True
    def pause(self): pass
    def stop(self): pass
    def set_volume(self, v): pass
    def seek(self, p): pass
    def get_progress(self): return 8.0, 30.0
    def get_position(self):
        pos, _ = self.get_progress()
        return pos
    def get_progress_str(self): return "0:08 / 0:30"
    def cleanup_all(self): pass
    def cleanup(self): pass
class FakeFav:
    def get_all(self): return []
    def is_favorite(self, t): return False
class FakeMeta:
    def fetch(self, *a, **k): return {}

M.SoundCloudAPI = FakeSC; M.BandcampAPI = FakeBC; M.YouTubeAPI = FakeYT
M.DeezerAPI = FakeDZ; M.iTunesAPI = FakeIT; M.AudiusAPI = FakeAU
M.AudioPlayer = FakePlayer; M.FavoritesManager = FakeFav; M.MetadataFetcher = FakeMeta
M.get_cache_size_mb = lambda: 0.0

root = tk.Tk()
root.geometry("1280x820+0+0")
mp = M.MusicPlayer(root)

# демо-выдача с зеброй и играющим треком
tracks = []
for i, (a, t, s, d) in enumerate([
    ("Daft Punk", "One More Time (Radio Edit)", "soundcloud", "5:20"),
    ("Daft Punk", "Get Lucky (feat. Pharrell Williams)", "itunes", "6:09"),
    ("Rush E", "Rush E", "bandcamp", "3:45"),
    ("Nina Kraviz", "Skyscrapers", "audius", "4:31"),
    ("Ambient Study", "Deep Focus 1 Minute", "youtube", "1:00"),
    ("Imagine Dragons", "Bones", "deezer", "3:14"),
], 1):
    tracks.append({"id": i, "source": s, "title": t, "artist": a, "duration": 30000,
                   "duration_str": d, "album": "Discovery", "year": "2001",
                   "genre": "Electronic"})
mp.current_results = tracks
mp._show_results(tracks, "Demo")
mp.current_track_idx = 0
mp._highlight_playing()
mp.progress_bar.set_value(8.0 / 30.0)
mp.track_label.configure(text="One More Time (Radio Edit)")
mp.artist_label.configure(text="Daft Punk  •  Electronic")
mp.meta_album_label.configure(text="Альбом: Discovery  •  Год: 2001")
mp.meta_genre_label.configure(text="Жанр: Electronic")
mp.meta_src_label.configure(text="SoundCloud", bg="#ff5500", fg="#ffffff")

def shot(name):
    os.makedirs("/tmp/render", exist_ok=True)
    root.update()
    path = f"/tmp/render/theme_{name}.png"
    from PIL import ImageGrab
    img = ImageGrab.grab(xdisplay=":99")
    img.save(path)
    print("saved", path, img.size)

for key in ("dark", "light", "latte", "ocean", "sunset", "forest", "gta6", "cyber"):
    mp._set_theme(key, save=False)
    root.update()
    time.sleep(0.3)
    root.update()
    shot(key)

# галерея тем поверх светлой темы + настройки с чипами поверх тёмной
mp._set_theme("light", save=False)
mp._open_theme_picker()
root.update(); time.sleep(0.3); root.update()
shot("picker_light")
mp._picker_cancel()
mp._set_theme("dark", save=False)
mp._open_theme_picker()
root.update(); time.sleep(0.3); root.update()
shot("picker_dark")
mp._picker_cancel()
mp._open_settings()
root.update(); time.sleep(0.3); root.update()
shot("settings_chips")

root.destroy()
print("DONE")
