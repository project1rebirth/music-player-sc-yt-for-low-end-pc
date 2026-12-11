"""
YouTube API — скачивание аудио в MP3 через встроенный ffmpeg (imageio-ffmpeg).

v1.3.12 (low-end):
- ВЕСЬ yt-dlp живёт в отдельном процессе (yt_worker.py). Главный процесс
  плеера больше не импортирует yt_dlp: экономия ~70 MB ОЗУ постоянно
  (критично на 2-4 GB, где плеер работает параллельно с играми).
- Отмена загрузки = kill дочернего процесса: мгновенно и надёжно.
- Прогресс читается построчно из stdout воркера (троттлинг 0.5с на стороне
  воркера) — UI-очередь не заливается.
- Если subprocess недоступен (нестандартная сборка) — yt_worker импортируется
  в текущий процесс как запасной режим (yt_dlp всё равно ленивый).

v1.3.9 (без изменений по смыслу):
- 18+ (age-gate): цепочка клиентов-обходчиков (tv_embedded -> web_embedded ->
  android), включается в настройках (⚙ -> YouTube), работает и в Избранном.
- Cookies: имя браузера (chrome/firefox/edge/...), "browser:profile" или
  путь к cookies.txt.
- Ретрай на «Sign in to confirm you're not a bot» другим клиентом.
"""
import os
import sys
import json
import glob
import time
import threading
import subprocess

from utils import log_info, log_error, cleanup_cache, CANCELLED
from imageio_ffmpeg import get_ffmpeg_exe

APP_DIR = os.path.dirname(os.path.abspath(__file__))
WORKER_SCRIPT = os.path.join(APP_DIR, "yt_worker.py")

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

SEARCH_TIMEOUT_S = 60       # на одну попытку поиска
DOWNLOAD_TIMEOUT_S = 600    # на одну попытку скачивания (страховка от зависшего воркера)

# Воркер-процесс обязан читать stdin/писать stdout в UTF-8. Без этого
# на русской Windows пайпы наследуют локальную кодировку (cp1251) и
# кириллические запросы декодировались в абракадабру — YouTube искал
# мусор и честно отвечал «0 треков». Задача воспроизведена и закрыта (v1.3.22).
WORKER_ENV_KEY = "PYTHONIOENCODING"
WORKER_ENV_VALUE = "utf-8"


def worker_env():
    """Окружение для дочернего процесса воркера: текущий env + UTF-8 stdin/out.
    Отдельная функция — тестируется без запуска реального процесса."""
    env = dict(os.environ)
    env[WORKER_ENV_KEY] = WORKER_ENV_VALUE
    # PYTHONUTF8 мог остаться "0" в окружении — форсируем режим UTF-8 целиком
    env["PYTHONUTF8"] = "1"
    return env


# Ниже этой версии yt-dlp поиск на YouTube может молча приходить ПУСТЫМ
# (страница выдачи изменилась, старый экстрактор разбирает её в пустоту).
# При обнаружении в логе появляется предупреждение, кнопка обновления — в ⚙.
MIN_YTDLP_VERSION = (2025, 6, 1)


