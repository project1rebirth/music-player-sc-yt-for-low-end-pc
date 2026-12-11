"""
Профиль артиста (v1.3.22): список треков автора одним кликом.

Источники и механика (всё без ключей):
  youtube    -> канал /channel/{id}/videos через yt-воркер (flat, дёшево)
  soundcloud -> классический API /users/{id}/tracks (client_id плеера)
  audius     -> /v1/users/{id}/tracks (публичный)
  hearthis   -> /users/{id}/tracks (API совместим с SoundCloud v2)
  deezer     -> /artist/{id}/top (публичный)
  itunes     -> /lookup?id={artistId}&entity=song (публичный)
  bandcamp, ccmixter -> не поддерживают профили по id — честный отказ
                (UI показывает «источник не поддерживает профили артистов»).

Инварианты (low-end):
  - каждая сеть в try/except: падение одного источника = ошибка конкретного
    окна, не краш плеера;
  - идентификатор артиста берётся из трека поиска (artist_id), поэтому
    переход работает из Поиска, Избранного и ленты Рекомендаций;
  - результат — обычные треки плеера: окно профиля проигрывает их тем же
    путём, что и любую очередь (play_track).
"""

from utils import log_error

# Ключи причин отказа (i18n-ключи в main.py)
REASON_UNSUPPORTED = "artist_unsupported"
REASON_NO_ID = "artist_no_id"
REASON_ERROR = "artist_error"

SUPPORTED_SOURCES = ("youtube", "soundcloud", "audius", "hearthis", "deezer", "itunes")

# v1.3.25: фолбэк-поиск артиста ПО ИМЕНИ, когда источник семени недоступен
# целиком (SoundCloud заблокирован в РФ с 2022, Deezer гео-блок, YouTube
# бот-стена/замедление) или у трека нет artist_id (старое избранное).
# Порядок: полные треки без ключей, 30-сек-превью в конце.
FALLBACK_CHAIN = ("audius", "hearthis", "ccmixter", "itunes")


class ArtistProfiles:
    """Диспетчер профилей артистов. API-объекты инъецируются для тестов."""

    def __init__(self, yt_api=None, sc_api=None, au_api=None,
                 hh_api=None, dz_api=None, it_api=None, cc_api=None):
        self.yt_api = yt_api
        self.sc_api = sc_api
        self.au_api = au_api
        self.hh_api = hh_api
        self.dz_api = dz_api
        self.it_api = it_api
        self.cc_api = cc_api  # v1.3.25: фолбэк-поиск по имени (ccMixter)

    # ---------- публичный API ----------

    def is_supported(self, track):
        """Может ли этот трек раскрыть профиль артиста."""
        if not isinstance(track, dict):
            return False
        return track.get("source") in SUPPORTED_SOURCES

    def get_tracks(self, track, limit=50):
        """Треки артиста для данного трека-семени.

        Возвращает (tracks, None) при успехе и ([], reason_key) при отказе.
        Никогда не бросает исключений наружу.

        v1.3.25: если источник семени недоступен целиком (РФ-блоки SoundCloud/
        Deezer, бот-стены), ответил пусто или у трека нет artist_id — профиль
        спасает фолбэк-поиск по имени артиста на других источниках
        (_fallback_by_name); найденное помечается profile_fallback."""
        if not isinstance(track, dict):
            return [], REASON_ERROR
        source = track.get("source")
        if source not in SUPPORTED_SOURCES:
            return [], REASON_UNSUPPORTED
        artist_id = track.get("artist_id")
        artist = str(track.get("artist") or "").strip()
        if not artist_id and not artist:
            return [], REASON_NO_ID

        reason = None
        primary_ok = False
        if artist_id:
            try:
                fetch = {
                    "youtube": self._fetch_youtube,
                    "soundcloud": self._fetch_soundcloud,
                    "audius": self._fetch_audius,
                    "hearthis": self._fetch_hearthis,
                    "deezer": self._fetch_deezer,
                    "itunes": self._fetch_itunes,
                }[source]
                raw = fetch(artist_id, limit)
            except Exception as e:
                log_error(f"Профиль артиста [{source}]", e)
                reason = REASON_ERROR
            else:
                primary_ok = True
                # Отбрасываем битые записи: без id/названия окно не сможет
                # их проиграть
                tracks = [t for t in (raw or [])
                          if isinstance(t, dict) and t.get("id") and t.get("title")]
                if tracks:
                    return tracks, None

        # Источник семени мёртв/пуст/без id — ищем артиста по имени (v1.3.25)
        fb = self._fallback_by_name(artist, limit=limit)
        if fb:
            for t in fb:
                t["profile_fallback"] = True
            return fb, None

        if not artist_id:
            return [], REASON_NO_ID
        if primary_ok:
            return [], None          # источник ответил пусто — честный пустой профиль
        return [], reason or REASON_ERROR

    def _fallback_by_name(self, artist, limit=50):
        """Поиск треков артиста ПО ИМЕНИ на источниках, независимых от
        источника семени (FALLBACK_CHAIN). Грубая проверка совпадения имени
        отсекает однофамильцев; дедуп по (source, id); ничего не бросает."""
        if not artist:
            return []
        a_low = artist.strip().lower()
        apis = {
            "audius": self.au_api,
            "hearthis": self.hh_api,
            "ccmixter": self.cc_api,
            "itunes": self.it_api,
        }
        out, seen = [], set()
        for src in FALLBACK_CHAIN:
            search = getattr(apis.get(src), "search", None)
            if not callable(search):
                continue
            try:
                cands = search(artist, limit=25) or []
            except Exception as e:
                log_error(f"Профиль: фолбэк-поиск [{src}]", e)
                continue
            for t in cands:
                if not isinstance(t, dict) or not t.get("id") or not t.get("title"):
                    continue
                k = (t.get("source"), str(t.get("id")))
                if k in seen:
                    continue
                name = str(t.get("artist") or "").strip().lower()
                if a_low not in name and name not in a_low:
                    continue
                seen.add(k)
                out.append(t)
            if len(out) >= limit:
                break
        return out[:limit]

    # ---------- источники ----------

    def _fetch_youtube(self, channel_id, limit):
        if not self.yt_api:
            return []
        return self.yt_api.get_channel_tracks(channel_id, limit=limit)

    def _fetch_soundcloud(self, user_id, limit):
        if not self.sc_api:
            return []
        return self.sc_api.get_user_tracks(user_id, limit=limit)

    def _fetch_audius(self, user_id, limit):
        if not self.au_api:
            return []
        return self.au_api.get_artist_tracks(user_id, limit=limit)

    def _fetch_hearthis(self, user_id, limit):
        if not self.hh_api:
            return []
        return self.hh_api.get_user_tracks(user_id, limit=limit)

    def _fetch_deezer(self, artist_id, limit):
        if not self.dz_api:
            return []
        return self.dz_api.get_artist_top(artist_id, limit=limit)

    def _fetch_itunes(self, artist_id, limit):
        if not self.it_api:
            return []
        return self.it_api.get_artist_songs(artist_id, limit=limit)
