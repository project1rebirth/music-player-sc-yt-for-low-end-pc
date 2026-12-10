# -*- coding: utf-8 -*-
"""Реальный e2e v1.3.19: живая смена EQ не рвёт песню и не отстаёт.
Генерируем 40-сек синус через ffmpeg, играем настоящим pygame-микшером,
на ходу применяем EQ (настоящий ffmpeg) и проверяем:
  1) позиция продолжается с той же секунды (не 0:00);
  2) get_position() идёт вперёд монотонно (без устаревания);
  3) файл подменён на EQ-версию.
Запуск: DISPLAY=:99 SDL_AUDIODRIVER=dummy python3 scripts/e2e_eq_live.py
"""
import os
import sys
import time

PROJ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, PROJ)
os.chdir(PROJ)
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from audio_player import AudioPlayer
from imageio_ffmpeg import get_ffmpeg_exe

FF = get_ffmpeg_exe()
tmp = "/tmp/e2e_eq"
os.makedirs(tmp, exist_ok=True)
src = os.path.join(tmp, "sine40s.mp3")

if not os.path.exists(src) or os.path.getsize(src) < 100 * 1024:
    r = os.system(f'"{FF}" -y -f lavfi -i "sine=frequency=440:duration=40" '
                  f'-ar 44100 -ac 2 -b:a 192k "{src}" > /dev/null 2>&1')
    assert r == 0, "ffmpeg не смог сгенерировать синус"

assert os.path.getsize(src) > 100 * 1024, "синус слишком маленький"

pl = AudioPlayer()
pl.eq_enabled = True
pl.eq_preset = "bass"
pl.eq_bass_gain = 8.0
pl.eq_bass_freq = 90
pl.eq_bass_width = 80
pl.eq_mid_gain = 0.0
pl.eq_treble_gain = 2.0

ok = pl.play_file(src, {"source": "local", "artist": "Test", "title": "Sine", "duration": 40000})
assert ok, "play_file не стартовал"
print("PASS 0: трек играет, duration =", pl.duration)

# ждём 3.5 сек реального воспроизведения
time.sleep(3.5)
pos_before = pl.get_position()
print(f"позиция перед EQ: {pos_before:.2f} с")
assert pos_before > 2.0, f"позиция должна быть >2с, а не {pos_before}"

# живая смена EQ: apply_eq при play_file уже посчитал EQ-версию в worker-потоке,
# поэтому здесь кэш отвечает мгновенно; swap_eq_file подменяет файл с позицией
t0 = time.perf_counter()
eqf = pl.apply_eq(pl._current_original)
apply_t = time.perf_counter() - t0
print(f"apply_eq за {apply_t:.3f}с -> {os.path.basename(eqf)}")
assert os.path.exists(eqf) and os.path.getsize(eqf) > 100 * 1024, "EQ-файл не создан/пуст"
assert "_eq" in eqf, "apply_eq вернул исходник вместо EQ-версии"

ok = pl.swap_eq_file(eqf)
assert ok, "swap_eq_file не удался"
pos_after = pl.get_position()
print(f"позиция после подмены: {pos_after:.2f} с")
assert abs(pos_after - pos_before) < 1.5, \
    f"позиция прыгнула с {pos_before:.2f} на {pos_after:.2f}"

# 2 сек — позиция монотонно растёт БЕЗ отставания
p1 = pl.get_position()
time.sleep(2.0)
p2 = pl.get_position()
print(f"через 2с: {p1:.2f} -> {p2:.2f}")
assert p2 > p1 + 1.5, f"позиция не идёт вперёд: {p1} -> {p2}"
assert abs((p2 - p1) - 2.0) < 0.6, f"скорость позиции неправильная: дельта {p2 - p1:.2f} за 2с"

# трек всё ещё играет и файл подменён
assert pl.is_playing and pl._current_file == eqf

pl.cleanup()
print("PASS 1: позиция сохранена при живой смене EQ")
print("PASS 2: get_position() идёт монотонно в реальном времени")
print("PASS 3: файл подменён на EQ-версию")
print("E2E EQ LIVE: ALL OK")
