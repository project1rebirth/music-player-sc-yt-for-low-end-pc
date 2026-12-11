"""
История прослушиваний (v1.3.22): недавние треки в JSON.

Зачем: лента рекомендаций v1.3.21 строила «похожее» только по избранным
(последние 3) — если избранное старое или случайное, лента выглядит странно.
Теперь семенами служат и свежие прослушивания, а всё уже услышанное/избранное
исключается из ленты — фид свежее и без повторов.

Инварианты:
  - кап 100 записей (новейшие первыми), дедуп по (source, id): повторное
    прослушивание поднимает трек наверх, а не дублирует;
  - атомарная запись (tmp + os.replace) — смерть процесса не оставит битый JSON;
  - файл бит/пустой -> начинаем с пустой истории (не краш);
  - запись add() потокобезопасна (зовётся из worker-потока воспроизведения).
"""
import os
import json
import threading

from utils import APP_DIR, log_info, log_error

# v1.3.28: файл в APP_DIR (рядом с config.json), а не от __file__ — в
# переносимой сборке __file__ указывает внутрь _internal/_MEIxxxx и история
# терялась при перезапуске/обновлении. Старые файлы переносятся автоматически.
HISTORY_FILE = os.path.join(str(APP_DIR), "history.json")
HISTORY_CAP = 100
# Прежнее место (рядом с кодом) — для миграции данных версий < 1.3.28.
_LEGACY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "history.json")


class HistoryManager:
    def __init__(self, path=HISTORY_FILE, cap=HISTORY_CAP):
        self._path = path
        self._cap = max(1, int(cap))
        self._tracks = []
        self._lock = threading.Lock()
        self._migrate_legacy(path)
        self._load()

    def _migrate_legacy(self, path):
        """Перенос history.json из старого места (рядом с кодом) в APP_DIR.
        Только для ХРАНИЛИЩА ПРИЛОЖЕНИЯ (дефолтный путь): кастомные пути
        (тесты) миграцию не получают, чтобы чужие данные не подмешивались."""
        try:
            if os.path.abspath(str(path)) != os.path.abspath(HISTORY_FILE):
                return
            legacy = os.path.abspath(_LEGACY_FILE)
            new = os.path.abspath(str(path))
            if legacy != new and os.path.exists(legacy) and not os.path.exists(new):
                import shutil
                shutil.copy2(legacy, new)
                log_info("История перенесена в новое место: " + new)
        except Exception as e:
            log_error("Миграция истории", e)

    # ---------- данные ----------

    def _load(self):
        if os.path.exists(self._path):
            try:
                with open(self._path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list):
                    self._tracks = [t for t in data
                                    if isinstance(t, dict) and "id" in t and "source" in t]
                    log_info(f"История загружена: {len(self._tracks)} треков")
                    return
                log_error("История: неверный формат данных")
            except json.JSONDecodeError as e:
                log_error(f"История: повреждённый JSON — {e}")
            except Exception as e:
                log_error("Ошибка загрузки истории", e)
        self._tracks = []

    def save(self):
        with self._lock:
            snapshot = list(self._tracks)
        try:
            tmp = self._path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(snapshot, f, indent=1, ensure_ascii=False)
            os.replace(tmp, self._path)
        except Exception as e:
            log_error("Ошибка сохранения истории", e)

    # ---------- операции ----------

    @staticmethod
    def _key(track):
        return (str(track.get("source")), str(track.get("id")))

    def add(self, track):
        """Запомнить прослушивание: наверх списка, без дублей, с капом."""
        if not isinstance(track, dict) or not track.get("id") or not track.get("source"):
            return False
        with self._lock:
            k = self._key(track)
            self._tracks = [t for t in self._tracks if self._key(t) != k]
            self._tracks.insert(0, track)
            if len(self._tracks) > self._cap:
                self._tracks = self._tracks[:self._cap]
        self.save()
        return True

    def get_all(self):
        with self._lock:
            return list(self._tracks)

    def get_recent(self, n):
        with self._lock:
            return list(self._tracks[:max(0, int(n))])

    def keys(self):
        """Множество (source, id) — для исключения истории из ленты."""
        with self._lock:
            return {self._key(t) for t in self._tracks}

    def __len__(self):
        with self._lock:
            return len(self._tracks)

    def clear(self):
        with self._lock:
            self._tracks = []
        self.save()
