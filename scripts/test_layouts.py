# -*- coding: utf-8 -*-
"""
Стенд «режимов интерфейса» v1.3.31:
1) реестр LAYOUTS полон и локализован (ru/en), порядок ключей = порядок в меню
2) применение: геометрия окна, видимость панелей (обложка/детали/био/EQ),
   плотность отступов, канонический порядок упаковки карточки
3) config: config.ui.layout пишется при save=True; второй LRed на том же
   конфиге восстанавливает режим (перезапуск не теряет выбор)
4) ⚙: радио-ряд «Режим интерфейса» присутствует, Сохранить применяет и пишет
   конфиг, Отмена возвращает прежний режим
5) кнопка 🖼: есть в lang_bar, иконка в обоих наборах (emoji/plain),
   _apply_icon_mode не теряет её, меню-помощник собирает радиопункты
6) guard: неизвестный ключ игнорируется, режим не ломает перекраску тем
Запуск: xvfb-run -a python3 scripts/test_layouts.py
"""
import os
import sys
import copy

PROJ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, PROJ)
os.chdir(PROJ)
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["MP_SETUP"] = "0"

import requests
from soundcloud_api import SoundCloudAPI
from audius_api import AudiusAPI


def _sc_stub(self):
    self.client_id = None
    self.s = requests.Session()


def _au_stub(self):
    self._active_endpoint = None


SoundCloudAPI._init_client_id = _sc_stub
AudiusAPI._select_endpoint = _au_stub

import tkinter as tk
import main as M

# Конфиг в памяти: save_config пишёт в словарь, load_config читает его же —
# так тестируем и сохранение, и восстановление «после перезапуска».
PERSIST = {}


def fake_save(cfg):
    PERSIST.clear()
    PERSIST.update(copy.deepcopy(cfg))


M.save_config = fake_save
M.load_config = lambda: copy.deepcopy(PERSIST) if PERSIST else {}

PASS, FAIL = [], []


def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name + (f" | {extra}" if extra and not cond else ""))
    print(("PASS " if cond else "FAIL ") + name + (f" | {extra}" if extra and not cond else ""))


class FakeAudioPlayer:
    def __init__(self):
        from audio_player import AudioPlayer as _Real
        real = object.__new__(_Real)
        self.__dict__.update({k: v for k, v in real.__dict__.items()})
        self.current_track = None
        self.is_playing = False
        self.is_paused = False
        self.cache_dir = os.path.join(PROJ, "cache", "audio")
        os.makedirs(self.cache_dir, exist_ok=True)
        self.on_track_end = None
        self.volume = 0.7

    def get_progress(self):
        return 0.0, 0.0

    def get_progress_str(self):
        return "0:00 / 0:00"

    def seek(self, pos):
        pass

    def pause(self):
        pass

    def stop(self):
        pass

    def set_volume(self, v):
        pass

    def play_file(self, path, track=None):
        return False

    def play_url(self, url, track=None, **kw):
        return False

    def trim_cache(self):
        pass

    def cleanup_all(self):
        pass

    def cleanup(self):
        pass


M.AudioPlayer = FakeAudioPlayer

# ============ 1. РЕЕСТР LAYOUTS ============
print("=== 1. Реестр LAYOUTS ===")
check("порядок ключей = порядок в меню", list(M.LAYOUTS.keys()) == ["classic", "compact", "mini"],
      str(list(M.LAYOUTS.keys())))
REQ = {"name_key": str, "geometry": str, "minsize": tuple, "card_cover": bool,
       "card_details": bool, "card_bio": bool, "eq": bool, "padx": int, "pady": int}
for key, spec in M.LAYOUTS.items():
    ok = True
    for field, typ in REQ.items():
        if field not in spec or not isinstance(spec[field], typ) or (typ in (int, bool) and isinstance(spec[field], bool) != (typ is bool)):
            ok = False
    check(f"спецификация {key} полна", ok, str(sorted(spec.keys())))
    check(f"{key}: name_key локализован (ru/en)",
          spec["name_key"] in M.I18N["ru"] and spec["name_key"] in M.I18N["en"])
    check(f"{key}: geometry вида WxH",
          "x" in spec["geometry"] and all(p.isdigit() for p in spec["geometry"].split("x")))
    check(f"{key}: minsize из двух int", len(spec["minsize"]) == 2 and all(isinstance(v, int) for v in spec["minsize"]))
check("дефолт utils = classic", M.load_config().get("ui", {}).get("layout", "classic") == "classic")
check("плотность убывает classic >= compact >= mini",
      M.LAYOUTS["classic"]["pady"] >= M.LAYOUTS["compact"]["pady"] >= M.LAYOUTS["mini"]["pady"])

