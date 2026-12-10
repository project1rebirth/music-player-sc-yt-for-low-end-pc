# -*- coding: utf-8 -*-
"""
Стенд v1.3.19 «синхронизация текста + живой эквалайзер + ОЗУ»:

A. Точная позиция: player.get_position() читает SDL-счётчик напрямую,
   без устаревания полсекундного прогресс-потока; пауза возвращает накопленное.
B. swap_eq_file(): подмена файла на лету с сохранением позиции (пауза тоже).
C. apply_eq: alimiter (анти-клиппинг) с падением на версию без лимитера,
   -b:a 192k, кэш-сигнатура с L-маркером; чистые срезы лимитер не зовут.
D. EQ-пресеты: локализованные подписи <-> ключи (ru/en), персист в config,
   флаг _eq_preset_guard не даёт пресету стать «Свои» при var.set.
E. Текст: опережение LINE_LEAD, калибровка ± (панель под Xvfb), тайминги
   предвычислены (_times), кэш в памяти ограничен 64 записями.
F. ОЗУ: JPEG draft() уменьшает декод обложки; yt_dlp не попадает в процесс.
Запуск: python3 scripts/test_sync_eq.py   (для секции E нужен Xvfb :99)
"""
import os
import sys
import types
import tempfile

PROJ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, PROJ)
os.chdir(PROJ)
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

PASS, FAIL = [], []

def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS " if cond else "FAIL ") + name + (f" | {extra}" if extra and not cond else ""))


def make_player():
    """AudioPlayer без pygame-инициализации: атрибуты руками, mixer подменяем."""
    import audio_player as AP
    pl = AP.AudioPlayer.__new__(AP.AudioPlayer)
    pl.current_track = {}
    pl.is_playing = True
    pl.is_paused = False
    pl.volume = 0.7
    pl.position = 5.0
    pl.duration = 120.0
    pl._seek_offset = 0.0
    pl._gen = 0
    pl._was_busy = False
    pl._current_file = None
    pl._current_original = None
    pl._ffmpeg = "ffmpeg"
    pl.eq_enabled = True
    pl.eq_preset = "custom"
    pl.eq_bass_gain = 10.0
    pl.eq_bass_freq = 90
    pl.eq_bass_width = 80
    pl.eq_mid_gain = 0.0
    pl.eq_treble_gain = 2.0
    pl.cache_dir = tempfile.mkdtemp(prefix="eq_test_")
    return AP, pl


class StubMusic:
    def __init__(self):
        self.busy = True
        self._pos_ms = 2500      # SDL-счётчик: время с начала потока
        self.started = None      # play(start=...) фиксируем
        self.paused = False
        self.loaded = None
        self.volume = None

    def get_busy(self): return self.busy
    def get_pos(self): return self._pos_ms
    def stop(self): pass
    def unload(self): pass
    def load(self, f): self.loaded = f
    def play(self, loops=0, start=0.0, fade_ms=0):
        self.started = start
        # реальный SDL обнуляет счётчик времени при новом play —
        # именно поэтому _seek_offset компенсирует стартовую позицию
        self._pos_ms = 0
    def pause(self): self.paused = True
    def set_volume(self, v): self.volume = v


class StubMixer:
    def __init__(self):
        self.music = StubMusic()
    def init(self, **kw): pass
    def quit(self): pass


def make_wav_mp3(path):
    with open(path, "wb") as f:
        f.write(b"\xff\xfb" + b"\0" * (300 * 1024))


# ============================================================
# A. get_position() — точная позиция
# ============================================================
print("--- A. get_position() ---")
AP, pl = make_player()
mx = StubMixer()
AP.mixer = mx

pos = pl.get_position()
check("A1 играет: get_pos(2500мс)+offset = 2.5с", abs(pos - 2.5) < 1e-9, str(pos))

pl._seek_offset = 30.0
pos = pl.get_position()
check("A2 учитывает seek-offset", abs(pos - 32.5) < 1e-9, str(pos))

pl._seek_offset = 0.0
pl.is_paused = True
check("A3 пауза: замороженное self.position", pl.get_position() == 5.0)

pl.is_paused = False
pl.is_playing = False
check("A4 не играет: self.position", pl.get_position() == 5.0)

pl.is_playing = True
mx.music.busy = False  # трек уже кончился
check("A5 busy=False: без рывка вперёд", pl.get_position() == 5.0)

