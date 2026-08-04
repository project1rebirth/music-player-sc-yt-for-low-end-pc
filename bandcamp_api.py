"""
Bandcamp API — независимый парсинг MP3 URL из TralbumData
"""
import re
import json
import html as html_mod
import requests
from utils import log_info, log_error, save_to_cache, load_from_cache, cache_exists, get_cache_path

class BandcampAPI:
    SEARCH_URL = "https://bandcamp.com/api/fuzzysearch/1/autocomplete"

    def __init__(self):
        self.s = requests.Session()
        self.s.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json, text/html",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": "https://bandcamp.com/",
        })

    def search(self, query, limit=20):
        """Поиск треков через Bandcamp fuzzysearch"""
        try:
            r = self.s.get(self.SEARCH_URL, params={"q": query}, timeout=15)
            r.raise_for_status()
            data = r.json()

            tracks = []
            for item in data.get("results", []):
                if item.get("type") != "t":
                    continue
                tracks.append({
                    "id": item.get("id"),
                    "title": item.get("name", "Unknown"),
                    "artist": item.get("band_name", "Unknown"),
                    "url": item.get("url", ""),
                    "artwork_url": item.get("img", ""),
                    "duration": item.get("duration", 0),
                    "duration_str": self._fmt(item.get("duration", 0)),
                    "source": "bandcamp",
                })
                if len(tracks) >= limit:
                    break

            log_info(f"BC: найдено {len(tracks)} треков")
            return tracks
        except Exception as e:
            log_error("BC: ошибка поиска", e)
            return []

    def get_stream_url(self, track_url):
        """
        НЕЗАВИСИМЫЙ метод получения MP3 URL из Bandcamp.
        Парсит страницу трека, ищет TralbumData -> trackinfo -> file -> mp3-128
        """
        if not track_url:
            return None
        try:
            # Загружаем страницу трека с браузерными заголовками
            r = self.s.get(track_url, timeout=15)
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
                            if mp3_url:
                                log_info("BC: MP3 из data-tralbum")
                                return mp3_url
                except Exception as e:
                    log_error("BC: ошибка парсинга data-tralbum", e)

            # === Метод 2: TralbumData в inline script ===
            m = re.search(r'var TralbumData = ({.+?});\s*</script>', text, re.DOTALL)
            if m:
                try:
                    json_str = m.group(1)
                    # Ищем trackinfo внутри JSON
                    ti_m = re.search(r'"trackinfo":\s*(\[.+?\])', json_str, re.DOTALL)
                    if ti_m:
                        trackinfo = json.loads(ti_m.group(1))
                        if trackinfo and len(trackinfo) > 0:
                            file_info = trackinfo[0].get("file")
                            if file_info:
                                mp3_url = file_info.get("mp3-128")
                                if mp3_url:
                                    log_info("BC: MP3 из TralbumData")
                                    return mp3_url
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
                        return url
                except:
                    pass

            # === Метод 4: ищем <audio> тег ===
            m = re.search(r'<audio[^>]+src="([^"]+)"', text)
            if m:
                mp3_url = m.group(1)
                log_info("BC: MP3 из <audio> тега")
                return mp3_url

            log_error("BC: MP3 URL не найден на странице")
            return None

        except Exception as e:
            log_error("BC: ошибка получения stream URL", e)
            return None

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
