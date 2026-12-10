"""REGRESSION v1.3.14a: краш запуска "python main.py" (KeyError: 'selection_fg').

Баг: COLORS жил в main.py, apply_theme() делал "import main" обратно.
При запуске скриптом ("python main.py") код грузится как модуль __main__,
import main создавал ВТОРОЙ экземпляр модуля с ДРУГИМ словарём COLORS —
палитра применялась не туда, _setup_styles падал KeyError до отрисовки окна.
Юнит-тесты это пропустили: они делают "import main" (двойного экземпляра нет).

Тест запускает main.py НАСТОЯЩИМ subprocess'ом (режим __main__, как у
пользователя) для каждой стартовой темы + legacy-конфиг (theme на верхнем
уровне config.json) и требует строку "[INFO] Launch" в player.log.
Запуск: DISPLAY=:99 SDL_AUDIODRIVER=dummy python3 scripts/test_startup_subprocess.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

MUSIC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")

OK, FAIL = 0, 0
results = []

# Файлы, которые плеер читает/пишет при старте: бэкапим и восстанавливаем
TRACKED = ["config.json", "favorites.json", "player.log"]


def run_case(case_name, config_patch, timeout=40):
    """Запускает main.py subprocess'ом с данным config.json; True если дошёл до Launch."""
    global OK, FAIL
    tmp = tempfile.mkdtemp(prefix="mp_startup_")
    env = dict(os.environ)
    env["SDL_AUDIODRIVER"] = "dummy"  # в песочнице нет звуковой карты
    env["MP_SETUP"] = "0"  # v1.3.20: мастер покрыт test_wizard.py, тут — регресс Launch

    paths = {name: os.path.join(MUSIC, name) for name in TRACKED}
    bak = {p: (open(p, "rb").read() if os.path.exists(p) else None) for p in paths.values()}

    # готовим config.json кейса
    base = {"soundcloud": {"client_id": None}, "queue": {},
            "youtube": {"allow_explicit": False, "cookies": ""},
            "ui": {"icon_mode": "emoji", "theme": "dark"}, "lang": "ru",
            "setup_done": True,  # v1.3.20: без мастера в автотестах
            "cache_limit_mb": 500}
    base.update(config_patch)
    with open(paths["config.json"], "w", encoding="utf-8") as f:
        json.dump(base, f)
    if os.path.exists(paths["player.log"]):
        os.remove(paths["player.log"])

    launched = False
    err = ""
    try:
        proc = subprocess.Popen(
            [sys.executable, "main.py"], cwd=MUSIC, env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        deadline = time.time() + timeout
        while time.time() < deadline:
            if os.path.exists(paths["player.log"]):
                with open(paths["player.log"], "r", encoding="utf-8", errors="replace") as f:
                    if "[INFO] Launch" in f.read():
                        launched = True
                        break
            if proc.poll() is not None:
                break  # процесс умер раньше Launch — краш
            time.sleep(0.25)
        proc.terminate()
        try:
            err = proc.communicate(timeout=5)[1].decode("utf-8", "replace")
        except subprocess.TimeoutExpired:
            proc.kill()
            err = proc.communicate()[1].decode("utf-8", "replace")

        crashed = "Traceback" in err
        if launched and not crashed:
            OK += 1
            results.append((case_name, True, "Launch достигнут, крашей нет"))
            return True
        FAIL += 1
        tail = [l for l in err.splitlines() if l.strip()][-3:]
        results.append((case_name, False,
                        "Launch=" + str(launched) + (" | " + " / ".join(tail) if tail else "")))
        return False
    finally:
        for p, data in bak.items():
            if data is None:
                if os.path.exists(p):
                    os.remove(p)
            else:
                with open(p, "wb") as f:
                    f.write(data)
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    cases = [
        ("dark",       {"ui": {"theme": "dark"}}),
        ("black",      {"ui": {"theme": "black"}}),
        ("light",      {"ui": {"theme": "light"}}),
        ("ocean",      {"ui": {"theme": "ocean"}}),
        ("sunset",     {"ui": {"theme": "sunset"}}),
        ("forest",     {"ui": {"theme": "forest"}}),
        ("gta6",       {"ui": {"theme": "gta6"}}),
        # legacy: theme на верхнем уровне (как в старом config.json пользователя)
        ("legacy_top", {"theme": "light", "ui": {"icon_mode": "plain"}}),
        # битая тема не должна крашить — фолбэк на dark
        ("bad_theme",  {"ui": {"theme": "neon_pink_9000"}}),
    ]
    for name, patch in cases:
        run_case(name, patch)

    print("=" * 64)
    print(f"STARTUP SUBPROCESS-ТЕСТЫ: {OK} OK, {FAIL} FAIL из {OK + FAIL}")
    for name, ok, msg in results:
        print(("  PASS " if ok else "  FAIL ") + name + " — " + msg)
    print("=" * 64)
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
