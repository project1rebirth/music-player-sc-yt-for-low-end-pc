"""Скриншоты плеера для GitHub README (v1.3.22) — без сети, на фейковых данных.

Пишет docs/screenshots/*.png.
Запуск: DISPLAY=:98 SDL_AUDIODRIVER=dummy python3 scripts/shot_github.py

Требует Xvfb :98 с fontpath, где семейство "Segoe UI Symbol" даёт иконки
(▶⏸⏹⏪⏩⏮⏭⌕♪♫✖✕♥♡⚙◐≡↻ и флаги), а DejaVu Sans — кириллицу.
Нюанс песочницы: Tk-9 core fonts отдают families() в lowercase-XLFD, поэтому
ui_family() не находит "DejaVu Sans" по членству и падает в TkDefaultFont
(без кириллицы). Выставляем icons._UI_FAMILY = "DejaVu Sans" — ровно тот
выбор, который ui_family() делает на реальной Linux-системе с fontconfig.
"""
import os
import sys
import json
import time

MUSIC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, MUSIC)
os.chdir(MUSIC)
os.environ["SDL_AUDIODRIVER"] = "dummy"

OUT = "/home/z/my-project/docs/screenshots"
os.makedirs(OUT, exist_ok=True)

import icons
icons._UI_FAMILY = "DejaVu Sans"

import tkinter as tk
import main as M
import wizard as W
import lyrics as LY
from recommendations import RecommendationsFeed

# --- бэкапы пользовательских файлов ---
CFG = os.path.join(MUSIC, "config.json")
FAV = os.path.join(MUSIC, "favorites.json")
HIST = os.path.join(MUSIC, "history.json")
baks = {}
for p in (CFG, FAV, HIST):
    baks[p] = open(p, "rb").read() if os.path.exists(p) else None


def write_cfg():
    with open(CFG, "w", encoding="utf-8") as f:
        json.dump({"lang": "ru", "ui": {"theme": "dark", "icon_mode": "plain"},
                   "volume": 72, "cache_limit_mb": 500, "setup_done": True,
                   "metadata": {"source": "off"}}, f)


for p in (FAV, HIST):
    with open(p, "w", encoding="utf-8") as f:
        f.write("[]")
write_cfg()

root = tk.Tk()
root.geometry("960x820+20+20")
mp = M.MusicPlayer(root)


def pump(sec=0.4):
    end = time.time() + sec
    while time.time() < end:
        root.update()
        time.sleep(0.02)


from PIL import ImageGrab


def shot(widget, name):
    widget.update_idletasks()
    x, y = widget.winfo_rootx(), widget.winfo_rooty()
    w_, h_ = widget.winfo_width(), widget.winfo_height()
    img = ImageGrab.grab(xdisplay=os.environ.get("DISPLAY", ":98"),
                         bbox=(x, y, x + w_, y + h_))
    img.save(os.path.join(OUT, name))
    print("shot:", name, img.size)


# ---------- демо-выдача поиска (8 источников) ----------
def trk(i, src, artist, title, dur_str):
    return {"id": f"demo{i}", "source": src, "title": title, "artist": artist,
            "artist_id": 555, "duration": 180000, "duration_str": dur_str,
            "artwork_url": ""}


results = [
    trk(1, "soundcloud", "Raphael Lake", "You Know It", "3:43"),
    trk(2, "youtube", "Aurora Skies", "Northern Lights (Official Video)", "4:05"),
    trk(3, "audius", "Nordlight", "Midnight Drive", "3:28"),
    trk(4, "hearthis", "DJ Volt", "Summer Nights (Club Remix)", "5:12"),
    trk(5, "bandcamp", "Vieta Cloud", "Paper Planes", "3:54"),
    trk(6, "ccmixter", "Snowflake", "City Rain (CC Mix)", "4:47"),
    trk(7, "deezer", "Lena Volna", "Морем быть", "3:31"),
    trk(8, "itunes", "Aaron Levy", "Golden Hour", "3:16"),
]
mp.current_results = results
lbl_map = M.SOURCE_LABELS
for i, t in enumerate(results, 1):
    heart = M.FA["fav_add"] if i <= 2 else M.FA["fav_remove"]
    mp.tree.insert("", tk.END, values=(i, t["artist"], t["title"],
                                       t["duration_str"],
                                       lbl_map.get(t["source"], "?"), heart))
mp.tree.selection_set(mp.tree.get_children()[0])
pump(0.6)
shot(root, "main_dark.png")

mp._set_theme("cyber")
pump(0.5)
shot(root, "main_cyber.png")
mp._set_theme("dark")
pump(0.4)

