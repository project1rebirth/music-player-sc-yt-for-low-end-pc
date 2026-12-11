"""
Стенд «удобных функций» v1.3.29:
1) чистые помощники: track_share_text / pick_shuffle / fmt_countdown / is_text_input
2) 🔀 перемешивание: полный обход очереди без повторов, wrap по кругу,
   смена списка сбрасывает проход, кнопка+config переживают переключение,
   ⏭ и конец трека идут в случайном порядке
3) ⏱ таймер сна: установка, отсчёт-подпись у кнопки, отмена, срабатывание = stop()
4) 📋 «Копировать: исполнитель — трек»: формат, буфер обмена, геттеры всех
   четырёх контекстных меню (поиск/избранное/лента/плейлист)
5) ⏵ возобновление: снапшот при выходе, предзагрузка карточки, ▶ передаёт
   позицию в play_track один раз, стрим — без позиции, чужой источник игнор
6) горячие клавиши: Space/Ctrl+→/←/↑/↓ не трогают поля ввода, Delete работает
   на вкладках избранного/плейлистов, Esc закрывает текст, Ctrl+1..4 — вкладки
Запуск: xvfb-run -a python3 scripts/test_qol.py
"""
import os
import sys
import time
import random
import tempfile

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

# Тест не должен писать настоящий config.json: save_config подменяется тихим no-op,
# проверяем изменения только в self.config (в памяти)
M.save_config = lambda cfg: None

PASS, FAIL = [], []


def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name + (f" | {extra}" if extra and not cond else ""))
    print(("PASS " if cond else "FAIL ") + name + (f" | {extra}" if extra and not cond else ""))


def tracks(n, src="deezer", prefix="Track"):
    return [{"id": f"{src}_{i}", "source": src, "artist": f"Artist {i}",
             "title": f"{prefix} {i}", "url": f"https://ex/{i}", "duration": 100 + i,
             "duration_str": f"{(100 + i) // 60}:{(100 + i) % 60:02d}"} for i in range(n)]


# ============ 1. ЧИСТЫЕ ПОМОЩНИКИ ============
print("=== 1. Чистые помощники ===")
check("share: артист+трек+ссылка",
      M.track_share_text({"artist": "Daft Punk", "title": "One More Time", "url": "http://u"})
      == "Daft Punk — One More Time [http://u]")
check("share: без ссылки", M.track_share_text({"artist": "A", "title": "T"}) == "A — T")
check("share: только title", M.track_share_text({"title": "Только трек"}) == "Только трек")
check("share: только артист", M.track_share_text({"artist": "Кто-то"}) == "Кто-то")
check("share: permalink_url как фолбэк",
      M.track_share_text({"artist": "A", "title": "T", "permalink_url": "https://sc/x"})
      == "A — T [https://sc/x]")
check("share: пустой dict -> пусто", M.track_share_text({}) == "")
check("share: не dict -> пусто", M.track_share_text("junk") == "")
check("share: url без артиста", M.track_share_text({"url": "http://radio"}) == "http://radio")

check("shuffle: пустая очередь -> None", M.pick_shuffle(0, 0, set()) is None)
check("shuffle: единственный трек = текущий -> None", M.pick_shuffle(1, 0, set()) is None)
random.seed(42)
check("shuffle: из двух всегда другой", all(M.pick_shuffle(2, 0, set()) == 1 for _ in range(50)))
check("shuffle: сыгранные не выбираются", M.pick_shuffle(5, 0, {1, 2, 3, 4}) is None)
check("shuffle: candidates корректны",
      all(M.pick_shuffle(4, 0, {1}) in (2, 3) for _ in range(100)))

# Полный обход: перемешивание гарантирует, что каждый трек сыграет ровно раз за проход
random.seed()
for attempt in range(20):
    played, order, cur, total = set(), [], 0, 8
    while True:
        idx = M.pick_shuffle(total, cur, played)
        if idx is None:
            break
        played.add(cur)
        played.add(idx)  # как помечает play_track
        order.append(idx)
        cur = idx
    if sorted(order) != list(range(1, 8)) or len(order) != 7:
        check(f"shuffle: полный проход #{attempt}", False, f"order={order}")
        break
