"""
UI-смоук ИМПОРТА ПЛЕЙЛИСТОВ (v1.3.28) под Xvfb:
диалог импорта (текстовый путь целиком — поток -> create -> вкладка),
подбор треков в фоне с фейковым API, воспроизведение плейлиста,
контекст статуса в статус-баре, экспорт M3U/TXT/JSON, удаление.
Реальной сети нет — YouTubeAPI.search подменяется, AudioPlayer — заглушка.

Запуск: DISPLAY=:99 SDL_AUDIODRIVER=dummy python3 scripts/test_playlist_ui.py
"""
import os
import sys
import json
import time
import shutil
import tempfile

MUSIC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, MUSIC)
os.chdir(MUSIC)
os.environ["SDL_AUDIODRIVER"] = "dummy"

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

# --- конфиг-песочница: изолируем реальные favorites/playlists от теста ---
CFG = os.path.join(MUSIC, "config.json")
PL = os.path.join(MUSIC, "playlists.json")
PLBAK = PL + ".bak"
saved = {p: (open(p, "rb").read() if os.path.exists(p) else None)
         for p in (CFG, PL, PLBAK)}
with open(CFG, "w", encoding="utf-8") as f:
    json.dump({"lang": "ru", "ui": {"theme": "dark", "icon_mode": "emoji"},
               "cache_limit_mb": 500, "setup_done": True}, f)
for p in (PL, PLBAK):
    if os.path.exists(p):
        os.remove(p)


class FakeAudioPlayer:
    def __init__(self):
        from audio_player import AudioPlayer as _Real
        real = object.__new__(_Real)
        self.__dict__.update({k: v for k, v in real.__dict__.items()})
        self.current_track = None
        self.is_playing = False
        self.is_paused = False
        self.cache_dir = os.path.join(MUSIC, "cache", "audio")
        os.makedirs(self.cache_dir, exist_ok=True)
        self.on_track_end = None
        self.volume = 0.7
        self.duration = 0.0
        self.position = 0.0

    def get_progress(self):
        return 0.0, 0.0

    def get_position(self):
        return 0.0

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
        self.current_track = track or {}
        self.is_playing = True
        return True

    def play_url(self, url, track=None, **kw):
        self.current_track = track or {}
        self.is_playing = True
        return True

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


def pump(sec=0.3):
    end = time.time() + sec
    while time.time() < end:
        root.update()
        time.sleep(0.02)


root = tk.Tk()
root.geometry("960x780+0+0")
mp = m.LRed(root)
pump(0.5)

OUT = "/tmp/render"
os.makedirs(OUT, exist_ok=True)

# ---------- 1. Вкладка существует и пуста ----------
check("вкладок 4", mp.notebook.index("end") == 4, mp.notebook.index("end"))
mp.notebook.select(3)
pump(0.2)
check("плейлистов: 0, подпись есть", "Плейлистов: 0" in mp.pl_count_label.cget("text"),
      mp.pl_count_label.cget("text"))
check("статус-бар: ♫:0", "♫:0" in mp.status_label.cget("text"), mp.status_label.cget("text"))

# ---------- 2. Диалог импорта: текстовый путь целиком ----------
mp._open_pl_import_dialog()
pump(0.3)

# находим Toplevel диалога, Text и кнопки
dialogs = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]
check("диалог открылся", len(dialogs) == 1, str(len(dialogs)))
dlg = dialogs[0]
text_widgets, buttons = [], []


def walk(w):
    for c in w.winfo_children():
        if isinstance(c, tk.Text):
            text_widgets.append(c)
        if isinstance(c, tk.Button):
            buttons.append(c)
        walk(c)


walk(dlg)
check("в диалоге одно текстовое поле", len(text_widgets) == 1, str(len(text_widgets)))
text_widgets[0].insert("1.0", "Daft Punk - Get Lucky\nSkillet - Monster\nТакого Нигде Нет - Никогда")
import_btn = next((b for b in buttons if "Импорт" in str(b.cget("text"))), None)
check("кнопка Импорт найдена", import_btn is not None)
import_btn.invoke()
pump(2.0)   # фоновый поток + create + закрытие диалога

lists = mp.pl_mgr.get_all()
check("плейлист создан через диалог", len(lists) == 1, str(len(lists)))
if lists:
    check("имя = hint", lists[0]["name"] == "Вставленный список", lists[0]["name"])
    check("пунктов 3", len(lists[0]["entries"]) == 3, str(len(lists[0]["entries"])))
    check("пункты распарсены",
          lists[0]["entries"][0]["artist"] == "Daft Punk"
          and lists[0]["entries"][1]["artist"] == "Skillet"
          and lists[0]["entries"][2]["artist"] == "Такого Нигде Нет",
          str(lists[0]["entries"]))
