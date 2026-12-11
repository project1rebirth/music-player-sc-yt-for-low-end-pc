"""
Лента рекомендаций песен (v1.3.21). Без API-ключей.

Стратегия сборки ленты:
  1) Персонализация по семенам (избранное + недавняя история прослушиваний
     из history.py, v1.3.22): SC related для треков SoundCloud -> поиск
     Audius/HearThis по «артист жанр» -> причина «Похоже на: …». Личные
     пункты идут первыми.
  2) Глобальные тренды Audius /v1/tracks/trending (+ андиграунд) —
     заполняют ленту до лимита, причина «Тренд Audius»/«Андиграунд».

Инварианты (low-end):
  - все сети в try/except: падение одного источника = частичная лента;
  - дедуп по (source, id), семена и указанные исключения не попадают в ленту;
  - TTL-кэш в памяти (по умолчанию 10 мин) — перевход на вкладку не жжёт
    сеть; явный refresh() игнорирует кэш;
  - cap по лимиту, треки без id/источника отбрасываются.
"""
import time
import threading
from utils import log_error

# TTL кэша ленты в секундах (перевход на вкладку не дёргает сеть)
FEED_TTL_SEC = 600
# Сколько семян брать из избранного/истории за одну сборку
# (v1.3.22: 4 — два последних избранных + два свежих прослушивания)
MAX_SEEDS = 4
# Сколько кандидатов тянуть на одно семя
SEED_CANDIDATES = 5
# Сколько трендов/андиграунда запрашивать
TRENDING_FETCH = 24
UNDERGROUND_FETCH = 8


class RecommendationsFeed:
    """Сборщик ленты рекомендаций. API-объекты инъецируются для тестов."""

    def __init__(self, au_api=None, sc_api=None, hh_api=None, ttl=FEED_TTL_SEC):
        self.au_api = au_api
        self.sc_api = sc_api
        self.hh_api = hh_api
        self._ttl = ttl
        self._cache = {}          # ключ сборки -> (timestamp, tracks)
        self._lock = threading.Lock()
        self.last_errors = []     # v1.3.25: почему лента могла быть пустой

    # ---------- публичный API ----------

    def get_feed(self, genre=None, time_range="week", limit=32,
                 seeds=None, exclude=None):
        """Собирает ленту. Каждый трек получает поле 'reason' (текст для UI).

        seeds: треки-семена (избранное/история); exclude: ключи (source, id),
        которые не должны попасть в ленту (семена, избранное И прослушанное —
        с v1.3.22 лента не повторяет то, что уже слышно в плеере).
        genre/time_range влияют только на трендовый блок.
        """
        key = (genre or "", time_range)
        now = time.monotonic()
        with self._lock:
            hit = self._cache.get(key)
            if hit and now - hit[0] < self._ttl:
                # v1.3.30-фикс: exclude повторно применяется и при cache-hit.
                # Раньше фильтр «не показывать услышанное/избранное» работал
                # только при сборке: трек, добавленный в избранное/историю
                # ПОСЛЕ сборки ленты, ещё 10 минут (TTL) болтался в фиде.
                excl = exclude or set()
                if excl:
                    def _excluded(t):
                        try:
                            return (t.get("source"), str(t.get("id"))) in excl
                        except Exception:
                            return True
                    fresh = [t for t in hit[1] if not _excluded(t)]
                    if len(fresh) != len(hit[1]):
                        hit[1][:] = fresh   # подчистим и сам кэш, чтобы фильтр не «дышал»
                return hit[1][:limit]

        tracks = self._build(genre, time_range, seeds, exclude)
        with self._lock:
            self._cache[key] = (time.monotonic(), tracks)
        return tracks[:limit]

    def clear_cache(self):
        """Сброс кэша (кнопка обновить, смена избранного)."""
        with self._lock:
            self._cache.clear()

    def refresh(self, genre=None, time_range="week", limit=32,
                seeds=None, exclude=None):
        """Принудительная пересборка мимо кэша."""
        self.clear_cache()
        return self.get_feed(genre, time_range, limit, seeds, exclude)

    # ---------- сборка ----------

    def _build(self, genre, time_range, seeds, exclude):
        feed = []
        seen = set()
        self.last_errors = []   # свежая сборка — свежие причины пустоты

        def excluded(track):
            try:
                return (track.get("source"), str(track.get("id"))) in (exclude or set())
            except Exception:
                return True

        def push(cands, reason):
            added = 0
            for t in cands:
                if not t or not t.get("id") or not t.get("source"):
                    continue
                k = (t.get("source"), str(t.get("id")))
                if k in seen or excluded(t):
                    continue
                seen.add(k)
                out = dict(t)
                out["reason"] = reason
                feed.append(out)
                added += 1
            return added

        # 1) Персональные пункты по семенам
        for seed in (seeds or [])[:MAX_SEEDS]:
            cands, base = self._seed_candidates(seed)
            if cands:
                artist = (seed.get("artist") or "").strip()
                title = (seed.get("title") or "").strip()
                # Причина — по самому семени: «Похоже на: Artist — Title»
                label = f"{artist} — {title}" if artist else title
                push(cands, (base, label))

        # 2) Тренды Audius (фильтр жанра/периода)
        if self.au_api:
            try:
                push(self.au_api.trending(genre=genre, time_range=time_range,
                                          limit=TRENDING_FETCH), ("trend", ""))
            except Exception as e:
                log_error("Лента: тренды Audius", e)
                self.last_errors.append("audius trending")

        # 3) Андиграунд — добор свежих имён
        if self.au_api:
            try:
                push(self.au_api.underground(limit=UNDERGROUND_FETCH),
                     ("underground", ""))
            except Exception as e:
                log_error("Лента: андиграунд Audius", e)
                self.last_errors.append("audius underground")

        return feed

    def _seed_candidates(self, seed):
        """Кандидаты «похожего» для семени. Возвращает (треки, i18n-ключ причины).

        Цепочка: SC related (тот же источник, честный related-endpoint) ->
        Audius поиск «артист жанр» -> HearThis поиск. Падения тихие."""
        artist = (seed.get("artist") or "").strip()
        genre = (seed.get("genre") or "").strip()

        # SoundCloud related: работает только для треков SoundCloud с client_id
        if seed.get("source") == "soundcloud" and seed.get("id") \
                and self.sc_api and getattr(self.sc_api, "client_id", None):
            try:
                related = self.sc_api.get_related(seed["id"], limit=SEED_CANDIDATES)
                if related:
                    return related, "similar"
            except Exception as e:
                log_error("Лента: SC related", e)

        q = " ".join(x for x in (artist, genre) if x)
        if not q:
            return [], "similar"

        if self.au_api:
            try:
                found = self.au_api.search(q, limit=SEED_CANDIDATES)
                if found:
                    return found, "similar"
            except Exception as e:
                log_error("Лента: Audius поиск по семени", e)

        if self.hh_api:
            try:
                found = self.hh_api.search(q, limit=SEED_CANDIDATES)
                if found:
                    return found, "similar"
            except Exception as e:
                log_error("Лента: HearThis поиск по семени", e)

        return [], "similar"
