"""
SoundCloud API — динамический парсинг client_id из JS sndcdn
"""
import re
import requests
from utils import log_info, log_error, save_to_cache, load_from_cache

class SoundCloudAPI:
    BASE = "https://api-v2.soundcloud.com"
    WEB = "https://soundcloud.com"

    def __init__(self):
        self.client_id = None
        self.s = requests.Session()
        self.s.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": "https://soundcloud.com/",
        })
        self._init_client_id()

    def _init_client_id(self):
        cached = load_from_cache("sc_cid_v5", "covers", binary=False)
        if cached and self._test(cached):
            self.client_id = cached
            log_info(f"SC client_id из кэша: {self.client_id[:16]}...")
            return
        try:
            cid = self._parse_cid()
            if cid and self._test(cid):
                self.client_id = cid
                save_to_cache("sc_cid_v5", self.client_id, "covers")
                log_info(f"SC client_id свежий: {self.client_id[:16]}...")
                return
        except Exception as e:
            log_error("SC: ошибка парсинга client_id", e)
        log_error("SC: НЕТ РАБОЧЕГО client_id. SoundCloud недоступен.")
        self.client_id = None

    def _parse_cid(self):
        html = self.s.get(self.WEB, timeout=15).text
        m = re.search(r'client_id["\']?\s*[:=]\s*["\']([a-zA-Z0-9_\-]{20,})["\']', html)
        if m:
            return m.group(1)
        scripts = re.findall(r'<script[^>]+src="(https://[^"]*sndcdn[^"]*\.js)"', html)
        scripts += re.findall(r'<script[^>]+src="(https://[^"]*assets[^"]*\.js)"', html)
        for url in scripts[:10]:
            try:
                js = self.s.get(url, timeout=10).text
                m = re.search(r'client_id["\']?\s*[:=]\s*["\']([a-zA-Z0-9_\-]{20,})["\']', js)
                if m:
                    return m.group(1)
            except:
                continue
        return None

    def _test(self, cid):
        try:
            r = self.s.get(f"{self.BASE}/search/tracks", params={"q":"test","client_id":cid,"limit":1}, timeout=10)
            return r.status_code == 200 and "collection" in r.text
        except:
            return False

    def search(self, query, limit=20):
        if not self.client_id:
            return []
        try:
            r = self.s.get(f"{self.BASE}/search/tracks", 
                          params={"q":query,"client_id":self.client_id,"limit":limit,"offset":0}, timeout=15)
            r.raise_for_status()
            tracks = []
            for item in r.json().get("collection", []):
                if item.get("kind") != "track":
                    continue
                tracks.append({
                    "id": item.get("id"),
                    "title": item.get("title", "Unknown"),
                    "artist": item.get("user", {}).get("username", "Unknown"),
                    "duration": item.get("duration", 0),
                    "duration_str": self._fmt(item.get("duration", 0)),
                    "artwork_url": (item.get("artwork_url") or "").replace("-large", "-t500x500"),
                    "source": "soundcloud",
                })
            log_info(f"SC: найдено {len(tracks)} треков")
            return tracks
        except Exception as e:
            log_error("SC: ошибка поиска", e)
            return []

    def get_stream_url(self, track_id):
        """Получает прямой stream URL для трека SoundCloud"""
        if not self.client_id:
            return None
        try:
            # Получаем данные трека
            r = self.s.get(f"{self.BASE}/tracks/{track_id}", params={"client_id": self.client_id}, timeout=15)
            if r.status_code != 200:
                log_error(f"SC: HTTP {r.status_code} при получении трека {track_id}")
                return None

            data = r.json()
            if not data.get("streamable", True):
                log_error(f"SC: трек {track_id} не streamable")
                return None

            # Ищем progressive transcoding
            transcodings = data.get("media", {}).get("transcodings", [])
            progressive_url = None
            for t in transcodings:
                fmt = t.get("format", {})
                if fmt.get("protocol") == "progressive":
                    progressive_url = t.get("url", "")
                    break

            if not progressive_url:
                log_error(f"SC: нет progressive transcoding для {track_id}")
                return None

            # Запрашиваем реальный URL с client_id
            sep = "&" if "?" in progressive_url else "?"
            api_url = f"{progressive_url}{sep}client_id={self.client_id}"

            log_info(f"SC: запрос stream API: {api_url[:80]}...")

            # Делаем запрос и следуем редиректам
            stream_r = self.s.get(api_url, timeout=15, allow_redirects=True, stream=True)
            final_url = stream_r.url

            log_info(f"SC: финальный URL: {final_url[:80]}...")
            return final_url

        except Exception as e:
            log_error("SC: ошибка stream URL", e)
            return None

    def get_related(self, track_id, limit=5):
        """Похожие треки (related) — используется для fallback-рекомендаций."""
        if not self.client_id:
            return []
        try:
            r = self.s.get(f"{self.BASE}/tracks/{track_id}/related",
                           params={"client_id": self.client_id, "limit": limit}, timeout=15)
            r.raise_for_status()
            tracks = []
            for item in r.json().get("collection", []):
                if item.get("kind") != "track":
                    continue
                tracks.append({
                    "id": item.get("id"),
                    "title": item.get("title", "Unknown"),
                    "artist": item.get("user", {}).get("username", "Unknown"),
                    "duration": item.get("duration", 0),
                    "duration_str": self._fmt(item.get("duration", 0)),
                    "artwork_url": (item.get("artwork_url") or "").replace("-large", "-t500x500"),
                    "source": "soundcloud",
                })
            log_info(f"SC: related найдено {len(tracks)}")
            return tracks
        except Exception as e:
            log_error("SC: ошибка related", e)
            return []

    def download_cover(self, url):
        if not url:
            return None
        try:
            r = self.s.get(url, timeout=10)
            r.raise_for_status()
            return save_to_cache(url, r.content, "covers")
        except Exception as e:
            log_error("SC: обложка", e)
            return None

    def _fmt(self, ms):
        s = ms // 1000
        return f"{s//60}:{s%60:02d}"
