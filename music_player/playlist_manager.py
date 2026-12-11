"""
Менеджер плейлистов (v1.3.28): хранение импортированных и ручных плейлистов.

Файл playlists.json (+ .bak) в APP_DIR — рядом с config.json (в portable-
сборке это рядом с exe, переживает перезапуск и обновление).

Формат плейлиста:
  {
    "id": "pl_1699...",                 — уникальный ключ
    "name": "Мой плейлист",             — имя (из сервиса/файла или заданное)
    "source": "spotify",                — откуда импортирован
    "source_url": "https://...",        — исходная ссылка (если есть)
    "created": 1699...,                 — время создания (unix)
    "entries": [                        — пункты плейлиста
      {
        "artist": "Artist", "title": "Track",
        "duration": 210000, "duration_str": "3:30",
        "origin_url": "...",            — ссылка из сервиса (если была)
        "matched": {...} | None,        — подобранный трек плеера (для игры)
      }
    ]
  }

Инварианты (как в favorites/history):
  - атомарная запись (tmp + os.replace), бэкап;
  - битый/чужой формат -> пустой список плейлистов (не краш);
  - потокобезопасность (match-воркеры пишут matched из фонового потока);
  - капы: MAX_PLAYLISTS и MAX_ENTRIES — флешка низкофонного ПК не забивается.
"""
import os
import json
import time
import shutil
import threading

from utils import APP_DIR, log_info, log_error

PLAYLISTS_FILE = os.path.join(str(APP_DIR), "playlists.json")
PLAYLISTS_BACKUP = os.path.join(str(APP_DIR), "playlists.json.bak")

MAX_PLAYLISTS = 50
MAX_ENTRIES = 500

# Сервисы импорта, которые понимает вкладка (для подсказки в диалоге)
IMPORT_SOURCES = ("spotify", "youtube", "deezer", "file", "text", "manual")


def _norm_entry(e):
    """Пункт плейлиста -> канонический вид. None = битый пункт."""
    if not isinstance(e, dict):
        return None
    title = str(e.get("title") or "").strip()
    if not title:
        return None
    entry = {
        "artist": str(e.get("artist") or "").strip(),
        "title": title,
        "duration": int(e.get("duration") or 0),
        "duration_str": str(e.get("duration_str") or ""),
        "origin_url": str(e.get("origin_url") or ""),
        "matched": e.get("matched") if isinstance(e.get("matched"), dict) else None,
    }
    if not entry["duration_str"] and entry["duration"]:
        s = max(0, int(entry["duration"] / 1000))
        entry["duration_str"] = f"{s // 60}:{s % 60:02d}"
    # локальные файлы (M3U/XSPF) и интернет-стримы играются без подбора —
    # эти флаги обязаны переживать сохранение
    if e.get("local_path"):
        entry["local_path"] = str(e["local_path"])
    if e.get("stream"):
        entry["stream"] = True
    return entry


def _norm_playlist(p):
    """Плейлист -> канонический вид. None = битый плейлист."""
    if not isinstance(p, dict):
        return None
    name = str(p.get("name") or "").strip()
    if not name:
        return None
    entries = []
    for e in (p.get("entries") or [])[:MAX_ENTRIES]:
        ne = _norm_entry(e)
        if ne:
            entries.append(ne)
    return {
        "id": str(p.get("id") or f"pl_{time.time_ns()}"),
        "name": name[:120],
        "source": str(p.get("source") or "manual"),
        "source_url": str(p.get("source_url") or ""),
        "created": int(p.get("created") or time.time()),
        "entries": entries,
    }


