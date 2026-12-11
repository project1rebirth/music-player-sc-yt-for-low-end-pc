"""
Тесты ИМПОРТА ПЛЕЙЛИСТОВ (v1.3.28): playlist_import + PlaylistManager.

Файлы: M3U/M3U8 (EXTINF/URL/локальные пути), PLS, XSPF, CSV (Exportify),
TXT (нумерация VK-списков), JSON (экспорт LRed с matched-треками).
URL: распознавание сервиса и id плейлиста (без сети), Spotify/Deezer
парсеры тестируются только в detect-слое — сеть не трогаем.
Матчинг: score_match на фейковых API (без сети), порог и выбор лучшего.
Менеджер: создание/дедуп по имени/капы/битый JSON/атомарность/потоки.

Запуск: python3 scripts/test_playlist_import.py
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

import playlist_import as pi
from playlist_manager import PlaylistManager

PASS, FAIL = [], []


def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS " if cond else "FAIL ") + name + (f" | {extra}" if extra and not cond else ""))


tmp = tempfile.mkdtemp()

# ============================================================
# 1. guess_artist_title
# ============================================================
g = pi.guess_artist_title
check("parse: обычный разделитель", g("Daft Punk - Get Lucky") == ("Daft Punk", "Get Lucky"))
check("parse: длинное тире", g("Artist — Track") == ("Artist", "Track"))
check("parse: среднее тире", g("Artist – Track") == ("Artist", "Track"))
check("parse: вертикальная черта", g("Artist | Track") == ("Artist", "Track"))
check("parse: X-Files не режется", g("X-Files - Theme")[0] == "X-Files")
check("parse: YouTube-мусор в названии",
      g("A - B (Official Video)")[1] == "B", str(g("A - B (Official Video)")))
check("parse: HD/4K вычищается", "4K" not in g("A - B (4K)")[1])
check("parse: без разделителя — только название", g("Просто трек") == ("", "Просто трек"))
check("parse: нумерация 01.", g("01. Deep Purple - Smoke")[0] == "Deep Purple")
check("parse: нумерация 01 -", g("01 - Deep Purple - Smoke") == ("Deep Purple", "Smoke"))
check("parse: нумерация 01-пробел", g("01 Deep Purple - Smoke")[0] == "Deep Purple")
check("parse: 50 Cent не ломается", g("50 Cent - In Da Club") == ("50 Cent", "In Da Club"))
check("parse: 12) нумерация", g("12) Kino - Gruppa") == ("Kino", "Gruppa"))

# ============================================================
# 2. M3U
# ============================================================
p = os.path.join(tmp, "test.m3u")
open(p, "w", encoding="utf-8").write(
    "#EXTM3U\n"
    "#EXTINF:210,Daft Punk - Get Lucky\n"
    "C:\\Music\\daft.mp3\n"
    "#EXTINF:95,Skillet - Monster\n"
    "https://www.youtube.com/watch?v=abcDEF12345\n")
n, e, s = pi.from_file(p)
check("m3u: имя = имя файла", n == "test")
check("m3u: 2 трека", len(e) == 2, str(len(e)))
check("m3u: EXTINF -> artist/title", e[0]["artist"] == "Daft Punk" and e[0]["title"] == "Get Lucky")
check("m3u: длительность из EXTINF", e[0]["duration"] == 210000 and e[0]["duration_str"] == "3:30")
check("m3u: локальный путь сохранён", e[0].get("local_path") == "C:\\Music\\daft.mp3")
check("m3u: URL сохранён в origin_url", e[1].get("origin_url") == "https://www.youtube.com/watch?v=abcDEF12345")
check("m3u: source=file", s == "file")

# EXTINF без ресурсной строки (осиротевший) — не теряется
p1b = os.path.join(tmp, "orphan.m3u")
open(p1b, "w", encoding="utf-8").write("#EXTM3U\n#EXTINF:100,Orphan - Track\n")
n1b, e1b, _ = pi.from_file(p1b)
check("m3u: EXTINF без ресурса не теряется", len(e1b) == 1 and e1b[0]["title"] == "Track")

# cp1251 файл не роняет парсер
p1c = os.path.join(tmp, "cp1251.m3u")
open(p1c, "w", encoding="cp1251").write("#EXTINF:100,Кино - Группа крови\nC:\\музыка\\к.mp3\n")
n1c, e1c, s1c = pi.from_file(p1c)
check("m3u: cp1251 читается", n1c == "cp1251" and len(e1c) == 1 and e1c[0]["artist"] == "Кино",
      f"{n1c}|{len(e1c)}")

# ============================================================
# 3. PLS
# ============================================================
p2 = os.path.join(tmp, "list.pls")
open(p2, "w").write(
    "[playlist]\n"
    "File1=http://radio.example/stream\nTitle1=Some Radio\nLength1=-1\n"
    "File2=C:\\M\\Skillet - Hero.mp3\nTitle2=Skillet - Hero\nLength2=210\n"
    "NumberOfEntries=2\nVersion=2\n")
n2, e2, s2 = pi.from_file(p2)
check("pls: 2 пункта", len(e2) == 2, str(len(e2)))
check("pls: радио -> stream", e2[0].get("stream") is True and e2[0]["origin_url"].startswith("http"))
check("pls: локальный файл", e2[1].get("local_path") == "C:\\M\\Skillet - Hero.mp3")
check("pls: длина в сек -> мс", e2[1]["duration"] == 210000)

# ============================================================
# 4. XSPF
# ============================================================
p3 = os.path.join(tmp, "list.xspf")
open(p3, "w").write('''<?xml version="1.0" encoding="UTF-8"?>
<playlist version="1" xmlns="http://xspf.org/ns/0/">
 <trackList>
  <track><creator>Kavinsky</creator><title>Nightcall</title>
         <location>file:///music/k.mp3</location><duration>258000</duration></track>
  <track><title>Only Title</title></track>
 </trackList>
</playlist>''')
n3, e3, s3 = pi.from_file(p3)
check("xspf: creator -> artist", e3[0]["artist"] == "Kavinsky" and e3[0]["title"] == "Nightcall")
check("xspf: duration", e3[0]["duration"] == 258000)
check("xspf: без creator — вся строка в title", e3[1]["artist"] == "" and e3[1]["title"] == "Only Title")

# ============================================================
# 5. CSV (формат Exportify / экспорт Spotify)
# ============================================================
p4 = os.path.join(tmp, "exportify.csv")
open(p4, "w", encoding="utf-8").write(
    '"Track Name","Artist Name(s)","Album Name","Duration (ms)"\n'
    '"Monster","Skillet","Awake","200000"\n'
    '"Get Lucky","Daft Punk, Pharrell Williams","RAM","249000"\n')
n4, e4, s4 = pi.from_file(p4)
check("csv (Exportify): 2 трека", len(e4) == 2, str(len(e4)))
check("csv: title/artist", e4[0]["artist"] == "Skillet" and e4[0]["title"] == "Monster")
check("csv: duration мс", e4[1]["duration"] == 249000 and e4[1]["duration_str"] == "4:09")

# универсальный CSV без заголовков Exportify
p4b = os.path.join(tmp, "plain.csv")
open(p4b, "w", encoding="utf-8").write("artist;title;duration\nAAA;Song1;120\nBBB;Song2;90\n")
n4b, e4b, _ = pi.from_file(p4b)
check("csv (универсальный): ; и свои заголовки", len(e4b) == 2 and e4b[0]["artist"] == "AAA",
      str(e4b))

# ============================================================
# 6. TXT с нумерацией + JSON (экспорт LRed)
# ============================================================
p5 = os.path.join(tmp, "list.txt")
open(p5, "w", encoding="utf-8").write(
    "1. Радиофентези - Облака\nSkillet - Monster\n01 Deep Purple - Smoke on the Water\n")
n5, e5, s5 = pi.from_file(p5)
check("txt: 3 строки", len(e5) == 3, str(len(e5)))
check("txt: нумерация снята", e5[0]["artist"] == "Радиофентези" and e5[0]["title"] == "Облака")
check("txt: 01 снята", e5[2]["artist"] == "Deep Purple")

matched = {"id": "y1", "source": "youtube", "title": "Song", "artist": "AA",
           "url": "https://youtu.be/x", "duration_str": "3:00"}
p6 = os.path.join(tmp, "exp.json")
json.dump({"name": "Мой экспорт", "entries": [
    {"artist": "AA", "title": "Song", "matched": matched},
    {"artist": "BB", "title": "Raw"}]}, open(p6, "w", encoding="utf-8"))
n6, e6, s6 = pi.from_file(p6)
check("json: имя из файла", n6 == "Мой экспорт")
check("json: matched переносится", e6[0].get("matched") == matched)
check("json: 2 пункта", len(e6) == 2)

# ============================================================
# 7. URL: распознавание сервиса (без сети)
# ============================================================
check("url: youtube", pi.detect_url("https://www.youtube.com/playlist?list=PLabc123456789012") == "youtube")
check("url: youtube music", pi.detect_url("https://music.youtube.com/playlist?list=PLabc123456789012") == "youtube")
check("url: spotify", pi.detect_url("https://open.spotify.com/playlist/37i9dQZF1DX0XUsuxWHRQd") == "spotify")
check("url: deezer", pi.detect_url("https://www.deezer.com/ru/playlist/908622995") == "deezer")
check("url: soundcloud -> отдельный статус", pi.detect_url("https://soundcloud.com/x/sets/y") == "soundcloud")
check("url: vk -> unsupported_ru", pi.detect_url("https://vk.com/music?z=playlist") == "unsupported_ru")
check("url: мусор", pi.detect_url("не ссылка") is None)

check("url: youtube id вынут",
      pi._pl_id_from_url("https://www.youtube.com/playlist?list=PLxyz999999999999", "youtube")
      == "PLxyz999999999999")
check("url: spotify id вынут",
      pi._pl_id_from_url("https://open.spotify.com/playlist/37i9dQZF1DX0XUsuxWHRQd", "spotify")
      == "37i9dQZF1DX0XUsuxWHRQd")
check("url: deezer id вынут",
      pi._pl_id_from_url("https://www.deezer.com/ru/playlist/908622995", "deezer") == "908622995")

# ошибки понятны, без сети
r = pi.from_url("https://soundcloud.com/x/sets/y")
check("url: soundcloud — понятная ошибка", r[0] is None and "текст" in (r[1] or "") or "вставьте" in (r[1] or ""))
r2 = pi.from_url("https://example.com/foo")
check("url: неизвестный сервис", r2[0] is None and "Неизвестный" in r2[1])
r3 = pi.from_url("https://www.youtube.com/watch?v=abc")
check("url: не плейлист (нет list=)", r3[0] is None and "плейлист" in r3[1])

# from_text с URL внутри
n7, e7, s7 = pi.from_text("https://www.youtube.com/watch?v=abcDEF12345\nSkillet - Monster")
check("text: URL-строка стала пунктом с origin_url", e7[0].get("origin_url", "").startswith("http"))
check("text: обычная строка -> artist/title", e7[1]["artist"] == "Skillet")
check("text: source=text", s7 == "text")

# ============================================================
# 8. Матчинг: score_match и match_entry (фейковые API, без сети)
# ============================================================
sc = pi.score_match("Daft Punk", "Get Lucky",
                    {"artist": "Daft Punk", "title": "Get Lucky"})
check("score: точное совпадение высокое", sc >= 0.85, str(sc))
sc2 = pi.score_match("Daft Punk", "Get Lucky",
                     {"artist": "Кино", "title": "Группа крови"})
check("score: несовпадение низкое", sc2 < 0.3, str(sc2))
sc3 = pi.score_match("", "Get Lucky", {"artist": "X", "title": "Get Lucky (Remix)"})
check("score: без артиста — по названию", sc3 >= 0.4, str(sc3))
sc4 = pi.score_match("A", "B", {"artist": "B", "title": "A"})   # перепутаны местами
check("score: перепутанные — ниже порога", sc4 < 0.42, str(sc4))


class FakeAPI:
    def __init__(self, results):
        self.results = results
        self.queries = []
    def search(self, q, limit=5):
        self.queries.append(q)
        return self.results


good = {"id": "yt1", "source": "youtube", "title": "Get Lucky (Official Video)",
        "artist": "Daft Punk"}
fake_yt = FakeAPI([good])
entry = pi.entry("Daft Punk", "Get Lucky")
best = pi.match_entry(entry, yt_api=fake_yt)
check("match: нашёл через YT", best == good)
check("match: запрос = artist+title", fake_yt.queries[0] == "Daft Punk Get Lucky")

fake_bad = FakeAPI([{"id": "d1", "source": "deezer", "title": "Совсем другое", "artist": "Никто"}])
best2 = pi.match_entry(pi.entry("Daft Punk", "Get Lucky"), yt_api=fake_bad)
check("match: мусор ниже порога -> None", best2 is None, str(best2))

# YT не отдал -> Deezer подбирает
dz = FakeAPI([{"id": "d2", "source": "deezer", "title": "Get Lucky", "artist": "Daft Punk"}])
best3 = pi.match_entry(pi.entry("Daft Punk", "Get Lucky"), yt_api=FakeAPI([]), dz_api=dz)
check("match: фолбэк на Deezer", best3 is not None and best3["source"] == "deezer")

# сеть упала у источника — не ломает подбор
class BoomAPI:
    def search(self, q, limit=5):
        raise RuntimeError("network down")
best4 = pi.match_entry(pi.entry("A", "B"), yt_api=BoomAPI(), dz_api=FakeAPI(
    [{"id": "d3", "source": "deezer", "title": "B", "artist": "A"}]))
check("match: падение источника не роняет подбор", best4 is not None)

# ============================================================
# 9. PlaylistManager
# ============================================================
pm_path = os.path.join(tmp, "playlists.json")
pm = PlaylistManager(path=pm_path)
check("pm: пусто на старте", len(pm) == 0)

entries = [pi.entry("A", "Song %d" % i) for i in range(3)]
pl_id = pm.create("Тестовый", entries, source="spotify", source_url="https://x")
check("pm: создан", pl_id is not None)
check("pm: пункты сохранены", len(pm.get(pl_id)["entries"]) == 3)
check("pm: source записан", pm.get(pl_id)["source"] == "spotify")

# дедуп по имени: повторный импорт обновляет, а не плодит копию
pl_id2 = pm.create("тестовый", [pi.entry("B", "Other")], source="file")
check("pm: дедуп по имени (регистр)", pl_id2 == pl_id, f"{pl_id2} vs {pl_id}")
check("pm: пункты обновлены", len(pm.get(pl_id)["entries"]) == 1)

# set_matched из «воркера» + потоки
pm.create("Второй", [pi.entry("C", "X")])
m_list = pm.get_all()
check("pm: два плейлиста", len(m_list) == 2)

matched_track = {"id": "1", "source": "youtube", "title": "Song", "artist": "A"}
ok = pm.set_matched(pl_id, 0, matched_track)
check("pm: set_matched записывает", ok and pm.get(pl_id)["entries"][0]["matched"] == matched_track)
check("pm: set_matched вне диапазона -> False", pm.set_matched(pl_id, 99, None) is False)

def match_worker():
    for _ in range(5):
        pm.set_matched(pl_id, 0, matched_track)
ths = [threading.Thread(target=match_worker) for _ in range(4)]
for t in ths: t.start()
for t in ths: t.join()
check("pm: потоки не ломают файл", isinstance(json.load(open(pm_path, encoding="utf-8")), list))

# remove_entry / add_entries / rename / delete
check("pm: add_entries дописывает", pm.add_entries(pl_id, [pi.entry("D", "More")]) == 1
      and len(pm.get(pl_id)["entries"]) == 2)
check("pm: remove_entry", pm.remove_entry(pl_id, 0) and len(pm.get(pl_id)["entries"]) == 1)
check("pm: rename", pm.rename(pl_id, "Новое имя") and pm.get(pl_id)["name"] == "Новое имя")
check("pm: rename пустого -> False", pm.rename(pl_id, "  ") is False)
check("pm: delete", pm.delete(pl_id) and pm.get(pl_id) is None)
check("pm: delete несуществующего -> False", pm.delete("pl_nope") is False)

# капа пунктов (MAX_ENTRIES)
pm2 = PlaylistManager(path=os.path.join(tmp, "pl2.json"))
many = [pi.entry("A", "S%d" % i) for i in range(pi.LIMIT + 10)]
pid2 = pm2.create("Большой", many)
check("pm: капа MAX_ENTRIES", len(pm2.get(pid2)["entries"]) == 500,
      str(len(pm2.get(pid2)["entries"])))

# битый JSON -> пусто, не краш
bad_path = os.path.join(tmp, "bad.json")
open(bad_path, "w", encoding="utf-8").write("{битый!!")
pm3 = PlaylistManager(path=bad_path)
check("pm: битый JSON -> пусто", len(pm3) == 0)

# чужой формат -> пусто
odd_path = os.path.join(tmp, "odd.json")
json.dump({"не": "список"}, open(odd_path, "w", encoding="utf-8"))
pm4 = PlaylistManager(path=odd_path)
check("pm: не-список -> пусто", len(pm4) == 0)

# битые пункты внутри валидного плейлиста отбрасываются
mixed_path = os.path.join(tmp, "mixed.json")
json.dump([{"name": "Mix", "entries": [
    {"title": "Ok", "artist": "A"},
    {"artist": "нет title"},
    "мусор",
    {"title": "Ok2", "artist": "B", "matched": {"id": "1", "source": "yt"}}]}],
    open(mixed_path, "w", encoding="utf-8"))
pm5 = PlaylistManager(path=mixed_path)
check("pm: битые пункты отброшены", len(pm5.get_all()) == 1
      and len(pm5.get_all()[0]["entries"]) == 2)
check("pm: matched сохранён при загрузке",
      pm5.get_all()[0]["entries"][1].get("matched", {}).get("id") == "1")

# local_path / stream переживают канонизацию (v1.3.28: локальные mp3 и
# радио-стримы из M3U/PLS играются без подбора)
pm6 = PlaylistManager(path=os.path.join(tmp, "pl6.json"))
pid6 = pm6.create("Потоки", [
    {"artist": "A", "title": "S1", "local_path": "/music/a.mp3"},
    {"artist": "B", "title": "S2", "stream": True, "origin_url": "http://radio/x"},
])
e6p = pm6.get(pid6)["entries"]
check("pm: local_path не потерян", e6p[0].get("local_path") == "/music/a.mp3", str(e6p[0]))
check("pm: stream-флаг не потерян", e6p[1].get("stream") is True, str(e6p[1]))

shutil.rmtree(tmp, ignore_errors=True)

print(f"\nИтог: PASS={len(PASS)} FAIL={len(FAIL)}")
sys.exit(1 if FAIL else 0)
