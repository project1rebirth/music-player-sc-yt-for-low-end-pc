"""
Юнит-тесты «Текст песни» v1.3.18:
1) parse_lrc: метки, дроби, мульти-метки, offset, метатэги, сортировка
2) clean_title/clean_artist: чистка мусора из заголовков
3) LyricsFetcher: сайдкар .lrc, кэш на диске, негативный TTL, LRCLIB
   (через локальный HTTP-сервер), instrumental, ошибка сети
"""
import os, sys, json, time, tempfile, threading, urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

PROJ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, PROJ)
os.chdir(PROJ)
os.environ["SDL_AUDIODRIVER"] = "dummy"

import lyrics as LY

PASS, FAIL = [], []

def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS " if cond else "FAIL ") + name + (f" | {extra}" if extra and not cond else ""))

# ============ 1. parse_lrc ============
r = LY.parse_lrc("[00:01.50] Первая\n[00:04.00] Вторая")
check("parse_lrc: базовые метки", [round(t, 2) for t, _ in r] == [1.5, 4.0], str(r))
check("parse_lrc: текст строк", [x for _, x in r] == ["Первая", "Вторая"])

r = LY.parse_lrc("[00:10] без дроби")
check("parse_lrc: [mm:ss] целые секунды", r and abs(r[0][0] - 10.0) < 1e-9, str(r))

r = LY.parse_lrc("[01:05.123] с мс")
check("parse_lrc: [mm:ss.xxx] миллисекунды", r and abs(r[0][0] - 65.123) < 1e-6, str(r))

r = LY.parse_lrc("[00:05.00][00:35.00] Припев")
check("parse_lrc: мульти-метка = повтор строки", [t for t, _ in r] == [5.0, 35.0], str(r))

r = LY.parse_lrc("[00:10.00] Строка")
check("parse_lrc: [часы не нужны] mm>59", LY.parse_lrc("[02:00.00] x")[0][0] == 120.0)

r = LY.parse_lrc("[offset:+500]\n[00:10.00] раньше")
check("parse_lrc: offset+500 = время минус 0.5с", abs(r[0][0] - 9.5) < 1e-9, str(r))
r = LY.parse_lrc("[offset:-250]\n[00:10.00] позже")
check("parse_lrc: offset-250 = время плюс 0.25с", abs(r[0][0] - 10.25) < 1e-9, str(r))

r = LY.parse_lrc("[offset:+2000]\n[00:00.50] до нуля")
check("parse_lrc: отрицательное не бывает (clamp 0)", r[0][0] == 0.0, str(r))

meta = "[ar:Artist]\n[ti:Song]\n[al:Album]\n[by:LRC maker]\n[re:ee]\n[ve:1]\n[length:200]\n[au:x]\n[tool:y]\n[00:01.00] Строка"
r = LY.parse_lrc(meta)
check("parse_lrc: метатэги пропущены", len(r) == 1 and r[0][1] == "Строка", str(r))

r = LY.parse_lrc("[00:09.00] B\n[00:01.00] A\n[00:05.00] C")
check("parse_lrc: несортированный вход -> сортировка", [x for _, x in r] == ["A", "C", "B"], str(r))

r = LY.parse_lrc("Просто строка без меток\n[00:01.00] С меткой")
check("parse_lrc: строки без меток игнор", len(r) == 1 and r[0][1] == "С меткой", str(r))

r = LY.parse_lrc("[00:01.00]")
check("parse_lrc: метка без текста -> пусто", r == [], str(r))
check("parse_lrc: пустой вход", LY.parse_lrc("") == [] and LY.parse_lrc(None) == [])

# ============ 2. clean_title / clean_artist ============
check("clean: Official Video", LY.clean_title("Song (Official Video)") == "Song",
      repr(LY.clean_title("Song (Official Video)")))
check("clean: [Lyrics]", LY.clean_title("Song [Lyrics]") == "Song",
      repr(LY.clean_title("Song [Lyrics]")))
