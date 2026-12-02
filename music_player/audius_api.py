"""
Audius API — децентрализованная музыкальная платформа.
Публичный API без ключа. Поиск + ПОЛНЫЙ stream (не preview!).
"""
import urllib.request
import urllib.parse
import json
from utils import log_info, log_error, save_to_cache, load_from_cache, cache_exists, get_cache_path

class AudiusAPI:
    """Audius — полноценный аудио-источник без API-ключа."""

    def __init__(self):
        # Несколько discovery endpoints на случай отказа одного
        self.endpoints = [
            "https://discoveryprovider.audius.co",
            "https://discoveryprovider2.audius.co",
            "https://discoveryprovider3.audius.co",
            "https://audius-dp.amsterdam.creatorseed.com",
        ]
        self._active_endpoint = None
        self._select_endpoint()

    def _select_endpoint(self):
        """Выбирает рабочий discovery provider."""
        for ep in self.endpoints:
            try:
                req = urllib.request.Request(f"{ep}/v1/health_check", timeout=8, method="GET")
                req.add_header("User-Agent", "Mozilla/5.0")
                with urllib.request.urlopen(req) as resp:
                    if resp.status == 200:
                        self._active_endpoint = ep
                        log_info(f"Audius endpoint: {ep}")
                        return
            except:
                continue
        self._active_endpoint = self.endpoints[0]  # fallback
        log_error("Audius: ни один endpoint не ответил, используем fallback")

    def _request(self, path, params=None):
        if not self._active_endpoint:
            self._select_endpoint()
        url = f"{self._active_endpoint}{path}"
        if params:
            url += "?" + urllib.parse.urlencode(params)
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            })
            with urllib.request.urlopen(req, timeout=15) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            log_error(f"Audius {path}: {e}")
            # Пробуем другой endpoint
            self._select_endpoint()
            return None

    def search(self, query, limit=20):
        try:
            data = self._request("/v1/tracks/search", {"query": query, "limit": limit})
            if not data or not data.get("data"):
                return []
            tracks = []
            for t in data["data"][:limit]:
                art = ""
                if t.get("artwork"):
                    art = t["artwork"].get("480x480") or t["artwork"].get("150x150", "")
                dur = int(t.get("duration", 0))
                tracks.append({
                    "id": str(t.get("id", "")),
                    "title": t.get("title", "Unknown"),
                    "artist": t.get("user", {}).get("name", "Unknown"),
                    "album": "",   # Audius не всегда имеет альбом
                    "duration": dur * 1000,
                    "duration_str": self._fmt(dur),
                    "artwork_url": art,
                    "source": "audius",
                })
            log_info(f"Audius: найдено {len(tracks)} треков")
            return tracks
        except Exception as e:
            log_error("Audius: ошибка поиска", e)
            return []

    def get_stream_url(self, track_id):
        """Полный stream трека (не preview!)."""
        if not track_id:
            return None
        try:
            url = f"{self._active_endpoint}/v1/tracks/{track_id}/stream"
            req = urllib.request.Request(url, method="HEAD", headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            })
            with urllib.request.urlopen(req, timeout=15) as resp:
                final = resp.geturl()
                log_info(f"Audius: stream URL для {track_id}")
                return final
        except Exception as e:
            log_error(f"Audius: ошибка stream {track_id}", e)
            return None

    def download_cover(self, url):
        if not url:
            return None
        if cache_exists(url, "covers"):
            return str(get_cache_path(url, "covers"))
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            })
            with urllib.request.urlopen(req, timeout=10) as resp:
                return save_to_cache(url, resp.read(), "covers")
        except Exception as e:
            log_error("Audius: обложка", e)
            return None

    def _fmt(self, sec):
        s = int(sec)
        return f"{s//60}:{s%60:02d}"
