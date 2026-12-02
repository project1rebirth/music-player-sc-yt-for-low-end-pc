"""Дебаг шрифтов Tk в песочнице: какие семьи есть и как рендерится кириллица."""
import tkinter as tk
import tkinter.font as tkfont

root = tk.Tk()
fams = sorted(set(tkfont.families()))
print("Всего семей:", len(fams))
cyr_candidates = [f for f in fams if any(k in f for k in
                  ("Noto", "DejaVu", "Segoe", "Arial", "Tahoma", "Liberation", "Ubuntu", "Sans"))]
print("Кандидаты:", cyr_candidates[:25])

for fam in ["Segoe UI", "Noto Sans", "DejaVu Sans", "TkDefaultFont"]:
    f = tkfont.Font(family=fam, size=12)
    print(f"{fam!r:20} -> actual={f.actual('family')!r} measure('да')={f.measure('да')} measure('abc')={f.measure('abc')}")

# рисуем кириллицу в Text и снимем скрин нельзя — просто проверим, что шрифт применён
t = tk.Text(root, font=("DejaVu Sans", 12))
t.insert("1.0", "привет мир Daft Punk — французский дуэт")
t.pack()
root.update()
print("text font actual:", tkfont.Font(font=t.cget("font")).actual("family"))
root.destroy()