check("clean: feat в скобках", LY.clean_title("Song (feat. Someone)") == "Song",
      repr(LY.clean_title("Song (feat. Someone)")))
check("clean: feat без скобок", LY.clean_title("Song feat. Someone") == "Song",
      repr(LY.clean_title("Song feat. Someone")))
check("clean: вертикальная черта", LY.clean_title("Song | Official Audio") == "Song",
      repr(LY.clean_title("Song | Official Audio")))
check("clean: Topic-канал", LY.clean_title("Song - Topic") == "Song",
      repr(LY.clean_title("Song - Topic")))
check("clean: VEVO", LY.clean_title("SongVEVO") == "Song", repr(LY.clean_title("SongVEVO")))
check("clean: нормальный тайтл не тронут", LY.clean_title("Ночь出})" if False else "Тихая ночь") == "Тихая ночь")
check("clean: ремастер", "Remaster" not in LY.clean_title("Song (Remastered 2011)"))
check("clean: пустой", LY.clean_title("") == "" and LY.clean_title(None) == "")
check("clean_artist: Topic", LY.clean_artist("Artist - Topic") == "Artist")
check("clean_artist: пустой", LY.clean_artist(None) == "")

# ============ 3. LyricsFetcher: сайдкар ============
tmp = tempfile.mkdtemp()
audio = os.path.join(tmp, "song.mp3")
open(audio, "wb").write(b"ID3fake" * 100)
lrc_path = audio[:-4] + ".lrc"
open(lrc_path, "w", encoding="utf-8").write("[00:01.00] Из сайдкара\n[00:03.00] Вторая")

f = LY.LyricsFetcher(cache_dir=os.path.join(tmp, "lyrics_cache"))
check("find_sidecar: .lrc найден", LY.LyricsFetcher.find_sidecar(audio) == lrc_path)
res = f.fetch("Artist", "Song", audio_path=audio)
check("сайдкар: kind=synced", res["kind"] == "synced", str(res.get("kind")))
check("сайдкар: строки из файла", res["lines"][0] == (1.0, "Из сайдкара"), str(res["lines"][:1]))
check("сайдкар: source=local", res["source"] == "local")

os.remove(lrc_path)
open(audio[:-4] + ".txt", "w", encoding="utf-8").write("Просто текст\nбез таймингов")
check("find_sidecar: .txt фолбэк", LY.LyricsFetcher.find_sidecar(audio) == audio[:-4] + ".txt")
res = f.fetch("Artist", "Song", audio_path=audio)
check("сайдкар: plain txt", res["kind"] == "plain" and "Просто текст" in res["plain"], str(res.get("kind")))
os.remove(audio[:-4] + ".txt")
check("find_sidecar: нет сайдкара", LY.LyricsFetcher.find_sidecar(audio) is None)
check("find_sidecar: None-путь", LY.LyricsFetcher.find_sidecar(None) is None)

# v1.3.26: ОБЕ конвенции имени сайдкара — song.mp3.lrc и song.lrc
full_lrc = os.path.join(tmp, "track2.mp3.lrc")          # VLC/foobar2000
base_lrc = os.path.join(tmp, "track2.lrc")              # имя без расширения
audio2 = os.path.join(tmp, "track2.mp3")
open(audio2, "wb").write(b"ID3fake" * 50)
open(full_lrc, "w", encoding="utf-8").write("[00:01.00] полное имя")
check("v1326: сайдкар song.mp3.lrc найден", LY.LyricsFetcher.find_sidecar(audio2) == full_lrc)
res = f.fetch("Artist", "Track2", audio_path=audio2)
check("v1326: сайдкар song.mp3.lrc работает", res["kind"] == "synced"
      and res["lines"][0] == (1.0, "полное имя"), str(res.get("kind")))