else:
    check("shuffle: полный проход 20/20 — все 7 треков, без повторов", True)

check("countdown: 125с = 2:05", M.fmt_countdown(125) == "2:05")
check("countdown: 59с = 0:59", M.fmt_countdown(59) == "0:59")
check("countdown: 3600с = 60:00", M.fmt_countdown(3600) == "60:00")
check("countdown: отрицательное = 0:00", M.fmt_countdown(-5) == "0:00")

# is_text_input на настоящих виджетах (xvfb) — ниже, после создания root.

# ============ GUI ============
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
        self.stop_calls = 0
        self.seek_calls = []

    def get_progress(self):
        return 0.0, 0.0

    def get_position(self):
        return 0.0

    def get_progress_str(self):
        return "0:00 / 0:00"

    def seek(self, pos):
        self.seek_calls.append(pos)

    def pause(self):
        pass

    def stop(self):
        self.stop_calls += 1

    def set_volume(self, v):
        self.volume = v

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

root = tk.Tk()
root.geometry("960x780+0+0")
mp = M.LRed(root)
root.update()

print("=== 1b. is_text_input на живых виджетах ===")
check("guard: None -> не перехватывать", M.is_text_input(None) is True)
entry = tk.Entry(root)
check("guard: Entry перехват НЕ нужен", M.is_text_input(entry) is True)
btn = tk.Button(root, text="x")
check("guard: Button не перехватываем (Space = нажатие)", M.is_text_input(btn) is True)
combo = tk.ttk.Combobox(root)
check("guard: Combobox не перехватываем", M.is_text_input(combo) is True)
lbl = tk.Label(root, text="x")
check("guard: Label — клавиши свободны", M.is_text_input(lbl) is False)
check("guard: Treeview — клавиши свободны", M.is_text_input(mp.tree) is False)

print("=== 2. 🔀 Перемешивание ===")
check("shuffle: кнопка существует", hasattr(mp, "shuffle_btn") and hasattr(mp, "_apply_shuffle_btn"))
check("shuffle: по умолчанию выключено", mp.shuffle_mode is False)
check("shuffle: кнопка неактивного вида",
      mp.shuffle_btn.cget("bg") == M.COLORS["btn_bg"])
mp._toggle_shuffle()
root.update()
check("shuffle: включилось", mp.shuffle_mode is True)
check("shuffle: config записан", mp.config.get("queue", {}).get("shuffle") is True)
check("shuffle: кнопка подсвечена акцентом",
      mp.shuffle_btn.cget("bg") == M.COLORS["accent"])
mp._toggle_shuffle()
root.update()
check("shuffle: выключилось обратно", mp.shuffle_mode is False
      and mp.config["queue"]["shuffle"] is False)

# Перемешанная очередь через _shuffle_next_index: полный обход, текущий исключён
mp.shuffle_mode = True
mp.current_results = tracks(8)
mp.current_track_idx = 0
mp._shuffle_list = None   # v1.3.30: поколение прохода — ссылка на список (было id())
mp._shuffle_played = set()
order = []
while True:
    idx = mp._shuffle_next_index()
    if idx is None:
        break
    mp._shuffle_played.add(idx)   # play_track помечает сыгранное — имитируем
    order.append(idx)
check("shuffle: проход через _shuffle_next_index — 7 неповторяющихся",
      sorted(order) == [1, 2, 3, 4, 5, 6, 7] and len(set(order)) == len(order), str(order))
check("shuffle: wrap даёт новый индекс (текущий 0 исключён)",
      mp._shuffle_next_index(wrap=True) in range(1, 8))
# Смена списка сбрасывает проход
mp._shuffle_played = {1, 2, 3, 4, 5, 6, 7}
mp.current_results = tracks(8, src="audius")
idx = mp._shuffle_next_index()
check("shuffle: новая очередь = новый проход", idx is not None and 1 <= idx <= 7)

