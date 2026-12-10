"""
Unit-тесты новых механизмов v1.3.10 (без живой сети, всё через моки):
1) SoundCloud: regex на client_id (JSON и URL-форматы), JSON-парсинг media API,
   ручной client_id из настроек, reinit
2) Bandcamp: поиск через autocomplete_elastic (мок), get_stream_url -> (url, duration),
   парсинг data-tralbum, обработка бот-защиты (HTML вместо трека)
3) Audius: выбор хоста через реестр, probe, stream с перебором хостов,
   JSON-ошибка потока не считается аудио
4) iTunes: get_stream_url через /lookup?id= (мок urlopen)
5) YouTube: расширенная цепочка bot-клиентов
"""
import os
import sys
import json
import time
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

PROJ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, PROJ)
os.chdir(PROJ)
os.environ["SDL_AUDIODRIVER"] = "dummy"

import soundcloud_api as SC
import bandcamp_api as BC
import audius_api as AU
import itunes_api as IT
import youtube_api as YT
import utils as U

PASS, FAIL = [], []

def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name + (f" | {extra}" if extra and not cond else ""))
    print(("PASS " if cond else "FAIL ") + name + (f" | {extra}" if extra else ""))

# ============================================================
# 1. SoundCloud
# ============================================================
print("--- SoundCloud ---")
sc = SC.SoundCloudAPI.__new__(SC.SoundCloudAPI)  # без сетевого __init__

cid = None
for rex in SC.SoundCloudAPI.CID_RE:
    m = rex.search('window.__data={client_id:"AbCdEfGhIjKlMnOpQrStUvWx12"}')
    if m:
        cid = m.group(1)
check("SC regex: JSON client_id", cid == "AbCdEfGhIjKlMnOpQrStUvWx12", f"got {cid}")

cid2 = None
for rex in SC.SoundCloudAPI.CID_RE:
    m = rex.search("https://api-v2.soundcloud.com/stream?client_id=abcdef1234567890abcdef1234567890&track=1")
    if m:
        cid2 = m.group(1)
check("SC regex: URL-параметр client_id", cid2 == "abcdef1234567890abcdef1234567890", f"got {cid2}")

# JSON-парсинг media API
class FakeResp:
    def __init__(self, headers, json_body=None, url="https://cf-media.sndcdn.com/x.mp3", status=200):
        self.headers = headers
        self.url = url
        self.status_code = status
        self._json = json_body
    def json(self):
        return self._json

class FakeSession:
    def __init__(self, resp):
        self.resp = resp
        self.last_track_url = None
    def get(self, url, params=None, timeout=None, **kw):
        if "/tracks/" in str(url) and "media" not in str(url):
            self.last_track_url = url
            return FakeResp({"Content-Type": "application/json"}, {
                "streamable": True,
                "media": {"transcodings": [
                    {"format": {"protocol": "hls"}, "url": "https://hls.example/1"},
                    {"format": {"protocol": "progressive"}, "url": "https://media.example/progressive?track_authorization=abc"},
                ]},
            })
        if "media.example" in str(url):
            return self.resp
        raise AssertionError(f"неожиданный URL: {url}")

sc.client_id = "testcid1234567890123456"
sc.s = FakeSession(FakeResp({"Content-Type": "application/json"}, {"url": "https://cf-media.sndcdn.com/audio128.mp3?Policy=xx"}))
u = sc.get_stream_url(12345)
check("SC stream: JSON {'url':...} парсится явно", u == "https://cf-media.sndcdn.com/audio128.mp3?Policy=xx", f"got {u}")

# audio-ответ без JSON (редирект-вариант)
sc.s = FakeSession(FakeResp({"Content-Type": "audio/mpeg"}, None, url="https://cf-media.sndcdn.com/direct.mp3"))
u2 = sc.get_stream_url(12345)
check("SC stream: audio/mpeg -> прямой URL", u2 == "https://cf-media.sndcdn.com/direct.mp3", f"got {u2}")

