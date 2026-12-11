"""
Импорт плейлистов из разных сервисов (v1.3.28).

Как это устроено «в мире»: у сервисов нет единого стандарта, поэтому берём
те же каналы, что и массовые конвертеры плейлистов:

1. ПО ССЫЛКЕ (без API-ключей и авторизации):
   - YouTube / YouTube Music — плейлист целиком через yt-dlp (он уже
     входит в плеер), flat-извлечение: названия + каналы, без скачивания.
   - Spotify — публичная embed-страница open.spotify.com/embed/playlist/<id>
     (внутри __NEXT_DATA__ лежит trackList: название, артист, длительность).
     Так работают почти все «конвертеры Spotify» без логина и ключей.
   - Deezer — публичный API api.deezer.com/playlist/<id> (тот же сервер,
     что уже используется поиском плеера; ключей не требует).

2. ФАЙЛОМ (стандартные форматы обмена между плеерами и сервисами):
   - M3U/M3U8, PLS, XSPF — обычные форматы списков (Экспорт из MediaMonkey,
     foobar2000, VLC, MusicBee, многих онлайн-сервисов);
   - CSV — то, что отдаёт Exportify («экспорт плейлиста Spotify в CSV»)
     и другие экспортеры (колонки Title/Artist, Duration (ms) и т.п.);
   - TXT/JSON — построчный список «Исполнитель - Трек» / собственный экспорт.

3. ВСТАВКОЙ ТЕКСТА: список «Исполнитель - Трек» одной пачкой — работает
   для ЛЮБОГО сервиса (VK Музыка, Яндекс Музыка, Apple Music и прочие,
   где файл/ссылку не вытащить): скопировал список — вставил — подобрались.

После импорта каждый пункт (artist+title) подбирается в наших источниках
(YouTube для полных треков, дальше Deezer preview / Audius / HearThis) —
см. match_entry(). Найденные треки сохраняются в плейлисте и играются
как обычная очередь.
"""
import os
import re
import csv
import json
import time
import html
import difflib
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET

from utils import log_info, log_error

LIMIT = 500           # максимум пунктов из одного источника
NET_TIMEOUT = 15

_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")

# Мусор в названиях YouTube-треков: (Official Video), [4K], HD, lyrics...
_JUNK_PATTERNS = (
    r"\((?:official\s*)?(?:music\s*)?(?:video|audio|lyric[s]?|visualizer|mv|hd|4k|hq)\s*(?:video|audio|lyrics?)?\s*\)",
    r"\[(?:official\s*)?(?:music\s*)?(?:video|audio|lyric[s]?|mv|hd|4k|hq)\s*(?:video|audio|lyrics?)?\s*\]",
    r"\b(?:official|remastered|remaster|lyric[s]?\s*video|audio\s*only|full\s*video|visualizer)\b",
    r"\b(?:hd|hq|4k|8k)\b",
    r"\((?:feat|ft)\.[^)]*\)",   # вынесем feat. отдельно — не мусор, а часть артиста
)


def guess_artist_title(text):
    """«Artist - Track» / «Artist — Track» / «Artist – Track» / «Artist | Track»
    -> (artist, title). Пунктуационные тире внутри названий встречаются,
    поэтому делим по ПЕРВОМУ разделителю-тире, но «X-Files» (без пробелов
    вокруг дефиса) не режем.
    Нумерация списка («01.», «01)», «01 - Artist - Track», «01 Artist - Track»)
    распознаётся и отбрасывается: так копируют списки из VK/комментов."""
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    # ведущая нумерация с явным разделителем или нулевой паддинг («01.», «02)",
    # «01 -», «01 Artist» — но не «50 Cent»: число без нуля в начале не трогаем)
    s = re.sub(r"^\d{1,3}[\.\)]\s+", "", s)
    s = re.sub(r"^0\d{1,2}\s*[-–—]\s*", "", s)   # «01 - Artist» — номер с тире
    s = re.sub(r"^0\d{1,2}\s+", "", s)
    for sep in (" — ", " – ", " - ", " —", "– ", " | "):
        if sep in s:
            artist, title = s.split(sep, 1)
            artist = artist.strip()
            # «01 - Artist - Track»: первая часть — только номер, значит
            # настоящий исполнитель — во второй части
            if artist.isdigit():
                rest = title
                for sep2 in (" — ", " – ", " - ", " | "):
                    if sep2 in rest:
                        artist, title = rest.split(sep2, 1)
                        artist, title = artist.strip(), _clean_title(title)
                        break
                else:
                    artist, title = "", _clean_title(rest)
                if artist or title:
                    return artist[:120], title[:200]
                return "", ""
            if artist and title:
                return artist[:120], _clean_title(title)[:200]
    # разделителя нет — вся строка это название
    return "", _clean_title(s)[:200]


