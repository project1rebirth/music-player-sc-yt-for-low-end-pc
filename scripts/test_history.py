"""
Тесты ИСТОРИИ ПРОСЛУШИВАНИЙ (v1.3.22): HistoryManager —
дедуп (повтор прослушивания поднимает трек наверх), кап 100, персист в JSON
(атомарная tmp+replace), битый/чужой формат файла -> пустая история, keys()
для исключения услышанного из ленты, потоки (добавление из worker-потока),
clear(). Всё на временных файлах — репозиторий не пачкается.

Запуск: python3 scripts/test_history.py
"""
import os
import sys
import json
import tempfile
import threading

PROJ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, PROJ)
os.chdir(PROJ)

from history import HistoryManager, HISTORY_CAP

PASS, FAIL = [], []


def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS " if cond else "FAIL ") + name + (f" | {extra}" if extra and not cond else ""))


def trk(i, src="audius"):
    return {"id": str(i), "source": src, "title": f"Track {i}", "artist": f"A{i}",
            "duration": 1000 * i, "duration_str": f"0:{i:02d}", "artwork_url": ""}


tmp = tempfile.mkdtemp()

# ============================================================
# 1. Базовые операции
# ============================================================
h = HistoryManager(path=os.path.join(tmp, "h1.json"))
check("история: пустая на старте", len(h) == 0, str(len(h)))

check("история: add принимает трек", h.add(trk(1)) is True)
check("история: add отбрасывает без id", h.add({"source": "audius"}) is False)
check("история: add отбрасывает без source", h.add({"id": "x"}) is False)
check("история: add отбрасывает не-словарь", h.add("мусор") is False)
check("история: мусор не попал", len(h) == 1, str(len(h)))

h.add(trk(2))
h.add(trk(3))
check("история: новейший первым", h.get_recent(1)[0]["id"] == "3", str(h.get_all()))
check("история: get_recent(n) режет список", len(h.get_recent(2)) == 2 and len(h.get_recent(99)) == 3,
      str(len(h.get_recent(99))))

# ============================================================
# 2. Дедуп: повтор поднимает наверх, а не дублирует
# ============================================================
h.add(trk(1))   # уже был первым... стал последним — теперь снова наверх
check("история: дедуп без дублей", len(h) == 3, str(len(h)))
check("история: повтор поднимает наверх", h.get_recent(1)[0]["id"] == "1", str([t['id'] for t in h.get_all()]))

# ============================================================
# 3. Персист: файл переживает пересоздание менеджера
# ============================================================
h.add(trk(4))
h2 = HistoryManager(path=os.path.join(tmp, "h1.json"))
check("история: персист между экземплярами", len(h2) == 4 and h2.get_recent(1)[0]["id"] == "4",
      str(len(h2)))

# ============================================================
# 4. keys() — исключение услышанного из ленты
# ============================================================
k = h2.keys()
check("история: keys() — множество кортежей", isinstance(k, set) and ("audius", "4") in k, str(list(k))[:80])
check("история: keys() совпадает по size", len(k) == len(h2), f"{len(k)} vs {len(h2)}")

# ============================================================
# 5. Кап 100: старые вытесняются
# ============================================================
h3 = HistoryManager(path=os.path.join(tmp, "h3.json"))
for i in range(HISTORY_CAP + 20):      # 120 прослушиваний
    h3.add(trk(i, src="youtube" if i % 2 else "audius"))
check("история: кап работает", len(h3) == HISTORY_CAP, str(len(h3)))
check("история: новейшие выжили", h3.get_recent(1)[0]["id"] == str(HISTORY_CAP + 19),
      str(h3.get_recent(1)[0]["id"]))
check("история: старейшие вытеснены",
      all(t["id"] != "0" for t in h3.get_all()), "id=0 выжил")
h3_file = json.load(open(os.path.join(tmp, "h3.json"), encoding="utf-8"))
check("история: файл соответствует капу", len(h3_file) == HISTORY_CAP, str(len(h3_file)))

# ============================================================
# 6. Битый / чужой формат файла -> пустая история (не краш)
# ============================================================
bad_path = os.path.join(tmp, "bad.json")
with open(bad_path, "w", encoding="utf-8") as f:
    f.write("{битый json [[[")
hb = HistoryManager(path=bad_path)
check("история: битый JSON -> пустая", len(hb) == 0 and hb.get_all() == [], str(len(hb)))

strange_path = os.path.join(tmp, "strange.json")
with open(strange_path, "w", encoding="utf-8") as f:
    json.dump({"не": "список"}, f)
hs = HistoryManager(path=strange_path)
check("история: словарь вместо списка -> пустая", len(hs) == 0, str(len(hs)))

junk_path = os.path.join(tmp, "junk.json")
with open(junk_path, "w", encoding="utf-8") as f:
    json.dump([trk(1), "мусор", {"нет": "полей"}, {"id": "9", "source": "sc"}], f)
hj = HistoryManager(path=junk_path)
check("история: мусорные записи отфильтрованы при загрузке",
      len(hj) == 2 and {t["id"] for t in hj.get_all()} == {"1", "9"},
      str([t.get('id') for t in hj.get_all()]))

# ============================================================
# 7. Потоки: параллельные add() из worker-потоков
# ============================================================
h4 = HistoryManager(path=os.path.join(tmp, "h4.json"))
errs = []

def writer(base):
    try:
        for i in range(30):
            h4.add(trk(base + i))
    except Exception as e:
        errs.append(str(e))

threads = [threading.Thread(target=writer, args=(b,)) for b in (0, 100, 200)]
for t in threads:
    t.start()
for t in threads:
    t.join()
check("история: параллельные add без ошибок", not errs, str(errs[:2]))
# 3 потока x 30 уникальных треков = 90 записей (ниже капа 100)
check("история: гонка без потерь записей", len(h4) == 90, str(len(h4)))
h4b = HistoryManager(path=os.path.join(tmp, "h4.json"))
check("история: файл после гонки цел (JSON валиден)", len(h4b) == 90, str(len(h4b)))
check("история: гонка без дублей", len({t['id'] for t in h4b.get_all()}) == 90, str(len({t['id'] for t in h4b.get_all()})))

# ============================================================
# 8. clear()
# ============================================================
h4.clear()
check("история: clear() очищает", len(h4) == 0 and h4.keys() == set(), str(len(h4)))
h4b2 = HistoryManager(path=os.path.join(tmp, "h4.json"))
check("история: clear переживает перезапуск", len(h4b2) == 0, str(len(h4b2)))

print(f"\nИТОГ: PASS={len(PASS)} FAIL={len(FAIL)}")
sys.exit(1 if FAIL else 0)
