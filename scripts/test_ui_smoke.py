"""
UI smoke-тест v1.3.11 под Xvfb: карточка метаданных, окно «О треке», меню, тултипы.
Запуск: xvfb-run -a python3 scripts/test_ui_smoke.py
"""
import os
import sys

MUSIC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, MUSIC)
os.chdir(MUSIC)

# Отключаем сетевые инициализации (client_id / audius endpoint) — тест быстрый и оффлайн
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
import main as m

# В песочнице нет звуковой карты — подменяем AudioPlayer лёгкой заглушкой
# (проверяется только UI-слой; реальный AudioPlayer тестируется отдельно)


class FakeAudioPlayer:
    def __init__(self):
        from audio_player import AudioPlayer as _Real  # параметры по умолчанию
        real = object.__new__(_Real)
        self.__dict__.update({k: v for k, v in real.__dict__.items()})
        self.current_track = None
        self.is_playing = False
        self.is_paused = False
        self.cache_dir = os.path.join(MUSIC, "cache", "audio")
        os.makedirs(self.cache_dir, exist_ok=True)
        self.on_track_end = None
        self.volume = 0.7
        self.eq_enabled = False
        self.eq_preset = "Off"
        self.eq_bass_gain = 5.0
        self.eq_bass_freq = 80
        self.eq_bass_width = 80
        self.eq_mid_gain = 0.0
        self.eq_treble_gain = 2.0

    def get_progress(self):
        return 0.0, 0.0

    def get_position(self):
        pos, _ = self.get_progress()
        return pos

    def get_progress_str(self):
        return "0:00 / 0:00"

    def seek(self, pos):
        pass

    def pause(self):
        pass

    def stop(self):
        pass

    def set_volume(self, v):
        self.volume = v

    def play_file(self, path, track=None):
        return False

    def play_url(self, url, track=None, **kw):
        return False

    def cleanup_all(self):
        pass

    def cleanup(self):
        pass


m.AudioPlayer = FakeAudioPlayer

FAILS = []


def check(name, cond, extra=""):
    print(f"[{'OK  ' if cond else 'FAIL'}] {name}" + (f"  ({extra})" if extra and not cond else ""))
    if not cond:
        FAILS.append(name)


root = tk.Tk()
root.geometry("960x780+0+0")
mp = m.LRed(root)
root.update()

# --- Карточка метаданных существует и на своём месте ---
check("карточка: cover_label", hasattr(mp, "cover_label"))
check("карточка: track_label", hasattr(mp, "track_label"))
check("карточка: artist_label", hasattr(mp, "artist_label"))
check("карточка: meta_src_label", hasattr(mp, "meta_src_label"))
check("карточка: album/genre/bio", all(hasattr(mp, a) for a in
                                       ("meta_album_label", "meta_genre_label", "meta_bio_label")))
check("карточка: пустое состояние", mp.track_label.cget("text") == mp.t("nothing_playing"))
check("заглушка обложки", mp.cover_photo is not None and mp.cover_label.cget("image"))

# --- Применение метаданных в карточку ---
meta = {"tags": ["Electronic", "House"], "bio": "Французский дуэт.", "album": "Discovery",
        "year": "2001", "album_image": None, "artist_image": None, "source_used": ["deezer", "itunes"]}
mp._apply_metadata(meta)
root.update()
check("карточка: жанр показан", "Electronic, House" in mp.meta_genre_label.cget("text"),
      mp.meta_genre_label.cget("text"))
check("карточка: альбом+год", "Discovery" in mp.meta_album_label.cget("text")
      and "2001" in mp.meta_album_label.cget("text"), mp.meta_album_label.cget("text"))
check("карточка: источники мета", "[deezer+itunes]" in mp.meta_album_label.cget("text"))
check("карточка: био показано", mp.meta_bio_label.cget("text") == "Французский дуэт.")
check("_last_meta сохранён", getattr(mp, "_last_meta", None) == meta)

# --- Бейдж источника ---
mp._set_source_badge("deezer", active=True)
root.update()
check("бейдж: Deezer цветной", mp.meta_src_label.cget("text") == "Deezer"
      and mp.meta_src_label.cget("bg") == m.COLORS["accent_dz"])
mp._set_source_badge("soundcloud", active=False)
root.update()
check("бейдж: неактивный серый", mp.meta_src_label.cget("text") == "SoundCloud"
      and mp.meta_src_label.cget("bg") == m.COLORS["bg_tertiary"])

# --- Строка исполнителя без пустого жанра ---
al = mp._artist_line({"artist": "Daft Punk", "genre": "House"})
check("artist_line с жанром", "Daft Punk" in al and "House" in al, al)
al2 = mp._artist_line({"artist": "Daft Punk"})
check("artist_line без жанра", al2 == "Daft Punk", al2)