# ⏭ при включённом перемешивании играет случайный из оставшихся
captured = []
mp.play_track = lambda idx, depth=0, start_at=None: captured.append(idx)
mp.current_results = tracks(5)
mp.current_track_idx = 0
mp._shuffle_list = None
mp.play_next()
check("shuffle: ⏭ выбрал не-текущий индекс",
      captured and captured[0] in (1, 2, 3, 4), str(captured))

# Естественный конец трека при перемешивании + цикле выключенном и списке сыгранном
captured.clear()
mp.shuffle_mode = True
mp.loop_enabled = False
mp.recommend_on_end = False
mp.current_results = tracks(3)
mp.current_track_idx = 0
mp._shuffle_list = mp.current_results   # v1.3.30: проход принадлежит этому списку (ссылка)
mp._shuffle_played = {0, 1, 2}           # всё сыграно
mp._advance_queue()
check("shuffle: всё сыграно, без цикла и рекомендаций -> стоп (без play_track)",
      captured == [] and not mp.player.is_playing)
mp.recommend_on_end = True
mp.loop_enabled = True

# помощник прокачки очереди UI: _ui_set_status кладёт задачу в _ui_queue,
# которую разгребает after-пумпа — без mainloop ждём её явно


def pump():
    root.update()
    time.sleep(0.25)
    root.update()


print("=== 3. ⏱ Таймер сна ===")
check("sleep: кнопка и подпись существуют", hasattr(mp, "sleep_btn") and hasattr(mp, "sleep_label"))
check("sleep: выбор вариантов", M.SLEEP_CHOICES == (15, 30, 45, 60, 90))
check("sleep: таймер не активен после старта", mp._sleep_deadline is None
      and mp.sleep_label.cget("text") == "")
mp._set_sleep_timer(15)
pump()
check("sleep: установлен (deadline есть)", mp._sleep_deadline is not None)
check("sleep: подпись с отсчётом 15:00 (±1с)",
      "15:00" in mp.sleep_label.cget("text") or "14:59" in mp.sleep_label.cget("text"),
      mp.sleep_label.cget("text"))
check("sleep: статус сообщает установку", "Таймер" in mp.status_label.cget("text"))
# перепланирование не плодит jobs
mp._set_sleep_timer(30)
pump()
check("sleep: перепланировано на 30", mp._sleep_deadline is not None
      and ("30:00" in mp.sleep_label.cget("text") or "29:59" in mp.sleep_label.cget("text")))
check("sleep: отмена возвращает True", mp._cancel_sleep() is True)
check("sleep: подпись очищена", mp.sleep_label.cget("text") == "")
check("sleep: повторная отмена False", mp._cancel_sleep() is False)
# срабатывание = остановка воспроизведения
mp.player.is_playing = True
mp._sleep_fire()
pump()          # _ui_set_status идёт через очередь — прокачать
check("sleep: срабатывание остановило звук", mp.player.stop_calls >= 1)
check("sleep: статус «воспроизведение остановлено»",
      "остановлено" in mp.status_label.cget("text"), mp.status_label.cget("text"))
mp.player.is_playing = False
mp.player.stop_calls = 0

# диалог: 5 кнопок минут + «Выключить таймер»
mp._open_sleep_dialog()
root.update()
tops = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]
sleep_wins = [w for w in tops if w.title() == mp.t("sleep_title")]
check("sleep: диалог открывается", len(sleep_wins) == 1)
def all_desc(w):
    out = []
    for c in w.winfo_children():
        out.append(c)
        out.extend(all_desc(c))
    return out


if sleep_wins:
    win = sleep_wins[0]
    texts = [str(c.cget("text")) for c in all_desc(win) if isinstance(c, tk.Button)]
    mins = [t for t in texts if "мин" in t]
    check("sleep: 5 кнопок минут", len(mins) == 5, str(texts))
    check("sleep: есть «Выключить таймер»", mp.t("sleep_off") in texts)