def _clean_title(s):
    """Чистит название от типичного YouTube-мусора и «01.» внутри."""
    s = re.sub(r"^\d{1,3}[\.\)]\s+", "", str(s or "")).strip()
    for pat in _JUNK_PATTERNS:
        s = re.sub(pat, " ", s, flags=re.I)
    return re.sub(r"\s+", " ", s).strip(" -–—|")


def _fmt_dur(ms):
    try:
        s = max(0, int(ms) // 1000)
        return f"{s // 60}:{s % 60:02d}"
    except Exception:
        return ""


def entry(artist, title, duration=0, origin_url=""):
    """Пункт плейлиста с длительностью в мс."""
    return {"artist": (artist or "").strip(), "title": (title or "").strip(),
            "duration": int(duration or 0),
            "duration_str": _fmt_dur(duration or 0),
            "origin_url": (origin_url or "").strip(), "matched": None}


# ============================================================
# РАСПАЗНАВАНИЕ ССЫЛОК
# ============================================================

def _pl_id_from_url(url, service):
    """Достаёт id плейлиста из ссылки сервиса. None = это не ссылка сервиса."""
    u = (url or "").strip()
    if service == "youtube":
        m = re.search(r"[?&]list=([A-Za-z0-9_\-]{12,})", u)
        if m:
            return m.group(1)
        m = re.search(r"music\.youtube\.com/playlist\?list=([A-Za-z0-9_\-]{12,})", u)
        if m:
            return m.group(1)
        return None
    if service == "spotify":
        m = re.search(r"playlist[/:]([A-Za-z0-9]{22})", u)
        return m.group(1) if m else None
    if service == "deezer":
        m = re.search(r"/playlist/(\d+)", u)
        return m.group(1) if m else None
    return None


def detect_url(url):
    """Ссылка -> имя сервиса ('youtube' | 'spotify' | 'deezer') | None.
    Ссылки SoundCloud/VK/Yandex не поддерживаем напрямую — они падают в
    понятную ошибку, а список треков можно импортировать вставкой текста."""
    u = (url or "").strip().lower()
    if not u:
        return None
    if "youtube.com" in u or "youtu.be" in u or "music.youtube.com" in u:
        return "youtube"
    if "open.spotify.com" in u or "spotify:playlist" in u:
        return "spotify"
    if "deezer.com" in u or "deezer.page.link" in u:
        return "deezer"
    if "soundcloud.com" in u:
        return "soundcloud"
    if "music.yandex" in u or "vk.com/music" in u or "vk.com/audios" in u:
        return "unsupported_ru"
    return None


def _http_get(url, timeout=NET_TIMEOUT):
    req = urllib.request.Request(url, headers={"User-Agent": _UA, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


# ============================================================
# URL-ИМПОРТ: YouTube / Spotify / Deezer
# ============================================================

def from_url(url, limit=LIMIT, yt_playlist_fn=None):
    """Главный вход: ссылка на плейлист -> (name, entries, source) | (None, err, None).

    yt_playlist_fn(url, limit) инъецируется снаружи (yt-dlp живёт в отдельном
    процессе воркера) — этот модуль никогда не импортирует yt_dlp.
    """
    raw = (url or "").strip()
    if not raw:
        return None, "Пустая ссылка", None
    if not re.match(r"https?://", raw):
        raw = "https://" + raw
    service = detect_url(raw)
    if service in ("soundcloud",):
        return None, "SoundCloud-плейлисты по ссылке не поддерживаются — скопируйте треки списком и вставьте текстом", None
    if service == "unsupported_ru":
        return None, "Ссылки этого сервиса не поддерживаются — скопируйте треки списком и вставьте текстом (или сохраните в TXT/M3U)", None
    if service is None:
        return None, "Неизвестный сервис: ожидается ссылка YouTube / Spotify / Deezer", None

    pl_id = _pl_id_from_url(raw, service)
    if not pl_id:
        return None, "В ссылке нет id плейлиста (нужна ссылка именно на ПЛЕЙЛИСТ)", None

    try:
        if service == "youtube":
            if not callable(yt_playlist_fn):
                return None, "YouTube-воркер недоступен", None
            name, tracks = yt_playlist_fn(raw, limit)
            entries = []
            for t in tracks:
                # В flat-выдаче YouTube артист часто «зашит» в название
                artist, title = guess_artist_title(t.get("title", ""))
                if not artist:
                    artist = (t.get("uploader") or "").replace(" - Topic", "").strip()
                entries.append(entry(artist, title or t.get("title", ""),
                                     duration=t.get("duration") or 0,
                                     origin_url=t.get("url", "")))
            return (name or "YouTube плейлист"), entries, service

        if service == "spotify":
            return _spotify_playlist(pl_id, limit)
        if service == "deezer":
            return _deezer_playlist(pl_id, limit)
    except Exception as e:
        log_error(f"Import {service} {pl_id}", e)
        return None, f"Ошибка сети ({service})", None
    return None, "Неизвестный сервис", None


def _spotify_playlist(pl_id, limit):
    """Spotify без ключей: embed-страница плейлиста -> __NEXT_DATA__ -> trackList.
    Проверено на живых плейлистах: не требует авторизации."""
    html = _http_get(f"https://open.spotify.com/embed/playlist/{pl_id}")
    m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>',
                  html, re.S)
    if not m:
        return None, "Spotify не отдал данные плейлиста (приватный или удалён плейлист?)", None
    data = json.loads(m.group(1))
    entity = (((data.get("props") or {}).get("pageProps") or {})
              .get("state") or {}).get("data", {}).get("entity") or {}
    tl = entity.get("trackList") or []
    name = entity.get("title") or entity.get("name") or "Spotify плейлист"
    if not tl:
        return None, "Spotify вернул пустой список (плейлист приватный — сделайте его публичным)", None
    entries = []
    for t in tl[:limit]:
        # subtitle = «Артист», бывает через запятую несколько — оставляем как есть
        sid = (t.get("uri") or "").replace("spotify:track:", "")
        entries.append(entry(t.get("subtitle") or t.get("artist") or "",
                             t.get("title") or "",
                             duration=t.get("duration") or 0,
                             origin_url=f"https://open.spotify.com/track/{sid}" if sid else ""))
    return name, entries, "spotify"


def _deezer_playlist(pl_id, limit):
    """Deezer публичный API (без ключей) + проход по страницам tracks.next."""
    base = f"https://api.deezer.com/playlist/{pl_id}"
    data = json.loads(_http_get(base + "?limit=100"))
    if data.get("error") and not data.get("title"):
        msg = (data.get("error") or {}).get("message") or "Deezer вернул ошибку"
        return None, msg, None
    name = data.get("title") or "Deezer плейлист"
    entries, seen = [], 0
    tracks = data.get("tracks") or {}
    while True:
        for t in (tracks.get("data") or []):
            if len(entries) >= limit:
                break
            entries.append(entry((t.get("artist") or {}).get("name", ""),
                                 t.get("title", ""),
                                 duration=(t.get("duration") or 0) * 1000))
        seen += len(tracks.get("data") or [])
        nxt = tracks.get("next")
        if len(entries) >= limit or not nxt or seen > limit:
            break
        try:
            tracks = json.loads(_http_get(nxt))
        except Exception:
            break
    return name, entries, "deezer"


# ============================================================
# ФАЙЛОВЫЙ ИМПОРТ: M3U / PLS / XSPF / CSV / TXT / JSON
# ============================================================

_EXTHandlers = {"m3u", "m3u8", "pls", "xspf", "csv", "txt", "json"}


def from_file(path, limit=LIMIT):
    """Файл плейлиста -> (name, entries, source) | (None, err, None)."""
    path = str(path or "").strip().strip('"')
    if not path or not os.path.exists(path):
        return None, "Файл не найден", None
    ext = os.path.splitext(path)[1].lower().lstrip(".")
    name = os.path.splitext(os.path.basename(path))[0]
    try:
        if ext in ("m3u", "m3u8"):
            return _parse_m3u(path, limit)
        if ext == "pls":
            return _parse_pls(path, limit)
        if ext == "xspf":
            return _parse_xspf(path, limit)
        if ext == "csv":
            return _parse_csv(path, limit)
        if ext == "json":
            return _parse_json(path, limit)
        if ext == "txt":
            with open(path, "r", encoding="utf-8") as f:   # строгое utf-8 -> cp1251-фолбэк
                return from_text(f.read(), name_hint=name, limit=limit)
    except UnicodeDecodeError:
        # M3U/CSV в cp1251 — обычное дело для старых экспортеров Windows
        try:
            with open(path, "r", encoding="cp1251", errors="replace") as f:
                text = f.read()
            if ext in ("m3u", "m3u8"):
                return _parse_m3u_from_text(text, name, limit)
            if ext == "pls":
                return _parse_pls_from_text(text, name, limit)
            if ext in ("txt", "csv", "json") or ext == "xspf":
                if ext == "csv":
                    return _parse_csv(path, limit)
                if ext == "json":
                    return _parse_json(path, limit)
                if ext == "xspf":
                    return _parse_xspf(path, limit)
                return from_text(text, name_hint=name, limit=limit)
        except Exception as e:
            log_error("Import file (cp1251 fallback)", e)
        return None, "Не удалось прочитать файл (кодировка?)", None
    except Exception as e:
        log_error("Import file", e)
        return None, "Не удалось разобрать файл", None
    return None, f"Неподдерживаемый формат .{ext} (M3U/PLS/XSPF/CSV/TXT/JSON)", None


def _parse_m3u(path, limit):
    name = os.path.splitext(os.path.basename(path))[0]
    # ЧТЕНИЕ СТРОГОЕ: битая utf-8 кодировка рождает UnicodeDecodeError и
    # включит cp1251-фолбэк (errors="replace" здесь маскировал бы кодировку)
    with open(path, "r", encoding="utf-8") as f:
        return _parse_m3u_from_text(f.read(), name, limit)


def _parse_m3u_from_text(text, name, limit):
    """#EXTM3U / #EXTINF:123,Artist - Track / путь или URL построчно."""
    entries = []
    pending = {}   # данные последнего #EXTINF

    def flush_orphan():
        """EXTINF без следующей ресурсной строки (кривые файлы) — не теряем."""
        if pending.get("meta"):
            artist, title = guess_artist_title(pending["meta"])
            if title:
                entries.append(entry(artist, title, duration=pending.get("duration", 0)))

    for raw in text.splitlines():
        line = raw.strip("\ufeff").strip()
        if not line:
            continue
        if line.startswith("#EXTINF"):
            if pending.get("meta"):
                flush_orphan()   # два EXTINF подряд — первый без ресурса
            # #EXTINF:123,Artist - Track  (длительность в секундах)
            body = line.split(":", 1)[1] if ":" in line else ""
            dur_s, _, meta = body.partition(",")
            pending = {"duration": int(float(dur_s or 0) * 1000) if dur_s.strip() else 0,
                       "meta": meta.strip()}
            continue
        if line.startswith("#"):
            continue   # #EXTM3U, #EXTGRP и прочие директивы
        e = _entry_from_resource(line, pending)
        if e:
            entries.append(e)
            if len(entries) >= limit:
                break
        pending = {}
    flush_orphan()
    if not entries:
        return None, "В файле не нашлось треков", None
    return name, entries, "file"


def _entry_from_resource(line, pending):
    """Строка ресурса в M3U/PLS: URL сервиса -> по сервису; локальный файл
    -> пытаемся вытащить «Artist - Track» из имени файла."""
    low = line.lower()
    if low.startswith("http://") or low.startswith("https://"):
        service = detect_url(line)
        if service == "youtube":
            # отдельное видео — берём как пункт плейлиста (матч сделаем сами)
            artist, title = guess_artist_title(pending.get("meta") or line)
            return entry(artist, title, duration=pending.get("duration", 0), origin_url=line)
        if service in ("spotify", "deezer"):
            artist, title = guess_artist_title(pending.get("meta") or line)
            return entry(artist, title, duration=pending.get("duration", 0), origin_url=line)
        # стрим/радио-URL — как «Internet-стрим», играется напрямую
        artist, title = guess_artist_title(pending.get("meta") or line)
        return {"artist": artist, "title": title or line, "duration": pending.get("duration", 0),
                "duration_str": _fmt_dur(pending.get("duration", 0)), "origin_url": line,
                "matched": None, "stream": True}
    # локальный файл: «C:\Music\Artist - Track.mp3» -> «Artist - Track»
    base = os.path.splitext(os.path.basename(line))[0]
    artist, title = guess_artist_title(pending.get("meta") or base)
    if not title:
        return None
    e = entry(artist, title, duration=pending.get("duration", 0))
    e["local_path"] = line   # локальные mp3 играются напрямую, без подбора
    return e


def _parse_pls(path, limit):
    name = os.path.splitext(os.path.basename(path))[0]
    with open(path, "r", encoding="utf-8") as f:   # строгое utf-8 -> cp1251-фолбэк
        return _parse_pls_from_text(f.read(), name, limit)


def _parse_pls_from_text(text, name, limit):
    """[playlist] / File1=... / Title1=Artist - Track / Length1=123."""
    files, titles, durs = {}, {}, {}
    for raw in text.splitlines():
        line = raw.strip()
        m = re.match(r"^File(\d+)\s*=\s*(.+)$", line, re.I)
        if m:
            files[int(m.group(1))] = m.group(2).strip()
            continue
        m = re.match(r"^Title(\d+)\s*=\s*(.+)$", line, re.I)
        if m:
            titles[int(m.group(1))] = m.group(2).strip()
            continue
        m = re.match(r"^Length(\d+)\s*=\s*(.+)$", line, re.I)
        if m:
            try:
                durs[int(m.group(1))] = int(float(m.group(2))) * 1000
            except Exception:
                pass
    entries = []
    for idx in sorted(files):
        if len(entries) >= limit:
            break
        e = _entry_from_resource(files[idx], {"meta": titles.get(idx, ""),
                                              "duration": durs.get(idx, 0)})
        if e:
            entries.append(e)
    if not entries:
        return None, "В PLS не нашлось треков", None
    return name, entries, "file"


def _parse_xspf(path, limit):
    """XSPF (XML): <track><title/><creator/><location/><duration/>."""
    try:
        tree = ET.parse(path)
    except Exception as e:
        log_error("Import xspf", e)
        return None, "Битый XSPF (XML)", None
    root = tree.getroot()
    name = os.path.splitext(os.path.basename(path))[0]
    entries = []
    ns = ""
    if root.tag.startswith("{"):
        ns = root.tag.split("}")[0] + "}"
    for tr in root.iter(ns + "track"):
        if len(entries) >= limit:
            break
        def txt(tag):
            el = tr.find(ns + tag)
            return (el.text or "").strip() if el is not None and el.text else ""
        title, creator = txt("title"), txt("creator")
        loc = txt("location")
        dur = txt("duration")
        dur_ms = 0
        try:
            dur_ms = int(float(dur)) if dur else 0
        except Exception:
            pass
        if creator:
            artist, title2 = creator, title
        else:
            artist, title2 = guess_artist_title(title or loc or base_name(loc))
        if title2 or loc:
            e = entry(artist, title2 or base_name(loc), duration=dur_ms, origin_url=loc)
            if loc and not loc.lower().startswith("http"):
                e["local_path"] = html.unescape(loc)
            entries.append(e)
    if not entries:
        return None, "В XSPF не нашлось треков", None
    return name, entries, "file"


def base_name(loc):
    loc = html.unescape(str(loc or ""))
    return os.path.splitext(os.path.basename(loc.replace("\\", "/")))[0]


def _parse_csv(path, limit):
    """CSV от Exportify (экспорт Spotify) и универсальные экспортеры:
    ищем колонки title/track/название и artist/исполнитель, duration."""
    name = os.path.splitext(os.path.basename(path))[0]
    entries = []
    # utf-8-sig строго: BOM съедаем, а битая кодировка включит cp1251-фолбэк
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        sample = f.read(4096)
        f.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        except Exception:
            dialect = csv.excel
        reader = csv.DictReader(f, dialect=dialect)
        fields = {((fn or "").strip().lower()): fn for fn in (reader.fieldnames or [])}
        def col(*names):
            for n in names:
                if n in fields:
                    return fields[n]
            return None
        c_title = col("title", "track name", "track", "name", "song", "song name",
                      "трек", "название", "название трека")
        c_artist = col("artist", "artist name(s)", "artist name(s)", "artist names",
                       "artist name", "artists", "исполнитель", "исполнитель (и)", "артист")
        c_dur_ms = col("duration (ms)", "duration_ms", "duration ms", "длительность (мс)")
        c_dur_s = col("duration (s)", "duration_s", "length", "длительность (с)")
        c_dur_any = col("duration", "длительность")
        if not c_title:
            return None, "В CSV нет колонки Title/Трек", None
        for row in reader:
            if len(entries) >= limit:
                break
            title = (row.get(c_title) or "").strip()
            if not title or title.lower() == "title":
                continue
            artist = (row.get(c_artist) or "").strip() if c_artist else ""
            if not artist:
                artist, title = guess_artist_title(title)
            dur = 0
            for c, mul in ((c_dur_ms, 1), (c_dur_s, 1000), (c_dur_any, 1)):
                if c and row.get(c):
                    try:
                        dur = int(float(str(row.get(c)).strip()) * mul)
                        break
                    except Exception:
                        pass
            entries.append(entry(artist, title, duration=dur))
    if not entries:
        return None, "CSV пустой или без треков", None
    return name, entries, "file"


def _parse_json(path, limit):
    """JSON: собственный экспорт LRed или общий список словарей/строк."""
    name = os.path.splitext(os.path.basename(path))[0]
    with open(path, "r", encoding="utf-8") as f:   # строгое utf-8 -> cp1251-фолбэк
        data = json.load(f)
    return _from_json_data(data, name, limit)


def _from_json_data(data, name, limit):
    items = data
    if isinstance(data, dict):
        # наш формат экспорта: {"name": ..., "entries"/"tracks"/"items": [...]}
        name = data.get("name") or name
        items = data.get("entries") or data.get("tracks") or data.get("items") or []
    if not isinstance(items, list):
        return None, "JSON: ожидался список треков", None
    entries = []
    for it in items[:limit]:
        if isinstance(it, str):
            artist, title = guess_artist_title(it)
            e = entry(artist, title)
        elif isinstance(it, dict):
            artist = it.get("artist") or it.get("subtitle") or ""
            title = it.get("title") or it.get("name") or ""
            if not artist:
                artist, title = guess_artist_title(title)
            dur = it.get("duration") or it.get("duration_ms") or 0
            e = entry(artist, title, duration=dur if dur < 10 ** 7 else int(dur),
                      origin_url=str(it.get("url") or it.get("uri") or it.get("origin_url") or ""))
            m = it.get("matched")
            if isinstance(m, dict) and m.get("id") and m.get("source"):
                e["matched"] = m   # экспорт LRed: подобранные треки переживают перенос
        else:
            continue
        if e["title"]:
            entries.append(e)
    if not entries:
        return None, "JSON пустой или без треков", None
    return name, entries, "file"


# ============================================================
# ТЕКСТ: вставка списка «Исполнитель - Трек»
# ============================================================

def from_text(text, name_hint="", limit=LIMIT):
    """Многострочный список треков -> entries. Универсальный путь для
    сервисов без экспорта (VK, Яндекс Музыка, Apple Music)."""
    lines = [l.strip() for l in str(text or "").splitlines() if l.strip()]
    entries = []
    for line in lines[:limit]:
        # URL внутри текста — берём как ресурс (YouTube-видео и т.п.)
        if re.match(r"https?://", line, re.I):
            e = _entry_from_resource(line, {})
            if e:
                entries.append(e)
            continue
        artist, title = guess_artist_title(line)
        if title:
            entries.append(entry(artist, title))
    if not entries:
        return None, "В тексте не нашлось треков", None
    return (name_hint or "Вставленный список"), entries, "text"


# ============================================================
# ПОДБОР ТРЕКОВ (матчинг пунктов -> треки наших источников)
# ============================================================

def _norm_text(s):
    s = str(s or "").lower()
    s = re.sub(r"[\(\[\{].*?[\)\]\}]", " ", s)          # скобочные примеси
    s = re.sub(r"\b(feat|ft|featuring)\b.*", " ", s)
    s = re.sub(r"[^\w\sа-яё]", " ", s, flags=re.I | re.U)
    return re.sub(r"\s+", " ", s).strip()


def score_match(entry_artist, entry_title, track):
    """0..1 — насколько подобранный трек соответствует пункту плейлиста."""
    tr_title = _norm_text(track.get("title"))
    tr_artist = _norm_text(track.get("artist"))
    e_title = _norm_text(entry_title)
    e_artist = _norm_text(entry_artist)
    if not e_title and not tr_title:
        return 0.0
    t_sim = difflib.SequenceMatcher(None, e_title, tr_title).ratio() if e_title and tr_title else 0.0
    if not e_artist:
        return t_sim * 0.9
    a_sim = difflib.SequenceMatcher(None, e_artist, tr_artist).ratio() if tr_artist else 0.0
    # артист может целиком содержаться в названии YouTube-трека «Artist - Title»
    a_contains = 1.0 if e_artist and e_artist in tr_artist else 0.0
    a_part = max(a_sim, a_contains)
    return t_sim * 0.62 + a_part * 0.38


SCORE_MIN = 0.42   # ниже — считаем, что трек не нашёлся


def match_entry(e, yt_api, dz_api=None, au_api=None, hh_api=None, yt_limit=5):
    """Подбирает ОДИН пункт плейлиста в источниках плеера -> track dict | None.

    Порядок: YouTube (полные треки) -> Deezer (30с preview) -> Audius ->
    HearThis. У каждого кандидата считается score_match, берётся лучший
    выше порога. Любая сеть-ошибка источника не ломает подбор — просто
    переходим к следующему источнику.
    """
    q = f"{e.get('artist', '')} {e.get('title', '')}".strip() or e.get("title", "")
    if not q:
        return None

    best, best_score = None, 0.0

    def consider(tracks):
        nonlocal best, best_score
        for t in tracks or []:
            if not isinstance(t, dict) or not t.get("id") or not t.get("source"):
                continue
            sc = score_match(e.get("artist", ""), e.get("title", ""), t)
            if sc > best_score:
                best, best_score = t, sc

    for api, label in ((yt_api, "youtube"), (dz_api, "deezer"),
                       (au_api, "audius"), (hh_api, "hearthis")):
        if best_score >= 0.85:
            break   # почти точное совпадение — дальше не ищем (экономия сети)
        if api is None:
            continue
        try:
            consider(api.search(q, limit=yt_limit))
        except Exception as ex:
            log_error(f"Playlist match {label}", ex)
    return best if best_score >= SCORE_MIN else None
