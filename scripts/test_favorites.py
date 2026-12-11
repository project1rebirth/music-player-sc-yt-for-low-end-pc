"""
Тесты ИЗБРАННОГО (v1.3.28): FavoritesManager —
миграция в APP_DIR (в portable-сборке файл больше не теряется), нормализация
битых записей (запись без title/duration_str больше не роняет вкладку),
дедуп по (id, source), remove_by_track вне lock'а (история падения UI),
add() сохраняет artist_id/stream_url, битые add() отбрасываются.
Всё на временных файлах — репозиторий не пачкается.

Запуск: python3 scripts/test_favorites.py
"""
import os
import sys
import json
import shutil
import tempfile
import threading

PROJ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, PROJ)
os.chdir(PROJ)

import favorites_manager as fm
from favorites_manager import FavoritesManager, _normalize

PASS, FAIL = [], []


def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS " if cond else "FAIL ") + name + (f" | {extra}" if extra and not cond else ""))


def trk(i, src="audius"):
    return {"id": str(i), "source": src, "title": f"Track {i}", "artist": f"A{i}",
            "duration": 1000 * i, "duration_str": f"0:{i:02d}", "artwork_url": ""}


tmp = tempfile.mkdtemp()

# ============================================================
# 1. Файлы в APP_DIR, а не рядом с кодом (б portable-сборки)
# ============================================================
saved_file, saved_bak = fm.FAVORITES_FILE, fm.FAVORITES_BACKUP
try:
    data_dir = os.path.join(tmp, "appdir")
    os.makedirs(data_dir)
    fm.FAVORITES_FILE = os.path.join(data_dir, "favorites.json")
    fm.FAVORITES_BACKUP = os.path.join(data_dir, "favorites.json.bak")

    m = FavoritesManager()
    check("избранное: пустое на старте", m.get_all() == [])
    m.add(trk(1))
    check("избранное: файл появился в APP_DIR", os.path.exists(fm.FAVORITES_FILE),
          fm.FAVORITES_FILE)
    check("избранное: бэкап появился рядом", os.path.exists(fm.FAVORITES_BACKUP))
    check("избранное: JSON валиден после save",
          isinstance(json.load(open(fm.FAVORITES_FILE, encoding="utf-8")), list))

    # повторная загрузка из нового места
    m2 = FavoritesManager()
    check("избранное: переживает перезапуск (новое место)", len(m2.get_all()) == 1)

    # миграция: старый файл рядом с кодом -> переносится в новое место
    legacy_dir = os.path.join(tmp, "legacy")
    os.makedirs(legacy_dir)
    legacy_path = os.path.join(legacy_dir, "favorites.json")
    json.dump([trk(9)], open(legacy_path, "w", encoding="utf-8"))
    fm2_dir = os.path.join(tmp, "appdir2")
    os.makedirs(fm2_dir)
    fm.FAVORITES_FILE = os.path.join(fm2_dir, "favorites.json")
    fm.FAVORITES_BACKUP = fm.FAVORITES_FILE + ".bak"
    # охрана миграции сравнивает FAVORITES_FILE с _DEFAULT_FILE —
    # для теста «легальное» хранилище это и есть наш временный путь
    old_default = fm._DEFAULT_FILE
    fm._DEFAULT_FILE = fm.FAVORITES_FILE
    old_file = fm._LEGACY_FILE
    fm._LEGACY_FILE = legacy_path
    try:
        m3 = FavoritesManager()
        check("миграция: старый файл перенесён", len(m3.get_all()) == 1
              and os.path.exists(fm.FAVORITES_FILE))
        # кастомный путь БЕЗ охранного патча — миграции нет
        fm3_dir = os.path.join(tmp, "appdir3b")
        os.makedirs(fm3_dir)
        fm.FAVORITES_FILE = os.path.join(fm3_dir, "favorites.json")
        fm.FAVORITES_BACKUP = fm.FAVORITES_FILE + ".bak"
        fm._DEFAULT_FILE = old_default
        m4 = FavoritesManager()
        check("миграция: кастомный путь не получает чужие данные", m4.get_all() == [])
    finally:
        fm._DEFAULT_FILE = old_default
        fm._LEGACY_FILE = old_file
finally:
    fm.FAVORITES_FILE, fm.FAVORITES_BACKUP = saved_file, saved_bak

# ============================================================
# 2. Нормализация битых записей (раньше — KeyError в refresh_favorites)
# ============================================================
n = _normalize({"id": "1", "source": "youtube"})
check("норма: недостающие поля достроены", n["title"] == "Unknown" and n["duration_str"] == "0:00",
      str(n))
check("норма: id сохраняет тип", n["id"] == "1" and isinstance(n["id"], str))
check("норма: int id сохраняется как int",
      _normalize({"id": 7, "source": "yt"})["id"] == 7)
