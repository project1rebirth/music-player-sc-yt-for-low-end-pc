"""YouTube-сид в профиль и текст: сценарий пользователя (поиск YT -> фичи)."""
import os, sys, time
MUSIC = "/home/z/my-project/music_player"
sys.path.insert(0, MUSIC); os.chdir(MUSIC)
os.environ["SDL_AUDIODRIVER"] = "dummy"
import tkinter as tk
import main as m
from audio_player import AudioPlayer as _RealAudio

class FakeAudioPlayer:
    def __init__(self):
        real = object.__new__(_RealAudio)
        self.__dict__.update({k: v for k, v in real.__dict__.items()})
        self.current_track = None; self.is_playing = False; self.is_paused = False
        self.duration = 0.0; self.position = 0.0
        self.cache_dir = os.path.join(MUSIC, "cache", "audio")
        os.makedirs(self.cache_dir, exist_ok=True)
        self.on_track_end = None; self.volume = 0.7; self.eq_enabled = False
        self.eq_preset = "Off"; self.eq_bass_gain = 5.0; self.eq_bass_freq = 80
        self.eq_bass_width = 80; self.eq_mid_gain = 0.0; self.eq_treble_gain = 2.0
    def get_progress(self): return self.position, self.duration
    def get_position(self): return self.position
    def get_progress_str(self): return "0:00 / 0:00"
    def seek(self, p): self.position = float(p)
    def pause(self): pass
    def stop(self): self.is_playing = False
    def set_volume(self, v): self.volume = v
    def play_file(self, p, t=None): self.is_playing = True; self._current_file = p; self.duration = 12.0; return False
    def play_url(self, u, t=None, **k): self.is_playing = True; self._current_file = None; return False
    def cleanup_all(self): pass
    def cleanup(self): pass

def pump(root, sec):
    end = time.time() + sec
    while time.time() < end:
        try: root.update()
        except tk.TclError: return
        time.sleep(0.02)

def wait_flag(root, box, key, timeout):
    end = time.time() + timeout
    while time.time() < end:
        try: root.update()
        except tk.TclError: return False
        if key in box: return True
        time.sleep(0.2)
    return False

root = tk.Tk(); root.geometry("980x860+30+30")
m.AudioPlayer = FakeAudioPlayer
mp = m.MusicPlayer(root)
pump(root, 3)

print("\n=== YT-поиск ===", flush=True)
res = mp.yt_api.search("Gotye Somebody That I Used To Know", limit=5)
print("YT выдача:", len(res or []))
seed = next((t for t in res if "somebody" in t.get("title","").lower()), res[0] if res else None)
print("seed:", seed.get("artist"), "|", seed.get("title")[:60], flush=True)

print("\n=== ПРОФИЛЬ по YT-сиду (канал через yt-воркер) ===", flush=True)
prof_box = {}
orig = mp._artist_win_loaded
mp._artist_win_loaded = lambda seq, tr, reason, fill: (prof_box.setdefault("r", reason),
    prof_box.setdefault("t", tr), orig(seq, tr, reason, fill))
mp._open_artist_profile(seed)
ok = wait_flag(root, prof_box, "r", timeout=60)
n = len(prof_box.get("t") or [])
print(f"треков в профиле: {n} | reason={prof_box.get('r')}", flush=True)

print("\n=== ТЕКСТ по YT-треку (мусорный заголовок YouTube) ===", flush=True)
ly_box = {}
orig2 = mp._lyrics_apply
mp._lyrics_apply = lambda key, result, seq: (ly_box.setdefault("res", result), orig2(key, result, seq))
mp.current_results = [seed]; mp.current_track_idx = 0
mp._show_lyrics_panel()
ok2 = wait_flag(root, ly_box, "res", timeout=40)
r = ly_box.get("res") or {}
print(f"kind={r.get('kind')} lines={len(r.get('lines') or [])} source={r.get('source')}", flush=True)

print("\n=== ТЕКСТ по локальному файлу с .lrc рядом ===", flush=True)
# сайдкар-путь: самый частый у "текст не работает"
lp = os.path.join(MUSIC, "cache", "audio", "e2e_test.mp3")
os.makedirs(os.path.dirname(lp), exist_ok=True)
open(lp + ".lrc", "w").write("[00:01.00] строка один\n[00:03.00] строка два\n[00:05.00] строка три\n")
# v1.3.26: полная конвенция song.mp3.lrc (как у VLC/foobar2000)
local_track = {"source": "local", "id": lp, "title": "e2e test", "artist": "Nobody",
               "path": lp, "stream_url": lp}
ly2 = {}
orig3 = mp._lyrics_apply
mp._lyrics_apply = lambda key, result, seq: (ly2.setdefault("res", result), orig3(key, result, seq))
mp._lyrics_seq += 1  # закрыть прошлый фетч
mp.current_results = [local_track]; mp.current_track_idx = 0
mp.player.play_file(lp, local_track)
mp._lyrics_on_track_start(local_track)
ok3 = wait_flag(root, ly2, "res", timeout=15)
r2 = ly2.get("res") or {}
print(f"kind={r2.get('kind')} lines={r2.get('lines')} source={r2.get('source')}", flush=True)
root.destroy()
