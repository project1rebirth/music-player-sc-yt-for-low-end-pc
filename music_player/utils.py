"""
Утилиты: логирование, кэш, настройки, универсальная загрузка картинок
"""
import os
import sys
import json
import shutil
import logging
import hashlib
import urllib.request
from pathlib import Path

# v1.3.24: в переносимой сборке (PyInstaller) config.json / player.log / cache/
# создаются рядом с LRed.exe (sys.executable) — портативную папку можно
# целиком носить на флешке. При обычном запуске из исходников всё по-прежнему
# рядом с кодом.
if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).parent
else:
    APP_DIR = Path(__file__).parent

CACHE_DIR = APP_DIR / "cache"
COVERS_CACHE = CACHE_DIR / "covers"
AUDIO_CACHE = CACHE_DIR / "audio"
LYRICS_CACHE = CACHE_DIR / "lyrics"   # тексты песен (.json) — v1.3.18
CONFIG_FILE = APP_DIR / "config.json"
LOG_FILE = APP_DIR / "player.log"

MAX_CACHE_MB = 500  # дефолт лимита (фактический лимит живёт в config.cache_limit_mb
                    # и обслуживается CacheManager из cache_manager.py — v1.3.20)

# Sentinel: загрузка отменена (пользователь выбрал другой трек).
# Живёт здесь, чтобы audio_player и youtube_api использовали один и тот же.
CANCELLED = "cancelled"

for d in [CACHE_DIR, COVERS_CACHE, AUDIO_CACHE, LYRICS_CACHE]:
    d.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("music_player")

def log_error(msg, exc=None):
    if exc:
        logger.error(f"{msg}: {exc}")
    else:
        logger.error(msg)

def log_info(msg):
    logger.info(msg)

def load_config():
    defaults = {
        "soundcloud": {"client_id": None},
        "metadata": {
            "source": "auto"   # auto | deezer | itunes | musicbrainz | off
        },
        "queue": {
            "loop": True,             # зацикливать список по кругу
            "repeat_one": False,      # 🔁 повтор текущего трека (v1.3.23)
            "recommend_on_end": True, # рекомендации, когда список закончился
            "fallback_enabled": True, # автопереход при ошибке трека
            "fallback_limit": 6       # макс. попыток подряд
        },
        "youtube": {
            "allow_explicit": False,  # разрешить треки 18+ (обход age-gate)
            "cookies": ""             # браузер (chrome/firefox/edge) или путь к cookies.txt
        },
        "ui": {
            "icon_mode": "emoji",    # emoji | plain
            "theme": "dark",         # ключ темы из themes.THEMES
            "layout": "default",     # v1.3.32: вид интерфейса default|spotify|nuclear (старые classic|compact|mini мигрируют)
            "lyrics_open": False     # панель «Текст песни» открыта при старте
        },
        "volume": 0.7,
        "cache_limit_mb": 500,
        # Возобновление (v1.3.29): последний игравший трек сохраняется при выходе,
        # при следующем запуске ▶ продолжает с сохранённой секунды. last — данные
        # времени исполнения (трек+позиция), в defaults их нет сознательно.
        "playback": {
            "resume": True
        },
        # Кэш (v1.3.20): по умолчанию аудио-кэш переживает перезапуск —
        # повтор избранного/свежих треков мгновенный даже после закрытия плеера.
        "cache": {
            "keep_audio_on_exit": True
        },
        # Мастер первого запуска (v1.3.20): False = показать окно настройки
        # (тема -> язык -> остальное). Записывается в True после завершения.
        "setup_done": False
    }
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            for key, val in defaults.items():
                if key not in cfg:
                    cfg[key] = val
                elif isinstance(val, dict):
                    for k, v in val.items():
                        if k not in cfg[key]:
                            cfg[key][k] = v
            return cfg
        except Exception as e:
            log_error("Ошибка загрузки конфига", e)
            # v1.3.30-фикс: битый config.json больше не затирается дефолтами.
            # Раньше сюда падали при прерванной записи (kill/сбой питания) и
            # settings пользователя (тема, cookies SoundCloud, громкость,
            # resume) молча уничтожались. Пробуем бэкап, дефолты — лишь если
            # и бэкап не читается.
            backup = Path(str(CONFIG_FILE) + ".bak")
            if backup.exists():
                try:
                    with open(backup, "r", encoding="utf-8") as f:
                        cfg = json.load(f)
                    log_info("Конфиг восстановлен из бэкапа")
                    for key, val in defaults.items():
                        if key not in cfg:
                            cfg[key] = val
                        elif isinstance(val, dict):
                            for k, v in val.items():
                                if k not in cfg[key]:
                                    cfg[key][k] = v
                    save_config(cfg)
                    return cfg
                except Exception as e2:
                    log_error("Бэкап конфига тоже повреждён", e2)
    save_config(defaults)
    return defaults

