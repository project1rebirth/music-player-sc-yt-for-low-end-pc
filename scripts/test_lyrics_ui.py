"""
UI-тесты «Текст песни» v1.3.18 (LyricsPanel под Xvfb):
состояния, подсветка по позиции, пилюля, follow/ручная прокрутка, клик-seek
(включая клик по текущей строке = по пилюле), перенос длинных строк, ресайз,
перекраска во всех 9 темах, язык, интеграция с main.
"""
import os, sys, time
PROJ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, PROJ)
os.chdir(PROJ)
os.environ["SDL_AUDIODRIVER"] = "dummy"

import tkinter as tk
import lyrics as LY
from themes import THEMES, apply_theme
import main as M
from icons import ICONS_EMOJI, ICONS_PLAIN

PASS, FAIL = [], []

def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS " if cond else "FAIL ") + name + (f" | {extra}" if extra and not cond else ""))

# --- i18n: ключи lyrics в обоих языках ---
RU_KEYS = {"lyrics_title", "lyrics_loading", "lyrics_state_synced", "lyrics_state_plain",
           "lyrics_state_local", "lyrics_state_local_plain", "lyrics_state_instrumental",
           "lyrics_state_none", "lyrics_state_error", "lyrics_no_track", "lyrics_follow",
           "tooltip_lyrics"}
check("i18n ru: все ключи lyrics", RU_KEYS.issubset(set(M.I18N["ru"].keys())),
      str(RU_KEYS - set(M.I18N["ru"].keys())))
check("i18n en: все ключи lyrics", RU_KEYS.issubset(set(M.I18N["en"].keys())),
      str(RU_KEYS - set(M.I18N["en"].keys())))
check("иконка lyrics в обоих наборах", "lyrics" in ICONS_EMOJI and "lyrics" in ICONS_PLAIN)
check("VERSION 1.3.x (актуальная)", M.VERSION.startswith("1.3."), M.VERSION)
check("кэш lyrics = cache/lyrics", str(LY.CACHE_DIR).endswith("cache") and
      os.path.isdir(os.path.join(str(LY.CACHE_DIR), "lyrics")))

root = tk.Tk()
root.geometry("900x800+40+40")
COLORS_HERE = LY.COLORS  # живой словарь темы

def t(key):
    return M.I18N["ru"].get(key, key)

seeks = []
panel = LY.LyricsPanel(root, t_func=t, ui_family="DejaVu Sans",
                       seek_callback=lambda s: seeks.append(s))
panel.pack(fill=tk.X, side=tk.BOTTOM)
root.update()

def pump(sec=0.35):
    end = time.time() + sec
    while time.time() < end:
        root.update(); time.sleep(0.02)

LINES = [(0.0, "Первый куплет"), (4.0, "Вторая строка"),
         (8.0, "Припев — самая длинная строка, которую мы специально делаем очень длинной, чтобы проверить перенос на несколько визуальных кусков"),
         (12.0, "После припева"), (16.0, "Финал")]

# --- состояния ---
panel.set_loading(); pump(0.1)
check("loading: сообщение в канвасе", len(panel.canvas.find_all()) == 1)
check("loading: подпись статуса", t("lyrics_loading") in panel.lbl_state.cget("text"))

panel.set_message("lyrics_no_track"); pump(0.1)
check("no_track: подпись", t("lyrics_no_track") in panel.lbl_state.cget("text"))

for kind, txt in [("none", "lyrics_state_none"), ("error", "lyrics_state_error"),
                  ("instrumental", "lyrics_state_instrumental")]:
    panel.set_result({"kind": kind, "lines": [], "plain": None, "source": "lrclib",
                      "instrumental": kind == "instrumental"})
    pump(0.1)
    check(f"{kind}: сообщение отрисовано", len(panel.canvas.find_all()) == 1 and
          t(txt) in panel.lbl_state.cget("text"), panel.lbl_state.cget("text"))

# --- synced: подсветка ---
panel.set_result({"kind": "synced", "lines": LINES, "plain": None,
                  "source": "lrclib", "instrumental": False})
pump(0.2)

# Перенос строк: логика _wrap_chunks проверяется детерминированно мок-шрифтом
# (в песочнице Tk9/x11 measure() выдаёт фиктивно-малые значения, у юзера — честные)
class FakeFont:
    def measure(self, s): return len(s) * 10
    def metrics(self, k=None): return 20

chunks = panel._wrap_chunks("слово " * 30, FakeFont(), 200)
check("перенос: длинная строка -> 2+ куска", len(chunks) >= 2, str(len(chunks)))
check("перенос: каждый кусок влезает в ширину", all(FakeFont().measure(c) <= 200 for c in chunks),
      str([len(c) for c in chunks]))
one = panel._wrap_chunks("коротко", FakeFont(), 200)
check("перенос: короткая строка не режется", one == ["коротко"], str(one))

panel.update_position(1.0); pump(0.1)
check("позиция 1с -> строка 0", panel._cur == 0, str(panel._cur))
panel.update_position(9.0); pump(0.1)
check("позиция 9с -> строка 2", panel._cur == 2, str(panel._cur))
panel.update_position(3.0); pump(0.1)
check("перемотка назад 3с -> строка 0", panel._cur == 0, str(panel._cur))
panel.update_position(100.0); pump(0.1)
check("позиция за пределами -> последняя строка", panel._cur == len(LINES) - 1, str(panel._cur))