# --- Тултипы строк привязаны к обоим деревьям ---
check("тултип: биндинг Motion у поиска", bool(mp.tree.bind("<Motion>")))
check("тултип: биндинг Motion у избранного", bool(mp.fav_tree.bind("<Motion>")))
line = mp._track_meta_line({"album": "LP", "year": "2024", "genre": "Techno"})
check("тултип: строка собирается", "LP" in line and "2024" in line and "Techno" in line)

# --- Показ результатов поиска с метаданными в тултипах ---
results = [{
    "id": "1", "source": "itunes", "artist": "Daft Punk", "title": "One More Time",
    "album": "Discovery", "year": "2001", "genre": "Electronic",
    "duration": 320000, "duration_str": "5:20", "artwork_url": "",
}]
mp._show_results(results, "iTunes")
root.update()
check("выдача: строка в дереве", len(mp.tree.get_children()) == 1)
row = mp.tree.get_children()[0]
vals = mp.tree.item(row, "values")
check("выдача: колонки на месте", str(vals[3]) == "5:20" and str(vals[4]) == "iT", str(vals))

# --- Окно «О треке» (метаданные подменяем — сеть не трогаем) ---
mp.meta_fetcher.fetch = lambda *a, **k: {
    "tags": ["Electronic"], "bio": "French electronic music duo.", "album": "Discovery",
    "year": "2001", "album_image": None, "artist_image": None, "source_used": [],
}
mp.tree.selection_set(row)
mp._show_info_from_search()
root.update()
tops = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]
check("окно «О треке» открыто", len(tops) == 1)
win = tops[0]
# прокачиваем ОЧЕРЕДЬ UI до момента, пока воркер не применит метаданные
# (нужны реальные паузы — after-таймеры Tk срабатывают только по времени;
#  сигнал завершения — био в tk.Text, оно заполняется тем же колбэком apply)
import time


def find_text_widget(w):
    for c in w.winfo_children():
        if isinstance(c, tk.Text):
            return c
        found = find_text_widget(c)
        if found:
            return found
    return None


def info_done():
    tw = find_text_widget(win)
    return tw is not None and "French electronic" in tw.get("1.0", "end")


deadline = time.time() + 5
while time.time() < deadline and not info_done():
    root.update()
    time.sleep(0.02)
root.update()

# Поля лежат во вложенных фреймах — пройдёмся рекурсивно (tk.Text не имеет опции -text)
def walk(w, acc):
    for c in w.winfo_children():
        if not isinstance(c, tk.Text):
            try:
                acc.append(c.cget("text"))
            except Exception:
                pass
        walk(c, acc)
    return acc

texts = walk(win, [])
check("«О треке»: альбом заполнен", any("Discovery" in t for t in texts))
check("«О треке»: год заполнен", any("2001" in t for t in texts))
check("«О треке»: жанр заполнен", any("Electronic" in t for t in texts))
check("«О треке»: длительность", any("5:20" in t for t in texts))
check("«О треке»: бейдж источника", any(t == "iTunes" for t in texts))
check("«О треке»: статус загрузки скрыт", not any("Загружаем" in t for t in texts))

# tk.Text био
bio_widget = None
def find_text(w):
    global bio_widget
    for c in w.winfo_children():
        if isinstance(c, tk.Text):
            bio_widget = c
        find_text(c)
find_text(win)
check("«О треке»: био в Text", bio_widget is not None
      and "French electronic" in bio_widget.get("1.0", "end"))
win.destroy()
root.update()

# --- Контекстные меню и их пункты ---
check("меню избранного создано", hasattr(mp, "fav_context"))
# v1.3.29: добавлен пункт «Копировать: исполнитель — трек» — 5 пунктов в меню поиска/избранного
check("меню поиска: 5 пунктов (профиль артиста + копировать)", mp.search_context.index("end") == 4,
      str(mp.search_context.index("end")))
check("меню избранного: 5 пунктов", mp.fav_context.index("end") == 4,
      str(mp.fav_context.index("end")))

# --- Смена языка обновляет карточку и меню ---
mp._set_lang("en")
root.update()
check("i18n: меню перерисовано", str(mp.search_context.entrycget(2, "label")) == "Artist profile"
      and str(mp.search_context.entrycget(3, "label")) == "Track info")
check("i18n: карточка на английском", "Album" in mp.meta_album_label.cget("text"),
      mp.meta_album_label.cget("text"))
mp._set_lang("ru")
root.update()
check("i18n: карточка вернулась на русский", "Альбом" in mp.meta_album_label.cget("text"),
      mp.meta_album_label.cget("text"))

# --- Настройки открываются и закрываются ---
mp._open_settings()
root.update()
settings = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]
check("настройки открылись", len(settings) == 1)
settings[0].destroy()

# --- stop(): карточка и бейдж сбрасываются ---
mp._set_source_badge("deezer", active=True)
mp._apply_metadata(meta)
mp.stop()
root.update()
check("stop: бейдж пуст", mp.meta_src_label.cget("text") == "")
check("stop: жанр очищен", mp.meta_genre_label.cget("text") == "")

root.destroy()
os._exit(1 if FAILS else 0)
