"""
Deezer API — публичный REST API. Поиск треков + preview MP3 (30 сек).
Без API-ключа. Также отдает обложки, жанры, альбомы, артистов.
"""
import urllib.request
import urllib.parse
import json
from utils import log_info, log_error, save_to_cache, cache_exists, get_cache_path

class DeezerAPI:
    BASE = "https://api.deezer.com"

    def _fetch(self, endpoint, params=None):
        url = self.BASE + endpoint
        if params:
            url += "?" + urllib.parse.urlencode(params)
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            })
            with urllib.request.urlopen(req, timeout=12) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            log_error(f"Deezer {endpoint}: {e}")
            return None

    # --- АУДИО: поиск треков ---
    def search(self, query, limit=20):
        try:
            data = self._fetch("/search/track", {"q": query, "limit": limit})
            if not data or not data.get("data"):
                return []
            tracks = []
            for t in data["data"][:limit]:
                tracks.append({
                    "id": str(t.get("id")),
                    "title": t.get("title", "Unknown"),
                    "artist": t.get("artist", {}).get("name", "Unknown"),
                    "artist_id": t.get("artist", {}).get("id"),   # профиль артиста (v1.3.22)
                    "album": t.get("album", {}).get("title", ""),
                    # v1.3.30-фикс: duration бывает null — None * 1000 ронял весь поиск
                    "duration": (t.get("duration") or 0) * 1000,
                    "duration_str": self._fmt(t.get("duration") or 0),
                    "artwork_url": t.get("album", {}).get("cover_big") or t.get("album", {}).get("cover", ""),
                    "preview_url": t.get("preview", ""),
                    "source": "deezer",
                })
            log_info(f"Deezer: найдено {len(tracks)} треков")
            return tracks
        except Exception as e:
            log_error("Deezer: ошибка поиска", e)
            return []

    def get_artist_top(self, artist_id, limit=50):
        """Топ треков артиста Deezer (профиль артиста, v1.3.22).
        Публичный эндпоинт /artist/{id}/top — без ключей."""
        if not artist_id:
            return []
        try:
            data = self._fetch(f"/artist/{artist_id}/top", {"limit": limit})
            if not data or not data.get("data"):
                return []
            tracks = []
            for t in data["data"][:limit]:
                tracks.append({
                    "id": str(t.get("id")),
                    "title": t.get("title", "Unknown"),
                    "artist": t.get("artist", {}).get("name", "Unknown"),
                    "artist_id": t.get("artist", {}).get("id"),
                    "album": t.get("album", {}).get("title", ""),
                    "duration": (t.get("duration") or 0) * 1000,
                    "duration_str": self._fmt(t.get("duration") or 0),
                    "artwork_url": t.get("album", {}).get("cover_big") or t.get("album", {}).get("cover", ""),
                    "preview_url": t.get("preview", ""),
                    "source": "deezer",
                })
            log_info(f"Deezer: у артиста {artist_id} получили {len(tracks)} треков")
            return tracks
        except Exception as e:
            log_error("Deezer: ошибка получения топа артиста", e)
            return []

    def get_stream_url(self, track_id):
        """Возвращает preview URL (30-секундный MP3). Полный stream требует OAuth."""
        if not track_id:
            return None
        try:
            data = self._fetch(f"/track/{track_id}")
            if not data:
                return None
            preview = data.get("preview", "")
            if preview:
                log_info(f"Deezer: preview URL для {track_id}")
                return preview
            log_error(f"Deezer: нет preview для {track_id}")
            return None
        except Exception as e:
            log_error(f"Deezer: ошибка stream {track_id}", e)
            return None

    # --- МЕТАДАННЫЕ: используются metadata_api.py ---
    def search_track(self, artist, track):
        """Поиск точного трека для метаданных."""
        q = f'artist:"{artist}" track:"{track}"'
        data = self._fetch("/search/track", {"q": q, "limit": 1})
        if not data or not data.get("data"):
            return None
        t = data["data"][0]
        return {
            "id": t.get("id"),
            "title": t.get("title"),
            "artist": t.get("artist", {}).get("name"),
            "artist_id": t.get("artist", {}).get("id"),
            "album": t.get("album", {}).get("title"),
            "album_id": t.get("album", {}).get("id"),
            "cover": t.get("album", {}).get("cover_big") or t.get("album", {}).get("cover"),
            "duration": t.get("duration", 0),
        }

    def get_album(self, album_id):
        if not album_id:
            return None
        data = self._fetch(f"/album/{album_id}")
        if not data:
            return None
        genre = ""
        gid = data.get("genre_id")
        if gid:
            gdata = self._fetch(f"/genre/{gid}")
            if gdata:
                genre = gdata.get("name", "")
        return {
            "title": data.get("title"),
            "release_date": (data.get("release_date") or "")[:4],
            "genre": genre,
            "cover": data.get("cover_big") or data.get("cover"),
        }

    def get_artist(self, artist_id):
        if not artist_id:
            return None
        data = self._fetch(f"/artist/{artist_id}")
        if not data:
            return None
        return {
            "name": data.get("name"),
            "picture": data.get("picture_big") or data.get("picture"),
            "nb_album": data.get("nb_album"),
        }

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
            log_error("Deezer: обложка", e)
            return None

    def _fmt(self, sec):
        # v1.3.30-фикс: sec=None (null в ответе API) не роняет форматирование
        s = int(sec or 0)
        return f"{s//60}:{s%60:02d}"
