"""Полный прогон стенда v1.3.20 одной командой."""
import subprocess
import sys
import os
import time

SCRIPTS = "/home/z/my-project/scripts"
ENV = dict(os.environ)
ENV["SDL_AUDIODRIVER"] = "dummy"
ENV["DISPLAY"] = ENV.get("DISPLAY") or ":99"
ENV["MP_SETUP"] = "0"

# (имя, нужен ли Xvfb)
SUITES = [
    ("test_remix_sources.py", False),
    ("test_player_logic.py", True),
    ("test_sources_units.py", False),
    ("test_metadata_units.py", False),
    ("test_sc_hls.py", True),
    ("test_yt_hook.py", True),
    ("test_lyrics_units.py", True),
    ("test_lyrics_ui.py", True),
    ("test_sync_eq.py", False),
    ("test_themes_units.py", False),
    ("test_themes_ui.py", True),
    ("test_ui_smoke.py", True),
    ("test_ui_family.py", True),
    ("test_settings_dialog.py", True),
    ("test_lowend_memory.py", False),
    ("smoke_picker.py", True),
    ("smoke_lyrics.py", True),
    ("e2e_eq_live.py", False),
]

results = []
for name, needs_x in SUITES:
    t0 = time.time()
    p = subprocess.run([sys.executable, os.path.join(SCRIPTS, name)],
                       cwd="/home/z/my-project/music_player", env=ENV,
                       capture_output=True, text=True, timeout=900)
    dt = time.time() - t0
    ok = p.returncode == 0
    tail = [l for l in (p.stdout + p.stderr).splitlines() if l.strip()][-1:]
    results.append((name, ok, dt, tail[0] if tail else ""))
    print(f"{'OK  ' if ok else 'FAIL'} {name:28s} {dt:6.1f}s  {tail[0] if tail else ''}")

print("\nИтог без матриц:", sum(1 for _, ok, _, _ in results if ok), "/", len(results), "зелёные")
sys.exit(0 if all(ok for _, ok, _, _ in results) else 1)