mx.music.busy = True
p_, d_ = pl.get_progress()
check("A6 get_progress() живая позиция", abs(p_ - 2.5) < 1e-9, str(p_))

# ============================================================
# B. swap_eq_file() — подмена с сохранением позиции
# ============================================================
print("--- B. swap_eq_file ---")
fake_eq = os.path.join(pl.cache_dir, "track_eqb10L.mp3")
with open(fake_eq, "wb") as f:
    f.write(b"\xff\xfb" + b"\0" * (200 * 1024))
mx.music._pos_ms = 61_000  # SDL считает 61с потока
pl._seek_offset = 0.0
pl.position = 61.0
pl.is_paused = False
ok = pl.swap_eq_file(fake_eq)
check("B1 swap вернул True", ok is True)
check("B2 play(start=61) — позиция сохранена", abs(mx.music.started - 61.0) < 1e-6, str(mx.music.started))
check("B3 _seek_offset = 61 (компенсация обнулённого счётчика)", abs(pl._seek_offset - 61.0) < 1e-6, str(pl._seek_offset))
check("B4 _current_file подменён", pl._current_file == fake_eq, str(pl._current_file))
check("B5 get_position продолжает с 61с", abs(pl.get_position() - 61.0) < 1e-6, str(pl.get_position()))

pl.position = 10.0
mx.music._pos_ms = 10_000
pl.is_paused = True
ok = pl.swap_eq_file(fake_eq)
check("B6 swap в паузе ok", ok is True)
check("B7 пауза восстановлена", mx.music.paused is True)
check("B8 play(start=10)", abs(mx.music.started - 10.0) < 1e-6, str(mx.music.started))

ok = pl.swap_eq_file(os.path.join(pl.cache_dir, "nope.mp3"))
check("B9 битый путь -> False без исключения", ok is False)

# ============================================================
# C. apply_eq — лимитер, 192k, кэш (у каждого под-теста СВОЙ исходник,
#    чтобы кэш-хит предыдущего не маскировал вызовы ffmpeg)
# ============================================================
print("--- C. apply_eq ---")
real_subprocess = AP.subprocess
src1 = os.path.join(pl.cache_dir, "track1.mp3")
src2 = os.path.join(pl.cache_dir, "track2.mp3")
src3 = os.path.join(pl.cache_dir, "track3.mp3")
src4 = os.path.join(pl.cache_dir, "track4.mp3")
for p in (src1, src2, src3, src4):
    make_wav_mp3(p)

calls = []

def fake_subprocess(fn):
    ns = types.SimpleNamespace(run=fn)
    ns.PIPE = real_subprocess.PIPE  # _run_ffmpeg_af читает subprocess.PIPE
    return ns

def fake_run_ok(cmd, **kw):
    calls.append(cmd)
    class R: pass
    r = R(); r.returncode = 0; r.stderr = b""
    with open(cmd[-1], "wb") as f:
        f.write(b"\xff\xfb" + b"\0" * (150 * 1024))
    return r

def fake_run_alimiter_fails(cmd, **kw):
    calls.append(cmd)
    class R: pass
    r = R()
    if any("alimiter" in str(c) for c in cmd):
        r.returncode = 1
        r.stderr = b"Unknown filter: alimiter"
    else:
        r.returncode = 0
        r.stderr = b""
        with open(cmd[-1], "wb") as f:
            f.write(b"\xff\xfb" + b"\0" * (150 * 1024))
    return r

def fake_run_dead(cmd, **kw):
    class R: pass
    r = R(); r.returncode = 1; r.stderr = b"boom"
    return r

# C1: подъём полос -> лимитер в команде, 192k
calls.clear()
AP.subprocess = fake_subprocess(fake_run_ok)
pl.eq_bass_gain, pl.eq_mid_gain, pl.eq_treble_gain = 10.0, 0.0, 2.0
out = pl.apply_eq(src1)
check("C1 output с L-сигнатурой", out.endswith("_eqb10f90w80m0t2L.mp3"), os.path.basename(out))
check("C2 alimiter в -af при подъёме", calls and any("alimiter" in str(c) for c in calls[0]), str(calls[0] if calls else "?"))
check("C3 192k в команде", calls and "192k" in calls[0])

