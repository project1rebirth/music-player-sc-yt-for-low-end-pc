"""Юнит: ui_family() — Windows-ветка (Segoe UI найден) и fallback-ветка (пустой список)."""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player"))
import tkinter as tk
import tkinter.font as tkfont
import icons as IC

root = tk.Tk()
IC._UI_FAMILY = None

# Ветка 1: имитация Windows (families содержит Segoe UI)
orig = tkfont.families
tkfont.families = lambda root=None: ("Segoe UI", "Segoe UI Emoji", "Arial")
r1 = IC.ui_family(root)
print("Windows-ветка:", r1, "->", "OK" if r1 == "Segoe UI" else "FAIL")

# Ветка 2: система без Segoe UI — берём Noto Sans / DejaVu Sans
IC._UI_FAMILY = None
tkfont.families = lambda root=None: ("Noto Sans", "DejaVu Sans", "Courier")
r2 = IC.ui_family(root)
print("Linux-ветка:  ", r2, "->", "OK" if r2 == "Noto Sans" else "FAIL")

# Ветка 3: вообще без семей — не падаем
IC._UI_FAMILY = None
tkfont.families = lambda root=None: ()
r3 = IC.ui_family(root)
print("Пустая ветка: ", r3, "->", "OK" if r3 == "TkDefaultFont" else "FAIL")

# Ветка 4: реальная песочница — что-то вернулось и не упало
IC._UI_FAMILY = None
tkfont.families = orig
r4 = IC.ui_family(root)
print("Реальная:     ", r4, "->", "OK" if r4 else "FAIL")
print("ИТОГ:", "PASS" if all(x for x in [r1 == "Segoe UI", r2 == "Noto Sans", r3 == "TkDefaultFont", r4]) else "FAIL")