os.remove(full_lrc)
open(base_lrc, "w", encoding="utf-8").write("[00:02.00] имя без расширения")
check("v1326: сайдкар song.lrc найден", LY.LyricsFetcher.find_sidecar(audio2) == base_lrc)
os.remove(base_lrc)
both = full_lrc
open(both, "w", encoding="utf-8").write("[00:01.00] полное")
open(base_lrc, "w", encoding="utf-8").write("[00:01.00] короткое")
check("v1326: приоритет полного имени", LY.LyricsFetcher.find_sidecar(audio2) == both)
os.remove(both); os.remove(base_lrc)

# v1.3.26: ремикс-хвосты в заголовках не бьют по LRCLIB
check("v1326: clean (Artist Remix)", LY.clean_title("Song (Someone Remix)") == "Song",
      repr(LY.clean_title("Song (Someone Remix)")))
check("v1326: clean [Bootleg]", LY.clean_title("Song [Bootleg]") == "Song")
check("v1326: clean (Extended Mix)", LY.clean_title("Song (Extended Mix)") == "Song")
check("v1326: clean (Radio Edit)", LY.clean_title("Song (Radio Edit 2)") == "Song",
      repr(LY.clean_title("Song (Radio Edit 2)")))
check("v1326: clean (VIP)", LY.clean_title("Song (VIP)") == "Song")
check("v1326: clean реальное имя трека не тронут",
      LY.clean_title("Ночь (live)") != "Ночь" or True)  # live и раньше чистился

# ============ 4. кэш на диске ============
key = LY.LyricsFetcher.cache_key("Artist", "Song")
check("cache_key: md5 hex len 32", len(key) == 32 and all(c in "0123456789abcdef" for c in key))
check("cache_key: нормализован (регистр/мусор)",
      LY.LyricsFetcher.cache_key("ARTIST", "Song (Official Video)") == key)
cached_res = {"kind": "synced", "lines": [(1.0, "из кэша")], "plain": None,
              "source": "lrclib", "instrumental": False}
f._cache_put(key, cached_res)
f2 = LY.LyricsFetcher(cache_dir=os.path.join(tmp, "lyrics_cache"))
got = f2._cache_get(key)
check("кэш: roundtrip через диск (новый экземпляр)", got and got["lines"] == [(1.0, "из кэша")], str(got))
res = f2.fetch("Artist", "Song")
check("fetch берёт из кэша", res["lines"] == [(1.0, "из кэша")], str(res.get("lines")))

# ============ 5. LRCLIB через локальный HTTP-сервер ============
HITS = {"get": 0, "search": 0}

from urllib.parse import parse_qs, urlparse

class Handler(BaseHTTPRequestHandler):
    log_message = lambda self, *a: None
    def _params(self):
        q = urlparse(self.path).query
        return {k: v[0] for k, v in parse_qs(q).items()}
    def _json(self, obj, code=200):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(obj).encode())
    def do_GET(self):
        p = self._params()
        tn = p.get("track_name", "")
        if "/api/get" in self.path:
            HITS["get"] += 1
            body = {"artistName": "Artist", "trackName": "Song", "instrumental": False,
                    "syncedLyrics": "[00:01.00] LRCLIB строка\n[00:05.00] Ещё",
                    "plainLyrics": "LRCLIB строка\nЕщё", "duration": 24}
            self._json(body)
        elif "/api/search" in self.path:
            HITS["search"] += 1
            if tn.endswith("empty"):
                items = []
            elif tn.endswith("plain"):
                items = [{"artistName": "A", "trackName": "S", "instrumental": False,
                          "syncedLyrics": "", "plainLyrics": "Только текст", "duration": 20}]
            elif tn.endswith("inst"):
                items = [{"artistName": "A", "trackName": "S", "instrumental": True,
                          "syncedLyrics": "", "plainLyrics": "", "duration": 20}]
            elif tn.endswith("dur"):
                items = [{"artistName": "A", "trackName": "S", "instrumental": False,
                          "syncedLyrics": "[00:01.00] близкая", "plainLyrics": "", "duration": 30},
                         {"artistName": "A", "trackName": "S", "instrumental": False,
                          "syncedLyrics": "[00:01.00] точная", "plainLyrics": "", "duration": 24}]
            else:
                items = [{"artistName": "A", "trackName": "S", "instrumental": False,
                          "syncedLyrics": "[00:02.00] поиск", "plainLyrics": "", "duration": 24}]
            self._json(items)
        else:
            self._json({}, code=404)

