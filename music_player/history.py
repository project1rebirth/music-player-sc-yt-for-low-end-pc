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
        self._backup = str(path) + ".bak"   # v1.3.30: бэкап РЯДОМ с файлом истории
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
        # v1.3.30-фикс: добавлен fallback на .bak — история была единственным
        # из трёх менеджеров без бэкапа и при повреждении JSON обнулялась
        # целиком (а это семена/исключения ленты рекомендаций).
        sources = [(self._path, "основной"), (self._backup, "бэкап")]
        for path, label in sources:
            if not os.path.exists(path):
                continue
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list):
                    self._tracks = [t for t in data
                                    if isinstance(t, dict) and "id" in t and "source" in t]
                    log_info(f"История загружена ({label}): {len(self._tracks)} треков")
                    if label == "бэкап" and os.path.exists(self._path):
                        import shutil
                        shutil.copy2(self._backup, self._path)
                        log_info("Восстановлен history.json из бэкапа")
                    return
                log_error(f"История ({label}): неверный формат данных")
            except json.JSONDecodeError as e:
                log_error(f"История ({label}): повреждённый JSON — {e}")
            except Exception as e:
                log_error(f"Ошибка загрузки истории ({label})", e)
        self._tracks = []

    def save(self):
        # v1.3.30-фикс: вся запись под self._lock. Раньше под замком был только
        # снимок, а файл писался вне lock'а в ОБЩИЙ .tmp — два параллельных
        # save() (быстрое переключение треков / add из worker + clear из UI)
        # писали один файл одновременно, и os.replace публиковал битый JSON.
        # Плюс создаётся .bak — по образцу favorites_manager.
        with self._lock:
            try:
                tmp = self._path + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(self._tracks, f, indent=1, ensure_ascii=False)
                if os.path.exists(self._path):
                    import shutil
                    shutil.copy2(self._path, self._backup)
                else:
                    import shutil
                    shutil.copy2(tmp, self._backup)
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