# JSON-ошибка (нет url) -> None
sc.s = FakeSession(FakeResp({"Content-Type": "application/json"}, {"error": True}))
u3 = sc.get_stream_url(12345)
check("SC stream: JSON без url -> None", u3 is None, f"got {u3}")

# неразрешённый трек
class FakeSession404:
    def get(self, url, **kw):
        return FakeResp({"Content-Type": "application/json"}, {}, url=url)

class R404(FakeResp):
    def __init__(self):
        super().__init__({"Content-Type": "text/html"})
sc.client_id = None
sc.s = FakeSession404()
# client_id None -> сразу None
check("SC stream: без client_id -> None", sc.get_stream_url(1) is None)

# ручной client_id из настроек
U.save_config({**U.load_config(), "soundcloud": {"client_id": "manual_cid_test_1234567890"}})
sc2 = SC.SoundCloudAPI.__new__(SC.SoundCloudAPI)
sc2.s = None
sc2.client_id = None
manual = sc2._manual_client_id()
check("SC manual: читается из config.json", manual == "manual_cid_test_1234567890", f"got {manual}")
# вернуть нормальный конфиг
cfg = U.load_config()
cfg["soundcloud"]["client_id"] = None
U.save_config(cfg)

# ============================================================
# 2. Bandcamp
# ============================================================
print("\n--- Bandcamp ---")
bc = BC.BandcampAPI.__new__(BC.BandcampAPI)
bc.s = None

ELASTIC_BODY = {"auto": {"results": [
    {"type": "t", "id": 1, "name": "Rush E", "band_name": "Neil", "album_name": "Album A",
     "item_url_path": "https://x.bandcamp.com/track/rush-e", "img": "https://f4.bcbits.com/img/1_3.jpg"},
    {"type": "a", "id": 2, "name": "Some album", "band_name": "B"},  # альбом — пропускаем
    {"type": "t", "id": 3, "name": "Other", "band_name": "Y",
     "item_url_path": "https://y.bandcamp.com/track/other", "img": None},
]}}

class FakeBCSession:
    def __init__(self):
        self.post_calls = []
    def post(self, url, json=None, headers=None, timeout=None):
        self.post_calls.append((url, json))
        class R:
            status_code = 200
            def raise_for_status(self): pass
            def json(self): return ELASTIC_BODY
        return R()

bc.s = FakeBCSession()
res = bc.search("rush e", limit=20)
check("BC search: POST autocomplete_elastic", len(bc.s.post_calls) == 1 and
      "autocomplete_elastic" in bc.s.post_calls[0][0], f"calls={len(bc.s.post_calls)}")
check("BC search: фильтр type=='t'", len(res) == 2, f"got {len(res)}")
if res:
    t = res[0]
    check("BC search: item_url_path -> url", t["url"] == "https://x.bandcamp.com/track/rush-e", t["url"])
    check("BC search: img -> artwork_url", t["artwork_url"] == "https://f4.bcbits.com/img/1_3.jpg", t["artwork_url"])
    check("BC search: album попадает", t.get("album") == "Album A", str(t.get("album")))

# парсинг data-tralbum -> (mp3, duration)
TRALBUM_HTML = '<html><body data-tralbum="{&quot;trackinfo&quot;: [{&quot;file&quot;: {&quot;mp3-128&quot;: &quot;https://t4.bcbits.com/stream/x.mp3&quot;}, &quot;duration&quot;: 235.0}]}" data-attr="other"></body></html>'
class FakeBCSessionHTML:
    def __init__(self, text, status=200):
        self.text = text
        self.status = status
    def get(self, url, timeout=None, headers=None):
        class R:
            status_code = self.status
            text = self.text
            def raise_for_status(self):
                if self.status_code >= 400:
                    raise RuntimeError(f"HTTP {self.status_code}")
        return R()

