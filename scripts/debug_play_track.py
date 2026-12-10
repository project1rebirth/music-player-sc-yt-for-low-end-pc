"""Репро: play_track не доходит до UI-обновления — ищем исключение в воркере."""
import os, sys, time, tempfile, threading
PROJ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, PROJ)
os.chdir(PROJ)
os.environ["SDL_AUDIODRIVER"] = "dummy"

import tkinter as tk
import main as M
import utils as U

# перехват лога
orig_info, orig_err = U.log_info, U.log_error
def info(msg, *a): print("[INFO]", msg)
def err(msg, e=None): print("[ERR ]", msg, "|", e)
U.log_info = info; U.log_error = err
M.log_info = info; M.log_error = err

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

root = tk.Tk(); root.withdraw()
mp = M.MusicPlayer(root)

def pump(sec=0.3):
    end = time.time() + sec
    while time.time() < end:
        root.update(); time.sleep(0.02)

def mk(i, src="deezer"):
    return {"id": i, "source": src, "title": f"Track {i}", "artist": f"Artist {i}",
            "duration": 30000 + i, "duration_str": f"0:{30+i:02d}"}

mp.current_results = [mk(i) for i in range(5)]
mp.playlist_context = "search"

print("--- play_track(0) ---")
mp.play_track(0)
pump(0.5)
print("btn:", repr(mp.play_btn.cget("text")), "| expected:", repr(M.FA["pause"]))
print("title:", repr(root.title()))
print("idx:", mp.current_track_idx)
print("playing?", getattr(mp.player, "is_playing", None))