# ---------- панель текста песни ----------
mp._show_lyrics_panel()
pump(0.5)
demo_lines = [
    (0.0, "♪ Синие фонари ♪"),
    (4.5, "По шпалам ночь летит"),
    (9.0, "Вагон качает в такт"),
    (13.5, "И песня сама с собой"),
    (18.0, "Летит в обратный путь"),
    (22.5, "Синие фонари"),
    (27.0, "Провожают меня вдаль"),
    (31.5, "Станция — рассвет"),
    (36.0, "И утро догонит нас"),
]
try:
    mp.lyrics_panel.set_result({"kind": LY.K_SYNCED, "source": "lrclib",
                                "lines": demo_lines, "plain": None})
    mp.lyrics_panel.update_position(14.0)
    pump(0.5)
    shot(root, "lyrics_dark.png")
finally:
    mp._hide_lyrics_panel()
    pump(0.3)

# ---------- лента рекомендаций ----------
class MyAU:
    """Фейковый Audius: правдоподобная выдача без сети."""
    def trending(self, genre=None, time_range="week", limit=20):
        return [
            trk(101, "audius", "Nordlight", "Midnight Drive", "3:28"),
            trk(102, "audius", "Vieta Cloud", "Paper Planes", "3:54"),
            trk(103, "audius", "Kaimo Air", "Neon Streets", "4:11"),
            trk(104, "audius", "Sunwave", "Первый снег", "3:37"),
            trk(105, "audius", "Lucid Drift", "Slow Motion", "4:52"),
            trk(106, "audius", "Mira Vale", "Тихий берег", "3:05"),
            trk(107, "audius", "Raphael Lake", "Golden Hour", "3:16"),
            trk(108, "audius", "Snowflake", "City Rain (CC Mix)", "4:47"),
        ][:limit]

    def underground(self, limit=10):
        return [trk(201, "audius", "Ilya Nox", "Без слов", "2:58"),
                trk(202, "audius", "Kotovasya", "Vibe 04", "3:22")][:limit]

    def search(self, q, limit=20):
        return []


class MySC:
    client_id = "demo"

    def get_related(self, track_id, limit=5):
        return [trk(301, "soundcloud", "Aaron Levy", "Golden Hour (Live)", "4:02"),
                trk(302, "soundcloud", "Vieta Cloud", "Paper Planes (Acoustic)", "3:41")][:limit]


# персонализация: одно избранное — семя ленты
mp.fav_mgr.add(trk(1, "soundcloud", "Raphael Lake", "You Know It", "3:43"))
mp.rec_feed = RecommendationsFeed(au_api=MyAU(), sc_api=MySC())
mp._feed_loaded = False
mp._feed_seq = 0
mp._feed_refreshing = False
mp.notebook.select(2)
mp._on_tab_changed()
pump(1.2)
shot(root, "recs_dark.png")
mp.notebook.select(0)
pump(0.3)

# ---------- галерея тем ----------
before = set(map(str, root.winfo_children()))
mp._open_theme_picker()
pump(0.5)
tops = [w for w in root.winfo_children()
        if isinstance(w, tk.Toplevel) and str(w) not in before]
if tops:
    gal = max(tops, key=lambda w: w.winfo_width() * w.winfo_height())
    shot(gal, "themes_dark.png")
    gal.destroy()
else:
    shot(root, "themes_dark.png")
pump(0.3)

# ---------- профиль артиста ----------
class ShotProfiles:
    """Фейковый диспетчер: треки артиста без сети."""
    def __init__(self):
        self.tracks = [
            {"id": str(i), "source": "soundcloud", "title": t,
             "artist": "Raphael Lake", "artist_id": 555,
             "duration": 171000 + i * 7000,
             "duration_str": f"{2 + (i // 2)}:{10 + i % 50:02d}", "artwork_url": ""}
            for i, t in enumerate([
                "In The Wild (Official Lyric Video)",
                "Y.O.U. (Official Visualizer)",
                "You Make Me (Official Lyric Video)",
                "Ready", "Vertigo", "Vertigo Lyrics",
                "Golden Hour (feat. Aaron Levy)",
                "All That Is You",
            ])
        ]

    def is_supported(self, track):
        return True

    def get_tracks(self, track, limit=50):
        return list(self.tracks[:limit]), None


mp.artist_profiles = ShotProfiles()
win = mp._open_artist_profile(results[0])
pump(1.0)
shot(win, "artist_dark.png")
win.destroy()
pump(0.3)

# ---------- мастер первого запуска ----------
try:
    wroot = tk.Tk()
    wroot.geometry("720x540+80+80")
    W.SetupWizard(wroot, app_version="1.3.22")
    pump(0.8)
    shot(wroot, "wizard_theme.png")
    wroot.destroy()
    pump(0.2)
except Exception as e:
    print("wizard fail:", e)

# --- восстановление пользовательских файлов ---
for p, bak in baks.items():
    try:
        if bak is not None:
            open(p, "wb").write(bak)
        elif os.path.exists(p):
            os.remove(p)
    except Exception as e:
        print("restore:", p, e)
root.destroy()
print("DONE")
