#!/usr/bin/env python3
"""Запуск плеера из распакованного релизного зипа: 'Launch v1.3.23' в stdout,
0 Traceback в stderr, процесс жив до terminate."""
import os
import shutil
import subprocess
import sys
import time
import zipfile


def main() -> int:
    zip_path = sys.argv[1]
    work = "/tmp/rel_launch_check"
    shutil.rmtree(work, ignore_errors=True)
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(work)
    env = {**os.environ,
           "MP_SETUP": "0",
           "DISPLAY": os.environ.get("DISPLAY", ":99"),
           "SDL_AUDIODRIVER": "dummy"}
    p = subprocess.Popen([sys.executable, "main.py"], cwd=work, env=env,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    time.sleep(9)
    alive = p.poll() is None
    p.terminate()
    try:
        out, err = p.communicate(timeout=6)
    except subprocess.TimeoutExpired:
        p.kill()
        out, err = p.communicate()
    out_s = out.decode("utf-8", "replace")
    err_s = err.decode("utf-8", "replace")
    # логгер плеера пишет в stderr (StreamHandler) — Launch ищем там
    assert alive, "процесс умер до terminate"
    assert "Launch v1.3.23" in (out_s + err_s), \
        f"нет Launch v1.3.23: {(out_s + err_s)[-400:]}"
    assert "Traceback" not in err_s, f"Traceback в stderr: {err_s[-800:]}"
    print("OK: запуск из распаковки — Launch v1.3.23, 0 Traceback")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