bc.s = FakeBCSessionHTML(TRALBUM_HTML)
url_d, dur_d = bc.get_stream_url("https://x.bandcamp.com/track/rush-e")
check("BC stream: data-tralbum -> mp3 url", url_d == "https://t4.bcbits.com/stream/x.mp3", str(url_d))
check("BC stream: duration из страницы", dur_d == 235.0, f"got {dur_d}")

# бот-защита: короткий HTML без трека -> (None, None)
bc.s = FakeBCSessionHTML('<html><head><meta http-equiv="Content-Security-Policy" content="x"></head><body>challenge</body></html>')
url_c, dur_c = bc.get_stream_url("https://x.bandcamp.com/track/rush-e")
check("BC stream: бот-защита -> (None, None)", url_c is None, f"got {url_c}")

# ld+json fallback
LD_HTML = '<html><script type="application/ld+json">{"audio": {"url": "https://t4.bcbits.com/ld.mp3"}}</script></html>'
bc.s = FakeBCSessionHTML(LD_HTML)
url_l, _ = bc.get_stream_url("https://x.bandcamp.com/track/ld")
check("BC stream: ld+json fallback", url_l == "https://t4.bcbits.com/ld.mp3", str(url_l))

# ============================================================
# 3. Audius
# ============================================================
print("\n--- Audius ---")
au = AU.AudiusAPI.__new__(AU.AudiusAPI)

# _fetch_hosts с моком urlopen
class FakeUrlopenCtx:
    def __init__(self, body, status=200):
        self.body = json.dumps(body).encode()
        self.status = status
        self.headers = {"Content-Type": "application/json"}
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False
    def read(self):
        return self.body
    def geturl(self):
        return "http://fake/"

orig_urlopen = AU.urllib.request.urlopen
hosts_json = {"data": ["https://host-a.example", "https://host-b.example"]}
AU.urllib.request.urlopen = lambda req, timeout=None: FakeUrlopenCtx(hosts_json)
hosts = au._fetch_hosts()
check("AU: хосты из api.audius.co", hosts == ["https://host-a.example", "https://host-b.example"], str(hosts))

# _probe: валидный ответ
AU.urllib.request.urlopen = lambda req, timeout=None: FakeUrlopenCtx({"data": [{"id": "1"}]})
check("AU: probe успешного хоста", au._probe("https://ok.example") is True)
AU.urllib.request.urlopen = lambda req, timeout=None: FakeUrlopenCtx({"data": []})
check("AU: probe пустого поиска -> False", au._probe("https://empty.example") is False)

# stream: перебор хостов, первый 503 (HTTPError), второй 200 audio
import urllib.error

class AudioCtx:
    """Успешный аудио-ответ (не JSON) от контент-ноды."""
    status = 200
    headers = {"Content-Type": "audio/mpeg"}
    body = b""
    def __init__(self, final_url="https://host-b.example/audio.mp3"):
        self._final = final_url
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False
    def read(self):
        return self.body
    def geturl(self):
        return self._final

def fake_urlopen_stream2(req, timeout=None):
    url = req.full_url if hasattr(req, "full_url") else str(req)
    if "host-a" in url:
        raise urllib.error.HTTPError(url, 503, "Service Unavailable", {}, None)
    if "host-b" in url:
        return AudioCtx("https://host-b.example/final/audio.mp3")
    raise urllib.error.URLError("unknown host")

AU.urllib.request.urlopen = fake_urlopen_stream2
au._active_endpoint = "https://host-a.example"
AU.AudiusAPI._fetch_hosts = lambda self: ["https://host-a.example", "https://host-b.example"]
su = au.get_stream_url("abc123")
check("AU stream: 503 у первого хоста -> перебор на второй", su is not None, f"got {su}")
check("AU stream: взят URL со второго хоста", su and "host-b" in su, f"got {su}")

