"""
YouTube API — скачивание аудио в MP3 через встроенный ffmpeg (imageio-ffmpeg).
Без необходимости отдельной установки ffmpeg — всё ставится через pip.

v1.3.9:
- 18+ (age-gate): цепочка клиентов-обходчиков (tv_embedded -> web_embedded -> android),
  включается в настройках (⚙ -> YouTube), работает и для треков из Избранного.
- Cookies: имя браузера (chrome/firefox/edge/...), "browser:profile" или путь к cookies.txt.
- Прогресс скачивания в статус-бар и мгновенная отмена при переключении трека.
- Ретрай на «Sign in to confirm you're not a bot» другим клиентом.
"""
import os
import time

import yt_dlp
from yt_dlp.utils import DownloadError
try:
    from yt_dlp.utils import AgeRestrictedError, DownloadCancelled
except ImportError:  # старые версии yt-dlp
    AgeRestrictedError = None
    DownloadCancelled = None
from imageio_ffmpeg import get_ffmpeg_exe
from utils import log_info, log_error, cleanup_cache, CANCELLED

# Делаем ffmpeg доступным для yt-dlp автоматически
_ffmpeg_exe = get_ffmpeg_exe()
_ffmpeg_dir = os.path.dirname(_ffmpeg_exe)
if _ffmpeg_dir not in os.environ.get("PATH", ""):
    os.environ["PATH"] = _ffmpeg_dir + os.pathsep + os.environ.get("PATH", "")

# Клиенты, через которые часто видны age-restricted видео без входа
AGE_BYPASS_CLIENTS = [
    ["tv_embedded"],
    ["web_embedded"],
    ["android"],
]
# Дополнительные клиенты против «Sign in to confirm you're not a bot»:
# у каждого клиента другая fingerprint — один из них обычно проходит
BOT_RETRY_CLIENTS = [
    ["ios"],
    ["android"],
    ["tv"],
    ["web_embedded"],
]

KNOWN_BROWSERS = {"chrome", "chromium", "firefox", "edge", "opera", "brave",
                  "vivaldi", "safari", "whale"}

# Ошибки, при которых стоит попробовать другой player_client
RETRY_HINTS = ("not a bot", "sign in to confirm", "unable to extract player",
               "player response", "nsig", "age-restricted", "confirm your age")