class PlaylistManager:
    def __init__(self, path=PLAYLISTS_FILE):
        self._path = path
        self._backup = str(path) + ".bak"
        self._lists = []          # плейлисты в порядке добавления (старые сверху)
        self._lock = threading.RLock()   # RLock: операции зовут save() под замком
        self._load()

    # ---------- данные ----------

    def _load(self):
        sources = [(str(self._path), "основной"), (self._backup, "бэкап")]
        for path, label in sources:
            if not os.path.exists(path):
                continue
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list):
                    self._lists = [p for p in (_norm_playlist(p) for p in data) if p]
                    log_info(f"Плейлисты загружены ({label}): {len(self._lists)}")
                    if label == "бэкап" and os.path.exists(str(self._path)):
                        shutil.copy2(self._backup, str(self._path))
                        log_info("Восстановлен playlists.json из бэкапа")
                    return
                log_error(f"Плейлисты ({label}): неверный формат данных")
            except json.JSONDecodeError as e:
                log_error(f"Плейлисты ({label}): повреждённый JSON — {e}")
            except Exception as e:
                log_error(f"Ошибка загрузки плейлистов ({label})", e)
        self._lists = []

    def save(self):
        # v1.3.30-фикс: вся запись под self._lock (RLock — переentrant, операции,
        # зовущие save() под замком, не подвиснут). Раньше под замком был только
        # снимок, а файл писался в ОБЩИЙ .tmp вне замка: set_matched идёт и из
        # match-воркера, и из UI — два параллельных save() портили playlists.json.
        with self._lock:
            try:
                tmp = str(self._path) + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(self._lists, f, indent=1, ensure_ascii=False)
                if os.path.exists(str(self._path)):
                    shutil.copy2(str(self._path), self._backup)
                os.replace(tmp, str(self._path))
                log_info(f"Плейлисты сохранены: {len(self._lists)}")
            except Exception as e:
                log_error("Ошибка сохранения плейлистов", e)

    # ---------- операции ----------

    def get_all(self):
        with self._lock:
            return [dict(p) for p in self._lists]

    def get(self, pl_id):
        """Возвращает КОПИЮ плейлиста (чтобы worker-потоки не мутили хранилище)."""
        with self._lock:
            for p in self._lists:
                if p.get("id") == pl_id:
                    return json.loads(json.dumps(p, ensure_ascii=False))
        return None

    def find(self, pl_id):
        """Живой словарь плейлиста (для match-воркера). Только под замком."""
        with self._lock:
            for p in self._lists:
                if p.get("id") == pl_id:
                    return p
        return None

    def set_matched(self, pl_id, entry_index, matched):
        """Match-воркер записывает подобранный трек в конкретный пункт."""
        with self._lock:
            p = self.find(pl_id)
            if not p or not (0 <= entry_index < len(p["entries"])):
                return False
            p["entries"][entry_index]["matched"] = matched if isinstance(matched, dict) else None
        self.save()
        return True

    def create(self, name, entries, source="manual", source_url=""):
        """Создаёт плейлист. Возвращает id или None (мусор/капа)."""
        norm = _norm_playlist({"name": name, "entries": entries,
                               "source": source, "source_url": source_url,
                               "created": int(time.time())})
        if not norm or not norm["entries"]:
            return None
        with self._lock:
            # Дедуп по имени: повторный импорт того же списка обновляет пункты,
            # а не плодит копии (импортировал дважды — не значит два плейлиста).
            for p in self._lists:
                if p["name"].lower() == norm["name"].lower():
                    p["entries"] = norm["entries"]
                    p["source"] = norm["source"]
                    p["source_url"] = norm["source_url"]
                    self.save()
                    return p["id"]
            if len(self._lists) >= MAX_PLAYLISTS:
                log_error(f"Плейлисты: достигнут лимит {MAX_PLAYLISTS}")
                return None
            self._lists.append(norm)
            self.save()
            return norm["id"]

    def add_entries(self, pl_id, entries):
        """Дописывает пункты в конец существующего плейлиста (с капом)."""
        added = 0
        with self._lock:
            p = self.find(pl_id)
            if not p:
                return 0
            for e in entries:
                ne = _norm_entry(e)
                if ne and len(p["entries"]) < MAX_ENTRIES:
                    p["entries"].append(ne)
                    added += 1
        if added:
            self.save()
        return added

    def remove_entry(self, pl_id, entry_index):
        with self._lock:
            p = self.find(pl_id)
            if not p or not (0 <= entry_index < len(p["entries"])):
                return False
            p["entries"].pop(entry_index)
            self.save()
            return True

    def delete(self, pl_id):
        with self._lock:
            before = len(self._lists)
            self._lists = [p for p in self._lists if p.get("id") != pl_id]
            removed = len(self._lists) < before
        if removed:
            self.save()
        return removed

    def rename(self, pl_id, name):
        name = str(name or "").strip()[:120]
        if not name:
            return False
        with self._lock:
            p = self.find(pl_id)
            if not p:
                return False
            p["name"] = name
        self.save()
        return True

    def clear(self):
        with self._lock:
            self._lists = []
        self.save()

    def __len__(self):
        with self._lock:
            return len(self._lists)
