"""Smoke-тест: окно настроек открывается, секция YouTube 18+ присутствует."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player"))
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player"))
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

# ===== v1.3.10: секция SoundCloud с полем client_id =====
mp._open_settings()
root.update()
tops3 = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]
win3 = tops3[-1]
texts3 = []
entries3 = []
for ch in win3.winfo_children():
    try:
        texts3.append(str(ch.cget("text")))
    except Exception:
        pass
    if isinstance(ch, tk.Entry):
        entries3.append(ch)
joined3 = " | ".join(texts3)
assert "SoundCloud" in joined3, f"нет секции SoundCloud: {joined3}"
assert "client_id" in joined3, f"нет подписи client_id: {joined3}"
# полей Entry должно быть минимум два: cookies + sc client_id
assert len(entries3) >= 2, f"мало полей ввода: {len(entries3)}"
# в одном из Entry прописан текущий (пустой) client_id
sc_entry_val = entries3[-1].get()
assert sc_entry_val == mp.sc_cid_manual, f"Entry не отражает config: {sc_entry_val!r} vs {mp.sc_cid_manual!r}"
print("SETTINGS OK #3: секция SoundCloud + поле client_id на месте")

# Сохранение: значение поля попадает в config.json и sc_cid_manual
entries3[-1].delete(0, tk.END)
entries3[-1].insert(0, "test_cid_1234567890abcdef")

def all_descendants(w):
    out = []
    for c in w.winfo_children():
        out.append(c)
        out.extend(all_descendants(c))
    return out

btns = [ch for ch in all_descendants(win3) if isinstance(ch, tk.Button)]
save_btn = next(b for b in btns if str(b.cget("text")) == mp.t("set_save"))
save_btn.invoke()
root.update()
cfg = M.load_config()
assert cfg.get("soundcloud", {}).get("client_id") == "test_cid_1234567890abcdef", \
    f"config не сохранился: {cfg.get('soundcloud')}"
assert mp.sc_cid_manual == "test_cid_1234567890abcdef"
# подчистить
cfg["soundcloud"]["client_id"] = None
M.save_config(cfg)
mp.sc_cid_manual = ""
print("SETTINGS OK #4: client_id сохраняется в config.json")

root.destroy()
print("ALL SETTINGS SMOKE TESTS PASSED")