# JSON-ответ со статусом 200 не считается аудио
class JsonErrCtx:
    status = 200
    headers = {"Content-Type": "application/json"}
    body = b"{\"code\": 404, \"error\": \"Not Found\"}"
    def __init__(self):
        pass
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False
    def read(self):
        return self.body
    def geturl(self):
        return "https://host-a.example/"

AU.urllib.request.urlopen = lambda req, timeout=None: JsonErrCtx()
su_json = au.get_stream_url("abc123")
check("AU stream: 200+JSON не считается аудио", su_json is None, f"got {su_json}")

# все хосты 404 (json) -> None
def fake_urlopen_all404(req, timeout=None):
    ctx = FakeUrlopenCtx({"code": 404, "error": "Not Found"}, status=404)
    raise urllib.error.HTTPError("u", 404, "Not Found", {}, None)

AU.urllib.request.urlopen = fake_urlopen_all404
su2 = au.get_stream_url("abc123")
check("AU stream: все хосты упали -> None (fallback очереди)", su2 is None, f"got {su2}")
AU.urllib.request.urlopen = orig_urlopen

# ============================================================
# 4. iTunes
# ============================================================
print("\n--- iTunes ---")
it = IT.iTunesAPI.__new__(IT.iTunesAPI)

LOOKUP_BODY = {"results": [{"trackId": 1739659144, "previewUrl": "https://audio-ssl.itunes.apple.com/preview.m4a"}]}

class FakeUROpen:
    def __init__(self, body):
        self.body = json.dumps(body).encode()
        self.headers = {"Content-Type": "application/json"}
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False
    def read(self):
        return self.body

captured = {}
def fake_urlopen_it(req, timeout=None):
    captured["url"] = req.full_url
    return FakeUROpen(LOOKUP_BODY)

IT.urllib.request.urlopen = fake_urlopen_it
su = it.get_stream_url("1739659144")
check("iT: /lookup?id= используется", "itunes.apple.com/lookup" in captured.get("url", "") and "id=1739659144" in captured.get("url", ""),
      captured.get("url", ""))
check("iT: preview нужного трека", su == "https://audio-ssl.itunes.apple.com/preview.m4a", str(su))

# preview у другого трека в выдаче -> None (только точный id)
LOOKUP_OTHER = {"results": [{"trackId": 999, "previewUrl": "https://wrong.m4a"}]}
IT.urllib.request.urlopen = lambda req, timeout=None: FakeUROpen(LOOKUP_OTHER)
su2 = it.get_stream_url("1739659144")
check("iT: чужой preview отбраковывается", su2 is None, str(su2))
IT.urllib.request.urlopen = orig_urlopen

# ============================================================
# 5. YouTube
# ============================================================
print("\n--- YouTube ---")
yt = YT.YouTubeAPI()
a_off = yt._build_attempts(allow_explicit=False, cookies=None)
labels_off = [l for l, _ in a_off]
check("YT: 18+ выкл — default + bot-цепочка без дублей",
      labels_off == ["default", "ios", "android", "tv", "web_embedded"], f"got {labels_off}")
a_on = yt._build_attempts(allow_explicit=True, cookies=None)
labels_on = [l for l, _ in a_on]
check("YT: 18+ вкл — обходчики первыми, потом bot-цепочка",
      labels_on == ["default", "tv_embedded", "web_embedded", "android", "ios", "tv"], f"got {labels_on}")
# все попытки имеют extractor_args кроме default
check("YT: default без extractor_args", a_off[0][1].get("extractor_args") is None)
check("YT: остальные с player_client", all("extractor_args" in o for _, o in a_off[1:]))

# ============================================================
print("\n" + "=" * 60)
print(f"ИТОГ: PASS={len(PASS)} FAIL={len(FAIL)}")
if FAIL:
    print("Провалены:")
    for f in FAIL:
        print("  -", f)
    sys.exit(1)