# C2: сборка ffmpeg не знает alimiter -> автопадение на версию без лимитера
calls.clear()
AP.subprocess = fake_subprocess(fake_run_alimiter_fails)
out = pl.apply_eq(src2)
check("C4 fallback вернул файл", out.endswith("_eqb10f90w80m0t2L.mp3"), os.path.basename(out))
check("C5 было 2 попытки (с лимитером и без)", len(calls) == 2, str(len(calls)))
check("C6 вторая попытка без alimiter", calls and not any("alimiter" in str(c) for c in calls[1]))

# C3: чистые срезы — лимитер не зовётся
calls.clear()
AP.subprocess = fake_subprocess(fake_run_ok)
pl.eq_bass_gain, pl.eq_mid_gain, pl.eq_treble_gain = -3.0, -1.0, -2.0
out = pl.apply_eq(src3)
check("C7 срезы: без L в сигнатуре", out.endswith("_eqb-3f90w80m-1t-2.mp3"), os.path.basename(out))
check("C8 срезы: alimiter не добавлен", calls and not any("alimiter" in str(c) for c in calls[0]))

# C4: ffmpeg сломался совсем -> исходник, мусор не остаётся
calls.clear()
AP.subprocess = fake_subprocess(fake_run_dead)
out = pl.apply_eq(src4)
check("C9 поломка ffmpeg -> исходник", out == src4)
dead_out = src4[:-4] + "_eqb-3f90w80m-1t-2.mp3"
check("C10 мусорный output удалён", not os.path.exists(dead_out), dead_out)

# C5: EQ выключен -> passthrough
pl.eq_enabled = False
out = pl.apply_eq(src1)
check("C11 eq_enabled=False -> passthrough", out == src1)
AP.subprocess = real_subprocess

# ============================================================
# D. EQ-пресеты: локализация <-> ключи, персист, guard
# ============================================================
print("--- D. EQ пресеты/персист ---")
import main as M

check("D1 пресетов 7 (включая custom)", len(M.MusicPlayer.EQ_PRESET_KEYS) == 7)
for k in M.MusicPlayer.EQ_PRESET_KEYS:
    ru = M.I18N["ru"].get("eq_" + k)
    en = M.I18N["en"].get("eq_" + k)
    check(f"D2 i18n eq_{k}", bool(ru) and bool(en), f"ru={ru!r} en={en!r}")
for k, p in M.MusicPlayer.EQ_PRESETS.items():
    check(f"D3 пресет {k} полон", all(f in p for f in ("enabled", "bass", "freq", "width", "mid", "treble")))


class FakeVar:
    def __init__(self, v): self._v = v
    def get(self): return self._v
    def set(self, v): self._v = v


def fake_app(config):
    app = types.SimpleNamespace(
        EQ_PRESET_KEYS=M.MusicPlayer.EQ_PRESET_KEYS,
        EQ_PRESETS=M.MusicPlayer.EQ_PRESETS,
        t=lambda k, *a: M.I18N["ru"].get(k, k),
        eq_preset_var=FakeVar(M.I18N["ru"]["eq_off"]),
        eq_bass_var=FakeVar(5.0), eq_bass_freq_var=FakeVar(80.0),
        eq_bass_w_var=FakeVar(80.0), eq_mid_var=FakeVar(0.0),
        eq_treble_var=FakeVar(2.0),
        player=types.SimpleNamespace(is_playing=False, eq_enabled=False, eq_preset="off",
                                     eq_bass_gain=5.0, eq_bass_freq=80, eq_bass_width=80,
                                     eq_mid_gain=0.0, eq_treble_gain=2.0),
        config=config,
        current_track_idx=-1, current_results=[], _play_seq=0, _eq_seq=0,
        _eq_preset_guard=False,
        _ui_set_status=lambda s: None, _restore_status=lambda: None,
        _ui=lambda f: None,
        root=types.SimpleNamespace(after_cancel=lambda i: None, after=lambda ms, fn=None: None),
    )
    for name in ("_eq_values", "_eq_key", "refresh_eq_combo", "_save_eq_config",
                 "_restore_eq_config", "_on_eq_preset", "_on_eq_param", "_eq_apply_now"):
        setattr(app, name, types.MethodType(getattr(M.MusicPlayer, name), app))
    app.eq_preset_combo = types.SimpleNamespace(configure=lambda **kw: None)
    return app


