"""Скриншот v1.3.22: окно профиля артиста (треки автора) в тёмной и cyber темах.
PNG в /tmp/render/. Запуск: DISPLAY=:99 SDL_AUDIODRIVER=dummy python3 scripts/shot_v1322.py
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
FAV = os.path.join(MUSIC, "favorites.json")
HIST = os.path.join(MUSIC, "history.json")
bak = open(CFG, "rb").read() if os.path.exists(CFG) else None
fav_bak = open(FAV, "rb").read() if os.path.exists(FAV) else None
hist_bak = open(HIST, "rb").read() if os.path.exists(HIST) else None
with open(CFG, "w", encoding="utf-8") as f:
    json.dump({"lang": "ru", "ui": {"theme": "dark", "icon_mode": "emoji"},
               "cache_limit_mb": 500, "setup_done": True}, f)
with open(FAV, "w", encoding="utf-8") as f:
    f.write("[]")
with open(HIST, "w", encoding="utf-8") as f:
    f.write("[]")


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
root.geometry("960x820+20+20")
mp = M.MusicPlayer(root)


def pump(sec=0.4):
    end = time.time() + sec
    while time.time() < end:
        root.update()
        time.sleep(0.02)


pump()


class ShotProfiles:
    """Фейковый диспетчер: треки артиста без сети."""
    def __init__(self):
        self.tracks = [
            {"id": str(i), "source": "soundcloud", "title": t,
             "artist": "Raphael Lake", "artist_id": 555,
             "duration": 171000 + i * 7000,
             "duration_str": f"{2 + (i // 2)}:{10 + i % 50:02d}", "artwork_url": ""}
            for i, t in enumerate([
                "In The Wild (Official Lyric Video)",
                "Y.O.U. (Official Visualizer)",
                "You Make Me (Official Lyric Video)",
                "Ready", "Vertigo", "Vertigo Lyrics",
                "Golden Hour (feat. Aaron Levy)",
                "All That Is You",
            ])
        ]

    def is_supported(self, track):
        return True

    def get_tracks(self, track, limit=50):
        return list(self.tracks[:limit]), None


mp.artist_profiles = ShotProfiles()
seed = {"id": "1", "source": "soundcloud", "title": "You Know It", "artist": "Raphael Lake",
        "artist_id": 555, "duration": 223000, "duration_str": "3:43", "artwork_url": ""}
mp.current_results = [seed]
row = mp.tree.insert("", tk.END, values=("1", "Raphael Lake", "You Know It", "3:43", "SC", ""))
mp.tree.item(row, tags=("0",))
mp.tree.selection_set(row)

win = mp._open_artist_profile(seed)
pump(0.6)
shot(win, "v1322_artist_profile_dark.png")

mp._set_theme("cyber")
pump(0.4)
shot(win, "v1322_artist_profile_cyber.png")
mp._set_theme("dark")

win.destroy()
try:
    if bak is not None:
        open(CFG, "wb").write(bak)
    else:
        os.remove(CFG)
    if fav_bak is not None:
        open(FAV, "wb").write(fav_bak)
    else:
        os.remove(FAV)
    if hist_bak is not None:
        open(HIST, "wb").write(hist_bak)
    else:
        os.remove(HIST)
except Exception as e:
    print("restore:", e)
root.destroy()
print("DONE")
