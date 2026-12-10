"""Оффлайн-проверка YouTube-воркера v1.3.12:
прогресс-хук (троттлинг), протокол subprocess (@@PROG@/@@RESULT@),
отмена через kill, таймаут, fallback и чистка .part после отмены."""
import os
import sys
import json
import time
import tempfile
import subprocess

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player"))
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player"))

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
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player"))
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

YT.WORKER_SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player", "yt_worker.py")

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

# ============================================================
# 7. v1.3.22: кодировка воркера — главный виновник «поиск даёт 0 треков».
#    Родитель обязан запускать потомка с PYTHONIOENCODING=utf-8: без этого
#    на русской Windows пайп читался в cp1251 и кириллица превращалась
#    в абракадабру. Стаб-воркер возвращает полученный запрос как есть —
#    расхождение видит тест без сети.
# ============================================================
import yt_worker as YW

env = YT.worker_env()
check("env: PYTHONIOENCODING=utf-8 задан", env.get(YT.WORKER_ENV_KEY) == "utf-8", str(env.get("PYTHONIOENCODING")))
check("env: PYTHONUTF8=1 задан", env.get("PYTHONUTF8") == "1", str(env.get("PYTHONUTF8")))
check("env: прочие переменные сохранены", env.get("PATH") == os.environ.get("PATH"), "PATH потерян")

CYR = "а цену конц"          # реальный запрос из баг-репорта
GLYPH = "Beyoncé"            # é — тот самый '\xe9' из 'charmap' codec can't encode

echo_stub = os.path.join(tmp, "stub_echo.py")
with open(echo_stub, "w", encoding="utf-8") as f:
    f.write(
        "import sys, json\n"
        "raw = sys.stdin.read()\n"
        "params = json.loads(raw) if raw else {}\n"
        "print('@@RESULT@' + json.dumps({'status':'ok','q':params.get('query','')}, ensure_ascii=True), flush=True)\n"
    )

# Проверяем РЕАЛЬНЫЙ _spawn_worker: подменяем Popen, чтобы поймать env
captured = {}
_orig_popen = YT.subprocess.Popen
def _popen_spy(cmd, **kwargs):
    captured["env"] = kwargs.get("env")
    return _orig_popen(cmd, **kwargs)
YT.subprocess.Popen = _popen_spy
YT.WORKER_SCRIPT = echo_stub
yt7 = YT.YouTubeAPI()
res, _ = yt7._run_worker({"cmd": "search", "query": CYR + " " + GLYPH})
YT.subprocess.Popen = _orig_popen
check("spawn: в потомка передан env с utf-8", captured["env"].get("PYTHONIOENCODING") == "utf-8",
      str(captured["env"].get("PYTHONIOENCODING") if captured["env"] else None))
check("env: кириллица+é переживают пайп туда-обратно",
      res == {"status": "ok", "q": CYR + " " + GLYPH}, str(res))
# Контрольная демонстрация: БЕЗ env-фикса запрос ломается ровно как в баге
broken = dict(os.environ)
broken["PYTHONIOENCODING"] = "cp1251"    # что отдавала русская Windows на пайпах
broken["PYTHONUTF8"] = "0"
bad = _orig_popen([sys.executable, echo_stub, "search"], stdin=subprocess.PIPE,
                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                  text=True, encoding="utf-8", env=broken)
bad_out, _ = bad.communicate(json.dumps({"cmd": "search", "query": CYR}, ensure_ascii=False), timeout=20)
bad_q = ""
for line in bad_out.splitlines():
    if line.startswith("@@RESULT@"):
        try:
            bad_q = json.loads(line[9:]).get("q", "")
        except Exception:
            pass
check("демонстрация: без фикса cp1251-потомок получает абракадабру",
      bad_q != CYR and bad_q.startswith("Р°"),  # mojibake 'а' -> 'Р°' в cp1251
      repr(bad_q[:12]))
YT.WORKER_SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player", "yt_worker.py")

