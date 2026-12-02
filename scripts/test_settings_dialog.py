"""Smoke-тест: окно настроек открывается, секция YouTube 18+ присутствует."""
import os
import sys

sys.path.insert(0, "/home/z/my-project/music_player")
os.chdir("/home/z/my-project/music_player")
os.environ["SDL_AUDIODRIVER"] = "dummy"

import tkinter as tk
import main as M

root = tk.Tk()
root.withdraw()
mp = M.MusicPlayer(root)

mp._open_settings()
root.update()

tops = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]
assert tops, "окно настроек не создано"
win = tops[0]
kids = win.winfo_children()
texts = []
for ch in kids:
    try:
        texts.append(str(ch.cget("text")))
    except Exception:
        pass

joined = " | ".join(texts)
assert "YouTube и 18+" in joined, f"нет секции YouTube: {joined}"
assert "Разрешить треки 18+" in joined, f"нет галочки 18+: {joined}"
assert "Cookies" in joined, f"нет поля cookies: {joined}"
assert "Подбираем рекомендацию" not in joined
print(f"SETTINGS OK: children={len(kids)}")
print("labels:", [t for t in texts if t])

# Проверим, что чекбокс 18+ отражает текущее состояние
mp.yt18_enabled = True
mp.yt_cookies = "chrome"
mp._open_settings()
root.update()
tops2 = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]
win2 = tops2[-1]
cbs = [ch for ch in win2.winfo_children() if isinstance(ch, tk.Checkbutton)]
states = []
for cb in cbs:
    varname = str(cb.cget("variable"))
    states.append(root.globalgetvar(varname))
checkboxes_on = [s for s in states if s]
print(f"SETTINGS OK #2: checkbuttons={len(cbs)}, включённых={len(checkboxes_on)}")
assert len(cbs) >= 4, "мало чекбоксов в настройках"
assert any(states), "ни один чекбокс не включён (yt18=True не применился)"
root.destroy()
print("ALL SETTINGS SMOKE TESTS PASSED")