check("правая таблица: 3 строки", len(mp.pl_track_tree.get_children()) == 3,
      str(len(mp.pl_track_tree.get_children())))
check("диалог закрылся сам", not dlg.winfo_exists())

# ---------- 3. Подбор треков в фоне (фейковый YT) ----------
class FakeYT:
    def __init__(self):
        self.calls = []
        self._fake_file = os.path.join(tempfile.mkdtemp(), "fake.mp3")
        open(self._fake_file, "wb").write(b"ID3 fake")

    def search(self, q, limit=5):
        self.calls.append(q)
        if "Get Lucky" in q:
            return [{"id": "yt1", "source": "youtube", "title": "Get Lucky (Radio Edit)",
                     "artist": "Daft Punk", "url": "https://youtu.be/1", "duration": 150000,
                     "duration_str": "2:30", "artwork_url": ""}]
        if "Monster" in q:
            return [{"id": "yt2", "source": "youtube", "title": "Monster",
                     "artist": "Skillet", "url": "https://youtu.be/2", "duration": 192000,
                     "duration_str": "3:12", "artwork_url": ""}]
        return []

    def download_track(self, url, output_path, **kw):
        return self._fake_file   # «скачали» мгновенно


real_yt_api = mp.yt_api
mp.yt_api = FakeYT()
mp._pl_toggle_match()
deadline = time.time() + 12
while mp._pl_matching and time.time() < deadline:
    root.update()
    time.sleep(0.05)
pump(0.4)
# регрессия зацикливания: ненайденный трек не должен крутить воркер бесконечно
check("подбор: завершился (нет зацикливания на ненайденном)", not mp._pl_matching)
matched_n = sum(1 for e in mp.pl_mgr.get_all()[0]["entries"] if e.get("matched"))
check("подбор: нашлись оба настоящих трека", matched_n == 2, str(matched_n))
check("подбор: кнопка вернулась к «Подобрать»",
      mp.t("pl_match") in mp.pl_match_btn.cget("text"), mp.pl_match_btn.cget("text"))
check("статус: «Подбор завершён: 2 из 3»", "2 из 3" in mp.status_label.cget("text"),
      mp.status_label.cget("text"))
check("статус-колонка: YT", "YT" in mp.pl_track_tree.item(mp.pl_track_tree.get_children()[0], "values")[4],
      str(mp.pl_track_tree.item(mp.pl_track_tree.get_children()[0], "values")))

# ---------- 4. Воспроизведение плейлиста ----------
mp.play_selected_playlist()
pump(1.2)
check("играет: очередь = matched-треки",
      len(mp.current_results) == 2 and mp.current_results[0]["source"] == "youtube",
      str(len(mp.current_results)))
check("играет: воспроизведение стартовало (или статус с именем плейлиста)",
      mp.player.is_playing or "Плейлист" in mp.status_label.cget("text"),
      f"playing={mp.player.is_playing} | {mp.status_label.cget('text')[:60]}")

# двойной клик по неподобранному: автоподбор одного трека
mp.pl_mgr.set_matched(mp.pl_mgr.get_all()[0]["id"], 0, None)
pump(0.2)
mp._refresh_pl_tracks()
mp.pl_track_tree.selection_set(mp.pl_track_tree.get_children()[0])
mp._on_pl_track_double_click()
deadline = time.time() + 10
while time.time() < deadline:
    root.update()
    if mp.pl_mgr.get_all()[0]["entries"][0].get("matched"):
        break
    time.sleep(0.05)
pump(0.5)
check("автоподбор по двойному клику восстановил match",
      mp.pl_mgr.get_all()[0]["entries"][0].get("matched") is not None)

# ---------- 5. Экспорт ----------
pl = mp.pl_mgr.get_all()[0]
exp_dir = tempfile.mkdtemp()
m3u_path = os.path.join(exp_dir, "out.m3u")
mp._pl_export_file(pl, "m3u", m3u_path)
m3u = open(m3u_path, encoding="utf-8").read()
check("экспорт m3u: заголовок", "#EXTM3U" in m3u)
check("экспорт m3u: EXTINF с артистом", "Daft Punk - Get Lucky" in m3u)
check("экспорт m3u: url подобранного", "https://youtu.be/1" in m3u)
txt_path = os.path.join(exp_dir, "out.txt")
mp._pl_export_file(pl, "txt", txt_path)
txt = open(txt_path, encoding="utf-8").read()
check("экспорт txt: список строк", "Skillet - Monster" in txt)
json_path = os.path.join(exp_dir, "out.json")
mp._pl_export_file(pl, "json", json_path)
data = json.load(open(json_path, encoding="utf-8"))
check("экспорт json: matched внутри", data["entries"][0]["matched"]["id"] == "yt1")