print("=== 4. 📋 Копирование трека ===")
t0 = {"artist": "Rammstein", "title": "Sonne", "url": "https://ex/sonne",
      "id": "dz_1", "source": "deezer", "duration": 272, "duration_str": "4:32"}
mp.current_results = [t0] + tracks(2, src="deezer")
mp.tree.insert("", "end", values=("1", "Rammstein", "Sonne", "4:32", "DZ", ""), tags=(0,))
mp.tree.selection_set(mp.tree.get_children()[0])
mp._copy_from_search()
pump()
clip = root.clipboard_get()
check("copy: из поиска в буфер", clip == "Rammstein — Sonne [https://ex/sonne]", clip)
check("copy: статус сообщает", "Скопировано" in mp.status_label.cget("text"))

mp._fav_results = [dict(t0)]
mp.fav_tree.insert("", "end", values=("1", "Rammstein", "Sonne", "4:32", "DZ"), tags=(0,))
mp.fav_tree.selection_set(mp.fav_tree.get_children()[0])
mp._copy_from_fav()
check("copy: из избранного", root.clipboard_get() == "Rammstein — Sonne [https://ex/sonne]")

mp._feed_results = [dict(t0)]
mp.rec_tree.insert("", "end", values=("1", "Rammstein", "Sonne", "4:32", "DZ", "Тренд"), tags=(0,))
mp.rec_tree.selection_set(mp.rec_tree.get_children()[0])
mp._copy_from_feed()
check("copy: из ленты", root.clipboard_get().startswith("Rammstein — Sonne"))

# плейлист: временный manager (настоящий playlists.json не трогаем)
tmp_pl = tempfile.mktemp(suffix=".json")
mp.pl_mgr = M.PlaylistManager(path=tmp_pl)
entry = {"artist": "Rammstein", "title": "Sonne", "duration_str": "4:32",
         "origin_url": "https://ex/sonne", "matched": dict(t0)}
pl = mp.pl_mgr.create("Test плейлист", [entry])
check("copy: плейлист создан", pl is not None)
mp._pl_selected_id = pl
mp.refresh_playlists()
root.update()
# выбрать плейлист в списке и трек в треках
mp.pl_tree.selection_set(mp.pl_tree.get_children()[0])
root.update()
kids = mp.pl_track_tree.get_children()
check("copy: треки плейлиста отрисованы", len(kids) == 1, str(len(kids)))
mp.pl_track_tree.selection_set(kids[0])
mp._copy_from_playlist()
check("copy: из плейлиста (подобранный трек)", root.clipboard_get()
      == "Rammstein — Sonne [https://ex/sonne]", root.clipboard_get())
os.unlink(tmp_pl)

# меню: во всех четырёх контекстных меню есть пункт копирования
check("copy: пункт в меню поиска", mp._copy_from_search is not None)
menus_copy = [
    ("search", mp.search_context), ("fav", mp.fav_context),
    ("feed", mp.feed_context), ("pl", mp.pl_context),
]
for name, menu in menus_copy:
    check(f"copy: пункт в меню {name}",
          menu.entrycget(4, "label") == mp.t("context_copy"), str(menu.entrycget(4, "label")))

print("=== 5. ⏵ Возобновление ===")
resume_track = dict(t0)
mp.config["playback"] = {"resume": True, "last": {"track": resume_track, "position": 42.7}}
mp.current_results = []
mp.current_track_idx = -1
mp._resume_pending = False
mp._resume_start_at = None
mp._preload_resume()
check("resume: очередь = трек из прошлого запуска",
      mp.current_results == [resume_track] and mp.current_track_idx == 0)
check("resume: позиция прочитана", mp._resume_start_at == 42.7)
check("resume: pending стоит", mp._resume_pending is True)
check("resume: карточка «Продолжить: …»",
      "Продолжить" in mp.track_label.cget("text") and "Sonne" in mp.track_label.cget("text"))
check("resume: статус-подсказка с 0:42", "0:42" in mp._resume_hint_text())

