"""
Тесты МАСТЕРА ПЕРВОГО ЗАПУСКА (v1.3.20).

Часть A (в процессе, под Xvfb): окно строится, шаги листаются, клик по карточке
темы даёт ЖИВОЙ предпросмотр (палитра меняется мгновенно), клик по языку
переключает все строки, «Готово» пишет config.json (setup_done=True + выбор),
«Отмена» тоже ставит setup_done (не nag-ить при каждом старте).

Часть B (настоящий subprocess "python main.py"):
  1) первый запуск (нет config.json) -> в player.log появляется
     "[WIZARD] shown (step 1/3)" И нет Traceback;
  2) MP_SETUP=0 с отсутствующим config.json -> обычный "[INFO] Launch"
     без мастера (режим автотестов/kiosk).

Запуск: DISPLAY=:99 SDL_AUDIODRIVER=dummy python3 scripts/test_wizard.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

MUSIC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, MUSIC)
os.chdir(MUSIC)
os.environ["SDL_AUDIODRIVER"] = "dummy"

import tkinter as tk
import themes
import wizard
from themes import COLORS, THEME_ORDER

PASS, FAIL = [], []


def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS " if cond else "FAIL ") + name + (f" | {extra}" if extra and not cond else ""))


CONFIG = os.path.join(MUSIC, "config.json")

# ============================================================
# Часть A: окно мастера в процессе
# ============================================================
print("--- Часть A: окно мастера ---")

# конфиг-песочница: бэкапим и восстановим в конце
cfg_bak = open(CONFIG, "rb").read() if os.path.exists(CONFIG) else None
with open(CONFIG, "w", encoding="utf-8") as f:
    json.dump({"lang": "ru", "ui": {"theme": "dark", "icon_mode": "emoji"},
               "cache_limit_mb": 500}, f)  # без setup_done — как первый запуск

root = tk.Tk()
w = wizard.SetupWizard(root)
root.update()

check("окно: 3 шага построены", len(w.frames) == 3)
check("карточек тем 9 (3x3)", len(w._theme_cards) == 9)
check("языковых карточек 2", len(w._lang_cards) == 2)
check("сайдбар: 3 строки шагов", len(w.step_rows) == 3)
check("старт на шаге 1", w.step == 0)
check("кнопка Назад disabled на шаге 1", str(w.btn_back.cget("state")) == "disabled",
      str(w.btn_back.cget("state")))
check("RU-тексты по умолчанию", w.btn_next.cget("text") == "Далее →",
      w.btn_next.cget("text"))

# --- живой предпросмотр темы ---
w._card_click("cyber")(None)
root.update()
check("предпросмотр: accent стал кислотно-зелёным", COLORS["accent"] == "#00e87b",
      COLORS["accent"])
check("предпросмотр: фон окна перекрасился", w.root.cget("bg") == "#070b09",
      w.root.cget("bg"))
check("selection сменился", w.theme_key == "cyber")

# --- шаг 2: язык ---
w._next(); root.update()
check("шаг 2 активен", w.step == 1)
check("Назад доступна", str(w.btn_back.cget("state")) == "normal")
w._lang_click("en")(None); root.update()
check("язык переключился", w.lang == "en")
check("кнопки стали EN", w.btn_next.cget("text") == "Next →", w.btn_next.cget("text"))
check("заголовок шага EN", w._t2_head.cget("text") == "Choose interface language",
      w._t2_head.cget("text"))
check("названия шагов EN в сайдбаре", w.step_rows[0][1].cget("text") == "Appearance",
      w.step_rows[0][1].cget("text"))
w._lang_click("ru")(None); root.update()
check("обратно на RU", w.btn_next.cget("text") == "Далее →")

# --- шаг 3 и «Готово» ---
w._next(); root.update()
check("шаг 3 активен", w.step == 2)
check("на шаге 3 кнопка «Готово»", w.btn_next.cget("text") == "Готово ✓",
      w.btn_next.cget("text"))
w.var_cache.set(1234)
w.var_keep.set(False)
w._next()
t0 = time.time()
while time.time() - t0 < 3 and not w.finished:
    root.update()
check("«Готово» закрыло мастер (finished=True)", w.finished)
cfg = json.load(open(CONFIG, encoding="utf-8"))
check("конфиг: setup_done=True", cfg.get("setup_done") is True)
check("конфиг: тема cyber записана", cfg.get("ui", {}).get("theme") == "cyber")
check("конфиг: язык ru", cfg.get("lang") == "ru")
check("конфиг: лимит 1234", cfg.get("cache_limit_mb") == 1234, str(cfg.get("cache_limit_mb")))
check("конфиг: keep_audio=False", cfg.get("cache", {}).get("keep_audio_on_exit") is False)
check("лимит дошёл до CacheManager", __import__("cache_manager").cache_manager.limit_mb == 1234)

# --- отмена: setup_done ставится, выбор не пишется ---
w2 = wizard.SetupWizard(root)
root.update()
w2._card_click("sunset")(None)
root.update()
w2._cancel()
t0 = time.time()
while time.time() - t0 < 3 and w2.finished:
    root.update()
cfg2 = json.load(open(CONFIG, encoding="utf-8"))
check("отмена: setup_done=True", cfg2.get("setup_done") is True)
check("отмена: тема НЕ записалась (осталась cyber)", cfg2.get("ui", {}).get("theme") == "cyber",
      str(cfg2.get("ui", {}).get("theme")))
check("отмена: finished=False", w2.finished is False)

# --- needs_setup ---
check("needs_setup: свежий конфиг -> True", wizard.needs_setup({}) is True)
check("needs_setup: после мастера -> False", wizard.needs_setup(cfg2) is False)

root.destroy()

# ============================================================
# Часть B: настоящий subprocess "python main.py"
# ============================================================
print("--- Часть B: subprocess первый запуск ---")

LOG = os.path.join(MUSIC, "player.log")
FAV = os.path.join(MUSIC, "favorites.json")
tracked = [CONFIG, LOG, FAV]
bak = {p: (open(p, "rb").read() if os.path.exists(p) else None) for p in tracked}


def wait_marker(path, marker, proc, deadline_sec=45):
    end = time.time() + deadline_sec
    while time.time() < end:
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8", errors="replace") as f:
                    if marker in f.read():
                        return True
            except Exception:
                pass
        if proc.poll() is not None:
            return False
        time.sleep(0.25)
    return False


def restore():
    for p, data in bak.items():
        if data is None:
            if os.path.exists(p):
                os.remove(p)
        else:
            with open(p, "wb") as f:
                f.write(data)


# B1: первый запуск без config.json -> МАСТЕР появляется
try:
    for p in tracked:
        if os.path.exists(p):
            os.remove(p)
    env = dict(os.environ)
    env["SDL_AUDIODRIVER"] = "dummy"
    env.pop("MP_SETUP", None)  # мастер ВКЛЮЧЁН — как у пользователя на первом старте
    proc = subprocess.Popen([sys.executable, "main.py"], cwd=MUSIC, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    shown = wait_marker(LOG, "[WIZARD] shown", proc)
    time.sleep(0.5)
    err = b""
    proc.terminate()
    try:
        err = proc.communicate(timeout=5)[1]
    except subprocess.TimeoutExpired:
        proc.kill()
        err = proc.communicate()[1]
    check("B1: первый запуск показывает мастер", shown,
          "нет '[WIZARD] shown' в player.log")
    check("B1: без Traceback", b"Traceback" not in err, err.decode("utf-8", "replace")[-200:])
finally:
    restore()

# B2: MP_SETUP=0 (автотесты/kiosk) -> обычный Launch без мастера
try:
    for p in tracked:
        if os.path.exists(p):
            os.remove(p)
    env = dict(os.environ)
    env["SDL_AUDIODRIVER"] = "dummy"
    env["MP_SETUP"] = "0"
    proc = subprocess.Popen([sys.executable, "main.py"], cwd=MUSIC, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    launched = wait_marker(LOG, "[INFO] Launch", proc)
    time.sleep(0.5)
    err = b""
    proc.terminate()
    try:
        err = proc.communicate(timeout=5)[1]
    except subprocess.TimeoutExpired:
        proc.kill()
        err = proc.communicate()[1]
    check("B2: MP_SETUP=0 -> обычный Launch", launched, "нет '[INFO] Launch'")
    check("B2: без Traceback", b"Traceback" not in err, err.decode("utf-8", "replace")[-200:])
    check("B2: мастер не показывался",
          "[WIZARD] shown" not in open(LOG, encoding="utf-8", errors="replace").read())
finally:
    restore()

print("\n" + "=" * 64)
print(f"WIZARD: {len(PASS)} OK, {len(FAIL)} FAIL из {len(PASS) + len(FAIL)}")
if FAIL:
    for name in FAIL:
        print("  FAIL:", name)
print("=" * 64)
sys.exit(1 if FAIL else 0)
