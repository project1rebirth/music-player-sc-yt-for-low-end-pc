"""
YouTube API — скачивание аудио в MP3 через встроенный ffmpeg (imageio-ffmpeg).
Без необходимости отдельной установки ffmpeg — всё ставится через pip.
"""
import os
import yt_dlp
from yt_dlp.utils import DownloadError
from imageio_ffmpeg import get_ffmpeg_exe
from utils import log_info, log_error

# Делаем ffmpeg доступным для yt-dlp автоматически
_ffmpeg_exe = get_ffmpeg_exe()
_ffmpeg_dir = os.path.dirname(_ffmpeg_exe)
if _ffmpeg_dir not in os.environ.get("PATH", ""):
    os.environ["PATH"] = _ffmpeg_dir + os.pathsep + os.environ.get("PATH", "")


class YouTubeAPI:
    def __init__(self):
        self.ydl_base_opts = {
            "nocheckcertificate": True,
            "prefer_insecure": True,
            "quiet": True,
            "no_warnings": True,
            "format": "bestaudio/best",
            "ffmpeg_location": _ffmpeg_exe,
        }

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
                    "artist": entry.get("uploader", "Unknown"),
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

    def download_track(self, url, output_path):
        """
        Скачивает аудио с YouTube и конвертирует в MP3 через встроенный ffmpeg.
        Возвращает путь к .mp3 файлу или None при ошибке.
        Обрабатывает 18+ ошибку.
        """
        try:
            log_info(f"YT: скачивание {url[:60]}...")
            print(f"\n[YT] === НАЧАЛО СКАЧИВАНИЯ YOUTUBE ===")
            print(f"[YT] URL: {url[:80]}...")

            base_path = output_path.replace(".mp3", "")

            opts = {
                **self.ydl_base_opts,
                "outtmpl": base_path + ".%(ext)s",
                "postprocessors": [{
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "192",
                }],
            }

            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=True)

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
                os.remove(saved_file)
                return None

            print(f"[YT] === СКАЧИВАНИЕ ЗАВЕРШЕНО ===\n")
            return saved_file

        except DownloadError as e:
            err_str = str(e)
            if any(x in err_str.lower() for x in ["sign in", "confirm your age", "age-restricted", "age restricted"]):
                log_error("YT: трек требует авторизации 18+")
                print(f"[YT] [Предупреждение] Этот трек требует авторизации 18+ на YouTube, выберите другой.")
                return "AGE_RESTRICTED"
            log_error(f"YT: ошибка скачивания", e)
            print(f"[YT] ОШИБКА: {err_str[:200]}")
            return None
        except Exception as e:
            log_error(f"YT: ошибка скачивания", e)
            print(f"[YT] ОШИБКА: {e}")
            return None

    def _fmt(self, sec):
        s = int(sec)
        return f"{s//60}:{s%60:02d}"
