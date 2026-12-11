"""
Bandcamp API — независимый парсинг MP3 URL из TralbumData.

v1.3.10:
- Поиск переведён на актуальный endpoint bandcamp.com
  POST /api/bcsearch_public_api/1/autocomplete_elastic (старый
  /api/fuzzysearch/1/autocomplete закрыт бот-защитой и возвращает HTML вместо JSON).
- get_stream_url возвращает (mp3_url, duration_sec) — длительность берём
  со страницы трека, т.к. elastic-поиск её не отдаёт.
"""
import re
import json
import html as html_mod
import requests
from utils import log_info, log_error, save_to_cache, cache_exists, get_cache_path

class BandcampAPI:
    # Актуальный endpoint поиска (его использует сам сайт bandcamp.com)
    SEARCH_URL = "https://bandcamp.com/api/bcsearch_public_api/1/autocomplete_elastic"
    # Старый endpoint — запасной (у части провайдеров ещё жив)
    SEARCH_URL_OLD = "https://bandcamp.com/api/fuzzysearch/1/autocomplete"

    def __init__(self):
        self.s = requests.Session()
        self.s.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept": "application/json, text/html",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": "https://bandcamp.com/",
        })

    # ============================================================
    # Поиск
    # ============================================================
    def search(self, query, limit=20):
        """Поиск треков через autocomplete_elastic (POST) + запасной fuzzysearch."""
        tracks = []
        try:
            r = self.s.post(
                self.SEARCH_URL,
                json={"search_text": query, "search_filter": "t", "full_page": False},
                headers={
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                    "Referer": "https://bandcamp.com/search",
                    "Origin": "https://bandcamp.com",
                    "Sec-Fetch-Dest": "empty",
                    "Sec-Fetch-Mode": "cors",
                    "Sec-Fetch-Site": "same-origin",
                },
                timeout=15,
            )
            r.raise_for_status()
            data = r.json()
            for item in data.get("auto", {}).get("results", []):
                if item.get("type") != "t":
                    continue
                tracks.append({
                    "id": item.get("id"),
                    "title": item.get("name", "Unknown"),
                    "artist": item.get("band_name", "Unknown"),
                    "album": item.get("album_name", ""),
                    "url": item.get("item_url_path") or item.get("item_url_root", ""),
                    "artwork_url": item.get("img") or "",
                    "duration": 0,               # elastic длительность не отдаёт — придёт со страницы трека
                    "duration_str": "",
                    "source": "bandcamp",
                })
                if len(tracks) >= limit:
                    break
            log_info(f"BC: найдено {len(tracks)} треков (elastic)")
            if tracks:
                return tracks
        except Exception as e:
            log_error("BC: ошибка elastic-поиска", e)
            # v1.3.30-фикс: частичные результаты elastic не смешиваем с fallback —
            # исключение посреди цикла оставляло непустой tracks, и fallback
            # дописывался поверх (дубли, превышение лимита).
            tracks = []

        # Запасной вариант — старый endpoint
        try:
            r = self.s.get(self.SEARCH_URL_OLD, params={"q": query}, timeout=15)
            r.raise_for_status()
            data = r.json()
            for item in data.get("results", []):
                if item.get("type") != "t":
                    continue
                tracks.append({
                    "id": item.get("id"),
                    "title": item.get("name", "Unknown"),
                    "artist": item.get("band_name", "Unknown"),
                    "album": "",
                    "url": item.get("url", ""),
                    "artwork_url": item.get("img", ""),
                    "duration": int(item.get("duration", 0) or 0),
                    "duration_str": self._fmt(item.get("duration", 0) or 0),
                    "source": "bandcamp",
                })
                if len(tracks) >= limit:
                    break
            log_info(f"BC: найдено {len(tracks)} треков (fuzzysearch)")
        except Exception as e:
            log_error("BC: ошибка поиска", e)
        return tracks

    # ============================================================
    # Stream URL
    # ============================================================
    def get_stream_url(self, track_url):
        """
        НЕЗАВИСИМЫЙ метод получения MP3 URL из Bandcamp.
        Парсит страницу трека, ищет TralbumData -> trackinfo -> file -> mp3-128.

        Возвращает (mp3_url, duration_sec) или (None, None).
        duration_sec — длительность трека со страницы (elastic-поиск её не даёт).
        """
        if not track_url:
            return None, None
        duration = None
        try:
            # Загружаем страницу трека как обычный браузер (document-навигация)
            r = self.s.get(track_url, timeout=15, headers={
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Sec-Fetch-Dest": "document",
                "Sec-Fetch-Mode": "navigate",
                "Sec-Fetch-Site": "none",
                "Upgrade-Insecure-Requests": "1",
            })
            r.raise_for_status()
            text = r.text

            mp3_url = None

            # === Метод 1: data-tralbum (самый надежный) ===
            m = re.search(r'data-tralbum="([^"]+)"', text)
            if m:
                try:
                    tralbum_json = html_mod.unescape(m.group(1))
                    tralbum = json.loads(tralbum_json)
                    trackinfo = tralbum.get("trackinfo", [])
                    if trackinfo and len(trackinfo) > 0:
                        file_info = trackinfo[0].get("file")
                        if file_info:
                            mp3_url = file_info.get("mp3-128")
                        d = trackinfo[0].get("duration") or tralbum.get("duration")
                        if d:
                            try:
                                duration = float(d)
                            except (TypeError, ValueError):
                                duration = None
                        if mp3_url:
                            log_info("BC: MP3 из data-tralbum")
                            return mp3_url, duration
                except Exception as e:
                    log_error("BC: ошибка парсинга data-tralbum", e)

            # === Метод 2: TralbumData в inline script ===
            m = re.search(r'var TralbumData = ({.+?});\s*</script>', text, re.DOTALL)
            if m:
                try:
                    json_str = m.group(1)
                    ti_m = re.search(r'"trackinfo":\s*(\[.+?\])', json_str, re.DOTALL)
                    if ti_m:
                        trackinfo = json.loads(ti_m.group(1))
                        if trackinfo and len(trackinfo) > 0:
                            file_info = trackinfo[0].get("file")
                            if file_info:
                                mp3_url = file_info.get("mp3-128")
                                if mp3_url:
                                    log_info("BC: MP3 из TralbumData")
                                    return mp3_url, duration
                except Exception as e:
                    log_error("BC: ошибка парсинга TralbumData", e)

            # === Метод 3: application/ld+json ===
            m = re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.DOTALL)
            if m:
                try:
                    ld = json.loads(m.group(1))
                    audio = ld.get("audio", {})
                    url = audio.get("url") or audio.get("contentUrl")
                    if url:
                        log_info("BC: MP3 из ld+json")
                        return url, duration
                except:
                    pass

            # === Метод 4: ищем <audio> тег ===
            m = re.search(r'<audio[^>]+src="([^"]+)"', text)
            if m:
                mp3_url = m.group(1)
                log_info("BC: MP3 из <audio> тега")
                return mp3_url, duration

            # Страница могла прийти бот-защитой (короткий HTML без трека)
            if len(text) < 5000 and "bandcamp" not in text[:500].lower():
                log_error("BC: страница трека закрыта бот-защитой (пустой ответ)")
            log_error("BC: MP3 URL не найден на странице")
            return None, duration

        except Exception as e:
            log_error("BC: ошибка получения stream URL", e)
            return None, None

    def download_cover(self, url):
        if not url:
            return None
        if cache_exists(url, "covers"):
            return str(get_cache_path(url, "covers"))
        try:
            r = self.s.get(url, timeout=10)
            r.raise_for_status()
            return save_to_cache(url, r.content, "covers")
        except Exception as e:
            log_error("BC: обложка", e)
            return None

    def _fmt(self, sec):
        s = int(sec)
        return f"{s//60}:{s%60:02d}"