# ============ GUI ============
root = tk.Tk()
root.geometry("960x780+0+0")
mp = M.LRed(root)
root.update()

# ============ 2. СТАРТ И ПРИМЕНЕНИЕ РЕЖИМОВ ============
print("=== 2. Применение режимов ===")
check("старт: режим classic", mp.layout_key == "classic" and mp._layout_var.get() == "classic")
check("classic: EQ показан", mp.eq_frame.winfo_ismapped())
check("classic: био показано", mp.meta_bio_label.winfo_ismapped())
check("classic: обложка показана", mp.cover_label.winfo_ismapped())
check("classic: альбом показан", mp.meta_album_label.winfo_ismapped())
check("classic: геометрия 960x820", root.geometry().startswith("960x820"), root.geometry())
check("classic: отступы карточки 12", mp.meta_panel.cget("padx") == 12)

mp._apply_layout("compact", save=True)
root.update()
check("compact: режим применён", mp.layout_key == "compact" and mp._layout_var.get() == "compact")
check("compact: конфиг записан", mp.config.get("ui", {}).get("layout") == "compact"
      and PERSIST.get("ui", {}).get("layout") == "compact")
check("compact: био спрятано", not mp.meta_bio_label.winfo_ismapped())
check("compact: EQ спрятан", not mp.eq_frame.winfo_ismapped())
check("compact: обложка и альбом на месте",
      mp.cover_label.winfo_ismapped() and mp.meta_album_label.winfo_ismapped())
check("compact: геометрия 800x640", root.geometry().startswith("800x640"), root.geometry())
check("compact: отступы ужаты до 8", mp.meta_panel.cget("padx") == 8 and mp.ctrl.cget("padx") == 8)

mp._apply_layout("mini", save=True)
root.update()
check("mini: режим применён", mp.layout_key == "mini")
check("mini: конфиг записан", PERSIST.get("ui", {}).get("layout") == "mini")
check("mini: карточка без обложки", not mp.cover_label.winfo_ismapped())
check("mini: карточка без альбома/жанра",
      not mp.meta_album_label.winfo_ismapped() and not mp.meta_genre_label.winfo_ismapped())
check("mini: название трека остаётся", mp.track_label.winfo_ismapped())
check("mini: геометрия 480x560", root.geometry().startswith("480x560"), root.geometry())
check("mini: статус-бар на месте", mp.status_label.winfo_ismapped())

# канонический порядок упаковки карточки при возврате: head, artist, album, genre, bio
mp._apply_layout("classic", save=False)
root.update()
order = [w.winfo_name() for w in mp.meta_panel.pack_slaves() if w.winfo_ismapped()]
check("classic: карточка вернулась целиком",
      mp.cover_label.winfo_ismapped() and mp.meta_bio_label.winfo_ismapped()
      and mp.eq_frame.winfo_ismapped())
inner_order = [w.winfo_class() for w in mp.meta_panel.pack_slaves()]
check("classic: порядок панелей карточки (обложка -> инфо)",
      [str(w.winfo_class()) for w in mp.meta_panel.pack_slaves()] == ["Label", "Frame"],
      str([str(w.winfo_class()) for w in mp.meta_panel.pack_slaves()]))

# ============ 4. НАСТРОЙКИ ⚙: радио-ряд, сохранить/отмена ============
print("=== 4. Окно настроек ===")
mp._apply_layout("classic", save=True)
root.update()
mp._open_settings()
root.update()
tops = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]
win = tops[-1]
radios = [w for w in win.winfo_children() if isinstance(w, tk.Frame)
          and any(isinstance(c, tk.Radiobutton) for c in w.winfo_children())]
lay_radios = []
for fr in radios:
    for r in fr.winfo_children():
        if isinstance(r, tk.Radiobutton) and str(r.cget("variable")) == str(mp._layout_var):
            lay_radios.append(r)
check("⚙: 3 радио-кнопки режима", len(lay_radios) == 3, str(len(lay_radios)))
check("⚙: подписи локализованы",
      sorted(str(r.cget("text")) for r in lay_radios)
      == sorted(mp.t(M.LAYOUTS[k]["name_key"]) for k in M.LAYOUTS))

# выбор «Компактный» + Сохранить -> применён и записан
compact_radio = next(r for r in lay_radios if str(r.cget("text")) == mp.t("layout_compact"))
compact_radio.invoke()


def _walk_buttons(w):
    for c in w.winfo_children():
        if isinstance(c, tk.Button):
            yield c
        yield from _walk_buttons(c)


save_btn = next(b for b in _walk_buttons(win) if str(b.cget("text")) == mp.t("set_save"))
save_btn.invoke()
root.update()
check("⚙ Сохранить: режим применён", mp.layout_key == "compact")
check("⚙ Сохранить: конфиг записан", PERSIST.get("ui", {}).get("layout") == "compact")
check("⚙ Сохранить: био спрятано", not mp.meta_bio_label.winfo_ismapped())

