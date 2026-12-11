"""
Audius API — децентрализованная музыкальная платформа.
Публичный API без ключа. Поиск + ПОЛНЫЙ stream (не preview!).

v1.3.10:
- Список живых discovery-хостов берём с api.audius.co (официальный реестр),
  проверяем реальным запросом поиска, а не мёртвым health_check (стал 404).
- Stream: GET с редиректами по всем хостам (HEAD на отдельных хостах
  отвечал 503, а реальный stream при этом работал).
"""
import urllib.request
import urllib.parse
import json
from utils import log_info, log_error, save_to_cache, load_from_cache, cache_exists, get_cache_path

# Резервный список на случай, если api.audius.co не ответит
FALLBACK_HOSTS = [
    "https://api.audius.co",
    "https://discoveryprovider.audius.co",
    "https://discoveryprovider2.audius.co",
    "https://discoveryprovider3.audius.co",
]

_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36"

class AudiusAPI:
    """Audius — полноценный аудио-источник без API-ключа."""

    def __init__(self):
        self._active_endpoint = None
        self._select_endpoint()

    def _fetch_hosts(self):
        """Официальный реестр хостов Audius."""
        try:
            req = urllib.request.Request("https://api.audius.co", headers={"User-Agent": _UA})
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            hosts = [h for h in (data.get("data") or []) if isinstance(h, str) and h.startswith("http")]
            return hosts or []
        except Exception as e:
            log_error("Audius: реестр api.audius.co недоступен", e)
            return []

    @staticmethod
    def _merge_hosts(primary=None, registry=None, limit=6):
        """Реестр + резервный список, слиты без дублей.

        Баг v1.3.10: было `registry or FALLBACK_HOSTS` — если реестр отдавал
        хотя бы 1 хост (сейчас он отдаёт только себя), резервные
        discoveryprovider{1,2,3}.audius.co никогда не пробовались, хотя живы.
        """
        hosts = []
        for h in ([primary] if primary else []) + list(registry or []) + FALLBACK_HOSTS:
            if h and h not in hosts:
                hosts.append(h)
        return hosts[:limit]

    def _select_endpoint(self):
        """Выбирает рабочий discovery provider реальным поисковым запросом."""
        hosts = self._merge_hosts(registry=self._fetch_hosts())
        for ep in hosts:
            if self._probe(ep):
                self._active_endpoint = ep
                log_info(f"Audius endpoint: {ep}")
                return
        # Ни один не прошёл пробу — берём первый из реестра и всё равно пробуем в работе
        self._active_endpoint = hosts[0]
        log_error("Audius: проба провалилась у всех хостов, оставляем первый")

    def _probe(self, ep):
        """Проверка хоста живым поисковым запросом (health_check стал 404 на шлюзе)."""
        try:
            data = self._raw_request(ep, "/v1/tracks/search",
                                     {"query": "test", "limit": 1, "app_name": "MusicPlayer"},
                                     timeout=8)
            return isinstance(data, dict) and bool(data.get("data"))
        except Exception:
            return False

    def _raw_request(self, endpoint, path, params=None, timeout=15):
        url = f"{endpoint}{path}"
        if params:
            url += "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={"User-Agent": _UA})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def _request(self, path, params=None):
        if not self._active_endpoint:
            self._select_endpoint()
        try:
            data = self._raw_request(self._active_endpoint, path, params)
            return data
        except Exception as e:
            log_error(f"Audius {path}: {e}")
            # Пробуем другой endpoint
            old = self._active_endpoint
            self._select_endpoint()
            if self._active_endpoint != old:
                try:
                    return self._raw_request(self._active_endpoint, path, params)
                except Exception as e2:
                    log_error(f"Audius {path}: повтор тоже упал", e2)
            return None

    def search(self, query, limit=20):
        try:
            data = self._request("/v1/tracks/search", {"query": query, "limit": limit, "app_name": "MusicPlayer"})
            if not data or not data.get("data"):
                return []
            tracks = []
            for t in data["data"][:limit]:
                art = ""
                if t.get("artwork"):
                    art = t["artwork"].get("480x480") or t["artwork"].get("150x150", "")
                dur = int(t.get("duration", 0) or 0)
                tracks.append({
                    "id": str(t.get("id", "")),
                    "title": t.get("title", "Unknown"),
                    "artist": t.get("user", {}).get("name", "Unknown"),
                    "artist_id": str(t.get("user", {}).get("id") or ""),
                    "album": "",
                    # Метаданные из выдачи Audius: жанр и год релиза
                    "genre": t.get("genre") or "",
                    "year": (t.get("release_date") or "")[:4],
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

    @staticmethod
    def _track_from_audius(t):
        """Track-словарь из ответа Audius (общий для search/trending)."""
        art = ""
        if t.get("artwork"):
            art = t["artwork"].get("480x480") or t["artwork"].get("150x150", "")
        dur = int(t.get("duration", 0) or 0)
        return {
            "id": str(t.get("id", "")),
            "title": t.get("title", "Unknown"),
            "artist": t.get("user", {}).get("name", "Unknown"),
            "artist_id": str(t.get("user", {}).get("id") or ""),
            "album": "",
            "genre": t.get("genre") or "",
            "year": (t.get("release_date") or "")[:4],
            "duration": dur * 1000,
            "duration_str": AudiusAPI._fmt(dur),
            "artwork_url": art,
            "source": "audius",
        }

    def get_artist_tracks(self, user_id, limit=50):
        """Треки артиста Audius по его user-id (профиль артиста, v1.3.22).
        Публичный эндпоинт /v1/users/{id}/tracks — без ключей."""
        if not user_id:
            return []
        try:
            data = self._request(f"/v1/users/{user_id}/tracks",
                                 {"limit": limit, "app_name": "MusicPlayer"})
            if not data or not data.get("data"):
                return []
            return [self._track_from_audius(t) for t in data["data"][:limit] if t]
        except Exception as e:
            log_error("Audius: ошибка получения треков артиста", e)
            return []

    def trending(self, genre=None, time_range="week", limit=20):
        """Тренды Audius /v1/tracks/trending — публичный API без ключа.

        genre: фильтр жанра (None = все жанры), time_range: week|month|allTime.
        Возвращает пустой список при любой ошибке (лента деградирует тихо).
        """
        params = {"time": time_range, "app_name": "MusicPlayer"}
        if genre:
            params["genre"] = genre
        try:
            data = self._request("/v1/tracks/trending", params)
            if not data or not data.get("data"):
                # v1.3.25: реестр теперь отдаёт единственный шлюз api.audius.co;
                # пустой ответ = перебор хостов один раз, а не мгновенно пустая лента
                self._select_endpoint()
                data = self._raw_request(self._active_endpoint,
                                         "/v1/tracks/trending", params)
                if not data or not data.get("data"):
                    return []
            tracks = [self._track_from_audius(t) for t in data["data"][:limit]]
            log_info(f"Audius: трендов {len(tracks)} ({time_range}{', ' + genre if genre else ''})")
            return tracks
        except Exception as e:
            log_error("Audius: ошибка трендов", e)
            return []

    def underground(self, limit=10):
        """Андиграунд-тренды /v1/tracks/trending/underground (без ключа)."""
        try:
            data = self._request("/v1/tracks/trending/underground",
                                 {"app_name": "MusicPlayer"})
            if not data or not data.get("data"):
                self._select_endpoint()   # v1.3.25: пусто -> другой хост
                data = self._raw_request(self._active_endpoint,
                                         "/v1/tracks/trending/underground",
                                         {"app_name": "MusicPlayer"})
                if not data or not data.get("data"):
                    return []
            tracks = [self._track_from_audius(t) for t in data["data"][:limit]]
            log_info(f"Audius: андиграунд {len(tracks)}")
            return tracks
        except Exception as e:
            log_error("Audius: ошибка андиграунда", e)
            return []

    def get_stream_url(self, track_id):
        """Полный stream трека (не preview!).

        Пробует все известные хосты GET-запросом с редиректами:
        первый, чей редирект-таргет отвечает 200 аудио, побеждает.
        Возвращает прямой URL потока или None (дальше сработает fallback очереди).
        """
        if not track_id:
            return None
        hosts = self._merge_hosts(primary=self._active_endpoint,
                                  registry=self._fetch_hosts(), limit=5)

        for ep in hosts[:4]:
            try:
                url = f"{ep}/v1/tracks/{track_id}/stream?app_name=MusicPlayer"
                req = urllib.request.Request(url, headers={"User-Agent": _UA})
                # urlopen сам следует редиректам; нам важен финальный URL
                with urllib.request.urlopen(req, timeout=20) as resp:
                    final = resp.geturl()
                    ctype = resp.headers.get("Content-Type", "")
                    # 200 с JSON = ошибка сервиса (404/503 json), не аудио
                    if resp.status == 200 and "json" not in ctype.lower():
                        log_info(f"Audius: stream URL для {track_id} (host {ep})")
                        return final
                    log_error(f"Audius: host {ep} вернул {resp.status} {ctype[:40]} для {track_id}")
            except Exception as e:
                log_error(f"Audius: stream {track_id} через {ep}", e)
        return None

    def download_cover(self, url):
        if not url:
            return None
        if cache_exists(url, "covers"):
            return str(get_cache_path(url, "covers"))
        try:
            req = urllib.request.Request(url, headers={"User-Agent": _UA})
            with urllib.request.urlopen(req, timeout=10) as resp:
                return save_to_cache(url, resp.read(), "covers")
        except Exception as e:
            log_error("Audius: обложка", e)
            return None

    @staticmethod
    def _fmt(sec):
        s = int(sec)
        return f"{s//60}:{s%60:02d}"
