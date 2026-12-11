"""
Метаданные: Deezer + iTunes + MusicBrainz + Wikipedia
Всё через urllib (без requests). ОЗУ-кэш + потокобезопасность.
"""
import time
import urllib.request
import urllib.parse
import urllib.error
import json
import threading
from utils import log_error

# === Потокобезопасный ОЗУ-кэш (с лимитом — ОЗУ low-end ПК не резиновое) ===
MAX_META_ENTRIES = 256  # ~1-2 MB потолок (каждая запись — JSON метаданных, килобайты)


class _MetaCache:
    __instance = None
    _lock = threading.Lock()

    def __new__(cls):
        # v1.3.30-фикс: полуготовый синглтон больше не виден другим потокам —
        # поля заполняются ДО публикации экземпляра (раньше между присваиванием
        # cls.__instance и созданием _cache/_lock другой поток мог получить
        # объект без полей и упасть с AttributeError).
        if cls.__instance is None:
            with cls._lock:
                if cls.__instance is None:
                    inst = super().__new__(cls)
                    inst._cache = {}
                    inst._lock = threading.Lock()
                    cls.__instance = inst
        return cls.__instance

    def get(self, key):
        with self._lock:
            return self._cache.get(key)

    def set(self, key, value):
        with self._lock:
            if key not in self._cache and len(self._cache) >= MAX_META_ENTRIES:
                # Вытесняем самый старый (FIFO): dict хранит порядок вставки
                self._cache.pop(next(iter(self._cache)))
            self._cache[key] = value

META_CACHE = _MetaCache()


class MusicBrainzAPI:
    """MusicBrainz + Cover Art Archive — без ключа."""
    BASE = "https://musicbrainz.org/ws/2/"
    COVER = "https://coverartarchive.org/release/"

    def _fetch(self, endpoint, **params):
        params["fmt"] = "json"
        url = self.BASE + endpoint + "?" + urllib.parse.urlencode(params)
        cached = META_CACHE.get(url)
        if cached is not None:
            return cached
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": "LRed/1.3 (private use)"
            })
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                META_CACHE.set(url, data)
                return data
        except Exception as e:
            log_error(f"MB {endpoint}: {e}")
            return None

    def search_release(self, artist, recording):
        query = f'artist:"{artist}" AND recording:"{recording}"'
        data = self._fetch("release", query=query, limit=1)
        if not data or "releases" not in data or not data["releases"]:
            return None
        r = data["releases"][0]
        return {
            "id": r.get("id"),
            "title": r.get("title", ""),
            "date": (r.get("date") or "")[:4]
        }

    def get_cover_url(self, release_id):
        if not release_id:
            return None
        key = f"mb_cover_{release_id}"
        # v1.3.30-фикс: негативный кэш раньше хранил None, а get() возвращает
        # None и для отсутствующего ключа — проверка is not None считала его
        # промахом, и HEAD-запрос на coverartarchive уходил НА КАЖДОМ треке.
        # Нет обложки -> кэшируем строку-заглушку "" (falsy, но не None).
        cached = META_CACHE.get(key)
        if cached is not None:
            return cached or None
        url = f"{self.COVER}{release_id}/front-250"
        try:
            req = urllib.request.Request(url, method="HEAD", headers={
                "User-Agent": "LRed/1.3 (private use)"
            })
            with urllib.request.urlopen(req, timeout=10) as resp:
                final = resp.geturl()
                META_CACHE.set(key, final)
                return final
        except urllib.error.HTTPError as e:
            if e.code == 404:
                META_CACHE.set(key, "")   # «обложки нет» — штатная ситуация, кэшируем
            return None
        except Exception as e:
            log_error(f"MB Cover: {e}")
            return None


class WikipediaAPI:
    def get_summary(self, title, lang="ru"):
        # Кэш в ОЗУ: повторные треки того же артиста не ходят в сеть заново
        key = f"wiki_{lang}_{str(title).strip().lower()}"
        cached = META_CACHE.get(key)
        if cached is not None:
            return cached
        saw_404 = False    # «артиста нет в вики» — штатная ситуация (v1.3.23)
        saw_net_err = False
        for lng in [lang, "en"]:
            for attempt in range(2):  # повтор при капризах сети (лимиты, обрывы)
                try:
                    endpoint = f"https://{lng}.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(title)}"
                    req = urllib.request.Request(endpoint, headers={
                        "User-Agent": "LRed/1.3 (private use)"
                    })
                    with urllib.request.urlopen(req, timeout=10) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                        if data.get("type") == "standard" and data.get("extract"):
                            META_CACHE.set(key, data["extract"])
                            return data["extract"]
                        # Страница есть, био нет — определённый «мимо», тоже кэшируем,
                        # чтобы не дёргать Wikipedia на каждый трек
                        if data.get("type") == "standard":
                            META_CACHE.set(key, "")
                            return ""
                        break  # нестандартный ответ — ретраить нечего
                except urllib.error.HTTPError as e:
                    if e.code == 404:
                        # Нет статьи в Википедии (малоизвестный артист) — это НЕ
                        # ошибка: раньше 404 ретраился дважды и спамил в лог
                        # 4 строками [ERROR] Wiki ... на каждый такой трек.
                        saw_404 = True
                        break
                    log_error(f"Wiki {lng}: HTTP {e.code}")
                    saw_net_err = True
                    if attempt == 0:
                        time.sleep(1.2)
                    continue
                except Exception as e:
                    log_error(f"Wiki {lng}: {e}")
                    saw_net_err = True
                    if attempt == 0:
                        time.sleep(1.2)
                    continue
        if saw_404 and not saw_net_err:
            # «Артиста нет в вики» кэшируем: каждый следующий трек этого
            # артиста не ходит в сеть вовсе
            META_CACHE.set(key, "")
        return ""