# ▶ передаёт позицию в play_track ровно один раз
captured = []
mp.play_track = lambda idx, depth=0, start_at=None: captured.append((idx, start_at))
mp.toggle_play()
check("resume: ▶ продолжает с 42.7с", captured == [(0, 42.7)], str(captured))
check("resume: pending снят после ▶", mp._resume_pending is False)
# второй ▶ (после стопа) уже без позиции
captured.clear()
mp.player.is_playing = False
mp.player.is_paused = False
mp.toggle_play()
check("resume: повторный ▶ играет с нуля", captured == [(0, None)], str(captured))
mp.play_track = M.LRed.play_track  # вернуть настоящий метод

# stream — позиции нет
mp.config["playback"] = {"resume": True,
                         "last": {"track": {"id": "s1", "source": "stream", "title": "Радио",
                                            "url": "http://r"}, "position": 99.0}}
mp.current_results = []
mp._resume_pending = False
mp._preload_resume()
check("resume: стрим без позиции", mp._resume_start_at is None and mp._resume_pending is True)
check("resume: подсказка для стрима 0:00", "0:00" in mp._resume_hint_text())

# чужой источник — предзагрузка не трогает очередь
sentinel = tracks(1)
mp.current_results = list(sentinel)
mp.config["playback"] = {"resume": True, "last": {"track": {"id": "x", "source": "myspace",
                                                            "title": "???"}, "position": 5}}
mp._preload_resume()
check("resume: неизвестный источник игнорируется", mp.current_results == sentinel)

# снапшот при выходе: трек+позиция в config
mp.player.current_track = dict(t0)
mp.player.get_progress = lambda: (83.2, 272.0)
mp._save_resume_snapshot()
last = mp.config.get("playback", {}).get("last", {})
check("resume: снапшот записал трек", last.get("track", {}).get("title") == "Sonne")
check("resume: снапшот записал позицию", last.get("position") == 83.2, str(last))
# возобновление выключено — last стирается
mp.resume_enabled = False
mp._save_resume_snapshot()
check("resume: выключено — last удалён",
      "last" not in mp.config.get("playback", {}))
mp.resume_enabled = True

# перезапуск: конфиг с треком читается предзагрузкой (путь __init__ ->
# _preload_resume). Второй Tk-root здесь не создаём: PhotoImage главного
# окна привязан к первому интерпретатору (pyimage) — вместо этого
# имитируем ровно то, что делает __init__ после построения UI.
mp.config["playback"] = {"resume": True, "last": {"track": dict(t0), "position": 42.7}}
mp.current_results = []
mp._resume_pending = False
mp._resume_start_at = None
mp._preload_resume()
check("resume: предзагрузка из config (как на старте)",
      mp.current_results and mp.current_results[0].get("title") == "Sonne"
      and mp._resume_pending is True)

print("=== 6. Горячие клавиши ===")
# Space в поле поиска не перехватывается
mp.search_entry.focus_set()
root.update()
calls = []
mp.toggle_play = lambda: calls.append("tp")
r = mp._hotkey_space()
check("hotkey: Space в Entry не перехвачен", r is None and calls == [])
# Space на дереве — пауза
mp.tree.focus_set()
root.update()
r = mp._hotkey_space()
check("hotkey: Space на списке = toggle_play + break", r == "break" and calls == ["tp"])
# Ctrl+→ / ← не срабатывают в Entry
calls.clear()
mp.search_entry.focus_set()
root.update()
check("hotkey: Ctrl+→ в Entry не перехвачен", mp._hotkey_next_track() is None)
mp.tree.focus_set()
root.update()
captured.clear()
mp.play_next = lambda: captured.append("next")
mp.play_prev = lambda: captured.append("prev")
check("hotkey: Ctrl+→ = следующий", mp._hotkey_next_track() == "break"
      and captured == ["next"])
check("hotkey: Ctrl+← = предыдущий", mp._hotkey_prev_track() == "break"
      and captured == ["next", "prev"])
mp.play_next = M.LRed.play_next
mp.play_prev = M.LRed.play_prev
# Громкость
mp.volume_var.set(0.7)
mp._hotkey_volume(0.05)
check("hotkey: Ctrl+↑ громкость 0.75", abs(mp.volume_var.get() - 0.75) < 1e-9
      and abs(mp.player.volume - 0.75) < 1e-9)
