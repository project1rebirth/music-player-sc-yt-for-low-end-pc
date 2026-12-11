"""
SoundCloud API — динамический парсинг client_id из JS sndcdn.

v1.3.10:
- Парсинг client_id стал надёжным: все JS-бандлы со страницы качаются ПАРАЛЛЕЛЬНО
  (было: максимум 10 скриптов подряд — часто не доходил до нужного бандла).
- Regex ловит и JSON-вид client_id:"...", и параметр в URL client_id=...
- Ручной client_id из настроек (⚙ -> SoundCloud) перекрывает авто-парсинг:
  если SoundCloud заблокировал провайдера, пользователь вставляет свой id.
- get_stream_url: media-API progressive отвечает JSON {"url": ...} — парсим
  явно, вместо опоры на редирект (раньше мог вернуться URL JSON-ответа).
"""
import re
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from utils import log_info, log_error, save_to_cache, load_from_cache, load_config

class SoundCloudAPI:
    BASE = "https://api-v2.soundcloud.com"
    WEB = "https://soundcloud.com"

    # Regex на client_id: JSON-формат и формат параметра URL
    CID_RE = [
        re.compile(r'client_id["\']?\s*[:=]\s*["\']([a-zA-Z0-9_\-]{20,})["\']'),
        re.compile(r'client_id=([a-zA-Z0-9]{25,})'),
    ]

    def __init__(self):
        self.client_id = None
        self.s = requests.Session()
        self.s.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": "https://soundcloud.com/",
        })
        self._init_client_id()

    # ============================================================
    # client_id
    # ============================================================
    def _manual_client_id(self):
        """Ручной client_id из настроек (config.json -> soundcloud.client_id)."""
        try:
            v = (load_config().get("soundcloud", {}) or {}).get("client_id")
            return str(v).strip() if v else None
        except Exception:
            return None

    def _init_client_id(self):
        # 0) Ручной client_id из настроек — приоритет
        manual = self._manual_client_id()
        if manual and self._test(manual):
            self.client_id = manual
            log_info(f"SC client_id из настроек: {self.client_id[:16]}...")
            return
        if manual:
            log_error("SC: ручной client_id из настроек не прошёл проверку — пробуем авто")

        # 1) Кэш
        cached = load_from_cache("sc_cid_v5", "covers", binary=False)
        if cached and self._test(cached):
            self.client_id = cached
            log_info(f"SC client_id из кэша: {self.client_id[:16]}...")
            return

        # 2) Авто-парсинг
        try:
            cid = self._parse_cid()
            if cid and self._test(cid):
                self.client_id = cid
                save_to_cache("sc_cid_v5", self.client_id, "covers")
                log_info(f"SC client_id свежий: {self.client_id[:16]}...")
                return
        except Exception as e:
            log_error("SC: ошибка парсинга client_id", e)
        log_error("SC: НЕТ РАБОЧЕГО client_id. SoundCloud недоступен. "
                  "Вставьте client_id в настройках (⚙ -> SoundCloud).")
        self.client_id = None

    def _parse_cid(self):
        """client_id из HTML главной + параллельная выкачка JS-бандлов."""
        try:
            html = self.s.get(self.WEB, timeout=15).text
        except Exception as e:
            log_error("SC: главная страница недоступна", e)
            return None

        for rex in self.CID_RE:
            m = rex.search(html)
            if m:
                return m.group(1)

        # Все скрипты со страницы (sndcdn-бандлы и прочие assets)
        scripts = set(re.findall(r'<script[^>]+src="(https://[^"]+\.js)"', html))
        scripts |= set(re.findall(r'(https://a-v2\.sndcdn\.com/assets/[^"\'\s<>]+\.js)', html))
        scripts = list(scripts)[:30]
        if not scripts:
            return None

        log_info(f"SC: сканируем {len(scripts)} JS-бандлов параллельно...")
        with ThreadPoolExecutor(max_workers=8) as pool:
            futs = {pool.submit(self._cid_from_url, u): u for u in scripts}
            for fut in as_completed(futs):
                try:
                    cid = fut.result()
                except Exception:
                    continue
                if cid:
                    return cid
        return None

    def _cid_from_url(self, url):
        js = self.s.get(url, timeout=10).text
        for rex in self.CID_RE:
            m = rex.search(js)
            if m:
                return m.group(1)
        return None

    def _test(self, cid):
        try:
            r = self.s.get(f"{self.BASE}/search/tracks", params={"q": "test", "client_id": cid, "limit": 1}, timeout=10)
            return r.status_code == 200 and "collection" in r.text
        except:
            return False

    def reinit_client_id(self, manual=None):
        """Перечитать client_id (после смены настроек или сетевых проблем).

        manual — значение из настроек: если задано и проходит проверку,
        используем его; иначе полный авто-поиск заново.
        """
        self.client_id = None
        if manual:
            manual = str(manual).strip()
            if self._test(manual):
                self.client_id = manual
                save_to_cache("sc_cid_v5", manual, "covers")
                log_info(f"SC client_id из настроек: {manual[:16]}...")
                return
            log_error("SC: ручной client_id не прошёл проверку — пробуем авто")
        self._init_client_id()

    # ============================================================
    # Поиск
    # ============================================================
    def search(self, query, limit=20):
        if not self.client_id:
            return []
        try:
            r = self.s.get(f"{self.BASE}/search/tracks",
                           params={"q": query, "client_id": self.client_id, "limit": limit, "offset": 0}, timeout=15)
            r.raise_for_status()
            tracks = []
            for item in r.json().get("collection", []):
                if item.get("kind") != "track":
                    continue
                tracks.append({
                    "id": item.get("id"),
                    "title": item.get("title", "Unknown"),
                    "artist": item.get("user", {}).get("username", "Unknown"),
                    # id автора — для перехода на профиль артиста (v1.3.22)
                    "artist_id": item.get("user", {}).get("id"),
                    "genre": item.get("genre") or "",   # жанр из выдачи (раньше терялся)
                    # v1.3.30-фикс: duration бывает null — .get(key, 0) при этом
                    # возвращает None, и None // 1000 ронял ВЕСЬ поиск до []
                    "duration": item.get("duration") or 0,
                    "duration_str": self._fmt(item.get("duration") or 0),
                    "artwork_url": (item.get("artwork_url") or "").replace("-large", "-t500x500"),
                    "source": "soundcloud",
                })
            log_info(f"SC: найдено {len(tracks)} треков")
            return tracks
        except Exception as e:
            log_error("SC: ошибка поиска", e)
            return []

    def get_user_tracks(self, user_id, limit=50):
        """Треки автора SoundCloud (профиль артиста, v1.3.22).
        Классический эндпоинт /users/{id}/tracks с тем же client_id."""
        if not self.client_id or not user_id:
            return []
        try:
            r = self.s.get(f"{self.BASE}/users/{user_id}/tracks",
                           params={"client_id": self.client_id, "limit": limit, "offset": 0},
                           timeout=15)
            r.raise_for_status()
            tracks = []
            for item in r.json() or []:
                if not item or item.get("kind") not in (None, "track"):
                    continue
                tracks.append({
                    "id": item.get("id"),
                    "title": item.get("title", "Unknown"),
                    "artist": item.get("user", {}).get("username", "Unknown"),
                    "artist_id": item.get("user", {}).get("id"),
                    "genre": item.get("genre") or "",
                    "duration": item.get("duration") or 0,
                    "duration_str": self._fmt(item.get("duration") or 0),
                    "artwork_url": (item.get("artwork_url") or "").replace("-large", "-t500x500"),
                    "source": "soundcloud",
                })
            log_info(f"SC: у автора {user_id} получили {len(tracks)} треков")
            return tracks
        except Exception as e:
            log_error("SC: ошибка получения треков автора", e)
            return []

    # ============================================================
    # Stream
    # ============================================================
    def get_stream_url(self, track_id):
        """Прямой stream URL трека SoundCloud.

        Приоритет — progressive (прямой mp3, без сборки). Но SoundCloud всё чаще
        отдаёт треки ТОЛЬКО через HLS (медиа-плейлист m3u8, сегменты mp3 или
        fMP4/AAC) — раньше на этом функция падала с «нет progressive transcoding»,
        и фолбэк выжигал весь список, не сыграв ни одного трека.
        Теперь перебираем HLS-варианты: сначала mpegurl (mp3-сегменты, играет без
        конвертации), затем AAC/fMP4 (плеер сам соберёт и сконвертирует в mp3).
        """
        if not self.client_id:
            return None
        try:
            r = self.s.get(f"{self.BASE}/tracks/{track_id}", params={"client_id": self.client_id}, timeout=15)
            if r.status_code != 200:
                log_error(f"SC: HTTP {r.status_code} при получении трека {track_id}")
                return None

            data = r.json()
            if not data.get("streamable", True):
                log_error(f"SC: трек {track_id} не streamable")
                return None

            transcodings = data.get("media", {}).get("transcodings", [])
            progressive_url = None
            hls_urls = []  # (приоритет, url транскодинга): 0 = mp3-HLS, 1 = AAC/fMP4
            for t in transcodings:
                fmt = t.get("format", {})
                proto = fmt.get("protocol")
                mime = str(fmt.get("mime_type", ""))
                if proto == "progressive" and not progressive_url:
                    progressive_url = t.get("url", "")
                elif proto == "hls" and t.get("url"):
                    hls_urls.append((0 if "mpegurl" in mime else 1, t.get("url", "")))
            hls_urls.sort(key=lambda x: x[0])

            if not progressive_url and not hls_urls:
                log_error(f"SC: нет доступных транскодингов для {track_id}")
                return None

            if progressive_url:
                sep = "&" if "?" in progressive_url else "?"
                api_url = f"{progressive_url}{sep}client_id={self.client_id}"

                log_info(f"SC: запрос stream API: {api_url[:80]}...")
                stream_r = self.s.get(api_url, timeout=15, allow_redirects=True)

                ctype = stream_r.headers.get("Content-Type", "").lower()
                if "json" in ctype:
                    try:
                        real = stream_r.json().get("url")
                        if real:
                            log_info(f"SC: реальный URL из JSON: {real[:80]}...")
                            return real
                    except Exception:
                        pass
                    # JSON без url — ответ не про аудио (ошибка/лимиты)
                    log_error("SC: stream API вернул JSON без url")
                elif "audio" in ctype or "mpeg" in ctype:
                    return stream_r.url
                else:
                    log_error(f"SC: stream API вернул {ctype[:40] or 'неизвестный тип'}")

            # Progressive нет или не сработал — HLS-варианты (mp3-плейлист первым)
            for prio, hls_url in hls_urls:
                try:
                    sep = "&" if "?" in hls_url else "?"
                    hls_r = self.s.get(f"{hls_url}{sep}client_id={self.client_id}", timeout=15)
                    m3u8 = ""
                    if hls_r.status_code == 200:
                        try:
                            m3u8 = hls_r.json().get("url") or ""
                        except Exception:
                            m3u8 = ""
                    if m3u8:
                        log_info(f"SC: HLS-плейлист для {track_id} (тип {prio}): {m3u8[:70]}...")
                        return m3u8
                    log_error(f"SC: HLS-вариант {prio} недоступен (HTTP {hls_r.status_code}) для {track_id}")
                except Exception as e:
                    log_error("SC: ошибка HLS API", e)

            log_error(f"SC: ни progressive, ни HLS не сработали для {track_id}")
            return None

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
                    "genre": item.get("genre") or "",
                    "duration": item.get("duration") or 0,
                    "duration_str": self._fmt(item.get("duration") or 0),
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
        # v1.3.30-фикс: ms=None (null в ответе API) не роняет форматирование
        s = (ms or 0) // 1000
        return f"{s//60}:{s%60:02d}"
