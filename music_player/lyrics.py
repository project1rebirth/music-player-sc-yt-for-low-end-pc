"""
Текст песни как в Spotify (v1.3.18) — синхронизированные строки, подсвеченные
по ходу песни, с кликом-перемоткой.

Откуда текст:
  1) сайдкар .lrc/.txt рядом с файлом трека (song.mp3.lrc или song.lrc);
  2) LRCLIB.net — открытый API синхронизированных текстов, без ключей;
  3) plain-текст (без таймингов) — показывается прокруткой без подсветки.

Кэш: cache/lyrics/<md5(artist|title)>.json — тексты не меняются, TTL не нужен.
Негативный результат («не найдено») кэшируется ТОЛЬКО в памяти на 10 минут,
чтобы не долбить сеть на каждый показ панели — low-end friendly.

UI: LyricsPanel на Canvas — текущая строка крупным цветом темы, остальные
приглушены; авто-прокрутка держит текущую строку на ~40% высоты (follow);
ручная прокрутка колесом приостанавливает follow на 10 сек; клик по строке
перематывает песню. Ноль картинок, при смене строки трогаем 2 айтема —
на low-end бесплатно.
"""
import bisect
import hashlib
import json
import os
import re
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
import urllib.error
import urllib.parse
import urllib.request
from tkinter import ttk

from themes import COLORS  # живой словарь темы, мутируется apply_theme()
from utils import log_error, CACHE_DIR

VERSION_TXT = "1.3.27"
# LRCLIB просит честный User-Agent с контактом (их etiquette для клиентов):
# заодно это страховка от будущих анти-бот фильтров по «анонимным» UA.
USER_AGENT = (f"LRed/{VERSION_TXT} (desktop player; low-end friendly; "
              "+https://github.com/project1rebirth/LRed-Music-Player)")
LRCLIB_GET = "https://lrclib.net/api/get"
LRCLIB_SEARCH = "https://lrclib.net/api/search"
HTTP_TIMEOUT = 10
NEG_TTL = 600  # сек — сколько помним «текста нет», чтобы не ходить в сеть повторно

# Подсветка строки сработает на LEAD секунд РАНЬШЕ её метки: LRC-тайминги
# набиты людьми и часто чуть запаздывают, а глаз считает «в такт» только
# подсветку, пришедшую одновременно с вокалом (поздняя = отстаёт).
LINE_LEAD = 0.15
SHIFT_STEP = 0.5   # шаг кнопок калибровки ±
SHIFT_LIMIT = 10.0 # предел ручного сдвига, сек

# kinds результата
K_SYNCED = "synced"          # [(sec, text), ...] — подсветка по времени
K_PLAIN = "plain"            # текст без таймингов
K_INSTRUMENTAL = "instrumental"
K_NONE = "none"
K_ERROR = "error"


class NetworkError(Exception):
    """LRCLIB недоступен (сеть лежит/5xx/лимит) — НЕ «текста нет».
    Не кэшируется негативно: сеть вернётся — снова попробуем."""
    pass


# ============================================================
# LRC-ПАРСЕР
# ============================================================
_STAMP = re.compile(r"\[(\d{1,3}):(\d{1,2})(?:[.:](\d{1,3}))?\]")
_META = re.compile(r"^\[([a-zA-Z][a-zA-Z_]*):([^\]]*)\]")


