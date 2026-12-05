"""
Аудио плеер — скачивание с маскировкой + JSON-редирект + кэш + 3-полосный EQ
v1.3.9: кэш больше не удаляется после каждого трека (повтор избранного/повтор трека
мгновенный, без повторной скачки), guard от ложного on_track_end при гонке
«конец трека + ручное переключение», LRU-подрезка кэша после скачивания.
"""
import os
import re
import time
import threading
import json
import requests
import subprocess
from urllib.parse import urljoin
import pygame
from pygame import mixer
from imageio_ffmpeg import get_ffmpeg_exe
from utils import log_info, log_error, cleanup_cache, CANCELLED

MIN_SIZE = 100 * 1024  # 30-сек превью (iTunes/Deezer) весят 200-950 KB — порог в 1 MB отбраковывал их легально!
CHUNK_SIZE = 4 * 1024 * 1024
# Файлы больше этого размера НЕ декодируем через mixer.Sound: он распаковывает
# ВЕСЬ файл в ОЗУ (PCM в 10+ раз больше файла). 5 MB mp3 -> ~25 MB PCM — потолок.
# Всё остальное пробуем через ffmpeg (проб не грузит аудио в память).
MAX_SOUND_DURATION_BYTES = 5 * 1024 * 1024

BROWSER_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "audio/webm,audio/ogg,audio/wav,audio/*;q=0.9,application/ogg;q=0.7,video/*;q=0.6,*/*;q=0.5",
    "Accept-Language": "en-US,en;q=0.9,ru;q=0.8",
    "Accept-Encoding": "identity",
    "Connection": "keep-alive",
    "Sec-Fetch-Dest": "audio",
    "Sec-Fetch-Mode": "no-cors",
    "Sec-Fetch-Site": "cross-site",
    "Range": "bytes=0-",
    "DNT": "1",
}

BANDCAMP_HEADERS = {
    **BROWSER_HEADERS,
    "Referer": "https://bandcamp.com/",
    "Origin": "https://bandcamp.com",
    "Sec-Fetch-Site": "same-origin",
}

SOUNDCLOUD_HEADERS = {
    **BROWSER_HEADERS,
    "Referer": "https://soundcloud.com/",
    "Origin": "https://soundcloud.com",
    "Sec-Fetch-Site": "same-site",
}

# ccMixter отдаёт mp3 только с реферером своего сайта (проверено живыми
# запросами: без Referer — 403 text/html, с ним — 206 audio/mpeg).
CCMIXTER_HEADERS = {
    **BROWSER_HEADERS,
    "Referer": "https://ccmixter.org/",
    "Sec-Fetch-Site": "same-origin",
}

def sniff_audio_format(header):
    """Определяет аудиоформат по магическим байтам.
    Возвращает 'mp3'|'m4a'|'ogg'|'wav'|'flac'|None."""
    if not header or len(header) < 4:
        return None
    if header[:3] == b"ID3":
        return "mp3"
    if header[0] == 0xFF and (header[1] & 0xE0) == 0xE0:  # MPEG/ADTS sync
        return "mp3"
    if header[:4] == b"OggS":
        return "ogg"
    if header[:4] == b"RIFF":
        return "wav"
    if header[:4] == b"fLaC":
        return "flac"
    if len(header) >= 8 and header[4:8] == b"ftyp":  # MP4/M4A контейнер (iTunes, Audius, YT m4a)
        return "m4a"
    return None