class MetadataFetcher:
    """Фасад: Deezer + iTunes + MusicBrainz + Wikipedia."""

    def __init__(self):
        self.mb = MusicBrainzAPI()
        self.wiki = WikipediaAPI()

    def fetch(self, artist, title, album_hint=None, source="auto"):
        result = {
            "tags": [],
            "bio": "",
            "artist_image": None,
            "album": album_hint or "",
            "year": "",
            "album_image": None,
            "source_used": []
        }
        if source == "off" or not artist:
            return result

        # --- Deezer (жанр, обложки, альбом) ---
        if source in ("auto", "deezer"):
            try:
                from deezer_api import DeezerAPI
                dz = DeezerAPI()
                dz_track = dz.search_track(artist, title)
                if dz_track:
                    if dz_track.get("album") and not result["album"]:
                        result["album"] = dz_track["album"]
                    if dz_track.get("cover"):
                        result["album_image"] = dz_track["cover"]
                        result["source_used"].append("deezer")
                    if dz_track.get("album_id"):
                        dz_alb = dz.get_album(dz_track["album_id"])
                        if dz_alb:
                            if dz_alb.get("genre") and dz_alb["genre"] not in result["tags"]:
                                result["tags"].append(dz_alb["genre"])
                            if dz_alb.get("release_date") and not result["year"]:
                                result["year"] = dz_alb["release_date"]
                            if dz_alb.get("cover") and not result["album_image"]:
                                result["album_image"] = dz_alb["cover"]
                    if dz_track.get("artist_id"):
                        dz_art = dz.get_artist(dz_track["artist_id"])
                        if dz_art and dz_art.get("picture"):
                            result["artist_image"] = dz_art["picture"]
            except Exception as e:
                log_error(f"Metadata Deezer: {e}")

        # --- iTunes (обложки HQ, жанр, год) ---
        if source in ("auto", "itunes"):
            try:
                from itunes_api import iTunesAPI
                it = iTunesAPI()
                it_meta = it.get_metadata(artist, title)
                if it_meta:
                    if it_meta.get("album") and not result["album"]:
                        result["album"] = it_meta["album"]
                    if it_meta.get("year") and not result["year"]:
                        result["year"] = it_meta["year"]
                    if it_meta.get("genre") and it_meta["genre"] not in result["tags"]:
                        result["tags"].append(it_meta["genre"])
                    if it_meta.get("cover"):
                        result["album_image"] = it_meta["cover"]
                    if "itunes" not in result["source_used"]:
                        result["source_used"].append("itunes")
            except Exception as e:
                log_error(f"Metadata iTunes: {e}")

        # --- MusicBrainz (дозаполнение: год, альбом, обложка CAA) ---
        if source in ("auto", "musicbrainz"):
            try:
                need_mb = not result["year"] or not result["album_image"] or not result["album"]
                if source == "musicbrainz" or need_mb:
                    mb_rel = self.mb.search_release(artist, title)
                    if mb_rel:
                        if not result["album"]:
                            result["album"] = mb_rel["title"]
                        if not result["year"]:
                            result["year"] = mb_rel["date"]
                        if "musicbrainz" not in result["source_used"]:
                            result["source_used"].append("musicbrainz")
                        if not result["album_image"] and mb_rel["id"]:
                            cover = self.mb.get_cover_url(mb_rel["id"])
                            if cover:
                                result["album_image"] = cover
            except Exception as e:
                log_error(f"Metadata MB: {e}")

        # --- Wikipedia (биография) ---
        if source in ("auto", "deezer", "itunes", "musicbrainz"):
            try:
                if not result["bio"]:
                    bio = self.wiki.get_summary(artist, lang="ru")
                    if bio:
                        result["bio"] = bio
            except Exception as e:
                log_error(f"Metadata Wiki: {e}")

        return result
