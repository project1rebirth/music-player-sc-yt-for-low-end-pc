"""
Аудио плеер — скачивание с маскировкой + JSON-редирект + автоочистка старых файлов
"""
import os
import time
import threading
import json
import requests
import pygame
from pygame import mixer
from utils import log_info, log_error

MIN_SIZE = 1 * 1024 * 1024       # 1 MB для stream
CHUNK_SIZE = 4 * 1024 * 1024     # 4 MB chunk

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
        self._current_file = None  # Путь к текущему файлу для удаления

        self.cache_dir = os.path.join(os.path.dirname(__file__), "cache", "audio")
        os.makedirs(self.cache_dir, exist_ok=True)

        try:
            mixer.init(frequency=44100, size=-16, channels=2, buffer=1024)
            mixer.music.set_volume(self.volume)
            log_info("AudioPlayer инициализирован")
        except Exception as e:
            log_error("Ошибка инициализации pygame.mixer", e)
            raise

    def _cleanup_current_file(self):
        """Останавляет воспроизведение и удаляет текущий файл с диска."""
        try:
            self._stop_progress.set()
            mixer.music.stop()
            mixer.music.unload()
            self.is_playing = False
            self.is_paused = False
            self.position = 0
        except:
            pass

        if self._current_file and os.path.exists(self._current_file):
            try:
                size = os.path.getsize(self._current_file)
                os.remove(self._current_file)
                log_info(f"[CLEANUP] Удален старый файл: {os.path.basename(self._current_file)} ({size/1024/1024:.2f} MB)")
                print(f"[AUDIO] Удален старый файл: {os.path.basename(self._current_file)} ({size/1024/1024:.2f} MB)")
            except Exception as e:
                log_error(f"[CLEANUP] Ошибка удаления: {e}")
        self._current_file = None

    def play_file(self, file_path, track_info=None):
        """Воспроизводит локальный файл (webm/m4a/mp3/ogg). Удаляет старый перед стартом."""
        try:
            self._cleanup_current_file()
            if not file_path or not os.path.exists(file_path):
                log_error("[ERROR] Локальный файл не найден")
                return False

            self.current_track = track_info or {}
            fsize = os.path.getsize(file_path)

            if fsize < 100 * 1024:
                log_error(f"[ERROR] Локальный файл слишком мал ({fsize} байт)")
                return False

            self._current_file = file_path
            log_info(f"[PLAY] Локальный файл: {file_path} ({fsize/1024/1024:.2f} MB)")
            print(f"[AUDIO] Воспроизведение: {os.path.basename(file_path)} ({fsize/1024/1024:.2f} MB)")
            mixer.music.load(file_path)
            mixer.music.play()

            self.is_playing = True
            self.is_paused = False
            self.position = 0

            try:
                snd = mixer.Sound(file_path)
                self.duration = snd.get_length()
            except:
                self.duration = self.current_track.get("duration", 0) / 1000

            self._stop_progress.clear()
            self._progress_thread = threading.Thread(target=self._track_progress, daemon=True)
            self._progress_thread.start()

            log_info(f"[PLAY] ▶ {self.current_track.get('artist','')} - {self.current_track.get('title','')}")
            return True

        except Exception as e:
            log_error(f"[ERROR] {e}")
            print(f"[AUDIO] ОШИБКА: {e}")
            self.is_playing = False
            return False

    def play_url(self, url, track_info=None, progress_callback=None):
        """Синхронно: очистка старого -> скачивание -> валидация -> воспроизведение."""
        try:
            # === ШАГ 0: Удаляем старый файл ===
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
            else:
                headers = BROWSER_HEADERS

            filename = f"{source}_{tid}.mp3"
            file_path = os.path.join(self.cache_dir, filename)
            self._current_file = file_path

            # === ШАГ 1: Проверяем кэш ===
            if os.path.exists(file_path):
                fsize = os.path.getsize(file_path)
                if fsize >= MIN_SIZE:
                    log_info(f"[CACHE] {filename} ({fsize/1024/1024:.2f} MB)")
                else:
                    log_error(f"[CACHE] Битый файл ({fsize} байт), удаляем: {filename}")
                    os.remove(file_path)

            # === ШАГ 2: Скачиваем ===
            if not os.path.exists(file_path):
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
                    return False

                # === ОБРАБОТКА JSON-РЕДИРЕКТА (SoundCloud) ===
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
                            return False

                        resp.close()

                        print(f"[AUDIO] Второй запрос на реальный аудио-URL...")
                        resp = self._session.get(real_url, headers=headers, timeout=120, stream=True)

                        content_type = resp.headers.get("Content-Type", "").lower()
                        content_length = resp.headers.get("Content-Length")

                        print(f"[AUDIO] Второй ответ — HTTP: {resp.status_code}, Type: {content_type}, Length: {content_length}")
                        log_info(f"[DOWNLOAD] Второй запрос: HTTP {resp.status_code}, Type={content_type}")

                        if resp.status_code not in (200, 206):
                            log_error(f"[ERROR] Второй запрос вернул HTTP {resp.status_code}")
                            print(f"[AUDIO] ОШИБКА: Второй запрос HTTP {resp.status_code}")
                            return False

                    except Exception as e:
                        log_error(f"[ERROR] Ошибка парсинга JSON: {e}")
                        print(f"[AUDIO] ОШИБКА парсинга JSON: {e}")
                        return False

                # === ВАЛИДАЦИЯ Content-Type ===
                if any(bad in content_type for bad in ["text/html", "application/json", "text/plain", "text/javascript"]):
                    peek = resp.raw.read(500)
                    text_peek = peek.decode("utf-8", errors="replace")[:200]
                    log_error(f"[ERROR] Сервер вернул {content_type} вместо аудио!")
                    print(f"[AUDIO] ОШИБКА: Сервер вернул {content_type}, а не аудио!")
                    print(f"[AUDIO] Ответ: {text_peek}")
                    return False

                if content_length and int(content_length) < MIN_SIZE:
                    log_error(f"[ERROR] Content-Length={content_length} байт (< {MIN_SIZE}). Блокировка.")
                    print(f"[AUDIO] ОШИБКА: Content-Length слишком мал ({content_length} байт).")
                    return False

                # === Скачиваем на диск ===
                downloaded = 0
                with open(file_path, "wb") as f:
                    for chunk in resp.iter_content(chunk_size=CHUNK_SIZE):
                        if chunk:
                            f.write(chunk)
                            downloaded += len(chunk)
                            if progress_callback:
                                progress_callback(downloaded)

                # === Проверяем файл ===
                if not os.path.exists(file_path):
                    log_error("[ERROR] Файл не появился на диске")
                    return False

                actual_size = os.path.getsize(file_path)
                print(f"[AUDIO] На диске: {actual_size/1024/1024:.2f} MB ({actual_size:,} байт)")
                log_info(f"[SAVE] На диске: {actual_size/1024/1024:.2f} MB")

                if actual_size < MIN_SIZE:
                    log_error(f"[ERROR] Файл слишком мал ({actual_size} байт < {MIN_SIZE})")
                    print(f"[AUDIO] ОШИБКА: Файл слишком мал ({actual_size} байт). Удаляем.")
                    with open(file_path, "rb") as f:
                        diag = f.read(300)
                    print(f"[AUDIO] Содержимое: {diag[:200]}")
                    os.remove(file_path)
                    return False

                with open(file_path, "rb") as f:
                    header = f.read(10)
                if not self._is_mp3(header):
                    log_error(f"[ERROR] Не MP3. Header: {header[:10]}")
                    print(f"[AUDIO] ОШИБКА: Не MP3. Начало: {header[:50]}")
                    os.remove(file_path)
                    return False

                print(f"[AUDIO] ✅ Валидный MP3: {actual_size/1024/1024:.2f} MB")
                print(f"[AUDIO] === СКАЧИВАНИЕ ЗАВЕРШЕНО ===\n")

            # === ШАГ 3: Воспроизведение ===
            log_info(f"[PLAY] Загружаем: {file_path}")
            mixer.music.load(file_path)
            mixer.music.play()

            self.is_playing = True
            self.is_paused = False
            self.position = 0

            try:
                snd = mixer.Sound(file_path)
                self.duration = snd.get_length()
            except:
                self.duration = self.current_track.get("duration", 0) / 1000

            self._stop_progress.clear()
            self._progress_thread = threading.Thread(target=self._track_progress, daemon=True)
            self._progress_thread.start()

            log_info(f"[PLAY] ▶ {self.current_track.get('artist','')} - {self.current_track.get('title','')}")
            return True

        except Exception as e:
            log_error(f"[ERROR] {e}")
            print(f"[AUDIO] ОШИБКА: {e}")
            self.is_playing = False
            if 'file_path' in dir() and os.path.exists(file_path):
                try:
                    os.remove(file_path)
                except:
                    pass
            return False

    def _is_mp3(self, data):
        if len(data) < 3:
            return False
        if data[:3] == b"ID3":
            return True
        if data[0] == 0xFF and (data[1] & 0xE0) == 0xE0:
            return True
        return False

    def _track_progress(self):
        while not self._stop_progress.is_set():
            if self.is_playing and not self.is_paused:
                if mixer.music.get_busy():
                    self.position = mixer.music.get_pos() / 1000.0
                else:
                    if self.position > 0 and self.duration > 0 and self.position >= self.duration - 1:
                        self.is_playing = False
                        self.position = 0
                        log_info("[PLAY] Трек завершен")
                        break
            time.sleep(0.5)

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
            mixer.music.set_pos(max(0.0, float(pos_sec)))
            log_info("[PLAY] Перемотка")
        except Exception as e:
            log_error("Seek", e)

    def get_progress(self):
        return self.position, self.duration

    def get_progress_str(self):
        def fmt(s):
            m = int(s) // 60
            sec = int(s) % 60
            return f"{m}:{sec:02d}"
        return f"{fmt(self.position)} / {fmt(self.duration)}"

    def cleanup_all(self):
        """Удаляет ВСЕ аудиофайлы из кэша (при выходе из программы)."""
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