# _out: ensure_ascii — строка результата всегда чистый ASCII ('charmap' не стреляет)
import io as _io
buf = _io.StringIO()
_orig_stdout = sys.stdout
sys.stdout = buf
YW._out({"title": CYR + " " + GLYPH})
sys.stdout = _orig_stdout
out_line = buf.getvalue().strip()
check("_out: строка @@RESULT@ — чистый ASCII", out_line.isascii(), out_line[:60])
parsed = json.loads(out_line[len("@@RESULT@"):])
check("_out: строка восстанавливается без потерь", parsed.get("title") == CYR + " " + GLYPH,
      str(parsed.get("title"))[:40])

# ============================================================
# 8. v1.3.22: поиск — фолбэк на страницу YouTube Music, channel_id в треках,
#    версия yt-dlp в ответе. Всё на стабе yt_dlp (сеть не нужна).
# ============================================================
class _StubYoutubeDL:
    """Стаб YoutubeDL: сценарий по последовательности extract_info."""
    def __init__(self, script):
        self.script = script
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def extract_info(self, url, download=False):
        self.calls.append(url)
        return self.script(url)

def _install_stub_ytdlp(script):
    class _Version:
        __version__ = "2026.12.06"
    stub = type("M", (), {})
    stub.YoutubeDL = lambda opts: _StubYoutubeDL(script)
    stub.version = _Version
    sys.modules["yt_dlp"] = stub

def _entries(*titles):
    return {"entries": [{"id": f"vid{i:08d}",  # 11 символов — как у настоящих YouTube-id
                         "title": t, "uploader": f"Chan {i}",
                         "channel_id": f"UC000000000{i}", "duration": 60 + i,
                         "url": f"https://www.youtube.com/watch?v=vid{i:08d}",
                         "thumbnails": []} for i, t in enumerate(titles)]}

# web-выдача пустая (тот самый симптом «найдено 0 треков») -> фолбэк на YT Music
_install_stub_ytdlp(lambda url: {"entries": []} if url.startswith("ytsearch")
                    else _entries("Y.O.U.", "You Make Me"))
res = YW.run_params({"cmd": "search", "query": "raphael lake", "limit": 5})
check("search: пустая web-выдача -> фолбэк на YT Music", res.get("backend") == "music", str(res.get("backend")))
check("search: фолбэк вернул треки", len(res.get("tracks", [])) == 2, str(len(res.get("tracks", []))))
check("search: у трека есть artist_id (channel_id)",
      res["tracks"][0].get("artist_id") == "UC0000000000", str(res["tracks"][0].get("artist_id")))
check("search: версия yt-dlp в ответе", res.get("ytdlp_version") == "2026.12.06", str(res.get("ytdlp_version")))

# web-выдача падает исключением (старый yt-dlp) -> тоже фолбэк
def _boom(url):
    if url.startswith("ytsearch"):
        raise RuntimeError("unable to extract page (old yt-dlp)")
    return _entries("Цена вопроса")
_install_stub_ytdlp(_boom)
res = YW.run_params({"cmd": "search", "query": "любой", "limit": 3})
check("search: исключение web-выдачи -> фолбэк YT Music", res.get("backend") == "music", str(res.get("backend")))
check("search: web_err сохранён для лога", "unable to extract" in res.get("web_err", ""), str(res.get("web_err")))

# web-выдача работает -> фолбэк НЕ дёргается
_install_stub_ytdlp(lambda url: _entries("A", "B", "C") if url.startswith("ytsearch") else {"entries": []})
res = YW.run_params({"cmd": "search", "query": "x", "limit": 3})
check("search: web-выдача ок -> backend=web, один запрос", res.get("backend") == "web", str(res.get("backend")))

# YT Music выдаёт каналы/плейлисты вперемешку (UC/PL без названия) — фильтруются
def _music_mix(url):
    return {"entries": [
        {"id": "UCWv2v809Iu6", "title": None},                # канал — долой
        {"id": "PLX123456789", "title": "Плейлист"},          # плейлист — долой
        {"id": "wIBaNoUsQrE", "title": "Y.O.U.", "duration": 223},
        {"id": "short", "title": "мусор"},                    # не 11 символов — долой
    ]}
