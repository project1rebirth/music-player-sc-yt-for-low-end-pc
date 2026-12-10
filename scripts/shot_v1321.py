"""Скриншот v1.3.21: вкладка «✨ Рекомендации» с лентой (тренды + персональное).
PNG в /tmp/render/. Запуск: DISPLAY=:99 SDL_AUDIODRIVER=dummy python3 scripts/shot_v1321.py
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
bak = open(CFG, "rb").read() if os.path.exists(CFG) else None
fav_bak = open(FAV, "rb").read() if os.path.exists(FAV) else None
with open(CFG, "w", encoding="utf-8") as f:
    json.dump({"lang": "ru", "ui": {"theme": "dark", "icon_mode": "emoji"},
               "cache_limit_mb": 500, "setup_done": True}, f)
try:
    os.remove(FAV)
except Exception:
    pass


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

# фейковые треки вместо сети — стабильный скриншот
from recommendations import RecommendationsFeed
from audius_api import AudiusAPI


class ShotAU(AudiusAPI):
    """Живая лента Audius — реальные тренды для скриншота."""
    pass


mp.notebook.select(2)
pump(1.5)          # ленивая загрузка реально сходила в Audius
shot(root, "v1321_recommendations_dark.png")

mp._set_theme("cyber")
pump(0.4)
shot(root, "v1321_recommendations_cyber.png")
mp._set_theme("dark")

try:
    if bak is not None:
        open(CFG, "wb").write(bak)
    else:
        os.remove(CFG)
    if fav_bak is not None:
        open(FAV, "wb").write(fav_bak)
except Exception as e:
    print("restore:", e)
root.destroy()
print("DONE")