mp._hotkey_volume(-0.1)
check("hotkey: Ctrl+↓ громкость 0.65", abs(mp.volume_var.get() - 0.65) < 1e-9)
mp.volume_var.set(1.0)
mp._hotkey_volume(0.05)
check("hotkey: громкость не выше 1.0", abs(mp.volume_var.get() - 1.0) < 1e-9)
mp.volume_var.set(0.7)
# Delete: вкладка избранного
mp.notebook.select(1)
root.update()
removed = []
mp.remove_selected_favorite = lambda: removed.append(1)
check("hotkey: Delete на вкладке избранного", mp._hotkey_delete() == "break" and removed == [1])
# Delete: вкладка плейлистов
mp.notebook.select(3)
root.update()
mp._pl_remove_track = lambda: removed.append(2)
check("hotkey: Delete на вкладке плейлистов", mp._hotkey_delete() == "break"
      and removed == [1, 2])
# Esc: панель текста
mp._lyrics_open = True
mp._hide_lyrics_panel = lambda: None
check("hotkey: Esc закрывает текст", mp._hotkey_escape() == "break")
mp._lyrics_open = False
check("hotkey: Esc без текста не перехвачен", mp._hotkey_escape() is None)
# Вкладки Ctrl+1..4
mp.notebook.select(0)
for n in (1, 2, 3, 4):
    mp._hotkey_tab(n)
    root.update()
    check(f"hotkey: Ctrl+{n} переключил вкладку", mp.notebook.index(mp.notebook.select()) == n - 1)
# F5: вкладка поиска — поиск
searched = []
mp.do_search = lambda: searched.append(1)
mp.notebook.select(0)
check("hotkey: F5 на поиске запускает поиск", mp._hotkey_refresh() == "break" and searched == [1])
mp.do_search = M.LRed.do_search
# биндинги реально висят на окне
for seq in ("<space>", "<Control-Right>", "<Control-Left>", "<Control-Up>", "<Control-Down>",
            "<Delete>", "<Escape>", "<F5>", "<Control-Key-1>"):
    check(f"hotkey: биндинг {seq} установлен", bool(mp.root.bind(seq)))

print("=== 7. Настройки: галочка возобновления + shuffle не затирается ===")
mp.shuffle_mode = True
mp._open_settings()
root.update()
tops = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]
win = tops[-1]


def all_descendants(w):
    out = []
    for c in w.winfo_children():
        out.append(c)
        out.extend(all_descendants(c))
    return out


cbs = [c for c in all_descendants(win) if isinstance(c, tk.Checkbutton)]
texts = [str(c.cget("text")) for c in cbs]
check("settings: галочка возобновления присутствует",
      mp.t("set_resume") in texts, str(texts))
btns = [c for c in all_descendants(win) if isinstance(c, tk.Button)]
save_btn = next(b for b in btns if str(b.cget("text")) == mp.t("set_save"))
save_btn.invoke()
root.update()
check("settings: shuffle не затёрт при сохранении ⚙",
      mp.config.get("queue", {}).get("shuffle") is True)
check("settings: resume галочка сохранилась в config",
      mp.config.get("playback", {}).get("resume") in (True, False))
mp.shuffle_mode = False

# в панели управления теперь 8 кнопок: prev/rewind/play/forward/next/repeat/shuffle/stop
check("ui: кнопки панели управления",
      all(hasattr(mp, a) for a in ("prev_btn", "rewind_btn", "play_btn", "forward_btn",
                                   "next_btn", "repeat_btn", "shuffle_btn", "stop_btn",
                                   "sleep_btn")))

root.destroy()

print()
print(f"ИТОГО: PASS={len(PASS)} FAIL={len(FAIL)}")
if FAIL:
    print("ПРОВАЛЫ:")
    for f in FAIL:
        print(" -", f)
    sys.exit(1)
print("QOL ALL OK")
