"""
Менеджер избранных треков. Хранение в JSON с резервным копированием.
"""
import os
import json
import shutil
import threading
from utils import log_info, log_error

FAVORITES_FILE = os.path.join(os.path.dirname(__file__), "favorites.json")
FAVORITES_BACKUP = os.path.join(os.path.dirname(__file__), "favorites.json.bak")


class FavoritesManager:
    def __init__(self):
        self._tracks = []
        self._lock = threading.Lock()
        self._load()

    def _load(self):
        """Загружает избранное из JSON с fallback на бэкап."""
        sources = [(FAVORITES_FILE, "основной"), (FAVORITES_BACKUP, "бэкап")]
        for path, label in sources:
            if os.path.exists(path):
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    if isinstance(data, list):
                        # Валидация структуры
                        valid = []
                        for t in data:
                            if isinstance(t, dict) and "id" in t and "source" in t:
                                valid.append(t)
                        self._tracks = valid
                        log_info(f"Избранное загружено ({label}): {len(self._tracks)} треков")
                        if label == "бэкап" and os.path.exists(FAVORITES_FILE):
                            # Восстанавливаем основной файл из бэкапа
                            shutil.copy2(FAVORITES_BACKUP, FAVORITES_FILE)
                            log_info("Восстановлен основной favorites.json из бэкапа")
                        return
                    else:
                        log_error(f"Избранное ({label}): неверный формат данных")
                except json.JSONDecodeError as e:
                    log_error(f"Избранное ({label}): повреждённый JSON — {e}")
                except Exception as e:
                    log_error(f"Ошибка загрузки избранного ({label})", e)
        self._tracks = []
        log_info("Избранное: новый пустой список")

    def save(self):
        """Сохраняет с атомарной записью и бэкапом."""
        with self._lock:
            try:
                # Сначала сохраняем во временный файл
                tmp = FAVORITES_FILE + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(self._tracks, f, indent=2, ensure_ascii=False)
                # Копируем текущий в бэкап
                if os.path.exists(FAVORITES_FILE):
                    shutil.copy2(FAVORITES_FILE, FAVORITES_BACKUP)
                # Атомарно перемещаем
                os.replace(tmp, FAVORITES_FILE)
                log_info(f"Избранное сохранено: {len(self._tracks)} треков")
            except Exception as e:
                log_error("Ошибка сохранения избранного", e)

    def add(self, track):
        """Добавляет трек в избранное. Возвращает True если добавлен."""
        with self._lock:
            for t in self._tracks:
                if t.get("id") == track.get("id") and t.get("source") == track.get("source"):
                    return False
            clean = {
                "id": track.get("id"),
                "title": track.get("title", "Unknown"),
                "artist": track.get("artist", "Unknown"),
                "album": track.get("album", ""),
                # Метаданные источника больше не отбрасываются при сохранении
                "genre": track.get("genre", ""),
                "year": track.get("year", ""),
                "duration": track.get("duration", 0),
                "duration_str": track.get("duration_str", "0:00"),
                "artwork_url": track.get("artwork_url", ""),
                "source": track.get("source", "unknown"),
            }
            if track.get("url"):
                clean["url"] = track["url"]
            if track.get("preview_url"):
                clean["preview_url"] = track["preview_url"]
            self._tracks.append(clean)
        self.save()
        return True

    def remove(self, idx):
        removed = False
        with self._lock:
            if 0 <= idx < len(self._tracks):
                self._tracks.pop(idx)
                removed = True
        if removed:
            self.save()
        return removed

    def remove_by_track(self, track):
        removed = False
        with self._lock:
            for i, t in enumerate(self._tracks):
                if t.get("id") == track.get("id") and t.get("source") == track.get("source"):
                    self._tracks.pop(i)
                    removed = True
                    break
        # save() ВНЕ lock'а: save тоже берёт self._lock — вызов внутри
        # with-блока мёртвой блокировкой вешал весь UI (не-реентерабельный
        # threading.Lock), удаление из избранного замораживало плеер навсегда.
        if removed:
            self.save()
        return removed

    def get_all(self):
        with self._lock:
            return list(self._tracks)

    def is_favorite(self, track):
        with self._lock:
            for t in self._tracks:
                if t.get("id") == track.get("id") and t.get("source") == track.get("source"):
                    return True
            return False

    def clear(self):
        with self._lock:
            self._tracks = []
        self.save()
