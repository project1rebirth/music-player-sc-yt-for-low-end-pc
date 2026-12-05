"""
ccMixter API (v1.3.20) — источник №8, сайт ЦЕЛИКОМ про ремиксы.

ccMixter (ccmixter.org) — сообщество ремиксов на Creative Commons: а капеллы,
стемы и тысячи готовых ремиксов. API — старый добрый cchost:
  /api/query?f=json&q=<поиск>           — полнотекстовый поиск (проверено:
                                          gibberish-запрос возвращает пусто,
                                          осмысленный — другие треки);
  /api/query?f=json&ids=<id>            — карточка по id (для игры из
                                          избранного, где живёт только id).
Каждая загрузка несёт files[] — выбираем первый mp3 (media-type=audio),
download_url — ПРЯМАЯ ссылка на mp3 в /content/<автор>/.

Нюансы, проверенные живыми запросами (декабрь 2026):
- download_url без Referer отдаёт 403 text/html; с «Referer: https://ccmixter.org/»
  — 206 audio/mpeg. Заголовки живут в audio_player.CCMIXTER_HEADERS.
- API не отдаёт ни длительность, ни обложку: длительность добирается ffmpeg-пробом
  после скачки (плеер уже умеет — колонка заполнится после запуска трека),
  обложка — дефолтная заглушка плеера.
"""
import http.client
import requests
from utils import log_info, log_error

# cchost (движок ccMixter) дублирует ВЕСЬ JSON-ответ в HTTP-заголовке X-JSON:
# при limit=20 строка заголовка переваливает за 64 KB, и http.client рвёт
# соединение с LineTooLong (проверено живыми запросами). Поднимаем лимит
# длины строки заголовка до 8 MB — тело ответа при этом обычное.
http.client._MAXLINE = 8 * 1024 * 1024


class CcMixterAPI:
    BASE = "https://ccmixter.org/api/query"

    def __init__(self):
        self.s = requests.Session()
        self.s.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept": "application/json, */*",
            "Referer": "https://ccmixter.org/",
        })

    # ------------------------------------------------------------
    # Внутреннее
    # ------------------------------------------------------------
    def _query(self, params, timeout=15):
        """GET /api/query -> список загрузок. Ошибки сети/формата -> None."""
        try:
            r = self.s.get(self.BASE, params={"f": "json", **params}, timeout=timeout)
        except Exception as e:
            log_error(f"ccMixter {params}: сеть", e)
            return None
        if r.status_code != 200:
            log_error(f"ccMixter {params}: HTTP {r.status_code}")
            return None
        try:
            data = r.json()
        except Exception as e:
            log_error("ccMixter: не JSON", e)
            return None
        return data if isinstance(data, list) else []

    def _pick_mp3_url(self, upload):
        """Первый mp3-файл загрузки (порядок file_order — как на сайте)."""
        files = upload.get("files") or []
        mp3s = []
        for f in files:
            fi = f.get("file_format_info") or {}
            if fi.get("media-type") == "audio" and fi.get("default-ext") == "mp3":
                mp3s.append(f.get("download_url") or "")
        return mp3s[0] if mp3s else ""

    def _to_track(self, upload):
        """Загрузка API -> словарь трека плеера.

        Длительности в API нет: duration_str пустой (как у Bandcamp-elastic),
        реальная длина появится после скачки — плеер пробует ffmpeg и
        _refresh_track_row обновит строку списка."""
        extra = upload.get("upload_extra") or {}
        usertags = [t for t in str(extra.get("usertags") or "").split(",") if t]
        return {
            "id": str(upload.get("upload_id", "")),
            "title": upload.get("upload_name", "Unknown"),
            "artist": upload.get("user_name") or upload.get("user_real_name") or "Unknown",
            "album": "",
            "genre": usertags[0] if usertags else "remix",
            "duration": 0,
            "duration_str": "",
            "artwork_url": "",
            "url": self._pick_mp3_url(upload),
            "page_url": upload.get("file_page_url") or "",
            "source": "ccmixter",
        }

    # ------------------------------------------------------------
    # Поиск
    # ------------------------------------------------------------
    def search(self, query, limit=20):
        """Полнотекстовый поиск по загрузкам ccMixter (весь сайт — ремиксы)."""
        data = self._query({"q": query, "limit": max(1, min(limit, 40))})
        if not data:
            return []
        tracks = []
        for item in data[:limit]:
            try:
                t = self._to_track(item)
                if t["url"]:  # без mp3-файла трек не воспроизвести — не показываем
                    tracks.append(t)
            except Exception as e:
                log_error("ccMixter: парсинг", e)
        log_info(f"ccMixter: найдено {len(tracks)} треков")
        return tracks

    # ------------------------------------------------------------
    # Стрим
    # ------------------------------------------------------------
    def get_stream_url(self, track_id):
        """Прямой mp3-URL по id (для игры из избранного и рекомендаций)."""
        if not track_id:
            return None
        data = self._query({"ids": str(track_id)})
        if not data:
            return None
        try:
            url = self._pick_mp3_url(data[0])
        except Exception as e:
            log_error("ccMixter: карточка трека", e)
            return None
        if not url:
            log_error(f"ccMixter: у загрузки {track_id} нет mp3-файла")
        return url or None

    # ------------------------------------------------------------
    # Обложка: API не отдаёт картинки — плеер покажет заглушку
    # ------------------------------------------------------------
    def download_cover(self, url):
        return None
