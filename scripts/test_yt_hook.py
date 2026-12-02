"""Оффлайн-проверка progress_hook из youtube_api: троттлинг и колбэки."""
import sys
import time

sys.path.insert(0, "/home/z/my-project/music_player")

from youtube_api import YouTubeAPI

PASS, FAIL = [], []

def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS " if cond else "FAIL ") + name + (f" | {extra}" if extra and not cond else ""))

yt = YouTubeAPI()
calls = []
hook = yt._make_hook(lambda done, total=0: calls.append((done, total)))

# 5 быстрых downloading-событий подряд: троттлинг 0.5с должен пропустить 1
t0 = time.time()
for i in range(5):
    hook({"status": "downloading", "downloaded_bytes": 1000 * (i + 1), "total_bytes": 10000})
elapsed = time.time() - t0
check("hook: троттлинг давит частые события", len(calls) == 1, f"calls={calls} elapsed={elapsed:.2f}")

# событие с total попадает в колбэк вторым аргументом
time.sleep(0.55)
hook({"status": "downloading", "downloaded_bytes": 5000, "total_bytes": 10000})
check("hook: (done, total) передаются", calls[-1] == (5000, 10000), f"last={calls[-1]}")

# finished — финальный размер
hook({"status": "finished", "total_bytes": 10000})
check("hook: finished даёт финальный размер", calls[-1] == (10000, 0), f"last={calls[-1]}")

# без колбэка вообще — не падает
hook2 = yt._make_hook(None)
hook2({"status": "downloading", "downloaded_bytes": 1})
check("hook: None-колбэк не падает", True)

# старый 1-арговый колбэк тоже поддержан (TypeError-fallback)
one_arg = []
hook3 = yt._make_hook(lambda d: one_arg.append(d))
hook3({"status": "downloading", "downloaded_bytes": 42, "total_bytes": 100})
time.sleep(0.55)
hook3({"status": "downloading", "downloaded_bytes": 43, "total_bytes": 100})
check("hook: 1-арговый колбэк работает через fallback", one_arg == [42, 43], f"got {one_arg}")

print(f"\nИТОГ: PASS={len(PASS)} FAIL={len(FAIL)}")
sys.exit(1 if FAIL else 0)
