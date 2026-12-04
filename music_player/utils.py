"""
Утилиты: логирование, кэш, настройки, универсальная загрузка картинок
"""
import os
import json
import time
import logging
import hashlib
import urllib.request
from pathlib import Path

APP_DIR = Path(__file__).parent
CACHE_DIR = APP_DIR / "cache"
COVERS_CACHE = CACHE_DIR / "covers"
AUDIO_CACHE = CACHE_DIR / "audio"
LYRICS_CACHE = CACHE_DIR / "lyrics"   # тексты песен (.json) — v1.3.18
CONFIG_FILE = APP_DIR / "config.json"
LOG_FILE = APP_DIR / "player.log"

MAX_CACHE_MB = 500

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
            "lyrics_open": False     # панель «Текст песни» открыта при старте
        },
        "volume": 0.7,
        "cache_limit_mb": 500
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
    save_config(defaults)
    return defaults

def save_config(cfg):
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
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
        with open(path, mode, encoding="utf-8" if mode == "w" else None) as f:
            f.write(data)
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

def cleanup_cache():
    try:
        total = 0
        files = []
        for subdir in [COVERS_CACHE, AUDIO_CACHE]:
            for f in subdir.iterdir():
                if f.is_file():
                    size = f.stat().st_size
                    total += size
                    files.append((f.stat().st_mtime, size, f))
        limit = MAX_CACHE_MB * 1024 * 1024
        if total > limit:
            files.sort()
            for mtime, size, f in files:
                if total <= limit:
                    break
                try:
                    f.unlink()
                    total -= size
                    log_info(f"Удален из кэша: {f.name}")
                except:
                    pass
    except Exception as e:
        log_error("Ошибка очистки кэша", e)

# Кэш размера кэша на диске: статус-бар спрашивает его часто, а полный проход
# по сотням файлов кэша — лишний дисковый I/O (на low-end с HDD это заметно).
# Обновляем не чаще раза в 30 сек, после скачивания кэш и так подрезается.
_SIZE_CACHE = {"t": 0.0, "v": 0.0}


def get_cache_size_mb():
    now = time.time()
    if now - _SIZE_CACHE["t"] < 30:
        return _SIZE_CACHE["v"]
    total = 0
    for subdir in [COVERS_CACHE, AUDIO_CACHE]:
        try:
            for f in subdir.iterdir():
                if f.is_file():
                    total += f.stat().st_size
        except Exception:
            pass
    _SIZE_CACHE["t"] = now
    _SIZE_CACHE["v"] = round(total / (1024 * 1024), 1)
    return _SIZE_CACHE["v"]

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