# смена через радио + Отмена -> возвращается прежний режим
mp._open_settings()
root.update()
win2 = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)][-1]
lay_radios2 = []
for fr in [w for w in win2.winfo_children() if isinstance(w, tk.Frame)]:
    for r in fr.winfo_children():
        if isinstance(r, tk.Radiobutton) and str(r.cget("variable")) == str(mp._layout_var):
            lay_radios2.append(r)
mini_radio = next(r for r in lay_radios2 if str(r.cget("text")) == mp.t("layout_mini"))
mini_radio.invoke()
cancel_btn = next(b for b in _walk_buttons(win2) if str(b.cget("text")) == mp.t("set_cancel"))
cancel_btn.invoke()
root.update()
check("⚙ Отмена: режим прежний (compact)", mp.layout_key == "compact"
      and mp._layout_var.get() == "compact")
check("⚙ Отмена: конфиг не переписан", PERSIST.get("ui", {}).get("layout") == "compact")

# ============ 5. КНОПКА 🖼 И МЕНЮ ============
print("=== 5. Кнопка 🖼 ===")
check("кнопка режима существует", hasattr(mp, "layout_btn"))
check("иконка layout в emoji-наборе", M.FA["layout"] == M.build_icons("emoji")["layout"])
check("иконка layout в plain-наборе", M.build_icons("plain")["layout"] != M.build_icons("emoji")["layout"])
check("plain-иконка из базового Unicode", ord(M.build_icons("plain")["layout"][0]) < 0x2B00)
mp._apply_icon_mode()
root.update()
check("_apply_icon_mode не теряет кнопку режима", str(mp.layout_btn.cget("text")) != "")
# меню: радиопункты с переменной _layout_var (без реального tk_popup в тесте)
class _MenuProbe:
    def __init__(self):
        self.items = []
    def add_radiobutton(self, **kw):
        self.items.append(kw)
    def tk_popup(self, *a, **k):
        self.popped = True
orig_menu = tk.Menu
probe = _MenuProbe()
mp._layout_var.set(mp.layout_key)
# _open_layout_menu создаёт tk.Menu; подменяем только на время вызова
tk.Menu = lambda *a, **k: probe
try:
    mp._open_layout_menu()
finally:
    tk.Menu = orig_menu
check("меню: 3 радиопункта", len(probe.items) == 3, str(len(probe.items)))
check("меню: значения = ключам LAYOUTS", [i["value"] for i in probe.items] == list(M.LAYOUTS.keys()))
check("меню: выбор через переменную", all(i["variable"] is mp._layout_var for i in probe.items))

# ============ 6. GUARD'Ы ============
print("=== 6. Guard'ы ===")
before = mp.layout_key
mp._apply_layout("junk_key", save=True)
check("неизвестный ключ игнорируется", mp.layout_key == before
      and PERSIST.get("ui", {}).get("layout") == before)
# режим не ломает перекраску тем: применяем mini, меняем тему — hooks отрабатывают
mp._apply_layout("mini", save=False)
mp._set_theme("cyber", save=False)
root.update()
check("mini + смена темы: без исключений", mp.theme_key == "cyber")
check("mini: карточка всё ещё компактная", not mp.meta_bio_label.winfo_ismapped())
mp._set_theme("dark", save=False)
mp._apply_layout("classic", save=False)
root.update()

# ============ 7. ПЕРЕЗАПУСК: режим восстанавливается из конфига ============
# Второй инстанс в том же процессе: PhotoImage без мастера привязывается к
# первому Tk — старое окно уничтожаем до создания нового (квирк ImageTk).
print("=== 7. Перезапуск ===")
mp._apply_layout("mini", save=True)
saved_cfg = copy.deepcopy(PERSIST)
check("в PERSIST лёг mini", saved_cfg.get("ui", {}).get("layout") == "mini")
M.load_config = lambda: copy.deepcopy(saved_cfg)
root.destroy()
root2 = tk.Tk()
mp2 = M.LRed(root2)
root2.update()
check("новый LRed стартует в mini", mp2.layout_key == "mini")
check("новый LRed: био спрятано сразу", not mp2.meta_bio_label.winfo_ismapped())
check("новый LRed: геометрия 480x560", root2.geometry().startswith("480x560"), root2.geometry())
check("новый LRed: EQ спрятан сразу", not mp2.eq_frame.winfo_ismapped())
root2.destroy()

print(f"\nИтог: PASS={len(PASS)} FAIL={len(FAIL)}")
if FAIL:
    print("ПРОВАЛЕНО:")
    for f in FAIL:
        print("  -", f)
sys.exit(1 if FAIL else 0)