def parse_lrc(text):
    """LRC -> отсортированный [(sec, line), ...].

    Понимает: [mm:ss], [mm:ss.xx], [mm:ss.xxx], несколько меток на строке
    (повторы припева), [offset:±ms] (плюс = слова раньше), метатэги
    [ar:]/[ti:]/[al:]/[by:]/[re:]/[ve:]/[length:]/[au:]/[hash:]/[tool:] —
    пропускает. Строки без меток и пустые — игнорирует."""
    result = []
    offset = 0.0
    for raw in str(text or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        m = _META.match(line)
        if m and not _STAMP.match(line):
            if m.group(1).lower() == "offset":
                try:
                    offset = float(m.group(2)) / 1000.0
                except (TypeError, ValueError):
                    offset = 0.0
            continue
        stamps = _STAMP.findall(line)
        if not stamps:
            continue
        # текст берём после ПОСЛЕДНЕЙ метки (несколько меток = тот же текст много раз)
        pos = 0
        for mm, ss, frac in stamps:
            nxt = _STAMP.search(line, pos)
            if nxt:
                pos = nxt.end()
        text_part = line[pos:].strip() if pos else line.strip()
        if not text_part:
            continue
        for mm, ss, frac in stamps:
            sec = int(mm) * 60 + int(ss)
            if frac:
                sec += float("0." + frac)
            t = max(0.0, sec - offset)
            result.append((round(t, 3), text_part))
    result.sort(key=lambda p: p[0])
    return result


# ============================================================
# ЧИСТКА ЗАГОЛОВКОВ ДЛЯ ПОИСКА ТЕКСТА
# ============================================================
_BRACKET = re.compile(r"\(([^)]*)\)|\[([^\]]*)\]")
_NOISE = re.compile(
    r"official|video|audio|lyrics?|lyric|hd|4k|8k|hq|mv|m/v|visualizer|"
    r"remaster(?:ed)?|color\s*coded|kanji|romaji|romanized|eng(?:lish)?|"
    r"sub(?:s)?|cc|esp|full\s*album|explicit|clean|instrumental|live|"
    r"nightcore|speed\s*up|slowed|reverb|cover|karaoke|fan\s*video|"
    r"remix(?:es)?|bootleg|extended\s*mix|radio\s*edit|vip",
    re.I)
_FEAT = re.compile(r"\s*\b(feat\.?|featuring|ft\.?|vs\.?)\s+.*$", re.I)
_MULTI_SP = re.compile(r"\s{2,}")


def clean_title(title):
    """Убирает «(Official Video)», «[Lyrics]», «feat. ...», «| ...» хвосты —
    иначе LRCLIB не находит трек по мусорному заголовку."""
    s = str(title or "")

    def _br(m):
        inner = m.group(1) if m.group(1) is not None else (m.group(2) or "")
        return " " if _NOISE.search(inner or "") else " "

    s = _BRACKET.sub(_br, s)
    s = _FEAT.sub("", s)
    s = s.split("|")[0]
    s = s.split(" - Topic")[0]           # YouTube-каналы авто-заливки
    s = s.replace("VEVO", "").replace("vevo", "")
    s = _MULTI_SP.sub(" ", s).strip(" -–—~")
    return s


def clean_artist(artist):
    """Тот же мусор в имени исполнителя (Topic-каналы, VEVO)."""
    s = str(artist or "")
    s = s.split(" - Topic")[0]
    s = s.replace("VEVO", "").replace("vevo", "")
    return _MULTI_SP.sub(" ", s).strip(" -–—")


# ============================================================
# ФЕТЧЕР: сайдкар .lrc -> кэш -> LRCLIB
# ============================================================
class LyricsFetcher:
    def __init__(self, cache_dir=None):
        self.cache_dir = cache_dir or os.path.join(str(CACHE_DIR), "lyrics")
        try:
            os.makedirs(self.cache_dir, exist_ok=True)
        except Exception as e:
            log_error("Lyrics cache dir", e)
        self._mem = {}
        self._neg = {}   # ключ -> время последней «не найдено»
        self._lock = threading.Lock()

    # ---------- кэш ----------
    @staticmethod
    def cache_key(artist, title):
        a = clean_artist(artist).lower().strip()
        t = clean_title(title).lower().strip()
        return hashlib.md5(f"{a}|{t}".encode("utf-8")).hexdigest()

    def _cache_path(self, key):
        return os.path.join(self.cache_dir, f"{key}.json")

    def _cache_get(self, key):
        with self._lock:
            if key in self._mem:
                return dict(self._mem[key])
            ts = self._neg.get(key)
            if ts and time.time() - ts < NEG_TTL:
                return {"kind": K_NONE, "lines": [], "plain": None,
                        "source": None, "instrumental": False}
            # v1.3.30-фикс: чтение дискового кэша тоже под lock'ом — fetch()
            # стартует в новом потоке на каждый трек, без lock'а два потока
            # могли одновременно читать/писать один файл.
            p = self._cache_path(key)
            if os.path.exists(p) and os.path.getsize(p) > 2:
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    if data.get("kind") in (K_SYNCED, K_PLAIN, K_INSTRUMENTAL):
                        data["lines"] = [tuple(x) for x in data.get("lines", [])]
                        self._mem[key] = dict(data)
                        return data
                except Exception as e:
                    log_error("Lyrics cache read", e)
        return None

    def _cache_put(self, key, result):
        with self._lock:
            self._mem[key] = dict(result)
            # Капа памяти: тексты небольшие, но за долгую сессию их набегает
            # много — держим последние 64, старые вытесняются по порядку вставки
            if len(self._mem) > 64:
                for old in list(self._mem.keys())[:-64]:
                    self._mem.pop(old, None)
            # v1.3.30-фикс: атомарная запись (tmp + os.replace) под lock'ом.
            # Раньше два потока при быстрой смене трека писали один и тот же
            # {md5}.json одновременно без lock'а — байты перемешивались,
            # битый JSON оставался на диске до следующего удачного put.
            try:
                p = self._cache_path(key)
                tmp = p + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(result, f, ensure_ascii=False)
                os.replace(tmp, p)
            except Exception as e:
                log_error("Lyrics cache write", e)

    # ---------- сайдкар ----------
    @staticmethod
    def find_sidecar(audio_path):
        """Локальный .lrc/.txt рядом с аудиофайлом.

        v1.3.26: принимаем ОБЕ конвенции имени — «song.mp3.lrc» (полное имя
        файла + .lrc, так кладут VLC/foobar2000/MusicBee и большинство
        пользователей) и «song.lrc» (имя без расширения, так отдают многие
        lrc-редакторы). Это была реальная причина «текст не найден» у
        локальных файлов: код видел только вторую форму.
        Порядок: более конкретное полное имя первым."""
        if not audio_path:
            return None
        base, ext = os.path.splitext(str(audio_path))
        for cand in (base + ext + ".lrc", base + ".lrc",
                     base + ext + ".txt", base + ".txt"):
            if os.path.exists(cand) and os.path.getsize(cand) > 4:
                return cand
        return None

    def _load_sidecar(self, path):
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                raw = f.read()
        except Exception as e:
            log_error("Lyrics sidecar", e)
            return None
        lines = parse_lrc(raw)
        if lines:
            return {"kind": K_SYNCED, "lines": lines, "plain": None,
                    "source": "local", "instrumental": False}
        if raw.strip():
            return {"kind": K_PLAIN, "lines": [], "plain": raw.strip(),
                    "source": "local", "instrumental": False}
        return None

    # ---------- LRCLIB ----------
    def _http_json(self, url, params):
        """GET с одним ретраем: на флэпах домашней сети (DNS/роутер/Wi-Fi)
        единственный повтор через 0.5 с спасает от ложного «сеть недоступна».
        4xx не ретраим (лимит/нет трека — это ответ, а не сбой), 5xx — ретраим."""
        qs = urllib.parse.urlencode(params)
        for attempt in (1, 2):
            req = urllib.request.Request(f"{url}?{qs}", headers={
                "User-Agent": USER_AGENT, "Accept": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as resp:
                    return json.loads(resp.read().decode("utf-8", "replace"))
            except urllib.error.HTTPError as e:
                if attempt == 1 and 500 <= e.code < 600:
                    time.sleep(0.5)
                    continue
                raise
            except OSError as e:   # URLError/DNS/socket.timeout
                reason = getattr(e, "reason", e)
                if attempt == 1:
                    time.sleep(0.5)
                    continue
                raise NetworkError(f"LRCLIB недоступен: {reason}") from e

    def _result_from_item(self, item):
        if not isinstance(item, dict):
            return None
        if item.get("instrumental"):
            return {"kind": K_INSTRUMENTAL, "lines": [], "plain": None,
                    "source": "lrclib", "instrumental": True}
        lines = parse_lrc(item.get("syncedLyrics") or "")
        if lines:
            return {"kind": K_SYNCED, "lines": lines,
                    "plain": (item.get("plainLyrics") or "").strip() or None,
                    "source": "lrclib", "instrumental": False}
        plain = (item.get("plainLyrics") or "").strip()
        if plain:
            return {"kind": K_PLAIN, "lines": [], "plain": plain,
                    "source": "lrclib", "instrumental": False}
        return None

    def _search_lrclib(self, artist, title, duration):
        artist_c = clean_artist(artist)
        title_c = clean_title(title)
        # 1) точный get (точнее всего) — при известной длительности
        #    404 = «в кэше LRCLIB нет» (норма, идём в поиск); остальная сетевая
        #    боль (лежит, 5xx, лимит) — NetworkError, чтобы НЕ кэшировать «нет»
        if artist_c and title_c:
            params = {"artist_name": artist_c, "track_name": title_c}
            if duration and duration > 20:
                params["duration"] = int(round(duration))
            try:
                res = self._result_from_item(self._http_json(LRCLIB_GET, params))
                if res:
                    return res
            except urllib.error.HTTPError as e:
                if e.code not in (404, 400):
                    raise NetworkError(f"LRCLIB get HTTP {e.code}") from e
            except urllib.error.URLError as e:
                raise NetworkError(f"LRCLIB get недоступен: {e.reason}") from e
        # 2) поиск: по названию+артисту, затем просто по названию
        queries = []
        if artist_c and title_c:
            queries.append({"track_name": title_c, "artist_name": artist_c})
        if title_c:
            queries.append({"q": f"{artist_c} {title_c}".strip()})
        if not queries:
            return None
        for params in queries:
            try:
                items = self._http_json(LRCLIB_SEARCH, params)
            except urllib.error.HTTPError as e:
                raise NetworkError(f"LRCLIB search HTTP {e.code}") from e
            except urllib.error.URLError as e:
                raise NetworkError(f"LRCLIB search недоступен: {e.reason}") from e
            except json.JSONDecodeError as e:
                raise NetworkError(f"LRCLIB search: битый JSON") from e
            if not isinstance(items, list) or not items:
                continue
            pairs = [(i, self._result_from_item(i)) for i in items]
            pairs = [(i, r) for i, r in pairs if r]
            if not pairs:
                continue
            if duration and duration > 20 and len(pairs) > 1:
                scored = []
                for item, res in pairs:
                    try:
                        d = float(item.get("duration"))
                    except (TypeError, ValueError):
                        d = -1.0
                    scored.append((abs(d - duration), res))
                scored.sort(key=lambda p: p[0])
                return scored[0][1]   # самый близкий по длительности
            return pairs[0][1]
        return None

    # ---------- главный вход ----------
    def fetch(self, artist, title, duration=None, audio_path=None):
        """Результат вида
        {"kind": synced|plain|instrumental|none|error,
         "lines": [(sec, text)], "plain": str|None,
         "source": local|lrclib|None, "instrumental": bool}
        Никогда не бросает исключений (вызывается из worker-потока)."""
        if not str(title or "").strip():
            return {"kind": K_NONE, "lines": [], "plain": None,
                    "source": None, "instrumental": False}
        # 1) сайдкар рядом с файлом — приоритет (пользователь сам положил)
        side = self.find_sidecar(audio_path)
        if side:
            res = self._load_sidecar(side)
            if res:
                return res
        # 2) кэш (память/диск) + негативный TTL
        key = self.cache_key(artist, title)
        cached = self._cache_get(key)
        if cached:
            return cached
        # 3) сеть
        try:
            res = self._search_lrclib(artist, title, duration)
        except Exception as e:
            log_error("Lyrics fetch", e)
            return {"kind": K_ERROR, "lines": [], "plain": None,
                    "source": None, "instrumental": False}
        if res:
            self._cache_put(key, res)
            return res
        with self._lock:
            self._neg[key] = time.time()
            # v1.3.30-фикс: _neg раньше рос безгранично — чистим протухшие
            # записи при добавлении, чтобы за долгую сессию не раздувать ОЗУ
            if len(self._neg) > 256:
                now = time.time()
                self._neg = {k: ts for k, ts in self._neg.items()
                             if now - ts < NEG_TTL}
        return {"kind": K_NONE, "lines": [], "plain": None,
                "source": None, "instrumental": False}


# ============================================================
# UI-ПАНЕЛЬ «ТЕКСТ ПЕСНИ» (Canvas, Spotify-стиль)
# ============================================================
class LyricsPanel(tk.Frame):
    """Панель текста: шапка (🎤 Текст песни • источник • ✕) + Canvas строк.

    Синхронизированный режим: текущая строка — цвет fg (крупнее, жирнее) на
    фоне-«пилюле», остальные — fg_secondary; follow держит текущую строку
    на ~40% высоты; колесо мыши / скроллбар приостанавливают follow на 10 сек;
    клик по строке — seek (как в Spotify).
    Обычный режим (plain): те же строки без таймингов, прокрутка вручную."""

    def __init__(self, master, t_func, ui_family, fa_font=None,
                 seek_callback=None, on_close=None, canvas_height=200,
                 shift_ms=0, on_shift_change=None):
        super().__init__(master, bg=COLORS["bg"], padx=10, pady=4)
        self._t = t_func
        self._family = ui_family
        self._fa_font = fa_font
        self._seek_cb = seek_callback
        self._on_close = on_close
        self._on_shift_change = on_shift_change
        self._shift = max(-SHIFT_LIMIT, min(SHIFT_LIMIT, (shift_ms or 0) / 1000.0))
        self._last_pos = None

        # состояние контента
        self._lines = []            # [(sec, text)] — synced
        self._times = []            # тайминги отдельно: bisect каждый тик без аллокаций
        self._plain = None
        self._kind = K_NONE
        self._source = None
        self._chunks = []           # [(y_center, canvas_id, role)]
        self._cur = -1
        self._pill = None
        self._follow = True
        self._follow_resume_id = None
        self._anim_id = None
        self._rebuild_id = None
        self._font_small = None
        self._font_cur = None
        self._state_key = "lyrics_loading"

        # --- шапка ---
        head = tk.Frame(self, bg=COLORS["bg"])
        head.pack(fill=tk.X)
        self.lbl_title = tk.Label(head, text=f"🎤 {t_func('lyrics_title')}",
                                  bg=COLORS["bg"], fg=COLORS["fg"],
                                  font=(ui_family, 10, "bold"), anchor="w")
        self.lbl_title.pack(side=tk.LEFT)
        self.btn_close = tk.Button(head, text="✕", bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                                   activebackground=COLORS["hover"], activeforeground=COLORS["fg"],
                                   relief=tk.FLAT, cursor="hand2", bd=0,
                                   font=(ui_family, 9, "bold"), padx=8, pady=1,
                                   command=self._close_clicked)
        self.btn_close.pack(side=tk.RIGHT)
        # --- калибровка ±: если трек/источник врут на полсекунды, юзер сам
        #     подгоняет подсветку как в Spotify, без правки .lrc ---
        # pack(side=RIGHT) вставляет каждый следующий виджет левее предыдущего,
        # поэтому упаковываем в обратном порядке: получится [−][±0.0 s][+][✕]
        self.btn_shift_minus = tk.Button(head, text="−", width=2,
                                         bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                                         activebackground=COLORS["hover"], activeforeground=COLORS["fg"],
                                         relief=tk.FLAT, cursor="hand2", bd=0,
                                         font=(ui_family, 9, "bold"), padx=2, pady=1,
                                         command=lambda: self._shift_delta(-SHIFT_STEP))
        self.lbl_shift = tk.Label(head, text=self._shift_label(), bg=COLORS["bg"],
                                  fg=COLORS["fg_secondary"], width=7,
                                  font=(ui_family, 8), anchor="e")
        self.btn_shift_plus = tk.Button(head, text="+", width=2,
                                        bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                                        activebackground=COLORS["hover"], activeforeground=COLORS["fg"],
                                        relief=tk.FLAT, cursor="hand2", bd=0,
                                        font=(ui_family, 9, "bold"), padx=2, pady=1,
                                        command=lambda: self._shift_delta(SHIFT_STEP))
        self.btn_shift_plus.pack(side=tk.RIGHT)
        self.lbl_shift.pack(side=tk.RIGHT)
        self.btn_shift_minus.pack(side=tk.RIGHT)
        self.lbl_state = tk.Label(head, text="", bg=COLORS["bg"],
                                  fg=COLORS["fg_secondary"],
                                  font=(ui_family, 8), anchor="e")
        self.lbl_state.pack(side=tk.RIGHT, padx=(0, 6))

        body = tk.Frame(self, bg=COLORS["bg"])
        body.pack(fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(body, height=canvas_height, bg=COLORS["bg"],
                                highlightthickness=0, bd=0)
        self.sb = ttk.Scrollbar(body, orient=tk.VERTICAL, command=self._on_sb,
                                style="Custom.Vertical.TScrollbar")
        self.canvas.configure(yscrollcommand=self.sb.set)
        self.sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # пилюля «вернуться к текущей строке» — появляется при ручной прокрутке
        self.btn_follow = tk.Button(self, text=t_func("lyrics_follow"),
                                    bg=COLORS["accent"], fg=COLORS["accent_fg"],
                                    activebackground=COLORS["accent_hover"],
                                    activeforeground=COLORS["accent_fg"],
                                    relief=tk.FLAT, cursor="hand2", bd=0,
                                    font=(ui_family, 8, "bold"), padx=10, pady=3,
                                    command=self._jump_to_current)
        self.btn_follow.place_forget()

        self.canvas.bind("<MouseWheel>", self._manual_scroll)
        self.canvas.bind("<Button-4>", self._manual_scroll)
        self.canvas.bind("<Button-5>", self._manual_scroll)
        self.canvas.bind("<Button-1>", self._on_click)
        self.canvas.bind("<Configure>", lambda e: self._schedule_rebuild())
        self.bind("<Destroy>", self._on_destroy)

        self._set_state_text()

    # ---------- публичный API ----------
    def refresh_texts(self):
        """Язык сменился — обновляем подписи."""
        self.lbl_title.configure(text=f"🎤 {self._t('lyrics_title')}")
        self.btn_follow.configure(text=self._t("lyrics_follow"))
        self._set_state_text()
        self._schedule_rebuild()

    def refresh_theme(self):
        """Тема сменилась — перекрашиваем всё по ролям из живого COLORS."""
        self.configure(bg=COLORS["bg"])
        for w in self.winfo_children():
            try:
                w.configure(bg=COLORS["bg"])
            except tk.TclError:
                pass
        self.lbl_title.configure(fg=COLORS["fg"])
        self.lbl_state.configure(fg=COLORS["fg_secondary"])
        self.lbl_shift.configure(fg=COLORS["fg_secondary"])
        for b in (self.btn_close, self.btn_shift_minus, self.btn_shift_plus):
            b.configure(bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                        activebackground=COLORS["hover"], activeforeground=COLORS["fg"])
        self.canvas.configure(bg=COLORS["bg"])
        self.btn_follow.configure(bg=COLORS["accent"], fg=COLORS["accent_fg"],
                                  activebackground=COLORS["accent_hover"],
                                  activeforeground=COLORS["accent_fg"])
        self._restyle_all()
        self._place_pill()

    def set_message(self, key):
        """Произвольное сообщение вместо строк (загрузка / нет трека / ошибка)."""
        self._kind = K_NONE
        self._lines = []
        self._times = []
        self._plain = None
        self._cur = -1
        self._state_key = key
        self._set_state_text()
        self._rebuild_content()

    def set_loading(self):
        self.set_message("lyrics_loading")

    def set_result(self, result):
        """result — словарь из LyricsFetcher.fetch()."""
        self._kind = result.get("kind", K_NONE)
        self._source = result.get("source")
        self._lines = [tuple(x) for x in result.get("lines", [])]
        self._times = [t for (t, _) in self._lines]
        self._plain = result.get("plain")
        self._cur = -1
        self._follow = True
        self._hide_follow_btn()
        local = self._source == "local"
        key = {
            K_SYNCED: "lyrics_state_local" if local else "lyrics_state_synced",
            K_PLAIN: "lyrics_state_local_plain" if local else "lyrics_state_plain",
            K_INSTRUMENTAL: "lyrics_state_instrumental",
            K_NONE: "lyrics_state_none",
            K_ERROR: "lyrics_state_error",
        }.get(self._kind, "lyrics_state_none")
        self._state_key = key
        self._set_state_text()
        self._rebuild_content()

    def update_position(self, pos):
        """Тик позиции. При смене строки трогаем 2 айтема.

        v1.3.19: pos теперь точный (player.get_position() — без устаревания
        полсекундного потока), подсветка с опережением LINE_LEAD и ручным
        сдвигом ± из калибровки. Последняя позиция запоминается — кнопки ±
        пересвечивают строки немедленно, не дожидаясь следующего тика."""
        self._last_pos = pos
        if self._kind != K_SYNCED or not self._lines:
            return
        eff = (float(pos or 0) + LINE_LEAD + self._shift)
        idx = self._line_index_at(eff)
        if idx == self._cur:
            return
        old = self._cur
        self._cur = idx
        self._style_line(old)
        self._style_line(idx)
        self._place_pill()
        if self._follow:
            self._scroll_to_current()

    # ---------- внутреннее ----------
    def _shift_label(self):
        return f"{self._shift:+.1f} s" if self._shift else "±0.0 s"

    def _shift_delta(self, d):
        """Калибровка подсветки: −/+ по 0.5 с в пределах ±SHIFT_LIMIT.
        Сохраняется в конфиг через колбэк и применяется сразу."""
        self._shift = round(max(-SHIFT_LIMIT, min(SHIFT_LIMIT, self._shift + d)), 1)
        self.lbl_shift.configure(text=self._shift_label())
        if self._on_shift_change:
            try:
                self._on_shift_change(int(round(self._shift * 1000)))
            except Exception as e:
                log_error("Lyrics shift cb", e)
        if self._last_pos is not None:
            self.update_position(self._last_pos)

    def _set_state_text(self):
        self.lbl_state.configure(text=self._t(self._state_key))

    def _line_index_at(self, pos):
        """Индекс строки, которая сейчас поёт: последняя с t <= pos.
        Тайминги предвычислены (self._times) — тик не аллоцирует список."""
        if not self._times:
            return -1
        return max(-1, bisect.bisect_right(self._times, float(pos or 0)) - 1)

    def _fonts(self):
        if self._font_small is None:
            self._font_small = tkfont.Font(family=self._family, size=11)
            self._font_cur = tkfont.Font(family=self._family, size=13, weight="bold")
        return self._font_small, self._font_cur

    def _wrap_chunks(self, text, font, width):
        """Длинная строка -> несколько визуальных кусков по ширине канваса.
        Меряем ЖИРНЫМ шрифтом (он шире), чтобы при подсветке текст не резался."""
        width = max(int(width), 160)
        words = text.split()
        if not words:
            return [text]
        chunks, cur = [], ""
        for w in words:
            trial = f"{cur} {w}".strip()
            if not cur or font.measure(trial) <= width:
                cur = trial
            else:
                chunks.append(cur)
                cur = w
        if cur:
            chunks.append(cur)
        return chunks

    def _rebuild_content(self):
        try:
            self.canvas.delete("all")
        except tk.TclError:
            return
        self._chunks = []
        self._pill = None
        view_h = max(int(self.canvas.winfo_height() or 200), 120)
        w = max(int(self.canvas.winfo_width() or 380), 200) - 30

        if self._kind in (K_NONE, K_ERROR, K_INSTRUMENTAL) and not self._lines:
            cid = self.canvas.create_text(
                w // 2 + 15, view_h // 2, text=self._t(self._state_key), width=w,
                fill=COLORS["fg_secondary"], font=(self._family, 9, "italic"),
                anchor="center", justify="center", tags=("msg",))
            self._chunks = [(view_h // 2, cid, "msg")]
            return

        if self._kind == K_PLAIN:
            self._build_plain(w)
            return

        # --- synced: строка = логическая линия, куски = визуальные ---
        f_small, f_cur = self._fonts()
        line_gap = 12
        chunk_gap = 4
        y = view_h * 0.4
        for li, (_, text) in enumerate(self._lines):
            parts = self._wrap_chunks(text, f_cur, w)
            first_y = y
            for part in parts:
                cid = self.canvas.create_text(
                    w // 2 + 15, y, text=part, fill=COLORS["fg_secondary"],
                    font=f_small, anchor="center", tags=("line", str(li)))
                self._chunks.append((y, cid, "dim"))
                y += f_small.metrics("linespace") + chunk_gap
            y = first_y + f_small.metrics("linespace") + line_gap
        y += view_h * 0.3
        self.canvas.configure(scrollregion=(0, 0, w + 30, y))
        self._style_line(self._cur)
        self._place_pill()

    def _build_plain(self, w):
        """Plain-текст: те же текст-айтемы, ручная прокрутка, без подсветки."""
        f_small, _ = self._fonts()
        y = 14
        for para in (self._plain or "").splitlines():
            para = para.strip()
            if not para:
                y += f_small.metrics("linespace") // 2
                continue
            for part in self._wrap_chunks(para, f_small, w):
                cid = self.canvas.create_text(
                    15, y, text=part, fill=COLORS["fg"],
                    font=f_small, anchor="nw", tags=("plain",))
                self._chunks.append((y, cid, "plain"))
                y += f_small.metrics("linespace") + 2
        self.canvas.configure(scrollregion=(0, 0, w + 30, y + 14))
        self.canvas.yview_moveto(0)

    # ---------- стили ----------
    def _restyle_all(self):
        """Перекрашивает ВСЕ строки под текущий self._cur (смена темы, rebuild)."""
        f_small, f_cur = self._fonts()
        for (_, cid, role) in self._chunks:
            if role != "dim":
                continue
            tags = self.canvas.gettags(cid)
            if not tags or tags[0] != "line":
                continue
            try:
                li = int(tags[1])
            except (IndexError, ValueError):
                continue
            is_cur = li == self._cur
            try:
                self.canvas.itemconfigure(
                    cid,
                    fill=COLORS["fg"] if is_cur else COLORS["fg_secondary"],
                    font=f_cur if is_cur else f_small)
            except tk.TclError:
                pass

    def _style_line(self, li):
        """Перекрашивает ОДНУ логическую строку (все её визуальные куски)."""
        if li < 0:
            return
        f_small, f_cur = self._fonts()
        is_cur = li == self._cur
        fill = COLORS["fg"] if is_cur else COLORS["fg_secondary"]
        font = f_cur if is_cur else f_small
        tag = "line"
        for (_, cid, role) in self._chunks:
            if role != "dim":
                continue
            tags = self.canvas.gettags(cid)
            if tags and tags[0] == tag and tags[1] == str(li):
                try:
                    self.canvas.itemconfigure(cid, fill=fill, font=font)
                except tk.TclError:
                    pass

    def _place_pill(self):
        """Фон-плашка за текущей строкой: объединённый bbox всех её кусков."""
        if self._cur < 0 or self._kind != K_SYNCED:
            return
        x1 = y1 = None
        x2 = y2 = None
        for (_, cid, role) in self._chunks:
            if role != "dim":
                continue
            tags = self.canvas.gettags(cid)
            if tags and tags[0] == "line" and tags[1] == str(self._cur):
                bbox = self.canvas.bbox(cid)
                if not bbox:
                    continue
                a, b, c, d = bbox
                x1 = a if x1 is None else min(x1, a)
                y1 = b if y1 is None else min(y1, b)
                x2 = c if x2 is None else max(x2, c)
                y2 = d if y2 is None else max(y2, d)
        if x1 is None:
            return
        if self._pill is not None and self.canvas.type(self._pill):
            self.canvas.coords(self._pill, x1 - 10, y1 - 4, x2 + 10, y2 + 4)
        else:
            self._pill = self.canvas.create_rectangle(
                x1 - 10, y1 - 4, x2 + 10, y2 + 4,
                fill=COLORS["bg_secondary"], outline=COLORS["border"], width=1,
                tags=("pill",))
            self.canvas.tag_lower("pill", "line")
        self.canvas.itemconfigure(self._pill, fill=COLORS["bg_secondary"],
                                  outline=COLORS["border"])

    def _scroll_to_current(self):
        if self._cur < 0:
            return
        target = None
        for (_, cid, role) in self._chunks:
            tags = self.canvas.gettags(cid)
            if role == "dim" and tags and tags[0] == "line" and tags[1] == str(self._cur):
                target = self._chunks_chords(cid)
                break
        if target is None:
            return
        try:
            view_h = max(self.canvas.winfo_height(), 1)
            sr = self.canvas.tk.splitlist(self.canvas.cget("scrollregion"))
            total = float(sr[3]) if len(sr) >= 4 else 0.0
            if total <= 0:
                return
            frac = max(0.0, min(1.0, (target - view_h * 0.4) / total))
            self._animate_scroll(frac)
        except Exception:
            pass

    def _chunks_chords(self, cid):
        try:
            bbox = self.canvas.bbox(cid)
            return (bbox[1] + bbox[3]) / 2.0 if bbox else 0.0
        except tk.TclError:
            return 0.0

    def _animate_scroll(self, frac, step=0):
        """Подезд за 4 шага по 40 мс — глазам приятно, CPU почти ноль."""
        try:
            cur = self.canvas.yview()[0]
            if step >= 4:
                self.canvas.yview_moveto(frac)
                self._anim_id = None
                return
            k = 0.45
            self.canvas.yview_moveto(cur + (frac - cur) * k)
        except tk.TclError:
            self._anim_id = None
            return
        self._anim_id = self.after(40, lambda: self._animate_scroll(frac, step + 1))

    # ---------- follow / ручная прокрутка ----------
    def _manual_scroll(self, event=None):
        """Пользователь листает сам — follow пауза 10 сек, потом вернётся сама."""
        self._follow = False
        num = getattr(event, "num", None)
        delta = getattr(event, "delta", 0) or 0
        try:
            if num == 4 or delta > 0:
                self.canvas.yview_scroll(-1, "units")
            elif num == 5 or delta < 0:
                self.canvas.yview_scroll(1, "units")
        except tk.TclError:
            pass
        self._show_follow_btn()
        if self._follow_resume_id:
            try:
                self.after_cancel(self._follow_resume_id)
            except Exception:
                pass
        self._follow_resume_id = self.after(10000, self._resume_follow)
        return "break"

    def _on_sb(self, first, last):
        """Drag скроллбара — тоже ручная прокрутка (follow пауза)."""
        try:
            self.canvas.yview_moveto(first)
        except tk.TclError:
            pass
        self._follow = False
        self._show_follow_btn()
        if self._follow_resume_id:
            try:
                self.after_cancel(self._follow_resume_id)
            except Exception:
                pass
        self._follow_resume_id = self.after(10000, self._resume_follow)

    def _resume_follow(self):
        self._follow_resume_id = None
        self._follow = True
        self._hide_follow_btn()
        if self._cur >= 0:
            self._scroll_to_current()

    def _jump_to_current(self):
        self._follow = True
        self._hide_follow_btn()
        if self._follow_resume_id:
            try:
                self.after_cancel(self._follow_resume_id)
            except Exception:
                pass
            self._follow_resume_id = None
        if self._cur >= 0:
            self._scroll_to_current()

    def _show_follow_btn(self):
        try:
            self.btn_follow.place(relx=1.0, rely=1.0, x=-6, y=-6, anchor="se")
        except tk.TclError:
            pass

    def _close_clicked(self):
        """✕ в шапке: отдаём закрытие главному окну и не зовём его второй раз
        при destroy (тк _on_close обнуляется)."""
        if self._on_close:
            cb, self._on_close = self._on_close, None
            try:
                cb()
            except Exception as e:
                log_error("Lyrics close", e)

    def _hide_follow_btn(self):
        try:
            self.btn_follow.place_forget()
        except tk.TclError:
            pass

    # ---------- клик по строке = перемотка ----------
    def _on_click(self, event):
        if self._kind != K_SYNCED or not self._seek_cb:
            return
        try:
            cx = self.canvas.canvasx(event.x)
            cy = self.canvas.canvasy(event.y)
            best_li, best_d = None, None
            for (_, cid, role) in self._chunks:
                if role != "dim":
                    continue
                tags = self.canvas.gettags(cid)
                if not tags or tags[0] != "line":
                    continue
                bbox = self.canvas.bbox(cid)
                if not bbox:
                    continue
                mx = (bbox[0] + bbox[2]) / 2.0
                my = (bbox[1] + bbox[3]) / 2.0
                d = (mx - cx) ** 2 + (my - cy) ** 2
                if best_d is None or d < best_d:
                    best_d, best_li = d, int(tags[1])
            if best_li is not None and 0 <= best_li < len(self._lines):
                self._seek_cb(float(self._lines[best_li][0]))
        except Exception as e:
            log_error("Lyrics click", e)

    # ---------- пересборка при ресайзе (дебаунс) ----------
    def _schedule_rebuild(self):
        if self._rebuild_id:
            try:
                self.after_cancel(self._rebuild_id)
            except Exception:
                pass
        self._rebuild_id = self.after(150, self._rebuild_now)

    def _rebuild_now(self):
        self._rebuild_id = None
        self._rebuild_content()

    # ---------- прочее ----------
    def _on_destroy(self, event=None):
        for aid in (self._follow_resume_id, self._anim_id, self._rebuild_id):
            if aid:
                try:
                    self.after_cancel(aid)
                except Exception:
                    pass
        if self._on_close and event is not None and event.widget is self:
            cb, self._on_close = self._on_close, None
            cb()