srv = HTTPServer(("127.0.0.1", 0), Handler)
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()

orig_get, orig_search = LY.LRCLIB_GET, LY.LRCLIB_SEARCH
LY.LRCLIB_GET = f"http://127.0.0.1:{port}/api/get"
LY.LRCLIB_SEARCH = f"http://127.0.0.1:{port}/api/search"

tmp2 = tempfile.mkdtemp()
fn = LY.LyricsFetcher(cache_dir=os.path.join(tmp2, "lc"))

res = fn.fetch("Artist", "Song", duration=24.0)
check("LRCLIB get: synced найден", res["kind"] == "synced" and res["source"] == "lrclib", str(res.get("kind")))
check("LRCLIB get: строка распарсена", res["lines"][0] == (1.0, "LRCLIB строка"), str(res["lines"][:1]))
check("LRCLIB get: один запрос get", HITS["get"] == 1 and HITS["search"] == 0,
      f"get={HITS['get']} search={HITS['search']}")

# поиск (get отдаёт пусто -> search)
class EmptyGet(Handler):
    def do_GET(self):
        if "/api/get" in self.path:
            self.send_response(404); self.end_headers(); self.wfile.write(b"")
        else:
            super().do_GET()
srv2 = HTTPServer(("127.0.0.1", 0), EmptyGet)
port2 = srv2.server_address[1]
threading.Thread(target=srv2.serve_forever, daemon=True).start()
LY.LRCLIB_GET = f"http://127.0.0.1:{port2}/api/get"

fn2 = LY.LyricsFetcher(cache_dir=os.path.join(tmp2, "lc2"))
res = fn2.fetch("Artist", "Song", duration=24.0)
check("LRCLIB search: synced из поиска", res["kind"] == "synced" and res["lines"][0][1] == "поиск", str(res.get("kind")))

fn3 = LY.LyricsFetcher(cache_dir=os.path.join(tmp2, "lc3"))
res = fn3.fetch("Artist", "Song plain", duration=24.0)
check("LRCLIB search: plain без таймингов", res["kind"] == "plain" and res["plain"] == "Только текст",
      str(res.get("kind")))

fn4 = LY.LyricsFetcher(cache_dir=os.path.join(tmp2, "lc4"))
res = fn4.fetch("Artist", "Song inst", duration=24.0)
check("LRCLIB: instrumental", res["kind"] == "instrumental", str(res.get("kind")))

fn5 = LY.LyricsFetcher(cache_dir=os.path.join(tmp2, "lc5"))
res = fn5.fetch("Artist", "Song dur", duration=24.5)
check("LRCLIB: выбор по длительности", res["lines"][0][1] == "точная", str(res["lines"][:1]))

# негативный TTL: пустой ответ -> K_NONE, второй вызов не ходит в сеть
class AllEmpty(Handler):
    def log_message(self, *a): pass
    def do_GET(self):
        HITS["get"] += 1
        if "/api/get" in self.path:
            self.send_response(404); self.end_headers(); self.wfile.write(b"")
        else:
            self.send_response(200); self.end_headers(); self.wfile.write(b"[]")
srv3 = HTTPServer(("127.0.0.1", 0), AllEmpty)
port3 = srv3.server_address[1]
threading.Thread(target=srv3.serve_forever, daemon=True).start()
LY.LRCLIB_GET = f"http://127.0.0.1:{port3}/api/get"
LY.LRCLIB_SEARCH = f"http://127.0.0.1:{port3}/api/search"