saved_cfg = []
app = fake_app({})
real_save = M.save_config
M.save_config = lambda cfg: saved_cfg.append(dict(cfg))
try:
    vals = app._eq_values()
    check("D4 _eq_values локализованы", vals[0] == "Выкл" and vals[-1] == "Свои", str(vals))
    check("D5 label->key офф", app._eq_key() == "off")
    app.eq_preset_var.set("Басы")
    check("D6 label->key басы", app._eq_key() == "bass")
    app.eq_preset_var.set("Чужой мусор")
    check("D7 неизвестная подпись -> custom", app._eq_key() == "custom")

    # персист: как в реальном флоу — пресет выставил слайдеры, потом save -> restore
    app.eq_preset_var.set("Электро")
    app.eq_bass_var.set(9.0)
    app.eq_bass_freq_var.set(70)
    app.eq_bass_w_var.set(110)
    app.eq_mid_var.set(0.0)
    app.eq_treble_var.set(6.0)
    app.player.eq_enabled = True
    app.player.eq_preset = "electronic"
    app._save_eq_config()
    check("D8 конфиг сохранён", app.config.get("eq", {}).get("preset") == "electronic" and bool(saved_cfg))

    app2 = fake_app(app.config)
    app2._restore_eq_config()
    check("D9 restore: пресет вернулся", app2.eq_preset_var.get() == "Электро", app2.eq_preset_var.get())
    check("D10 restore: bass вернулся (9.0)", abs(app2.eq_bass_var.get() - 9.0) < 1e-9, str(app2.eq_bass_var.get()))
    check("D10a restore: freq/width вернулись", abs(app2.eq_bass_freq_var.get() - 70) < 1e-9 and abs(app2.eq_bass_w_var.get() - 110) < 1e-9,
          f"{app2.eq_bass_freq_var.get()}/{app2.eq_bass_w_var.get()}")
    check("D11 restore: player.eq_enabled", app2.player.eq_enabled is True)

    app2.config["eq"] = {"preset": "нечто_из_будущего"}
    app2._restore_eq_config()
    check("D12 битый пресет -> off", app2.player.eq_preset == "off")

    # guard: выбор пресета не превращается в «Свои» от var.set слайдеров
    app3 = fake_app({})
    app3.eq_preset_var.set("Басы")
    app3._on_eq_preset()
    check("D13 пресет Басы применился", app3.player.eq_preset == "bass" and app3.player.eq_enabled is True,
          f"{app3.player.eq_preset}/{app3.player.eq_enabled}")
    check("D14 guard: подпись осталась «Басы»", app3.eq_preset_var.get() == "Басы", app3.eq_preset_var.get())
    check("D15 пресет задал полосы (bass=10)", abs(app3.player.eq_bass_gain - 10.0) < 1e-9, str(app3.player.eq_bass_gain))
    check("D16 конфиг записан пресетом", app3.config.get("eq", {}).get("preset") == "bass")

    # ручное движение слайдера -> «Свои»
    app3.eq_preset_guard = False
    app3.eq_mid_var.set(3.0)
    app3._on_eq_param()
    check("D17 ручной сдвиг -> custom", app3.player.eq_preset == "custom" and app3.eq_preset_var.get() == "Свои",
          app3.eq_preset_var.get())

    # смена языка: refresh_eq_combo сохраняет ключ
    app3.player.eq_preset = "vocal"
    app3.eq_preset_var.set(M.I18N["en"]["eq_vocal"])
    app3.t = lambda k, *a: M.I18N["en"].get(k, k)
    app3.refresh_eq_combo()
    check("D18 refresh_eq_combo: EN-подпись", app3.eq_preset_var.get() == "Vocal", app3.eq_preset_var.get())
finally:
    M.save_config = real_save

# ============================================================
# F. ОЗУ: JPEG draft() + кэш текста ограничен
# ============================================================
print("--- F. ОЗУ ---")
try:
    from PIL import Image
    jp = os.path.join(pl.cache_dir, "big_cover.jpg")
    Image.new("RGB", (900, 900), (10, 10, 10)).save(jp, "JPEG")
    img = Image.open(jp)
    full = img.size
    img.draft("RGB", (220, 220))
    drafted = img.size
    small = img.resize((220, 220), Image.LANCZOS)
    check("F1 draft уменьшил декод JPEG", drafted[0] < full[0], f"{full}->{drafted}")
    check("F2 resize до COVER_SIZE", small.size == (220, 220), str(small.size))
    img.close()
except Exception as e:
    check("F1 draft уменьшил декод JPEG", False, repr(e))