_install_stub_ytdlp(lambda url: {"entries": []} if url.startswith("ytsearch") else _music_mix(url))
res = YW.run_params({"cmd": "search", "query": "q", "limit": 5})
check("search: YT Music мусор отфильтрован (остался 1 трек)", len(res.get("tracks", [])) == 1,
      str(len(res.get("tracks", []))))
check("search: у фолбэк-трека подставлен url", res["tracks"][0].get("url") == "https://www.youtube.com/watch?v=wIBaNoUsQrE",
      str(res["tracks"][0].get("url")))

# channel_id прокидывается и в обычную web-выдачу
_install_stub_ytdlp(lambda url: _entries("T1", "T2"))
res = YW.run_params({"cmd": "search", "query": "x", "limit": 2})
check("search: web-выдача несёт artist_id", all(t.get("artist_id") for t in res["tracks"]),
      str([t.get("artist_id") for t in res["tracks"]]))

# ============================================================
# 9. v1.3.22: cmd_channel — видео канала для профиля артиста (стаб сети)
# ============================================================
_install_stub_ytdlp(lambda url: {"entries": [
    {"id": "rFs0BgFToDw", "title": "In The Wild", "uploader": "Raphael Lake",
     "channel_id": "UCj3Qk532kdxmb6ISv1zTUFg", "duration": 171,
     "url": "https://www.youtube.com/watch?v=rFs0BgFToDw", "thumbnails": []},
    None,
]} if url == "https://www.youtube.com/channel/UCj3Qk532kdxmb6ISv1zTUFg/videos" else {"entries": []})
res = YW.run_params({"cmd": "channel", "channel_id": "UCj3Qk532kdxmb6ISv1zTUFg", "limit": 50})
check("channel: статус ok + 1 видео (None-записи отброшены)",
      res.get("status") == "ok" and len(res.get("tracks", [])) == 1, str(res)[:120])
check("channel: у видео длительность из flat-записи", res["tracks"][0]["duration"] == 171000,
      str(res["tracks"][0]["duration"]))
res = YW.run_params({"cmd": "channel", "channel_id": ""})
check("channel: пустой channel_id -> ошибка, не падение", res.get("status") == "error", str(res))

# ============================================================
# 10. v1.3.22: cmd_version — версия yt-dlp без импорта в главный процесс
# ============================================================
_install_stub_ytdlp(lambda url: None)
res = YW.run_params({"cmd": "version"})
check("version: статус ok + версия стаба", res.get("status") == "ok" and res.get("version") == "2026.12.06",
      str(res))

# ============================================================
# 11. v1.3.22: предупреждение об устаревшем yt-dlp (разовое) + парсер версий
# ============================================================
YT.YouTubeAPI._ytdlp_warned = False
YT.YouTubeAPI._warn_old_ytdlp("2024.10.22")   # должна пометить warned (лог — консоль)
check("old-ytdlp: старая версия помечает warned", YT.YouTubeAPI._ytdlp_warned is True)
YT.YouTubeAPI._warn_old_ytdlp("")             # пустая версия не роняет
check("old-ytdlp: пустая версия безопасна", True)
check("old-ytdlp: парсер '2025.05.09'", YT._version_tuple("2025.05.09") == (2025, 5, 9),
      str(YT._version_tuple("2025.05.09")))
check("old-ytdlp: парсер мусора -> ()", YT._version_tuple("dev") == (), str(YT._version_tuple("dev")))
check("old-ytdlp: порог MIN_YTDLP_VERSION корректен", YT.MIN_YTDLP_VERSION == (2025, 6, 1),
      str(YT.MIN_YTDLP_VERSION))

sys.modules.pop("yt_dlp", None)  # убираем стаб, чтобы не влиял на другие тесты

print(f"\nИТОГ: PASS={len(PASS)} FAIL={len(FAIL)}")
sys.exit(1 if FAIL else 0)