def save_config(cfg):
    # v1.3.30-фикс: атомарная запись (tmp + os.replace) + бэкап — по образцу
    # favorites_manager. Прежняя прямая open(..., "w") при сбое посреди записи
    # оставляла битый JSON, а load_config затем затирал настройки дефолтами.
    try:
        tmp = Path(str(CONFIG_FILE) + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
        if CONFIG_FILE.exists():
            shutil.copy2(str(CONFIG_FILE), str(CONFIG_FILE) + ".bak")
        else:
            # Бэкап и при самой первой записи — как в favorites_manager
            shutil.copy2(str(tmp), str(CONFIG_FILE) + ".bak")
        os.replace(str(tmp), str(CONFIG_FILE))
    except Exception as e:
        log_error("Ошибка сохранения конфига", e)

def get_cache_path(url, subdir="covers"):
    h = hashlib.md5(url.encode()).hexdigest()
    ext = ".jpg" if subdir == "covers" else ".mp3"
    return CACHE_DIR / subdir / f"{h}{ext}"

def cache_exists(url, subdir="covers"):
    return get_cache_path(url, subdir).exists()

def save_to_cache(url, data, subdir="covers"):
    path = get_cache_path(url, subdir)
    try:
        mode = "wb" if isinstance(data, bytes) else "w"
        # v1.3.30-фикс: атомарная запись (tmp + os.replace). Прежние два потока
        # могли писать один файл параллельно — рваный файл оставался в кэше
        # навсегда (cache_exists() дальше говорил «есть» и не перекачивал).
        tmp = path.with_suffix(path.suffix + ".tmp")
        with open(tmp, mode, encoding="utf-8" if mode == "w" else None) as f:
            f.write(data)
        os.replace(str(tmp), str(path))
        cleanup_cache()
        return str(path)
    except Exception as e:
        log_error(f"Ошибка кэширования {url}", e)
        return None

def load_from_cache(url, subdir="covers", binary=True):
    path = get_cache_path(url, subdir)
    if not path.exists():
        return None
    try:
        mode = "rb" if binary else "r"
        with open(path, mode, encoding="utf-8" if not binary else None) as f:
            return f.read()
    except Exception as e:
        log_error(f"Ошибка чтения кэша {url}", e)
        return None

# Ленивые обёртки над CacheManager (v1.3.20): единый учёт audio+covers+lyrics,
# лимит из config.cache_limit_mb, защита играющего файла, удаление EQ-вариантов.
# Импорт внутри функций — cache_manager.py импортирует константы отсюда,
# обратный импорт на верхнем уровне дал бы цикл.

def get_cache_manager():
    from cache_manager import cache_manager
    return cache_manager


def sync_cache_limit_from_config(cfg=None):
    """Прочитать cache_limit_mb из конфига в менеджер. Зовётся при старте и
    после сохранения настроек. Возвращает текущий лимит."""
    try:
        cm = get_cache_manager()
        cm.set_limit((cfg or load_config()).get("cache_limit_mb", MAX_CACHE_MB))
        return cm.limit_mb
    except Exception as e:
        log_error("cache limit sync", e)
        return MAX_CACHE_MB


def cleanup_cache():
    """LRU-подрезка кэша до лимита (совместимая обёртка — зовётся из
    audio_player после каждой скачки)."""
    try:
        get_cache_manager().cleanup()
    except Exception as e:
        log_error("Ошибка очистки кэша", e)


# Кэш размера кэша на диске: статус-бар спрашивает его часто, а полный проход
# по сотням файлов кэша — лишний дисковый I/O (на low-end с HDD это заметно).
# Обновляем не чаще раза в 30 сек, после скачивания кэш и так подрезается.


def get_cache_size_mb():
    """Суммарный размер кэша (audio+covers+lyrics) в MB — теперь через
    CacheManager, который кэширует размеры каталогов на 30 сек."""
    try:
        return get_cache_manager().stats()["total"]
    except Exception as e:
        log_error("cache size", e)
        return 0.0

def download_image_urllib(url, save_path, timeout=10):
    if not url:
        return False
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            with open(save_path, "wb") as f:
                f.write(resp.read())
        return True
    except Exception as e:
        log_error(f"Ошибка загрузки изображения {url}", e)
        return False