import lyrics as LY
fetcher = LY.LyricsFetcher(cache_dir=tempfile.mkdtemp(prefix="lyr_test_"))
res = {"kind": LY.K_PLAIN, "lines": [], "plain": "x" * 50, "source": "lrclib", "instrumental": False}
for i in range(80):
    fetcher._cache_put(f"key{i}", dict(res))
check("F3 кэш текста в памяти <= 64", len(fetcher._mem) <= 64, str(len(fetcher._mem)))
check("F4 свежие записи живы", "key79" in fetcher._mem)

# ============================================================
# E. Панель текста под Xvfb: опережение, калибровка ±, _times
# ============================================================
if os.path.exists("/tmp/.X11-unix/X99"):
    os.environ["DISPLAY"] = ":99"
    print("--- E. LyricsPanel (Xvfb) ---")
    try:
        import tkinter as tk
        root = tk.Tk()
        root.withdraw()
        t = lambda k: M.I18N["ru"].get(k, k)
        shifts = []
        panel = LY.LyricsPanel(root, t_func=t, ui_family="DejaVu Sans",
                               shift_ms=-500, on_shift_change=lambda ms: shifts.append(ms))
        LINES = [(0.0, "строка 0"), (4.0, "строка 1"), (8.0, "строка 2"), (12.0, "строка 3")]
        panel.set_result({"kind": "synced", "lines": LINES, "plain": None,
                          "source": "lrclib", "instrumental": False})
        root.update()
        check("E1 _times предвычислены", panel._times == [0.0, 4.0, 8.0, 12.0], str(panel._times))
        check("E2 shift_ms=-500 принят", panel._shift == -0.5, str(panel._shift))

        panel.update_position(7.80)  # eff = 7.80 + 0.15 - 0.5 = 7.45 -> строка 1
        check("E3 lead+shift: 7.8с -> строка 1", panel._cur == 1, str(panel._cur))
        panel.update_position(8.40)  # eff = 8.05 -> строка 2
        check("E4 8.4с -> строка 2", panel._cur == 2, str(panel._cur))

        panel._shift_delta(0.5)  # -0.5 + 0.5 = 0.0
        check("E5 shift сброшен в 0", panel._shift == 0.0, str(panel._shift))
        check("E6 колбэк сохранил 0 мс", bool(shifts) and shifts[-1] == 0, str(shifts))
        panel.update_position(7.30)
        check("E7 7.3с без сдвига -> строка 1", panel._cur == 1, str(panel._cur))

        panel._shift_delta(0.5)
        check("E8 shift = +0.5", panel._shift == 0.5, str(panel._shift))
        panel.update_position(7.30)  # eff 7.95 -> строка 1
        check("E9 7.3с при +0.5 -> строка 1", panel._cur == 1, str(panel._cur))
        panel.update_position(7.40)  # eff 8.05 -> строка 2
        check("E10 7.4с при +0.5 -> строка 2", panel._cur == 2, str(panel._cur))

        for _ in range(30):
            panel._shift_delta(0.5)
        check("E11 предел +10s", panel._shift == 10.0, str(panel._shift))
        for _ in range(60):
            panel._shift_delta(-0.5)
        check("E12 предел -10s", panel._shift == -10.0, str(panel._shift))
        check("E13 label отражает сдвиг", "-10.0" in panel.lbl_shift.cget("text"), panel.lbl_shift.cget("text"))

        check("E14 кнопки калибровки есть", hasattr(panel, "btn_shift_minus") and hasattr(panel, "btn_shift_plus"))
        from themes import apply_theme
        apply_theme("sunset")
        panel.refresh_theme()
        check("E15 refresh_theme без исключений", panel.btn_shift_plus.winfo_exists())
        root.destroy()
    except Exception as e:
        import traceback; traceback.print_exc()
        check("E панель текста", False, repr(e))
else:
    print("--- E. пропущена (нет Xvfb :99) ---")

# ============================================================
print("--- G. RSS ---")
def rss_mb(pid=None):
    path = f"/proc/{pid or 'self'}/status"
    with open(path) as f:
        for line in f:
            if line.startswith("VmRSS"):
                return int(line.split()[1]) / 1024
    return 0.0
check("G1 import main без yt_dlp в процессе", "yt_dlp" not in sys.modules)
print(f"  [ОЗУ] стенд целиком: {rss_mb():.1f} MB")

# ============================================================
print("")
print(f"ИТОГ: {len(PASS)} PASS / {len(FAIL)} FAIL")
if FAIL:
    print("FAILS:", FAIL)
    sys.exit(1)
