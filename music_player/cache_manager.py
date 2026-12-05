"""
CacheManager — единый менеджер дискового кэша (v1.3.20).

Раньше limpieza кэша была раздроблена: utils.cleanup_cache() знала только
audio+covers (тексты песен cache/lyrics никогда не подрезались и не
учитывались в размере), лимит жёстко стоял константой MAX_CACHE_MB=500
(поле cache_limit_mb в config.json существовало, но никуда не подключалось),
а EQ/конверт-варианты трека (_eq*.mp3, _c.mp3) оставались в кэше сиротами
после вытеснения оригинала.

Теперь все три каталога живут в одном менеджере:
- LRU по mtime СРАЗУ по всем каталогам с общим бюджетом cache_limit_mb;
- играющий файл защищён от вытеснения (mixer.music читает файл с диска —
  удаление под ним ломает воспроизведение);
- вытеснение трека уносит и его варианты (EQ/конверт) — не копим сирот;
- stats() для статуса/настроек, clear() для кнопки «Очистить кэш»;
- потокобезопасно (воркеры скачивания зовут cleanup после каждой скачки)
  и дешево: полный проход по диску не чаще раза в 2 сек, размер каталога
  кэшируется на 30 сек (статус-бар спрашивает часто).

Low-end: один проход по нескольким сотням файлов — единицы мс; дебаунс и
кэш размера не дают плееру ходить по диску в простое.
"""
import os
import threading
import time
from pathlib import Path

from utils import AUDIO_CACHE, COVERS_CACHE, LYRICS_CACHE, log_info, log_error


def _as_path(d):
    """Каталоги принимаются и Path, и str (тесты подменяют DIRS строками)."""
    return d if isinstance(d, Path) else Path(d)

DEFAULT_LIMIT_MB = 500
MIN_LIMIT_MB = 50
MAX_LIMIT_MB = 5000

# Как часто можно запускать полный проход по кэшу (дебаунс после скачек)
SWEEP_INTERVAL_SEC = 2.0
# Как долго помним размеры каталогов (статус-бар и настройки спрашивают часто)
SIZE_TTL_SEC = 30.0


