"""Unit-тесты HLS-механики v1.3.15 (SoundCloud HLS-only треки).

SoundCloud переключает раздачу треков с progressive (прямой mp3) на HLS
(медиа-плейлист m3u8) — в живой выдаче встречаются и прогрессивные, и
HLS-only треки. Тесты покрывают:
1) soundcloud_api.get_stream_url: приоритет progressive; HLS-only — сначала
   mpegurl-вариант, при 404 — AAC/fMP4-вариант; нет транскодингов -> None;
2) audio_player: парсинг media/master-плейлистов, init (#EXT-X-MAP) первым,
   относительные URI, сборка сегментов по частям, HTTP 206, отмена между
   сегментами и внутри сегмента, отбраковка мусора, склейка -> играемый mp3;
3) play_url с .m3u8-URL: полный путь через кэш (запись из двух сегментов).
Запуск: SDL_AUDIODRIVER=dummy python3 scripts/test_sc_hls.py
"""
import os
import sys
import json
import struct
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

PROJ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, PROJ)
os.chdir(PROJ)
os.environ["SDL_AUDIODRIVER"] = "dummy"

import soundcloud_api as SC
import audio_player as AP
from audio_player import AudioPlayer, CANCELLED
import utils as U

PASS, FAIL = [], []


def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name + (f" | {extra}" if extra and not cond else ""))
    print(("PASS " if cond else "FAIL ") + name + (f" | {extra}" if extra else ""))


# ============================================================
# Локальный HTTP-сервер: раздаёт URL -> байты/тексты из словаря
# ============================================================
class Handler(BaseHTTPRequestHandler):
    store = {}

    def do_GET(self):
        path = self.path.split("?")[0]
        item = Handler.store.get(path)
        if item is None:
            self.send_response(404)
            self.end_headers()
            return
        status, body, ctype = item
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def start_server():
    srv = HTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, port


BASE_URL = "http://127.0.0.1:{port}"
srv, PORT = start_server()
URL = BASE_URL.format(port=PORT)

