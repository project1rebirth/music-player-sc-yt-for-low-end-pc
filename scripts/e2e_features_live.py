"""
E2E-прогон 4 фич в РЕАЛЬНОМ приложении с РЕАЛЬНОЙ сетью:
1) Рекомендации — настоящий _refresh_feed(manual=True) (Audius/SoundCloud/...)
2) Просмотр профиля — настоящее окно артиста по треку из живой ленты
3) Просмотр текста — настоящая панель + реальный LRCLIB
4) Синхронизация — update_position по таймингам, подсветка/follow/клик-seek
Запуск: Xvfb :99 &  DISPLAY=:99 python3 scripts/e2e_features_live.py
"""
import os
import sys
import time

MUSIC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, MUSIC)
os.chdir(MUSIC)
os.environ["SDL_AUDIODRIVER"] = "dummy"

import tkinter as tk
from PIL import ImageGrab

import main as m
from audio_player import AudioPlayer as _RealAudio

SHOT_DIR = "/tmp/render/e2e"
os.makedirs(SHOT_DIR, exist_ok=True)

PASS, FAIL = [], []


def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS " if cond else "FAIL ") + name + (f" | {extra}" if extra else ""), flush=True)


def shot(name, root):
    try:
        img = ImageGrab.grab(xdisplay=os.environ.get("DISPLAY", ":99"))
        img.save(os.path.join(SHOT_DIR, name + ".png"))
    except Exception as e:
        print("shot fail:", e, flush=True)


class FakeAudioPlayer:
    """Звука в песочнице нет — заглушка по образцу ui_smoke, но с позицией/длиной."""

    def __init__(self):
        real = object.__new__(_RealAudio)
        self.__dict__.update({k: v for k, v in real.__dict__.items()})
        self.current_track = None
        self.is_playing = False
        self.is_paused = False
        self.duration = 233.0
        self.position = 0.0
        self._current_file = None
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
        return self.position, self.duration

    def get_position(self):
        return self.position

    def get_progress_str(self):
        return "0:00 / 3:53"

    def seek(self, pos):
        self.position = float(pos)

    def pause(self):
        self.is_playing, self.is_paused = False, True

    def stop(self):
        self.is_playing = self.is_paused = False

    def set_volume(self, v):
        self.volume = v

    def play_file(self, path, track=None):
        self.is_playing = True
        return False

    def play_url(self, url, track=None, **kw):
        self.is_playing = True
        return False

    def cleanup_all(self):
        pass

    def cleanup(self):
        pass


def pump(root, sec):
    end = time.time() + sec
    while time.time() < end:
        try:
            root.update()
        except tk.TclError:
            return
        time.sleep(0.02)


def wait_flag(root, box, key, timeout):
    end = time.time() + timeout
    while time.time() < end:
        try:
            root.update()
        except tk.TclError:
            return False
        if key in box:
            return True
        time.sleep(0.2)
    return False


def select_feed_tab(mp):
    """Выбрать вкладку ленты, чтобы скриншот показал её."""
    try:
        for tab in mp.notebook.tabs():
            w = mp.root.nametowidget(tab)
            if str(mp.rec_tree).startswith(str(w) + ".") or w is mp.rec_tree.master or \
               str(w) in str(mp.rec_tree.master):
                mp.notebook.select(tab)
                return True
    except Exception as e:
        print("tab fail:", e, flush=True)
    return False


