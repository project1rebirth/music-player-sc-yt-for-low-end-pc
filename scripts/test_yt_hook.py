"""Оффлайн-проверка YouTube-воркера v1.3.12:
прогресс-хук (троттлинг), протокол subprocess (@@PROG@/@@RESULT@),
отмена через kill, таймаут, fallback и чистка .part после отмены."""
import os
import sys
import json
import time
import tempfile

sys.path.insert(0, "/home/z/my-project/music_player")
os.chdir("/home/z/my-project/music_player")

PASS, FAIL = [], []

def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS " if cond else "FAIL ") + name + (f" | {extra}" if extra and not cond else ""))

# ============================================================
# 1. Прогресс-хук воркера (тот же контракт, что был в плеере)
# ============================================================
from yt_worker import make_hook, run_params

calls = []
hook = make_hook(lambda done, total=0: calls.append((done, total)))

for i in range(5):  # 5 быстрых событий подряд — троттлинг пропускает 1
    hook({"status": "downloading", "downloaded_bytes": 1000 * (i + 1), "total_bytes": 10000})
check("hook: троттлинг давит частые события", len(calls) == 1, f"calls={calls}")

time.sleep(0.55)
hook({"status": "downloading", "downloaded_bytes": 5000, "total_bytes": 10000})
check("hook: (done, total) передаются", calls[-1] == (5000, 10000), f"last={calls[-1]}")

hook({"status": "finished", "total_bytes": 10000})
check("hook: finished даёт финальный размер", calls[-1] == (10000, 0), f"last={calls[-1]}")

hook2 = make_hook(None)
hook2({"status": "downloading", "downloaded_bytes": 1})
check("hook: None-эмит не падает", True)

one_arg = []
hook3 = make_hook(lambda d: one_arg.append(d))  # 1-арговый колбэк — тоже поддержан
hook3({"status": "downloading", "downloaded_bytes": 42, "total_bytes": 100})
time.sleep(0.55)
hook3({"status": "downloading", "downloaded_bytes": 43, "total_bytes": 100})
check("hook: 1-арговый колбэк работает", one_arg == [42, 43], f"got {one_arg}")

# Нормальный путь (subprocess жив) вообще не тянет yt_dlp в главный процесс
sys.path.insert(0, "/home/z/my-project/music_player")
assert "yt_dlp" not in sys.modules, "yt_dlp уже загружен — тест некорректен"
from youtube_api import YouTubeAPI as _YTCheck
_YTCheck()  # конструктор + импорт модуля
check("основной путь: import youtube_api/YouTubeAPI без yt_dlp", "yt_dlp" not in sys.modules)

# ============================================================
# 2. run_params: неизвестная команда -> ошибка, не падение
# ============================================================
res = run_params({"cmd": "nope"})
check("run_params: неизвестная команда -> status=error", res.get("status") == "error", str(res))

# ============================================================
# 3. Протокол subprocess: фейковый воркер (прогресс + результат)
# ============================================================
import youtube_api as YT

tmp = tempfile.mkdtemp()
stub = os.path.join(tmp, "stub_worker.py")
with open(stub, "w", encoding="utf-8") as f:
    f.write(
        "import sys, json, time\n"
        "params = json.loads(sys.stdin.read())\n"
        "for i in range(3):\n"
        "    print(f'@@PROG@{1000*(i+1)}|10000', flush=True); time.sleep(0.05)\n"
        "print('@@RESULT@' + json.dumps({'status': 'ok', 'path': '/tmp/x.mp3'}), flush=True)\n"
    )
YT.WORKER_SCRIPT = stub
yt = YT.YouTubeAPI()

prog_seen = []
result, cancelled = yt._run_worker(
    {"cmd": "search", "query": "x", "limit": 1},
    progress_callback=lambda d, t: prog_seen.append((d, t)),
)
check("worker: результат доходит по протоколу", result == {"status": "ok", "path": "/tmp/x.mp3"}, str(result))
check("worker: прогресс читается из stdout", prog_seen == [(1000, 10000), (2000, 10000), (3000, 10000)], str(prog_seen))
check("worker: не отменён", cancelled is False)

# Отмена: воркер молчит долго, cancel_check сработает
long_stub = os.path.join(tmp, "stub_slow.py")
with open(long_stub, "w", encoding="utf-8") as f:
    f.write(
        "import sys, json, time\n"
        "json.loads(sys.stdin.read())\n"
        "time.sleep(30)\n"
        "print('@@RESULT@{\"status\": \"ok\"}', flush=True)\n"
    )
YT.WORKER_SCRIPT = long_stub
t0 = time.time()
result, cancelled = yt._run_worker({"cmd": "search"}, cancel_check=lambda: True)
dt = time.time() - t0
check("worker: отмена -> (None, True)", result is None and cancelled is True, f"res={result} c={cancelled}")
check("worker: отмена происходит быстро (<3с)", dt < 3, f"{dt:.2f}s")