class YouTubeAPI:
    def __init__(self):
        self.ydl_base_opts = {
            "nocheckcertificate": True,
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "noprogress": True,          # прогресс берём из progress_hooks
            "socket_timeout": 20,
            "retries": 2,
            "format": "bestaudio/best",
            "ffmpeg_location": _ffmpeg_exe,
        }

    # ============================================================
    # Cookies и цепочка попыток
    # ============================================================
    def _cookie_opts(self, cookies):
        """Строка cookies из настроек -> opts для yt-dlp.
        Поддерживает: 'chrome', 'firefox:Profile 1', '/путь/к/cookies.txt'."""
        s = str(cookies or "").strip()
        if not s:
            return {}
        if os.path.exists(s):
            return {"cookiefile": s}
        parts = s.split(":", 1)
        if parts[0].strip().lower() in KNOWN_BROWSERS:
            browser = parts[0].strip().lower()
            if len(parts) == 2 and parts[1].strip():
                return {"cookiesfrombrowser": (browser, parts[1].strip())}
            return {"cookiesfrombrowser": (browser,)}
        log_error(f"YT: cookies '{s}' не распознаны (браузер {sorted(KNOWN_BROWSERS)} или путь к файлу)")
        return {}

    def _build_attempts(self, allow_explicit=False, cookies=None):
        """Список (метка, opts) для download_track.
        base-opts уже содержат cookies (если заданы).
        Клиенты обхода age-gate добавляются ТОЛЬКО при allow_explicit=True.
        В конце — цепочка клиентов против bot-проверки (без дублей)."""
        base = dict(self.ydl_base_opts)
        base.update(self._cookie_opts(cookies))
        attempts = [("default", {})]
        if allow_explicit:
            for clients in AGE_BYPASS_CLIENTS:
                attempts.append((clients[0], {"extractor_args": {"youtube": {"player_client": list(clients)}}}))
        seen = {label for label, _ in attempts}
        for clients in BOT_RETRY_CLIENTS:
            if clients[0] not in seen:
                attempts.append((clients[0], {"extractor_args": {"youtube": {"player_client": list(clients)}}}))
                seen.add(clients[0])
        return [(label, opts) for label, opts in attempts]

    @staticmethod
    def _is_age_error(err_str):
        """Текстовая проверка age-gate (fallback, если AgeRestrictedError недоступен)."""
        s = err_str.lower()
        return any(x in s for x in ("age-restricted", "age restricted", "confirm your age",
                                    "sign in to confirm your age", "inappropriate"))

    # ============================================================
    # Поиск
    # ============================================================
    def search(self, query, limit=15):
        """Поиск треков через ytsearch"""
        try:
            opts = {
                **self.ydl_base_opts,
                "extract_flat": True,
                "playlistend": limit,
            }
            search_query = f"ytsearch{limit}:{query}"

            log_info(f"YT: поиск '{query}' (limit={limit})...")
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(search_query, download=False)

            entries = info.get("entries", []) if info else []
            tracks = []
            for entry in entries:
                if not entry:
                    continue
                duration = entry.get("duration", 0)
                tracks.append({
                    "id": entry.get("id", "unknown"),
                    "title": entry.get("title", "Unknown"),
                    "artist": entry.get("uploader") or entry.get("channel") or "YouTube",
                    "url": entry.get("url") or f"https://www.youtube.com/watch?v={entry.get('id')}",
                    "duration": duration * 1000 if duration else 0,
                    "duration_str": self._fmt(duration or 0),
                    "artwork_url": entry.get("thumbnails", [{}])[-1].get("url", "") if entry.get("thumbnails") else "",
                    "source": "youtube",
                })

            log_info(f"YT: найдено {len(tracks)} треков")
            return tracks
        except Exception as e:
            log_error(f"YT: ошибка поиска", e)
            return []

    # ============================================================
    # Скачивание
    # ============================================================
    def _make_hook(self, progress_callback):
        """progress_hook с троттлингом 0.5с — не заваливаем UI-очередь."""
        last = {"t": 0.0}

        def hook(d):
            if not callable(progress_callback):
                return
            if d.get("status") == "downloading":
                done = d.get("downloaded_bytes") or 0
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                now = time.time()
                if now - last["t"] < 0.5:
                    return
                last["t"] = now
                try:
                    progress_callback(done, total)
                except TypeError:
                    try:
                        progress_callback(done)
                    except Exception:
                        pass
                except Exception:
                    pass
            elif d.get("status") == "finished" and callable(progress_callback):
                try:
                    progress_callback(d.get("total_bytes") or d.get("downloaded_bytes") or 0)
                except Exception:
                    pass

        return hook

    def download_track(self, url, output_path, progress_callback=None,
                       cancel_check=None, allow_explicit=False, cookies=None):
        """
        Скачивает аудио с YouTube и конвертирует в MP3 через встроенный ffmpeg.
        Возвращает: путь к файлу | "AGE_RESTRICTED" (18+ запрещён в настройках)
                  | "AGE_FAILED" (18+ разрешён, но обойти не вышло)
                  | CANCELLED | None.

        progress_callback(downloaded_bytes, total_bytes|0) — для статус-бара.
        cancel_check() -> True — мгновенная отмена (пользователь выбрал другой трек).
        """
        log_info(f"YT: скачивание {url[:60]}...")
        print(f"\n[YT] === НАЧАЛО СКАЧИВАНИЯ YOUTUBE ===")
        print(f"[YT] URL: {url[:80]}...")
        print(f"[YT] 18+ обход: {'вкл' if allow_explicit else 'выкл'} | cookies: {'да' if self._cookie_opts(cookies) else 'нет'}")

        base_path = output_path.replace(".mp3", "")
        dl_opts = {
            "outtmpl": base_path + ".%(ext)s",
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }],
            "progress_hooks": [self._make_hook(progress_callback)],
        }

        attempts = self._build_attempts(allow_explicit, cookies)
        age_blocked = False
        last_err = None

        for label, extra in attempts:
            # Отмена ДО новой попытки
            if cancel_check is not None:
                try:
                    if cancel_check():
                        return CANCELLED
                except Exception:
                    pass

            opts = {**self.ydl_base_opts, **dl_opts, **extra}
            log_info(f"YT: попытка клиента '{label}' (из {len(attempts)})")

            info = None
            try:
                with yt_dlp.YoutubeDL(opts) as ydl:
                    info = ydl.extract_info(url, download=True)
                break  # успех — выходим из цепочки
            except Exception as e:
                name = type(e).__name__
                err_str = str(e)

                if DownloadCancelled is not None and isinstance(e, DownloadCancelled):
                    log_info("YT: загрузка отменена")
                    return CANCELLED

                is_age = (AgeRestrictedError is not None and isinstance(e, AgeRestrictedError)) or \
                         (AgeRestrictedError is None and self._is_age_error(err_str))
                if is_age:
                    age_blocked = True
                    if not allow_explicit:
                        log_error("YT: трек требует авторизации 18+ (обход выключен)")
                        print(f"[YT] [18+] Трек age-restricted. Разрешите 18+ в настройках (⚙).")
                        return "AGE_RESTRICTED"
                    log_error(f"YT: клиент '{label}' не прошёл 18+ — пробуем следующий")
                    continue

                if isinstance(e, DownloadError) and any(x in err_str.lower() for x in RETRY_HINTS):
                    log_error(f"YT: клиент '{label}': {err_str[:120]}")
                    last_err = e
                    continue  # пробуем другой player_client

                log_error(f"YT: ошибка скачивания", e)
                print(f"[YT] ОШИБКА: {err_str[:200]}")
                return None

        # Все попытки кончились без успеха
        else:
            if age_blocked:
                log_error("YT: 18+ обойти не удалось ни одним клиентом")
                print(f"[YT] [18+] Не удалось обойти: нужен вход (cookies) или другой трек.")
                return "AGE_FAILED"
            if last_err is not None:
                print(f"[YT] ОШИБКА: {str(last_err)[:200]}")
            return None

        if cancel_check is not None:
            try:
                if cancel_check():
                    return CANCELLED
            except Exception:
                pass

        # yt-dlp с FFmpegExtractAudio создаст .mp3
        saved_file = None
        if info and "requested_downloads" in info:
            for dl in info.get("requested_downloads", []):
                fp = dl.get("filepath", "")
                if fp and os.path.exists(fp):
                    saved_file = fp
                    break

        # Fallback — ищем по маске (mp3 в приоритете)
        if not saved_file:
            for ext in ["mp3", "webm", "m4a", "ogg", "opus"]:
                candidate = f"{base_path}.{ext}"
                if os.path.exists(candidate):
                    saved_file = candidate
                    break

        if not saved_file or not os.path.exists(saved_file):
            log_error("YT: файл не появился на диске")
            print(f"[YT] ОШИБКА: файл не найден на диске")
            return None

        size = os.path.getsize(saved_file)
        print(f"[YT] На диске: {size/1024/1024:.2f} MB ({size:,} байт)")
        log_info(f"YT: сохранено {size/1024/1024:.2f} MB -> {saved_file}")

        if size < 100 * 1024:
            log_error(f"YT: файл слишком мал ({size} байт)")
            try:
                os.remove(saved_file)
            except Exception:
                pass
            return None

        # Файл в кэше — подрезаем кэш по LRU (лимит MAX_CACHE_MB)
        try:
            cleanup_cache()
        except Exception:
            pass

        print(f"[YT] === СКАЧИВАНИЕ ЗАВЕРШЕНО ===\n")
        return saved_file

    def _fmt(self, sec):
        s = int(sec)
        return f"{s//60}:{s%60:02d}"
