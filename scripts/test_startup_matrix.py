"""MATRIX v1.3.20: полная матрица запусков "python main.py" + крайние случаи конфига.

Часть 1: 9 тем x 2 icon_mode (emoji/plain) x 2 языка (ru/en) = 36 запусков.
Часть 2 (флаг --config-edge): 8 крайних случаев config.json:
  нет файла / битый JSON / пустой {} / None client_id / без секции soundcloud /
  theme не строкой / неизвестный язык / неизвестные лишние ключи.
Критерий каждого кейса: "[INFO] Launch" в player.log за 40 с И нет Traceback в stderr.
MP_SETUP=0: мастер первого запуска (v1.3.20) в матрице отключается — он ждёт
ввода пользователя и без клика блокировал бы Launch; сам мастер покрыт
test_wizard.py (в т.ч. реальный первый запуск subprocess'ом).
Запуск: DISPLAY=:99 SDL_AUDIODRIVER=dummy python3 scripts/test_startup_matrix.py [--config-edge]
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

MUSIC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
TRACKED = ["config.json", "favorites.json", "player.log"]

OK, FAIL = 0, 0
results = []


def run_case(case_name, mode, config_obj, timeout=40):
    """mode: 'write' (config_obj = dict), 'delete' (нет config.json),
    'corrupt' (битый JSON). True если дошёл до Launch без краша."""
    global OK, FAIL
    tmp = tempfile.mkdtemp(prefix="mp_matrix_")
    env = dict(os.environ)
    env["SDL_AUDIODRIVER"] = "dummy"
    env["MP_SETUP"] = "0"  # мастер ждёт кликов — в матрице автозапусков отключён

    paths = {name: os.path.join(MUSIC, name) for name in TRACKED}
    bak = {p: (open(p, "rb").read() if os.path.exists(p) else None) for p in paths.values()}

    try:
        if mode == "write":
            with open(paths["config.json"], "w", encoding="utf-8") as f:
                json.dump(config_obj, f)
        elif mode == "delete":
            if os.path.exists(paths["config.json"]):
                os.remove(paths["config.json"])
        elif mode == "corrupt":
            with open(paths["config.json"], "wb") as f:
                f.write(b"\xff\xfe{this is not json at all\x00\x01")
        if os.path.exists(paths["player.log"]):
            os.remove(paths["player.log"])

        launched = False
        err = ""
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
                break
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


def base_cfg(**over):
    cfg = {"soundcloud": {"client_id": None}, "queue": {},
           "youtube": {"allow_explicit": False, "cookies": ""},
           "ui": {"icon_mode": "emoji", "theme": "dark"}, "lang": "ru",
           "setup_done": True,  # v1.3.20: плеер уже настроен — без мастера
           "cache_limit_mb": 500}
    for k, v in over.items():
        if k == "ui":
            cfg["ui"].update(v)
        else:
            cfg[k] = v
    return cfg


def main():
    edge = "--config-edge" in sys.argv
    if not edge:
        for theme in ["dark", "black", "light", "latte", "ocean", "sunset", "forest", "gta6", "cyber"]:
            for icons in ["emoji", "plain"]:
                for lang in ["ru", "en"]:
                    run_case(f"{theme}/{icons}/{lang}", "write", base_cfg(ui={"theme": theme, "icon_mode": icons}, lang=lang))
    else:
        run_case("нет config.json", "delete", None)
        run_case("битый JSON", "corrupt", None)
        run_case("пустой {}", "write", {})
        run_case("client_id=None", "write", base_cfg(soundcloud={"client_id": None}))
        run_case("нет секции soundcloud", "write", {k: v for k, v in base_cfg().items() if k != "soundcloud"})
        run_case("theme не строкой (123)", "write", base_cfg(ui={"theme": 123}))
        run_case("неизвестный язык de", "write", base_cfg(lang="de"))
        run_case("лишние ключи", "write", {**base_cfg(), "unknown_future": {"x": 1}, "legacy_theme_v0": "dark"})

    print("=" * 64)
    print(f"МАТРИЦА ЗАПУСКОВ: {OK} OK, {FAIL} FAIL из {OK + FAIL}")
    for name, ok, msg in results:
        print(("  PASS " if ok else "  FAIL ") + name + " — " + msg)
    print("=" * 64)
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