def _version_tuple(v):
    """'2025.05.09' | '2025.5.9' -> (2025, 5, 9); мусор -> ()."""
    try:
        return tuple(int(x) for x in str(v).strip().split(".") if str(x).isdigit())
    except Exception:
        return ()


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
        """Текстовая проверка age-gate (для сообщений без класса ошибки)."""
        s = err_str.lower()
        return any(x in s for x in ("age-restricted", "age restricted", "confirm your age",
                                    "sign in to confirm your age", "inappropriate"))

    # ============================================================
    # Запуск воркера (отдельный процесс)
    # ============================================================
    def _spawn_worker(self, params):
        """Запускает yt_worker.py в отдельном процессе. Возвращает Popen | None.
        Ноль ОЗУ в главном процессе: yt_dlp живёт и умирает в потомке."""
        if getattr(sys, "frozen", False):
            # v1.3.24: в переносимой сборке файла yt_worker.py рядом с exe нет —
            # воркер запускается тем же exe с флагом --yt-worker (см. main()).
            cmd = [sys.executable, "--yt-worker", params.get("cmd", "")]
        else:
            cmd = [sys.executable, WORKER_SCRIPT, params.get("cmd", "")]
        kwargs = {}
        if os.name == "nt":
            # Не мигать консольным окном поверх GUI плеера
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            return subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                text=True, encoding="utf-8", cwd=APP_DIR, env=worker_env(), **kwargs
            )
        except Exception as e:
            log_error("YT worker: не удалось запустить subprocess", e)
            return None

    def _run_worker(self, params, cancel_check=None, progress_callback=None, timeout=0):
        """Ждёт результат воркера, читая stdout построчно.
        Возвращает (result_dict | None, cancelled: bool).
        None означает «воркер не смог запуститься» (тогда вызывающий
        переключается на in-process fallback)."""
        proc = self._spawn_worker(params)
        if proc is None:
            return None, False

        try:
            proc.stdin.write(json.dumps(params, ensure_ascii=False))
            proc.stdin.close()
        except Exception as e:
            log_error("YT worker: не удалось передать параметры", e)

        box = {"result": None}

        def reader():
            try:
                for line in proc.stdout:
                    line = line.strip()
                    if line.startswith("@@RESULT@"):
                        try:
                            box["result"] = json.loads(line[len("@@RESULT@"):])
                        except Exception:
                            pass
                        break
                    if line.startswith("@@PROG@") and callable(progress_callback):
                        try:
                            done_s, _, tot_s = line[len("@@PROG@"):].partition("|")
                            progress_callback(int(done_s or 0), int(tot_s or 0))
                        except Exception:
                            pass
            except Exception:
                pass

        t = threading.Thread(target=reader, daemon=True)
        t.start()

        started = time.time()
        cancelled = False
        while True:
            if box["result"] is not None:
                break
            if cancel_check is not None:
                try:
                    if cancel_check():
                        cancelled = True
                        break
                except Exception:
                    pass
            if timeout and time.time() - started > timeout:
                log_error(f"YT worker: таймаут {timeout}s, убиваем")
                break
            if proc.poll() is not None:
                # Процесс умер — даём читателю секунду добрать результат
                t.join(timeout=1.0)
                break
            time.sleep(0.2)

        if cancelled or box["result"] is None:
            try:
                proc.kill()
            except Exception:
                pass
        try:
            proc.wait(timeout=5)
        except Exception:
            pass
        t.join(timeout=2.0)
        return box["result"], cancelled

    def _run_inprocess(self, params, progress_callback=None):
        """Запасной режим, если subprocess недоступен: yt_worker импортируется
        в текущий процесс (yt_dlp внутри него всё равно ленивый)."""
        try:
            if APP_DIR not in sys.path:
                sys.path.insert(0, APP_DIR)
            import yt_worker
        except Exception as e:
            log_error("YT: не удалось загрузить yt_worker", e)
            return {"status": "error", "err": str(e)[:200]}
        emit = (lambda d, t: progress_callback(d, t)) if callable(progress_callback) else None
        try:
            return yt_worker.run_params(params, emit=emit)
        except Exception as e:
            return {"status": "error", "err": str(e)[:300]}

    # ============================================================
    # Поиск
    # ============================================================
    def search(self, query, limit=15):
        """Поиск треков через ytsearch (yt-dlp в отдельном процессе).
        v1.3.22: воркер сам делает фолбэк на страницу YouTube Music, если
        web-выдача пришла пустой; результат несёт backend и версию yt-dlp —
        при устаревшей версии пишем разовое предупреждение в лог."""
        log_info(f"YT: поиск '{query}' (limit={limit})...")
        params = {"cmd": "search", "query": query, "limit": limit}
        result, _ = self._run_worker(params, timeout=SEARCH_TIMEOUT_S)
        if result is None:
            result = self._run_inprocess(params)

        if not result or result.get("status") != "ok":
            err = (result or {}).get("err", "нет ответа воркера")
            log_error(f"YT: ошибка поиска: {err[:120]}")
            return []

        tracks = result.get("tracks", [])
        self._warn_old_ytdlp(result.get("ytdlp_version", ""))
        backend = result.get("backend", "web")
        if backend == "music":
            log_info("YT: web-выдача пуста — нашли через YouTube Music")
        log_info(f"YT: найдено {len(tracks)} треков")
        return tracks

    _ytdlp_warned = False

    @classmethod
    def _warn_old_ytdlp(cls, version):
        """Разовое предупреждение об устаревшем yt-dlp (пустая выдача —
        типичный симптом). Не падает, не мешает поиску."""
        if cls._ytdlp_warned or not version:
            return
        vt = _version_tuple(version)
        if vt and vt < MIN_YTDLP_VERSION:
            log_error(f"YT: yt-dlp устарел ({version}) — поиск может возвращать пустоту. "
                      f"Обновите: {sys.executable} -m pip install -U yt-dlp (кнопка в ⚙)")
        cls._ytdlp_warned = True

    def probe_version(self):
        """Версия yt-dlp из воркера (для ⚙ без импорта yt_dlp в главный процесс).
        Мелкая операция: yt_dlp импортируется и умирает в потомке."""
        params = {"cmd": "version"}
        result, _ = self._run_worker(params, timeout=30)
        if result is None:
            result = self._run_inprocess(params)
        return (result or {}).get("version", "")

    def get_channel_tracks(self, channel_id, limit=50):
        """Видео канала YouTube для профиля артиста (flat, без расшифровки
        форматов — быстро и дёшево). Возвращает список треков | []."""
        log_info(f"YT: видео канала {channel_id} (limit={limit})...")
        params = {"cmd": "channel", "channel_id": channel_id, "limit": limit}
        result, _ = self._run_worker(params, timeout=SEARCH_TIMEOUT_S)
        if result is None:
            result = self._run_inprocess(params)
        if not result or result.get("status") != "ok":
            err = (result or {}).get("err", "нет ответа воркера")
            log_error(f"YT: ошибка получения канала: {err[:120]}")
            return []
        tracks = result.get("tracks", [])
        log_info(f"YT: канал отдал {len(tracks)} видео")
        return tracks

    def get_playlist(self, url, limit=500):
        """Плейлист YouTube целиком (импорт плейлистов, v1.3.28): flat-извлечение
        без скачивания. Возвращает (name, tracks) | ("", []).
        Большой плейлист может читаться до пары минут — зовётся из фонового потока."""
        log_info(f"YT: плейлист {url} (limit={limit})...")
        params = {"cmd": "playlist", "url": url, "limit": limit}
        # большой плейлист читается дольше поиска — таймаут 5 минут
        result, _ = self._run_worker(params, timeout=300)
        if result is None:
            result = self._run_inprocess(params)
        if not result or result.get("status") != "ok":
            err = (result or {}).get("err", "нет ответа воркера")
            log_error(f"YT: ошибка получения плейлиста: {err[:120]}")
            return "", []
        tracks = result.get("tracks", [])
        name = result.get("name", "")
        log_info(f"YT: плейлист «{name}» -> {len(tracks)} треков")
        return name, tracks

    # ============================================================
    # Скачивание
    # ============================================================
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

        # v1.3.30-фикс: срезаем ровно суффикс ".mp3". Раньше replace() заменял
        # ВСЕ вхождения по всему пути — каталог с ".mp3" в имени ломал путь.
        base_path = output_path[:-4] if output_path.endswith(".mp3") else output_path
        dl_opts = {
            "outtmpl": base_path + ".%(ext)s",
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }],
        }

        attempts = self._build_attempts(allow_explicit, cookies)
        age_blocked = False
        last_err = None

        for label, extra in attempts:
            # Отмена ДО новой попытки
            if cancel_check is not None:
                try:
                    if cancel_check():
                        self._clean_partials(base_path)
                        return CANCELLED
                except Exception:
                    pass

            opts = {**self.ydl_base_opts, **dl_opts, **extra}
            log_info(f"YT: попытка клиента '{label}' (из {len(attempts)})")

            params = {"cmd": "download", "url": url, "base_path": base_path, "opts": opts}
            result, cancelled = self._run_worker(
                params,
                cancel_check=cancel_check,
                progress_callback=progress_callback,
                timeout=DOWNLOAD_TIMEOUT_S,
            )
            if result is None and not cancelled:
                # subprocess недоступен — запасной режим в текущем процессе
                result = self._run_inprocess(params, progress_callback=progress_callback)

            if cancelled:
                self._clean_partials(base_path)
                log_info("YT: загрузка отменена")
                print("[YT] Загрузка отменена")
                return CANCELLED

            status = (result or {}).get("status")
            err_str = str((result or {}).get("err", ""))

            if status == "cancelled":
                self._clean_partials(base_path)
                return CANCELLED

            if status == "age_restricted":
                age_blocked = True
                if not allow_explicit:
                    log_error("YT: трек требует авторизации 18+ (обход выключен)")
                    print(f"[YT] [18+] Трек age-restricted. Разрешите 18+ в настройках (⚙).")
                    return "AGE_RESTRICTED"
                log_error(f"YT: клиент '{label}' не прошёл 18+ — пробуем следующий")
                continue

            if status == "ok":
                saved_file = result.get("path")
                break  # успех — выходим из цепочки

            # status == "error": ретрай другим клиентом на «знакомых» ошибках
            if err_str and any(x in err_str.lower() for x in RETRY_HINTS):
                log_error(f"YT: клиент '{label}': {err_str[:120]}")
                last_err = err_str
                continue  # пробуем другой player_client

            log_error(f"YT: ошибка скачивания: {err_str[:160]}")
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
                    self._clean_partials(base_path)
                    return CANCELLED
            except Exception:
                pass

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

    @staticmethod
    def _clean_partials(base_path):
        """Убирает недокачанные .part после отмены (диск не замусоривается)."""
        try:
            for f in glob.glob(base_path + "*.part") + glob.glob(base_path + "*.ytdl"):
                try:
                    os.remove(f)
                except Exception:
                    pass
        except Exception:
            pass

    def _fmt(self, sec):
        s = int(sec)
        return f"{s//60}:{s%60:02d}"
