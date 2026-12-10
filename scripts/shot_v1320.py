"""Скриншоты v1.3.20: мастер первого запуска (3 шага), раздел «Кэш» в настройках,
главное окно с 8 источниками. PNG в /tmp/render/.
Запуск: DISPLAY=:99 SDL_AUDIODRIVER=dummy python3 scripts/shot_v1320.py
"""
import os
import sys
import json
import subprocess as sp
import time

MUSIC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, MUSIC)
os.chdir(MUSIC)
os.environ["SDL_AUDIODRIVER"] = "dummy"

OUT = "/tmp/render"
os.makedirs(OUT, exist_ok=True)

import tkinter as tk
import wizard
import main as M

# --- конфиг-песочница ---
CFG = os.path.join(MUSIC, "config.json")
bak = open(CFG, "rb").read() if os.path.exists(CFG) else None
with open(CFG, "w", encoding="utf-8") as f:
    json.dump({"lang": "ru", "ui": {"theme": "dark", "icon_mode": "emoji"},
               "cache_limit_mb": 500}, f)


def shot(widget, name):
    """Скриншот окна через PIL.ImageGrab (xdisplay=:99) по bbox окна."""
    out = os.path.join(OUT, name)
    try:
        from PIL import ImageGrab
        widget.update_idletasks()
        x = widget.winfo_rootx()
        y = widget.winfo_rooty()
        w_ = widget.winfo_width()
        h_ = widget.winfo_height()
        img = ImageGrab.grab(xdisplay=os.environ.get("DISPLAY", ":99"),
                             bbox=(x, y, x + w_, y + h_))
        img.save(out)
        print("shot:", out, img.size)
    except Exception as e:
        print("shot fail:", name, e)


root = tk.Tk()

# 1) мастер, шаг 1 (тема)
w = wizard.SetupWizard(root)
for _ in range(6):
    root.update(); time.sleep(0.1)
shot(root, "wizard_step1.png")

# 2) шаг 2 (язык, EN)
w._next()
for _ in range(4):
    root.update(); time.sleep(0.05)
w._lang_click("en")(None)
for _ in range(4):
    root.update(); time.sleep(0.05)
shot(root, "wizard_step2_en.png")

# 3) шаг 3 (дополнительно)
w._next()
for _ in range(4):
    root.update(); time.sleep(0.05)
shot(root, "wizard_step3.png")
root.destroy()

# 4) главное окно с 8 источниками
M.messagebox.showerror = lambda *a, **k: None
M.messagebox.showwarning = lambda *a, **k: None
root2 = tk.Tk()
root2.withdraw()
mp = M.MusicPlayer(root2)
root2.geometry("960x820+100+50")
root2.deiconify()
for _ in range(12):
    root2.update(); time.sleep(0.1)
shot(root2, "main_window_8sources.png")

# 5) настройки: раздел «Кэш»
mp._open_settings()
for _ in range(8):
    root2.update(); time.sleep(0.1)
for wdg in list(root2.winfo_children()):
    if isinstance(wdg, tk.Toplevel):
        shot(wdg, "settings_cache.png")
        wdg.destroy()
root2.destroy()

# восстановить конфиг
if bak is None:
    if os.path.exists(CFG):
        os.remove(CFG)
else:
    open(CFG, "wb").write(bak)
print("config restored")