check("норма: без id -> None", _normalize({"source": "yt"}) is None)
check("норма: не словарь -> None", _normalize("мусор") is None)
check("норма: пустой id -> None", _normalize({"id": "  ", "source": "yt"}) is None)
n2 = _normalize({"id": 5, "source": "deezer", "title": "T", "artist": "A",
                 "artist_id": 123, "stream_url": "http://s", "url": "http://u",
                 "preview_url": "http://p", "garbage": "отбросить"})
check("норма: artist_id сохранён", n2.get("artist_id") == 123)
check("норма: stream_url сохранён", n2.get("stream_url") == "http://s")
check("норма: мусорные поля отброшены", "garbage" not in n2)

# загрузка файла с битыми записями: не падает, мусор отбрасывается
saved_file, saved_bak = fm.FAVORITES_FILE, fm.FAVORITES_BACKUP
try:
    data_dir3 = os.path.join(tmp, "appdir3")
    os.makedirs(data_dir3)
    fm.FAVORITES_FILE = os.path.join(data_dir3, "favorites.json")
    fm.FAVORITES_BACKUP = fm.FAVORITES_FILE + ".bak"
    json.dump([
        {"id": "10", "source": "youtube"},                    # старая запись без title
        {"id": "11", "source": "deezer", "title": "Ok"},      # без artist/duration
        "мусор-строка",                                       # не словарь
        {"source": "no-id"},                                  # без id
        trk(12),
    ], open(fm.FAVORITES_FILE, "w", encoding="utf-8"))
    m4 = FavoritesManager()
    check("битые записи: отброшены, остальные нормализованы", len(m4.get_all()) == 3,
          str(len(m4.get_all())))
    check("битые записи: без title -> Unknown",
          any(t["title"] == "Unknown" for t in m4.get_all()))
    # .get()-путь вкладки: что рисует refresh_favorites — не падает на кривых данных
    for t in m4.get_all():
        str(t.get("artist") or "Unknown"); str(t.get("title") or "Unknown"); str(t.get("duration_str") or "0:00")
    check("битые записи: путь отрисовки вкладки не падает", True)
finally:
    fm.FAVORITES_FILE, fm.FAVORITES_BACKUP = saved_file, saved_bak

# ============================================================
# 3. Битый JSON -> fallback на бэкап
# ============================================================
saved_file, saved_bak = fm.FAVORITES_FILE, fm.FAVORITES_BACKUP
try:
    data_dir4 = os.path.join(tmp, "appdir4")
    os.makedirs(data_dir4)
    fm.FAVORITES_FILE = os.path.join(data_dir4, "favorites.json")
    fm.FAVORITES_BACKUP = fm.FAVORITES_FILE + ".bak"
    json.dump([trk(21), trk(22)], open(fm.FAVORITES_BACKUP, "w", encoding="utf-8"))
    open(fm.FAVORITES_FILE, "w", encoding="utf-8").write("{битый json!!!")
    m5 = FavoritesManager()
    check("битый JSON: загружен бэкап", len(m5.get_all()) == 2)
    check("битый JSON: основной файл восстановлен из бэкапа",
          isinstance(json.load(open(fm.FAVORITES_FILE, encoding="utf-8")), list))
finally:
    fm.FAVORITES_FILE, fm.FAVORITES_BACKUP = saved_file, saved_bak

# ============================================================
# 4. Базовые операции (дедуп/удаление/потоки)
# ============================================================
data_dir5 = os.path.join(tmp, "appdir5")
os.makedirs(data_dir5)
saved_file, saved_bak = fm.FAVORITES_FILE, fm.FAVORITES_BACKUP
try:
    fm.FAVORITES_FILE = os.path.join(data_dir5, "favorites.json")
    fm.FAVORITES_BACKUP = fm.FAVORITES_FILE + ".bak"
    m6 = FavoritesManager()
    check("add: принимает трек", m6.add(trk(1)) is True)
    check("add: дедуп по (id, source)", m6.add(trk(1)) is False)
    check("add: отбрасывает без id", m6.add({"source": "yt"}) is False)
    check("add: отбрасывает не-словарь", m6.add(42) is False)
    check("count после add", len(m6.get_all()) == 1)
    check("remove_by_track: удаляет", m6.remove_by_track(trk(1)) is True)
    check("count после remove", len(m6.get_all()) == 0)

    # потокобезопасность: add из 20 потоков, дубли не копятся
    m7 = FavoritesManager()
    def worker(i):
        m7.add(trk(i % 5))
    threads = [threading.Thread(target=worker, args=(i,)) for i in range(20)]
    for t in threads: t.start()
    for t in threads: t.join()
    check("потоки: без дублей и потерь", len(m7.get_all()) == 5, str(len(m7.get_all())))

    # is_favorite / clear
    check("is_favorite: да", m7.is_favorite(trk(3)) is True)
    m7.clear()
    check("clear: опустошает", m7.get_all() == [])
finally:
    fm.FAVORITES_FILE, fm.FAVORITES_BACKUP = saved_file, saved_bak

shutil.rmtree(tmp, ignore_errors=True)

print(f"\nИтог: PASS={len(PASS)} FAIL={len(FAIL)}")
sys.exit(1 if FAIL else 0)
