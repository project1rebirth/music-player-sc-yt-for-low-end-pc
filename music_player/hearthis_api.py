"""
HearThis.at API (v1.3.20) — источник №7, площадка ремиксов.

Почему HearThis: это «SoundCloud для ремиксов» — там живут бутлеги, ремиксы,
эдиты и DJ-версии, которых на лицензионных площадках нет. Публичный API v2
без ключей: /search/ ищет треки, /tracks/{id} отдаёт карточку со stream_url,
стрим — прямой mp3 (слушаем через /listen/ редирект на streamNN.hearthis.at).

Нюансы, проверенные живыми запросами (декабрь 2026):
- /search/ жёстче лимитирует по IP, чем остальные эндпойнты; при упоре в
  лимит API отвечает HTTP 200 c {"success": false, "message": "limit reached"}.
  Ловим этот ответ и поднимаем понятную ошибку, чтобы статус-бар плеера
  показал «лимит», а не молчаливое «ничего не найдено».
- stream_url отдаётся на hearthis.app/.../listen/?s=... — requests сам идёт
  по редиректу на mp3; audio_player.play_url проверяет content-type и умеет
  JSON-редиректы, так что совместимо с существующим пайплайном.
"""
import requests
from utils import log_info, log_error, save_to_cache, cache_exists, get_cache_path


class HearThisRateLimited(RuntimeError):
    """IP упёрся в лимит /search/ — показываем пользователю честную причину."""


class HearThisAPI:
    BASE = "https://api.hearthis.at"

    def __init__(self):
        self.s = requests.Session()
        self.s.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": "https://hearthis.at/",
        })

    # ------------------------------------------------------------
    # Внутреннее
    # ------------------------------------------------------------
    def _get(self, endpoint, params=None, timeout=15):
        try:
            r = self.s.get(self.BASE + endpoint, params=params, timeout=timeout)
        except Exception as e:
            log_error(f"HearThis {endpoint}: сеть", e)
            return None
        if r.status_code != 200:
            log_error(f"HearThis {endpoint}: HTTP {r.status_code}")
            return None
        try:
            data = r.json()
        except Exception as e:
            log_error(f"HearThis {endpoint}: не JSON", e)
            return None
        # Лимит приходит как 200 + success:false — отличаем его от списка
        if isinstance(data, dict) and data.get("success") is False:
            msg = str(data.get("message", ""))
            log_error(f"HearThis {endpoint}: лимит API ({msg})")
            raise HearThisRateLimited(msg or "limit reached")
        return data

    @staticmethod
    def _fmt(sec):
        s = int(sec or 0)
        return f"{s // 60}:{s % 60:02d}"

    def _to_track(self, item):
        """JSON трека API -> словарь трека плеера. duration в СЕКУНДАХ
        (все прочие API отдают мс — как Bandcamp, плеер это различает
        по порогу 10000 в audio_player._get_duration)."""
        user = item.get("user") or {}
        return {
            "id": str(item.get("id", "")),
            "title": item.get("title", "Unknown"),
            "artist": user.get("username") or user.get("permalink") or "Unknown",
            "artist_id": user.get("id"),
            "genre": item.get("genre") or "",
            "duration": int(item.get("duration", 0) or 0),   # секунды
            "duration_str": self._fmt(item.get("duration", 0)),
            "artwork_url": item.get("artwork_url") or "",
            "url": item.get("permalink_url") or "",
            "stream_url": item.get("stream_url") or "",
            "source": "hearthis",
        }

    # ------------------------------------------------------------
    # Поиск
    # ------------------------------------------------------------
    def search(self, query, limit=20):
        """Поиск треков. Ремиксы ищутся как обычно: 'artist title remix'."""
        try:
            data = self._get("/search/", {"q": query, "type": "track",
                                          "page": 1, "count": max(1, min(limit, 50))})
            # Двойная страховка на лимит: _get уже поднимает HearThisRateLimited
            # для success:false, но если будущий вызов вернёт словарь мимо —
            # ловим здесь же, а не падаем KeyError'ом на data[:limit].
            if isinstance(data, dict) and data.get("success") is False:
                raise HearThisRateLimited(str(data.get("message", "")) or "limit reached")
        except HearThisRateLimited:
            raise  # честная причина наверх (статус-бар: «лимит HearThis»)
        except Exception as e:
            log_error("HearThis: поиск", e)
            return []
        if not data or not isinstance(data, list):
            return []
        tracks = []
        for item in data[:limit]:
            try:
                tracks.append(self._to_track(item))
            except Exception as e:
                log_error("HearThis: парсинг трека", e)
        log_info(f"HearThis: найдено {len(tracks)} треков")
        return tracks

    # ------------------------------------------------------------
    # Профиль артиста
    # ------------------------------------------------------------
    def get_user_tracks(self, user_id, limit=50):
        """Треки автора HearThis по его user-id (профиль артиста, v1.3.22).
        API совместим с SoundCloud v2: /users/{id}/tracks — без ключей.
        Ошибка лимита с одного IP отдаётся как исключение (в профиле это
        честный статус ошибки, а не «у артиста пусто»)."""
        if not user_id:
            raise ValueError("пустой user_id")
        data = self._get(f"/users/{user_id}/tracks", params={"limit": limit})
        if isinstance(data, dict):   # неожиданный формат (ошибка API)
            raise RuntimeError(str(data)[:120])
        return [self._to_track(t) for t in (data or []) if t][:limit]

    # ------------------------------------------------------------
    # Стрим
    # ------------------------------------------------------------
    def get_stream_url(self, track_id):
        """Прямой (после редиректа) mp3-URL трека. Карточка /tracks/{id}
        несёт свежий stream_url — не зависим от кэша поиска."""
        if not track_id:
            return None
        try:
            data = self._get(f"/tracks/{track_id}/")
        except Exception as e:
            log_error(f"HearThis: карточка трека {track_id}", e)
            return None
        if not isinstance(data, dict):
            return None
        url = data.get("stream_url") or ""
        if url:
            return url
        log_error(f"HearThis: у трека {track_id} нет stream_url")
        return None

    # ------------------------------------------------------------
    # Обложка
    # ------------------------------------------------------------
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
            log_error("HearThis: обложка", e)
            return None
