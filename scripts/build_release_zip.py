#!/usr/bin/env python3
"""Сборка релизного зипа v1.3.23 (плоская структура как у прошлых релизов)
+ байт-в-байт проверка против рабочей копии."""
import json
import shutil
import zipfile
from pathlib import Path

ROOT = Path("/home/z/my-project")
SRC = ROOT / "music_player"
OUT = ROOT / "download/music_player_v1.3.23_repeat_fix.zip"
WORK = Path("/tmp/rel_build_v1323")

# Свежий config: setup_done=False -> первый запуск показывает мастер.
# Структура повторяет defaults из utils.load_config().
FRESH_CONFIG = {
    "soundcloud": {"client_id": None},
    "metadata": {"source": "auto"},
    "queue": {
        "loop": True,
        "repeat_one": False,
        "recommend_on_end": True,
        "fallback_enabled": True,
        "fallback_limit": 6,
    },
    "youtube": {"allow_explicit": False, "cookies": ""},
    "ui": {"icon_mode": "emoji", "theme": "dark", "lyrics_open": False},
    "volume": 0.7,
    "cache_limit_mb": 500,
    "cache": {"keep_audio_on_exit": True},
    "setup_done": False,
}


def main() -> int:
    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir(parents=True)
    copied = []
    for src in sorted(SRC.glob("*.py")):
        shutil.copy2(src, WORK / src.name)
        copied.append(src.name)
    for name in ("README.md",):
        shutil.copy2(SRC / name, WORK / name)
        copied.append(name)
    # requirements.txt с подготовки GitHub живёт в корне репо (b056560)
    shutil.copy2(ROOT / "requirements.txt", WORK / "requirements.txt")
    copied.append("requirements.txt")
    (WORK / "config.json").write_text(
        json.dumps(FRESH_CONFIG, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    copied.append("config.json")

    OUT.unlink(missing_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(WORK.iterdir()):
            z.write(f, f.name)

    # --- проверка байт-в-байт ---
    with zipfile.ZipFile(OUT) as z:
        assert z.testzip() is None, "архив повреждён"
        names = set(z.namelist())
        assert len(names) == len(copied), f"{len(names)} != {len(copied)}"
        for name in copied:
            data = z.read(name)
            if name == "config.json":
                assert json.loads(data)["setup_done"] is False
                continue
            ref_src = ROOT / name if name == "requirements.txt" else SRC / name
            assert data == ref_src.read_bytes(), f"байт-diff: {name}"
        assert 'VERSION = "1.3.23"' in z.read("main.py").decode("utf-8")
    print(f"OK: {OUT.name}  {OUT.stat().st_size / 1024:.1f} KB  "
          f"{len(copied)} файлов, байт-diff чист")
    return 0


if __name__ == "__main__":
    sys_exit = main()
    raise SystemExit(sys_exit)