class CacheManager:
    """Учёт и вытеснение файлов кэша по всем каталогам сразу."""

    DIRS = {
        "audio": Path(AUDIO_CACHE),
        "covers": Path(COVERS_CACHE),
        "lyrics": Path(LYRICS_CACHE),
    }

    def __init__(self, limit_mb=DEFAULT_LIMIT_MB):
        self._lock = threading.Lock()
        self.limit_mb = self._clamp_limit(limit_mb)
        # Защита от вытеснения: имена файлов, нужные прямо сейчас
        # (играющий трек + его EQ/конверт-варианты).
        self._protected = set()
        # Кэш размеров по каталогам: {kind: (timestamp, bytes)}
        self._sizes = {}
        self._last_sweep = 0.0

    # ------------------------------------------------------------
    # Лимит
    # ------------------------------------------------------------
    @staticmethod
    def _clamp_limit(mb):
        try:
            mb = int(mb)
        except Exception:
            return DEFAULT_LIMIT_MB
        return max(MIN_LIMIT_MB, min(MAX_LIMIT_MB, mb))

    def set_limit(self, mb):
        mb = self._clamp_limit(mb)
        if mb != self.limit_mb:
            self.limit_mb = mb
            log_info(f"[CACHE] Лимит кэша: {mb} MB")

    # ------------------------------------------------------------
    # Защита играющего файла
    # ------------------------------------------------------------
    def protect(self, path):
        """Играющий файл (и любой его вариант) не должен вытесняться LRU."""
        if not path:
            return
        try:
            self._protected.add(os.path.abspath(path))
            # Варианты оригинала (_c.mp3, _eq*.mp3) защищаем тем же ходом
            for v in self._variants_of(os.path.abspath(path)):
                self._protected.add(v)
        except Exception:
            pass

    def unprotect_all(self):
        """Трек кончился/переключён — защита больше не нужна."""
        self._protected.clear()

    # ------------------------------------------------------------
    # Размеры
    # ------------------------------------------------------------
    def _dir_size(self, d):
        d = _as_path(d)
        total = 0
        try:
            for f in d.iterdir():
                try:
                    if f.is_file():
                        total += f.stat().st_size
                except OSError:
                    continue
        except FileNotFoundError:
            pass
        except Exception as e:
            log_error("CacheManager size", e)
        return total

    def dir_size_mb(self, kind, force=False):
        """Размер одного каталога кэша (MB) с кэшем на SIZE_TTL_SEC."""
        now = time.time()
        with self._lock:
            hit = self._sizes.get(kind)
            if not force and hit and now - hit[0] < SIZE_TTL_SEC:
                return round(hit[1] / (1024 * 1024), 1)
        d = self.DIRS.get(kind)
        total = self._dir_size(d) if d else 0
        with self._lock:
            self._sizes[kind] = (now, total)
        return round(total / (1024 * 1024), 1)

    def stats(self, force=False):
        """Разбивка по каталогам: {"audio": .., "covers": .., "lyrics": .., "total": ..}"""
        st = {k: self.dir_size_mb(k, force=force) for k in self.DIRS}
        st["total"] = round(sum(st.values()), 1)
        return st

    # ------------------------------------------------------------
    # Варианты трека (EQ/конверт)
    # ------------------------------------------------------------
    @staticmethod
    def _variants_of(path):
        """Все файлы-варианты данного трека в его каталоге.

        Семейство трека: soundcloud_123.mp3, soundcloud_123_c.mp3 (конверт),
        soundcloud_123_eq<bass..>_L.mp3 (EQ), soundcloud_123_c_eq<..>.mp3.
        Группа = все имена с тем же базовым стемом.
        """
        p = Path(path)
        stem = p.stem.split("_eq")[0]
        base = stem[:-2] if stem.endswith("_c") else stem
        out = []
        try:
            for f in p.parent.iterdir():
                if not f.is_file():
                    continue
                s = f.stem
                if s == base or s == f"{base}_c" or s.startswith(f"{base}_eq") \
                        or s.startswith(f"{base}_c_eq"):
                    if f != p:
                        out.append(str(f))
        except Exception:
            pass
        return out

    def remove_with_variants(self, path):
        """Удаляет файл вместе с EQ/конверт-вариантами. Возвращает байты освобождённого."""
        freed = 0
        try:
            p = Path(path)
            victims = [p] + [Path(v) for v in self._variants_of(p)]
            for v in victims:
                try:
                    if v.exists():
                        freed += v.stat().st_size
                        v.unlink()
                except OSError:
                    pass
        except Exception as e:
            log_error("CacheManager remove", e)
        return freed

    # ------------------------------------------------------------
    # LRU-вытеснение
    # ------------------------------------------------------------
    def cleanup(self, force=False):
        """Подрезает кэш до лимита, LRU по mtime по всем каталогам сразу.

        Дебаунс: после каждой скачки воркер зовёт cleanup() — полный проход
        не чаще SWEEP_INTERVAL_SEC. force=True — игнорировать дебаунс
        (кнопка «Сохранить» в настройках, сменился лимит).
        """
        now = time.time()
        with self._lock:
            if not force and now - self._last_sweep < SWEEP_INTERVAL_SEC:
                return
            self._last_sweep = now

        limit = self.limit_mb * 1024 * 1024
        files = []  # (mtime, size, path)
        for d in self.DIRS.values():
            d = _as_path(d)
            try:
                for f in d.iterdir():
                    try:
                        if f.is_file():
                            st = f.stat()
                            files.append((st.st_mtime, st.st_size, f))
                    except OSError:
                        continue
            except FileNotFoundError:
                continue
            except Exception as e:
                log_error("CacheManager sweep", e)
                continue

        total = sum(s for _, s, _ in files)
        if total <= limit:
            return

        files.sort()  # самые старые — первыми
        freed = 0
        for mtime, size, f in files:
            if total - freed <= limit:
                break
            apath = str(f)
            if apath in self._protected:
                continue  # играющий трек и его варианты не трогаем
            freed += self.remove_with_variants(apath)
        with self._lock:
            self._sizes = {}  # размеры устарели
        if freed:
            log_info(f"[CACHE] LRU-подрезка: освобождено {freed / (1024 * 1024):.1f} MB")

    # ------------------------------------------------------------
    # Полная очистка
    # ------------------------------------------------------------
    def clear(self, kind=None):
        """Очистить кэш: kind=None — все каталоги, иначе один.

        Играющие файлы защищены — их нельзя потереть из-под плеера.
        Возвращает освобождённые MB."""
        kinds = [kind] if kind else list(self.DIRS)
        freed = 0
        for k in kinds:
            d = self.DIRS.get(k)
            if not d:
                continue
            d = _as_path(d)
            for f in d.iterdir():
                try:
                    if not f.is_file():
                        continue
                    if str(f) in self._protected:
                        continue
                    freed += f.stat().st_size
                    f.unlink()
                except OSError:
                    continue
                except Exception as e:
                    log_error("CacheManager clear", e)
        with self._lock:
            self._sizes = {}
        mb = round(freed / (1024 * 1024), 1)
        log_info(f"[CACHE] Очистка ({kinds}): освобождено {mb} MB")
        return mb


# ЕДИНСТВЕННЫЙ экземпляр на процесс — как COLORS в themes.py.
# utils.py отдаёт его всем (audio_player, main, настройки), чтобы лимит
# менялся в одном месте и защиты играющего файла были общими.
cache_manager = CacheManager()
