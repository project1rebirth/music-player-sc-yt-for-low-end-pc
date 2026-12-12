#!/usr/bin/env python3
"""Публикация на GitHub: main + теги v1.3.28/v1.3.29/v1.3.30/v1.3.31
+ экспериментальная ветка experiment/c-port (C-прототип плеера).
Тег-пуш запускает Portable EXE (release_exe.yml) → релизы с LRed_v*_win64_portable.zip.
Токен читается из /tmp/.ghtoken (в репо и в логи не попадает); хелпер /tmp/.ghcred.sh
пересоздаётся на лету, если его нет.

Запуск:  python3 scripts/push_1330.py
Токен:   echo <GITHUB_TOKEN> > /tmp/.ghtoken  (перед запуском)"""
import subprocess
import sys
from pathlib import Path

REPO_DIR = "/home/z/my-project"
TOKEN = Path("/tmp/.ghtoken")
CRED = Path("/tmp/.ghcred.sh")
TAGS = ["v1.3.28", "v1.3.29", "v1.3.30", "v1.3.31"]


def ensure_cred_helper() -> bool:
    if not TOKEN.exists() or not TOKEN.read_text().strip():
        print("НЕТ ТОКЕНА: создайте /tmp/.ghtoken — echo <GITHUB_TOKEN> > /tmp/.ghtoken")
        return False
    if not CRED.exists():
        CRED.write_text(
            "#!/bin/sh\nprintf 'username=x-access-token\\npassword='\n"
            f"cat {TOKEN}\nprintf '\\n'\n"
        )
        CRED.chmod(0o700)
    return True


def run(args) -> int:
    r = subprocess.run(["git", "-c", f"credential.helper={CRED}"] + args,
                       cwd=REPO_DIR, capture_output=True, text=True)
    tail = (r.stdout + r.stderr).strip()
    print(" ".join(args[:3]), "->", "OK" if r.returncode == 0 else f"FAILED rc={r.returncode}")
    if tail:
        for line in tail.splitlines()[-8:]:
            print("   ", line)
    return r.returncode


def main() -> int:
    if not ensure_cred_helper():
        return 2
    rc = run(["push", "origin", "main"])
    if rc != 0:
        return rc
    # Теги по одному: GitHub не создаёт событие push при пуше >3 тегов одной
    # командой (задокументированное ограничение) — workflow на тегах не
    # стартует вовсе. Случай v1.3.28-31: 4 тега за раз, сборок ноль.
    for tag in TAGS:
        rc = run(["push", "origin", tag])
        if rc != 0:
            return rc
    return run(["push", "origin", "experiment/c-port"])


if __name__ == "__main__":
    sys.exit(main())
