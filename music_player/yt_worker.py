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
  search   {"query": str, "limit": int}                        -> {"status":"ok","tracks":[...],
                                                                  "backend": "web"|"music",
                                                                  "ytdlp_version": "..."}
  channel  {"channel_id": str, "limit": int}                   -> {"status":"ok","tracks":[...]}   (профиль артиста)
  playlist {"url": str, "limit": int}                          -> {"status":"ok","name": str,
                                                                  "tracks":[...]}   (импорт плейлистов, v1.3.28)
  download {"url", "base_path", "opts": {...yt-dlp opts...}}   -> {"status":"ok","path":...}
                                                                | {"status":"age_restricted"}
                                                                | {"status":"error","err":...}

Важно про кодировки: результат печатается с ensure_ascii=True — строка
@@RESULT@ всегда чистый ASCII и не падает ни в одной консоли Windows
('charmap' codec / cp1251 / cp866). Запуск родителя задаёт PYTHONIOENCODING=utf-8
(for youtube_api._worker_env), иначе stdin/stdout воркера декодируются
в локальной кодировке — кириллические запросы превращались в абракадабру.
"""
import os
import sys
import json
import time

PROGRESS_THROTTLE = 0.5  # сек — не заливаем канал/статус-бар событиями


def _out(obj):
    # ensure_ascii=True: все не-ASCII символы уходят как \uXXXX — печать в
    # консоль/пайп не падает ('charmap' codec can't encode) ни на какой локали.
    print("@@RESULT@" + json.dumps(obj, ensure_ascii=True), flush=True)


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
#
# Цепочка бэкендов (v1.3.22): обычный ytsearch -> страница поиска
# YouTube Music (music.youtube.com). У старых версий yt-dlp и на
# бот-стенах web-выдача иногда приходит ПУСТОЙ (status ok, 0 треков) —
# тогда пробуем YT Music: другой эндпоинт, часто не забанен.
# ============================================================
def _entry_to_track(entry):
    """Flat-запись выдачи -> словарь трека плеера."""
    duration = entry.get("duration", 0) or 0
    thumbs = entry.get("thumbnails") or []
    return {
        "id": entry.get("id", "unknown"),
        "title": entry.get("title", "Unknown"),
        "artist": entry.get("uploader") or entry.get("channel") or "YouTube",
        # channel_id — для перехода на профиль артиста (v1.3.22)
        "artist_id": entry.get("channel_id") or "",
        "url": entry.get("url") or f"https://www.youtube.com/watch?v={entry.get('id')}",
        "duration": duration * 1000 if duration else 0,
        "duration_str": _fmt(duration),
        "artwork_url": thumbs[-1].get("url", "") if thumbs else "",
        "source": "youtube",
    }


def _ytdlp_version():
    try:
        import yt_dlp
        return getattr(yt_dlp.version, "__version__", "")
    except Exception:
        return ""


def _search_backend(ydl, limit, query):
    """Один бэкенд поиска -> список треков."""
    info = ydl.extract_info(f"ytsearch{limit}:{query}", download=False)
    entries = list((info or {}).get("entries") or [])
    return [_entry_to_track(e) for e in entries if e]


def _search_backend_music(ydl, limit, query):
    """Запасной бэкенд: страница поиска YouTube Music.
    В flat-выдаче бывают не только треки, но и плейлисты/каналы
    (id вида UC.../PL...) без названия — отфильтровываем их."""
    from urllib.parse import quote
    url = "https://music.youtube.com/search?q=" + quote(query)
    info = ydl.extract_info(url, download=False)
    entries = list((info or {}).get("entries") or [])
    tracks = []
    for e in entries:
        if not e or not e.get("title"):
            continue
        vid = str(e.get("id") or "")
        if len(vid) != 11 or vid.startswith(("UC", "PL", "RD")):
            continue  # канал/плейлист/радио, а не видео
        e.setdefault("url", f"https://www.youtube.com/watch?v={vid}")
        tracks.append(_entry_to_track(e))
    return tracks[:limit]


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
    backend = "web"
    tracks = []
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            tracks = _search_backend(ydl, limit, query)
    except Exception as e:
        tracks = []           # падение web-выдачи — пробуем YT Music
        last_web_err = str(e)
    else:
        last_web_err = ""

    if not tracks:
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                tracks = _search_backend_music(ydl, limit, query)
            backend = "music"
        except Exception:
            tracks = []

    result = {"status": "ok", "tracks": tracks, "backend": backend,
              "ytdlp_version": _ytdlp_version()}
    if last_web_err:
        result["web_err"] = last_web_err[:200]
    return result


# ============================================================
# ПРОФИЛЬ АРТИСТА (v1.3.22): видео канала flat-извлечением
# ============================================================
def cmd_channel(params, emit=None):
    import yt_dlp

    limit = int(params.get("limit") or 50)
    channel_id = str(params.get("channel_id") or "").strip()
    if not channel_id:
        return {"status": "error", "err": "пустой channel_id"}
    if channel_id.startswith("http"):
        url = channel_id.rstrip("/") + "/videos"
    else:
        url = f"https://www.youtube.com/channel/{channel_id}/videos"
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
        info = ydl.extract_info(url, download=False)

    entries = list((info or {}).get("entries") or [])
    tracks = [_entry_to_track(e) for e in entries if e]
    return {"status": "ok", "tracks": tracks,
            "ytdlp_version": _ytdlp_version()}


# ============================================================
# ПЛЕЙЛИСТ ПО ССЫЛКЕ (v1.3.28, импорт плейлистов):
# flat-извлечение без скачивания — названия/каналы/длительности
# ============================================================
def cmd_playlist(params, emit=None):
    import yt_dlp

    limit = int(params.get("limit") or 500)
    url = str(params.get("url") or "").strip()
    if not url:
        return {"status": "error", "err": "пустой url"}
    opts = {
        "nocheckcertificate": True,
        "quiet": True,
        "no_warnings": True,
        "noplaylist": False,          # ТУТ нужен плейлист целиком
        "noprogress": True,
        "socket_timeout": 20,
        "retries": 2,
        "extract_flat": True,
        "playlistend": limit,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)

    entries = list((info or {}).get("entries") or [])
    # возможна вложенность: entry -> "entries" (альбомы/каналы) — разворачиваем один уровень
    flat = []
    for e in entries:
        if e and isinstance(e.get("entries"), list):
            flat.extend(e2 for e2 in e["entries"] if e2)
        elif e:
            flat.append(e)
    tracks = [_entry_to_track(e) for e in flat[:limit] if e and e.get("title")]
    return {"status": "ok", "name": (info or {}).get("title") or "",
            "tracks": tracks, "ytdlp_version": _ytdlp_version()}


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
# ВЕРСИЯ yt-dlp (для ⚙ плеера, без импорта yt_dlp в главный процесс)
# ============================================================
def cmd_version(params, emit=None):
    return {"status": "ok", "version": _ytdlp_version()}


# ============================================================
# ВХОД
# ============================================================
def run_params(params, emit=None):
    """Точка входа для обоих режимов (subprocess и in-process fallback)."""
    cmd = params.get("cmd")
    if cmd == "search":
        return cmd_search(params, emit)
    if cmd == "channel":
        return cmd_channel(params, emit)
    if cmd == "playlist":
        return cmd_playlist(params, emit)
    if cmd == "version":
        return cmd_version(params, emit)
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
