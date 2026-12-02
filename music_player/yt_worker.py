"""
yt_worker — ОТДЕЛЬНЫЙ ПРОЦЕСС для всей работы с yt-dlp.

Зачем: импорт yt_dlp добавляет ~70 MB ОЗУ НАВСЕГДА. На low-end ПК (2-4 GB),
где плеер играет параллельно с игрой, это слишком дорого. Главный процесс
плеера больше никогда не импортирует yt_dlp — вместо этого он запускает
этот скрипт как subprocess: python yt_worker.py <cmd>, параметры через stdin.
Процесс живёт только пока идёт поиск/скачивание, потом ОЗУ возвращается ОС.

Протокол (stdout, построчно):
  @@PROG@downloaded|total   — прогресс скачивания
  @@RESULT@{json}           — финальный результат, последняя строка

Модуль можно импортировать и напрямую (fallback, если subprocess недоступен):
yt_dlp импортируется лениво ВНУТРИ функций, поэтому import yt_worker безопасен
и для главного процесса.

Команды:
  search   {"query": str, "limit": int}                        -> {"status":"ok","tracks":[...]}
  download {"url", "base_path", "opts": {...yt-dlp opts...}}   -> {"status":"ok","path":...}
                                                                | {"status":"age_restricted"}
                                                                | {"status":"error","err":...}
"""
import os
import sys
import json
import time

PROGRESS_THROTTLE = 0.5  # сек — не заливаем канал/статус-бар событиями


def _out(obj):
    print("@@RESULT@" + json.dumps(obj, ensure_ascii=False), flush=True)


def _emit_prog(done, total):
    print(f"@@PROG@{int(done or 0)}|{int(total or 0)}", flush=True)


def prepare_ffmpeg():
    """Делает встроенный ffmpeg (imageio-ffmpeg) видимым для yt-dlp."""
    try:
        from imageio_ffmpeg import get_ffmpeg_exe
        exe = get_ffmpeg_exe()
        d = os.path.dirname(exe)
        if d not in os.environ.get("PATH", ""):
            os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")
        return exe
    except Exception:
        return None


def make_hook(emit=None):
    """progress_hook с троттлингом 0.5с — канал/статус-бар не заливается."""
    emit = emit or _emit_prog
    last = {"t": 0.0}

    def hook(d):
        if d.get("status") == "downloading":
            now = time.time()
            if now - last["t"] < PROGRESS_THROTTLE:
                return
            last["t"] = now
            done = d.get("downloaded_bytes") or 0
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            try:
                emit(done, total)
            except TypeError:
                # старый 1-арговый колбэк
                try:
                    emit(done)
                except Exception:
                    pass
            except Exception:
                pass
        elif d.get("status") == "finished":
            try:
                emit(d.get("total_bytes") or d.get("downloaded_bytes") or 0, 0)
            except Exception:
                pass

    return hook


# ============================================================
# ПОИСК (flat — лёгкий, без расшифровки форматов)
# ============================================================
def cmd_search(params, emit=None):
    import yt_dlp

    limit = int(params.get("limit") or 15)
    query = str(params.get("query") or "")
    opts = {
        "nocheckcertificate": True,
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "noprogress": True,
        "socket_timeout": 20,
        "retries": 2,
        "extract_flat": True,
        "playlistend": limit,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(f"ytsearch{limit}:{query}", download=False)

    entries = info.get("entries", []) if info else []
    tracks = []
    for entry in entries:
        if not entry:
            continue
        duration = entry.get("duration", 0) or 0
        thumbs = entry.get("thumbnails") or []
        tracks.append({
            "id": entry.get("id", "unknown"),
            "title": entry.get("title", "Unknown"),
            "artist": entry.get("uploader") or entry.get("channel") or "YouTube",
            "url": entry.get("url") or f"https://www.youtube.com/watch?v={entry.get('id')}",
            "duration": duration * 1000 if duration else 0,
            "duration_str": _fmt(duration),
            "artwork_url": thumbs[-1].get("url", "") if thumbs else "",
            "source": "youtube",
        })
    return {"status": "ok", "tracks": tracks}


# ============================================================
# СКАЧИВАНИЕ (одна попытка; цепочка клиентов — в главном процессе)
# ============================================================
def _finalize_download(info, base_path):
    """Путь к готовому файлу: yt-dlp сам конвертирует в mp3 (FFmpegExtractAudio)."""
    if info and "requested_downloads" in info:
        for dl in info.get("requested_downloads", []):
            fp = dl.get("filepath", "")
            if fp and os.path.exists(fp):
                return fp
    for ext in ["mp3", "webm", "m4a", "ogg", "opus"]:
        candidate = f"{base_path}.{ext}"
        if os.path.exists(candidate):
            return candidate
    return None


def cmd_download(params, emit=None):
    import yt_dlp
    from yt_dlp.utils import DownloadError
    try:
        from yt_dlp.utils import AgeRestrictedError
    except ImportError:  # старые версии yt-dlp
        AgeRestrictedError = None

    ffmpeg_exe = prepare_ffmpeg()
    opts = dict(params.get("opts") or {})
    if ffmpeg_exe and not opts.get("ffmpeg_location"):
        opts["ffmpeg_location"] = ffmpeg_exe
    # cookiesfrombrowser в JSON приходит списком — yt-dlp ждёт кортеж
    cfb = opts.get("cookiesfrombrowser")
    if isinstance(cfb, list):
        opts["cookiesfrombrowser"] = tuple(cfb)
    opts.setdefault("progress_hooks", []).append(make_hook(emit))

    url = params["url"]
    base_path = params["base_path"]

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
    except Exception as e:
        err_str = str(e)
        is_age = (AgeRestrictedError is not None and isinstance(e, AgeRestrictedError)) or \
                 any(x in err_str.lower() for x in
                     ("age-restricted", "age restricted", "confirm your age",
                      "sign in to confirm your age", "inappropriate"))
        if is_age:
            return {"status": "age_restricted"}
        return {"status": "error", "err": err_str[:300]}

    saved = _finalize_download(info, base_path)
    if not saved or not os.path.exists(saved):
        return {"status": "error", "err": "файл не появился на диске"}

    size = os.path.getsize(saved)
    if size < 100 * 1024:
        try:
            os.remove(saved)
        except Exception:
            pass
        return {"status": "error", "err": f"файл слишком мал ({size} байт)"}

    return {"status": "ok", "path": saved, "size": size}


# ============================================================
# ВХОД
# ============================================================
def run_params(params, emit=None):
    """Точка входа для обоих режимов (subprocess и in-process fallback)."""
    cmd = params.get("cmd")
    if cmd == "search":
        return cmd_search(params, emit)
    if cmd == "download":
        return cmd_download(params, emit)
    return {"status": "error", "err": f"неизвестная команда: {cmd}"}


def _fmt(sec):
    s = int(sec or 0)
    return f"{s // 60}:{s % 60:02d}"


if __name__ == "__main__":
    cmd_name = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        raw = sys.stdin.read()
        params = json.loads(raw) if raw else {}
        params["cmd"] = cmd_name
        _out(run_params(params))
    except Exception as e:
        _out({"status": "error", "err": str(e)[:300]})
        sys.exit(1)
