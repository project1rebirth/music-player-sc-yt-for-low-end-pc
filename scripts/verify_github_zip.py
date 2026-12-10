#!/usr/bin/env python3
"""Проверка зипа для GitHub: состав = git ls-files HEAD, без мусора и секретов."""
import subprocess
import sys
import zipfile
from pathlib import Path

ZIP = Path(sys.argv[1]) if len(sys.argv) > 1 else \
    Path("/home/z/my-project/download/music_player_v1.3.23_github.zip")
PREFIX = sys.argv[2] if len(sys.argv) > 2 else "music_player_v1.3.23/"
JUNK = (".env", "config.json", "favorites.json", "history.json", "player.log",
        "favorites.json.bak", "__pycache__/", "cache/", ".git/", ".venv/", "download/")

def main() -> int:
    info = ZIP.stat()
    print(f"zip: {ZIP.name}  size: {info.st_size / 1024:.1f} KB")

    with zipfile.ZipFile(ZIP) as z:
        bad = z.testzip()
        assert bad is None, f"повреждён файл в архиве: {bad}"
        names = [n for n in z.namelist() if not n.endswith("/")]
        stripped = {n[len(PREFIX):] for n in names}
        assert all(n.startswith(PREFIX) for n in names), "нет префикса у части файлов!"

        tracked = set(subprocess.run(
            ["git", "ls-files"], cwd="/home/z/my-project", capture_output=True,
            text=True, check=True).stdout.split())

        missing = tracked - stripped
        extra = stripped - tracked
        assert not missing, f"в зипе ОТСУТСТВУЮТ трекаемые файлы: {sorted(missing)}"
        assert not extra, f"в зипе ЛИШНИЕ файлы: {sorted(extra)}"

        junk_hit = [n for n in names if any(j in n for j in JUNK)]
        assert not junk_hit, f"в зипе мусор/секреты: {junk_hit}"

        dirs = sorted({n.split("/")[1] if n.count("/") >= 2 else "(корень)"
                       for n in names})
        print(f"OK: целостность, {len(names)} файлов == git ls-files ({len(tracked)}), "
              f"мусора/секретов нет")
        print("верхний уровень:", ", ".join(dirs))
        total = sum(i.file_size for i in z.infolist())
        print(f"распакованный объём: {total / 1024 / 1024:.1f} MB")
    return 0

if __name__ == "__main__":
    sys.exit(main())
