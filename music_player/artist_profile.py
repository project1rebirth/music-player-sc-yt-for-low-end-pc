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


class ArtistProfiles:
    """Диспетчер профилей артистов. API-объекты инъецируются для тестов."""

    def __init__(self, yt_api=None, sc_api=None, au_api=None,
                 hh_api=None, dz_api=None, it_api=None):
        self.yt_api = yt_api
        self.sc_api = sc_api
        self.au_api = au_api
        self.hh_api = hh_api
        self.dz_api = dz_api
        self.it_api = it_api

    # ---------- публичный API ----------

    def is_supported(self, track):
        """Может ли этот трек раскрыть профиль артиста."""
        if not isinstance(track, dict):
            return False
        return track.get("source") in SUPPORTED_SOURCES

    def get_tracks(self, track, limit=50):
        """Треки артиста для данного трека-семени.

        Возвращает (tracks, None) при успехе и ([], reason_key) при отказе.
        Никогда не бросает исключений наружу."""
        if not isinstance(track, dict):
            return [], REASON_ERROR
        source = track.get("source")
        if source not in SUPPORTED_SOURCES:
            return [], REASON_UNSUPPORTED
        artist_id = track.get("artist_id")
        if not artist_id:
            return [], REASON_NO_ID
        try:
            fetch = {
                "youtube": self._fetch_youtube,
                "soundcloud": self._fetch_soundcloud,
                "audius": self._fetch_audius,
                "hearthis": self._fetch_hearthis,
                "deezer": self._fetch_deezer,
                "itunes": self._fetch_itunes,
            }[source]
            tracks = fetch(artist_id, limit)
        except Exception as e:
            log_error(f"Профиль артиста [{source}]", e)
            return [], REASON_ERROR
        # Отбрасываем битые записи: без id/названия окно не сможет их проиграть
        tracks = [t for t in (tracks or [])
                  if isinstance(t, dict) and t.get("id") and t.get("title")]
        return tracks, None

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