# экспорт -> реимпорт JSON теряет ни одного пункта
n, e, s = __import__("playlist_import").from_file(json_path)
check("экспорт json читается обратно", n == pl["name"] and len(e) == 3, f"{n}|{len(e)}")

# ---------- 6. Локальный mp3 из M3U играется без подбора ----------
local_mp3 = os.path.join(exp_dir, "song.mp3")
open(local_mp3, "wb").write(b"ID3 fake mp3")
m3u_local = os.path.join(exp_dir, "local.m3u")
open(m3u_local, "w", encoding="utf-8").write(
    f"#EXTM3U\n#EXTINF:180,Local Artist - Local Song\n{local_mp3}\n")
from playlist_import import from_file as pl_from_file
nl, el, sl = pl_from_file(m3u_local)
check("m3u local: путь распознан", el[0].get("local_path") == local_mp3)
lid = mp.pl_mgr.create(nl, el, source="file")
mp._pl_selected_id = lid
mp._refresh_pl_tracks()
entry_local = mp.pl_mgr.get(lid)["entries"][0]
tr = mp._pl_playable_track(entry_local)
check("playable: локальный трек", tr is not None and tr["source"] == "local")
check("playable: несуществующий локальный -> None",
      mp._pl_playable_track({**entry_local, "local_path": "/nonexistent/x.mp3"}) is None)

# играем локальный файл напрямую
mp.pl_track_tree.selection_set(mp.pl_track_tree.get_children()[0])
mp._on_pl_track_double_click()
pump(0.6)
check("локальный трек запустился (source=local в очереди)",
      bool(mp.current_results) and mp.current_results[0].get("source") == "local",
      str([t.get("source") for t in mp.current_results]))

# ---------- 7. Удаление плейлиста ----------
mp._pl_selected_id = mp.pl_mgr.get_all()[0]["id"]
before = len(mp.pl_mgr.get_all())
mp.pl_mgr.delete(mp._pl_selected_id)
mp._pl_selected_id = None
mp.refresh_playlists()
check("удаление: плейлистов стало меньше", len(mp.pl_mgr.get_all()) == before - 1)
check("удаление: таблица очищена", len(mp.pl_track_tree.get_children()) == 0)

# ---------- 8. Скриншот вкладки (для документации) ----------
# заново создаём плейлист с матчами и снимаем вкладку
pid = mp.pl_mgr.create("Из песочницы: Rock 2025", [
    {"artist": "Daft Punk", "title": "Get Lucky", "duration": 150000, "duration_str": "2:30",
     "matched": {"id": "yt1", "source": "youtube", "title": "Get Lucky (Radio Edit)",
                 "artist": "Daft Punk", "url": "https://youtu.be/1", "duration_str": "2:30"}},
    {"artist": "Skillet", "title": "Monster", "duration": 192000, "duration_str": "3:12"},
], source="text")
mp._pl_selected_id = pid
mp.refresh_playlists()
mp.notebook.select(3)
pump(0.4)
shot = os.path.join(OUT, "playlists_dark.png")
root.update()
try:
    x = root.winfo_rootx(); y = root.winfo_rooty()
    import PIL.ImageGrab as ig
    img = ig.grab()
    img.save(shot)
    print(f"   скриншот: {shot} ({os.path.getsize(shot)} байт)")
except Exception as e:
    print(f"   скриншот пропущен: {e}")

# ---------- восстановление ----------
mp.pl_mgr.delete(pid)
mp.yt_api = real_yt_api
try:
    root.destroy()
except Exception:
    pass
for path, old in saved.items():
    if old is None:
        if os.path.exists(path):
            os.remove(path)
    else:
        open(path, "wb").write(old)
shutil.rmtree(exp_dir, ignore_errors=True)

print(f"\nИТОГ: {'ВСЕ ПЛЕЙЛИСТ-СМОУКИ ПРОШЛИ' if not FAILS else 'FAILS: ' + str(FAILS)}")
sys.exit(1 if FAILS else 0)