class AudioPlayer:
    def __init__(self):
        self.current_track = None
        self.is_playing = False
        self.is_paused = False
        self.volume = 0.7
        self.position = 0
        self.duration = 0
        self._progress_thread = None
        self._stop_progress = threading.Event()
        self._session = requests.Session()
        self._current_file = None
        self.on_track_end = None  # колбэк при естественном завершении трека
        self._was_busy = False
        self.eq_enabled = False
        self.eq_preset = "Off"
        # EQ params
        self.eq_bass_gain = 5.0
        self.eq_bass_freq = 80
        self.eq_bass_width = 80
        self.eq_mid_gain = 0.0
        self.eq_treble_gain = 2.0
        self._ffmpeg = get_ffmpeg_exe()
        # Поколение воспроизведения: растёт на каждый play_file/play_url.
        # Старый поток прогресса не должен вызывать on_track_end, если уже
        # начали играть другой трек (гонка «конец трека + ручной клик»).
        self._gen = 0
        # Файл БЕЗ EQ (исходник кэша): живая смена EQ подменяет его за играющий
        # файл без перекачки из сети.
        self._current_original = None

        self.cache_dir = os.path.join(os.path.dirname(__file__), "cache", "audio")
        os.makedirs(self.cache_dir, exist_ok=True)

        # v1.3.20: играющий файл регистрируется в CacheManager как защищённый
        # от LRU-вытеснения (mixer.music читает файл с диска — удаление под
        # ним ломает воспроизведение).
        self._cache = None  # лениво: utils -> cache_manager (без цикла импортов)

        try:
            # buffer 2048 (~46 мс): меньше пробуждений микшерного потока = ниже
            # нагрузка на CPU; при загруженном игрой CPU звук меньше заикается.
            mixer.init(frequency=44100, size=-16, channels=2, buffer=2048)
            mixer.music.set_volume(self.volume)
            log_info("AudioPlayer инициализирован")
        except Exception as e:
            log_error("Ошибка инициализации pygame.mixer", e)
            raise

    # ============================================================
    # EQ
    # ============================================================
    def _eq_chain(self, limiter):
        """Строка -af для EQ. limiter=True добавляет alimiter: защита от клиппинга,
        когда бас/высокие задраны вверх (+12дБ баса на тихом файле иначе перегружает
        микшер и хрипит). Чистые срезы (все гейны <= 0) клиппинг не создают."""
        af = (
            f"equalizer=f={self.eq_bass_freq}:width_type=h:width={self.eq_bass_width}:g={self.eq_bass_gain},"
            f"equalizer=f=1000:width_type=h:width=200:g={self.eq_mid_gain},"
            f"equalizer=f=8000:width_type=h:width=200:g={self.eq_treble_gain}"
        )
        if limiter:
            af += ",alimiter=level_in=1:level_out=1:limit=0.95:attack=3:release=60"
        return af

    def _needs_limiter(self):
        return (self.eq_bass_gain > 0 or self.eq_mid_gain > 0 or self.eq_treble_gain > 0)

    def _run_ffmpeg_af(self, input_path, output_path, af):
        cmd = [
            self._ffmpeg, "-y", "-i", input_path,
            "-af", af,
            "-vn", "-ar", "44100", "-ac", "2", "-b:a", "192k",
            output_path
        ]
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=90)
        return result

    def apply_eq(self, input_path):
        """Применяет 3-полосный EQ через ffmpeg equalizer. Возвращает путь к обработанному файлу.
        v1.3.19: 192k CBR (было ~128k VBR по умолчанию), alimiter против клиппинга
        при подъеме полос, с автопадением на версию без лимитера, если сборка
        ffmpeg его не знает (старые сборки Ubuntu). Формат имени не менялся —
        старый кэш остаётся валидным."""
        if not self.eq_enabled or not os.path.exists(input_path):
            return input_path

        base, ext = os.path.splitext(input_path)
        base = base.split("_eq")[0]
        sig = f"b{int(self.eq_bass_gain)}f{int(self.eq_bass_freq)}w{int(self.eq_bass_width)}m{int(self.eq_mid_gain)}t{int(self.eq_treble_gain)}"
        if self._needs_limiter():
            sig += "L"
        output_path = f"{base}_eq{sig}.mp3"

        if os.path.exists(output_path) and os.path.getsize(output_path) > MIN_SIZE:
            log_info(f"[EQ] Кэш: {output_path}")
            return output_path

        try:
            log_info(f"[EQ] Применяем: Bass {self.eq_bass_gain:+.0f}dB@{self.eq_bass_freq}Hz(w{self.eq_bass_width}), Mid {self.eq_mid_gain:+.0f}dB, Treble {self.eq_treble_gain:+.0f}dB")
            limiter = self._needs_limiter()
            result = self._run_ffmpeg_af(input_path, output_path, self._eq_chain(limiter))
            if result.returncode != 0 and limiter:
                # alimiter может отсутствовать в урезанных сборках ffmpeg —
                # пробуем без него, звук тот же, но пики не ограничены
                err = result.stderr.decode("utf-8", errors="replace")[:200]
                log_info(f"[EQ] alimiter недоступен ({err}), повтор без лимитера")
                result = self._run_ffmpeg_af(input_path, output_path, self._eq_chain(False))
            if result.returncode != 0:
                err = result.stderr.decode("utf-8", errors="replace")[:200]
                log_error(f"[EQ] ffmpeg ошибка: {err}")
                self._safe_remove(output_path)
                return input_path
            if os.path.exists(output_path) and os.path.getsize(output_path) > MIN_SIZE:
                log_info(f"[EQ] Готово: {output_path}")
                return output_path
            self._safe_remove(output_path)
            return input_path
        except Exception as e:
            log_error(f"[EQ] Ошибка: {e}")
            self._safe_remove(output_path)
            return input_path

    # ============================================================
    # ЗАГРУЗКА / КОНВЕРТАЦИЯ
    # ============================================================
    def _transcode_to_mp3(self, input_path):
        """Конвертирует любой аудиофайл (m4a/webm/ogg/flac) в MP3 через ffmpeg.
        Нужен как fallback, если pygame не смог проиграть исходный формат."""
        base, _ = os.path.splitext(input_path)
        base = base.split("_eq")[0].split("_c")[0]
        output_path = f"{base}_c.mp3"
        # >10 КБ: короче может быть только мусор, а короткие превью валидны
        if os.path.exists(output_path) and os.path.getsize(output_path) > 10 * 1024:
            log_info(f"[CONVERT] Кэш: {os.path.basename(output_path)}")
            return output_path
        try:
            log_info(f"[CONVERT] {os.path.basename(input_path)} -> MP3")
            cmd = [self._ffmpeg, "-y", "-i", input_path, "-vn",
                   "-ar", "44100", "-ac", "2", "-b:a", "192k", output_path]
            result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
            if result.returncode != 0:
                err = result.stderr.decode("utf-8", errors="replace")[:200]
                log_error(f"[CONVERT] ffmpeg ошибка: {err}")
                self._safe_remove(output_path)
                return None
            if os.path.exists(output_path) and os.path.getsize(output_path) > 10 * 1024:
                log_info(f"[CONVERT] Готово: {os.path.basename(output_path)}")
                return output_path
            self._safe_remove(output_path)
            return None
        except Exception as e:
            log_error(f"[CONVERT] Ошибка: {e}")
            self._safe_remove(output_path)
            return None

    def _cleanup_current_file(self):
        """Останавливает текущий трек. ФАЙЛ НЕ УДАЛЯЕМ — он остаётся в кэше,
        чтобы повторное включение (избранное, повтор трека, перемотка списка)
        не качало заново. Размер кэша подрезает LRU (CacheManager v1.3.20:
        audio+covers+lyrics, лимит из config.cache_limit_mb), а при выходе
        кэш либо подрезается по лимиту (персистентный режим), либо стирается
        (настройка «не хранить кэш между запусками»)."""
        try:
            self._stop_progress.set()
            mixer.music.stop()
            mixer.music.unload()
            self.is_playing = False
            self.is_paused = False
            self.position = 0
        except:
            pass
        self._current_file = None
        self._unprotect_current()

    def _load_and_play(self, file_path):
        """Грузит файл в pygame. Если формат не поддержан — конвертирует в MP3 и пробует снова."""
        if not file_path or not os.path.exists(file_path):
            log_error("[PLAY] Файл не найден")
            return False
        try:
            mixer.music.load(file_path)
            mixer.music.play()
            return True
        except Exception as e:
            log_error(f"[PLAY] pygame не смог загрузить {os.path.basename(file_path)}: {e}")
            print(f"[AUDIO] Формат не поддержан напрямую, конвертируем в MP3...")

        converted = self._transcode_to_mp3(file_path)
        if not converted:
            return False
        try:
            mixer.music.load(converted)
            mixer.music.play()
            return True
        except Exception as e:
            log_error(f"[PLAY] Конвертированный файл тоже не загрузился: {e}")
            return False

    def _probe_duration_ffmpeg(self, path):
        """Точная длительность из контейнера через ffmpeg (без перекодирования):
        парсит 'Duration: 00:03:20.36' из stderr. Работает для m4a/aac/webm/ogg,
        которые mixer.Sound не умеет."""
        try:
            result = subprocess.run(
                [self._ffmpeg, "-i", str(path)],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20
            )
            m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)",
                          result.stderr.decode("utf-8", errors="replace"))
            if m:
                h, mn, s = int(m.group(1)), int(m.group(2)), float(m.group(3))
                return h * 3600 + mn * 60 + s
        except Exception as e:
            log_error("[DURATION] ffmpeg probe", e)
        return None

    def _get_duration(self, file_path, track_info):
        """Длительность трека: сначала метаданные API (быстро, без ОЗУ),
        mixer.Sound — только для небольших файлов (30-сек превью и т.п.).

        Для превью-источников (deezer/itunes) наоборот: реальная длина файла
        точнее метаданных — API возвращает длительность ПОЛНОГО трека,
        а качаем 30-секундный отрезок (прогресс-бар врал на 90%)."""
        source = (track_info or {}).get("source", "")
        if source in ("deezer", "itunes"):
            # 1) точный проб файла (m4a Sound не грузит)
            d = self._probe_duration_ffmpeg(file_path)
            if d and d > 0:
                return d
            # 2) Sound для маленьких mp3-превью
            try:
                if os.path.exists(file_path) and os.path.getsize(file_path) <= MAX_SOUND_DURATION_BYTES:
                    snd = mixer.Sound(file_path)
                    length = snd.get_length()
                    del snd
                    return length
            except Exception:
                pass
        dur = 0
        try:
            dur = int((track_info or {}).get("duration", 0) or 0)
        except Exception:
            dur = 0
        if dur > 0:
            if dur >= 10000:
                return dur / 1000.0        # миллисекунды (все API, кроме Bandcamp)
            return float(dur)              # секунды (Bandcamp отдаёт секунды)
        # Метаданных нет: сначала ffmpeg-проб (не грузит файл в ОЗУ),
        # и только для совсем мелких файлов — mixer.Sound (декодирует целиком!)
        d = self._probe_duration_ffmpeg(file_path)
        if d and d > 0:
            return d
        try:
            if os.path.exists(file_path) and os.path.getsize(file_path) <= MAX_SOUND_DURATION_BYTES:
                snd = mixer.Sound(file_path)
                length = snd.get_length()
                del snd
                return length
        except Exception:
            pass
        return 0

    # ============================================================
    # ВОСПРОИЗВЕДЕНИЕ
    # ============================================================
    def _cache_mgr(self):
        """CacheManager лениво (без цикла импортов utils <-> cache_manager)."""
        if self._cache is None:
            try:
                from cache_manager import cache_manager
                self._cache = cache_manager
            except Exception:
                self._cache = False  # менеджер недоступен — защита отключается тихо
        return self._cache or None

    def _protect_current(self):
        """Играющий файл + исходник + EQ/конверт-варианты не должны вытесняться
        LRU, пока звучат (mixer.music стримит файл с диска)."""
        cm = self._cache_mgr()
        if not cm:
            return
        try:
            cm.protect(self._current_file)
            cm.protect(self._current_original)
        except Exception:
            pass

    def _unprotect_current(self):
        """Трек снят с воспроизведения — защита больше не нужна."""
        cm = self._cache_mgr()
        if cm:
            try:
                cm.unprotect_all()
            except Exception:
                pass

    def trim_cache(self):
        """Подрезать кэш по лимиту, НЕ стирая всё (v1.3.20). Аудио-кэш по
        умолчанию переживает перезапуск (config.cache.keep_audio_on_exit =
        True) — повтор свежих треков и избранного мгновенный и после
        закрытия плеера. Полный wipe (cleanup_all) остаётся для настройки
        «не хранить» и кнопки очистки в настройках."""
        try:
            from utils import cleanup_cache
            cleanup_cache()
        except Exception as e:
            log_error("trim_cache", e)

    def play_file(self, file_path, track_info=None):
        """Локальный файл (YouTube кэш). Возвращает True/False."""
        try:
            self._gen += 1  # инвалидируем колбэки от предыдущего трека
            self._cleanup_current_file()
            if not file_path or not os.path.exists(file_path):
                log_error("[ERROR] Локальный файл не найден")
                return False

            self.current_track = track_info or {}
            fsize = os.path.getsize(file_path)
            if fsize < 100 * 1024:
                log_error(f"[ERROR] Локальный файл слишком мал ({fsize} байт)")
                return False

            file_to_play = file_path
            self._current_original = file_path
            if self.eq_enabled:
                eq_file = self.apply_eq(file_path)
                if eq_file and eq_file != file_path:
                    file_to_play = eq_file

            self._current_file = file_to_play
            self._protect_current()
            log_info(f"[PLAY] Локальный файл: {file_to_play} ({os.path.getsize(file_to_play)/1024/1024:.2f} MB)")
            print(f"[AUDIO] Воспроизведение: {os.path.basename(file_to_play)} ({os.path.getsize(file_to_play)/1024/1024:.2f} MB)")

            if not self._load_and_play(file_to_play):
                self.is_playing = False
                return False

            self.is_playing = True
            self.is_paused = False
            self.position = 0
            self._seek_offset = 0.0
            self.duration = self._get_duration(file_to_play, self.current_track)

            self._start_progress()
            log_info(f"[PLAY] ▶ {self.current_track.get('artist','')} - {self.current_track.get('title','')}")
            return True

        except Exception as e:
            log_error(f"[ERROR] {e}")
            print(f"[AUDIO] ОШИБКА: {e}")
            self.is_playing = False
            return False

    def play_url(self, url, track_info=None, progress_callback=None, cancel_check=None):
        """Скачивает и играет поток. Возвращает True | False | CANCELLED.
        cancel_check: функция без аргументов -> True означает «отменить загрузку»,
        это позволяет мгновенно переключиться на другой трек, не дожидаясь конца."""
        file_path = None
        try:
            self._gen += 1  # инвалидируем колбэки от предыдущего трека
            self._cleanup_current_file()
            if not url:
                log_error("Пустой URL")
                return False

            self.current_track = track_info or {}
            source = self.current_track.get("source", "unknown")
            tid = str(self.current_track.get("id", "no_id"))

            if source == "bandcamp":
                headers = BANDCAMP_HEADERS
            elif source == "soundcloud":
                headers = SOUNDCLOUD_HEADERS
            elif source == "ccmixter":
                headers = CCMIXTER_HEADERS
            else:
                headers = BROWSER_HEADERS

            filename = f"{source}_{tid}.mp3"
            file_path = os.path.join(self.cache_dir, filename)
            self._current_file = file_path

            if os.path.exists(file_path):
                fsize = os.path.getsize(file_path)
                if fsize >= MIN_SIZE:
                    log_info(f"[CACHE] {filename} ({fsize/1024/1024:.2f} MB)")
                else:
                    log_error(f"[CACHE] Битый файл ({fsize} байт), удаляем: {filename}")
                    os.remove(file_path)

            # SoundCloud часть треков отдаёт ТОЛЬКО через HLS: stream URL —
            # медиа-плейлист m3u8 (сегменты mp3 или AAC/fMP4). Собираем его
            # в файл до обычной скачки; дальше общий путь (sniff -> play/convert).
            if ".m3u8" in url.lower() and not os.path.exists(file_path):
                hres = self._download_hls(url, file_path, headers, cancel_check, progress_callback)
                if hres == CANCELLED:
                    return CANCELLED
                if not hres:
                    return False
            elif not os.path.exists(file_path):
                title = self.current_track.get('title', 'Unknown')
                log_info(f"[DOWNLOAD] {title} | Source: {source}")
                print(f"\n[AUDIO] === НАЧАЛО СКАЧИВАНИЯ ===")
                print(f"[AUDIO] Трек: {title}")
                print(f"[AUDIO] Источник: {source}")
                print(f"[AUDIO] URL: {url[:100]}...")

                resp = self._session.get(url, headers=headers, timeout=120, stream=True)
                content_type = resp.headers.get("Content-Type", "").lower()
                content_length = resp.headers.get("Content-Length")

                print(f"[AUDIO] HTTP: {resp.status_code}")
                print(f"[AUDIO] Content-Type: {content_type}")
                print(f"[AUDIO] Content-Length: {content_length}")
                log_info(f"[DOWNLOAD] HTTP {resp.status_code}, Type={content_type}, Length={content_length}")

                if resp.status_code not in (200, 206):
                    log_error(f"[ERROR] HTTP {resp.status_code}")
                    print(f"[AUDIO] ОШИБКА: HTTP {resp.status_code}")
                    resp.close()
                    return False

                real_url = url
                if "json" in content_type:
                    try:
                        json_data = resp.json()
                        print(f"[AUDIO] Получен JSON-ответ: {json_data}")
                        log_info(f"[DOWNLOAD] JSON-ответ: {json_data}")
                        if "url" in json_data:
                            real_url = json_data["url"]
                            print(f"[AUDIO] Извлечен URL из JSON: {real_url[:100]}...")
                            log_info(f"[DOWNLOAD] Реальный URL: {real_url[:80]}...")
                        else:
                            log_error("[ERROR] В JSON нет поля 'url'")
                            print(f"[AUDIO] ОШИБКА: В JSON нет поля 'url'. Ключи: {list(json_data.keys())}")
                            resp.close()
                            return False
                        resp.close()
                        resp = self._session.get(real_url, headers=headers, timeout=120, stream=True)
                        content_type = resp.headers.get("Content-Type", "").lower()
                        content_length = resp.headers.get("Content-Length")
                        print(f"[AUDIO] Второй ответ — HTTP: {resp.status_code}, Type: {content_type}, Length: {content_length}")
                        log_info(f"[DOWNLOAD] Второй запрос: HTTP {resp.status_code}, Type={content_type}")
                        if resp.status_code not in (200, 206):
                            log_error(f"[ERROR] Второй запрос вернул HTTP {resp.status_code}")
                            print(f"[AUDIO] ОШИБКА: Второй запрос HTTP {resp.status_code}")
                            resp.close()
                            return False
                    except Exception as e:
                        log_error(f"[ERROR] Ошибка парсинга JSON: {e}")
                        print(f"[AUDIO] ОШИБКА парсинга JSON: {e}")
                        try:
                            resp.close()
                        except:
                            pass
                        return False

                if any(bad in content_type for bad in ["text/html", "text/plain", "text/javascript"]):
                    peek = resp.raw.read(500)
                    text_peek = peek.decode("utf-8", errors="replace")[:200]
                    log_error(f"[ERROR] Сервер вернул {content_type} вместо аудио!")
                    print(f"[AUDIO] ОШИБКА: Сервер вернул {content_type}, а не аудио!")
                    print(f"[AUDIO] Ответ: {text_peek}")
                    resp.close()
                    return False

                if content_length and int(content_length) < MIN_SIZE:
                    log_error(f"[ERROR] Content-Length={content_length} байт (< {MIN_SIZE}). Блокировка.")
                    print(f"[AUDIO] ОШИБКА: Content-Length слишком мал ({content_length} байт).")
                    resp.close()
                    return False

                downloaded = 0
                with open(file_path, "wb") as f:
                    for chunk in resp.iter_content(chunk_size=CHUNK_SIZE):
                        # Отмена: пользователь выбрал другой трек — не тащим остаток
                        if cancel_check is not None:
                            try:
                                if cancel_check():
                                    resp.close()
                                    log_info("[DOWNLOAD] Отменено (выбран другой трек)")
                                    print("[AUDIO] Загрузка отменена")
                                    self._safe_remove(file_path)
                                    return CANCELLED
                            except Exception:
                                pass
                        if chunk:
                            f.write(chunk)
                            downloaded += len(chunk)
                            if progress_callback:
                                try:
                                    progress_callback(downloaded)
                                except Exception:
                                    pass
                resp.close()

                if not os.path.exists(file_path):
                    log_error("[ERROR] Файл не появился на диске")
                    return False

                actual_size = os.path.getsize(file_path)
                print(f"[AUDIO] На диске: {actual_size/1024/1024:.2f} MB ({actual_size:,} байт)")
                log_info(f"[SAVE] На диске: {actual_size/1024/1024:.2f} MB")

                if actual_size < MIN_SIZE:
                    log_error(f"[ERROR] Файл слишком мал ({actual_size} байт < {MIN_SIZE})")
                    print(f"[AUDIO] ОШИБКА: Файл слишком мал ({actual_size} байт). Удаляем.")
                    os.remove(file_path)
                    return False

                # Проверка формата: принимаем mp3/m4a/ogg/wav/flac (iTunes отдаёт M4A!)
                with open(file_path, "rb") as f:
                    header = f.read(12)
                fmt = sniff_audio_format(header)
                if fmt is None:
                    log_error(f"[ERROR] Не аудио. Header: {header[:12]!r}")
                    print(f"[AUDIO] ОШИБКА: Не аудио. Начало: {header[:50]!r}")
                    os.remove(file_path)
                    return False
                print(f"[AUDIO] ✅ Аудио ({fmt}): {actual_size/1024/1024:.2f} MB")
                print(f"[AUDIO] === СКАЧИВАНИЕ ЗАВЕРШЕНО ===\n")
                # Файл остаётся в кэше — подрезаем кэш по LRU (лимит cache_limit_mb)
                try:
                    cleanup_cache()
                except Exception:
                    pass

            # EQ-версию кладём рядом, но исходник НЕ удаляем:
            # смена пресета EQ не должна заставлять перекачивать трек из сети.
            self._current_original = file_path
            if self.eq_enabled:
                eq_file = self.apply_eq(file_path)
                if eq_file and eq_file != file_path:
                    file_path = eq_file
                    self._current_file = file_path
            self._protect_current()

            log_info(f"[PLAY] Загружаем: {file_path}")
            if not self._load_and_play(file_path):
                self.is_playing = False
                return False

            self.is_playing = True
            self.is_paused = False
            self.position = 0
            self._seek_offset = 0.0
            self.duration = self._get_duration(file_path, self.current_track)

            self._start_progress()
            log_info(f"[PLAY] ▶ {self.current_track.get('artist','')} - {self.current_track.get('title','')}")
            return True

        except Exception as e:
            log_error(f"[ERROR] {e}")
            print(f"[AUDIO] ОШИБКА: {e}")
            self.is_playing = False
            if file_path and os.path.exists(file_path):
                self._safe_remove(file_path)
            return False

    def _safe_remove(self, path):
        try:
            if path and os.path.exists(path):
                os.remove(path)
        except Exception as e:
            log_error(f"[CLEANUP] Не удалось удалить {path}: {e}")

    # ============================================================
    # HLS-плейлисты (SoundCloud HLS-only треки)
    # ============================================================
    def _download_hls(self, playlist_url, file_path, headers, cancel_check=None, progress_callback=None):
        """Скачивает HLS-плейлист (m3u8) и склеивает сегменты в file_path.

        SoundCloud всё чаще не даёт прямой mp3 (progressive) — только
        media-плейлист: init-сегмент (#EXT-X-MAP) + сегменты (AAC/fMP4 или
        mp3-чанки). Склеиваем подряд: mp3-чанки играют сразу, fMP4 проходит
        обычный путь (sniff -> m4a -> конвертация в mp3 при загрузке).
        Возвращает True | False | CANCELLED."""
        try:
            print("[AUDIO] === СКАЧИВАНИЕ HLS ===")
            log_info(f"[HLS] Плейлист: {playlist_url[:90]}...")
            pl_text = self._hls_fetch_text(playlist_url, headers)
            if not pl_text:
                return False

            # master-плейлист: выбираем вариант с максимальным BANDWIDTH
            if "#EXT-X-STREAM-INF" in pl_text:
                variant = self._hls_pick_variant(pl_text, playlist_url)
                if not variant:
                    log_error("[HLS] master-плейлист без вариантов")
                    return False
                pl_text = self._hls_fetch_text(variant, headers)
                if not pl_text or "#EXT-X-STREAM-INF" in pl_text:
                    log_error("[HLS] не удалось получить media-плейлист")
                    return False

            segments = self._hls_parse_segments(pl_text, playlist_url)
            if not segments:
                log_error("[HLS] плейлист без сегментов")
                return False

            total = len(segments)
            log_info(f"[HLS] Сегментов: {total}")
            written = 0
            cancelled = False
            # Атомарная сборка: пишем в .part и переименовываем только при
            # успехе — если процесс убит посреди сборки (диспетчер задач,
            # выключение), в кэше не останется битого «готового» файла.
            part_path = file_path + ".part"
            with open(part_path, "wb") as f:
                for i, seg_url in enumerate(segments):
                    if cancel_check is not None:
                        try:
                            if cancel_check():
                                cancelled = True
                                break
                        except Exception:
                            pass
                    r = self._session.get(seg_url, headers=headers, timeout=30, stream=True)
                    # 206 Partial Content — нормальный ответ: в заголовках плеера
                    # есть Range: bytes=0-, сервер честно отдаёт «частичное» содержимое
                    if r.status_code not in (200, 206):
                        log_error(f"[HLS] сегмент {i + 1}/{total}: HTTP {r.status_code}")
                        r.close()
                        self._safe_remove(part_path)
                        return False
                    for chunk in r.iter_content(chunk_size=CHUNK_SIZE):
                        if cancel_check is not None:
                            try:
                                if cancel_check():
                                    cancelled = True
                                    break
                            except Exception:
                                pass
                        if chunk:
                            f.write(chunk)
                            written += len(chunk)
                            if progress_callback:
                                try:
                                    progress_callback(written)
                                except Exception:
                                    pass
                    r.close()
                    if cancelled:
                        break

            if cancelled:
                log_info("[HLS] Отменено (выбран другой трек)")
                print("[AUDIO] Загрузка HLS отменена")
                self._safe_remove(part_path)
                return CANCELLED

            size = os.path.getsize(part_path) if os.path.exists(part_path) else 0
            if size < MIN_SIZE:
                log_error(f"[HLS] Файл слишком мал ({size} байт)")
                self._safe_remove(part_path)
                return False

            with open(part_path, "rb") as f:
                header = f.read(12)
            fmt = sniff_audio_format(header)
            if fmt is None:
                log_error(f"[HLS] Собранное не аудио. Header: {header[:12]!r}")
                self._safe_remove(part_path)
                return False

            os.replace(part_path, file_path)

            print(f"[AUDIO] ✅ HLS собран ({fmt}): {size / 1024 / 1024:.2f} MB")
            print("[AUDIO] === СКАЧИВАНИЕ ЗАВЕРШЕНО ===\n")
            log_info(f"[HLS] Готово: {os.path.basename(file_path)} ({fmt})")
            try:
                cleanup_cache()
            except Exception:
                pass
            return True
        except Exception as e:
            log_error(f"[HLS] Ошибка: {e}")
            print(f"[AUDIO] ОШИБКА HLS: {e}")
            self._safe_remove(file_path)
            self._safe_remove(file_path + ".part")
            return False

    def _hls_fetch_text(self, url, headers):
        """Скачивает текст плейлиста. None при ошибке."""
        try:
            r = self._session.get(url, headers=headers, timeout=30)
            if r.status_code != 200:
                log_error(f"[HLS] плейлист HTTP {r.status_code}")
                return None
            return r.text
        except Exception as e:
            log_error("[HLS] плейлист недоступен", e)
            return None

    def _hls_pick_variant(self, master_text, master_url):
        """Из master-плейлиста берёт URI варианта с максимальным BANDWIDTH."""
        best_uri, best_bw = None, -1
        lines = master_text.splitlines()
        for i, line in enumerate(lines):
            if line.startswith("#EXT-X-STREAM-INF"):
                m = re.search(r"BANDWIDTH=(\d+)", line)
                bw = int(m.group(1)) if m else 0
                for j in range(i + 1, len(lines)):
                    nxt = lines[j].strip()
                    if not nxt:
                        continue
                    if not nxt.startswith("#"):
                        if bw > best_bw:
                            best_bw, best_uri = bw, nxt
                        break
                    break  # атрибуты тега в одной строке: пустые строки пропускаем, комменты — нет
        if not best_uri:
            return None
        return urljoin(master_url, best_uri)

    def _hls_parse_segments(self, pl_text, base_url):
        """Сегменты плейлиста в порядке воспроизведения; init (#EXT-X-MAP) первым."""
        segments = []
        m = re.search(r'#EXT-X-MAP:URI="([^"]+)"', pl_text)
        if m:
            segments.append(m.group(1))
        for line in pl_text.splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                segments.append(line)
        return [u if u.startswith("http") else urljoin(base_url, u) for u in segments]

    def _start_progress(self):
        self._stop_progress.clear()
        self._progress_thread = threading.Thread(target=self._track_progress, args=(self._gen,), daemon=True)
        self._progress_thread.start()

    def _track_progress(self, gen):
        self._was_busy = False
        ended_naturally = False
        while not self._stop_progress.is_set():
            if self.is_playing and not self.is_paused:
                if mixer.music.get_busy():
                    self._was_busy = True
                    self.position = mixer.music.get_pos() / 1000.0 + self._seek_offset
                else:
                    # Музыка не играет, но флаг is_playing ещё стоит и это не пауза —
                    # трек завершился сам. _was_busy отсекает паузу до старта и паузу.
                    if self._was_busy:
                        self.is_playing = False
                        self.is_paused = False
                        self.position = 0
                        ended_naturally = True
                        log_info("[PLAY] Трек завершен")
                        break
            time.sleep(0.5)

        # Уведомляем GUI о завершении трека (автопереход к следующему).
        # gen-проверка: если после естественного конца уже начали другой трек
        # (гонка «конец + ручной клик»), старый колбэк должен молчать.
        if ended_naturally and gen == self._gen and callable(getattr(self, "on_track_end", None)):
            try:
                self.on_track_end()
            except Exception as e:
                log_error("on_track_end", e)

    def pause(self):
        if not self.is_playing:
            return
        try:
            if self.is_paused:
                mixer.music.unpause()
                self.is_paused = False
                log_info("[PLAY] Возобновлено")
            else:
                mixer.music.pause()
                self.is_paused = True
                log_info("[PLAY] Пауза")
        except Exception as e:
            log_error("Pause", e)

    def stop(self):
        try:
            self._stop_progress.set()
            mixer.music.stop()
            mixer.music.unload()
            self.is_playing = False
            self.is_paused = False
            self.position = 0
            self._seek_offset = 0.0
            # Файл выгружен из микшера — его снова можно вытеснять из кэша (v1.3.20)
            self._unprotect_current()
            log_info("[PLAY] Остановлено")
        except Exception as e:
            log_error("Stop", e)

    def set_volume(self, vol):
        self.volume = max(0.0, min(1.0, vol))
        try:
            mixer.music.set_volume(self.volume)
        except Exception as e:
            log_error("Volume", e)

    def seek(self, pos_sec):
        try:
            if not self.is_playing:
                return
            new_pos = max(0.0, float(pos_sec))
            mixer.music.set_pos(new_pos)
            self._seek_offset = new_pos - (mixer.music.get_pos() / 1000.0)
            self.position = new_pos
            log_info(f"[PLAY] Перемотка на {new_pos:.1f} сек (offset={self._seek_offset:.2f})")
        except Exception as e:
            log_error("Seek", e)

    def get_position(self):
        """Точная позиция БЕЗ ожидания тика прогресс-потока (v1.3.19).

        Раньше UI читал self.position, который фоновый поток обновлял раз в
        0.5 сек — текст песни отставал до ~1 сек (0.5 поток + 0.5 тик UI).
        Пока музыка играет, mixer.music.get_pos() читается напрямую: это
        дешёвый вызов SDL (счётчик микшера), потокобезопасный как уже
        используемый в _track_progress; пауза его замораживает, поэтому при
        паузе/тишине возвращаем накопленное self.position."""
        if self.is_playing and not self.is_paused:
            try:
                if mixer.music.get_busy():
                    return max(0.0, mixer.music.get_pos() / 1000.0 + self._seek_offset)
            except Exception:
                pass
        return self.position

    def swap_eq_file(self, new_file):
        """Подмена файла на лету (смена EQ во время игры) С СОХРАНЕНИЕМ ПОЗИЦИИ.

        Раньше изменение EQ перезапускало трек с 0:00 — музыка обрывалась.
        Теперь: позиция читается точно, load+play(start=pos) продолжают с той
        же секунды, пауза сохраняется. Декодер SDL при play(start=) сам
        ставит стрим на нужный фрейм, get_pos() обнуляется — offset
        компенсирует, как после seek()."""
        if not new_file or not os.path.exists(new_file):
            return False
        pos = self.get_position()
        was_paused = self.is_paused
        try:
            mixer.music.stop()
            mixer.music.unload()
            mixer.music.load(new_file)
            mixer.music.play(start=pos)
            self._seek_offset = pos
            self.position = pos
            if was_paused:
                mixer.music.pause()
            self._current_file = new_file
            log_info(f"[EQ] Подмена файла на лету с {pos:.1f} сек (пауза={was_paused})")
            return True
        except Exception as e:
            log_error("EQ swap", e)
            return False

    def get_progress(self):
        # живая позиция (v1.3.19): перемотка ±10 с и прогресс-бар больше не
        # пляшут по 0.5-секундному устареванию фонового потока
        return self.get_position(), self.duration

    def get_progress_str(self):
        def fmt(s):
            m = int(s) // 60
            sec = int(s) % 60
            return f"{m}:{sec:02d}"
        # живая позиция: пока играет — без устаревания полсекундного потока
        return f"{fmt(self.get_position())} / {fmt(self.duration)}"

    def cleanup_all(self):
        try:
            self.stop()
            removed = 0
            total_mb = 0
            for f in os.listdir(self.cache_dir):
                fpath = os.path.join(self.cache_dir, f)
                if os.path.isfile(fpath):
                    size = os.path.getsize(fpath)
                    os.remove(fpath)
                    removed += 1
                    total_mb += size / (1024 * 1024)
            log_info(f"[CLEANUP] Удалено {removed} файлов ({total_mb:.1f} MB) из кэша")
            print(f"[AUDIO] Очистка кэша: удалено {removed} файлов ({total_mb:.1f} MB)")
        except Exception as e:
            log_error(f"[CLEANUP] Ошибка очистки кэша: {e}")

    def cleanup(self):
        self.stop()
        try:
            mixer.quit()
            pygame.quit()
        except:
            pass
        log_info("AudioPlayer очищен")