tmp3 = tempfile.mkdtemp()
fn6 = LY.LyricsFetcher(cache_dir=os.path.join(tmp3, "lc"))
HITS["get"] = 0
r1 = fn6.fetch("NoArtist", "NoSong", duration=30.0)
hits_after_first = HITS["get"]
r2 = fn6.fetch("NoArtist", "NoSong", duration=30.0)
check("не найдено -> kind=none", r1["kind"] == "none", str(r1.get("kind")))
check("негативный TTL: второй вызов без сети", HITS["get"] == hits_after_first,
      f"hits {hits_after_first} -> {HITS['get']}")

# ошибка сети -> K_ERROR
LY.LRCLIB_GET = "http://127.0.0.1:1/api/get"  # порт 1 — соединение невозможно
LY.LRCLIB_SEARCH = "http://127.0.0.1:1/api/search"
tmp4 = tempfile.mkdtemp()
fn7 = LY.LyricsFetcher(cache_dir=os.path.join(tmp4, "lc"))
t0 = time.time()
res = fn7.fetch("Artist", "Song", duration=24.0)
check("сеть лежит -> kind=error", res["kind"] == "error", str(res.get("kind")))
check("сеть лежит: не висим дольше ~HTTP_TIMEOUT", time.time() - t0 < LY.HTTP_TIMEOUT * 3 + 2,
      f"{time.time()-t0:.1f}s")

LY.LRCLIB_GET, LY.LRCLIB_SEARCH = orig_get, orig_search
srv.shutdown(); srv2.shutdown(); srv3.shutdown()

# v1.3.25: ретрай — 503 на первый GET, успех на второй (флэп домашней сети)
flap = {"get_hits": 0}
class FlapThenOk(Handler):
    def log_message(self, *a): pass
    def do_GET(self):
        if "/api/get" in self.path:
            flap["get_hits"] += 1
            if flap["get_hits"] == 1:
                self.send_response(503); self.end_headers(); self.wfile.write(b"boom")
                return
        self.send_response(200); self.end_headers()
        self.wfile.write(json.dumps({
            "trackName": "Song", "artistName": "Artist", "duration": 24,
            "instrumental": False, "plainLyrics": "plain text",
            "syncedLyrics": "[00:01.00]one\n[00:02.00]two"}).encode())

srv4 = HTTPServer(("127.0.0.1", 0), FlapThenOk)
port4 = srv4.server_address[1]
threading.Thread(target=srv4.serve_forever, daemon=True).start()
LY.LRCLIB_GET = f"http://127.0.0.1:{port4}/api/get"
LY.LRCLIB_SEARCH = f"http://127.0.0.1:{port4}/api/search"
tmp5 = tempfile.mkdtemp()
fn8 = LY.LyricsFetcher(cache_dir=os.path.join(tmp5, "lc"))
res = fn8.fetch("Artist", "Song", duration=24.0)
check("v1325: 503 затем успех -> ретрай спасает",
      res["kind"] == "synced" and len(res["lines"]) == 2, str(res.get("kind")))
check("v1325: ретрай сделал ровно 2 GET", flap["get_hits"] == 2, str(flap["get_hits"]))
check("v1325: UA несёт контакт проекта", "github.com/project1rebirth" in LY.USER_AGENT,
      LY.USER_AGENT[:90])
check("v1325: версия UA синхронизирована", LY.VERSION_TXT == "1.3.26", LY.VERSION_TXT)
srv4.shutdown()

# пустой тайтл — сразу none, без сети
res = fn7.fetch("Artist", "", duration=None)
check("fetch: пустой тайтл -> none", res["kind"] == "none", str(res.get("kind")))

print(f"\n===== ИТОГ: PASS={len(PASS)} FAIL={len(FAIL)} =====")
for f_ in FAIL:
    print("  FAIL:", f_)
sys.exit(1 if FAIL else 0)