# стиль: текущая fg + жирный шрифт, прочие fg_secondary
panel.update_position(9.0); pump(0.15)
f_small, f_cur = panel._fonts()
fills = {}
fonts = {}
for (_, cid, role) in panel._chunks:
    tags = panel.canvas.gettags(cid)
    if role == "dim" and tags and tags[0] == "line":
        li = int(tags[1])
        fills[li] = panel.canvas.itemcget(cid, "fill")
        fonts[li] = panel.canvas.itemcget(cid, "font")
check("текущая строка = fg", fills.get(2) == COLORS_HERE["fg"], str(fills.get(2)))
check("прочие строки = fg_secondary", fills.get(0) == COLORS_HERE["fg_secondary"], str(fills.get(0)))
check("шрифты различаются (cur bold крупнее)", fonts.get(2) != fonts.get(0))

# пилюля существует и покрывает текущую строку
check("пилюля создана", panel._pill is not None and panel.canvas.type(panel._pill) == "rectangle")
pill_bbox = panel.canvas.bbox(panel._pill)
cur_chunk = next(c for c in panel._chunks
                 if panel.canvas.gettags(c[1])[:2] == ("line", "2"))
cur_bbox = panel.canvas.bbox(cur_chunk[1])
check("пилюля покрывает текущую строку",
      pill_bbox[1] <= cur_bbox[1] and pill_bbox[3] >= cur_bbox[3], f"{pill_bbox} vs {cur_bbox}")

# --- follow и ручная прокрутка ---
panel._manual_scroll(type("E", (), {"num": 5, "delta": -120})()); pump(0.1)
check("ручная прокрутка: follow выключен", panel._follow is False)
check("ручная прокрутка: кнопка-пилюля показана", bool(panel.btn_follow.place_info()))
check("ручная прокрутка: таймер возврата заведён", panel._follow_resume_id is not None)
panel._resume_follow(); pump(0.15)
check("resume: follow включён и кнопка скрыта", panel._follow is True and not panel.btn_follow.place_info())
panel._manual_scroll(type("E", (), {"num": 4, "delta": 120})())
panel._jump_to_current(); pump(0.15)
check("jump: follow сразу включён", panel._follow is True and not panel.btn_follow.place_info())

# клик по строке -> seek
seeks.clear()
content_y = panel._chunks[0][0]
window_y = content_y - panel.canvas.canvasy(0)
panel._on_click(type("E", (), {"x": 60, "y": int(window_y)})()); pump(0.1)
check("клик по строке 0 -> seek(0.0)", 0.0 in seeks, str(seeks))
# РЕГРЕСС: клик по центру текущей строки (там лежит пилюля) всё равно ищет строку
seeks.clear()
panel.update_position(12.0); pump(0.2)
cy = panel._chunks[0][0] if False else None
# найдём кусок строки 3 и кликнем в его центр
target = next(c for c in panel._chunks
              if panel.canvas.gettags(c[1])[:2] == ("line", "3"))
wy = target[0] - panel.canvas.canvasy(0)
panel._on_click(type("E", (), {"x": 200, "y": int(wy)})()); pump(0.1)
check("клик по подсвеченной строке -> seek(12.0)", 12.0 in seeks, str(seeks))

# plain: клики не перемещают
panel.set_result({"kind": "plain", "lines": [], "plain": "Раз\nДва\nТри",
                  "source": "lrclib", "instrumental": False}); pump(0.2)
seeks.clear()
panel._on_click(type("E", (), {"x": 100, "y": 40})()); pump(0.1)
check("plain: клик не seek'ает", seeks == [], str(seeks))
check("plain: текст отрисован", len(panel.canvas.find_all()) >= 3)

# --- перекраска во всех 9 темах ---
panel.set_result({"kind": "synced", "lines": LINES, "plain": None,
                  "source": "lrclib", "instrumental": False}); pump(0.2)
panel.update_position(9.0); pump(0.15)
theme_fill_fail = []
for key in THEMES:
    apply_theme(key)
    panel.refresh_theme(); root.update()
    fills = {}
    for (_, cid, role) in panel._chunks:
        tags = panel.canvas.gettags(cid)
        if role == "dim" and tags and tags[0] == "line":
            fills[int(tags[1])] = panel.canvas.itemcget(cid, "fill")
    if fills.get(2) != THEMES[key]["fg"] or fills.get(0) != THEMES[key]["fg_secondary"]:
        theme_fill_fail.append(key)
    if panel.cget("bg") != THEMES[key]["bg"]:
        theme_fill_fail.append(key + ":bg")
check("9 тем: перекраска строки/фона верна", not theme_fill_fail, str(theme_fill_fail))
apply_theme("dark")

# --- язык ---
panel.refresh_texts(); pump(0.1)
check("refresh_texts: заголовок русский", "Текст песни" in panel.lbl_title.cget("text"))

# --- ресайз: rebuild по Configure не ломает контент ---
panel.canvas.configure(height=260); root.update(); pump(0.4)
n_items = len(panel.canvas.find_all())
check("ресайз: контент пересобран (куски на месте)", n_items >= len(LINES), str(n_items))

# --- уничтожение без ошибок ---
panel.destroy(); pump(0.2)
check("destroy без ошибок", True)

root.destroy()
print(f"\n===== ИТОГ: PASS={len(PASS)} FAIL={len(FAIL)} =====")
for f_ in FAIL:
    print("  FAIL:", f_)
sys.exit(1 if FAIL else 0)