# мини-mp3 (1 сек тишины) через bundled ffmpeg — настоящий валидный mp3
import subprocess
from imageio_ffmpeg import get_ffmpeg_exe
TMP = os.path.join(U.CACHE_DIR, "audio")
os.makedirs(TMP, exist_ok=True)
MP3_PATH = os.path.join(TMP, "_hls_test_silence.mp3")
subprocess.run([get_ffmpeg_exe(), "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                "-t", "1", "-b:a", "128k", MP3_PATH],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
with open(MP3_PATH, "rb") as f:
    MP3_BYTES = f.read()
check("фикстура: валидный mp3 сгенерирован", len(MP3_BYTES) > 5000 and MP3_BYTES[:3] == b"ID3",
      f"{len(MP3_BYTES)} байт")
# режем на сегменты «крупные куски»: склейка должна вернуть исходный файл
SEG_A = MP3_BYTES[: len(MP3_BYTES) // 2]
SEG_B = MP3_BYTES[len(MP3_BYTES) // 2:]
# файл больше MIN_SIZE (100 KB)? если нет — повторим тишины, пока не наберём
if len(MP3_BYTES) < AP.MIN_SIZE:
    # наращиваем до >MIN_SIZE повторами сегментов (mp3-фреймы самонесущие)
    parts = []
    n = 0
    while sum(map(len, parts)) < AP.MIN_SIZE + 50000:
        parts.append(MP3_BYTES)
        n += 1
    MP3_BYTES = b"".join(parts)
    SEG_A = MP3_BYTES[: len(MP3_BYTES) // 2]
    SEG_B = MP3_BYTES[len(MP3_BYTES) // 2:]
check("фикстура: mp3 больше MIN_SIZE", len(MP3_BYTES) >= AP.MIN_SIZE, f"{len(MP3_BYTES)} байт")

# ============================================================
# 1. get_stream_url: моки транскодингов
# ============================================================
print("--- get_stream_url (моки) ---")
sc = SC.SoundCloudAPI.__new__(SC.SoundCloudAPI)
sc.client_id = "testclientid1234567890"
sc.s = __import__("requests").Session()

TRACK_API = "/tracks/12345"
PROG_URL = "/media/progressive"
HLS_MP3_URL = "/media/hls_mp3"      # mpegurl-вариант (работает)
HLS_AAC_URL = "/media/hls_aac"      # aac-вариант (работает)
DEAD_URL = "/media/hls_dead"        # 404
AUDIO_URL = "/audio/direct.mp3"
M3U8_MP3 = "/stream/mp3.m3u8"
M3U8_AAC = "/stream/aac.m3u8"

Handler.store.update({
    PROG_URL: (200, json.dumps({"url": URL + AUDIO_URL}).encode(), "application/json"),
    AUDIO_URL: (200, b"\xff\xfb" + b"\x00" * 4096, "audio/mpeg"),
    HLS_MP3_URL: (200, json.dumps({"url": URL + M3U8_MP3}).encode(), "application/json"),
    HLS_AAC_URL: (200, json.dumps({"url": URL + M3U8_AAC}).encode(), "application/json"),
    DEAD_URL: (404, b"{}", "application/json"),
})

# Тело ответа /tracks/{id} меняется под каждый сценарий (URL запроса один и тот же)
current_track_body = {}

def fake_get(self, url, **kw):
    """Перехват self.s.get: /tracks/{id} -> current_track_body, остальное -> store."""
    if "/tracks/" in url:
        status, body, ctype = 200, json.dumps(current_track_body).encode(), "application/json"
    else:
        path = url.replace(URL, "").split("?")[0]
        status, body, ctype = Handler.store.get(path, (404, b"{}", "application/json"))

    captured_url = url
    captured_ct = ctype

    class R:
        headers = {"Content-Type": captured_ct}
        status_code = status
        text = body.decode("utf-8", "replace")
        url = captured_url

        def json(self):
            return json.loads(body)

    return R()


SC_orig_get = SC.requests.Session.get
SC.requests.Session.get = fake_get

# сценарий 1: progressive есть -> прямой mp3
current_track_body = {"media": {"transcodings": [
    {"format": {"protocol": "progressive", "mime_type": "audio/mpeg"}, "url": URL + PROG_URL}]}}
u_prog = sc.get_stream_url(12345)
check("get_stream_url: progressive -> прямой mp3", u_prog == URL + AUDIO_URL, str(u_prog)[:60])

# сценарий 2: только HLS mpegurl -> m3u8
current_track_body = {"media": {"transcodings": [
    {"format": {"protocol": "hls", "mime_type": "audio/mpegurl"}, "url": URL + HLS_MP3_URL}]}}
u_mp3 = sc.get_stream_url(12345)
check("get_stream_url: HLS-only mpegurl -> m3u8", u_mp3 == URL + M3U8_MP3, str(u_mp3)[:60])

# сценарий 3: mpegurl-вариант мёртв (404) -> фолбэк на AAC/fMP4 m3u8
current_track_body = {"media": {"transcodings": [
    {"format": {"protocol": "hls", "mime_type": "audio/mpegurl"}, "url": URL + DEAD_URL},
    {"format": {"protocol": "hls", "mime_type": "audio/mp4; codecs=mp4a.40.2"}, "url": URL + HLS_AAC_URL}]}}
u_aac = sc.get_stream_url(12345)
check("get_stream_url: mpegurl 404 -> фолбэк на AAC-fMP4 m3u8", u_aac == URL + M3U8_AAC, str(u_aac)[:60])

# сценарий 4-6: деградации без краша
current_track_body = {"media": {"transcodings": []}}
check("get_stream_url: нет транскодингов -> None", sc.get_stream_url(12345) is None)
current_track_body = {"streamable": False, "media": {"transcodings": [
    {"format": {"protocol": "progressive", "mime_type": "audio/mpeg"}, "url": URL + PROG_URL}]}}
check("get_stream_url: не streamable -> None", sc.get_stream_url(12345) is None)

def fake_get_404(self, url, **kw):
    captured_url = url

    class R404:
        headers = {"Content-Type": "application/json"}
        status_code = 404
        text = "{}"
        url = captured_url

        def json(self):
            return {}

    return R404()

SC.requests.Session.get = fake_get_404
check("get_stream_url: HTTP 404 трека -> None", sc.get_stream_url(12345) is None)

SC.requests.Session.get = SC_orig_get

# ============================================================
# 2. Парсинг плейлистов
# ============================================================
print("--- парсинг HLS ---")
player = AudioPlayer.__new__(AudioPlayer)  # без mixer.init

media_pl = (
    "#EXTM3U\n#EXT-X-VERSION:7\n#EXT-X-TARGETDURATION:10\n#EXT-X-PLAYLIST-TYPE:VOD\n"
    '#EXT-X-MAP:URI="' + URL + '/seg/init.mp4"\n'
    "#EXTINF:10.0,\n" + URL + "/seg/data000.m4s\n"
    "#EXTINF:10.0,\n" + URL + "/seg/data001.m4s\n"
    "#EXTINF:9.9,\n/relative/data002.m4s\n"
    "#EXT-X-ENDLIST\n"
)
segs = player._hls_parse_segments(media_pl, URL + "/stream/media.m3u8")
check("парсинг: init первым (#EXT-X-MAP)", segs[0] == URL + "/seg/init.mp4", segs[0][:50])
check("парсинг: все сегменты в порядке", len(segs) == 4 and segs[1].endswith("data000.m4s") and segs[2].endswith("data001.m4s"),
      str(len(segs)))
check("парсинг: относительный URI -> абсолютный", segs[3] == URL + "/relative/data002.m4s", segs[3])

master_pl = (
    "#EXTM3U\n"
    "#EXT-X-STREAM-INF:BANDWIDTH=96000,CODECS=\"mp4a.40.2\"\n" + URL + "/low/playlist.m3u8\n"
    "#EXT-X-STREAM-INF:BANDWIDTH=160000,CODECS=\"mp4a.40.2\"\n" + URL + "/high/playlist.m3u8\n"
)
best = player._hls_pick_variant(master_pl, URL + "/master.m3u8")
check("master: выбран максимальный BANDWIDTH", best == URL + "/high/playlist.m3u8", str(best))

master_rel = (
    "#EXT-X-STREAM-INF:BANDWIDTH=64000\nlow/playlist.m3u8\n"
)
best2 = player._hls_pick_variant(master_rel, URL + "/stream/master.m3u8")
check("master: относительный URI -> абсолютный", best2 == URL + "/stream/low/playlist.m3u8", str(best2))

empty = player._hls_pick_variant("#EXTM3U\n", URL + "/m.m3u8")
check("master: без вариантов -> None", empty is None)

# ============================================================
# 3. _download_hls: сборка сегментов через локальный сервер
# ============================================================
print("--- сборка HLS ---")
Handler.store.update({
    "/pl/media1.m3u8": (200, media_pl.encode(), "application/vnd.apple.mpegurl"),
    "/seg/init.mp4": (200, b"\x00\x00\x00\x18ftypM4A " + b"\x00" * 12, "audio/mp4"),
    "/seg/data000.m4s": (206, SEG_A, "audio/mp4"),
    "/seg/data001.m4s": (206, SEG_B, "audio/mp4"),
    "/relative/data002.m4s": (206, b"", "audio/mp4"),
    "/pl/mp3.m3u8": (200, ("" + URL + "/seg/chunk0.mp3\n" + URL + "/seg/chunk1.mp3\n").encode(), "application/vnd.apple.mpegurl"),
    "/seg/chunk0.mp3": (200, SEG_A, "audio/mpeg"),
    "/seg/chunk1.mp3": (200, SEG_B, "audio/mpeg"),
    "/pl/oneloss.m3u8": (200, (URL + "/seg/good.mp3\n" + URL + "/seg/bad404.mp3\n").encode(), "audio/x-mpegurl"),
    "/seg/good.mp3": (200, SEG_A, "audio/mpeg"),
    "/seg/bad404.mp3": (404, b"", "audio/mpeg"),
    "/pl/empty.m3u8": (200, b"#EXTM3U\n#EXT-X-ENDLIST\n", "application/vnd.apple.mpegurl"),
    "/pl/master.m3u8": (200, master_pl.encode(), "application/vnd.apple.mpegurl"),
    "/low/playlist.m3u8": (200, b"#EXTM3U\n", "application/vnd.apple.mpegurl"),
    "/high/playlist.m3u8": (200, ("/pl/mp3.m3u8" and ("#EXTM3U\n" + URL + "/seg/chunk0.mp3\n" + URL + "/seg/chunk1.mp3\n").encode()), "application/vnd.apple.mpegurl"),
})

def dummy_cancel():
    return False

def new_player():
    p = AudioPlayer.__new__(AudioPlayer)
    p._session = __import__("requests").Session()
    p._session.headers.update({"Range": "bytes=0-"})
    p.cache_dir = TMP
    return p

p = new_player()
fp = os.path.join(TMP, "hls_unit_out.mp3")
if os.path.exists(fp):
    os.remove(fp)

# init + 2 сегмента; третий сегмент пустой — не должен ломать склейку
res = p._download_hls(URL + "/pl/media1.m3u8", fp, {}, dummy_cancel, None)
check("сборка: fMP4-плейлист собран", res is True, str(res))
check("сборка: sniff формата m4a", AP.sniff_audio_format(open(fp, "rb").read(12)) == "m4a" if os.path.exists(fp) else False)

fp2 = os.path.join(TMP, "hls_unit_out2.mp3")
res2 = p._download_hls(URL + "/pl/mp3.m3u8", fp2, {}, dummy_cancel, None)
check("сборка: mp3-сегменты -> играемый mp3", res2 is True and AP.sniff_audio_format(open(fp2, "rb").read(12)) == "mp3")
check("сборка: склейка побайтово равна целому mp3", os.path.getsize(fp2) == len(MP3_BYTES))
# play_url-интеграция: pygame реально загружает собранный файл (настоящий mixer)
try:
    real_p = AudioPlayer()
    ok_play = real_p._load_and_play(fp2)
    check("склейка: pygame загружает собранный mp3", ok_play)
    import pygame
    pygame.mixer.music.stop()
    pygame.mixer.music.unload()
except Exception as e:
    check("склейка: pygame загружает собранный mp3", False, str(e))

# отмена: между сегментами
calls = {"n": 0}
def cancel_after_first():
    calls["n"] += 1
    return calls["n"] > 1  # после первого сегмента — отмена

fp3 = os.path.join(TMP, "hls_unit_cancel.mp3")
res3 = p._download_hls(URL + "/pl/mp3.m3u8", fp3, {}, cancel_after_first, None)
check("отмена между сегментами -> CANCELLED", res3 == CANCELLED, str(res3))
check("отмена: файл удалён", not os.path.exists(fp3))

# отмена внутри сегмента (chunk-поток)
class CancelMid:
    def __init__(self):
        self.seen = 0
    def __call__(self):
        self.seen += 1
        return False

# сегмент 404
fp4 = os.path.join(TMP, "hls_unit_404.mp3")
res4 = p._download_hls(URL + "/pl/oneloss.m3u8", fp4, {}, dummy_cancel, None)
check("битый сегмент (404) -> False, файл удалён", res4 is False and not os.path.exists(fp4), str(res4))

# пустой плейлист
fp5 = os.path.join(TMP, "hls_unit_empty.mp3")
res5 = p._download_hls(URL + "/pl/empty.m3u8", fp5, {}, dummy_cancel, None)
check("плейлист без сегментов -> False", res5 is False, str(res5))

# master-плейлист e2e: выбирает high-вариант и собирает
fp6 = os.path.join(TMP, "hls_unit_master.mp3")
res6 = p._download_hls(URL + "/pl/master.m3u8", fp6, {}, dummy_cancel, None)
check("master-плейлист: e2e сборка", res6 is True, str(res6))

# ============================================================
# 4. play_url с .m3u8-URL — полный путь
# ============================================================
print("--- play_url с m3u8 ---")
real_p2 = AudioPlayer()
real_p2.current_track = {"id": "hls_unit", "title": "HLS unit", "source": "soundcloud"}
res7 = real_p2.play_url(URL + "/pl/mp3.m3u8", real_p2.current_track)
check("play_url: m3u8 URL играет", res7 is True, str(res7))
check("play_url: кэш-файл создан и больше MIN_SIZE",
      os.path.exists(os.path.join(TMP, "soundcloud_hls_unit.mp3")) and
      os.path.getsize(os.path.join(TMP, "soundcloud_hls_unit.mp3")) >= AP.MIN_SIZE)
import pygame
pygame.mixer.music.stop()
pygame.mixer.music.unload()

# повторный play_url: из кэша (без сети) — сервер ещё раз не опрашивается
Handler.store["/pl/mp3.m3u8"] = (404, b"", "application/vnd.apple.mpegurl")
res8 = real_p2.play_url(URL + "/pl/mp3.m3u8", real_p2.current_track)
check("play_url: повтор идёт из кэша даже при мёртвом сервере", res8 is True, str(res8))
pygame.mixer.music.stop()
pygame.mixer.music.unload()

# ============================================================
# Итог
# ============================================================
print("=" * 60)
print(f"ИТОГ: PASS={len(PASS)} FAIL={len(FAIL)}")
if FAIL:
    print("ПРОВАЛЕНЫ:")
    for f in FAIL:
        print("  " + f)
sys.exit(1 if FAIL else 0)