# Таймаут
t0 = time.time()
result, cancelled = yt._run_worker({"cmd": "search"}, timeout=1)
dt = time.time() - t0
check("worker: таймаут возвращает None без cancel", result is None and cancelled is False, f"res={result} c={cancelled}")
check("worker: таймаут срабатывает (~1с)", 0.8 < dt < 5, f"{dt:.2f}s")

YT.WORKER_SCRIPT = os.path.join("/home/z/my-project/music_player", "yt_worker.py")

# ============================================================
# 4. Fallback без subprocess: yt_worker импортируется в процесс,
#    но yt_dlp при этом НЕ импортируется (ленивый импорт)
# ============================================================
yt2 = YT.YouTubeAPI()
yt2._spawn_worker = lambda params: None  # subprocess «сломался»
res = yt2.search("test", limit=1)  # упадёт в _run_inprocess (нет сети/ключа — вернёт [])
check("fallback: search без subprocess не падает", isinstance(res, list), str(res))
try:
    import yt_worker  # модуль загружается и без yt_dlp
    check("fallback: yt_worker импортируется как модуль", True)
except Exception as e:
    check("fallback: yt_worker импортируется как модуль", False, str(e))

# ============================================================
# 5. download_track: цепочка статусов без сети (моки _run_worker)
# ============================================================
yt3 = YT.YouTubeAPI()

# AGE_RESTRICTED при выключенном 18+
yt3._run_worker = lambda params, **kw: ({"status": "age_restricted"}, False)
r = yt3.download_track("https://youtu.be/x", os.path.join(tmp, "a.mp3"), allow_explicit=False)
check("download: AGE_RESTRICTED без allow_explicit", r == "AGE_RESTRICTED", str(r))

# 18+ включён: все клиенты не прошли -> AGE_FAILED
seq = {"n": 0}
def age_worker(params, **kw):
    seq["n"] += 1
    return {"status": "age_restricted"}, False
yt3._run_worker = age_worker
r = yt3.download_track("https://youtu.be/x", os.path.join(tmp, "a.mp3"), allow_explicit=True)
check("download: 18+ включён, все клиенты мимо -> AGE_FAILED", r == "AGE_FAILED", str(r))
n_attempts = seq["n"]
# default + 3 age-клиента + bot-ретраи без дублей (ios, tv) = 6
check("download: цепочка клиентов (default + 3 age + ios/tv без дублей)", n_attempts == 6, f"n={n_attempts}")

# bot-ошибка -> ретрай следующим клиентом -> успех
# Файл-заглушка >= 100 KB (плеер отбраковывает мелкие как битые)
big_stub = os.path.join(tmp, "big_ok.mp3")
with open(big_stub, "wb") as f:
    f.write(b"ID3\x04" + b"\x00" * (200 * 1024))

log_stub = {"calls": []}
def mixed_worker(params, **kw):
    log_stub["calls"].append(params["opts"].get("extractor_args", {}).get("youtube", {}).get("player_client"))
    if len(log_stub["calls"]) == 1:
        return {"status": "error", "err": "Sign in to confirm you're not a bot"}, False
    return {"status": "ok", "path": big_stub, "size": 200 * 1024}, False
yt4 = YT.YouTubeAPI()
yt4._run_worker = mixed_worker
r = yt4.download_track("https://youtu.be/x", os.path.join(tmp, "b.mp3"))
check("download: bot-ошибка -> ретрай другим клиентом -> файл", r == big_stub, str(r))
check("download: ретрай ушёл к клиенту 'ios'", log_stub["calls"][1] == ["ios"], str(log_stub["calls"]))

# обычная ошибка -> None сразу
yt5 = YT.YouTubeAPI()
yt5._run_worker = lambda params, **kw: ({"status": "error", "err": "HTTP Error 403"}, False)
r = yt5.download_track("https://youtu.be/x", os.path.join(tmp, "c.mp3"))
check("download: обычная ошибка -> None (без зацикливания)", r is None, str(r))

# CANCELLED
yt6 = YT.YouTubeAPI()
yt6._run_worker = lambda params, **kw: (None, True)
r = yt6.download_track("https://youtu.be/x", os.path.join(tmp, "d.mp3"))
check("download: отмена -> CANCELLED", r == "cancelled", str(r))

# ============================================================
# 6. Чистка .part после отмены
# ============================================================
part = os.path.join(tmp, "d.webm.part")
ytdl = os.path.join(tmp, "d.ytdl")
open(part, "wb").write(b"\x00" * 100)
open(ytdl, "wb").write(b"\x00" * 10)
YT.YouTubeAPI._clean_partials(os.path.join(tmp, "d"))
check("partials: .part удалён", not os.path.exists(part))
check("partials: .ytdl удалён", not os.path.exists(ytdl))

print(f"\nИТОГ: PASS={len(PASS)} FAIL={len(FAIL)}")
sys.exit(1 if FAIL else 0)
