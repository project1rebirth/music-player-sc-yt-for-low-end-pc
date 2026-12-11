"""
Менеджер избранных треков. Хранение в JSON с резервным копированием.

v1.3.28 (исправление):
  - ФАЙЛ ЖИВЁТ В APP_DIR (рядом с config.json/player.log), а не рядом с кодом.
    Раньше путь строился от __file__: в переносимой сборке (PyInstaller, v1.3.24+)
    это каталог _internal/ или временный _MEIxxxx — избранное либо пропадало при
    обновлении сборки, либо вообще не переживало перезапуск. Тот же баг был в
    history.py. Старые файлы из прежнего места автоматически переносятся.
  - Битые/старые записи больше не роняют вкладку: при загрузке каждая запись
    нормализуется (недостающие поля -> дефолты), записи без id отбрасываются.
  - add() сохраняет artist_id (профиль артиста) и stream_url (HearThis) —
    раньше эти поля отбрасывались.
"""
import os
import json
import shutil
import threading

from utils import APP_DIR, log_info, log_error

FAVORITES_FILE = os.path.join(str(APP_DIR), "favorites.json")
FAVORITES_BACKUP = os.path.join(str(APP_DIR), "favorites.json.bak")
# Дефолтное место хранилища — для охраны миграции (кастомные пути тестов
# миграцию не получают, чтобы чужие данные не подмешивались).
_DEFAULT_FILE = FAVORITES_FILE
# Прежнее место хранения (рядом с кодом) — для миграции старых данных.
_LEGACY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "favorites.json")
_LEGACY_BACKUP = _LEGACY_FILE + ".bak"

# Поля, которые разрешено сохранять у трека (всё лишнее отбрасывается —
# держим файл компактным, но не теряем данные, нужные для воспроизведения).
_KEEP_FIELDS = ("title", "artist", "album", "genre", "year", "duration",
                "duration_str", "artwork_url", "url", "preview_url",
                "stream_url", "artist_id")


def _normalize(entry):
    """Приводит запись избранного к каноническому виду. None = запись битая.

    Раньше валидацией была проверка «есть id и source», а вкладка Избранное
    читала title/artist/duration_str напрямую — запись без этих полей (старая
    версия плеера или ручная правка JSON) валилась KeyError'ом и ломала
    весь список. Теперь канонический вид гарантируется при каждой загрузке.
    Тип id сохраняется как есть (int/str) — не ломаем сравнения с треками.
    """
    if not isinstance(entry, dict):
        return None
    tid = entry.get("id")
    if tid is None or str(tid).strip() == "":
        return None
    clean = {"id": tid, "source": str(entry.get("source") or "unknown")}
    for field in _KEEP_FIELDS:
        val = entry.get(field)
        if field == "artist_id":
            # artist_id может быть числом/строкой — сохраняем как есть, но не None
            if val:
                clean[field] = val
            continue
        if isinstance(val, (int, float)):
            clean[field] = val
        elif val:
            clean[field] = val
    clean.setdefault("title", "Unknown")
    clean.setdefault("artist", "Unknown")
    clean.setdefault("duration_str", "0:00")
    return clean


class FavoritesManager:
    def __init__(self):
        self._tracks = []
        self._lock = threading.Lock()
        self._migrate_legacy()
        self._load()

    @staticmethod
    def _key(track):
        """Ключ дедупа: (id, source) в строковом виде — id у источников бывает
        int и str, JSON сохраняет/возвращает как есть, сравнение по str()
        защищает от ложных дублей избранного."""
        return (str((track or {}).get("id")), str((track or {}).get("source")))

    def _migrate_legacy(self):
        """Перенос избранного из старого места (рядом с кодом) в APP_DIR.
        Только для ХРАНИЛИЩА ПРИЛОЖЕНИЯ (FAVORITES_FILE == дефолт): кастомные
        пути (тесты) миграцию не получают. Актуально для перехода с версий
        < 1.3.28; в portable-сборке старое место — каталог сборки (one-dir
        _internal), там файлы терялись."""
        try:
            if os.path.abspath(FAVORITES_FILE) != os.path.abspath(_DEFAULT_FILE):
                return
            legacy = os.path.abspath(_LEGACY_FILE)
            new = os.path.abspath(FAVORITES_FILE)
            if legacy != new and os.path.exists(legacy) and not os.path.exists(new):
                shutil.copy2(legacy, new)
                log_info("Избранное перенесено в новое место: " + new)
            legacy_b = os.path.abspath(_LEGACY_BACKUP)
            new_b = os.path.abspath(FAVORITES_BACKUP)
            if legacy_b != new_b and os.path.exists(legacy_b) and not os.path.exists(new_b):
                shutil.copy2(legacy_b, new_b)
        except Exception as e:
            log_error("Миграция избранного", e)

    def _load(self):
        """Загружает избранное из JSON с fallback на бэкап."""
        sources = [(FAVORITES_FILE, "основной"), (FAVORITES_BACKUP, "бэкап")]
        for path, label in sources:
            if os.path.exists(path):
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    if isinstance(data, list):
                        # Валидация + нормализация структуры: битые записи
                        # отбрасываются, старые — достраиваются до канона.
                        valid = []
                        for t in data:
                            clean = _normalize(t)
                            if clean:
                                valid.append(clean)
                        dropped = len(data) - len(valid)
                        self._tracks = valid
                        log_info(f"Избранное загружено ({label}): {len(self._tracks)} треков"
                                 + (f", битых отброшено: {dropped}" if dropped else ""))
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
        """Сохраняет с атомарной записью и бэкапом (бэкап создаётся и при
        самой первой записи — раньше он появлялся только со второго раза)."""
        with self._lock:
            try:
                # Сначала сохраняем во временный файл
                tmp = FAVORITES_FILE + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(self._tracks, f, indent=2, ensure_ascii=False)
                # Копируем текущий в бэкап (или делаем первый бэкап из нового)
                if os.path.exists(FAVORITES_FILE):
                    shutil.copy2(FAVORITES_FILE, FAVORITES_BACKUP)
                else:
                    shutil.copy2(tmp, FAVORITES_BACKUP)
                # Атомарно перемещаем
                os.replace(tmp, FAVORITES_FILE)
                log_info(f"Избранное сохранено: {len(self._tracks)} треков")
            except Exception as e:
                log_error("Ошибка сохранения избранного", e)

    def add(self, track):
        """Добавляет трек в избранное. Возвращает True если добавлен."""
        if not isinstance(track, dict) or not track.get("id"):
            return False
        clean = _normalize(track)
        if not clean:
            return False
        with self._lock:
            k = self._key(clean)
            for t in self._tracks:
                if self._key(t) == k:
                    return False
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
        k = self._key(track)
        with self._lock:
            for i, t in enumerate(self._tracks):
                if self._key(t) == k:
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
        k = self._key(track)
        with self._lock:
            for t in self._tracks:
                if self._key(t) == k:
                    return True
            return False

    def clear(self):
        with self._lock:
            self._tracks = []
        self.save()
