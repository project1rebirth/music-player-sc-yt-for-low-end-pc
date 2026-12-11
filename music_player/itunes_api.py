"""
iTunes Search API — публичный, без ключа.
Поиск треков + 30-секундные превью (M4A/MP3).
Высококачественные обложки (1000x1000).

v1.3.10:
- get_stream_url использует /lookup?id=<trackId> (было: поиск по id как по
  текстовому запросу — возвращал превью ЧУЖОГО трека или ничего).
"""
import urllib.request
import urllib.parse
import json
from utils import log_info, log_error, save_to_cache, cache_exists, get_cache_path

class iTunesAPI:
    BASE = "https://itunes.apple.com/search"
    LOOKUP = "https://itunes.apple.com/lookup"

    def _fetch(self, params):
        try:
            url = self.BASE + "?" + urllib.parse.urlencode(params)
            req = urllib.request.Request(url, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            })
            with urllib.request.urlopen(req, timeout=12) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            log_error(f"iTunes search: {e}")
            return None

    # --- АУДИО: поиск треков ---
    def search(self, query, limit=20):
        try:
            data = self._fetch({"term": query, "entity": "song", "limit": limit})
            if not data or not data.get("results"):
                return []
            tracks = []
            for r in data["results"][:limit]:
                art = r.get("artworkUrl100", "")
                if art:
                    art = art.replace("100x100", "1000x1000")
                # v1.3.30-фикс: trackTimeMillis бывает null — int(None) ронял весь поиск
                duration_ms = int(r.get("trackTimeMillis") or 0)
                tracks.append({
                    "id": str(r.get("trackId", "")),
                    "title": r.get("trackName", "Unknown"),
                    "artist": r.get("artistName", "Unknown"),
                    "artist_id": r.get("artistId"),   # профиль артиста (v1.3.22)
                    "album": r.get("collectionName", ""),
                    # Метаданные, которые источник уже отдал при поиске: раньше терялись при разборе
                    "year": (r.get("releaseDate") or "")[:4],
                    "genre": r.get("primaryGenreName", ""),
                    "duration": duration_ms,
                    "duration_str": self._fmt(duration_ms // 1000),
                    "artwork_url": art,
                    "preview_url": r.get("previewUrl", ""),
                    "source": "itunes",
                })
            log_info(f"iTunes: найдено {len(tracks)} треков")
            return tracks
        except Exception as e:
            log_error("iTunes: ошибка поиска", e)
            return []

    def get_artist_songs(self, artist_id, limit=50):
        """Все песни артиста iTunes по artistId (профиль артиста, v1.3.22).
        /lookup?id=X&entity=song — без ключей. Первый элемент ответа — сама
        карточка артиста (wrapperType=artist), в треки не попадает."""
        if not artist_id:
            return []
        try:
            data = self._fetch({"id": artist_id, "entity": "song", "limit": limit})
            if not data or not data.get("results"):
                return []
            tracks = []
            for r in data["results"]:
                if r.get("wrapperType") != "track" or not r.get("trackId"):
                    continue
                art = r.get("artworkUrl100", "")
                if art:
                    art = art.replace("100x100", "1000x1000")
                duration_ms = int(r.get("trackTimeMillis") or 0)
                tracks.append({
                    "id": str(r.get("trackId", "")),
                    "title": r.get("trackName", "Unknown"),
                    "artist": r.get("artistName", "Unknown"),
                    "artist_id": r.get("artistId"),
                    "album": r.get("collectionName", ""),
                    "year": (r.get("releaseDate") or "")[:4],
                    "genre": r.get("primaryGenreName", ""),
                    "duration": duration_ms,
                    "duration_str": self._fmt(duration_ms // 1000),
                    "artwork_url": art,
                    "preview_url": r.get("previewUrl", ""),
                    "source": "itunes",
                })
            log_info(f"iTunes: у артиста {artist_id} получили {len(tracks)} песен")
            return tracks
        except Exception as e:
            log_error("iTunes: ошибка получения песен артиста", e)
            return []

    def get_stream_url(self, track_id):
        """Возвращает previewUrl (30-секундный трек) — точный lookup по id."""
        if not track_id:
            return None
        try:
            # /lookup?id= возвращает именно этот трек (поиск по тексту мог дать чужой)
            url = self.LOOKUP + "?" + urllib.parse.urlencode({"id": track_id})
            req = urllib.request.Request(url, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            })
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            for r in data.get("results", []):
                if str(r.get("trackId")) == str(track_id):
                    preview = r.get("previewUrl", "")
                    if preview:
                        log_info(f"iTunes: preview URL для {track_id}")
                        return preview
            log_error(f"iTunes: у трека {track_id} нет preview")
            return None
        except Exception as e:
            log_error(f"iTunes: ошибка stream {track_id}", e)
            return None

    # --- МЕТАДАННЫЕ: используются metadata_api.py ---
    def get_metadata(self, artist, track):
        results = self.search(artist + " " + track, limit=1)
        if not results:
            return None
        r = results[0]
        art = r.get("artwork_url", "")
        return {
            "track": r.get("title"),
            "artist": r.get("artist"),
            "album": r.get("album"),
            # Теперь реально заполнены (см. search: releaseDate / primaryGenreName)
            "year": r.get("year", ""),
            "genre": r.get("genre", ""),
            "cover": art,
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
            log_error("iTunes: обложка", e)
            return None

    def _fmt(self, sec):
        # v1.3.30-фикс: sec=None не роняет форматирование
        s = int(sec or 0)
        return f"{s//60}:{s%60:02d}"
