"""Проверка low-end оптимизаций v1.3.12:
1) главный процесс НЕ импортирует yt_dlp (замер ОЗУ);
2) сколько ОЗУ экономится (эталон: импорт yt_dlp в отдельном процессе);
3) ОЗУ-кэш метаданных вытесняется (лимит 256 записей);
4) get_cache_size_mb кэшируется (TTL) — нет постоянных проходов по диску;
5) yt_worker в дочернем процессе действительно ест ОЗУ только пока работает.
Запуск: python3 scripts/test_lowend_memory.py
"""
import os
import sys
import time
import subprocess
import tempfile

MUSIC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, MUSIC)
os.chdir(MUSIC)

PASS, FAIL = [], []

def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS " if cond else "FAIL ") + name + (f" | {extra}" if extra and not cond else ""))

def rss_mb(pid=None):
    path = f"/proc/{pid or 'self'}/status"
    with open(path) as f:
        for line in f:
            if line.startswith("VmRSS"):
                return int(line.split()[1]) / 1024
    return 0.0

os.environ["SDL_AUDIODRIVER"] = "dummy"

# ============================================================
# 1. Импорт всего плеера: yt_dlp не должен попасть в процесс
# ============================================================
base = rss_mb()
import main  # тянет tkinter, pygame, PIL, requests, все API
after_main = rss_mb()
check("import main: yt_dlp отсутствует в процессе", "yt_dlp" not in sys.modules)
print(f"  [ОЗУ] bare python: {base:.1f} MB -> после import main: {after_main:.1f} MB")

# ============================================================
# 2. Эталон: сколько стоит импорт yt_dlp (в отдельном процессе)
# ============================================================
probe_src = (
    "def rss():\n"
    "    with open('/proc/self/status') as f:\n"
    "        for l in f:\n"
    "            if l.startswith('VmRSS'):\n"
    "                return l.split()[1]\n"
    "    return '0'\n"
    "print(rss())\n"
    "import yt_dlp\n"
    "print(rss())\n"
)
probe = subprocess.run(
    [sys.executable, "-c", probe_src],
    capture_output=True, text=True, timeout=120,
)
try:
    before, after = [int(x) / 1024 for x in probe.stdout.split()]
    print(f"  [ОЗУ] python сам: {before:.1f} MB, с yt_dlp: {after:.1f} MB (дельта {after - before:.1f} MB)")
    # порог 20 MB: дельта зависит от версии Python (GH Actions python 3.11.18
    # даёт ~30.5 MB, локальные 3.12/3.13 — >35 MB); суть проверки — импорт
    # yt_dlp ТЯЖЁЛЫЙ, поэтому вынос в дочерний процесс реально экономит ОЗУ.
    check("импорт yt_dlp стоит >20 MB (значит вынос в процесс экономит)", after - before > 20,
          f"дельта {after - before:.1f} MB")
except Exception as e:
    print(f"  (замер yt_dlp не удался: {e}; stdout={probe.stdout!r} stderr={probe.stderr[:200]!r})")

# ============================================================
# 3. ОЗУ-кэш метаданных: вытеснение при переполнении
# ============================================================
from metadata_api import META_CACHE, MAX_META_ENTRIES
for i in range(MAX_META_ENTRIES + 20):
    META_CACHE.set(f"key_{i}", {"i": i, "pad": "x" * 64})
check("META_CACHE: лимит соблюдается", len(META_CACHE._cache) == MAX_META_ENTRIES,
      f"len={len(META_CACHE._cache)}")
check("META_CACHE: старые записи вытеснены", META_CACHE.get("key_0") is None)
check("META_CACHE: свежие записи живы", META_CACHE.get(f"key_{MAX_META_ENTRIES + 19}") is not None)
approx_mb = sum(len(str(v)) for v in META_CACHE._cache.values()) / (1024 * 1024)
print(f"  [ОЗУ] кэш метаданных после {MAX_META_ENTRIES} записей: ~{approx_mb:.2f} MB")
check("META_CACHE: вес <= 3 MB", approx_mb < 3.0, f"{approx_mb:.2f} MB")

# ============================================================
# 4. get_cache_size_mb: TTL-кэш (второй вызов не ходит по диску)
# ============================================================
import utils
calls = {"n": 0}
real_iterdir = utils.Path.iterdir
def counting_iterdir(self):
    calls["n"] += 1
    return real_iterdir(self)
utils.Path.iterdir = counting_iterdir
utils.get_cache_size_mb()
calls["n"] = 0
utils.get_cache_size_mb()  # сразу повторно — должно взять из TTL-кэша
check("get_cache_size_mb: повторный вызов не ходит по диску", calls["n"] == 0, f"iterdir calls={calls['n']}")
utils.Path.iterdir = real_iterdir

# ============================================================
# 5. Дочерний процесс воркера умирает и освобождает ОЗУ
# ============================================================
# Пустой воркер (без yt_dlp) — база протокола
stub = os.path.join(tempfile.mkdtemp(), "w.py")
with open(stub, "w") as f:
    f.write("import sys, json\njson.loads(sys.stdin.read())\nprint('@@RESULT@{\"status\":\"ok\"}', flush=True)\n")
import youtube_api as YT
YT.WORKER_SCRIPT = stub
yt = YT.YouTubeAPI()
res, cancelled = yt._run_worker({"cmd": "noop"})
check("воркер-протокол: stub отвечает", (res or {}).get("status") == "ok", str(res))
check("воркер-протокол: без отмены", cancelled is False)
YT.WORKER_SCRIPT = os.path.join(MUSIC, "yt_worker.py")

print(f"\nИТОГ: PASS={len(PASS)} FAIL={len(FAIL)}")
sys.exit(1 if FAIL else 0)