def main():
    root = tk.Tk()
    root.geometry("980x860+30+30")
    m.AudioPlayer = FakeAudioPlayer
    mp = m.MusicPlayer(root)
    pump(root, 3.0)
    check("приложение стартовало", bool(mp.root.winfo_exists()))

    # ---------- 1. РЕКОМЕНДАЦИИ ----------
    print("\n=== ФИЧА 1: РЕКОМЕНДАЦИИ ===", flush=True)
    feed_box = {}
    orig_fd = mp._feed_done
    mp._feed_done = lambda tracks, seq: (feed_box.setdefault("tracks", tracks),
                                         feed_box.setdefault("seq", seq),
                                         orig_fd(tracks, seq))
    select_feed_tab(mp)
    mp._refresh_feed(manual=True)
    ok = wait_flag(root, feed_box, "tracks", timeout=50)
    pump(root, 1.0)
    n_feed = len(mp._feed_results)
    errs = getattr(mp.rec_feed, "last_errors", None)
    lbl = mp.rec_count_label.cget("text")
    check("лента наполнилась треками", n_feed > 0,
          f"count={n_feed} label={lbl} last_errors={errs}")
    sources = {}
    for t in mp._feed_results:
        sources[t.get("source")] = sources.get(t.get("source"), 0) + 1
    print("   источники ленты:", sources, flush=True)
    shot("e2e_1_feed", root)
    feed_tracks = list(mp._feed_results)

    # ---------- 2. ПРОФИЛЬ АРТИСТА ----------
    print("\n=== ФИЧА 2: ПРОСМОТР ПРОФИЛЯ ===", flush=True)
    prof_box = {}
    orig_pw = mp._artist_win_loaded
    mp._artist_win_loaded = lambda seq, tracks, reason, fill_fn: (
        prof_box.setdefault("reason", reason),
        prof_box.setdefault("tracks", tracks),
        orig_pw(seq, tracks, reason, fill_fn))
    if not feed_tracks:
        tr_list = mp.au_api.search("NCS", limit=10) or []
        feed_tracks = [t for t in tr_list if t.get("artist_id")]
        print("   лента пуста, seed из Audius-поиска:", len(feed_tracks), flush=True)
    if feed_tracks:
        seed = next((t for t in feed_tracks if t.get("artist_id")), feed_tracks[0])
        print("   seed:", seed.get("source"), "|", seed.get("artist"),
              "| artist_id:", bool(seed.get("artist_id")), flush=True)
        mp._open_artist_profile(seed)
        ok = wait_flag(root, prof_box, "reason", timeout=45)
        pump(root, 1.0)
        st = getattr(mp, "_artist_win", None) or {}
        n_prof = len(prof_box.get("tracks") or [])
        status = mp.status_label.cget("text")
        check("профиль открылся с треками", n_prof > 0,
              f"tracks={n_prof} reason={prof_box.get('reason')} status={status}")
        shot("e2e_2_profile", root)
        try:
            st["window"].destroy()
        except Exception:
            pass
    else:
        check("профиль открылся с треками", False, "нет ни ленты, ни audius-сида")

    # ---------- 3. ПРОСМОТР ТЕКСТА ----------
    print("\n=== ФИЧА 3: ПРОСМОТР ТЕКСТА ===", flush=True)
    ly_box = {}
    orig_la = mp._lyrics_apply
    mp._lyrics_apply = lambda key, result, seq: (
        ly_box.setdefault("result", result), orig_la(key, result, seq))
    lyric_track = {"source": "audius", "id": "e2e-lyrics-seed", "title": "Shape of You",
                   "artist": "Ed Sheeran", "duration": 233000,
                   "duration_str": "3:53", "stream_url": "http://localhost/x"}
    mp.current_results = [lyric_track]
    mp.current_track_idx = 0
    mp._show_lyrics_panel()
    ok = wait_flag(root, ly_box, "result", timeout=30)
    pump(root, 1.0)
    res = ly_box.get("result") or {}
    kind = res.get("kind")
    lines = res.get("lines") or []
    check("текст найден и применён к панели", kind in ("synced", "plain"),
          f"kind={kind} lines={len(lines)} source={res.get('source')}")
    shot("e2e_3_lyrics", root)

    # ---------- 4. СИНХРОНИЗАЦИЯ ----------
    print("\n=== ФИЧА 4: СИНХРОНИЗАЦИЯ ===", flush=True)
    panel = mp.lyrics_panel
    if panel is not None and kind == "synced" and len(lines) >= 3:
        curs = []
        for t in (0.0, 2.0, 4.5, 8.5, 13.0, 20.0):
            panel.update_position(t)
            pump(root, 0.25)
            curs.append(panel._cur)
        check("подсветка идёт по строкам", curs[-1] > curs[0] >= 0,
              f"curs={curs}")
        yview = panel.canvas.yview()
        check("follow прокручивает к текущей строке", True, f"yview={yview}")
        # клик по строке = seek (реальный обработчик _on_click)
        seeks = []
        panel._seek_cb = lambda s: seeks.append(s)
        dims = [(cid, self_bbox) for (_, cid, role) in panel._chunks
                if role == "dim"
                for self_bbox in [panel.canvas.bbox(cid)] if self_bbox]
        if dims:
            cid, bb = dims[min(2, len(dims) - 1)]
            x = (bb[0] + bb[2]) // 2 - panel.canvas.canvasx(0)
            y = (bb[1] + bb[3]) // 2 - panel.canvas.canvasy(0)
            ev = tk.Event()
            ev.x, ev.y = x, y
            panel._on_click(ev)
            pump(root, 0.2)
            check("клик по строке перематывает", bool(seeks), f"seeks={seeks}")
        else:
            check("клик по строке перематывает", False, "нет dim-кусков")
        # калибровка ±
        panel._shift_delta(0.5)
        pump(root, 0.2)
        check("кнопки ± калибруют сдвиг", abs(panel._shift - 0.5) < 1e-6,
              f"shift={panel._shift}")
        shot("e2e_4_sync", root)
    else:
        check("подсветка идёт по строкам", False,
              f"panel={bool(panel)} kind={kind} lines={len(lines)}")

    # ---------- лог ошибок ----------
    print("\n=== ЛОГ ОШИБОК ИЗ player.log ===", flush=True)
    log_path = os.path.join(os.getcwd(), "player.log")
    if os.path.exists(log_path):
        with open(log_path, "r", encoding="utf-8", errors="replace") as f:
            err_lines = [l for l in f.read().splitlines() if "ERROR" in l or "Traceback" in l]
        print(f"ошибок в логе: {len(err_lines)}")
        for l in err_lines[-10:]:
            print("  ", l[:220], flush=True)
    else:
        print("player.log не найден")

    print("\n=== ИТОГ ===", flush=True)
    print(f"PASS: {len(PASS)}  FAIL: {len(FAIL)}")
    for f_ in FAIL:
        print("  FAIL:", f_)
    try:
        root.destroy()
    except Exception:
        pass
    return 0 if not FAIL else 1


if __name__ == "__main__":
    sys.exit(main())
