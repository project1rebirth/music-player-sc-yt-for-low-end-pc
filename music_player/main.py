"""
LRed (LowRamed Music Player) v1.3.31 (8 Engines + Layout Modes: Classic / Compact / Mini)
SoundCloud + Bandcamp + YouTube + Deezer + iTunes + Audius + HearThis + ccMixter
v1.3.31: «режимы интерфейса» — три плотности одного UI, выбор кнопкой 🖼 или в ⚙:
Классический (960x820, всё на месте), Компактный (800x640, без био и ползунков
эквалайзера — для игры под музыку в углу экрана), Мини-плеер (480x560, карточка
= строка «Артист — Трек»). Выбор переживает перезапуск (config.ui.layout),
цвета не трогаются — за них отвечает система тем; порядок панелей карточки
восстанавливается канонический (forget->pack, pack() на уже упакованном виджете
переносит его в конец очереди упаковщика).
v1.3.30: проверка на баги — надёжное хранение: атомарная запись config.json/
history.json/плейлистов/текста песен (tmp + os.replace) + восстановление из
.bak (сбой питания больше не затирает настройки дефолтами); None-длительности
API (SoundCloud/Deezer/iTunes) не роняют поиск; негативный кэш обложек 404
работает (1 HEAD вместо запроса на каждом треке); Ctrl+T в поле ввода больше
не меняет тему; двойной клик по неподобранному пункту плейлиста играет найденное;
🔀-проход сбрасывается при смене очереди (id() -> ссылка на список).
v1.3.29: «удобные функции» — то, чего в ежедневном использовании не хватало:
🔀 перемешивание очереди (кнопка в панели управления, честный полный обход
списка без повторов до конца прохода, состояние переживает перезапуск);
⏱ таймер сна (15/30/45/60/90 мин, обратный отсчёт у кнопки, по истечении
воспроизведение останавливается); горячие клавиши окна (Space — пауза,
Ctrl+→/← — трек, Ctrl+↑/↓ — громкость, Delete — удалить из избранного/
плейлиста, Esc — панель текста, Ctrl+1..4 — вкладки, F5 — обновить поиск/ленту,
поля ввода не перехватываются); 📋 «Копировать: исполнитель — трек» во всех
контекстных меню (строка + ссылка в буфер — поделиться треком одним пунктом);
⏵ возобновление: при выходе запоминается последний трек и секунда, при
запуске карточка показывает «Продолжить: …», ▶ продолжает с сохранённого
места (галочка в ⚙, stream-радио ищется с нуля — там позиции нет).
v1.3.28: вкладка «♦ Плейлисты» — импорт плейлистов из сервисов и файлов:
по ссылке (YouTube/YouTube Music через yt-dlp, Spotify через публичную
embed-страницу, Deezer через публичный API — без ключей и логина), файлом
(M3U/M3U8, PLS, XSPF, CSV Exportify, TXT, JSON — экспорт VLC/foobar2000/
MediaMonkey и почти всех онлайн-конвертеров) и вставкой списка
«Исполнитель - Трек» (VK Музыка, Яндекс Музыка, Apple Music — то, что
экспортом не вытащить). Пункты автоматически подбираются в источниках
плеера (YouTube полными, дальше Deezer/Audius/HearThis) в фоновом потоке
с кнопкой «Стоп»; неподобранное видно честно. Двойной клик по неподобранному
подбирает и играет сразу. Локальные mp3 и радио-стримы из M3U/PLS играются
напрямую (source=local/stream). Экспорт обратно в M3U/TXT/JSON (ПКМ по
плейлисту); JSON-экспорт переносится между машинами с подобранными треками.
Хранение playlists.json (+бэкап) в APP_DIR, атомарная запись, дедуп по имени.
ИСПРАВЛЕНО ИЗБРАННОЕ: favorites.json/history.json жили рядом с кодом — в
переносимой сборке (PyInstaller) это каталог _internal/временная папка и
избранное терялось при перезапуске/обновлении; теперь пишутся в APP_DIR
(рядом с config.json) с автоматическим переносом старых данных. Битые
записи (без title/duration_str — старые версии JSON) больше не роняют
вкладку (нормализация при загрузке), бэкап создаётся и при первой записи,
дедуп по (id, source) сравнивает ключи как строки (id бывают int и str),
add() сохраняет artist_id и stream_url.
yt_worker: новая команда playlist (flat-извлечение плейлиста без скачивания).

v1.3.27: ренейм проекта — LRed (LowRamed Music Player).
v1.3.24: переносимая сборка Windows (MusicPlayer.exe, PyInstaller через GitHub
Actions) — скачал-распаковал-запустил: Python и pip не нужны; config/лог/кэш
живут рядом с exe, yt-dlp-воркер работает внутри того же exe (флаг --yt-worker),
ffmpeg — встроенный из imageio-ffmpeg.
v1.3.22: починен поиск YouTube (воркер запускается с PYTHONIOENCODING=utf-8 — на
русской Windows кириллический запрос декодировался в cp1251-абракадабру и YouTube
честно отвечал «0 треков»; + фолбэк поиска через страницу YouTube Music + разовое
предупреждение об устаревшем yt-dlp + кнопка «Обновить yt-dlp» в ⚙; печать
результатов воркера всегда ASCII — никогда больше 'charmap' codec can't encode);
профиль артиста: ПКМ/двойной клик по колонке «Артист» открывает окно с треками
автора (YouTube-канал / SC / Audius / HearThis / Deezer top / iTunes songs),
двойной клик в окне запускает трек и делает его очередью; лента рекомендаций
умнее: семенами стали и недавние прослушивания (history.json, кап 100), а всё
избранное и услышанное исключается из ленты — без повторов и случайностей.
v1.3.21: лента рекомендаций песен — вкладка «✨ Рекомендации»: персональные
пункты по избранным трекам (SC related / Audius / HearThis «похожее») +
глобальные тренды и андиграунд Audius (без ключей), столбец «Почему» с причиной
попадания в ленту, жанр/период переживают перезапуск; сборка в фоне,
дедуп и TTL-кэш в recommendations.py — перевкладка не жжёт сеть.
v1.3.20: источники ремиксов (HearThis.at — «SoundCloud для ремиксов», ccMixter —
сайт целиком про ремиксы на CC), мастер первого запуска в стиле установщика
Windows (тема -> язык -> остальное, только на самом первом старте) и переделка
кэша: единый CacheManager (audio+covers+lyrics, лимит из config, LRU, защита
играющего трека, EQ-варианты удаляются вместе с оригиналом), аудио-кэш по
умолчанию переживает перезапуск, кэш результатов поиска с TTL, раздел «Кэш» в ⚙.
Метаданные: карточка трека (обложка, альбом, год, жанры, био) + окно «О треке»
для любого трека из поиска/избранного (ПКМ).
Текст песни как в Spotify (🎤 / Ctrl+L): синхронизированные строки LRCLIB/.lrc,
подсветка по ходу песни, клик по строке = перемотка.
Low-end: yt-dlp живёт в отдельном процессе, ОЗУ-кэши с лимитами, низкий
приоритет процесса — 2-4 GB ОЗУ хватает и плееру, и игре одновременно.
"""
import os
import sys
import re
import json
import queue
import time
import random
import urllib.request
import threading
import subprocess   # кнопка «Обновить yt-dlp» в ⚙ (v1.3.22)
import gc  # размет мусора после тяжёлых пайплайнов (PIL/Tk циклы) — только после крупных событий
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from PIL import Image, ImageTk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from utils import (log_info, log_error, load_config, save_config, get_cache_size_mb,
                   sync_cache_limit_from_config, get_cache_manager)
from soundcloud_api import SoundCloudAPI
from bandcamp_api import BandcampAPI
from youtube_api import YouTubeAPI
from deezer_api import DeezerAPI
from itunes_api import iTunesAPI
from audius_api import AudiusAPI
from hearthis_api import HearThisAPI
from ccmixter_api import CcMixterAPI
from audio_player import AudioPlayer, CANCELLED
from metadata_api import MetadataFetcher
from favorites_manager import FavoritesManager
from history import HistoryManager
from playlist_manager import PlaylistManager
from playlist_import import (from_url as pl_from_url, from_file as pl_from_file,
                             from_text as pl_from_text, match_entry as pl_match_entry)
from artist_profile import ArtistProfiles, REASON_NO_ID
from recommendations import RecommendationsFeed, MAX_SEEDS
from lyrics import LyricsFetcher, LyricsPanel
from icons import load_font, build_icons, ui_family
# COLORS — ЖИВОЙ словарь текущей темы, единственный экземпляр лежит в themes.py
# (импорт объекта, а не копия: apply_theme() мутирует его, и все видят новую палитру).
from themes import (THEMES, THEME_ORDER, apply_theme, is_valid_theme, next_theme,
                    BRAND_COLORS, COLORS)

# Консоль Windows (cp1251/cp866) не умеет печатать é и прочие не-ASCII символы:
# любой print с названием трека падал с UnicodeEncodeError ('charmap' codec
# can't encode). errors="replace" — нечитаемые символы превращаются в «?»,
# вместо того чтобы ронять поток вывода (v1.3.22).
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(errors="replace")
    except Exception:
        pass

VERSION = "1.3.32"

# Список источников (v1.3.20): (display_name, source_key, badge_короткий).
# Один реестр вместо повторяющихся кортежей — новый источник дописывается
# в одном месте, всё остальное (комбобокс, бейджи, ярлыки списков) берётся отсюда.
SOURCES = (
    ("SoundCloud", "soundcloud", "SC"),
    ("Bandcamp", "bandcamp", "BC"),
    ("YouTube", "youtube", "YT"),
    ("Deezer", "deezer", "DZ"),
    ("iTunes", "itunes", "iT"),
    ("Audius", "audius", "AU"),
    ("HearThis", "hearthis", "HT"),   # ремиксы/бутлеги — «SoundCloud для ремиксов»
    ("ccMixter", "ccmixter", "CC"),    # целиком про ремиксы, Creative Commons
)
SOURCE_KEYS = tuple(k for _, k, _ in SOURCES)
SOURCE_LABELS = {k: lbl for _, k, lbl in SOURCES}
SOURCE_DISPLAY = {k: disp for disp, k, _ in SOURCES}   # key -> полное имя (v1.3.22)
# «local» и «stream» — локальные файлы и интернет-стримы из импортированных
# M3U/XSPF/PLS (v1.3.28): играются напрямую (play_file / play_url), в поиске
# не участвуют и в комбобокс не входят.
SOURCE_KEYS = SOURCE_KEYS + ("local", "stream")
SOURCE_LABELS["local"] = "📁"
SOURCE_LABELS["stream"] = "🌐"

# Лента рекомендаций (v1.3.22): сколько пунктов показываем; семена — из
# избранного И недавней истории прослушиваний (реальный капа — MAX_SEEDS
# в recommendations.py, сборка — в _feed_seeds_and_exclude).
FEED_LIMIT = 32

# Жанры ленты: значения Audius + русские подписи (в en-UI подпись = значение).
AUDIUS_GENRES = (
    ("Electronic", "Электронная"), ("Hip-Hop/Rap", "Хип-хоп"),
    ("Techno", "Техно"), ("House", "Хаус"), ("Deep House", "Дип-хаус"),
    ("Drum & Bass", "Драм-н-бейс"), ("Dubstep", "Дабстеп"), ("Trap", "Трэп"),
    ("Lo-Fi", "Лоу-фай"), ("Rock", "Рок"), ("Pop", "Поп"),
    ("Metal", "Метал"), ("Jazz", "Джаз"), ("Classical", "Классика"),
    ("Ambient", "Эмбиент"), ("R&B/Soul", "РнБ/Соул"), ("Reggae", "Регги"),
    ("Dance", "Танцевальная"), ("Indie", "Инди"), ("Synthwave", "Синтвейв"),
    ("Phonk", "Фонк"),
)

# TTL-кэш результатов поиска (v1.3.20): повторный поиск того же запроса
# мгновенный и без похода в сеть (rate-лимиты HearThis/центров не жгутся).
SEARCH_TTL_SEC = 300
SEARCH_CACHE_MAX = 32

# Максимум fallback-попыток по умолчанию (защита от бесконечного переключения).
# Настраивается в шестерёнке (⚙) и хранится в config.json -> queue.fallback_limit
MAX_FALLBACK_DEPTH = 6

# Активный набор иконок (emoji | plain). Обновляется через build_icons() из настроек.
FA = build_icons("emoji")

# Размеры обложек: карточка метаданных (внизу окна) и окно «О треке» (ПКМ по треку)
COVER_SIZE = 110
INFO_COVER_SIZE = 160

def src_badges():
    """Бейдж источника в карточке метаданных: имя -> (текст, фон, цвет текста).
    Цвета берутся из ТЕКУЩЕЙ палитры при каждом вызове — в v1.3.14 кортежи
    фиксировались при импорте и после смены темы бейдж оставался старого цвета."""
    return {
        "soundcloud": ("SoundCloud", COLORS["accent"], "#ffffff"),
        "bandcamp": ("Bandcamp", COLORS["accent_bc"], "#ffffff"),
        "youtube": ("YouTube", COLORS["accent_yt"], "#ffffff"),
        "deezer": ("Deezer", COLORS["accent_dz"], "#1a1a1a"),
        "itunes": ("iTunes", COLORS["accent_it"], "#ffffff"),
        "audius": ("Audius", COLORS["accent_au"], "#ffffff"),
        "hearthis": ("HearThis", COLORS["accent_hh"], "#ffffff"),
        "ccmixter": ("ccMixter", COLORS["accent_cc"], "#0d1f14"),
    }


# ============================================================
# УДОБНЫЕ ФУНКЦИИ (v1.3.29) — чистые помощники без Tk.
# Живут на уровне модуля, чтобы scripts/test_qol.py проверял их
# без запуска GUI: формат копирования, выбор в перемешивании,
# обратный отсчёт таймера сна, «перехватывать ли клавишу».
# ============================================================

# Классы Tk/ttk-виджетов, которым Space/Delete/стрелки нужны для своей работы
# (ввод текста, выбор значения). Глухой перехват ломал бы набор запроса в поиске
# и значения в комбобоксах/спинбоксах эквалайзера.
TEXT_INPUT_CLASSES = ("Entry", "Text", "Combobox", "Spinbox", "TCombobox", "TSpinbox")
# Кнопки тоже не перехватываем: у Tk-кнопки Space = нажатие (двойной запуск
# команды иначе). Treeview/Label/Scale — перехватываем, там клавиши свободны.
BUTTON_CLASSES = ("Button", "TButton")


def is_text_input(widget):
    """True, если фокус в поле ввода или на кнопке — Space/Delete/стрелки
    не должны обрабатываться плеером. Нет виджета/он уже разрушен — True
    (безопаснее не перехватывать)."""
    if widget is None:
        return True
    try:
        cls = widget.winfo_class()
    except Exception:
        return True
    return cls in TEXT_INPUT_CLASSES or cls in BUTTON_CLASSES


def is_typing(widget):
    """True, ТОЛЬКО если фокус в поле ввода текста (v1.3.30). В отличие от
    is_text_input: None (фокус на окне, а не виджете) и кнопки — не считаются
    вводом. Хоткеи Ctrl+T / Ctrl+L / Ctrl+1..4 / F5 не должны глушиться, когда
    пользователь просто ходит по кнопкам/окну — глушились лишь в наборе текста,
    чтобы Ctrl+T в Entry не менял тему и не переставлял символы одновременно."""
    if widget is None:
        return False
    try:
        cls = widget.winfo_class()
    except Exception:
        return False
    return cls in TEXT_INPUT_CLASSES


def track_share_text(track):
    """Строка «Артист — Трек [ссылка]» для копирования в буфер обмена.
    Части, которых нет, не выводятся (без лишних «— » и «[]»); не-словарь
    и пустота — пустая строка (копировать нечего). Ссылка — любая из
    известных ключей: url / permalink_url / origin_url (пункты плейлистов
    из импорта несут ссылку сервиса именно в origin_url)."""
    if not isinstance(track, dict):
        return ""
    artist = str(track.get("artist", "") or "").strip()
    title = str(track.get("title", "") or "").strip()
    name = f"{artist} — {title}" if artist and title else (title or artist)
    url = (str(track.get("url", "") or "").strip()
           or str(track.get("permalink_url", "") or "").strip()
           or str(track.get("origin_url", "") or "").strip())
    if not name:
        return url
    return f"{name} [{url}]" if url else name


def pick_shuffle(total, current_idx, played):
    """Случайный индекс очереди в режиме 🔀: из ещё не сыгранных, текущий
    исключён. Все треки уже сыграны (или очередь пуста) -> None — вызывающий
    код решает: новый проход по кругу или стоп. Полный обход без повторов —
    «случайность» в плеерах, которая повторяет трек два раза подряд, бесит."""
    if total <= 0:
        return None
    played = played or set()
    candidates = [i for i in range(total) if i != current_idx and i not in played]
    if not candidates:
        return None
    return random.choice(candidates)


def fmt_countdown(seconds):
    """Остаток таймера сна как «М:СС» для подписи у кнопки (2:05, 0:59);
    отрицательное значение (после тика на границе) = 0:00."""
    s = max(0, int(seconds))
    return f"{s // 60}:{s % 60:02d}"


# Варианты таймера сна (минуты) — и для диалога, и для проверки в тесте.
SLEEP_CHOICES = (15, 30, 45, 60, 90)

I18N = {
    "ru": {
        "search_tab": "\U0001F50D Поиск", "fav_tab": "\u2665 Избранное",
        "rec_tab": "\u2728 Рекомендации", "rec_refresh": "Обновить ленту",
        "rec_genre": "Жанр:", "rec_genre_all": "Все жанры", "rec_time": "Период:",
        "rec_time_week": "Неделя", "rec_time_month": "Месяц", "rec_time_all": "Всё время",
        "rec_col_reason": "ПОЧЕМУ В ЛЕНТЕ",
        "rec_loading": "Собираем ленту...",
        "rec_empty": "Лента пуста — нажмите \u21bb и попробуйте ещё раз",
        "rec_empty_net": "Лента пуста: источники трендов недоступны (проверьте сеть)",
        "rec_count": "В ленте: {}",
        "rec_ok": "Лента обновлена: {}",
        "rec_reason_trend": "Тренд Audius", "rec_reason_underground": "Андиграунд Audius",
        "rec_reason_similar": "Похоже на: {}",
        "tooltip_rec_refresh": "Обновить ленту рекомендаций",
        "search_placeholder": "Поиск...", "limit": "Лимит:", "meta": "Мета:",
        "meta_auto": "Авто", "meta_off": "Выкл",
        "col_num": "#", "col_artist": "ИСПОЛНИТЕЛЬ", "col_title": "ТРЕК",
        "col_dur": "⏱", "col_src": "📡", "col_fav": "♥",
        "nothing_playing": "Ничего не воспроизводится", "dash": "—",
        "ready": "Готов", "stopped": "Остановлено", "paused": "Пауза",
        "seek_fwd": "+10 сек", "seek_bwd": "-10 сек",
        "fav_play_all": "Воспроизвести всё", "fav_del_sel": "Удалить выбранное",
        "fav_clear": "Очистить список", "fav_count": "Всего: {}",
        "fav_empty": "Избранное пусто", "fav_added": "Добавлено: {}",
        "fav_removed": "Удалено: {}", "fav_already": "Уже в избранном: {}",
        "fav_cleared": "Избранное очищено",
        "confirm_clear": "Очистить весь список избранного?",
        "confirm_title": "Подтверждение",
        "searching": "Поиск {}: {} (limit={})...",
        "results": "{}: {} треков | ♥:{} | Кэш: {} MB",
        "error_search": "Ошибка поиска {}",
        "error_source": "Неизвестный источник: {}",
        "error_play": "Не удалось воспроизвести трек.\nФайл битый или заблокирован.",
        "error_download": "[{}] Ошибка: не удалось скачать",
        "error_link": "[{}] Ошибка: ссылка недоступна",
        "error_playback": "[{}] Ошибка воспроизведения",
        "age_restricted": "Трек 18+ — пропущен (можно разрешить в ⚙ настройках).",
        "age_title": "18+", "age_msg": "Этот трек требует авторизации 18+ на YouTube.",
        "yt18_fail": "18+ не обошли — добавьте cookies в ⚙ или выберите другой трек.",
        "queue_searching": "Подбираем рекомендацию...",
        "downloading": "[{}] Скачано: {:.1f} MB...",
        "downloading_of": "[{}] Скачано: {:.1f} / {:.1f} MB...",
        "genre": "Жанр: {}", "album": "Альбом: {}", "year": "Год: {}",
        "status_ok": "OK", "status_no": "НЕТ",
        "lang_ru": "Русский", "lang_en": "English",
        "tray_show": "Показать", "tray_exit": "Выход",
        "context_add": "Добавить в избранное",
        "context_remove": "Удалить из избранного",
        "context_play": "Воспроизвести",
        "context_artist": "Профиль артиста",
        "artist_win_title": "Артист: {}",
        "artist_loading": "Загружаем треки артиста...",
        "artist_tracks_count": "{} треков",
        "artist_empty": "У артиста нет треков (или источник не отдал список)",
        "artist_unsupported": "Источник {} не поддерживает профили артистов",
        "artist_no_id": "Для этого трека нет id артиста — откройте профиль из выдачи поиска",
        "artist_error": "Ошибка загрузки профиля артиста",
        "artist_fallback": "Источник трека недоступен — треки собраны по имени артиста с других источников",
        "artist_hint": "Подсказка: двойной клик по колонке «Артист» открывает профиль",
        "set_ytdlp_ver": "Версия yt-dlp: {}",
        "set_ytdlp_update": "Обновить yt-dlp (pip)",
        "set_ytdlp_updating": "Обновляем yt-dlp...",
        "set_ytdlp_done": "yt-dlp обновлён до {}",
        "set_ytdlp_fail": "Не удалось обновить yt-dlp ({}), сделайте это вручную: pip install -U yt-dlp",
        "set_ytdlp_old": " (устарел — поиск YouTube может не работать, обновите)",
        "tooltip_play_all": "Воспроизвести всё избранное",
        "tooltip_del": "Удалить выбранный трек",
        "tooltip_clear": "Очистить избранное",
        "fallback_next": "⤼ Следующий трек: {}",
        "fallback_rec": "⤼ Рекомендация: {}",
        "fallback_wrap": "⤼ Избранное с начала: {}",
        "fallback_limit": "[FALLBACK] Лимит попыток исчерпан",
        "queue_end_rec": "⤼ Очередь закончилась — рекомендация: {}",
        "loop_start": "⟲ Список по кругу — с начала",
        "repeat_one": "🔁 Повтор текущего трека",
        "repeat_again": "🔁 Повтор: {}",
        "repeat_on": "🔁 Повтор трека включён",
        "repeat_off": "Повтор трека выключен",
        "no_results": "Ничего не найдено: {}",
        "settings_title": "Настройки",
        "settings_queue": "Очередь и воспроизведение",
        "set_loop": "Зацикливать список по кругу",
        "set_rec": "Продолжать рекомендациями после конца списка",
        "set_fb": "Автопереход на следующий трек при ошибке (fallback)",
        "set_fb_limit": "Лимит fallback-попыток подряд:",
        "set_ui": "Интерфейс",
        "set_icons": "Эмодзи-иконки (выкл. — простые символы)",
        "set_save": "Сохранить",
        "set_cancel": "Отмена",
        "tooltip_settings": "Настройки плеера",
        "set_yt_header": "YouTube и 18+",
        "set_yt18": "Разрешить треки 18+ (обход возрастного ограничения)",
        "set_yt_cookies": "Cookies (chrome/firefox/edge или путь к cookies.txt):",
        "set_sc_header": "SoundCloud",
        "set_sc_cid": "client_id (если SoundCloud недоступен — вставьте свой, см. README):",
        "set_sc_cid_hint": "Оставьте пустым, чтобы использовать авто-поиск.",
        "info": "О треке",
        "info_title": "О треке",
        "info_loading": "Загружаем метаданные...",
        "info_no_meta": "Метаданные не найдены",
        "info_about": "Об исполнителе",
        "info_duration": "Длительность: {}",
        "info_close": "Закрыть",
        "theme_dark": "Тёмная", "theme_black": "Чёрная (OLED)", "theme_light": "Светлая",
        "theme_latte": "Латте", "theme_ocean": "Океан", "theme_sunset": "Синтвейв",
        "theme_forest": "Лес", "theme_gta6": "GTA VI", "theme_cyber": "Киберпанк",
        "theme_changed": "Тема: {}",
        "theme_picker_title": "Выбор темы",
        "theme_hint": "Клик — предпросмотр • Двойной клик — применить • Ctrl+T — следующая",
        "tooltip_theme": "Выбрать тему (Ctrl+T — следующая)",
        "set_theme": "Тема интерфейса:",
        # v1.3.32: вид интерфейса — три настоящие раскладки
        "tooltip_layout": "Вид интерфейса: Default / Spotify / Nuclear",
        "iface_default": "Default",
        "iface_spotify": "Spotify",
        "iface_nuclear": "Nuclear",
        "status_layout": "Интерфейс: {}",
        "set_layout": "Вид интерфейса:",
        "nav_home": "Главная",
        "nav_search": "Поиск",
        "nav_library": "Медиатека",
        "nav_playlists": "Плейлисты",
        "queue_title": "Очередь",
        "queue_empty": "Пусто — включите трек",
        "tooltip_lyrics": "Текст песни (Ctrl+L)",
        "lyrics_title": "Текст песни",
        "lyrics_shift_hint": "Синхронизация текста (±0.5 с)",
        "lyrics_loading": "Ищем текст...",
        "lyrics_state_synced": "LRCLIB • синхронизировано",
        "lyrics_state_plain": "LRCLIB • без таймингов",
        "lyrics_state_local": "Локальный .lrc • синхронизировано",
        "lyrics_state_local_plain": "Локальный файл • без таймингов",
        "lyrics_state_instrumental": "Инструментал — слов нет",
        "lyrics_state_none": "Текст не найден — положите .lrc рядом с файлом трека",
        "lyrics_state_error": "Сеть недоступна — текст не загрузился",
        "lyrics_no_track": "Включите трек — текст ищется по нему",
        "lyrics_follow": "↓ к текущей строке",
        "eq_off": "Выкл", "eq_bass": "Басы", "eq_vocal": "Вокал",
        "eq_rock": "Рок", "eq_electronic": "Электро", "eq_vshape": "V-форма",
        "eq_custom": "Свои",
        "eq_processing": "Эквалайзер: обработка...",
        "eq_applied": "Эквалайзер применён",
        "eq_error": "Ошибка эквалайзера",
        "set_cache_header": "Кэш",
        "set_cache_info": "Аудио: {} MB  •  Обложки: {} MB  •  Тексты: {} MB",
        "set_cache_limit": "Лимит кэша (МБ):",
        "set_cache_keep": "Хранить аудио-кэш между запусками (быстрый повтор треков)",
        "set_cache_clear": "Очистить кэш",
        "cache_cleared": "Кэш очищен: {} MB",
        "diag_title": "Диагностика сети",
        "diag_btn": "Диагностика сети",
        "diag_hint": ("Любой HTTP-ответ = источник жив (даже 403 — это ответ сервера).\n"
                      "«Недоступен» = сеть/блокировка провайдера или перехват HTTPS "
                      "(антивирус/прокси) — проверьте исключения для LRed."),
        "diag_ok": "жив ({} мс)",
        "diag_alive": "отвечает, но не выдаёт треки (HTTP {})",
        "diag_dead": "НЕДОСТУПЕН ({})",
        "diag_client": "client_id жив",
        "diag_noclient": "client_id не получен",
        "diag_run": "Проверяем…",
        "diag_done": "Диагностика: {} из {} источников живы (подробности в player.log)",
        "cache_confirm": "Очистить весь кэш (аудио, обложки, тексты)?",
        "search_cached": "{}: {} треков (из кэша, свежее {} сек назад)",
        "rec_hearthis": "fallback HearThis",
        # ===== ПЛЕЙЛИСТЫ (v1.3.28): импорт из сервисов/файлов/текста =====
        "pl_tab": "\u2666 Плейлисты",
        "pl_import": "Импорт…", "pl_play": "Играть всё",
        "pl_match": "Подобрать треки", "pl_stop": "Стоп",
        "pl_delete": "Удалить плейлист",
        "pl_count": "Плейлистов: {}",
        "pl_empty": "Плейлистов нет — нажмите «Импорт»",
        "pl_no_sel": "Плейлист не выбран",
        "pl_tracks": "Треков: {} | Подобрано: {}",
        "tooltip_pl_import": "Импорт плейлиста из ссылки/файла/текста",
        "tooltip_pl_play": "Воспроизвести плейлист (подобранные треки)",
        "tooltip_pl_match": "Найти треки в источниках плеера",
        "tooltip_pl_delete": "Удалить выбранный плейлист",
        "pl_dlg_title": "Импорт плейлиста",
        "pl_dlg_url_lbl": "Ссылка на плейлист (YouTube / Spotify / Deezer):",
        "pl_dlg_url_ph": "https://open.spotify.com/playlist/...",
        "pl_dlg_file_lbl": "Или файл плейлиста (M3U / PLS / XSPF / CSV / TXT / JSON):",
        "pl_dlg_file_btn": "Выбрать файл…",
        "pl_dlg_text_lbl": "Или вставьте список «Исполнитель - Трек» (VK / Яндекс / Apple Music):",
        "pl_dlg_text_ph": "Радио فعал - Облака\nSkillet - Monster",
        "pl_dlg_hint": ("По ссылке: YouTube / Spotify (публичные) / Deezer.\n"
                        "Файлы берите экспортом из других плееров и сервисов.\n"
                        "Для остального — скопируйте треки списком и вставьте текстом."),
        "pl_dlg_import": "Импорт",
        "pl_dlg_cancel": "Отмена",
        "pl_importing": "Импорт плейлиста…",
        "pl_import_ok": "Импортировано: «{}» — {} треков",
        "pl_import_fail": "Импорт не удался: {}",
        "pl_import_empty": "Импорт вернул пустой список",
        "pl_del_confirm": "Удалить плейлист «{}»?",
        "pl_match_start": "Подбор треков плейлиста…",
        "pl_match_progress": "Подбор: {}/{} | {}",
        "pl_match_done": "Подбор завершён: {} из {} треков найдено",
        "pl_match_stopped": "Подбор остановлен: {} из {}",
        "pl_play_ok": "Плейлист «{}»: {} треков ({} не подобраны)",
        "pl_no_matched": "В плейлисте нет подобранных треков — сначала «Подобрать треки»",
        "pl_ctx_play": "Воспроизвести",
        "pl_ctx_fav": "Добавить в избранное",
        "pl_ctx_remove": "Убрать из плейлиста",
        "pl_ctx_info": "О треке",
        "pl_ctx_export": "Экспорт…",
        "pl_export_m3u": "Плейлист M3U (*.m3u)",
        "pl_export_txt": "Список TXT (*.txt)",
        "pl_export_json": "Экспорт LRed JSON (*.json)",
        "pl_export_ok": "Экспортировано: {}",
        "pl_export_fail": "Экспорт не удался: {}",
        "pl_status_found": "найден ({})",
        "pl_status_none": "не найден",
        "pl_status_local": "локальный файл",
        "pl_added_fav": "Добавлено в избранное: {}",
        "pl_removed": "Убрано из плейлиста: {}",
        "pl_auto_match": "Подбираем «{}»…",
        "pl_auto_match_fail": "«{}» не найден в источниках",
        "pl_stream": "стрим",
        # v1.3.29: удобные функции
        "tooltip_shuffle": "Перемешивание очереди — случайный порядок без повторов до конца списка",
        "shuffle_on": "🔀 Перемешивание включено",
        "shuffle_off": "Перемешивание выключено",
        "tooltip_sleep": "Таймер сна — остановить воспроизведение через заданное время",
        "sleep_title": "Таймер сна",
        "sleep_hint": "Остановить воспроизведение через:",
        "sleep_off": "Выключить таймер",
        "sleep_min": "{} мин",
        "sleep_set": "⏱ Таймер сна: {} мин",
        "sleep_canceled": "Таймер сна выключен",
        "sleep_fired": "⏱ Таймер сна: воспроизведение остановлено",
        "context_copy": "Копировать: исполнитель — трек",
        "copied": "Скопировано: {}",
        "volume_set": "Громкость: {}%",
        "resume_card": "Продолжить: {}",
        "resume_status": "▶ — продолжить с сохранённого места ({})",
        "set_resume": "Возобновлять последний трек после запуска (▶ — с сохранённой позиции)",
        "hotkeys_hint": "Горячие клавиши: Space — пауза · Ctrl+→/← — трек · Ctrl+↑/↓ — громкость · F5 — обновить",
    },
    "en": {
        "search_tab": "\U0001F50D Search", "fav_tab": "\u2665 Favorites",
        "rec_tab": "\u2728 For You", "rec_refresh": "Refresh feed",
        "rec_genre": "Genre:", "rec_genre_all": "All genres", "rec_time": "Period:",
        "rec_time_week": "Week", "rec_time_month": "Month", "rec_time_all": "All time",
        "rec_col_reason": "WHY IN FEED",
        "rec_loading": "Building the feed...",
        "rec_empty": "Feed is empty — press \u21bb and try again",
        "rec_empty_net": "Feed is empty: trend sources unreachable (check your connection)",
        "rec_count": "{} in feed",
        "rec_ok": "Feed refreshed: {}",
        "rec_reason_trend": "Audius trending", "rec_reason_underground": "Audius underground",
        "rec_reason_similar": "Similar to: {}",
        "tooltip_rec_refresh": "Refresh recommendations feed",
        "search_placeholder": "Search...", "limit": "Limit:", "meta": "Meta:",
        "meta_auto": "Auto", "meta_off": "Off",
        "col_num": "#", "col_artist": "ARTIST", "col_title": "TRACK",
        "col_dur": "⏱", "col_src": "📡", "col_fav": "♥",
        "nothing_playing": "Nothing playing", "dash": "—",
        "ready": "Ready", "stopped": "Stopped", "paused": "Paused",
        "seek_fwd": "+10 sec", "seek_bwd": "-10 sec",
        "fav_play_all": "Play all", "fav_del_sel": "Remove selected",
        "fav_clear": "Clear list", "fav_count": "Total: {}",
        "fav_empty": "Favorites is empty", "fav_added": "Added: {}",
        "fav_removed": "Removed: {}", "fav_already": "Already in favorites: {}",
        "fav_cleared": "Favorites cleared",
        "confirm_clear": "Clear all favorites?",
        "confirm_title": "Confirm",
        "searching": "Searching {}: {} (limit={})...",
        "results": "{}: {} tracks | ♥:{} | Cache: {} MB",
        "error_search": "Search error {}",
        "error_source": "Unknown source: {}",
        "error_play": "Failed to play track.\nFile is corrupted or blocked.",
        "error_download": "[{}] Error: download failed",
        "error_link": "[{}] Error: link unavailable",
        "error_playback": "[{}] Playback error",
        "age_restricted": "18+ track skipped (can be allowed in ⚙ settings).",
        "age_title": "18+", "age_msg": "This track requires 18+ authorization on YouTube.",
        "yt18_fail": "18+ bypass failed — add cookies in ⚙ settings or pick another track.",
        "queue_searching": "Picking a recommendation...",
        "downloading": "[{}] Downloaded: {:.1f} MB...",
        "downloading_of": "[{}] Downloaded: {:.1f} / {:.1f} MB...",
        "genre": "Genre: {}", "album": "Album: {}", "year": "Year: {}",
        "status_ok": "OK", "status_no": "NO",
        "lang_ru": "Russian", "lang_en": "English",
        "tray_show": "Show", "tray_exit": "Exit",
        "context_add": "Add to favorites",
        "context_remove": "Remove from favorites",
        "context_play": "Play",
        "context_artist": "Artist profile",
        "artist_win_title": "Artist: {}",
        "artist_loading": "Loading artist tracks...",
        "artist_tracks_count": "{} tracks",
        "artist_empty": "The artist has no tracks (or the source returned nothing)",
        "artist_unsupported": "Source {} does not support artist profiles",
        "artist_no_id": "No artist id for this track — open the profile from search results",
        "artist_error": "Error loading artist profile",
        "artist_fallback": "Track source unreachable — tracks matched by artist name from other sources",
        "artist_hint": "Tip: double-click the Artist column to open the profile",
        "set_ytdlp_ver": "yt-dlp version: {}",
        "set_ytdlp_update": "Update yt-dlp (pip)",
        "set_ytdlp_updating": "Updating yt-dlp...",
        "set_ytdlp_done": "yt-dlp updated to {}",
        "set_ytdlp_fail": "Failed to update yt-dlp ({}); do it manually: pip install -U yt-dlp",
        "set_ytdlp_old": " (outdated — YouTube search may fail, please update)",
        "tooltip_play_all": "Play all favorites",
        "tooltip_del": "Remove selected track",
        "tooltip_clear": "Clear favorites",
        "fallback_next": "⤼ Next track: {}",
        "fallback_rec": "⤼ Recommended: {}",
        "fallback_wrap": "⤼ Favorites from start: {}",
        "fallback_limit": "[FALLBACK] Attempt limit reached",
        "queue_end_rec": "⤼ Queue ended — recommendation: {}",
        "loop_start": "⟲ Looping list from the start",
        "repeat_one": "Repeat current track",
        "repeat_again": "🔁 Repeating: {}",
        "repeat_on": "Track repeat ON",
        "repeat_off": "Track repeat OFF",
        "no_results": "Nothing found: {}",
        "settings_title": "Settings",
        "settings_queue": "Queue & playback",
        "set_loop": "Loop the list",
        "set_rec": "Continue with recommendations after the list ends",
        "set_fb": "Auto-skip to next track on error (fallback)",
        "set_fb_limit": "Fallback attempts in a row:",
        "set_ui": "Interface",
        "set_icons": "Emoji icons (off — plain symbols)",
        "set_save": "Save",
        "set_cancel": "Cancel",
        "tooltip_settings": "Player settings",
        "set_yt_header": "YouTube & 18+",
        "set_yt18": "Allow 18+ tracks (age-gate bypass)",
        "set_yt_cookies": "Cookies (chrome/firefox/edge or path to cookies.txt):",
        "set_sc_header": "SoundCloud",
        "set_sc_cid": "client_id (if SoundCloud is unavailable — paste yours, see README):",
        "set_sc_cid_hint": "Leave empty to use automatic discovery.",
        "info": "Track info",
        "info_title": "Track info",
        "info_loading": "Loading metadata...",
        "info_no_meta": "No metadata found",
        "info_about": "About the artist",
        "info_duration": "Duration: {}",
        "info_close": "Close",
        "theme_dark": "Dark", "theme_black": "Black (OLED)", "theme_light": "Light",
        "theme_latte": "Latte", "theme_ocean": "Ocean", "theme_sunset": "Synthwave",
        "theme_forest": "Forest", "theme_gta6": "GTA VI", "theme_cyber": "Cyberpunk",
        "theme_changed": "Theme: {}",
        "theme_picker_title": "Pick a theme",
        "theme_hint": "Click — preview • Double-click — apply • Ctrl+T — next",
        "tooltip_theme": "Pick a theme (Ctrl+T — next)",
        "set_theme": "Interface theme:",
        # v1.3.32: interface shells
        "tooltip_layout": "Interface: Default / Spotify / Nuclear",
        "iface_default": "Default",
        "iface_spotify": "Spotify",
        "iface_nuclear": "Nuclear",
        "status_layout": "Interface: {}",
        "set_layout": "Interface:",
        "nav_home": "Home",
        "nav_search": "Search",
        "nav_library": "Your Library",
        "nav_playlists": "Playlists",
        "queue_title": "Queue",
        "queue_empty": "Empty — play a track",
        "tooltip_lyrics": "Lyrics (Ctrl+L)",
        "lyrics_title": "Lyrics",
        "lyrics_shift_hint": "Lyrics sync (±0.5 s)",
        "lyrics_loading": "Searching lyrics...",
        "lyrics_state_synced": "LRCLIB • time-synced",
        "lyrics_state_plain": "LRCLIB • unsynced",
        "lyrics_state_local": "Local .lrc • time-synced",
        "lyrics_state_local_plain": "Local file • unsynced",
        "lyrics_state_instrumental": "Instrumental — no words",
        "lyrics_state_none": "No lyrics found — drop an .lrc next to the track file",
        "lyrics_state_error": "Network unavailable — lyrics not loaded",
        "lyrics_no_track": "Play a track first — lyrics are looked up by it",
        "lyrics_follow": "↓ to current line",
        "eq_off": "Off", "eq_bass": "Bass", "eq_vocal": "Vocal",
        "eq_rock": "Rock", "eq_electronic": "Electronic", "eq_vshape": "V-Shape",
        "eq_custom": "Custom",
        "eq_processing": "Equalizer: processing...",
        "eq_applied": "Equalizer applied",
        "eq_error": "Equalizer error",
        "set_cache_header": "Cache",
        "set_cache_info": "Audio: {} MB  •  Covers: {} MB  •  Lyrics: {} MB",
        "set_cache_limit": "Cache limit (MB):",
        "set_cache_keep": "Keep audio cache between launches (instant replays)",
        "set_cache_clear": "Clear cache",
        "cache_cleared": "Cache cleared: {} MB",
        "diag_title": "Network diagnostics",
        "diag_btn": "Network diagnostics",
        "diag_hint": ("Any HTTP response means the source is alive (even 403 is an answer).\n"
                      "'Unreachable' = ISP network/block or HTTPS interception "
                      "(antivirus/proxy) — check firewall exceptions for LRed."),
        "diag_ok": "alive ({} ms)",
        "diag_alive": "answers, but no tracks (HTTP {})",
        "diag_dead": "UNREACHABLE ({})",
        "diag_client": "client_id alive",
        "diag_noclient": "client_id missing",
        "diag_run": "Checking…",
        "diag_done": "Diagnostics: {} of {} sources alive (details in player.log)",
        "cache_confirm": "Clear the whole cache (audio, covers, lyrics)?",
        "search_cached": "{}: {} tracks (from cache, {} sec ago)",
        "rec_hearthis": "HearThis fallback",
        # ===== PLAYLISTS (v1.3.28): import from services / files / text =====
        "pl_tab": "\u2666 Playlists",
        "pl_import": "Import…", "pl_play": "Play all",
        "pl_match": "Match tracks", "pl_stop": "Stop",
        "pl_delete": "Delete playlist",
        "pl_count": "Playlists: {}",
        "pl_empty": "No playlists yet — press Import",
        "pl_no_sel": "No playlist selected",
        "pl_tracks": "Tracks: {} | Matched: {}",
        "tooltip_pl_import": "Import a playlist from a link / file / text",
        "tooltip_pl_play": "Play the playlist (matched tracks)",
        "tooltip_pl_match": "Find the tracks in player's sources",
        "tooltip_pl_delete": "Delete the selected playlist",
        "pl_dlg_title": "Import playlist",
        "pl_dlg_url_lbl": "Playlist link (YouTube / Spotify / Deezer):",
        "pl_dlg_url_ph": "https://open.spotify.com/playlist/...",
        "pl_dlg_file_lbl": "Or a playlist file (M3U / PLS / XSPF / CSV / TXT / JSON):",
        "pl_dlg_file_btn": "Choose file…",
        "pl_dlg_text_lbl": "Or paste an 'Artist - Track' list (VK / Yandex / Apple Music):",
        "pl_dlg_text_ph": "Artist One - Clouds\nSkillet - Monster",
        "pl_dlg_hint": ("Links: YouTube / Spotify (public) / Deezer.\n"
                        "Files: use playlists exported from other players/services.\n"
                        "Otherwise — copy the track list and paste it as text."),
        "pl_dlg_import": "Import",
        "pl_dlg_cancel": "Cancel",
        "pl_importing": "Importing playlist…",
        "pl_import_ok": "Imported: «{}» — {} tracks",
        "pl_import_fail": "Import failed: {}",
        "pl_import_empty": "Import returned an empty list",
        "pl_del_confirm": "Delete playlist «{}»?",
        "pl_match_start": "Matching playlist tracks…",
        "pl_match_progress": "Matching: {}/{} | {}",
        "pl_match_done": "Matching done: {} of {} tracks found",
        "pl_match_stopped": "Matching stopped: {} of {}",
        "pl_play_ok": "Playlist «{}»: {} tracks ({} unmatched)",
        "pl_no_matched": "No matched tracks in the playlist — use Match tracks first",
        "pl_ctx_play": "Play",
        "pl_ctx_fav": "Add to favorites",
        "pl_ctx_remove": "Remove from playlist",
        "pl_ctx_info": "Track info",
        "pl_ctx_export": "Export…",
        "pl_export_m3u": "M3U playlist (*.m3u)",
        "pl_export_txt": "TXT list (*.txt)",
        "pl_export_json": "LRed JSON export (*.json)",
        "pl_export_ok": "Exported: {}",
        "pl_export_fail": "Export failed: {}",
        "pl_status_found": "found ({})",
        "pl_status_none": "not found",
        "pl_status_local": "local file",
        "pl_added_fav": "Added to favorites: {}",
        "pl_removed": "Removed from playlist: {}",
        "pl_auto_match": "Matching «{}»…",
        "pl_auto_match_fail": "«{}» not found in sources",
        "pl_stream": "stream",
        # v1.3.29: quality-of-life
        "tooltip_shuffle": "Shuffle queue — random order, no repeats until the list is done",
        "shuffle_on": "🔀 Shuffle on",
        "shuffle_off": "Shuffle off",
        "tooltip_sleep": "Sleep timer — stop playback after a set time",
        "sleep_title": "Sleep timer",
        "sleep_hint": "Stop playback after:",
        "sleep_off": "Turn timer off",
        "sleep_min": "{} min",
        "sleep_set": "⏱ Sleep timer: {} min",
        "sleep_canceled": "Sleep timer off",
        "sleep_fired": "⏱ Sleep timer: playback stopped",
        "context_copy": "Copy: artist — track",
        "copied": "Copied: {}",
        "volume_set": "Volume: {}%",
        "resume_card": "Resume: {}",
        "resume_status": "▶ — continue from saved position ({})",
        "set_resume": "Resume last track on launch (▶ continues from saved position)",
        "hotkeys_hint": "Hotkeys: Space — play/pause · Ctrl+→/← — track · Ctrl+↑/↓ — volume · F5 — refresh",
    }
}

# ===== ВИД ИНТЕРФЕЙСА (v1.3.32) =====
# Три НАСТОЯЩИЕ раскладки на одних и тех же живых виджетах: оболочки (шеллы)
# перестраивают геометрию вокруг notebook / карточки / пульта, одни и те же
# деревья-поиск-избранное-лента-плейлисты не пересоздаются — состояние и
# логика полностью общие. Цвета не трогаются — за них отвечает система тем.
# default — текущий интерфейс: вкладки сверху, карточка и пульт внизу.
# spotify — как веб-плеер Spotify: слева сайдбар-навигация (вкладки спрятаны),
#           снизу узкий player-бар (карточка + пульт), EQ прячется.
# nuclear — как плеер Nuclear: слева узкая иконочная рейка, сверху баннер
#           «сейчас играет» с пультом, справа панель Очереди.
# Ключи — значения config.ui.layout; name_key — строки I18N для меню/⚙.
INTERFACES = {
    "default": {
        "name_key": "iface_default",
        "geometry": "960x820", "minsize": (820, 660), "tabs": True,
        "card_cover": True, "card_details": True, "card_bio": True, "eq": True,
    },
    "spotify": {
        "name_key": "iface_spotify",
        "geometry": "1100x760", "minsize": (900, 620), "tabs": False,
        "card_cover": True, "card_details": False, "card_bio": False, "eq": False,
    },
    "nuclear": {
        "name_key": "iface_nuclear",
        "geometry": "1180x780", "minsize": (980, 640), "tabs": False,
        "card_cover": True, "card_details": True, "card_bio": False, "eq": True,
    },
}

# Миграция старых значений config.ui.layout (v1.3.31 плотности) в виды:
# компактные плотности не имели собственной раскладки — уходят в Default.
_INTERFACE_ALIASES = {"classic": "default", "compact": "default", "mini": "default"}

# Пункты навигации сайдбара Spotify и рейки Nuclear: ключ вкладки, иконка FA,
# ключ I18N. Один источник для обоих видов.
_NAV_ITEMS = (
    ("rec", "home", "nav_home"),
    ("search", "search", "nav_search"),
    ("fav", "library", "nav_library"),
    ("pl", "playlist", "nav_playlists"),
)


class ClickableProgressbar(tk.Canvas):
    """Кликабельный прогресс-бар."""
    def __init__(self, parent, height=8, bg_color=None, fill_color=None, command=None, **kwargs):
        self._bg_color = bg_color or COLORS["progress_bg"]
        self._fill_color = fill_color or COLORS["accent"]
        self._command = command
        self._value = 0.0
        self._width = kwargs.pop("width", 200)
        super().__init__(parent, height=height, bg=self._bg_color,
                         highlightthickness=0, bd=0, **kwargs)
        self.bind("<Configure>", self._on_resize)
        self.bind("<Button-1>", self._on_click)
        self._draw()

    def _on_resize(self, event):
        self._width = event.width
        self._draw()

    def _draw(self):
        self.delete("all")
        w = self._width
        h = int(self["height"])
        self.create_rectangle(0, 0, w, h, fill=self._bg_color, outline="")
        fill_w = max(0, int(w * self._value))
        if fill_w > 0:
            self.create_rectangle(0, 0, fill_w, h, fill=self._fill_color, outline="")

    def _on_click(self, event):
        if self._width <= 0:
            return
        ratio = max(0.0, min(1.0, event.x / self._width))
        if self._command:
            self._command(ratio)

    def set_value(self, value):
        self._value = max(0.0, min(1.0, value))
        self._draw()

    def set_colors(self, bg_color, fill_color):
        """Перекраска при смене темы (фон дорожки + цвет заполнения)."""
        self._bg_color = bg_color
        self._fill_color = fill_color
        self._draw()


class LRed:
    def __init__(self, root):
        self.root = root
        self.root.title(f"LRed v{VERSION}")
        self.root.geometry("960x820")
        self.root.configure(bg=COLORS["bg"])
        self.root.minsize(820, 660)
        try:
            self.root.iconbitmap(default="")
        except:
            pass

        self.config = load_config()
        self.lang = self.config.get("lang", "ru")
        if self.lang not in I18N:
            self.lang = "ru"

        # Тема интерфейса: применяется ДО построения UI.
        # Читаем config -> ui.theme; если старый конфиг держал theme на верхнем
        # уровне (как было у части пользователей после обновления) — тоже принимаем.
        _cfg_theme = self.config.get("ui", {}).get("theme") or self.config.get("theme") or "dark"
        self.theme_key = _cfg_theme if is_valid_theme(_cfg_theme) else "dark"

        # Настройки очереди/fallback (шестерёнка ⚙ -> config.json -> queue)
        qcfg = self.config.get("queue", {})
        self.loop_enabled = bool(qcfg.get("loop", True))
        # 🔁 Повтор текущего трека — кнопка в панели управления (v1.3.23)
        self.repeat_one = bool(qcfg.get("repeat_one", False))
        self.recommend_on_end = bool(qcfg.get("recommend_on_end", True))
        self.fallback_enabled = bool(qcfg.get("fallback_enabled", True))
        try:
            self.fallback_limit = max(1, min(10, int(qcfg.get("fallback_limit", MAX_FALLBACK_DEPTH))))
        except Exception:
            self.fallback_limit = MAX_FALLBACK_DEPTH

        # Удобные функции (v1.3.29):
        # 🔀 перемешивание очереди — config.queue.shuffle, кнопка в панели;
        self.shuffle_mode = bool(qcfg.get("shuffle", False))
        self._shuffle_played = set()   # индексы, уже сыгранные в текущем проходе
        self._shuffle_list = None      # ссылка на список очереди — смена списка = новый проход
                                       # (v1.3.30-фикс: раньше был id(); ссылка держит объект живым,
                                       #  поэтому адрес не может переиспользоваться новым списком)
        # ⏱ таймер сна — только на сессию (после перезапуска таймер честно сброшен)
        self._sleep_job = None         # after-id финального останова
        self._sleep_tick = None        # after-id тика обратного отсчёта
        self._sleep_deadline = None    # time.monotonic() момента останова
        # ⏵ возобновление — config.playback (resume + last{track, position})
        pcfg = self.config.get("playback", {})
        self.resume_enabled = bool(pcfg.get("resume", True))
        self._resume_start_at = None   # секунда старта предзагруженного трека
        self._resume_pending = False   # карточка предзагружена, ждём ▶

        # Лента рекомендаций (v1.3.21): жанр/период переживают перезапуск
        fcfg = self.config.get("feed", {})
        self.feed_genre = str(fcfg.get("genre", "") or "")
        self.feed_time = fcfg.get("time", "week")
        if self.feed_time not in ("week", "month", "allTime"):
            self.feed_time = "week"

        # Набор иконок: emoji или plain (меняется в настройках)
        self.icon_mode = self.config.get("ui", {}).get("icon_mode", "emoji")
        if self.icon_mode not in ("emoji", "plain"):
            self.icon_mode = "emoji"
        FA.update(build_icons(self.icon_mode))
        emoji_font = self.icon_mode == "emoji"

        # Вид интерфейса (v1.3.32): default | spotify | nuclear — переживает
        # перезапуск через config.ui.layout; старые значения v1.3.31
        # (classic/compact/mini) мигрируют в default. Применится в конце
        # _build_ui, когда все панели уже созданы и упакованы.
        self.layout_key = self.config.get("ui", {}).get("layout") or "default"
        self.layout_key = _INTERFACE_ALIASES.get(self.layout_key, self.layout_key)
        if self.layout_key not in INTERFACES:
            self.layout_key = "default"
        self._layout_var = tk.StringVar(value=self.layout_key)

        apply_theme(self.theme_key)  # палитра готова до создания любых виджетов
        self.root.configure(bg=COLORS["bg"])  # окно в цвете СТАРТОВОЙ темы (не только dark)
        # Реестр тематических виджетов: (widget, {опция: роль-цвета}) — живая смена темы
        self._themed = []
        self._reg(self.root, bg="bg")  # фон самого окна тоже перекрашивается
        # Хуки контролов выбора тем (галерея/чипы настроек): их рамки/подписи
        # перекрашиваются при каждом предпросмотре; снимаются при закрытии окна
        self._theme_ui_hooks = []

        # YouTube 18+: разрешение обхода age-gate + cookies (⚙ -> config.json -> youtube)
        ycfg = self.config.get("youtube", {})
        self.yt18_enabled = bool(ycfg.get("allow_explicit", False))
        self.yt_cookies = str(ycfg.get("cookies", "") or "")
        # SoundCloud: ручной client_id из настроек (внутри SoundCloudAPI читает сам)
        self.sc_cid_manual = str(self.config.get("soundcloud", {}).get("client_id") or "")

        self.fa_font = load_font(self.root, size=14, emoji=emoji_font)
        self.fa_font_big = load_font(self.root, size=18, emoji=emoji_font)
        self.fa_font_small = load_font(self.root, size=11, emoji=emoji_font)

        self.sc_api = SoundCloudAPI()
        self.bc_api = BandcampAPI()
        self.yt_api = YouTubeAPI()
        self.dz_api = DeezerAPI()
        self.it_api = iTunesAPI()
        self.au_api = AudiusAPI()
        self.hh_api = HearThisAPI()   # ремиксы/бутлеги (v1.3.20)
        self.ccm_api = CcMixterAPI()  # ремиксы на Creative Commons (v1.3.20)
        self.player = AudioPlayer()
        self.meta_fetcher = MetadataFetcher()
        self.fav_mgr = FavoritesManager()
        # История прослушиваний (v1.3.22): семена ленты + исключение услышанного
        self.hist_mgr = HistoryManager()
        # Плейлисты (v1.3.28): импорт из сервисов/файлов/текста + подбор треков
        self.pl_mgr = PlaylistManager()
        self._pl_selected_id = None    # id выбранного плейлиста на вкладке
        self._pl_entries = []          # пункты выбранного плейлиста (для тултипов/подсветки)
        self._pl_matching = False      # идёт ли подбор в фоне
        self._pl_match_cancel = False  # кнопка «Стоп»
        self._pl_match_seq = 0         # поколение подбора (импорт нового — отмена старого)
        self._pl_auto_seq = 0          # поколение автоподбора одного трека (двойной клик)
        # Профиль артиста (v1.3.22): единый диспетчер треков автора по artist_id
        self.artist_profiles = ArtistProfiles(
            yt_api=self.yt_api, sc_api=self.sc_api, au_api=self.au_api,
            hh_api=self.hh_api, dz_api=self.dz_api, it_api=self.it_api,
            cc_api=self.ccm_api,   # v1.3.25: фолбэк-поиск по имени артиста
        )
        # Лента рекомендаций (v1.3.21): сборщик с TTL-кэшом, API инъецируются
        self.rec_feed = RecommendationsFeed(au_api=self.au_api, sc_api=self.sc_api, hh_api=self.hh_api)
        # Лимит дискового кэша из config.cache_limit_mb (v1.3.20: реально
        # работает — CacheManager подрезает audio+covers+lyrics по нему)
        self.cache_limit_mb = sync_cache_limit_from_config(self.config)
        # Аудио-кэш переживает перезапуск (v1.3.20, настройка в ⚙)
        self.keep_audio_on_exit = bool(self.config.get("cache", {}).get("keep_audio_on_exit", True))

        self.current_results = []
        self.current_track_idx = -1
        self.cover_photo = None
        self._update_job = None
        self._search_after_id = None
        self.tray_icon = None
        self._fav_results = []
        self.playlist_context = "search"  # "search" | "favorites"
        # Лента рекомендаций (v1.3.21): пункты/поколение/флаги ленивой загрузки
        self._feed_results = []
        self._feed_loaded = False
        self._feed_seq = 0
        self._feed_refreshing = False
        # Потокобезопасная очередь вызовов UI (worker-потоки не трогают Tk напрямую)
        self._ui_queue = queue.Queue()
        # Очередь: поколение запуска (мгновенная отмена устаревших загрузок) и
        # ключи битых треков в текущей цепочке fallback
        self._play_seq = 0
        self._failed_keys = set()
        # Живая смена EQ: поколение обработки + флаг «слайдеры двигает пресет»
        # (tk.Scale шлёт command при программном var.set — без флага пресет
        # мгновенно превращался бы в «Свои»)
        self._eq_seq = 0
        self._eq_preset_guard = False
        # Сдвиг текста песни (калибровка ± из шапки панели), мс — глобальный,
        # как в Spotify: у некоторых треков/источников метки системно врут
        self._lyrics_shift_ms = int(self.config.get("lyrics_shift_ms", 0) or 0)
        self._last_placeholder = self.t("search_placeholder")
        # Зеркало выбора мета-источника (чтобы worker-потоки не читали Tk-переменные)
        self._meta_source_key = self.config.get("metadata", {}).get("source", "auto")
        # Тултип: одно окно на все виджеты
        self._tooltip_win = None
        self._tooltip_after = None
        self._vol_save_id = None
        # TTL-кэш результатов поиска (v1.3.20): {(src,q,limit): (ts, results)}.
        # Повторный поиск того же — мгновенно и без сети; LRU-капа SEARCH_CACHE_MAX.
        self._search_cache = {}
        # Реестр виджетов открытого окна настроек (для живого предпросмотра темы)
        self._dialog_themed = []
        self._cover_is_real = False
        self._badge_state = ("", True)

        # Текст песни (v1.3.18): панель 🎤 / Ctrl+L, ленивая загрузка —
        # сеть ходит только когда панель открыта (low-end friendly)
        self._lyrics_open = bool(self.config.get("ui", {}).get("lyrics_open", False))
        self.lyrics_panel = None
        self._lyrics_state = None      # {"key": track_key, "result": {...}}
        self._lyrics_seq = 0           # поколение фетча — отмена при смене трека
        self._lyrics_fetcher = LyricsFetcher()
        # Окно профиля артиста (v1.3.22): {window, tree, tracks, seq} | None
        self._artist_win = None

        # Шрифт интерфейса: Segoe UI на Windows, честный фолбэк с кириллицей на прочих ОС
        self.ui_family = ui_family(self.root)
        self._init_tray()
        self._init_hotkeys()
        self._setup_styles()
        self._build_ui()
        self._restore_eq_config()  # EQ переживает перезапуск (v1.3.19)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self._pump_ui_queue()
        self._schedule_ui_update()
        # Горячие клавиши окна: Ctrl+T — следующая тема, Ctrl+F — фокус в поиск,
        # Ctrl+L — текст песни; v1.3.29 — полный набор удобных клавиш:
        # Space (пауза), Ctrl+→/← (трек), Ctrl+↑/↓ (громкость), Delete (удалить
        # из избранного/плейлиста), Esc (панель текста), Ctrl+1..4 (вкладки),
        # F5 (обновить поиск/ленту). Поля ввода и кнопки не перехватываются.
        self.root.bind("<Control-t>", self._hotkey_next_theme)
        self.root.bind("<Control-f>", self._hotkey_focus_search)
        self.root.bind("<Control-T>", self._hotkey_next_theme)
        self.root.bind("<Control-l>", self._hotkey_toggle_lyrics)
        self.root.bind("<Control-L>", self._hotkey_toggle_lyrics)
        self.root.bind("<space>", self._hotkey_space)
        self.root.bind("<Control-Right>", self._hotkey_next_track)
        self.root.bind("<Control-Left>", self._hotkey_prev_track)
        self.root.bind("<Control-Up>", lambda e: self._hotkey_volume(+0.05))
        self.root.bind("<Control-Down>", lambda e: self._hotkey_volume(-0.05))
        self.root.bind("<Delete>", self._hotkey_delete)
        self.root.bind("<Escape>", self._hotkey_escape)
        self.root.bind("<F5>", self._hotkey_refresh)
        for _n in range(1, 5):
            self.root.bind(f"<Control-Key-{_n}>", lambda e, n=_n: self._hotkey_tab(n))

        self.player.on_track_end = self._on_track_end

        # ⏵ Возобновление (v1.3.29): если в прошлом запуске что-то играло —
        # карточка сразу показывает «Продолжить: …», ▶/Space стартует с
        # сохранённой секунды (само воспроизведение НЕ включается).
        self._preload_resume()

        # Статус-строка «источники: OK/НЕТ»: у всех источников, кроме
        # SoundCloud, нет этапа авторизации — все считаются OK при старте.
        sc_ok = self.t("status_ok") if self.sc_api.client_id else self.t("status_no")
        src_status = f"SC:{sc_ok} BC:OK YT:OK DZ:OK iT:OK AU:OK HT:OK CC:OK"
        log_info(f"[INFO] Launch v{VERSION} | Lang:{self.lang} | Setup:{'done' if self.config.get('setup_done') else 'skip'}")
        log_info(f"[INFO] {src_status} | Meta:ON | Fav:{len(self.fav_mgr.get_all())}"
                 + (f" | Resume:{self._resume_start_at or 0}s" if self._resume_pending else ""))
        base_status = (
            f"{src_status} | Meta:ON | ♥:{len(self.fav_mgr.get_all())} | "
            f"♫:{len(self.pl_mgr.get_all())} | ✨:{len(self._feed_results)} | "
            f"Cache:{get_cache_size_mb()}MB"
        )
        if self._resume_pending:
            # Подсказка о возобновлении важнее сводки — пользователь сразу
            # видит, что ▶ продолжит с сохранённого места (v1.3.29)
            self._ui_set_status(self._resume_hint_text())
        else:
            self._ui_set_status(base_status)

    def t(self, key, *args):
        s = I18N.get(self.lang, I18N["ru"]).get(key, key)
        if args:
            return s.format(*args)
        return s

    def _ui(self, func):
        """Выполняет функцию в главном потоке GUI (thread-safe через очередь).
        Вызовы Tk/Tkinter из worker-потоков на некоторых сборках Tcl зависают или
        падают — поэтому всё идёт через очередь, которую разгребает главный поток."""
        self._ui_queue.put(func)

    def _pump_ui_queue(self):
        """Разгребает очередь UI-задач в главном потоке.
        Адаптивный интервал: после полезной работы проверяем через 50 мс,
        при пустой очереди — через 150 мс. В простое CPU почти не тратится,
        но задержка любого события не превышает 150 мс."""
        did_work = False
        try:
            while True:
                func = self._ui_queue.get_nowait()
                did_work = True
                try:
                    func()
                except Exception as e:
                    log_error("UI queue task", e)
        except queue.Empty:
            pass
        try:
            self.root.after(50 if did_work else 150, self._pump_ui_queue)
        except Exception:
            pass  # окно уже уничтожено

    def _ui_set_status(self, text):
        self._ui(lambda: self.status_label.configure(text=text))

    def _ui_show_error(self, title, msg):
        self._ui(lambda: messagebox.showerror(title, msg))

    def _ui_show_warning(self, title, msg):
        self._ui(lambda: messagebox.showwarning(title, msg))

    def _setup_styles(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(".", background=COLORS["bg_secondary"], foreground=COLORS["fg"],
                       fieldbackground=COLORS["bg_tertiary"], bordercolor=COLORS["border"])
        style.configure("Custom.Treeview", background=COLORS["bg_secondary"], foreground=COLORS["fg"],
                       fieldbackground=COLORS["bg_secondary"], rowheight=34, borderwidth=0)
        style.configure("Custom.Treeview.Heading", background=COLORS["bg_tertiary"], foreground=COLORS["fg"],
                       font=(self.ui_family, 9, "bold"), borderwidth=0)
        style.map("Custom.Treeview", background=[("selected", COLORS["selection"])],
                  foreground=[("selected", COLORS["selection_fg"])])
        style.configure("Custom.Vertical.TScrollbar", background=COLORS["bg_tertiary"],
                       troughcolor=COLORS["bg_secondary"], borderwidth=0, arrowsize=12)
        style.configure("Custom.TCombobox", fieldbackground=COLORS["bg_tertiary"],
                       background=COLORS["bg_tertiary"], foreground=COLORS["fg"], arrowcolor=COLORS["fg"])
        style.map("Custom.TCombobox", fieldbackground=[("readonly", COLORS["bg_tertiary"])],
                  selectbackground=[("readonly", COLORS["selection"])])
        style.configure("Custom.TNotebook", background=COLORS["bg"], tabmargins=[2, 5, 2, 0])
        style.configure("Custom.TNotebook.Tab", background=COLORS["bg_tertiary"], foreground=COLORS["fg"],
                        font=(self.ui_family, 10), padding=[12, 5])
        style.map("Custom.TNotebook.Tab", background=[("selected", COLORS["accent"])],
                  foreground=[("selected", COLORS["accent_fg"])], expand=[("selected", [1, 1, 1, 0])])

    # ============================================================
    # ТЕМЫ ИНТЕРФЕЙСА — живое переключение без рестарта (config -> ui.theme)
    # Палитры лежат в themes.py; COLORS мутируется, виджеты перенастраиваются
    # по реестру ролей. Ноль картинок, ноль таймеров — на low-end бесплатно.
    # ============================================================
    def _reg(self, widget, **spec):
        """Регистрирует виджет: spec = {опция Tk: роль палитры}.
        При смене темы перенастраивается; закрытые диалоги выкидываются из реестра."""
        widget._theme_spec = spec
        self._themed.append((widget, spec))
        return widget

    def _apply_theme_pass(self, registry):
        """Перенастраивает живые виджеты реестра под текущую палитру."""
        alive = []
        for w, spec in registry:
            try:
                if not w.winfo_exists():
                    continue
                w.configure(**{k: COLORS[role] for k, role in spec.items()})
                alive.append((w, spec))
            except tk.TclError:
                continue  # виджет уничтожен или опция не применима
            except Exception as e:
                log_error("Theme pass", e)
        return alive

    def _theme_name(self, key):
        return self.t(f"theme_{key}")

    def _set_theme(self, key, save=True):
        """Переключает тему на лету. save=False — предпросмотр из окна настроек."""
        if not is_valid_theme(key):
            return False
        self.theme_key = key
        apply_theme(key)
        self._setup_styles()
        self._themed = self._apply_theme_pass(self._themed)
        if self._dialog_themed:
            self._dialog_themed = self._apply_theme_pass(self._dialog_themed)
        # Особые виджеты вне реестра
        self.progress_bar.set_colors(COLORS["progress_bg"], COLORS["progress_fill"])
        for tree in (self.tree, self.fav_tree, self.rec_tree):
            tree.tag_configure("playing", foreground=COLORS["accent"])
            tree.tag_configure("even", background=COLORS["zebra"])
            tree.tag_configure("odd", background=COLORS["bg_secondary"])
        self._update_lang_buttons()
        self._set_source_badge(*self._badge_state)
        self._on_source_change()  # бренд-цвет рамки поля поиска не зависит от темы
        if not self._cover_is_real:
            self._set_default_cover()  # заглушка обложки перекрашивается
        if self._lyrics_open and self.lyrics_panel is not None:
            try:
                self.lyrics_panel.refresh_theme()
            except tk.TclError:
                pass
        if self.search_var.get() == self._last_placeholder:
            self.search_entry.configure(fg=COLORS["fg_secondary"])
        if save:
            self.config.setdefault("ui", {})["theme"] = key
            save_config(self.config)
            log_info(f"Theme: {key}")
            self._ui_set_status(self.t("theme_changed", self._theme_name(key)))
        # Рамки/подписи открытых контролов выбора тем (галерея, чипы настроек)
        for hook in list(self._theme_ui_hooks):
            try:
                hook()
            except tk.TclError:
                pass
        return True

    def _cycle_theme(self):
        """Следующая тема по кругу — кнопка 🎨 в шапке и Ctrl+T."""
        nxt = next_theme(self.theme_key)
        self._set_theme(nxt, save=True)

    def _hotkey_next_theme(self, event=None):
        # v1.3.30-фикс: guard от полей ввода — Ctrl+T в Entry переставлял
        # два символа (класс-биндинг) и затем менял тему. Фокус на окне/кнопке
        # тему менять не мешает — guard только для набора текста.
        if is_typing(self.root.focus_get()):
            return None
        self._cycle_theme()
        return "break"

    def _hotkey_focus_search(self, event=None):
        self.search_entry.focus_set()
        return "break"

    # ============================================================
    # ГАЛЕРЕЯ ТЕМ — визуальный выбор вместо слепого перебора.
    # Каждая карточка рисуется ЦВЕТАМИ СВОЕЙ темы (мини-макет: заголовок,
    # бейджи источников, прогресс-бар), поэтому карточки не перекрашиваются
    # при предпросмотре — меняется только рамка выбранной. Клик — живой
    # предпросмотр, двойной клик — применить. Ноль картинок — low-end ок.
    # ============================================================
    @staticmethod
    def _bind_tree(widget, seq, handler):
        """Вешает обработчик на виджет и всех потомков (иначе дети съедают клик)."""
        try:
            widget.bind(seq, handler)
        except tk.TclError:
            return
        for ch in widget.winfo_children():
            LRed._bind_tree(ch, seq, handler)

    def _theme_preview(self, key):
        """Живой предпросмотр из галереи/чипов: применяется на лету, конфиг не трогает."""
        if self._set_theme(key, save=False):
            self._ui_set_status(self.t("theme_changed", self._theme_name(key)))

    def _open_theme_picker(self):
        # окно уже открыто — просто поднимаем поверх, а не плодим копии
        win = getattr(self, "_theme_win", None)
        if win is not None:
            try:
                if win.winfo_exists():
                    win.deiconify()
                    win.lift()
                    win.focus_force()
                    return
            except tk.TclError:
                self._theme_win = None

        self._dialog_themed = []
        dlg = lambda w, **spec: self._dialog_themed.append((w, spec)) or w
        win = tk.Toplevel(self.root)
        self._theme_win = win
        win.title(self.t("theme_picker_title"))
        win.configure(bg=COLORS["bg"])
        win.transient(self.root)
        win.resizable(False, False)
        theme_before = self.theme_key
        self._picker_done = False

        dlg(tk.Label(win, text=self.t("theme_picker_title"), bg=COLORS["bg"], fg=COLORS["accent"],
                     font=(self.ui_family, 11, "bold"), anchor="w"),
            bg="bg", fg="accent").pack(fill="x", padx=16, pady=(12, 2))

        grid = dlg(tk.Frame(win, bg=COLORS["bg"]), bg="bg")
        grid.pack(padx=12, pady=(2, 4))
        cards = {}
        for i, key in enumerate(THEME_ORDER):
            pal = THEMES[key]
            r, c = divmod(i, 3)
            cell = tk.Frame(grid, bg=COLORS["bg"])
            cell.grid(row=r, column=c, padx=6, pady=6)
            card = tk.Frame(cell, bg=pal["bg"], width=156, height=96, cursor="hand2",
                            highlightthickness=2, highlightbackground=pal["border"],
                            highlightcolor=pal["border"])
            card.pack()
            card.pack_propagate(False)
            top = tk.Frame(card, bg=pal["bg"])
            top.pack(fill="x", padx=8, pady=(7, 0))
            tk.Label(top, text="Aa ♪", bg=pal["bg"], fg=pal["fg"],
                     font=(self.ui_family, 11, "bold")).pack(side=tk.LEFT)
            badges = tk.Frame(top, bg=pal["bg"])
            badges.pack(side=tk.RIGHT)
            for color in (pal["accent_dz"], pal["accent_bc"], pal["accent_it"]):
                tk.Frame(badges, bg=color, width=14, height=8).pack(side=tk.LEFT, padx=(3, 0))
            pb = tk.Frame(card, bg=pal["progress_bg"], height=6)
            pb.pack(fill="x", padx=8, pady=(6, 0))
            pb.pack_propagate(False)
            tk.Frame(pb, bg=pal["progress_fill"], width=90, height=6).pack(side=tk.LEFT)
            tk.Label(card, text=self._theme_name(key), bg=pal["bg"], fg=pal["fg_secondary"],
                     font=(self.ui_family, 8)).pack(side=tk.BOTTOM, anchor="w", padx=8, pady=(0, 5))
            cards[key] = card

        def _on_card(key, dbl=False):
            def handler(_e):
                if dbl:
                    if self.theme_key != key:
                        self._theme_preview(key)
                    _apply_close()
                else:
                    self._theme_preview(key)
                return "break"
            return handler

        for key, card in cards.items():
            LRed._bind_tree(card, "<Button-1>", _on_card(key))
            LRed._bind_tree(card, "<Double-Button-1>", _on_card(key, dbl=True))

        def _rings():
            for k, card in cards.items():
                ring = COLORS["fg"] if k == self.theme_key else THEMES[k]["border"]
                card.configure(highlightbackground=ring, highlightcolor=ring)
        self._theme_ui_hooks.append(_rings)
        _rings()

        def _apply_close():
            self._picker_done = True
            if self.theme_key != theme_before:
                self._set_theme(self.theme_key, save=True)
            win.destroy()

        def _cancel_close():
            self._picker_done = True
            if self.theme_key != theme_before:
                self._set_theme(theme_before, save=False)
            win.destroy()

        self._picker_apply = _apply_close      # двойной клик / кнопка «Сохранить»
        self._picker_cancel = _cancel_close    # Esc / крестик / «Отмена»

        def _destroyed(e=None):
            if e is not None and e.widget is not win:
                return
            if _rings in self._theme_ui_hooks:
                self._theme_ui_hooks.remove(_rings)
            self._dialog_themed = []
            self._theme_win = None
            if not self._picker_done and self.theme_key != theme_before:
                self._set_theme(theme_before, save=False)

        win.bind("<Destroy>", _destroyed)
        win.protocol("WM_DELETE_WINDOW", _cancel_close)
        win.bind("<Escape>", lambda _e: _cancel_close())

        dlg(tk.Label(win, text=self.t("theme_hint"), bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                     font=(self.ui_family, 8), anchor="w"),
            bg="bg", fg="fg_secondary").pack(fill="x", padx=16)
        btns = dlg(tk.Frame(win, bg=COLORS["bg"]), bg="bg")
        btns.pack(fill="x", padx=16, pady=(8, 12))
        dlg(tk.Button(btns, text=self.t("set_save"), command=_apply_close,
                      bg=COLORS["accent"], fg=COLORS["accent_fg"], relief=tk.FLAT, cursor="hand2",
                      font=(self.ui_family, 9, "bold"), padx=14, pady=4),
            bg="accent", fg="accent_fg").pack(side=tk.RIGHT)
        dlg(tk.Button(btns, text=self.t("set_cancel"), command=_cancel_close,
                      bg=COLORS["btn_bg"], fg=COLORS["fg"], relief=tk.FLAT, cursor="hand2",
                      font=(self.ui_family, 9), padx=14, pady=4),
            bg="btn_bg", fg="fg").pack(side=tk.RIGHT, padx=(0, 8))

        # Центрируем галерею над главным окном
        win.update_idletasks()
        try:
            w, h = win.winfo_reqwidth(), win.winfo_reqheight()
            x = self.root.winfo_x() + max(0, (self.root.winfo_width() - w) // 2)
            y = self.root.winfo_y() + max(0, (self.root.winfo_height() - h) // 3)
            win.geometry(f"+{x}+{y}")
        except Exception:
            pass

    def _build_ui(self):
        lang_bar = self._reg(tk.Frame(self.root, bg=COLORS["bg"], padx=12, pady=4), bg="bg")
        lang_bar.pack(fill=tk.X)

        self.settings_btn = self._make_fa_btn(lang_bar, FA["settings"], self._open_settings,
                                              font=self.fa_font_small, padx=6)
        self.settings_btn.pack(side=tk.LEFT)
        self._add_tooltip(self.settings_btn, "tooltip_settings")

        # Быстрая смена темы — 🎨 открывает галерею карточек с предпросмотром (Ctrl+T — по кругу)
        self.theme_btn = self._make_fa_btn(lang_bar, FA["theme"], self._open_theme_picker,
                                           font=self.fa_font_small, padx=6)
        self.theme_btn.pack(side=tk.LEFT, padx=(6, 0))
        self._add_tooltip(self.theme_btn, "tooltip_theme")

        # Текст песни — 🎤 открывает панель с синхронизированными строками (Ctrl+L)
        self.lyrics_btn = self._make_fa_btn(lang_bar, FA["lyrics"], self._toggle_lyrics,
                                            font=self.fa_font_small, padx=6)
        self.lyrics_btn.pack(side=tk.LEFT, padx=(6, 0))
        self._add_tooltip(self.lyrics_btn, "tooltip_lyrics")

        # Режим интерфейса — 🖼 меню выбора (классический/компактный/мини-плеер, v1.3.31)
        self.layout_btn = self._make_fa_btn(lang_bar, FA["layout"], self._open_layout_menu,
                                            font=self.fa_font_small, padx=6)
        self.layout_btn.pack(side=tk.LEFT, padx=(6, 0))
        self._add_tooltip(self.layout_btn, "tooltip_layout")

        self.lang_ru_btn = tk.Button(lang_bar, text=FA["flag_ru"], bg=COLORS["bg_tertiary"],
                                     fg=COLORS["fg"], relief=tk.FLAT, font=(self.ui_family, 14),
                                     cursor="hand2", width=3, command=lambda: self._set_lang("ru"))
        self.lang_ru_btn.pack(side=tk.RIGHT, padx=(4, 0))
        self.lang_ru_btn.bind("<Enter>", lambda e: self.lang_ru_btn.configure(bg=COLORS["hover"]))
        self.lang_ru_btn.bind("<Leave>", lambda e: self._update_lang_buttons())

        self.lang_en_btn = tk.Button(lang_bar, text=FA["flag_us"], bg=COLORS["bg_tertiary"],
                                     fg=COLORS["fg"], relief=tk.FLAT, font=(self.ui_family, 14),
                                     cursor="hand2", width=3, command=lambda: self._set_lang("en"))
        self.lang_en_btn.pack(side=tk.RIGHT, padx=(0, 4))
        self.lang_en_btn.bind("<Enter>", lambda e: self.lang_en_btn.configure(bg=COLORS["hover"]))
        self.lang_en_btn.bind("<Leave>", lambda e: self._update_lang_buttons())

        self._update_lang_buttons()

        self.notebook = ttk.Notebook(self.root, style="Custom.TNotebook")

        # ===== SEARCH TAB =====
        # Страницы вкладок — дети ROOT, а не notebook (v1.3.32): в видах
        # Spotify/Nuclear notebook не показывается, а активная страница кладётся
        # в контент-слот напрямую — заголовки вкладок скрыты целиком.
        search_tab = self._reg(tk.Frame(self.root, bg=COLORS["bg"]), bg="bg")
        self.notebook.add(search_tab, text=self.t("search_tab"))

        top = self._reg(tk.Frame(search_tab, bg=COLORS["bg"], padx=12, pady=10), bg="bg")
        top.pack(fill=tk.X)

        self.source_var = tk.StringVar(value="SoundCloud")
        self.source_combo = ttk.Combobox(top, textvariable=self.source_var,
                                         values=[name for name, _, _ in SOURCES],
                                         width=12, state="readonly", font=(self.ui_family, 10), style="Custom.TCombobox")
        self.source_combo.pack(side=tk.LEFT, padx=(0, 6))
        self.source_combo.bind("<<ComboboxSelected>>", self._on_source_change)

        self.limit_label = self._reg(tk.Label(top, text=self.t("limit"), bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                                    font=(self.ui_family, 9)), bg="bg", fg="fg_secondary")
        self.limit_label.pack(side=tk.LEFT, padx=(4, 2))
        self.limit_var = tk.StringVar(value="15")
        self.limit_entry = self._reg(tk.Entry(top, textvariable=self.limit_var, bg=COLORS["bg_tertiary"],
                                    fg=COLORS["fg"], insertbackground=COLORS["fg"], font=(self.ui_family, 10),
                                    relief=tk.FLAT, highlightthickness=1, highlightcolor=COLORS["accent"],
                                    highlightbackground=COLORS["border"], width=5, justify=tk.CENTER),
                                    bg="bg_tertiary", fg="fg", insertbackground="fg", highlightbackground="border")
        self.limit_entry.pack(side=tk.LEFT, padx=(0, 8), ipady=3)
        self.limit_entry.bind("<Return>", lambda e: self.do_search())

        self.meta_label = self._reg(tk.Label(top, text=self.t("meta"), bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                                   font=(self.ui_family, 9)), bg="bg", fg="fg_secondary")
        self.meta_label.pack(side=tk.LEFT, padx=(8, 2))
        self.meta_source_var = tk.StringVar(value=self.t("meta_auto"))
        meta_values = [self.t("meta_auto"), "Deezer", "iTunes", "MusicBrainz", self.t("meta_off")]
        self.meta_combo = ttk.Combobox(top, textvariable=self.meta_source_var,
                                        values=meta_values, width=12,
                                        state="readonly", font=(self.ui_family, 9), style="Custom.TCombobox")
        self.meta_combo.pack(side=tk.LEFT, padx=(0, 8))
        self.meta_combo.bind("<<ComboboxSelected>>", self._on_meta_source_change)
        saved_meta = self.config.get("metadata", {}).get("source", "auto")
        meta_map = {"auto": self.t("meta_auto"), "deezer": "Deezer", "itunes": "iTunes",
                    "musicbrainz": "MusicBrainz", "off": self.t("meta_off")}
        self.meta_source_var.set(meta_map.get(saved_meta, self.t("meta_auto")))

        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", self._on_search_change)
        self.search_entry = self._reg(tk.Entry(top, textvariable=self.search_var, bg=COLORS["bg_tertiary"],
                                     fg=COLORS["fg"], insertbackground=COLORS["fg"], font=(self.ui_family, 11),
                                     relief=tk.FLAT, highlightthickness=1, highlightcolor=COLORS["accent"],
                                     highlightbackground=COLORS["border"]),
                                     bg="bg_tertiary", fg="fg", insertbackground="fg", highlightbackground="border")
        self.search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=5)
        self.search_entry.bind("<Return>", lambda e: self.do_search())
        self.search_entry.insert(0, self.t("search_placeholder"))
        self.search_entry.bind("<FocusIn>", lambda e: self._on_search_focus(True))
        self.search_entry.bind("<FocusOut>", lambda e: self._on_search_focus(False))

        self.search_btn = self._make_fa_btn(top, FA["search"], self.do_search, font=self.fa_font)
        self.search_btn.pack(side=tk.LEFT, padx=(8, 0))

        list_frame = self._reg(tk.Frame(search_tab, bg=COLORS["bg_secondary"]), bg="bg_secondary")
        list_frame.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 6))

        cols = ("#", "artist", "title", "duration", "src", "fav")
        self.tree = ttk.Treeview(list_frame, columns=cols, show="headings",
                                 style="Custom.Treeview", selectmode="browse")
        self.tree.heading("#", text=self.t("col_num"), anchor=tk.W)
        self.tree.heading("artist", text=self.t("col_artist"), anchor=tk.W)
        self.tree.heading("title", text=self.t("col_title"), anchor=tk.W)
        self.tree.heading("duration", text=self.t("col_dur"), anchor=tk.CENTER)
        self.tree.heading("src", text=self.t("col_src"), anchor=tk.CENTER)
        self.tree.heading("fav", text=self.t("col_fav"), anchor=tk.CENTER)
        self.tree.column("#", width=35, minwidth=35, anchor=tk.W)
        self.tree.column("artist", width=170, minwidth=120, anchor=tk.W)
        self.tree.column("title", width=350, minwidth=200, anchor=tk.W)
        self.tree.column("duration", width=55, minwidth=55, anchor=tk.CENTER)
        self.tree.column("src", width=45, minwidth=45, anchor=tk.CENTER)
        self.tree.column("fav", width=40, minwidth=40, anchor=tk.CENTER)
        # Зебра-строки и подсветка играющего трека — цвета тегов обновляются при смене темы
        self.tree.tag_configure("even", background=COLORS["zebra"])
        self.tree.tag_configure("odd", background=COLORS["bg_secondary"])
        self.tree.tag_configure("playing", foreground=COLORS["accent"])

        sb = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.tree.yview,
                           style="Custom.Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree.bind("<Double-1>", self._on_search_tree_double_click)
        self.tree.bind("<Return>", self._on_track_double_click)
        self.tree.bind("<Button-1>", self._on_tree_click)
        self.tree.bind("<Button-3>", self._show_search_context)
        # Тултип строки: «Альбом • Год • Жанр» — то, что источник уже отдал при поиске
        self._bind_row_tooltips(self.tree, lambda: self.current_results)

        # ===== FAVORITES TAB =====
        fav_tab = self._reg(tk.Frame(self.root, bg=COLORS["bg"]), bg="bg")
        self.notebook.add(fav_tab, text=self.t("fav_tab"))

        fav_top = self._reg(tk.Frame(fav_tab, bg=COLORS["bg"], padx=12, pady=10), bg="bg")
        fav_top.pack(fill=tk.X)

        self.play_all_fav_btn = self._make_fa_btn(fav_top, FA["fav_play_all"], self.play_all_favorites,
                                                   font=self.fa_font_big, padx=10)
        self.play_all_fav_btn.pack(side=tk.LEFT, padx=(0, 6))
        self._add_tooltip(self.play_all_fav_btn, "tooltip_play_all")

        self.del_fav_btn = self._make_fa_btn(fav_top, FA["fav_del"], self.remove_selected_favorite,
                                              font=self.fa_font_big, padx=10)
        self.del_fav_btn.pack(side=tk.LEFT, padx=6)
        self._add_tooltip(self.del_fav_btn, "tooltip_del")

        self.clear_fav_btn = self._make_fa_btn(fav_top, FA["fav_clear"], self.clear_favorites,
                                                font=self.fa_font_big, padx=10)
        self.clear_fav_btn.pack(side=tk.LEFT, padx=6)
        self._add_tooltip(self.clear_fav_btn, "tooltip_clear")

        self.fav_count_label = self._reg(tk.Label(fav_top, text="", bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                                        font=(self.ui_family, 9)), bg="bg", fg="fg_secondary")
        self.fav_count_label.pack(side=tk.RIGHT)

        fav_list_frame = self._reg(tk.Frame(fav_tab, bg=COLORS["bg_secondary"]), bg="bg_secondary")
        fav_list_frame.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 6))

        fav_cols = ("#", "artist", "title", "duration", "src")
        self.fav_tree = ttk.Treeview(fav_list_frame, columns=fav_cols, show="headings",
                                     style="Custom.Treeview", selectmode="browse")
        self.fav_tree.heading("#", text=self.t("col_num"), anchor=tk.W)
        self.fav_tree.heading("artist", text=self.t("col_artist"), anchor=tk.W)
        self.fav_tree.heading("title", text=self.t("col_title"), anchor=tk.W)
        self.fav_tree.heading("duration", text=self.t("col_dur"), anchor=tk.CENTER)
        self.fav_tree.heading("src", text=self.t("col_src"), anchor=tk.CENTER)
        self.fav_tree.column("#", width=35, minwidth=35, anchor=tk.W)
        self.fav_tree.column("artist", width=200, minwidth=120, anchor=tk.W)
        self.fav_tree.column("title", width=400, minwidth=200, anchor=tk.W)
        self.fav_tree.column("duration", width=55, minwidth=55, anchor=tk.CENTER)
        self.fav_tree.column("src", width=50, minwidth=50, anchor=tk.CENTER)
        self.fav_tree.tag_configure("even", background=COLORS["zebra"])
        self.fav_tree.tag_configure("odd", background=COLORS["bg_secondary"])
        self.fav_tree.tag_configure("playing", foreground=COLORS["accent"])

        fav_sb = ttk.Scrollbar(fav_list_frame, orient=tk.VERTICAL, command=self.fav_tree.yview,
                               style="Custom.Vertical.TScrollbar")
        self.fav_tree.configure(yscrollcommand=fav_sb.set)
        self.fav_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        fav_sb.pack(side=tk.RIGHT, fill=tk.Y)

        self.fav_tree.bind("<Double-1>", self._on_fav_double_click)
        self.fav_tree.bind("<Return>", self._on_fav_double_click)
        self.fav_tree.bind("<Button-3>", self._show_fav_context)
        self._bind_row_tooltips(self.fav_tree, lambda: (self._fav_results or self.fav_mgr.get_all()))

        # ===== РЕКОМЕНДАЦИИ (v1.3.21): лента песен — персональное + тренды =====
        rec_tab = self._reg(tk.Frame(self.root, bg=COLORS["bg"]), bg="bg")
        self.notebook.add(rec_tab, text=self.t("rec_tab"))

        rec_top = self._reg(tk.Frame(rec_tab, bg=COLORS["bg"], padx=12, pady=10), bg="bg")
        rec_top.pack(fill=tk.X)

        self.rec_refresh_btn = self._make_fa_btn(rec_top, FA["rec_refresh"],
                                                 self._refresh_feed_manual,
                                                 font=self.fa_font_big, padx=10)
        self.rec_refresh_btn.pack(side=tk.LEFT, padx=(0, 10))
        self._add_tooltip(self.rec_refresh_btn, "tooltip_rec_refresh")

        self.rec_genre_label = self._reg(tk.Label(rec_top, text=self.t("rec_genre"),
                                                  bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                                                  font=(self.ui_family, 9)), bg="bg", fg="fg_secondary")
        self.rec_genre_label.pack(side=tk.LEFT, padx=(0, 4))
        self.rec_genre_var = tk.StringVar(value=self._genre_label(self.feed_genre))
        self.rec_genre_box = ttk.Combobox(rec_top, textvariable=self.rec_genre_var,
                                          values=self._genre_values(), state="readonly",
                                          width=15, font=(self.ui_family, 9),
                                          style="Custom.TCombobox")
        self.rec_genre_box.pack(side=tk.LEFT, padx=(0, 10))
        self.rec_genre_box.bind("<<ComboboxSelected>>", self._on_feed_filter_change)

        self.rec_time_label = self._reg(tk.Label(rec_top, text=self.t("rec_time"),
                                                 bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                                                 font=(self.ui_family, 9)), bg="bg", fg="fg_secondary")
        self.rec_time_label.pack(side=tk.LEFT, padx=(0, 4))
        self.rec_time_var = tk.StringVar(value=self._time_label(self.feed_time))
        self.rec_time_box = ttk.Combobox(rec_top, textvariable=self.rec_time_var,
                                         values=self._time_values(), state="readonly",
                                         width=10, font=(self.ui_family, 9),
                                         style="Custom.TCombobox")
        self.rec_time_box.pack(side=tk.LEFT, padx=(0, 10))
        self.rec_time_box.bind("<<ComboboxSelected>>", self._on_feed_filter_change)

        self.rec_count_label = self._reg(tk.Label(rec_top, text="", bg=COLORS["bg"],
                                                  fg=COLORS["fg_secondary"],
                                                  font=(self.ui_family, 9)), bg="bg", fg="fg_secondary")
        self.rec_count_label.pack(side=tk.RIGHT)

        rec_list_frame = self._reg(tk.Frame(rec_tab, bg=COLORS["bg_secondary"]), bg="bg_secondary")
        rec_list_frame.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 6))

        rec_cols = ("#", "artist", "title", "duration", "src", "reason")
        self.rec_tree = ttk.Treeview(rec_list_frame, columns=rec_cols, show="headings",
                                     style="Custom.Treeview", selectmode="browse")
        self.rec_tree.heading("#", text=self.t("col_num"), anchor=tk.W)
        self.rec_tree.heading("artist", text=self.t("col_artist"), anchor=tk.W)
        self.rec_tree.heading("title", text=self.t("col_title"), anchor=tk.W)
        self.rec_tree.heading("duration", text=self.t("col_dur"), anchor=tk.CENTER)
        self.rec_tree.heading("src", text=self.t("col_src"), anchor=tk.CENTER)
        self.rec_tree.heading("reason", text=self.t("rec_col_reason"), anchor=tk.W)
        self.rec_tree.column("#", width=35, minwidth=35, anchor=tk.W)
        self.rec_tree.column("artist", width=170, minwidth=100, anchor=tk.W)
        self.rec_tree.column("title", width=300, minwidth=140, anchor=tk.W)
        self.rec_tree.column("duration", width=55, minwidth=55, anchor=tk.CENTER)
        self.rec_tree.column("src", width=50, minwidth=50, anchor=tk.CENTER)
        self.rec_tree.column("reason", width=230, minwidth=120, anchor=tk.W)
        self.rec_tree.tag_configure("even", background=COLORS["zebra"])
        self.rec_tree.tag_configure("odd", background=COLORS["bg_secondary"])
        self.rec_tree.tag_configure("playing", foreground=COLORS["accent"])

        rec_sb = ttk.Scrollbar(rec_list_frame, orient=tk.VERTICAL, command=self.rec_tree.yview,
                               style="Custom.Vertical.TScrollbar")
        self.rec_tree.configure(yscrollcommand=rec_sb.set)
        self.rec_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        rec_sb.pack(side=tk.RIGHT, fill=tk.Y)

        self.rec_tree.bind("<Double-1>", self._on_feed_double_click)
        self.rec_tree.bind("<Return>", self._on_feed_double_click)
        self.rec_tree.bind("<Button-3>", self._show_feed_context)
        self._bind_row_tooltips(self.rec_tree, lambda: self._feed_results)

        # Ленивая загрузка ленты: сеть ходит только при первом открытии вкладки
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)

        # ===== ПЛЕЙЛИСТЫ (v1.3.28): импорт из сервисов/файлов/текста =====
        pl_tab = self._reg(tk.Frame(self.root, bg=COLORS["bg"]), bg="bg")
        self.notebook.add(pl_tab, text=self.t("pl_tab"))

        pl_top = self._reg(tk.Frame(pl_tab, bg=COLORS["bg"], padx=12, pady=10), bg="bg")
        pl_top.pack(fill=tk.X)

        self.pl_import_btn = self._make_fa_btn(pl_top, FA["pl_import"], self._open_pl_import_dialog,
                                               font=self.fa_font_big, padx=10)
        self.pl_import_btn.pack(side=tk.LEFT, padx=(0, 6))
        self._add_tooltip(self.pl_import_btn, "tooltip_pl_import")

        self.pl_play_btn = self._make_fa_btn(pl_top, FA["fav_play_all"], self.play_selected_playlist,
                                             font=self.fa_font_big, padx=10)
        self.pl_play_btn.pack(side=tk.LEFT, padx=6)
        self._add_tooltip(self.pl_play_btn, "tooltip_pl_play")

        self.pl_match_btn = self._make_fa_btn(pl_top, FA["pl_match"], self._pl_toggle_match,
                                              font=self.fa_font_big, padx=10)
        self.pl_match_btn.pack(side=tk.LEFT, padx=6)
        self._add_tooltip(self.pl_match_btn, "tooltip_pl_match")

        self.pl_del_btn = self._make_fa_btn(pl_top, FA["fav_del"], self._pl_delete_selected,
                                            font=self.fa_font_big, padx=10)
        self.pl_del_btn.pack(side=tk.LEFT, padx=6)
        self._add_tooltip(self.pl_del_btn, "tooltip_pl_delete")

        self.pl_count_label = self._reg(tk.Label(pl_top, text="", bg=COLORS["bg"],
                                                 fg=COLORS["fg_secondary"],
                                                 font=(self.ui_family, 9)), bg="bg", fg="fg_secondary")
        self.pl_count_label.pack(side=tk.RIGHT)

        pl_body = self._reg(tk.Frame(pl_tab, bg=COLORS["bg"]), bg="bg")
        pl_body.pack(fill=tk.BOTH, expand=True)

        # --- слева: список плейлистов ---
        pl_left = self._reg(tk.Frame(pl_body, bg=COLORS["bg_secondary"], padx=2, pady=2),
                            bg="bg_secondary")
        pl_left.pack(side=tk.LEFT, fill=tk.Y, padx=(12, 6), pady=(0, 6))

        self.pl_tree = ttk.Treeview(pl_left, columns=("name", "count"), show="headings",
                                    style="Custom.Treeview", selectmode="browse", height=16)
        self.pl_tree.heading("name", text=self.t("pl_tab"), anchor=tk.W)
        self.pl_tree.heading("count", text="#", anchor=tk.CENTER)
        self.pl_tree.column("name", width=180, minwidth=140, anchor=tk.W)
        self.pl_tree.column("count", width=36, minwidth=36, anchor=tk.CENTER)
        self.pl_tree.tag_configure("even", background=COLORS["zebra"])
        self.pl_tree.tag_configure("odd", background=COLORS["bg_secondary"])
        self.pl_tree.pack(side=tk.LEFT, fill=tk.Y, expand=True)
        pl_lsb = ttk.Scrollbar(pl_left, orient=tk.VERTICAL, command=self.pl_tree.yview,
                               style="Custom.Vertical.TScrollbar")
        self.pl_tree.configure(yscrollcommand=pl_lsb.set)
        pl_lsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.pl_tree.bind("<<TreeviewSelect>>", self._on_pl_list_select)
        self.pl_tree.bind("<Button-3>", self._show_pl_list_context)

        # --- справа: треки выбранного плейлиста ---
        pl_right = self._reg(tk.Frame(pl_body, bg=COLORS["bg_secondary"]), bg="bg_secondary")
        pl_right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 12), pady=(0, 6))

        pl_cols = ("#", "artist", "title", "duration", "status")
        self.pl_track_tree = ttk.Treeview(pl_right, columns=pl_cols, show="headings",
                                          style="Custom.Treeview", selectmode="browse")
        self.pl_track_tree.heading("#", text=self.t("col_num"), anchor=tk.W)
        self.pl_track_tree.heading("artist", text=self.t("col_artist"), anchor=tk.W)
        self.pl_track_tree.heading("title", text=self.t("col_title"), anchor=tk.W)
        self.pl_track_tree.heading("duration", text=self.t("col_dur"), anchor=tk.CENTER)
        self.pl_track_tree.heading("status", text=self.t("col_src"), anchor=tk.CENTER)
        self.pl_track_tree.column("#", width=35, minwidth=35, anchor=tk.W)
        self.pl_track_tree.column("artist", width=190, minwidth=110, anchor=tk.W)
        self.pl_track_tree.column("title", width=330, minwidth=180, anchor=tk.W)
        self.pl_track_tree.column("duration", width=55, minwidth=55, anchor=tk.CENTER)
        self.pl_track_tree.column("status", width=90, minwidth=70, anchor=tk.CENTER)
        self.pl_track_tree.tag_configure("even", background=COLORS["zebra"])
        self.pl_track_tree.tag_configure("odd", background=COLORS["bg_secondary"])
        self.pl_track_tree.tag_configure("playing", foreground=COLORS["accent"])
        self.pl_track_tree.tag_configure("missed", foreground=COLORS["fg_secondary"])
        self.pl_track_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        pl_tsb = ttk.Scrollbar(pl_right, orient=tk.VERTICAL, command=self.pl_track_tree.yview,
                               style="Custom.Vertical.TScrollbar")
        self.pl_track_tree.configure(yscrollcommand=pl_tsb.set)
        pl_tsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.pl_track_tree.bind("<Double-1>", self._on_pl_track_double_click)
        self.pl_track_tree.bind("<Return>", self._on_pl_track_double_click)
        self.pl_track_tree.bind("<Button-3>", self._show_pl_track_context)
        self._bind_row_tooltips(self.pl_track_tree, lambda: self._pl_entries)

        self.pl_tracks_count_label = self._reg(tk.Label(pl_tab, text="", bg=COLORS["bg"],
                                                        fg=COLORS["fg_secondary"],
                                                        font=(self.ui_family, 9)), bg="bg",
                                               fg="fg_secondary")
        self.pl_tracks_count_label.pack(fill=tk.X, padx=12, pady=(0, 6))

        # v1.3.32: ссылки на вкладки для навигации Spotify/Nuclear — сайдбар
        # выбирает вкладку программно, заголовки вкладок спрятаны.
        # В не-Default видах страницы СНИМАЮТСЯ с notebook (forget) и
        # показываются напрямую; активная вкладка живёт в _active_tab_key.
        self._tabs = {"search": search_tab, "fav": fav_tab, "rec": rec_tab, "pl": pl_tab}
        self._tab_order = ("search", "fav", "rec", "pl")
        self._active_tab_key = "search"
        self._tab_texts = {"search": self.t("search_tab"), "fav": self.t("fav_tab"),
                           "rec": self.t("rec_tab"), "pl": self.t("pl_tab")}

        # (refresh_playlists зовётся в конце _build_ui — вместе с refresh_favorites,
        # когда статус-бар уже создан)

        # ===== МЕТАДАННЫЕ: карточка трека (обложка + альбом/год/жанры/био) =====
        # self.* — нужен _apply_interface (v1.3.32): вид прячет части карточки
        self.meta_panel = self._reg(tk.Frame(self.root, bg=COLORS["bg_secondary"], padx=12, pady=10),
                                    bg="bg_secondary")
        meta_panel = self.meta_panel

        self.cover_label = self._reg(tk.Label(meta_panel, bg=COLORS["bg_tertiary"], relief=tk.FLAT),
                                     bg="bg_tertiary")
        self.cover_label.pack(side=tk.LEFT, padx=(0, 12))
        self._set_default_cover()

        self.info_frame = self._reg(tk.Frame(meta_panel, bg=COLORS["bg_secondary"]), bg="bg_secondary")
        info = self.info_frame
        info.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        head = self._reg(tk.Frame(info, bg=COLORS["bg_secondary"]), bg="bg_secondary")
        head.pack(fill=tk.X)
        self.track_label = self._reg(tk.Label(head, text=self.t("nothing_playing"), bg=COLORS["bg_secondary"],
                                    fg=COLORS["fg"], font=(self.ui_family, 12, "bold"), anchor=tk.W),
                                    bg="bg_secondary", fg="fg")
        self.track_label.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.meta_src_label = tk.Label(head, text="", bg=COLORS["bg_tertiary"], fg=COLORS["fg_secondary"],
                                       font=(self.ui_family, 8, "bold"), padx=8, pady=2)
        self.meta_src_label.pack(side=tk.RIGHT)

        self.artist_label = self._reg(tk.Label(info, text=self.t("dash"), bg=COLORS["bg_secondary"],
                                     fg=COLORS["fg_secondary"], font=(self.ui_family, 10), anchor=tk.W),
                                     bg="bg_secondary", fg="fg_secondary")
        self.artist_label.pack(fill=tk.X)

        self.meta_album_label = self._reg(tk.Label(info, text="", bg=COLORS["bg_secondary"],
                                         fg=COLORS["fg_secondary"], font=(self.ui_family, 9), anchor=tk.W),
                                         bg="bg_secondary", fg="fg_secondary")
        self.meta_album_label.pack(fill=tk.X)

        self.meta_genre_label = self._reg(tk.Label(info, text="", bg=COLORS["bg_secondary"],
                                         fg=COLORS["accent_dz"], font=(self.ui_family, 9, "bold"), anchor=tk.W),
                                         bg="bg_secondary", fg="accent_dz")
        self.meta_genre_label.pack(fill=tk.X)

        self.meta_bio_label = self._reg(tk.Label(info, text="", bg=COLORS["bg_secondary"],
                                       fg=COLORS["fg_secondary"], font=(self.ui_family, 8),
                                       anchor=tk.W, wraplength=640, justify=tk.LEFT),
                                       bg="bg_secondary", fg="fg_secondary")
        self.meta_bio_label.pack(fill=tk.X)

        # ===== PLAYER =====
        # Обложка и название теперь живут в карточке метаданных выше —
        # здесь только прогресс, кнопки, эквалайзер и громкость.
        self.ctrl = self._reg(tk.Frame(self.root, bg=COLORS["bg"], padx=12, pady=10), bg="bg")
        ctrl = self.ctrl

        right = self._reg(tk.Frame(ctrl, bg=COLORS["bg"]), bg="bg")
        right.pack(fill=tk.BOTH, expand=True)

        prog = self._reg(tk.Frame(right, bg=COLORS["bg"]), bg="bg")
        prog.pack(fill=tk.X)
        self.progress_label = self._reg(tk.Label(prog, text="0:00 / 0:00", bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                                       font=(self.ui_family, 8), width=12), bg="bg", fg="fg_secondary")
        self.progress_label.pack(side=tk.LEFT)
        self.progress_bar = ClickableProgressbar(prog, height=10, bg_color=COLORS["progress_bg"],
                                                  fill_color=COLORS["progress_fill"], command=self._on_progress_click,
                                                  cursor="hand2")
        self.progress_bar.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(8, 0))

        btn_row = self._reg(tk.Frame(right, bg=COLORS["bg"]), bg="bg")
        btn_row.pack(fill=tk.X, pady=(8, 0))

        self.prev_btn = self._make_fa_btn(btn_row, FA["prev"], self.play_prev, font=self.fa_font_big)
        self.prev_btn.pack(side=tk.LEFT, padx=(0, 4))
        self.rewind_btn = self._make_fa_btn(btn_row, FA["rewind"], self.seek_back, font=self.fa_font_big)
        self.rewind_btn.pack(side=tk.LEFT, padx=4)
        self.play_btn = self._make_fa_btn(btn_row, FA["play"], self.toggle_play, font=self.fa_font_big, padx=14,
                                          accent=True)
        self.play_btn.pack(side=tk.LEFT, padx=6)
        self.forward_btn = self._make_fa_btn(btn_row, FA["forward"], self.seek_forward, font=self.fa_font_big)
        self.forward_btn.pack(side=tk.LEFT, padx=4)
        self.next_btn = self._make_fa_btn(btn_row, FA["next"], self.play_next, font=self.fa_font_big)
        self.next_btn.pack(side=tk.LEFT, padx=4)
        # 🔁 повтор текущего трека (v1.3.23): переключатель, активное состояние
        # подсвечено акцентом темы, перекраска на лету через _theme_ui_hooks
        self.repeat_btn = self._make_fa_btn(btn_row, FA["repeat"], self._toggle_repeat, font=self.fa_font_big)
        self.repeat_btn.pack(side=tk.LEFT, padx=4)
        self._add_tooltip(self.repeat_btn, "repeat_one")
        self._theme_ui_hooks.append(self._apply_repeat_btn)
        self._apply_repeat_btn()
        # 🔀 перемешивание очереди (v1.3.29): подсветка активного состояния
        # — по образцу 🔁 (хук перекрашивает кнопку при смене темы)
        self.shuffle_btn = self._make_fa_btn(btn_row, FA["shuffle"], self._toggle_shuffle, font=self.fa_font_big)
        self.shuffle_btn.pack(side=tk.LEFT, padx=4)
        self._add_tooltip(self.shuffle_btn, "tooltip_shuffle")
        self._theme_ui_hooks.append(self._apply_shuffle_btn)
        self._apply_shuffle_btn()
        self.stop_btn = self._make_fa_btn(btn_row, FA["stop"], self.stop, font=self.fa_font_big)
        self.stop_btn.pack(side=tk.LEFT, padx=(4, 0))
        # ⏱ таймер сна (v1.3.29): кнопка открывает меню выбора; рядом живёт
        # подпись с обратным отсчётом — статус-бар постоянно перезаписывается
        # другими сообщениями, а эта метка всегда на виду и не спорит ни с кем.
        self.sleep_btn = self._make_fa_btn(btn_row, FA["sleep"], self._open_sleep_dialog, font=self.fa_font_big)
        self.sleep_btn.pack(side=tk.LEFT, padx=(8, 0))
        self._add_tooltip(self.sleep_btn, "tooltip_sleep")
        self.sleep_label = self._reg(tk.Label(btn_row, text="", bg=COLORS["bg"], fg=COLORS["accent"],
                                    font=(self.ui_family, 9, "bold")), bg="bg", fg="accent")
        self.sleep_label.pack(side=tk.LEFT, padx=(4, 0))

        vol = self._reg(tk.Frame(btn_row, bg=COLORS["bg"]), bg="bg")
        vol.pack(side=tk.RIGHT)
        vol_icon = self._reg(tk.Label(vol, text=FA["volume"], bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                            font=self.fa_font_small), bg="bg", fg="fg_secondary")
        vol_icon.pack(side=tk.LEFT)
        self.volume_var = tk.DoubleVar(value=self.config.get("volume", 0.7))
        self.volume_scale = self._reg(tk.Scale(vol, from_=0, to=1, resolution=0.05, orient=tk.HORIZONTAL,
                                     variable=self.volume_var, bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                                     highlightthickness=0, troughcolor=COLORS["bg_tertiary"],
                                     activebackground=COLORS["accent"], showvalue=False,
                                     length=90, sliderlength=14, width=14, command=self._on_volume_change,
                                     bd=0),
                                     bg="bg", fg="fg_secondary", troughcolor="bg_tertiary", activebackground="accent")
        self.volume_scale.pack(side=tk.LEFT, padx=(6, 0))

        # ===== 3-BAND EQUALIZER =====
        self.eq_frame = self._reg(tk.Frame(btn_row, bg=COLORS["bg"]), bg="bg")
        eq_frame = self.eq_frame
        eq_frame.pack(side=tk.RIGHT, padx=(0, 8))

        # Preset — значения комбо локализованы; стабильные ключи лежат в
        # EQ_PRESET_KEYS и пишутся в конфиг (v1.3.19: пресетов стало больше)
        self.eq_preset_var = tk.StringVar(value=self.t("eq_off"))
        self.eq_preset_combo = ttk.Combobox(eq_frame, textvariable=self.eq_preset_var,
                                            values=self._eq_values(),
                                            width=10, state="readonly", font=(self.ui_family, 8),
                                            style="Custom.TCombobox")
        self.eq_preset_combo.pack(side=tk.LEFT, padx=(0, 6))
        self.eq_preset_combo.bind("<<ComboboxSelected>>", self._on_eq_preset)

        # Bass Gain
        self.eq_bass_var = tk.DoubleVar(value=5)
        self.eq_bass_scale = self._reg(tk.Scale(eq_frame, from_=-15, to=15, resolution=1, orient=tk.HORIZONTAL,
                                      variable=self.eq_bass_var, bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                                      highlightthickness=0, troughcolor=COLORS["bg_tertiary"],
                                      activebackground=COLORS["accent"], showvalue=True,
                                      length=60, sliderlength=10, width=10, bd=0,
                                      command=self._on_eq_param),
                                      bg="bg", fg="fg_secondary", troughcolor="bg_tertiary", activebackground="accent")
        self.eq_bass_scale.pack(side=tk.LEFT, padx=(0, 2))
        self._reg(tk.Label(eq_frame, text="B", bg=COLORS["bg"], fg=COLORS["accent"],
                  font=(self.ui_family, 7, "bold")), bg="bg", fg="accent").pack(side=tk.LEFT, padx=(0, 4))

        # Bass Freq
        self.eq_bass_freq_var = tk.DoubleVar(value=80)
        self.eq_bass_freq_scale = self._reg(tk.Scale(eq_frame, from_=20, to=500, resolution=10, orient=tk.HORIZONTAL,
                                           variable=self.eq_bass_freq_var, bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                                           highlightthickness=0, troughcolor=COLORS["bg_tertiary"],
                                           activebackground=COLORS["accent"], showvalue=True,
                                           length=60, sliderlength=10, width=10, bd=0,
                                           command=self._on_eq_param),
                                           bg="bg", fg="fg_secondary", troughcolor="bg_tertiary", activebackground="accent")
        self.eq_bass_freq_scale.pack(side=tk.LEFT, padx=(0, 2))
        self._reg(tk.Label(eq_frame, text="Hz", bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                  font=(self.ui_family, 7)), bg="bg", fg="fg_secondary").pack(side=tk.LEFT, padx=(0, 4))

        # Bass Width
        self.eq_bass_w_var = tk.DoubleVar(value=80)
        self.eq_bass_w_scale = self._reg(tk.Scale(eq_frame, from_=10, to=300, resolution=10, orient=tk.HORIZONTAL,
                                        variable=self.eq_bass_w_var, bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                                        highlightthickness=0, troughcolor=COLORS["bg_tertiary"],
                                        activebackground=COLORS["accent"], showvalue=True,
                                        length=50, sliderlength=10, width=10, bd=0,
                                        command=self._on_eq_param),
                                        bg="bg", fg="fg_secondary", troughcolor="bg_tertiary", activebackground="accent")
        self.eq_bass_w_scale.pack(side=tk.LEFT, padx=(0, 2))
        self._reg(tk.Label(eq_frame, text="W", bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                  font=(self.ui_family, 7)), bg="bg", fg="fg_secondary").pack(side=tk.LEFT, padx=(0, 6))

        # Mid Gain
        self.eq_mid_var = tk.DoubleVar(value=0)
        self.eq_mid_scale = self._reg(tk.Scale(eq_frame, from_=-15, to=15, resolution=1, orient=tk.HORIZONTAL,
                                     variable=self.eq_mid_var, bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                                     highlightthickness=0, troughcolor=COLORS["bg_tertiary"],
                                     activebackground=COLORS["accent"], showvalue=True,
                                     length=60, sliderlength=10, width=10, bd=0,
                                     command=self._on_eq_param),
                                     bg="bg", fg="fg_secondary", troughcolor="bg_tertiary", activebackground="accent")
        self.eq_mid_scale.pack(side=tk.LEFT, padx=(0, 2))
        self._reg(tk.Label(eq_frame, text="M", bg=COLORS["bg"], fg=COLORS["accent_dz"],
                  font=(self.ui_family, 7, "bold")), bg="bg", fg="accent_dz").pack(side=tk.LEFT, padx=(0, 4))

        # Treble Gain
        self.eq_treble_var = tk.DoubleVar(value=2)
        self.eq_treble_scale = self._reg(tk.Scale(eq_frame, from_=-15, to=15, resolution=1, orient=tk.HORIZONTAL,
                                        variable=self.eq_treble_var, bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                                        highlightthickness=0, troughcolor=COLORS["bg_tertiary"],
                                        activebackground=COLORS["accent"], showvalue=True,
                                        length=60, sliderlength=10, width=10, bd=0,
                                        command=self._on_eq_param),
                                        bg="bg", fg="fg_secondary", troughcolor="bg_tertiary", activebackground="accent")
        self.eq_treble_scale.pack(side=tk.LEFT, padx=(0, 2))
        self._reg(tk.Label(eq_frame, text="T", bg=COLORS["bg"], fg=COLORS["accent_it"],
                  font=(self.ui_family, 7, "bold")), bg="bg", fg="accent_it").pack(side=tk.LEFT)


        self.status_label = self._reg(tk.Label(self.root, text=self.t("ready"), bg=COLORS["bg_secondary"],
                                     fg=COLORS["fg_secondary"], font=(self.ui_family, 8),
                                     anchor=tk.W, padx=12, pady=4), bg="bg_secondary", fg="fg_secondary")

        # ===== ОБОЛОЧКИ ВИДОВ (v1.3.32) =====
        # Один набор живых виджетов, три раскладки вокруг них: порядок
        # упаковки каждой оболочки задаёт _apply_interface.
        self._shells = {}
        self._build_shell_default()
        self._build_shell_spotify()
        self._build_shell_nuclear()
        # Хук перекраски сайдбара/рейки/Очереди при смене темы
        self._theme_ui_hooks.append(self._apply_shell_theme)

        # Вид интерфейса из конфига: настоящая раскладка, а не только геометрия
        self._apply_interface(self.layout_key, save=False)

        self.search_context = self._reg(tk.Menu(self.root, tearoff=0, bg=COLORS["bg_tertiary"],
                                      fg=COLORS["fg"], activebackground=COLORS["hover"],
                                      activeforeground=COLORS["fg"]),
                                      bg="bg_tertiary", fg="fg", activebackground="hover", activeforeground="fg")
        self.search_context.add_command(label=self.t("context_add"), command=self._add_selected_to_fav)
        self.search_context.add_command(label=self.t("context_play"), command=self._play_selected_search)
        self.search_context.add_command(label=self.t("context_artist"), command=self._open_artist_from_search)
        self.search_context.add_command(label=self.t("info"), command=self._show_info_from_search)
        # v1.3.29: «Копировать: исполнитель — трек» — поделиться треком одним
        # пунктом (строка + ссылка в буфер обмена)
        self.search_context.add_command(label=self.t("context_copy"), command=self._copy_from_search)

        # Контекстное меню в Избранном (раньше его не было вообще)
        self.fav_context = self._reg(tk.Menu(self.root, tearoff=0, bg=COLORS["bg_tertiary"],
                                   fg=COLORS["fg"], activebackground=COLORS["hover"],
                                   activeforeground=COLORS["fg"]),
                                   bg="bg_tertiary", fg="fg", activebackground="hover", activeforeground="fg")
        self.fav_context.add_command(label=self.t("context_play"), command=self._on_fav_double_click)
        self.fav_context.add_command(label=self.t("context_remove"), command=self.remove_selected_favorite)
        self.fav_context.add_command(label=self.t("context_artist"), command=self._open_artist_from_fav)
        self.fav_context.add_command(label=self.t("info"), command=self._show_info_from_fav)
        self.fav_context.add_command(label=self.t("context_copy"), command=self._copy_from_fav)

        # Контекстное меню ленты рекомендаций (v1.3.21)
        self.feed_context = self._reg(tk.Menu(self.root, tearoff=0, bg=COLORS["bg_tertiary"],
                                   fg=COLORS["fg"], activebackground=COLORS["hover"],
                                   activeforeground=COLORS["fg"]),
                                   bg="bg_tertiary", fg="fg", activebackground="hover", activeforeground="fg")
        self.feed_context.add_command(label=self.t("context_play"), command=self._on_feed_double_click)
        self.feed_context.add_command(label=self.t("context_add"), command=self._add_feed_to_fav)
        self.feed_context.add_command(label=self.t("context_artist"), command=self._open_artist_from_feed)
        self.feed_context.add_command(label=self.t("info"), command=self._show_info_from_feed)
        self.feed_context.add_command(label=self.t("context_copy"), command=self._copy_from_feed)

        # Контекстное меню плейлистов (v1.3.28): трек в плейлисте
        self.pl_context = self._reg(tk.Menu(self.root, tearoff=0, bg=COLORS["bg_tertiary"],
                                   fg=COLORS["fg"], activebackground=COLORS["hover"],
                                   activeforeground=COLORS["fg"]),
                                   bg="bg_tertiary", fg="fg", activebackground="hover", activeforeground="fg")
        self.pl_context.add_command(label=self.t("pl_ctx_play"), command=self._on_pl_track_double_click)
        self.pl_context.add_command(label=self.t("pl_ctx_fav"), command=self._pl_add_track_to_fav)
        self.pl_context.add_command(label=self.t("pl_ctx_remove"), command=self._pl_remove_track)
        self.pl_context.add_command(label=self.t("pl_ctx_info"), command=self._show_info_from_playlist)
        self.pl_context.add_command(label=self.t("context_copy"), command=self._copy_from_playlist)

        # Контекстное меню списка плейлистов: экспорт в три формата
        self.pl_list_context = self._reg(tk.Menu(self.root, tearoff=0, bg=COLORS["bg_tertiary"],
                                        fg=COLORS["fg"], activebackground=COLORS["hover"],
                                        activeforeground=COLORS["fg"]),
                                        bg="bg_tertiary", fg="fg", activebackground="hover", activeforeground="fg")
        self.pl_list_context.add_command(label=self.t("pl_export_m3u"),
                                         command=lambda: self._pl_export_dialog("m3u"))
        self.pl_list_context.add_command(label=self.t("pl_export_txt"),
                                         command=lambda: self._pl_export_dialog("txt"))
        self.pl_list_context.add_command(label=self.t("pl_export_json"),
                                         command=lambda: self._pl_export_dialog("json"))

        self.refresh_favorites()
        self.refresh_playlists()

        # Панель текста песни: восстановим, если была открыта при прошлом закрытии
        if self._lyrics_open:
            self._show_lyrics_panel()

    def _make_fa_btn(self, parent, text, cmd, font=None, padx=8, pady=4, accent=False):
        """Плоская кнопка с ховером. accent=True — кнопка в акцентном цвете темы
        (главная кнопка Play). Ховер и смена темы читают палитру на лету."""
        f = font or self.fa_font
        rest = "accent" if accent else "btn_bg"
        hov = "accent_hover" if accent else "btn_hover"
        fg_role = "accent_fg" if accent else "fg"
        btn = tk.Button(parent, text=text, bg=COLORS[rest], fg=COLORS[fg_role],
                        activebackground=COLORS[hov], activeforeground=COLORS[fg_role],
                        relief=tk.FLAT, font=f, cursor="hand2", padx=padx, pady=pady, command=cmd,
                        borderwidth=0, highlightthickness=0)
        btn._rest_role, btn._hover_role = rest, hov
        btn.bind("<Enter>", lambda e, b=btn: b.configure(bg=COLORS[b._hover_role]))
        btn.bind("<Leave>", lambda e, b=btn: b.configure(bg=COLORS[b._rest_role]))
        self._reg(btn, bg=rest, fg=fg_role,
                  activebackground=hov, activeforeground=fg_role)
        return btn

    def _add_tooltip(self, widget, key):
        """Тултип с ленивым текстом (ключ i18n): язык меняется без перепривязки."""
        widget._tooltip_key = key
        if getattr(widget, "_tooltip_bound", False):
            return
        widget._tooltip_bound = True
        widget.bind("<Enter>", self._tooltip_show)
        widget.bind("<Leave>", self._tooltip_hide)

    def _tooltip_show(self, event):
        widget = event.widget
        self._tooltip_hide()
        def _show():
            tw = tk.Toplevel(widget)
            tw.wm_overrideredirect(True)
            x = widget.winfo_rootx() + widget.winfo_width() // 2
            y = widget.winfo_rooty() + widget.winfo_height() + 5
            tw.wm_geometry(f"+{x}+{y}")
            tk.Label(tw, text=self.t(getattr(widget, "_tooltip_key", "")),
                     bg=COLORS["bg_tertiary"], fg=COLORS["fg"],
                     font=(self.ui_family, 9), padx=6, pady=3).pack()
            self._tooltip_win = tw
        self._tooltip_after = self.root.after(600, _show)

    def _tooltip_hide(self, event=None):
        if self._tooltip_after:
            try:
                self.root.after_cancel(self._tooltip_after)
            except Exception:
                pass
            self._tooltip_after = None
        if self._tooltip_win:
            try:
                self._tooltip_win.destroy()
            except Exception:
                pass
            self._tooltip_win = None

    def _show_tooltip_at(self, text, x, y):
        """Тултип с готовым текстом в точке экрана (строки списков)."""
        self._tooltip_hide()
        try:
            tw = tk.Toplevel(self.root)
            tw.wm_overrideredirect(True)
            tw.wm_geometry(f"+{x}+{y}")
            tk.Label(tw, text=text, bg=COLORS["bg_tertiary"], fg=COLORS["fg"],
                     font=(self.ui_family, 8), padx=8, pady=4, justify=tk.LEFT).pack()
            self._tooltip_win = tw
        except Exception as e:
            log_error("Tooltip", e)

    def _track_meta_line(self, track):
        """Строка «Альбом • Год • Жанр» из данных, которые источник уже отдал."""
        parts = []
        if track.get("album"):
            parts.append(str(track["album"]))
        if track.get("year"):
            parts.append(str(track["year"]))
        if track.get("genre"):
            parts.append(str(track["genre"]))
        return "  •  ".join(parts)

    def _bind_row_tooltips(self, tree, results_getter):
        """Тултип строки списка с метаданными трека (без сетевых запросов)."""
        state = {"row": None, "after_id": None}

        def _cancel():
            if state["after_id"]:
                try:
                    self.root.after_cancel(state["after_id"])
                except Exception:
                    pass
                state["after_id"] = None

        def motion(event):
            row = tree.identify_row(event.y)
            if row == state["row"]:
                return
            _cancel()
            state["row"] = row
            self._tooltip_hide()
            if row:
                state["after_id"] = self.root.after(
                    500, lambda r=row: self._row_tooltip_show(tree, results_getter, r, state))

        def leave(event):
            _cancel()
            state["row"] = None
            self._tooltip_hide()

        tree.bind("<Motion>", motion)
        tree.bind("<Leave>", leave)

    def _row_tooltip_show(self, tree, results_getter, row, state):
        state["after_id"] = None
        try:
            tags = tree.item(row, "tags") or ()
            idx = int(tags[0])
            track = results_getter()[idx]
        except Exception:
            return
        text = self._track_meta_line(track)
        if not text:
            return
        self._show_tooltip_at(text, tree.winfo_pointerx() + 14, tree.winfo_pointery() + 16)

    def _update_lang_buttons(self):
        active_fg = COLORS["accent_fg"]
        if self.lang == "ru":
            self.lang_ru_btn.configure(bg=COLORS["accent"], fg=active_fg)
            self.lang_en_btn.configure(bg=COLORS["bg_tertiary"], fg=COLORS["fg"])
        else:
            self.lang_en_btn.configure(bg=COLORS["accent"], fg=active_fg)
            self.lang_ru_btn.configure(bg=COLORS["bg_tertiary"], fg=COLORS["fg"])

    def _set_lang(self, lang):
        if self.lang == lang:
            return
        self.lang = lang
        self.config["lang"] = lang
        save_config(self.config)
        self._update_lang_buttons()
        self._rebuild_ui_texts()
        log_info(f"Language changed: {lang}")

    def _rebuild_ui_texts(self):
        # v1.3.32: тексты вкладок — в _tab_texts; на notebook только если
        # страницы сейчас на нём (в Spotify/Nuclear они сняты)
        self._tab_texts.update({"search": self.t("search_tab"), "fav": self.t("fav_tab"),
                                "rec": self.t("rec_tab"), "pl": self.t("pl_tab")})
        if self.notebook.tabs():
            for i, key in enumerate(self._tab_order):
                self.notebook.tab(i, text=self._tab_texts[key])
        self.limit_label.configure(text=self.t("limit"))
        self.meta_label.configure(text=self.t("meta"))
        # Плейсхолдер обновляем, но НЕ стираем введённый пользователем запрос
        placeholder = self.t("search_placeholder")
        current = self.search_var.get()
        if not current.strip() or current == self._last_placeholder:
            self.search_entry.delete(0, tk.END)
            self.search_entry.insert(0, placeholder)
            self.search_entry.configure(fg=COLORS["fg_secondary"])
        self._last_placeholder = placeholder
        self.tree.heading("#", text=self.t("col_num"))
        self.tree.heading("artist", text=self.t("col_artist"))
        self.tree.heading("title", text=self.t("col_title"))
        self.tree.heading("duration", text=self.t("col_dur"))
        self.tree.heading("src", text=self.t("col_src"))
        self.tree.heading("fav", text=self.t("col_fav"))
        self.fav_tree.heading("#", text=self.t("col_num"))
        self.fav_tree.heading("artist", text=self.t("col_artist"))
        self.fav_tree.heading("title", text=self.t("col_title"))
        self.fav_tree.heading("duration", text=self.t("col_dur"))
        self.fav_tree.heading("src", text=self.t("col_src"))
        self.fav_count_label.configure(text=self.t("fav_count", len(self.fav_mgr.get_all())))
        # Лента рекомендаций (v1.3.21): вкладка, фильтры, столбец «Почему» и строки
        self._tab_texts["rec"] = self.t("rec_tab")
        self.rec_genre_label.configure(text=self.t("rec_genre"))
        self.rec_time_label.configure(text=self.t("rec_time"))
        self.rec_genre_box.configure(values=self._genre_values())
        self.rec_genre_var.set(self._genre_label(self.feed_genre))
        self.rec_time_box.configure(values=self._time_values())
        self.rec_time_var.set(self._time_label(self.feed_time))
        self.rec_tree.heading("reason", text=self.t("rec_col_reason"))
        self._render_feed_rows()
        if self._feed_results:
            self.rec_count_label.configure(text=self.t("rec_count", len(self._feed_results)))
        elif self._feed_loaded:
            self.rec_count_label.configure(text=self.t("rec_empty"))
        self.feed_context.entryconfigure(0, label=self.t("context_play"))
        self.feed_context.entryconfigure(1, label=self.t("context_add"))
        self.feed_context.entryconfigure(2, label=self.t("context_artist"))
        self.feed_context.entryconfigure(3, label=self.t("info"))
        self.feed_context.entryconfigure(4, label=self.t("context_copy"))  # v1.3.29
        # Тултипы обновлять не нужно — текст берётся из ключа в момент наведения
        self.search_context.entryconfigure(0, label=self.t("context_add"))
        self.search_context.entryconfigure(1, label=self.t("context_play"))
        self.search_context.entryconfigure(2, label=self.t("context_artist"))
        self.search_context.entryconfigure(3, label=self.t("info"))
        self.search_context.entryconfigure(4, label=self.t("context_copy"))  # v1.3.29
        self.fav_context.entryconfigure(0, label=self.t("context_play"))
        self.fav_context.entryconfigure(1, label=self.t("context_remove"))
        self.fav_context.entryconfigure(2, label=self.t("context_artist"))
        self.fav_context.entryconfigure(3, label=self.t("info"))
        self.fav_context.entryconfigure(4, label=self.t("context_copy"))  # v1.3.29
        # v1.3.32: подписи навигации сайдбара Spotify и заголовок Очереди
        for _nav_key, _nav_btn in getattr(self, "sp_nav", {}).items():
            _nav_btn.configure(text=self._nav_label(_nav_key))
        if getattr(self, "queue_head", None) is not None:
            self.queue_head.configure(text=self.t("queue_title"))
        # v1.3.29: меню трека плейлиста тоже пятипунктовое
        try:
            self.pl_context.entryconfigure(0, label=self.t("pl_ctx_play"))
            self.pl_context.entryconfigure(1, label=self.t("pl_ctx_fav"))
            self.pl_context.entryconfigure(2, label=self.t("pl_ctx_remove"))
            self.pl_context.entryconfigure(3, label=self.t("pl_ctx_info"))
            self.pl_context.entryconfigure(4, label=self.t("context_copy"))
        except Exception:
            pass
        # Карточка метаданных: перерисовать на текущем языке (без перекачки обложки)
        if getattr(self, "_last_meta", None):
            self._apply_metadata(self._last_meta, with_cover=False)
        # Панель текста песни: подписи на текущем языке
        if self._lyrics_open and self.lyrics_panel is not None:
            try:
                self.lyrics_panel.refresh_texts()
            except tk.TclError:
                pass
        # Эквалайзер: подписи пресетов локализованы
        self.refresh_eq_combo()
        if not self.player.is_playing and not self.player.is_paused:
            if self._resume_pending:
                # ⏵ карточка возобновления не должна затираться «Ничего не играет»
                last = self.config.get("playback", {}).get("last", {}).get("track", {})
                self.track_label.configure(text=self.t("resume_card", str(last.get("title", ""))[:70]))
            else:
                self.track_label.configure(text=self.t("nothing_playing"))
            self.artist_label.configure(text=self.t("dash"))
            self.status_label.configure(text=self.t("ready"))

    def _make_placeholder_photo(self, size):
        """Заглушка обложки в цвете темы (PhotoImage — только в главном потоке)."""
        try:
            hexc = COLORS["bg_tertiary"].lstrip("#")
            rgb = tuple(int(hexc[i:i + 2], 16) for i in (0, 2, 4))
            img = Image.new("RGB", (size, size), color=rgb)
            return ImageTk.PhotoImage(img)
        except Exception as e:
            log_error("Cover placeholder", e)
            return None

    def _set_default_cover(self):
        """Заглушка в цвете темы. Вызывается при старте, при остановке и при смене темы,
        пока не появилась настоящая обложка (_cover_is_real)."""
        photo = self._make_placeholder_photo(COVER_SIZE)
        if photo:
            self.cover_photo = photo
            self.cover_label.configure(image=self.cover_photo)

    def _set_source_badge(self, source, active=True):
        """Бейдж источника в карточке метаданных (цвет — фирменный цвет сервиса).
        Последнее состояние запоминается — смена темы перекрашивает бейдж."""
        self._badge_state = (source or "", active)
        if not source:
            self.meta_src_label.configure(text="", bg=COLORS["bg_secondary"])
            return
        name, bg, fg = src_badges().get(source, (source.upper(), COLORS["bg_tertiary"], COLORS["fg_secondary"]))
        if not active:
            bg, fg = COLORS["bg_tertiary"], COLORS["fg_secondary"]
        self.meta_src_label.configure(text=name, bg=bg, fg=fg)

    def _artist_line(self, track):
        """Строка «Исполнитель • Жанр» без пустых кусков."""
        parts = [track.get("artist", "")]
        if track.get("genre"):
            parts.append(str(track["genre"]))
        return "  •  ".join(p for p in parts if p) or self.t("dash")

    def _on_search_focus(self, focused):
        placeholder = self._last_placeholder
        if focused:
            if self.search_entry.get() == placeholder:
                self.search_entry.delete(0, tk.END)
                self.search_entry.configure(fg=COLORS["fg"])
        else:
            if not self.search_entry.get().strip():
                self.search_entry.insert(0, placeholder)
                self.search_entry.configure(fg=COLORS["fg_secondary"])

    def _on_search_change(self, *args):
        if self._search_after_id:
            self.root.after_cancel(self._search_after_id)
        q = self.search_var.get().strip()
        if len(q) >= 3 and q != self._last_placeholder:
            self._search_after_id = self.root.after(600, self.do_search)

    def _on_source_change(self, event=None):
        """Рамка поля поиска подсвечивается ФИРМЕННЫМ цветом сервиса —
        он не зависит от темы (бренд есть бренд)."""
        src = self.source_var.get()
        color = BRAND_COLORS.get(src.lower(), COLORS["accent"])
        self.search_entry.configure(highlightcolor=color)
        log_info(f"Audio source: {src}")

    def _on_meta_source_change(self, event=None):
        name = self.meta_source_var.get()
        mapping = {self.t("meta_auto"): "auto", "Deezer": "deezer", "iTunes": "itunes",
                   "MusicBrainz": "musicbrainz", self.t("meta_off"): "off"}
        val = mapping.get(name, "auto")
        self._meta_source_key = val
        self.config.setdefault("metadata", {})["source"] = val
        save_config(self.config)
        log_info(f"Metadata source: {name}")

    def _get_limit(self):
        try:
            lim = int(self.limit_var.get().strip())
            return max(1, min(100, lim))
        except:
            return 15

    def _on_progress_click(self, ratio):
        pos, dur = self.player.get_progress()
        if dur > 0:
            new_pos = ratio * dur
            self.player.seek(new_pos)
            # Мгновенная синхронизация UI
            self.progress_bar.set_value(ratio)
            self.progress_label.configure(text=self._fmt_time(new_pos) + " / " + self._fmt_time(dur))
            self.status_label.configure(text=f"➤ {self._fmt_time(new_pos)}")
            self.root.after(1000, lambda: self._restore_status())

    def _fmt_time(self, sec):
        s = int(sec)
        return f"{s//60}:{s%60:02d}"

    # ============================================================
    # FAVORITES
    # ============================================================
    def refresh_favorites(self):
        for item in self.fav_tree.get_children():
            self.fav_tree.delete(item)
        tracks = self.fav_mgr.get_all()
        self._fav_results = tracks
        lbl_map = SOURCE_LABELS
        for i, t in enumerate(tracks, 1):
            lbl = lbl_map.get(t.get("source", ""), "?")
            # .get() вместо прямых индексаций: запись без какого-то поля
            # (старый JSON/ручная правка) не должна ронять всю вкладку
            artist = str(t.get("artist") or "Unknown")
            title = str(t.get("title") or "Unknown")
            dur = str(t.get("duration_str") or "0:00")
            self.fav_tree.insert("", tk.END, values=(i, artist, title, dur, lbl),
                                 tags=(str(i-1), "even" if (i-1) % 2 == 0 else "odd"))
        self.fav_count_label.configure(text=self.t("fav_count", len(tracks)))
        # Не затираем статус «Сейчас играет» / «Добавлено: ...» при воспроизведении
        if not (self.player.is_playing or self.player.is_paused):
            sc_ok = self.t("status_ok") if self.sc_api.client_id else self.t("status_no")
            self.status_label.configure(
                text=f"SC:{sc_ok} BC:OK YT:OK DZ:OK iT:OK AU:OK HT:OK CC:OK | Meta:ON | ♥:{len(tracks)} | ✨:{len(self._feed_results)} | Cache:{get_cache_size_mb()}MB"
            )
        self._highlight_playing()

    def _on_tree_click(self, event):
        region = self.tree.identify_region(event.x, event.y)
        if region != "cell":
            return
        col = self.tree.identify_column(event.x)
        # Tcl 9 может возвращать "6" вместо "#6"
        if col not in ("#6", "6"):
            return
        row = self.tree.identify_row(event.y)
        if not row:
            return
        self.tree.selection_set(row)
        idx = int(self.tree.item(row).get("tags", ["0"])[0])
        if idx < 0 or idx >= len(self.current_results):
            return
        track = self.current_results[idx]
        if self.fav_mgr.is_favorite(track):
            if self.fav_mgr.remove_by_track(track):
                self.tree.set(row, "fav", FA["fav_remove"])
                self.status_label.configure(text=self.t("fav_removed", track['title'][:30] + "..."))
                self.refresh_favorites()
        else:
            if self.fav_mgr.add(track):
                self.tree.set(row, "fav", FA["fav_add"])
                self.status_label.configure(text=self.t("fav_added", track['title'][:30] + "..."))
                self.refresh_favorites()
            else:
                self.status_label.configure(text=self.t("fav_already", track['title'][:30] + "..."))

    def _show_search_context(self, event):
        row = self.tree.identify_row(event.y)
        if row:
            self.tree.selection_set(row)
            idx = int(self.tree.item(row).get("tags", ["0"])[0])
            track = self.current_results[idx] if 0 <= idx < len(self.current_results) else None
            if track and self.fav_mgr.is_favorite(track):
                self.search_context.entryconfigure(0, label=self.t("context_remove"))
            else:
                self.search_context.entryconfigure(0, label=self.t("context_add"))
            self.search_context.post(event.x_root, event.y_root)

    def _add_selected_to_fav(self):
        sel = self.tree.selection()
        if not sel:
            return
        idx = int(self.tree.item(sel[0]).get("tags", ["0"])[0])
        if idx < 0 or idx >= len(self.current_results):
            return
        track = self.current_results[idx]
        if self.fav_mgr.is_favorite(track):
            if self.fav_mgr.remove_by_track(track):
                self.tree.set(sel[0], "fav", FA["fav_remove"])
                self.status_label.configure(text=self.t("fav_removed", track['title'][:30] + "..."))
                self.refresh_favorites()
        else:
            if self.fav_mgr.add(track):
                self.tree.set(sel[0], "fav", FA["fav_add"])
                self.status_label.configure(text=self.t("fav_added", track['title'][:30] + "..."))
                self.refresh_favorites()

    def _play_selected_search(self):
        self._on_track_double_click()

    def play_all_favorites(self):
        tracks = self.fav_mgr.get_all()
        if not tracks:
            self.status_label.configure(text=self.t("fav_empty"))
            return
        self.current_results = tracks
        self.playlist_context = "favorites"
        self._failed_keys.clear()
        self.play_track(0)

    def _on_fav_double_click(self, event=None):
        sel = self.fav_tree.selection()
        if not sel:
            return
        idx = int(self.fav_tree.item(sel[0]).get("tags", ["0"])[0])
        tracks = self._fav_results if self._fav_results else self.fav_mgr.get_all()
        self.current_results = tracks
        self.playlist_context = "favorites"
        self._failed_keys.clear()
        self.play_track(idx)

    def remove_selected_favorite(self):
        sel = self.fav_tree.selection()
        if not sel:
            return
        idx = int(self.fav_tree.item(sel[0]).get("tags", ["0"])[0])
        tracks = self._fav_results or self.fav_mgr.get_all()
        title = tracks[idx]["title"][:30] if 0 <= idx < len(tracks) else ""
        if self.fav_mgr.remove(idx):
            self.refresh_favorites()
            self._refresh_search_hearts()
            self.status_label.configure(text=self.t("fav_removed", title + "..." if title else ""))

    def _refresh_search_hearts(self):
        for item in self.tree.get_children():
            tags = self.tree.item(item, "tags")
            if tags:
                try:
                    idx = int(tags[0])
                    if 0 <= idx < len(self.current_results):
                        heart = FA["fav_add"] if self.fav_mgr.is_favorite(self.current_results[idx]) else FA["fav_remove"]
                        self.tree.set(item, "fav", heart)
                except:
                    pass

    def _track_key_of_item(self, obj):
        """Ключ для подсветки: в дереве плейлиста лежат ПУНКТЫ (artist/title/
        matched), а не треки — ключ берём из подобранного трека."""
        if isinstance(obj, dict) and obj.get("matched") and not obj.get("source"):
            return self._track_key(obj["matched"])
        if isinstance(obj, dict) and obj.get("local_path") and not obj.get("source"):
            return self._track_key({"source": "local", "id": "local:" + os.path.basename(obj["local_path"])})
        return self._track_key(obj)

    def _highlight_playing(self):
        """Подсвечивает играющий трек в деревьях поиска и избранного.
        Сохраняет зебру-тег строки (цвет фона чётных строк)."""
        playing_key = None
        if self.player.is_playing and 0 <= self.current_track_idx < len(self.current_results):
            playing_key = self._track_key(self.current_results[self.current_track_idx])
        extra = []
        st = getattr(self, "_artist_win", None)
        if st and st.get("window") is not None:
            try:
                if st["window"].winfo_exists():
                    extra.append((st["tree"], st.get("tracks") or []))
            except Exception:
                pass
        for tree, results in ((self.tree, self.current_results), (self.fav_tree, self._fav_results),
                              (self.rec_tree, self._feed_results),
                              (self.pl_track_tree, self._pl_entries)) + tuple(extra):
            try:
                tree.tag_configure("playing", foreground=COLORS["accent"])
                for item in tree.get_children():
                    tags = tree.item(item, "tags") or ()
                    if not tags:
                        continue
                    data_idx = tags[0]
                    try:
                        tr = results[int(data_idx)]
                        is_playing = playing_key is not None and self._track_key_of_item(tr) == playing_key
                    except Exception:
                        is_playing = False
                    zebra = "even" if int(data_idx) % 2 == 0 else "odd"
                    new_tags = (str(data_idx), zebra) + (("playing",) if is_playing else ())
                    if tuple(tags) != new_tags:
                        tree.item(item, tags=new_tags)
            except Exception:
                continue
        # v1.3.32: панель Очереди (Nuclear) перерисовывается вместе с подсветкой —
        # единая точка «список/позиция изменились»
        self._refresh_queue_panel()

    def clear_favorites(self):
        if not self.fav_mgr.get_all():
            return
        if messagebox.askyesno(self.t("confirm_title"), self.t("confirm_clear")):
            self.fav_mgr.clear()
            self.refresh_favorites()
            self._refresh_search_hearts()
            self.status_label.configure(text=self.t("fav_cleared"))

    # ============================================================
    # ПЛЕЙЛИСТЫ (v1.3.28): импорт из сервисов (YouTube/Spotify/Deezer),
    # файлов (M3U/PLS/XSPF/CSV/TXT/JSON) и вставленного текста; подбор
    # треков в источниках плеера идёт в фоне, matched-треки играются
    # как обычная очередь. Локальные mp3 из M3U/XSPF играются напрямую.
    # ============================================================
    def refresh_playlists(self):
        """Перестраивает левый список плейлистов + правую таблицу треков."""
        for item in self.pl_tree.get_children():
            self.pl_tree.delete(item)
        lists = self.pl_mgr.get_all()
        for i, p in enumerate(lists):
            self.pl_tree.insert("", tk.END, values=(p["name"], len(p["entries"])),
                                tags=(p["id"], "even" if i % 2 == 0 else "odd"))
            if p["id"] == self._pl_selected_id:
                self.pl_tree.selection_set(self.pl_tree.get_children()[-1])
        if self._pl_selected_id and not any(p["id"] == self._pl_selected_id for p in lists):
            self._pl_selected_id = None
        self.pl_count_label.configure(text=self.t("pl_count", len(lists)))
        self._refresh_pl_tracks()
        # Статус-бар: счётчик плейлистов рядом с ♥/✨, если не играет музыка
        # (status_label создаётся позже вкладки — на ранних вызовах пропускаем)
        sl = getattr(self, "status_label", None)
        if sl is not None and not (self.player.is_playing or self.player.is_paused):
            sc_ok = self.t("status_ok") if self.sc_api.client_id else self.t("status_no")
            sl.configure(
                text=f"SC:{sc_ok} BC:OK YT:OK DZ:OK iT:OK AU:OK HT:OK CC:OK | Meta:ON | "
                     f"♥:{len(self.fav_mgr.get_all())} | ♫:{len(lists)} | ✨:{len(self._feed_results)} | "
                     f"Cache:{get_cache_size_mb()}MB"
            )

    def _pl_selected_playlist(self):
        """Плейлист, выбранный в левом списке (копия), или None."""
        if not self._pl_selected_id:
            return None
        return self.pl_mgr.get(self._pl_selected_id)

    def _pl_status_text(self, entry):
        """Подпись в колонке «статус»: что с пунктом плейлиста."""
        if entry.get("stream"):
            return self.t("pl_stream")
        if entry.get("local_path"):
            return self.t("pl_status_local")
        m = entry.get("matched")
        if m and m.get("source"):
            return self.t("pl_status_found", SOURCE_LABELS.get(m.get("source"), m.get("source")))
        return self.t("pl_status_none")

    def _refresh_pl_tracks(self):
        for item in self.pl_track_tree.get_children():
            self.pl_track_tree.delete(item)
        pl = self._pl_selected_playlist()
        if not pl:
            self._pl_entries = []
            self.pl_tracks_count_label.configure(text=self.t("pl_empty"))
            return
        self._pl_entries = pl["entries"]
        matched_n = 0
        for i, e in enumerate(pl["entries"], 1):
            m = e.get("matched") or {}
            artist = str(e.get("artist") or (m.get("artist") if m else "") or "Unknown")
            title = str(e.get("title") or (m.get("title") if m else "") or "Unknown")
            dur = str(e.get("duration_str") or (m.get("duration_str") if m else "") or "0:00")
            if m:
                matched_n += 1
            tags = (str(i - 1), "even" if (i - 1) % 2 == 0 else "odd")
            if not m and not e.get("local_path") and not e.get("stream"):
                tags += ("missed",)
            self.pl_track_tree.insert("", tk.END, values=(i, artist, title, dur,
                                                          self._pl_status_text(e)), tags=tags)
        self.pl_tracks_count_label.configure(text=self.t("pl_tracks", len(pl["entries"]), matched_n))
        self._highlight_playing()

    def _on_pl_list_select(self, event=None):
        sel = self.pl_tree.selection()
        if not sel:
            return
        tags = self.pl_tree.item(sel[0]).get("tags") or []
        if tags:
            self._pl_selected_id = tags[0]
            self._refresh_pl_tracks()

    def _show_pl_list_context(self, event):
        row = self.pl_tree.identify_row(event.y)
        if row:
            self.pl_tree.selection_set(row)
            self._on_pl_list_select()
            self.pl_list_context.post(event.x_root, event.y_root)

    def _show_pl_track_context(self, event):
        row = self.pl_track_tree.identify_row(event.y)
        if row:
            self.pl_track_tree.selection_set(row)
            self.pl_context.post(event.x_root, event.y_root)

    # ---------- импорт ----------

    def _open_pl_import_dialog(self):
        win = tk.Toplevel(self.root)
        win.title(self.t("pl_dlg_title"))
        win.configure(bg=COLORS["bg"])
        win.transient(self.root)
        win.resizable(False, False)
        self._dialog_themed = []
        dlg = lambda w, **spec: self._dialog_themed.append((w, spec)) or w
        win.bind("<Destroy>", lambda e: setattr(self, "_dialog_themed", []) if e.widget is win else None)

        file_var = tk.StringVar()
        url_var = tk.StringVar()

        dlg(tk.Label(win, text=self.t("pl_dlg_url_lbl"), bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                     font=(self.ui_family, 9), anchor="w"),
            bg="bg", fg="fg_secondary").pack(fill="x", padx=16, pady=(14, 2))
        url_entry = dlg(tk.Entry(win, textvariable=url_var, bg=COLORS["bg_tertiary"], fg=COLORS["fg"],
                          insertbackground=COLORS["fg"], font=(self.ui_family, 10), relief=tk.FLAT,
                          highlightthickness=1, highlightcolor=COLORS["accent"],
                          highlightbackground=COLORS["border"]),
                        bg="bg_tertiary", fg="fg", insertbackground="fg",
                        highlightbackground="border")
        url_entry.pack(fill="x", padx=16, ipady=4)

        dlg(tk.Label(win, text=self.t("pl_dlg_file_lbl"), bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                     font=(self.ui_family, 9), anchor="w"),
            bg="bg", fg="fg_secondary").pack(fill="x", padx=16, pady=(10, 2))
        frow = dlg(tk.Frame(win, bg=COLORS["bg"]), bg="bg")
        frow.pack(fill="x", padx=16)
        file_lbl = dlg(tk.Label(frow, text="", bg=COLORS["bg"], fg=COLORS["fg"],
                     font=(self.ui_family, 9), anchor="w"),
                     bg="bg", fg="fg")
        file_lbl.pack(side=tk.LEFT, fill=tk.X, expand=True)

        def pick_file():
            p = filedialog.askopenfilename(
                title=self.t("pl_dlg_file_btn"),
                filetypes=[("Playlists", "*.m3u *.m3u8 *.pls *.xspf *.csv *.txt *.json"),
                           ("All files", "*.*")])
            if p:
                file_var.set(p)
                file_lbl.configure(text=os.path.basename(p))
        self._make_fa_btn(frow, self.t("pl_dlg_file_btn"), pick_file,
                          font=(self.ui_family, 9)).pack(side=tk.RIGHT)

        dlg(tk.Label(win, text=self.t("pl_dlg_text_lbl"), bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                     font=(self.ui_family, 9), anchor="w"),
            bg="bg", fg="fg_secondary").pack(fill="x", padx=16, pady=(10, 2))
        text_box = dlg(tk.Text(win, width=64, height=8, bg=COLORS["bg_tertiary"], fg=COLORS["fg"],
                       insertbackground=COLORS["fg"], font=(self.ui_family, 9), relief=tk.FLAT,
                       highlightthickness=1, highlightcolor=COLORS["accent"],
                       highlightbackground=COLORS["border"], wrap="word"),
                       bg="bg_tertiary", fg="fg", insertbackground="fg", highlightbackground="border")
        text_box.pack(fill="x", padx=16)

        dlg(tk.Label(win, text=self.t("pl_dlg_hint"), bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                     font=(self.ui_family, 8), anchor="w", justify=tk.LEFT, wraplength=560),
            bg="bg", fg="fg_secondary").pack(fill="x", padx=16, pady=(8, 0))

        status_lbl = dlg(tk.Label(win, text="", bg=COLORS["bg"], fg=COLORS["accent"],
                       font=(self.ui_family, 9), anchor="w", wraplength=560),
                       bg="bg", fg="accent")
        status_lbl.pack(fill="x", padx=16, pady=(6, 0))

        brow = dlg(tk.Frame(win, bg=COLORS["bg"]), bg="bg")
        brow.pack(fill="x", padx=16, pady=(10, 14))

        def do_import():
            path = file_var.get().strip()
            url = url_var.get().strip()
            text = text_box.get("1.0", "end").strip()
            if not path and not url and not text:
                return
            import_btn.configure(state="disabled")
            status_lbl.configure(text=self.t("pl_importing"))
            self.status_label.configure(text=self.t("pl_importing"))

            def worker():
                name, entries, source = (None, [], None)
                try:
                    if path:
                        name, entries, source = pl_from_file(path)
                    elif url:
                        name, entries, source = pl_from_url(url, yt_playlist_fn=self.yt_api.get_playlist)
                    else:
                        name, entries, source = pl_from_text(text)
                except Exception as e:
                    log_error("Playlist import", e)
                    name, entries, source = None, [], None

                def done():
                    import_btn.configure(state="normal")
                    if not entries:
                        msg = self.t("pl_import_fail", (name or "")[:120] or self.t("pl_import_empty"))
                        status_lbl.configure(text=msg)
                        self.status_label.configure(text=msg)
                        return
                    pl_id = self.pl_mgr.create(name, entries, source=source or "manual",
                                               source_url=url if url else "")
                    if not pl_id:
                        status_lbl.configure(text=self.t("pl_import_fail", self.t("pl_import_empty")))
                        return
                    self._pl_selected_id = pl_id
                    self.refresh_playlists()
                    self._highlight_playing()
                    msg = self.t("pl_import_ok", str(name)[:60], len(entries))
                    status_lbl.configure(text=msg)
                    self.status_label.configure(text=msg)
                    win.after(1200, win.destroy)
                self._ui(done)
            threading.Thread(target=worker, daemon=True).start()

        import_btn = self._make_fa_btn(brow, self.t("pl_dlg_import"), do_import,
                                       font=(self.ui_family, 10), accent=True)
        import_btn.pack(side=tk.RIGHT)
        self._make_fa_btn(brow, self.t("pl_dlg_cancel"), win.destroy,
                          font=(self.ui_family, 10)).pack(side=tk.RIGHT, padx=(0, 8))

        # живая тема/локализация у диалога уже подключены через _dialog_themed
        win.update_idletasks()
        try:
            x = self.root.winfo_rootx() + (self.root.winfo_width() - win.winfo_width()) // 2
            y = self.root.winfo_rooty() + (self.root.winfo_height() - win.winfo_height()) // 2
            win.geometry(f"+{max(0, x)}+{max(0, y)}")
        except Exception:
            pass
        url_entry.focus_set()

    # ---------- подбор треков (матчинг) ----------

    def _pl_toggle_match(self):
        if self._pl_matching:
            # Финальное сообщение покажет _pl_match_finished — «Подбор остановлен»
            self._pl_match_cancel = True
            return
        pl = self._pl_selected_playlist()
        if not pl:
            self.status_label.configure(text=self.t("pl_no_sel"))
            return
        self._pl_match_seq += 1
        seq = self._pl_match_seq
        self._pl_matching = True
        self._pl_match_cancel = False
        self.pl_match_btn.configure(text=self.t("pl_stop"))
        self.status_label.configure(text=self.t("pl_match_start"))
        threading.Thread(target=self._pl_match_worker, args=(pl["id"], seq), daemon=True).start()

    def _pl_match_worker(self, pl_id, seq):
        """Фоновый подбор: по одному пункту, ход прогресса — через _ui().
        Отмена (кнопка «Стоп»/импорт нового плейлиста) — между треками.
        Не найденные пункты запоминаются в failed — без этого ненайденный
        трек выбирался бы бесконечно (зацикливание воркера на одном пункте)."""
        total, done, found = 0, 0, 0
        failed = set()
        try:
            while True:
                if self._pl_match_cancel or seq != self._pl_match_seq:
                    break
                p = self.pl_mgr.get(pl_id)
                if not p:
                    break
                target = next((i for i, e in enumerate(p["entries"])
                               if not e.get("matched") and not e.get("local_path")
                               and not e.get("stream") and i not in failed), None)
                if target is None:
                    break
                e = p["entries"][target]
                total = len(p["entries"])
                matched = pl_match_entry(e, yt_api=self.yt_api, dz_api=self.dz_api,
                                         au_api=self.au_api, hh_api=self.hh_api)
                if self._pl_match_cancel or seq != self._pl_match_seq:
                    break
                if matched:
                    self.pl_mgr.set_matched(pl_id, target, matched)
                    found += 1
                else:
                    failed.add(target)
                done += 1
                cur = matched or e
                self._ui(lambda d=done, t=total, c=cur: (
                    self.status_label.configure(
                        text=self.t("pl_match_progress", d, t, str(c.get("title", ""))[:40])),
                    self._refresh_pl_tracks() if self._pl_selected_id == pl_id else None))
        finally:
            self._ui(lambda f=found, d=done: self._pl_match_finished(f, d, seq))

    def _pl_match_finished(self, found, done, seq):
        if seq != self._pl_match_seq:
            return
        stopped = self._pl_match_cancel
        self._pl_matching = False
        self._pl_match_cancel = False
        self.pl_match_btn.configure(text=self.t("pl_match"))
        self._refresh_pl_tracks()
        if stopped:
            self.status_label.configure(text=self.t("pl_match_stopped", found, done))
        else:
            self.status_label.configure(text=self.t("pl_match_done", found, done))
        self._highlight_playing()

    # ---------- воспроизведение ----------

    def _pl_playable_track(self, entry):
        """Пункт плейлиста -> трек, который умеет играть _play_track_worker:
        matched-трек / локальный файл / интернет-стрим. None = играть нельзя."""
        if entry.get("matched"):
            m = entry["matched"]
            if m.get("source") in SOURCE_KEYS and m.get("id"):
                return m
        if entry.get("local_path"):
            p = entry["local_path"]
            if os.path.exists(p):
                return {"id": "local:" + os.path.basename(p), "source": "local",
                        "url": p, "title": entry.get("title") or os.path.basename(p),
                        "artist": entry.get("artist") or "Unknown",
                        "duration": entry.get("duration", 0),
                        "duration_str": entry.get("duration_str") or "0:00",
                        "artwork_url": ""}
        if entry.get("stream") and entry.get("origin_url"):
            return {"id": "stream:" + entry["origin_url"][:80], "source": "stream",
                    "url": entry["origin_url"], "title": entry.get("title") or "Stream",
                    "artist": entry.get("artist") or "Unknown",
                    "duration": 0, "duration_str": "0:00", "artwork_url": ""}
        return None

    def play_selected_playlist(self):
        pl = self._pl_selected_playlist()
        if not pl:
            self.status_label.configure(text=self.t("pl_no_sel"))
            return
        tracks = [t for e in pl["entries"] if (t := self._pl_playable_track(e))]
        if not tracks:
            self.status_label.configure(text=self.t("pl_no_matched"))
            return
        unmatched = len(pl["entries"]) - len(tracks)
        self.current_results = tracks
        self.playlist_context = "search"
        self.current_track_idx = -1
        self._failed_keys.clear()
        self.play_track(0)
        self.status_label.configure(text=self.t("pl_play_ok", pl["name"][:40], len(tracks), unmatched))

    def _on_pl_track_double_click(self, event=None):
        sel = self.pl_track_tree.selection()
        if not sel:
            return
        tags = self.pl_track_tree.item(sel[0]).get("tags") or ["0"]
        idx = int(tags[0])
        pl = self._pl_selected_playlist()
        if not pl or not (0 <= idx < len(pl["entries"])):
            return
        entry = pl["entries"][idx]
        track = self._pl_playable_track(entry)
        if track:
            # Очередь = весь плейлист, старт с выбранного пункта
            tracks = [t for e in pl["entries"] if (t := self._pl_playable_track(e))]
            start = next((i for i, t in enumerate(tracks)
                          if self._track_key(t) == self._track_key(track)), 0)
            self.current_results = tracks
            self.playlist_context = "search"
            self._failed_keys.clear()
            self.play_track(start)
            return
        # Не подобран — подбираем этот трек прямо сейчас и играем.
        # Свой счётчик поколений: не трогаем _pl_match_seq, чтобы не отменить
        #/не подвесить фоновый пакетный подбор (кнопка «Стоп» остаётся честной).
        self.status_label.configure(text=self.t("pl_auto_match", entry.get("title", "")[:40]))
        self._pl_auto_seq += 1
        seq = self._pl_auto_seq

        def worker():
            matched = pl_match_entry(entry, yt_api=self.yt_api, dz_api=self.dz_api,
                                     au_api=self.au_api, hh_api=self.hh_api)
            def done():
                # v1.3.30-фикс: сравниваем со СВОИМ счётчиком. Раньше seq брался
                # из _pl_auto_seq, а проверялся против _pl_match_seq (пакетный
                # подбор) — на свежем запуске они не равны, done() всегда
                # выходил по return: найденный трек отбрасывался, двойной клик
                # по неподобранному пункту «подбирает» вечно и не играет.
                if seq != self._pl_auto_seq:
                    return
                if matched:
                    self.pl_mgr.set_matched(pl["id"], idx, matched)
                    self._refresh_pl_tracks()
                    fresh = self._pl_playable_track({"**": None, **entry, "matched": matched})
                    if fresh:
                        self.current_results = [fresh]
                        self.playlist_context = "search"
                        self._failed_keys.clear()
                        self.play_track(0)
                        return
                self.status_label.configure(
                    text=self.t("pl_auto_match_fail", entry.get("title", "")[:40]))
            self._ui(done)
        threading.Thread(target=worker, daemon=True).start()

    # ---------- действия с треком плейлиста ----------

    def _pl_add_track_to_fav(self):
        sel = self.pl_track_tree.selection()
        if not sel:
            return
        tags = self.pl_track_tree.item(sel[0]).get("tags") or ["0"]
        idx = int(tags[0])
        pl = self._pl_selected_playlist()
        if not pl or not (0 <= idx < len(pl["entries"])):
            return
        entry = pl["entries"][idx]
        track = self._pl_playable_track(entry)
        if not track or track.get("source") in ("local", "stream"):
            self.status_label.configure(text=self.t("pl_no_matched"))
            return
        if self.fav_mgr.add(track):
            self.status_label.configure(text=self.t("pl_added_fav", track.get("title", "")[:30] + "..."))
            self.refresh_favorites()
            self._refresh_search_hearts()

    def _pl_remove_track(self):
        sel = self.pl_track_tree.selection()
        if not sel:
            return
        tags = self.pl_track_tree.item(sel[0]).get("tags") or ["0"]
        idx = int(tags[0])
        pl = self._pl_selected_playlist()
        if not pl or not (0 <= idx < len(pl["entries"])):
            return
        title = pl["entries"][idx].get("title", "")
        if self.pl_mgr.remove_entry(pl["id"], idx):
            self._refresh_pl_tracks()
            for item in self.pl_tree.get_children():
                tg = self.pl_tree.item(item, "tags")
                if tg and tg[0] == pl["id"]:
                    vals = list(self.pl_tree.item(item, "values"))
                    vals[1] = len(pl["entries"])
                    self.pl_tree.item(item, values=vals)
            self.status_label.configure(text=self.t("pl_removed", title[:30] + "..."))

    def _show_info_from_playlist(self):
        """«О треке» для подобранного пункта плейлиста (как ПКМ в поиске)."""
        sel = self.pl_track_tree.selection()
        if not sel:
            return
        tags = self.pl_track_tree.item(sel[0]).get("tags") or ["0"]
        idx = int(tags[0])
        pl = self._pl_selected_playlist()
        if not pl or not (0 <= idx < len(pl["entries"])):
            return
        track = self._pl_playable_track(pl["entries"][idx])
        if track:
            self._show_track_info(track)

    # ---------- удаление и экспорт ----------

    def _pl_delete_selected(self):
        pl = self._pl_selected_playlist()
        if not pl:
            self.status_label.configure(text=self.t("pl_no_sel"))
            return
        if messagebox.askyesno(self.t("confirm_title"), self.t("pl_del_confirm", pl["name"][:40])):
            self.pl_mgr.delete(pl["id"])
            self._pl_selected_id = None
            self.refresh_playlists()

    def _pl_export_dialog(self, fmt="m3u"):
        pl = self._pl_selected_playlist()
        if not pl:
            self.status_label.configure(text=self.t("pl_no_sel"))
            return
        exts = {"m3u": [("M3U", "*.m3u"), ("All files", "*.*")],
                "txt": [("TXT", "*.txt"), ("All files", "*.*")],
                "json": [("JSON", "*.json"), ("All files", "*.*")]}
        safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", pl["name"])[:60] or "playlist"
        path = filedialog.asksaveasfilename(
            defaultextension=f".{fmt}", initialfile=safe, filetypes=exts[fmt])
        if not path:
            return
        try:
            self._pl_export_file(pl, fmt, path)
            self.status_label.configure(text=self.t("pl_export_ok", os.path.basename(path)))
        except Exception as e:
            log_error("Playlist export", e)
            self.status_label.configure(text=self.t("pl_export_fail", str(e)[:80]))

    def _pl_export_file(self, pl, fmt, path):
        """Плейлист -> файл. m3u: #EXTINF + playable url; txt: 'Artist - Title';
        json: полный экспорт LRed (переносится в другой плейлист/плеер)."""
        if fmt == "m3u":
            lines = ["#EXTM3U"]
            for e in pl["entries"]:
                meta = f"{e.get('artist', '')} - {e.get('title', '')}".strip(" -")
                dur_s = max(0, int(e.get("duration", 0) / 1000)) if e.get("duration") else -1
                lines.append(f"#EXTINF:{dur_s},{meta}")
                if e.get("local_path"):
                    lines.append(e["local_path"])
                elif e.get("stream") and e.get("origin_url"):
                    lines.append(e["origin_url"])
                elif e.get("matched"):
                    m = e["matched"]
                    url = m.get("url") or m.get("preview_url") or \
                        (f"https://www.youtube.com/watch?v={m['id']}" if m.get("source") == "youtube"
                         else f"https://open.spotify.com/track/{m.get('id')}" if m.get("source") == "spotify"
                         else "")
                    lines.append(url or f"# NOT FOUND: {meta}")
                else:
                    lines.append(f"# NOT FOUND: {meta}")
            with open(path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
        elif fmt == "txt":
            lines = [f"{e.get('artist', '')} - {e.get('title', '')}".strip(" -")
                     for e in pl["entries"]]
            with open(path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
        else:
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"name": pl["name"], "source": pl.get("source", ""),
                           "entries": pl["entries"]}, f, indent=1, ensure_ascii=False)


    # ============================================================
    # ЛЕНТА РЕКОМЕНДАЦИЙ (v1.3.21): персональное по избранному +
    # тренды Audius. Сборка — в фоне (GUI не замирает), дедуп и
    # TTL-кэш в recommendations.py (перевкладка не жгут сеть),
    # жанр/период переживают перезапуск (config.feed).
    # ============================================================
    def _genre_values(self):
        """Подписи жанров для комбобокса (ru-локализованные / en-как-в-Audius)."""
        labels = tuple((lbl if self.lang == "ru" else val) for val, lbl in AUDIUS_GENRES)
        return (self.t("rec_genre_all"),) + labels

    def _genre_label(self, value):
        if not value:
            return self.t("rec_genre_all")
        if self.lang == "ru":
            for val, lbl in AUDIUS_GENRES:
                if val == value:
                    return lbl
        return value

    def _genre_value(self, label):
        """Обратная мапка подписи комбобокса в значение Audius."""
        if label == self.t("rec_genre_all"):
            return ""
        for val, lbl in AUDIUS_GENRES:
            if (self.lang == "ru" and lbl == label) or val == label:
                return val
        return ""

    _TIME_KEYS = ("week", "month", "allTime")

    def _time_values(self):
        return tuple(self.t("rec_time_" + (k if k != "allTime" else "all")) for k in self._TIME_KEYS)

    def _time_label(self, value):
        return self.t("rec_time_" + (value if value in ("week", "month") else "all"))

    def _time_value(self, label):
        for k in self._TIME_KEYS:
            if label == self.t("rec_time_" + (k if k != "allTime" else "all")):
                return k
        return "week"

    def _reason_text(self, reason):
        """(ключ-причины, метка) -> локализованный текст столбца «Почему».
        Перевод в момент отрисовки — смена языка переписывает столбец."""
        try:
            key, label = reason
        except Exception:
            return ""
        if key == "similar":
            return self.t("rec_reason_similar", label) if label else self.t("rec_reason_trend")
        if key == "trend":
            return self.t("rec_reason_trend")
        if key == "underground":
            return self.t("rec_reason_underground")
        return ""

    def _feed_seeds_and_exclude(self):
        """Семена ленты (v1.3.22): последние избранные + свежие прослушивания
        из истории — раньше семенами были только избранные, и лента «странно»
        отвечала, когда избранное старое или случайное. Исключения: всё
        избранное И вся история — лента не повторяет то, что уже есть в плеере."""
        favs = self.fav_mgr.get_all()
        hist = self.hist_mgr.get_recent(MAX_SEEDS)
        # Дедуп семян по (source, id): избранные важнее — они осознанный вкус
        seeds, seen = [], set()
        for t in favs[-2:] + hist:
            k = self._track_key(t)
            if k and k not in seen:
                seeds.append(t)
                seen.add(k)
            if len(seeds) >= MAX_SEEDS:
                break
        exclude = {self._track_key(t) for t in favs} | self.hist_mgr.keys()
        exclude.discard(())
        return seeds, exclude

    def _on_tab_changed(self, event=None):
        """Ленивая загрузка: лента собирается при первом открытии вкладки.
        Заодно держит _active_tab_key синхронным с выбором в Default —
        чтобы переход в Spotify/Nuclear показал ту же вкладку."""
        try:
            tab = self.notebook.index(self.notebook.select())
            if 0 <= tab < len(self._tab_order):
                self._active_tab_key = self._tab_order[tab]
        except Exception:
            return
        if tab == 2 and not self._feed_loaded and not self._feed_refreshing:
            self._refresh_feed(manual=False)

    def _refresh_feed_manual(self):
        self._refresh_feed(manual=True)

    def _on_feed_filter_change(self, event=None):
        """Смена жанра/периода = немедленная пересборка (как у кнопки ⟳)."""
        self._refresh_feed(manual=True)

    def _refresh_feed(self, manual=False):
        if self._feed_refreshing or not hasattr(self, "rec_tree"):
            return
        self._feed_refreshing = True
        self._feed_seq += 1
        seq = self._feed_seq
        genre = self._genre_value(self.rec_genre_var.get())
        time_range = self._time_value(self.rec_time_var.get())
        self.feed_genre, self.feed_time = genre, time_range
        self.rec_count_label.configure(text=self.t("rec_loading"))
        seeds, exclude = self._feed_seeds_and_exclude()
        feed = self.rec_feed  # worker не трогает Tk: только API и кэш

        def worker():
            try:
                if manual:
                    tracks = feed.refresh(genre=genre, time_range=time_range,
                                          limit=FEED_LIMIT, seeds=seeds, exclude=exclude)
                else:
                    tracks = feed.get_feed(genre=genre, time_range=time_range,
                                           limit=FEED_LIMIT, seeds=seeds, exclude=exclude)
            except Exception as e:
                log_error("Лента: сборка", e)
                tracks = []
            self._ui(lambda: self._feed_done(tracks, seq))

        threading.Thread(target=worker, daemon=True).start()
        if manual:
            # Выбор жанра/периода переживает перезапуск (config.feed)
            try:
                self.config.setdefault("feed", {})["genre"] = genre
                self.config["feed"]["time"] = time_range
                save_config(self.config)
            except Exception as e:
                log_error("Лента: сохранение фильтра", e)

    def _feed_done(self, tracks, seq):
        """Завершение фона: отрисовка строк. Устаревшие поколения отбрасываются."""
        if seq != self._feed_seq:
            return
        self._feed_refreshing = False
        self._feed_loaded = True
        self._feed_results = list(tracks)
        self._render_feed_rows()
        if self._feed_results:
            self.rec_count_label.configure(text=self.t("rec_count", len(self._feed_results)))
        elif getattr(self.rec_feed, "last_errors", None):
            # v1.3.25: пусто И сеть источников ленты падала — не «пусто вообще»
            self.rec_count_label.configure(text=self.t("rec_empty_net"))
        else:
            self.rec_count_label.configure(text=self.t("rec_empty"))
        # Статус-бар: счётчик ленты (как ♥ у избранного), если не играет музыка
        if not (self.player.is_playing or self.player.is_paused):
            sc_ok = self.t("status_ok") if self.sc_api.client_id else self.t("status_no")
            self.status_label.configure(
                text=f"SC:{sc_ok} BC:OK YT:OK DZ:OK iT:OK AU:OK HT:OK CC:OK | Meta:ON | ♥:{len(self.fav_mgr.get_all())} | ✨:{len(self._feed_results)} | Cache:{get_cache_size_mb()}MB"
            )
        self._highlight_playing()

    def _render_feed_rows(self):
        """Строки ленты из self._feed_results (переиспользуется при смене языка)."""
        try:
            for item in self.rec_tree.get_children():
                self.rec_tree.delete(item)
        except tk.TclError:
            return
        lbl_map = SOURCE_LABELS
        for i, tr in enumerate(self._feed_results, 1):
            lbl = lbl_map.get(tr.get("source", ""), "?")
            reason = self._reason_text(tr.get("reason"))
            self.rec_tree.insert("", tk.END,
                                 values=(i, tr.get("artist", ""), tr.get("title", ""),
                                         tr.get("duration_str", ""), lbl, reason),
                                 tags=(str(i - 1), "even" if (i - 1) % 2 == 0 else "odd"))

    def _on_feed_double_click(self, event=None):
        """Играем пункт ленты: она становится очередью (дальше продолжает
        по ленте, как очередь поиска)."""
        sel = self.rec_tree.selection() if hasattr(self, "rec_tree") else ()
        if not sel:
            return
        try:
            idx = int(self.rec_tree.item(sel[0]).get("tags", ["0"])[0])
        except Exception:
            return
        if not (0 <= idx < len(self._feed_results)):
            return
        self.current_results = list(self._feed_results)
        self.playlist_context = "search"
        self._failed_keys.clear()
        self.play_track(idx)

    def _add_feed_to_fav(self):
        sel = self.rec_tree.selection()
        if not sel:
            return
        try:
            idx = int(self.rec_tree.item(sel[0]).get("tags", ["0"])[0])
        except Exception:
            return
        if not (0 <= idx < len(self._feed_results)):
            return
        track = self._feed_results[idx]
        if self.fav_mgr.add(track):
            self.refresh_favorites()
            self._refresh_search_hearts()
            self.status_label.configure(text=self.t("fav_added", track["title"][:30] + "..."))
        else:
            self.status_label.configure(text=self.t("fav_already", track["title"][:30] + "..."))

    def _show_info_from_feed(self):
        sel = self.rec_tree.selection()
        if not sel:
            return
        try:
            idx = int(self.rec_tree.item(sel[0]).get("tags", ["0"])[0])
        except Exception:
            return
        if 0 <= idx < len(self._feed_results):
            self._show_track_info(self._feed_results[idx])

    def _show_feed_context(self, event):
        row = self.rec_tree.identify_row(event.y)
        if row:
            self.rec_tree.selection_set(row)
            self.feed_context.post(event.x_root, event.y_root)

    def _toggle_repeat(self):
        """🔁 Повтор текущего трека: пока включён, по окончании трек играет
        заново и очередь стоит на месте. Состояние хранится в config.queue."""
        self.repeat_one = not self.repeat_one
        self.config.setdefault("queue", {})["repeat_one"] = self.repeat_one
        save_config(self.config)
        self._apply_repeat_btn()
        self._ui_set_status(self.t("repeat_on") if self.repeat_one else self.t("repeat_off"))
        log_info(f"[PLAY] repeat_one={self.repeat_one}")

    def _apply_repeat_btn(self):
        """Подсветка кнопки 🔁: активная — акцентом темы. Хук в _theme_ui_hooks
        перекрашивает её при смене темы на лету (по состоянию, не как play_btn)."""
        if not hasattr(self, "repeat_btn"):
            return
        if self.repeat_one:
            self.repeat_btn.configure(bg=COLORS["accent"], fg=COLORS["accent_fg"],
                                      activebackground=COLORS["accent_hover"],
                                      activeforeground=COLORS["accent_fg"])
        else:
            self.repeat_btn.configure(bg=COLORS["btn_bg"], fg=COLORS["fg"],
                                      activebackground=COLORS["btn_hover"],
                                      activeforeground=COLORS["fg"])

    # ============================================================
    # 🔀 ПЕРЕМЕШИВАНИЕ ОЧЕРЕДИ (v1.3.29)
    # Кнопка в панели управления рядом с 🔁. Пока включено, переход к
    # следующему треку (⏭ и естественный конец трека) идёт в случайном
    # порядке, НО каждый трек очереди играется ровно один раз за проход —
    # только когда весь список сыгран, проход начинается заново (по кругу,
    # если включён цикл в ⚙). Состояние — config.queue.shuffle, переживает
    # перезапуск; новый поиск/плейлист = новый проход (список сменился).
    # ============================================================
    def _toggle_shuffle(self):
        self.shuffle_mode = not self.shuffle_mode
        self.config.setdefault("queue", {})["shuffle"] = self.shuffle_mode
        save_config(self.config)
        self._shuffle_played = set()
        self._shuffle_list = None
        self._apply_shuffle_btn()
        self._ui_set_status(self.t("shuffle_on") if self.shuffle_mode else self.t("shuffle_off"))
        log_info(f"[PLAY] shuffle={self.shuffle_mode}")

    def _apply_shuffle_btn(self):
        """Подсветка 🔀 активным акцентом — как у 🔁 (v1.3.23)."""
        if not hasattr(self, "shuffle_btn"):
            return
        if self.shuffle_mode:
            self.shuffle_btn.configure(bg=COLORS["accent"], fg=COLORS["accent_fg"],
                                       activebackground=COLORS["accent_hover"],
                                       activeforeground=COLORS["accent_fg"])
        else:
            self.shuffle_btn.configure(bg=COLORS["btn_bg"], fg=COLORS["fg"],
                                       activebackground=COLORS["btn_hover"],
                                       activeforeground=COLORS["fg"])

    def _shuffle_next_index(self, wrap=False):
        """Индекс следующего трека в случайном порядке или None (весь список
        уже сыгран; при wrap=True список пройден заново — новый проход).
        Смена очереди (новый поиск/плейлист/избранное) сбрасывает проход:
        индексы пройденного относятся к другому списку."""
        if self.current_results is not self._shuffle_list:
            self._shuffle_list = self.current_results
            self._shuffle_played = set()
        if wrap:
            self._shuffle_played = set()
        self._shuffle_played.add(self.current_track_idx)
        return pick_shuffle(len(self.current_results), self.current_track_idx,
                            self._shuffle_played)

    # ============================================================
    # ⏱ ТАЙМЕР СНА (v1.3.29)
    # Кнопка в панели управления: 15/30/45/60/90 минут или выключить.
    # Обратный отсчёт живёт подписью рядом с кнопкой (статус-бар постоянно
    # перезаписывается другими сообщениями). По истечении — stop().
    # Таймер сознательно НЕ переживает перезапуск: после открытия плеера
    # «таймер на 60 минут» без спроса останавливать музыку — сюрприз.
    # ============================================================
    def _open_sleep_dialog(self):
        if getattr(self, "_sleep_win", None) is not None:
            try:
                self._sleep_win.lift()
                self._sleep_win.focus_set()
                return
            except tk.TclError:
                self._sleep_win = None
        win = tk.Toplevel(self.root)
        self._sleep_win = win
        win.title(self.t("sleep_title"))
        win.configure(bg=COLORS["bg"])
        win.transient(self.root)
        win.resizable(False, False)
        self._dialog_themed = []
        dlg = lambda w, **spec: self._dialog_themed.append((w, spec)) or w

        def _destroyed(e=None):
            if e is not None and e.widget is not win:
                return
            self._dialog_themed = []
            if self._sleep_win is win:
                self._sleep_win = None

        win.bind("<Destroy>", _destroyed)
        win.bind("<Escape>", lambda _e: win.destroy())

        dlg(tk.Label(win, text=self.t("sleep_title"), bg=COLORS["bg"], fg=COLORS["fg"],
                     font=(self.ui_family, 12, "bold"), anchor="w"),
            bg="bg", fg="fg").pack(fill="x", padx=16, pady=(12, 2))
        dlg(tk.Label(win, text=self.t("sleep_hint"), bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                     font=(self.ui_family, 9), anchor="w"),
            bg="bg", fg="fg_secondary").pack(fill="x", padx=16, pady=(0, 8))

        btns = dlg(tk.Frame(win, bg=COLORS["bg"]), bg="bg")
        btns.pack(fill="x", padx=16)
        for mins in SLEEP_CHOICES:
            def _set(m=mins):
                self._set_sleep_timer(m)
                win.destroy()
            dlg(tk.Button(btns, text=self.t("sleep_min", mins), command=_set,
                          bg=COLORS["btn_bg"], fg=COLORS["fg"], relief=tk.FLAT, cursor="hand2",
                          font=(self.ui_family, 10), padx=10, pady=4),
                bg="btn_bg", fg="fg").pack(side=tk.LEFT, padx=(0, 6))

        def _off():
            if self._cancel_sleep():
                self._ui_set_status(self.t("sleep_canceled"))
            win.destroy()

        dlg(tk.Button(win, text=self.t("sleep_off"), command=_off,
                      bg=COLORS["btn_bg"], fg=COLORS["fg_secondary"], relief=tk.FLAT, cursor="hand2",
                      font=(self.ui_family, 9), padx=10, pady=3),
            bg="btn_bg", fg="fg_secondary").pack(anchor="w", padx=16, pady=(10, 0))

        win.update_idletasks()
        try:
            x = self.root.winfo_x() + max(0, (self.root.winfo_width() - win.winfo_reqwidth()) // 2)
            y = self.root.winfo_y() + max(0, (self.root.winfo_height() - win.winfo_reqheight()) // 3)
            win.geometry(f"+{x}+{y}")
        except Exception:
            pass

    def _set_sleep_timer(self, minutes):
        """Включить/перепланировать таймер сна на минуты (SLEEP_CHOICES)."""
        self._cancel_sleep()
        self._sleep_deadline = time.monotonic() + int(minutes) * 60
        self._sleep_job = self.root.after(int(minutes) * 60 * 1000, self._sleep_fire)
        self._sleep_tick_loop()
        self._ui_set_status(self.t("sleep_set", minutes))
        log_info(f"[SLEEP] timer set: {minutes} min")

    def _cancel_sleep(self):
        """Выключить таймер сна. True — если он был включён."""
        was_on = self._sleep_deadline is not None or self._sleep_job is not None
        if self._sleep_job:
            try:
                self.root.after_cancel(self._sleep_job)
            except Exception:
                pass
            self._sleep_job = None
        if self._sleep_tick:
            try:
                self.root.after_cancel(self._sleep_tick)
            except Exception:
                pass
            self._sleep_tick = None
        self._sleep_deadline = None
        self._apply_sleep_label()
        return was_on

    def _sleep_tick_loop(self):
        """Тик раз в секунду: обновляем отсчёт у кнопки ⏱."""
        if self._sleep_deadline is None:
            return
        self._apply_sleep_label()
        self._sleep_tick = self.root.after(1000, self._sleep_tick_loop)

    def _sleep_fire(self):
        self._sleep_job = None
        # v1.3.30-фикс: осиротевший тик отменяем через after_cancel. Просто
        # обнулить _sleep_tick мало — уже запланированный after-колбэк сработает;
        # если в этом окне задать новый таймер, появлялась вторая параллельная
        # цепочка тиков (двойные обновления метки, отменялась лишь одна).
        if self._sleep_tick:
            try:
                self.root.after_cancel(self._sleep_tick)
            except Exception:
                pass
        self._sleep_tick = None
        self._sleep_deadline = None
        self._apply_sleep_label()
        if self.player.is_playing or self.player.is_paused:
            self.stop()
        self._ui_set_status(self.t("sleep_fired"))
        log_info("[SLEEP] timer fired — playback stopped")

    def _apply_sleep_label(self):
        if not hasattr(self, "sleep_label"):
            return
        if self._sleep_deadline is None:
            self.sleep_label.configure(text="")
        else:
            self.sleep_label.configure(
                text=f"{FA['sleep']} {fmt_countdown(self._sleep_deadline - time.monotonic())}")

    # ============================================================
    # 📋 КОПИРОВАНИЕ ТРЕКА (v1.3.29)
    # Один пункт «Копировать: исполнитель — трек» в каждом контекстном меню:
    # строка + ссылка уходят в буфер обмена — поделиться треком в мессенджере
    # теперь один клик, а не перепечатывание.
    # ============================================================
    def _copy_track_to_clipboard(self, track):
        text = track_share_text(track)
        if not text:
            return
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
        except Exception as e:
            log_error("Clipboard", e)
            return
        self._ui_set_status(self.t("copied", text[:48] + ("…" if len(text) > 48 else "")))

    def _copy_from_search(self):
        sel = self.tree.selection()
        if not sel:
            return
        try:
            idx = int(self.tree.item(sel[0]).get("tags", ["0"])[0])
        except Exception:
            return
        if 0 <= idx < len(self.current_results):
            self._copy_track_to_clipboard(self.current_results[idx])

    def _copy_from_fav(self):
        sel = self.fav_tree.selection()
        if not sel:
            return
        try:
            idx = int(self.fav_tree.item(sel[0]).get("tags", ["0"])[0])
        except Exception:
            return
        tracks = self._fav_results if self._fav_results else self.fav_mgr.get_all()
        if 0 <= idx < len(tracks):
            self._copy_track_to_clipboard(tracks[idx])

    def _copy_from_feed(self):
        sel = self.rec_tree.selection()
        if not sel:
            return
        try:
            idx = int(self.rec_tree.item(sel[0]).get("tags", ["0"])[0])
        except Exception:
            return
        if 0 <= idx < len(self._feed_results):
            self._copy_track_to_clipboard(self._feed_results[idx])

    def _copy_from_playlist(self):
        sel = self.pl_track_tree.selection()
        if not sel:
            return
        pl = self._pl_selected_playlist()
        if not pl:
            return
        try:
            idx = int((self.pl_track_tree.item(sel[0]).get("tags") or ["0"])[0])
        except Exception:
            return
        if 0 <= idx < len(pl["entries"]):
            self._copy_track_to_clipboard(pl["entries"][idx])

    # ============================================================
    # ГОРЯЧИЕ КЛАВИШИ ОКНА (v1.3.29)
    # Поля ввода (Entry/Text/Combobox/Spinbox) и кнопки НЕ перехватываются:
    # в поиске Space обязан рисовать пробел, Delete — удалять символ,
    # а на кнопке Space = нажатие кнопки (двойной запуск команды иначе).
    # ============================================================
    def _hotkey_space(self, event=None):
        if is_text_input(self.root.focus_get()):
            return None
        self.toggle_play()
        return "break"

    def _hotkey_next_track(self, event=None):
        if is_text_input(self.root.focus_get()):
            return None
        self.play_next()
        return "break"

    def _hotkey_prev_track(self, event=None):
        if is_text_input(self.root.focus_get()):
            return None
        self.play_prev()
        return "break"

    def _hotkey_volume(self, delta):
        if is_text_input(self.root.focus_get()):
            return None
        try:
            v = min(1.0, max(0.0, float(self.volume_var.get()) + delta))
        except Exception:
            return "break"
        self.volume_var.set(v)
        self._on_volume_change(v)
        self._ui_set_status(self.t("volume_set", int(round(v * 100))))
        self.root.after(1500, lambda: self._restore_status())
        return "break"

    def _hotkey_delete(self, event=None):
        if is_text_input(self.root.focus_get()):
            return None
        try:
            tab = self.notebook.index(self.notebook.select())
        except Exception:
            return None
        if tab == 1:
            self.remove_selected_favorite()
            return "break"
        if tab == 3:
            self._pl_remove_track()
            return "break"
        return None

    def _hotkey_escape(self, event=None):
        # Esc закрывает панель текста песни; галерея тем/настройки/профили
        # артистов закрывают свои окна собственными биндингами Escape.
        if self._lyrics_open:
            self._hide_lyrics_panel()
            return "break"
        return None

    def _hotkey_tab(self, n):
        # v1.3.30-фикс: guard — Ctrl+1..4 не дёргают вкладки, пока пользователь
        # набирает текст в поиске/полях настроек
        if is_typing(self.root.focus_get()):
            return None
        try:
            if n - 1 < len(self._tab_order):
                key = self._tab_order[n - 1]
                if self.layout_key == "default":
                    self.notebook.select(self._tabs[key])
                else:
                    self._nav_to(key)  # v1.3.32: страницы меняются без notebook на экране
        except Exception:
            pass
        return "break"

    def _hotkey_refresh(self, event=None):
        # v1.3.30-фикс: guard от полей ввода (F5 в Entry не запускает поиск)
        if is_typing(self.root.focus_get()):
            return None
        try:
            tab = self.notebook.index(self.notebook.select())
        except Exception:
            return None
        if tab == 2:
            self._refresh_feed_manual()
        elif tab == 0:
            self.do_search()
        return "break"

    # ============================================================
    # ⏵ ВОЗОБНОВЛЕНИЕ ПОСЛЕ ПЕРЕЗАПУСКА (v1.3.29)
    # При выходе (и в памяти до сохранения ⚙) запоминается последний трек
    # целиком (как он записан в истории — со всеми полями источника) и
    # секунда позиции. При следующем запуске очередь = этот трек, карточка
    # показывает «Продолжить: …», ▶/Space стартует с сохранённой секунды.
    # Никто не включает звук сам — пользователь жмёт ▶, когда готов.
    # ============================================================
    def _preload_resume(self):
        if not self.resume_enabled:
            return
        try:
            last = self.config.get("playback", {}).get("last") or {}
        except Exception:
            last = {}
        track = last.get("track") if isinstance(last, dict) else None
        if not isinstance(track, dict) or not track.get("title"):
            return
        if track.get("source") not in SOURCE_KEYS:
            return
        self.current_results = [track]
        self.current_track_idx = 0
        self.playlist_context = "search"
        # Стримы (радио) живут «в моменте» — позиции у них нет, ищем с нуля
        # v1.3.30-фикс: конвертация под try — ручная правка config.json
        # (position: "abc") раньше валила __init__ и плеер не стартовал.
        try:
            pos = float(last.get("position") or 0)
        except (TypeError, ValueError):
            pos = 0.0
        self._resume_start_at = pos if (track.get("source") != "stream" and pos > 1) else None
        self._resume_pending = True
        self.track_label.configure(text=self.t("resume_card", track["title"][:70]))
        self.artist_label.configure(text=self._artist_line(track))
        log_info(f"[RESUME] preload: {track.get('artist', '')} — {track.get('title', '')[:40]} "
                 f"at {self._resume_start_at}s" if self._resume_start_at else "[RESUME] preload track")

    def _resume_hint_text(self):
        if self._resume_start_at:
            return self.t("resume_status", self._fmt_time(self._resume_start_at))
        return self.t("resume_status", "0:00")

    def _save_resume_snapshot(self):
        """Снапшот «что играет» для возобновления: вызывается при выходе.
        Данные пишутся в self.config — сам файл сохраняет save_config(),
        который on_close зовёт сразу после этого."""
        try:
            if not self.resume_enabled:
                # Возобновление выключено — последний трек не запоминаем
                self.config.setdefault("playback", {}).pop("last", None)
                return
            track = self.player.current_track or {}
            if not isinstance(track, dict) or not track.get("source") or not track.get("title"):
                return
            pos, _dur = self.player.get_progress()
            self.config["playback"] = {
                "resume": True,
                "last": {"track": track, "position": round(float(pos or 0), 1)},
            }
            log_info(f"[RESUME] saved: {track.get('artist', '')} — {track.get('title', '')[:40]} "
                     f"at {round(float(pos or 0), 1)}s")
        except Exception as e:
            log_error("Resume snapshot", e)

    def _on_track_end(self):
        """Трек закончился сам — работает нормальная очередь."""
        self._ui(self._advance_queue)

    def _advance_queue(self):
        # 🔁 Повтор трека (v1.3.23): трек играет по кругу, очередь не двигается
        if self.repeat_one and 0 <= self.current_track_idx < len(self.current_results):
            self._ui_set_status(self.t("repeat_again").format(
                self.current_results[self.current_track_idx].get("title", "")[:40]))
            self.play_track(self.current_track_idx)
            return
        # 🔀 Перемешивание (v1.3.29): следующий — случайный из ещё не сыгранных;
        # весь список пройден — по кругу в новом порядке (если цикл включён)
        shuffle_exhausted = False
        if self.shuffle_mode and len(self.current_results) > 1:
            idx = self._shuffle_next_index()
            if idx is None and self.loop_enabled:
                idx = self._shuffle_next_index(wrap=True)
                if idx is not None:
                    self._ui_set_status(self.t("loop_start"))
            if idx is not None:
                self.play_track(idx)
                return
            # список сыгран целиком, цикл выключен: линейный «следующий» вернул
            # бы уже сыгранный трек — уходим сразу в конец очереди
            # (рекомендации / стоп)
            shuffle_exhausted = True
        nxt_idx = self.current_track_idx + 1
        if not shuffle_exhausted and 0 <= nxt_idx < len(self.current_results):
            self.play_track(nxt_idx)
            return
        # Конец очереди: цикл / рекомендации (настройки в ⚙)
        if self.current_results and self.loop_enabled:
            self._ui_set_status(self.t("loop_start"))
            self.play_track(0)
            return
        if self.current_results and self.recommend_on_end:
            # Подбор рекомендации — сетевые запросы. В фоне, чтобы GUI не фризил.
            self._ui_set_status(self.t("queue_searching"))
            base = self.current_results[self.current_track_idx] \
                if 0 <= self.current_track_idx < len(self.current_results) else None
            threading.Thread(target=self._recommend_worker_async, args=(base,), daemon=True).start()
            return
        log_info("[PLAY] End of playlist")
        self.stop()

    def _recommend_worker_async(self, base_track):
        """Фоновый подбор рекомендации после конца очереди (без фриза GUI).
        При успехе сам запускает воспроизведение; при неудаче — stop."""
        rec = None
        try:
            if base_track:
                cand = self._get_recommended(base_track)
                if cand and self._track_key(cand) not in self._failed_keys:
                    rec = cand
        except Exception as e:
            log_error("Recommend worker", e)
        if rec is None:
            self._ui(self.stop)
            return
        # v1.3.30-фикс: append и вычисление индекса выполняются в GUI-потоке
        # одним шагом. Раньше append шёл из воркера, а play_track(len(...) - 1)
        # читал список повторно — между двумя шагами главный поток мог подменить
        # current_results новым поиском, и индекс попадал в чужой список
        # (игрался не тот трек) либо вылетал по bounds-check.
        def _rec_apply():
            self.current_results.append(rec)
            self._ui_set_status(self.t("queue_end_rec", rec.get("title", "?")[:35]))
            self.play_track(len(self.current_results) - 1)
        self._ui(_rec_apply)

    # ============================================================
    # SEARCH
    # ============================================================
    # ============================================================
    # TTL-КЭШ РЕЗУЛЬТАТОВ ПОИСКА (v1.3.20)
    # Повторный поиск того же запроса — мгновенно, без похода в сеть:
    # экономит rate-лимиты HearThis и трафик; LRU-капа SEARCH_CACHE_MAX.
    # ============================================================
    @staticmethod
    def _search_cache_key(src, q, limit):
        return (src, q.strip().lower(), limit)

    def _search_cache_get(self, key):
        ent = self._search_cache.get(key)
        if not ent:
            return None
        ts, results = ent
        if time.time() - ts > SEARCH_TTL_SEC:
            self._search_cache.pop(key, None)  # протух
            return None
        # LRU-свежесть: перезаписываем в конец
        self._search_cache.pop(key, None)
        self._search_cache[key] = (ts, results)
        return results, int(time.time() - ts)

    def _search_cache_put(self, key, results):
        self._search_cache[key] = (time.time(), results)
        # Капа: выкидываем самые старые записи
        while len(self._search_cache) > SEARCH_CACHE_MAX:
            oldest = next(iter(self._search_cache))
            self._search_cache.pop(oldest, None)

    def do_search(self):
        q = self.search_var.get().strip()
        placeholder = self.t("search_placeholder")
        if not q or q == placeholder:
            return
        src = self.source_var.get()
        limit = self._get_limit()
        for item in self.tree.get_children():
            self.tree.delete(item)

        # 1) Свежий TTL-кэш — мгновенно, без сети
        cached = self._search_cache_get(self._search_cache_key(src, q, limit))
        if cached:
            results, age = cached
            self._show_results(results, src)
            self.status_label.configure(
                text=self.t("search_cached", src, len(results), age))
            log_info(f"Search cache hit: {src} '{q[:40]}' ({age}s old)")
            return

        self.status_label.configure(text=self.t("searching", src, q, limit))
        self.root.update()

        # 2) Сеть: имя источника -> API. Реестр SOURCES — одна таблица
        #    для комбобокса, бейджей и поиска.
        api_map = {
            "SoundCloud": self.sc_api, "Bandcamp": self.bc_api,
            "YouTube": self.yt_api, "Deezer": self.dz_api,
            "iTunes": self.it_api, "Audius": self.au_api,
            "HearThis": self.hh_api, "ccMixter": self.ccm_api,
        }

        def thread():
            try:
                api = api_map.get(src)
                res = api.search(q, limit=limit) if api else []
                if seq != self._play_seq:
                    return
                # Пустая выдача НЕ кэшируется: транзиентный сбой источника
                # не должен держать источник «пустым» все 5 минут TTL
                if res:
                    self._search_cache_put(self._search_cache_key(src, q, limit), res)
                self._ui(lambda r=res: self._show_results(r, src))
            except Exception as e:
                log_error(f"Search {src} error", e)
                self._ui(lambda s=src: self.status_label.configure(text=self.t("error_search", s)))
        seq = self._play_seq
        threading.Thread(target=thread, daemon=True).start()

    def _show_results(self, results, src):
        self.current_results = results
        self.current_track_idx = -1  # новая выдача — старая позиция очереди недействительна
        # v1.3.30-фикс: любой новый поиск = новый проход shuffle. TTL-кэш
        # возвращает ТОТ ЖЕ объект списка — сравнение по ссылке/id() его бы
        # не заметило, и уже «сыгранные» индексы пропускались бы мимо.
        self._shuffle_list = None
        self._shuffle_played = set()
        lbl_map = SOURCE_LABELS
        for i, t in enumerate(results, 1):
            lbl = lbl_map.get(t.get("source", ""), "?")
            heart = FA["fav_add"] if self.fav_mgr.is_favorite(t) else FA["fav_remove"]
            self.tree.insert("", tk.END, values=(i, t["artist"], t["title"], t["duration_str"], lbl, heart),
                             tags=(str(i-1), "even" if (i-1) % 2 == 0 else "odd"))
        if results:
            self.status_label.configure(
                text=self.t("results", src, len(results), len(self.fav_mgr.get_all()), get_cache_size_mb())
            )
        else:
            self.status_label.configure(text=self.t("no_results", src))
        self._highlight_playing()
        log_info(f"Results: {len(results)} from {src}")

    def _on_track_double_click(self, event=None):
        sel = self.tree.selection()
        if not sel:
            return
        idx = int(self.tree.item(sel[0]).get("tags", ["0"])[0])
        self.playlist_context = "search"
        self._failed_keys.clear()
        self.play_track(idx)

    # ============================================================
    # PLAYBACK — В ОТДЕЛЬНОМ ПОТОКЕ
    # ============================================================
    def play_track(self, idx, depth=0, start_at=None):
        """Запускает воспроизведение в отдельном потоке, чтобы GUI не зависал.
        depth — глубина цепочки fallback (защита от бесконечного переключения).
        start_at — начальная позиция в секундах (⏵ возобновление, v1.3.29):
        применяется один раз к конкретному запуску, fallback-замена играет с нуля.
        Каждое новое воспроизведение инвалидирует предыдущий воркер (_play_seq):
        клик по другому треку во время загрузки отрабатывает мгновенно."""
        self._play_seq += 1
        seq = self._play_seq
        if start_at is None:
            # Любой другой запуск — сохранённая позиция возобновления больше
            # не ждёт (пользователь ушёл играть другое)
            self._resume_start_at = None
            self._resume_pending = False
        # 🔀: трек становится сыгранным в текущем проходе (клик/⏭/fallback)
        if self.shuffle_mode and 0 <= idx < len(self.current_results):
            if self.current_results is not self._shuffle_list:
                self._shuffle_list = self.current_results
                self._shuffle_played = set()
            self._shuffle_played.add(idx)
        threading.Thread(target=self._play_track_worker, args=(idx, depth, seq, start_at), daemon=True).start()
        # v1.3.32: очередь Nuclear обновляется сразу при старте трека
        self._refresh_queue_panel()

    def _play_track_worker(self, idx, depth=0, seq=None, start_at=None):
        if seq is None:
            seq = self._play_seq
        if idx < 0 or idx >= len(self.current_results):
            return

        track = self.current_results[idx]
        source = track.get("source", "unknown")

        self._ui(lambda: self.meta_genre_label.configure(text=""))
        self._ui(lambda: self.meta_album_label.configure(text=""))
        self._ui(lambda: self.meta_bio_label.configure(text=""))
        self._last_meta = {}
        self._ui(lambda s=source: self._set_source_badge(s, active=False))
        self._ui(lambda: self.play_btn.configure(text=FA["play"]))
        self._ui(lambda: self.progress_bar.set_value(0))
        self._ui(lambda: self.progress_label.configure(text="0:00 / 0:00"))
        self._ui_set_status(f"[{source.upper()}] Loading...")

        if source not in SOURCE_KEYS:
            self._ui_show_error("Error", self.t("error_source", source))
            return

        # Пока рисовали UI, пользователь выбрал другой трек — тихо выходим
        if seq != self._play_seq:
            return

        self.current_track_idx = idx

        file_path = None
        success = False
        try:
            if source == "local":
                # v1.3.28: локальные mp3 из импортированных M3U/XSPF/PLS —
                # играются напрямую с диска, без сети и подбора
                file_path = track.get("url") or ""
                if not file_path or not os.path.exists(file_path):
                    self._request_fallback(track, depth, self.t("error_playback", "local"))
                    return
                success = self.player.play_file(file_path, track)

            elif source == "stream":
                # v1.3.28: интернет-стримы (радио) из M3U/PLS — прямой URL
                stream_url = track.get("url") or ""
                if not stream_url:
                    self._request_fallback(track, depth, self.t("error_link", "stream"))
                    return
                res = self.player.play_url(stream_url, track,
                                           progress_callback=self._download_progress_safe,
                                           cancel_check=lambda s=seq: s != self._play_seq)
                if res == CANCELLED:
                    return
                success = bool(res)

            elif source == "youtube":
                tid = str(track.get("id", "no_id"))
                file_path = os.path.join(self.player.cache_dir, f"youtube_{tid}")
                cached_file = None
                for ext in ["mp3", "webm", "m4a", "ogg", "opus"]:
                    candidate = f"{file_path}.{ext}"
                    if os.path.exists(candidate) and os.path.getsize(candidate) >= 100 * 1024:
                        cached_file = candidate
                        break
                if cached_file:
                    log_info(f"[YT] Cache: {cached_file}")
                    file_path = cached_file
                else:
                    self._ui_set_status("[YT] Downloading via yt-dlp...")
                    result = self.yt_api.download_track(
                        track["url"], file_path,
                        progress_callback=self._download_progress_safe,
                        cancel_check=lambda s=seq: s != self._play_seq,
                        allow_explicit=self.yt18_enabled,
                        cookies=self.yt_cookies,
                    )
                    if seq != self._play_seq:
                        return
                    if result == CANCELLED:
                        return
                    if result == "AGE_RESTRICTED":
                        # 18+ запрещён в настройках: помечаем трек и идём дальше по очереди
                        self._mark_age_restricted(track)
                        self._ui_set_status(self.t("age_restricted"))
                        self._request_fallback(track, depth, self.t("age_restricted"))
                        return
                    if result == "AGE_FAILED":
                        # 18+ разрешён, но клиенты-обходчики не помогли
                        self._mark_age_restricted(track)
                        self._ui_set_status(self.t("yt18_fail"))
                        self._request_fallback(track, depth, self.t("yt18_fail"))
                        return
                    if not result:
                        self._request_fallback(track, depth, self.t("error_download", "YT"))
                        return
                    file_path = result
                success = self.player.play_file(file_path, track)

            elif source in ("deezer", "itunes", "audius", "hearthis"):
                if source == "deezer":
                    stream_url = self.dz_api.get_stream_url(track["id"])
                elif source == "itunes":
                    stream_url = self.it_api.get_stream_url(track["id"])
                elif source == "hearthis":
                    # у HearThis поиск уже отдаёт stream_url — берём его,
                    # карточка /tracks/{id} нужна только для игры из избранного
                    stream_url = track.get("stream_url") or self.hh_api.get_stream_url(track["id"])
                else:
                    stream_url = self.au_api.get_stream_url(track["id"])
                if seq != self._play_seq:
                    return
                if not stream_url:
                    self._request_fallback(track, depth, self.t("error_link", source.upper()))
                    return
                res = self.player.play_url(stream_url, track,
                                           progress_callback=self._download_progress_safe,
                                           cancel_check=lambda s=seq: s != self._play_seq)
                if res == CANCELLED:
                    return
                success = bool(res)

            else:
                if source == "soundcloud":
                    stream_url = self.sc_api.get_stream_url(track["id"])
                elif source == "ccmixter":
                    # ccMixter: поиск уже кладёт прямой mp3-url в track["url"];
                    # из избранного/recommendations добираем по id через ids=
                    stream_url = track.get("url") or self.ccm_api.get_stream_url(track["id"])
                else:
                    res_bc = self.bc_api.get_stream_url(track.get("url", ""))
                    if isinstance(res_bc, tuple):
                        stream_url, bc_duration = res_bc
                    else:
                        stream_url, bc_duration = res_bc, None
                    # elastic-поиск не даёт длительности — добираем со страницы трека
                    if stream_url and bc_duration and not track.get("duration"):
                        track["duration"] = int(bc_duration * 1000)
                        track["duration_str"] = self._fmt_time(bc_duration)
                        self._refresh_track_row(track)
                if seq != self._play_seq:
                    return
                if not stream_url:
                    self._request_fallback(track, depth, self.t("error_link", source.upper()))
                    return
                res = self.player.play_url(stream_url, track,
                                           progress_callback=self._download_progress_safe,
                                           cancel_check=lambda s=seq: s != self._play_seq)
                if res == CANCELLED:
                    return
                success = bool(res)

            if seq != self._play_seq:
                return

            if not success:
                self._request_fallback(track, depth, self.t("error_playback", source.upper()))
                return

            # Успех — обновляем UI
            self._failed_keys.clear()  # цепочка fallback завершена успешно
            # ⏵ возобновление (v1.3.29): трек прошлого запуска стартует с
            # сохранённой секунды. Стриму позиция не нужна (он «в моменте»),
            # fallback-замена играет с нуля (start_at приходит только на
            # исходный запуск). Короткие сдвиги (<1 c) не стоят перемотки.
            if start_at and start_at > 1 and source != "stream":
                try:
                    self.player.seek(float(start_at))
                    log_info(f"[RESUME] seek to {float(start_at):.1f}s")
                except Exception as e:
                    log_error("Resume seek", e)
            # Тяжёлый пайплайн (yt-dlp/ffmpeg/PIL обложек/Tk-виджеты карточки)
            # оставляет циклы мусора — разовый gc не даёт ему копиться между
            # треками (низкофоново: раз в трек, ~10 мс в worker-потоке)
            try:
                gc.collect()
            except Exception:
                pass
            src_label = source[:2].upper()
            self._ui(lambda: self.play_btn.configure(text=FA["pause"]))
            self._ui(lambda: self.track_label.configure(text=track["title"][:70]))
            self._ui(lambda: self.artist_label.configure(text=self._artist_line(track)))
            self._ui(lambda s=source: self._set_source_badge(s, active=True))
            self._ui_set_status(f"[{src_label}] ▶ {track['artist']} — {track['title'][:30]}... | Cache: {get_cache_size_mb()} MB")
            self._ui(self._highlight_playing)
            self._ui(lambda: self.root.title(f"▶ {track['artist']} — {track['title'][:40]}"))

            # История прослушиваний (v1.3.22): записываем реально начавший играть
            # трек — семена ленты и исключение «уже услышанного». Потокобезопасно.
            try:
                self.hist_mgr.add(track)
                # v1.3.23 hotfix: было self._rec_feed (опечатка) — AttributeError
                # на каждом треке: история писалась, но кэш ленты не сбрасывался
                # и персонализация протухала до TTL
                if self.rec_feed is not None:
                    self.rec_feed.clear_cache()   # новая история = новая персонализация
            except Exception as e:
                log_error("История: запись", e)

            # ccMixter: API не отдаёт длительность — плеер добрал её ffmpeg-пробом.
            # Заполняем трек и строку списка (как у Bandcamp-elastic).
            if source == "ccmixter" and self.player.duration > 0 and not track.get("duration"):
                track["duration"] = int(self.player.duration)
                track["duration_str"] = self._fmt_time(self.player.duration)
                self._refresh_track_row(track)

            # Обложка
            def cover_thread():
                try:
                    cp = None
                    if source == "soundcloud":
                        cp = self.sc_api.download_cover(track.get("artwork_url", ""))
                    elif source == "bandcamp":
                        cp = self.bc_api.download_cover(track.get("artwork_url", ""))
                    elif source == "deezer":
                        cp = self.dz_api.download_cover(track.get("artwork_url", ""))
                    elif source == "itunes":
                        cp = self.it_api.download_cover(track.get("artwork_url", ""))
                    elif source == "audius":
                        cp = self.au_api.download_cover(track.get("artwork_url", ""))
                    elif source == "hearthis":
                        cp = self.hh_api.download_cover(track.get("artwork_url", ""))
                    # ccMixter: API не отдаёт обложки — заглушка плеера (см. ccmixter_api.py)
                    if cp and os.path.exists(cp):
                        img = Image.open(cp)
                        # draft(): JPEG декодируется сразу в уменьшенном масштабе —
                        # пик ОЗУ на обложку падает в разы (1000×1000 RGB ≈ 12 МБ
                        # полного декода против ~1-2 МБ после draft). Для PNG/WEBP —
                        # тихий no-op.
                        try:
                            img.draft("RGB", (COVER_SIZE * 2, COVER_SIZE * 2))
                        except Exception:
                            pass
                        img = img.resize((COVER_SIZE, COVER_SIZE), Image.LANCZOS)
                        # PhotoImage создаём в главном потоке — Tk не потокобезопасен
                        self._ui(lambda i=img: self._set_cover_from_img(i))
                    else:
                        self._ui(self._set_default_cover)
                except Exception as e:
                    log_error("Cover source", e)
                    self._ui(self._set_default_cover)
            threading.Thread(target=cover_thread, daemon=True).start()

            # Метаданные
            def meta_thread():
                try:
                    # Читаем зеркало (обычный атрибут), а не Tk-переменную — потокобезопасно
                    meta_key = getattr(self, "_meta_source_key", "auto")
                    meta = self.meta_fetcher.fetch(
                        track["artist"], track["title"],
                        track.get("album"), source=meta_key
                    )
                    # Данные, которые источник уже отдал при поиске — тоже метаданные:
                    # даже если сеть мета-источников молчит, карточка покажет альбом/жанр/год
                    self._merge_track_meta(meta, track)
                    self._ui(lambda m=meta: self._apply_metadata(m))
                except Exception as e:
                    log_error("Metadata thread", e)
            threading.Thread(target=meta_thread, daemon=True).start()

            log_info(f"[{source.upper()}] ▶ {track['artist']} - {track['title']}")

            # Текст песни: если панель открыта — грузим в фоне (лениво, low-end)
            self._lyrics_on_track_start(track)

        except Exception as e:
            log_error(f"[{source.upper()}] Error", e)
            self._ui_set_status(f"[{source.upper()}] Error: {str(e)[:40]}")

    # ============================================================
    # FALLBACK — авто-переход при ошибке воспроизведения
    # Нормальная очередь:
    #   1. Следующий трек очереди (пропуская битые в этой цепочке)
    #   2. Конец списка — по кругу с начала (цикл, настройка в ⚙)
    #   3. Рекомендация (SoundCloud related -> поиск по артисту -> Audius)
    # ============================================================
    def _request_fallback(self, track, depth, reason):
        """Вызывается из воркера при ошибке. Подбирает замену и запускает её."""
        log_info(f"[FALLBACK] depth={depth} reason={reason}")
        self._failed_keys.add(self._track_key(track))
        # Капа от долгих сессий: список нужен только внутри одной цепочки
        # fallback — копить его бесконечно значит дарить ОЗУ
        if len(self._failed_keys) > 1000:
            self._failed_keys.clear()

        if not self.fallback_enabled:
            self._ui_set_status(reason[:90])
            self._ui_show_error("Error", self.t("error_play"))
            return

        if depth >= self.fallback_limit:
            self._ui_set_status(self.t("fallback_limit") + f" | {reason[:40]}")
            self._ui_show_error("Error", self.t("error_play"))
            return

        # 1) Следующий трек в текущем списке (пропускаем уже сломанные)
        nxt_idx = self.current_track_idx + 1
        while 0 <= nxt_idx < len(self.current_results) and \
                self._track_key(self.current_results[nxt_idx]) in self._failed_keys:
            nxt_idx += 1
        if 0 <= nxt_idx < len(self.current_results):
            nxt = self.current_results[nxt_idx]
            self._ui_set_status(self.t("fallback_next", nxt.get("title", "?")[:35]))
            self._schedule_fallback(nxt_idx, depth)
            return

        # 2) Очередь кончилась — цикл с начала (если включён)
        if self.loop_enabled and len(self.current_results) > 1:
            i = 0
            while i < len(self.current_results) and \
                    self._track_key(self.current_results[i]) in self._failed_keys:
                i += 1
            if i < len(self.current_results):
                nxt = self.current_results[i]
                self._ui_set_status(self.t("fallback_wrap", nxt.get("title", "?")[:35]))
                self._schedule_fallback(i, depth)
                return

        # 3) Рекомендация
        if self.recommend_on_end:
            rec = self._get_recommended(track)
            if rec:
                # v1.3.30-фикс: append + индекс — в GUI-потоке одним шагом,
                # как в _recommend_worker_async (см. комментарий там)
                def _rec_apply(rec=rec, depth=depth):
                    self.current_results.append(rec)
                    self._ui_set_status(self.t("fallback_rec", rec.get("title", "?")[:35]))
                    self._schedule_fallback(len(self.current_results) - 1, depth)
                self._ui(_rec_apply)
                return

        # Нечего предложить — показываем реальную ошибку
        self._ui_set_status(reason[:90])
        self._ui_show_error("Error", self.t("error_play"))

    def _schedule_fallback(self, idx, depth):
        """Безопасный запуск следующей попытки из GUI-потока."""
        self._ui(lambda i=idx, d=depth + 1: self.play_track(i, d))

    def _already_in_results(self, track):
        tid, src = track.get("id"), track.get("source")
        for t in self.current_results:
            if t.get("id") == tid and t.get("source") == src:
                return True
        return False

    def _track_key(self, track):
        """Уникальный ключ трека (источник + id) для очереди и fallback."""
        try:
            return (track.get("source"), str(track.get("id")))
        except Exception:
            return None

    def _refresh_track_row(self, track):
        """Обновляет строку трека в списке (например, когда Bandcamp-поиск
        не дал длительность и мы её добрали со страницы трека)."""
        if not track or not track.get("duration_str"):
            return
        key = self._track_key(track)

        def _upd(tree, results):
            try:
                for item in tree.get_children():
                    tags = tree.item(item, "tags") or ()
                    if not tags:
                        continue
                    try:
                        idx = int(tags[0])
                    except Exception:
                        continue
                    if 0 <= idx < len(results) and self._track_key(results[idx]) == key:
                        vals = list(tree.item(item, "values"))
                        if len(vals) >= 4:
                            vals[3] = track["duration_str"]
                            tree.item(item, values=vals)
            except Exception as e:
                log_error("Refresh track row", e)

        self._ui(lambda: (_upd(self.tree, self.current_results),
                          _upd(self.fav_tree, self._fav_results)))

    def _get_recommended(self, track):
        """Подбирает рекомендованный трек. Без API-ключей, легковесно."""
        artist = (track.get("artist") or "").strip()
        title = (track.get("title") or "").strip()

        # 1) SoundCloud related для трека SoundCloud
        if track.get("source") == "soundcloud" and track.get("id") and self.sc_api.client_id:
            try:
                for t in self.sc_api.get_related(track["id"], limit=3):
                    if not self._already_in_results(t) and self._track_key(t) not in self._failed_keys:
                        return t
            except Exception as e:
                log_error("Fallback SC related", e)

        # 2) SoundCloud-поиск по артисту (быстрый, один запрос)
        if self.sc_api.client_id and artist:
            try:
                for t in self.sc_api.search(artist, limit=5):
                    if not self._already_in_results(t) and self._track_key(t) not in self._failed_keys:
                        return t
            except Exception as e:
                log_error("Fallback SC search", e)

        # 3) Audius (децентрализованный, без ключа)
        try:
            q = f"{artist} {title}".strip()
            if q:
                for t in self.au_api.search(q, limit=5):
                    if not self._already_in_results(t) and self._track_key(t) not in self._failed_keys:
                        return t
        except Exception as e:
            log_error("Fallback Audius", e)

        # 4) HearThis (v1.3.20) — ремиксы той же темы; лимит API отдаёт
        #    понятную ошибку, которая тихо ловится except'ом выше по цепочке
        try:
            q = f"{artist} {title}".strip()
            if q:
                for t in self.hh_api.search(q, limit=5):
                    if not self._already_in_results(t) and self._track_key(t) not in self._failed_keys:
                        return t
        except Exception as e:
            log_error("Fallback HearThis", e)

        return None

    def _set_cover_photo(self, photo):
        self.cover_photo = photo
        self.cover_label.configure(image=self.cover_photo)

    def _set_cover_from_img(self, img):
        """Создаёт PhotoImage и применяет обложку (только в главном потоке).
        PIL-изображение закрываем: PhotoImage копирует пиксели в C-стор,
        питоновский буфер больше не нужен — держать его значит дарить ОЗУ."""
        try:
            self.cover_photo = ImageTk.PhotoImage(img)
            self.cover_label.configure(image=self.cover_photo)
            self._cover_is_real = True  # реальная обложка — смена темы её не трогает
        except Exception as e:
            log_error("Cover apply", e)
        finally:
            try:
                img.close()
            except Exception:
                pass

    def _download_progress_safe(self, downloaded, total=0):
        """Thread-safe callback для прогресса скачивания (audio_player и yt-dlp)."""
        try:
            mb = downloaded / (1024 * 1024)
            if 0 <= self.current_track_idx < len(self.current_results):
                src = self.current_results[self.current_track_idx].get("source", "?").upper()
            else:
                src = "?"
            if total and total > 0:
                self._ui_set_status(self.t("downloading_of", src, mb, total / (1024 * 1024)))
            else:
                self._ui_set_status(self.t("downloading", src, mb))
        except Exception:
            pass

    def _mark_age_restricted(self, track):
        """Помечает трек значком 🔞 в списке поиска и в избранном (если он там есть)."""
        key = self._track_key(track)

        def _mark(tree, results):
            try:
                for item in tree.get_children():
                    tags = tree.item(item, "tags") or ()
                    if not tags:
                        continue
                    try:
                        idx = int(tags[0])
                    except Exception:
                        continue
                    if 0 <= idx < len(results) and self._track_key(results[idx]) == key:
                        title = str(tree.set(item, "title"))
                        if not title.startswith("🔞"):
                            tree.set(item, "title", "🔞 " + title)
            except Exception as e:
                log_error("Mark age-restricted", e)

        self._ui(lambda: (_mark(self.tree, self.current_results),
                          _mark(self.fav_tree, self._fav_results)))

    def _merge_track_meta(self, meta, track):
        """Дополняет метаданные полями, которые источник отдал вместе с треком."""
        if not isinstance(meta, dict):
            return
        if not meta.get("album") and track.get("album"):
            meta["album"] = track["album"]
        if not meta.get("year") and track.get("year"):
            meta["year"] = track["year"]
        if not meta.get("tags") and track.get("genre"):
            meta["tags"] = [track["genre"]]

    def _apply_metadata(self, meta, with_cover=True):
        try:
            self._last_meta = meta or {}
            if meta.get("tags"):
                self.meta_genre_label.configure(text=self.t("genre", ", ".join(meta["tags"])))
            else:
                self.meta_genre_label.configure(text="")

            album = meta.get("album", "")
            year = meta.get("year", "")
            parts = []
            if album:
                parts.append(self.t("album", album))
            if year:
                parts.append(self.t("year", year))
            if meta.get("source_used"):
                parts.append(f"[{'+'.join(meta['source_used'])}]")
            self.meta_album_label.configure(text="  •  ".join(parts))

            bio = meta.get("bio", "")
            if bio:
                if len(bio) > 320:
                    bio = bio[:317] + "..."
                self.meta_bio_label.configure(text=bio)
            else:
                self.meta_bio_label.configure(text="")

            img_url = meta.get("album_image") or meta.get("artist_image")
            if with_cover and img_url:
                def load_img():
                    try:
                        from io import BytesIO
                        req = urllib.request.Request(img_url, headers={
                            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
                        })
                        with urllib.request.urlopen(req, timeout=10) as resp:
                            data = resp.read()
                            img = Image.open(BytesIO(data))
                            img = img.resize((COVER_SIZE, COVER_SIZE), Image.LANCZOS)
                            # PhotoImage/виджеты — только в главном потоке
                            self._ui(lambda i=img: self._set_cover_from_img(i))
                    except Exception as e:
                        log_error("Meta cover fallback", e)
                threading.Thread(target=load_img, daemon=True).start()
        except Exception as e:
            log_error("Apply metadata", e)

    # ============================================================
    # ОКНО «О ТРЕКЕ» — полные метаданные любого трека (по запросу)
    # ПКМ по треку в поиске или в избранном -> «О треке»
    # ============================================================
    def _track_duration_str(self, track):
        s = track.get("duration_str")
        if s:
            return str(s)
        try:
            d = float(track.get("duration") or 0)
        except Exception:
            d = 0
        if d <= 0:
            return self.t("dash")
        return self._fmt_time(d / 1000.0 if d >= 10000 else d)

    def _show_track_info(self, track):
        """Окно «О треке»: альбом, год, жанр, длительность, обложка, биография."""
        if not track:
            return
        win = tk.Toplevel(self.root)
        win.title(self.t("info_title"))
        win.configure(bg=COLORS["bg"])
        win.transient(self.root)
        win.resizable(False, False)

        top = tk.Frame(win, bg=COLORS["bg"])
        top.pack(fill=tk.X, padx=16, pady=(14, 6))

        cover_lbl = tk.Label(top, bg=COLORS["bg_tertiary"])
        cover_lbl.pack(side=tk.LEFT, padx=(0, 14))
        photo = self._make_placeholder_photo(INFO_COVER_SIZE)
        if photo:
            win._info_photo = photo  # держим ссылку, иначе Tk удалит картинку
            cover_lbl.configure(image=photo)

        txts = tk.Frame(top, bg=COLORS["bg"])
        txts.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        tk.Label(txts, text=track.get("title", ""), bg=COLORS["bg"], fg=COLORS["fg"],
                 font=(self.ui_family, 13, "bold"), anchor=tk.W, wraplength=430,
                 justify=tk.LEFT).pack(fill=tk.X)
        tk.Label(txts, text=track.get("artist", ""), bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                 font=(self.ui_family, 10), anchor=tk.W, wraplength=430,
                 justify=tk.LEFT).pack(fill=tk.X)
        badge_name = src_badges().get(track.get("source", ""),
                                      (track.get("source", "").upper() or "?",))[0]
        tk.Label(txts, text=badge_name, bg=COLORS["bg_tertiary"], fg=COLORS["fg_secondary"],
                 font=(self.ui_family, 8, "bold"), padx=8, pady=2).pack(anchor=tk.W, pady=(6, 0))

        fields = tk.Frame(win, bg=COLORS["bg"])
        fields.pack(fill=tk.X, padx=16, pady=(2, 4))
        lbl_album = tk.Label(fields, text="", bg=COLORS["bg"], fg=COLORS["fg"],
                             font=(self.ui_family, 9), anchor=tk.W)
        lbl_album.pack(fill=tk.X)
        lbl_year = tk.Label(fields, text="", bg=COLORS["bg"], fg=COLORS["fg"],
                            font=(self.ui_family, 9), anchor=tk.W)
        lbl_year.pack(fill=tk.X)
        lbl_genre = tk.Label(fields, text="", bg=COLORS["bg"], fg=COLORS["fg"],
                             font=(self.ui_family, 9), anchor=tk.W)
        lbl_genre.pack(fill=tk.X)
        lbl_duration = tk.Label(fields, text="", bg=COLORS["bg"], fg=COLORS["fg"],
                                font=(self.ui_family, 9), anchor=tk.W)
        lbl_duration.pack(fill=tk.X)

        tk.Label(win, text=self.t("info_about"), bg=COLORS["bg"], fg=COLORS["accent"],
                 font=(self.ui_family, 10, "bold"), anchor=tk.W).pack(fill=tk.X, padx=16, pady=(8, 2))
        bio_frame = tk.Frame(win, bg=COLORS["bg"])
        bio_frame.pack(fill=tk.X, padx=16)
        bio_text = tk.Text(bio_frame, height=7, wrap=tk.WORD, bg=COLORS["bg_secondary"],
                           fg=COLORS["fg"], font=(self.ui_family, 9), relief=tk.FLAT,
                           highlightthickness=1, highlightbackground=COLORS["border"],
                           insertbackground=COLORS["fg"])
        bio_sb = ttk.Scrollbar(bio_frame, orient=tk.VERTICAL, command=bio_text.yview,
                               style="Custom.Vertical.TScrollbar")
        bio_text.configure(yscrollcommand=bio_sb.set)
        bio_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        bio_sb.pack(side=tk.RIGHT, fill=tk.Y)
        bio_text.insert("1.0", self.t("info_loading"))
        bio_text.configure(state=tk.DISABLED)

        info_status = tk.Label(win, text=self.t("info_loading"), bg=COLORS["bg"],
                               fg=COLORS["fg_secondary"], font=(self.ui_family, 8), anchor=tk.W)
        info_status.pack(fill=tk.X, padx=16, pady=(4, 0))

        btns = tk.Frame(win, bg=COLORS["bg"])
        btns.pack(fill=tk.X, padx=16, pady=12)
        tk.Button(btns, text=self.t("context_play"), command=lambda: self._play_track_ref(track),
                  bg=COLORS["accent"], fg="#ffffff", relief=tk.FLAT, cursor="hand2",
                  font=(self.ui_family, 9, "bold"), padx=14, pady=4).pack(side=tk.RIGHT)
        tk.Button(btns, text=self.t("info_close"), command=win.destroy,
                  bg=COLORS["btn_bg"], fg=COLORS["fg"], relief=tk.FLAT, cursor="hand2",
                  font=(self.ui_family, 9), padx=14, pady=4).pack(side=tk.RIGHT, padx=(0, 8))

        # Центрируем окно над главным
        win.update_idletasks()
        try:
            w, h = win.winfo_reqwidth(), win.winfo_reqheight()
            x = self.root.winfo_x() + max(0, (self.root.winfo_width() - w) // 2)
            y = self.root.winfo_y() + max(0, (self.root.winfo_height() - h) // 3)
            win.geometry(f"+{x}+{y}")
        except Exception:
            pass

        # --- Фоновая загрузка метаданных (UI не блокируем) ---
        def worker():
            meta = {}
            try:
                meta_key = getattr(self, "_meta_source_key", "auto")
                meta = self.meta_fetcher.fetch(
                    track.get("artist", ""), track.get("title", ""),
                    track.get("album"), source=meta_key
                ) or {}
                self._merge_track_meta(meta, track)
            except Exception as e:
                log_error("Track info fetch", e)

            # Обложка: artwork трека -> альбомная из мета -> портрет артиста
            img_url = track.get("artwork_url") or meta.get("album_image") or meta.get("artist_image")
            pil_img = None
            if img_url:
                try:
                    from io import BytesIO
                    req = urllib.request.Request(img_url, headers={
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
                    })
                    with urllib.request.urlopen(req, timeout=10) as resp:
                        data = resp.read()
                    pil_img = Image.open(BytesIO(data))
                    # draft() до resize: пик ОЗУ на JPEG-обложку ниже в разы
                    try:
                        pil_img.draft("RGB", (INFO_COVER_SIZE * 2, INFO_COVER_SIZE * 2))
                    except Exception:
                        pass
                    pil_img = pil_img.convert("RGB")
                    pil_img = pil_img.resize((INFO_COVER_SIZE, INFO_COVER_SIZE), Image.LANCZOS)
                    data = None  # сырые байты ответа больше не нужны
                except Exception as e:
                    log_error("Track info cover", e)

            def apply():
                try:
                    if not win.winfo_exists():
                        return  # окно уже закрыли, пока шли запросы
                except Exception:
                    return
                genre_txt = (", ".join(meta.get("tags") or []) or track.get("genre")
                             or self.t("info_no_meta"))
                album_txt = meta.get("album") or track.get("album") or self.t("info_no_meta")
                year_txt = meta.get("year") or track.get("year") or self.t("info_no_meta")
                lbl_album.configure(text=self.t("album", album_txt))
                lbl_year.configure(text=self.t("year", year_txt))
                lbl_genre.configure(text=self.t("genre", genre_txt))
                lbl_duration.configure(text=self.t("info_duration", self._track_duration_str(track)))
                info_status.configure(text="")
                bio = (meta.get("bio") or "").strip()
                try:
                    bio_text.configure(state=tk.NORMAL)
                    bio_text.delete("1.0", tk.END)
                    bio_text.insert("1.0", bio or self.t("info_no_meta"))
                    bio_text.configure(state=tk.DISABLED)
                except Exception:
                    pass
                if pil_img is not None:
                    try:
                        photo2 = ImageTk.PhotoImage(pil_img)  # PhotoImage — только в главном потоке
                        win._info_photo = photo2
                        cover_lbl.configure(image=photo2)
                    except Exception as e:
                        log_error("Track info photo", e)

            self._ui(apply)

        threading.Thread(target=worker, daemon=True).start()
        return win

    def _show_info_from_search(self):
        sel = self.tree.selection()
        if not sel:
            return
        idx = int(self.tree.item(sel[0]).get("tags", ["0"])[0])
        if 0 <= idx < len(self.current_results):
            self._show_track_info(self.current_results[idx])

    def _show_info_from_fav(self):
        sel = self.fav_tree.selection()
        if not sel:
            return
        idx = int(self.fav_tree.item(sel[0]).get("tags", ["0"])[0])
        tracks = self._fav_results or self.fav_mgr.get_all()
        if 0 <= idx < len(tracks):
            self._show_track_info(tracks[idx])

    # ============================================================
    # ПРОФИЛЬ АРТИСТА (v1.3.22): треки автора в отдельном окне
    # ============================================================
    def _open_artist_from_search(self):
        sel = self.tree.selection()
        if not sel:
            return
        idx = int(self.tree.item(sel[0]).get("tags", ["0"])[0])
        if 0 <= idx < len(self.current_results):
            self._open_artist_profile(self.current_results[idx])

    def _open_artist_from_fav(self):
        sel = self.fav_tree.selection()
        if not sel:
            return
        idx = int(self.fav_tree.item(sel[0]).get("tags", ["0"])[0])
        tracks = self._fav_results or self.fav_mgr.get_all()
        if 0 <= idx < len(tracks):
            self._open_artist_profile(tracks[idx])

    def _open_artist_from_feed(self):
        sel = self.rec_tree.selection()
        if not sel:
            return
        try:
            idx = int(self.rec_tree.item(sel[0]).get("tags", ["0"])[0])
        except Exception:
            return
        if 0 <= idx < len(self._feed_results):
            self._open_artist_profile(self._feed_results[idx])

    def _on_search_tree_double_click(self, event):
        """Двойной клик в поиске: по колонке «Артист» — профиль артиста,
        по остальным — обычное воспроизведение (очередь выдачи)."""
        try:
            col = self.tree.identify_column(event.x)
        except Exception:
            col = ""
        if col == "#2":   # 2-я колонка = artist (см. cols при создании дерева)
            self._open_artist_from_search()
        else:
            self._on_track_double_click()

    def _open_artist_profile(self, track):
        """Окно «Артист»: треки автора загрузкой в фоне, двойной клик = играть
        (весь список становится очередью). Тема/язык живут через хуки."""
        if not isinstance(track, dict):
            return
        src_key = track.get("source", "")
        src_label = SOURCE_DISPLAY.get(src_key, src_key or "?")
        if not self.artist_profiles.is_supported(track):
            self._ui_set_status(self.t("artist_unsupported", src_label))
            return
        if not track.get("artist_id") and not (track.get("artist") or "").strip():
            self._ui_set_status(self.t("artist_no_id"))
            return
        artist = (track.get("artist") or "").strip() or src_label

        win = tk.Toplevel(self.root)
        win.title(self.t("artist_win_title", artist[:40]))
        win.configure(bg=COLORS["bg"])
        win.transient(self.root)
        win.geometry("640x470")
        win.minsize(480, 320)

        self._dialog_themed = []
        dlg = lambda w, **spec: self._dialog_themed.append((w, spec)) or w
        _artist_hooks = []

        def _artist_destroyed(e=None):
            if e is not None and e.widget is not win:
                return
            self._dialog_themed = []
            if getattr(self, "_artist_win", {}).get("window") is win:
                self._artist_win = None
            for h in _artist_hooks:
                if h in self._theme_ui_hooks:
                    self._theme_ui_hooks.remove(h)

        win.bind("<Destroy>", _artist_destroyed)

        # Заголовок: артист + бейдж источника
        head = dlg(tk.Frame(win, bg=COLORS["bg"]), bg="bg")
        head.pack(fill=tk.X, padx=14, pady=(12, 4))
        dlg(tk.Label(head, text=artist, bg=COLORS["bg"], fg=COLORS["fg"],
                     font=(self.ui_family, 13, "bold"), anchor="w"),
            bg="bg", fg="fg").pack(side=tk.LEFT, padx=(0, 8))
        badge = src_badges().get(src_key, (src_label.upper(),))
        dlg(tk.Label(head, text=badge[0], bg=COLORS["bg_tertiary"], fg=COLORS["fg_secondary"],
                     font=(self.ui_family, 8, "bold"), padx=8, pady=2),
            bg="bg_tertiary", fg="fg_secondary").pack(side=tk.LEFT)
        dlg(tk.Label(head, text=self.t("artist_hint"), bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                     font=(self.ui_family, 8), anchor="e"),
            bg="bg", fg="fg_secondary").pack(side=tk.RIGHT)

        count_lbl = dlg(tk.Label(win, text=self.t("artist_loading"), bg=COLORS["bg"],
                                 fg=COLORS["accent"], font=(self.ui_family, 9), anchor="w"),
                        bg="bg", fg="accent")
        count_lbl.pack(fill=tk.X, padx=14)

        # Список треков
        list_frame = dlg(tk.Frame(win, bg=COLORS["bg_secondary"]), bg="bg_secondary")
        list_frame.pack(fill=tk.BOTH, expand=True, padx=14, pady=(6, 0))
        a_cols = ("#", "title", "duration")
        a_tree = ttk.Treeview(list_frame, columns=a_cols, show="headings",
                              style="Custom.Treeview", selectmode="browse")
        a_tree.heading("#", text=self.t("col_num"), anchor=tk.W)
        a_tree.heading("title", text=self.t("col_title"), anchor=tk.W)
        a_tree.heading("duration", text=self.t("col_dur"), anchor=tk.CENTER)
        a_tree.column("#", width=36, minwidth=36, anchor=tk.W)
        a_tree.column("title", width=460, minwidth=200, anchor=tk.W)
        a_tree.column("duration", width=64, minwidth=64, anchor=tk.CENTER)
        a_tree.tag_configure("even", background=COLORS["zebra"])
        a_tree.tag_configure("odd", background=COLORS["bg_secondary"])
        a_tree.tag_configure("playing", foreground=COLORS["accent"])
        a_sb = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=a_tree.yview,
                             style="Custom.Vertical.TScrollbar")
        a_tree.configure(yscrollcommand=a_sb.set)
        a_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        a_sb.pack(side=tk.RIGHT, fill=tk.Y)

        # Меню окна: играть / в избранное / о треке
        a_menu = tk.Menu(win, tearoff=0, bg=COLORS["bg_tertiary"], fg=COLORS["fg"],
                         activebackground=COLORS["hover"], activeforeground=COLORS["fg"])
        a_menu.add_command(label=self.t("context_play"), command=lambda: self._artist_win_play())
        a_menu.add_command(label=self.t("context_add"), command=lambda: self._artist_win_fav())
        a_menu.add_command(label=self.t("info"), command=lambda: self._artist_win_info())

        # Состояние окна: треки, поколение (защита от устаревших ответов)
        self._artist_win = {"window": win, "tree": a_tree, "tracks": [], "seq": 0}

        def _show_menu(event):
            row = a_tree.identify_row(event.y)
            if row:
                a_tree.selection_set(row)
            if a_tree.selection():
                try:
                    a_menu.tk_popup(event.x_root, event.y_root)
                finally:
                    a_menu.grab_release()

        a_tree.bind("<Double-1>", lambda e: self._artist_win_play())
        a_tree.bind("<Return>", lambda e: self._artist_win_play())
        a_tree.bind("<Button-3>", _show_menu)

        def _fill(tracks):
            """Заполнить список (главный поток)."""
            a_tree.delete(*a_tree.get_children())
            for i, t in enumerate(tracks):
                a_tree.insert("", tk.END, values=(
                    i + 1, t.get("title", "Unknown"), t.get("duration_str", "0:00")),
                    tags=(str(i), "even" if i % 2 == 0 else "odd"))
            count_lbl.configure(text=self.t("artist_tracks_count", len(tracks)))

        # --- Фоновая загрузка (UI не блокируем, как в ленте) ---
        self._artist_win["seq"] += 1
        seq = self._artist_win["seq"]

        def loader():
            tracks, reason = self.artist_profiles.get_tracks(track, limit=50)
            self._ui(lambda: self._artist_win_loaded(seq, tracks, reason, _fill))

        threading.Thread(target=loader, daemon=True).start()

        # Центрируем окно над главным
        win.update_idletasks()
        try:
            w, h = win.winfo_reqwidth(), win.winfo_reqheight()
            x = self.root.winfo_x() + max(0, (self.root.winfo_width() - w) // 2)
            y = self.root.winfo_y() + max(0, (self.root.winfo_height() - h) // 3)
            win.geometry(f"+{x}+{y}")
        except Exception:
            pass
        return win

    def _artist_win_loaded(self, seq, tracks, reason, fill_fn):
        """Результат загрузки профиля в главном потоке: пишем треки, обновляем
        статус. Поколение seq отбрасывает ответ, если окно уже пересоздали.
        (Не поддерживается / нет id отсекаются ДО создания окна, поэтому здесь
        любые reason — это сетевой сбой.)"""
        st = getattr(self, "_artist_win", None)
        if not st or seq != st.get("seq"):
            return
        if reason is not None:
            st["tracks"] = []
            fill_fn([])
            self._ui_set_status(self.t("artist_no_id" if reason == REASON_NO_ID
                                       else "artist_error"))
            return
        st["tracks"] = list(tracks)
        fill_fn(tracks)
        if tracks and tracks[0].get("profile_fallback"):
            # v1.3.25: источник трека недоступен — профиль собран по имени
            self._ui_set_status(self.t("artist_fallback"))
        elif not tracks:
            self._ui_set_status(self.t("artist_empty"))

    def _artist_win_play(self):
        """Двойной клик в окне профиля: трек становится очередью артиста."""
        st = getattr(self, "_artist_win", None)
        if not st or not st.get("tracks"):
            return
        sel = st["tree"].selection()
        if not sel:
            return
        try:
            idx = int(st["tree"].item(sel[0]).get("tags", ["0"])[0])
        except Exception:
            return
        if not (0 <= idx < len(st["tracks"])):
            return
        self.current_results = list(st["tracks"])
        self.playlist_context = "search"
        self._failed_keys.clear()
        self.play_track(idx)
        self._highlight_playing()

    def _artist_win_fav(self):
        """ПКМ в окне профиля: добавить/убрать трек в избранном."""
        st = getattr(self, "_artist_win", None)
        if not st or not st.get("tracks"):
            return
        sel = st["tree"].selection()
        if not sel:
            return
        try:
            idx = int(st["tree"].item(sel[0]).get("tags", ["0"])[0])
        except Exception:
            return
        if not (0 <= idx < len(st["tracks"])):
            return
        track = st["tracks"][idx]
        if self.fav_mgr.is_favorite(track):
            if self.fav_mgr.remove_by_track(track):
                self.status_label.configure(text=self.t("fav_removed", track["title"][:30] + "..."))
        else:
            if self.fav_mgr.add(track):
                self.status_label.configure(text=self.t("fav_added", track["title"][:30] + "..."))
        self.refresh_favorites()

    def _artist_win_info(self):
        """ПКМ в окне профиля: «О треке» для выбранного пункта."""
        st = getattr(self, "_artist_win", None)
        if not st or not st.get("tracks"):
            return
        sel = st["tree"].selection()
        if not sel:
            return
        try:
            idx = int(st["tree"].item(sel[0]).get("tags", ["0"])[0])
        except Exception:
            return
        if 0 <= idx < len(st["tracks"]):
            self._show_track_info(st["tracks"][idx])

    def _show_fav_context(self, event):
        row = self.fav_tree.identify_row(event.y)
        if row:
            self.fav_tree.selection_set(row)
            self.fav_context.post(event.x_root, event.y_root)

    def _play_track_ref(self, track):
        """Запуск трека из окна «О треке»: ищем его в очереди/избранном,
        нет — добавляем в конец текущей очереди."""
        if not track:
            return
        key = self._track_key(track)
        for i, t in enumerate(self.current_results):
            if self._track_key(t) == key:
                self.playlist_context = "search"
                self._failed_keys.clear()
                self.play_track(i)
                return
        favs = self._fav_results or self.fav_mgr.get_all()
        for i, t in enumerate(favs):
            if self._track_key(t) == key:
                self.current_results = favs
                self.playlist_context = "favorites"
                self._failed_keys.clear()
                self.play_track(i)
                return
        self.current_results = list(self.current_results) + [track]
        self.playlist_context = "search"
        self._failed_keys.clear()
        self.play_track(len(self.current_results) - 1)

    def toggle_play(self):
        if not self.player.is_playing and not self.player.is_paused:
            # Возобновить очередь, если она была (стоп -> play)
            if self.current_results and 0 <= self.current_track_idx < len(self.current_results):
                # ⏵ возобновление (v1.3.29): предзагруженный трек прошлого
                # запуска стартует с сохранённой секунды — один раз
                start_at = self._resume_start_at
                self._resume_start_at = None
                self._resume_pending = False
                self.play_track(self.current_track_idx, start_at=start_at)
                return
            # Иначе — трек из активной вкладки (учитываем, где находится пользователь)
            try:
                tab = self.notebook.index(self.notebook.select())
            except Exception:
                tab = 0
            if tab == 1:
                self.play_all_favorites()
                return
            if tab == 2:
                # Play из ленты: выбранное или первый пункт (если ещё ничего не выбрано)
                if self.rec_tree.selection():
                    self._on_feed_double_click()
                elif self._feed_results:
                    self.current_results = list(self._feed_results)
                    self.playlist_context = "search"
                    self._failed_keys.clear()
                    self.play_track(0)
                return
            if tab == 3:
                # Play из плейлистов: играем выбранный плейлист (v1.3.28)
                self.play_selected_playlist()
                return
            sel = self.tree.selection()
            if sel:
                idx = int(self.tree.item(sel[0]).get("tags", ["0"])[0])
                self.playlist_context = "search"
                self.play_track(idx)
            elif self.current_results:
                self.playlist_context = "search"
                self.play_track(0)
            return
        self.player.pause()
        if self.player.is_paused:
            self.play_btn.configure(text=FA["play"])
            self.status_label.configure(text=self.t("paused"))
        else:
            self.play_btn.configure(text=FA["pause"])
            track = self.player.current_track or {}
            src = track.get("source", "?")[:2].upper()
            self.status_label.configure(text=f"[{src}] ▶ {track.get('artist', '')} — {track.get('title', '')[:30]}...")

    def stop(self):
        self._play_seq += 1  # отменяем все ещё висящие воркеры загрузки
        self._failed_keys.clear()  # битые из прошлой сессии очереди не должны портить новую
        self.player.stop()
        self.play_btn.configure(text=FA["play"])
        self.progress_bar.set_value(0)
        self.progress_label.configure(text="0:00 / 0:00")
        self.meta_genre_label.configure(text="")
        self.meta_album_label.configure(text="")
        self.meta_bio_label.configure(text="")
        self._set_source_badge("", active=False)
        self._last_meta = {}
        self.status_label.configure(
            text=f"{self.t('stopped')} | ♥:{len(self.fav_mgr.get_all())} | Cache: {get_cache_size_mb()} MB"
        )
        self._highlight_playing()
        self.root.title(f"LRed v{VERSION}")

    def play_next(self):
        # 🔀 Перемешивание (v1.3.29): ручной ⏭ тоже случайный, но если весь
        # список уже сыгран — начинаем новый проход (пользователь просит
        # трек — долг перед ним всегда есть, в отличие от конца трека)
        if self.shuffle_mode and len(self.current_results) > 1:
            idx = self._shuffle_next_index()
            if idx is None:
                idx = self._shuffle_next_index(wrap=True)
            if idx is not None:
                self.play_track(idx)
                return
        nxt = self.current_track_idx + 1
        if 0 <= nxt < len(self.current_results):
            self.play_track(nxt)
            return
        # Конец очереди — та же логика, что и при естественном конце трека
        self._advance_queue()

    def play_prev(self):
        if self.current_track_idx > 0:
            self.play_track(self.current_track_idx - 1)
        elif self.current_results and self.loop_enabled and self.current_track_idx == 0:
            self.play_track(len(self.current_results) - 1)
        elif self.current_results and self.current_track_idx == 0:
            self.play_track(0)  # перемотать текущий с начала

    def seek_forward(self):
        pos, dur = self.player.get_progress()
        self.player.seek(min(pos + 10, dur - 1) if dur > 0 else pos + 10)
        self.status_label.configure(text=self.t("seek_fwd"))
        self.root.after(1500, lambda: self._restore_status())

    def seek_back(self):
        pos, _ = self.player.get_progress()
        self.player.seek(max(0, pos - 10))
        self.status_label.configure(text=self.t("seek_bwd"))
        self.root.after(1500, lambda: self._restore_status())

    def _restore_status(self):
        if self.player.is_playing:
            track = self.player.current_track or {}
            src = track.get("source", "?")[:2].upper()
            self.status_label.configure(
                text=f"[{src}] ▶ {track.get('artist', '')} — {track.get('title', '')[:30]}... | Cache: {get_cache_size_mb()} MB"
            )
        else:
            self.status_label.configure(
                text=f"{self.t('ready')} | ♥:{len(self.fav_mgr.get_all())} | Cache: {get_cache_size_mb()} MB"
            )

    def _on_volume_change(self, val):
        v = float(val)
        self.player.set_volume(v)
        self.config["volume"] = v
        # Дебаунс записи конфига: слайдер шлёт событие на каждый тик
        if self._vol_save_id:
            try:
                self.root.after_cancel(self._vol_save_id)
            except Exception:
                pass
        self._vol_save_id = self.root.after(800, save_config, self.config)

    def _schedule_ui_update(self):
        """Тик UI 250 мс (v1.3.19: было 500). Позиция читается ЖИВО из
        player.get_position() — не из self.position, который фоновый поток
        обновляет раз в 0.5 с (суммарное устаревание достигало ~1 с —
        текст песни отставал). Время бора не растёт: чтение float из SDL
        и один set_value — копейки даже для слабых машин."""
        if self.player.is_playing:
            pos = self.player.get_position()
            if self.player.duration > 0:
                self.progress_bar.set_value(pos / self.player.duration)
            self.progress_label.configure(text=self.player.get_progress_str())
            # Текст песни: подсветка текущей строки (только при открытой панели)
            if self._lyrics_open and self.lyrics_panel is not None:
                try:
                    self.lyrics_panel.update_position(pos)
                except tk.TclError:
                    pass
        self._update_job = self.root.after(250, self._schedule_ui_update)

    # ============================================================
    # ТЕКСТ ПЕСНИ (v1.3.18) — как в Spotify: 🎤 / Ctrl+L.
    # Панель LyricsPanel (lyrics.py) рисует строки канвасом; позиция приходит
    # из _schedule_ui_update (раз в 500 мс). Фетч ленивый: сеть ходит только
    # при открытой панели и при смене трека; результаты кэшируются на диск.
    # ============================================================
    def _current_playing_track(self):
        try:
            if 0 <= self.current_track_idx < len(self.current_results):
                return self.current_results[self.current_track_idx]
        except Exception:
            pass
        return None

    def _toggle_lyrics(self):
        if self._lyrics_open:
            self._hide_lyrics_panel()
        else:
            self._show_lyrics_panel()

    def _hotkey_toggle_lyrics(self, event=None):
        # v1.3.30-фикс: guard от полей ввода (см. _hotkey_next_theme)
        if is_typing(self.root.focus_get()):
            return None
        self._toggle_lyrics()
        return "break"

    def _show_lyrics_panel(self):
        if self._lyrics_open:
            return
        self._lyrics_open = True
        self.lyrics_panel = LyricsPanel(
            self.root, t_func=self.t, ui_family=self.ui_family,
            fa_font=self.fa_font_small, seek_callback=self._lyrics_seek,
            on_close=self._hide_lyrics_panel,
            shift_ms=self._lyrics_shift_ms, on_shift_change=self._on_lyrics_shift)
        # before=self.notebook — панель встает над карточкой метаданных,
        # под списками (списки остаются растягиваемыми); в видах Spotify/Nuclear
        # notebook живёт внутри слота оболочки — панель переезжает туда же
        slot = self._content_slot()
        if slot is not None:
            self.lyrics_panel.pack(in_=slot, fill=tk.X, side=tk.BOTTOM,
                                   before=self._page_anchor())
        else:
            self.lyrics_panel.pack(fill=tk.X, side=tk.BOTTOM, before=self.notebook)
        self.lyrics_panel.set_loading()
        self._lyrics_maybe_fetch()
        self.config.setdefault("ui", {})["lyrics_open"] = True
        save_config(self.config)
        log_info("Lyrics panel: opened")

    def _hide_lyrics_panel(self):
        if not self._lyrics_open:
            return
        self._lyrics_open = False
        self._lyrics_seq += 1  # летящий фетч больше не актуален
        if self.lyrics_panel is not None:
            try:
                self.lyrics_panel.destroy()
            except tk.TclError:
                pass
            self.lyrics_panel = None
        self.config.setdefault("ui", {})["lyrics_open"] = False
        save_config(self.config)
        log_info("Lyrics panel: closed")

    def _lyrics_on_track_start(self, track):
        """Новый трек пошёл — при открытой панели сбрасываем её и ищем текст."""
        if not self._lyrics_open:
            return
        if self.lyrics_panel is not None:
            try:
                self.lyrics_panel.set_loading()
            except tk.TclError:
                pass
        self._lyrics_fetch_async(track)

    def _lyrics_maybe_fetch(self):
        """Панель открыли: показать готовый результат или запустить поиск.
        Без играющего трека — приглашение вместо слепого запроса в сеть."""
        if not self._lyrics_open:
            return
        track = self._current_playing_track()
        if not track:
            if self.lyrics_panel is not None:
                try:
                    self.lyrics_panel.set_message("lyrics_no_track")
                except tk.TclError:
                    pass
            return
        key = self._track_key(track)
        state = self._lyrics_state
        if state and state.get("key") == key:
            if self.lyrics_panel is not None:
                try:
                    self.lyrics_panel.set_result(state["result"])
                except tk.TclError:
                    pass
            return
        self._lyrics_fetch_async(track)

    def _lyrics_fetch_async(self, track):
        """Фетч текста в worker-потоке (никогда не трогает Tk напрямую)."""
        if not track:
            return
        self._lyrics_seq += 1
        seq = self._lyrics_seq
        key = self._track_key(track)
        artist = track.get("artist") or ""
        title = track.get("title") or ""
        # длительность: сначала точная из плеера, затем обещанная источником (мс)
        duration = 0.0
        try:
            duration = float(self.player.duration or 0)
        except Exception:
            duration = 0.0
        if not duration:
            try:
                duration = float(track.get("duration") or 0) / 1000.0
            except (TypeError, ValueError):
                duration = 0.0
        audio_path = getattr(self.player, "_current_file", None)

        def worker():
            res = self._lyrics_fetcher.fetch(
                artist, title, duration=duration or None, audio_path=audio_path)
            self._ui(lambda r=res, s=seq, k=key: self._lyrics_apply(k, r, s))

        threading.Thread(target=worker, daemon=True).start()

    def _lyrics_apply(self, key, result, seq):
        """Результат фетча вернулся в главный поток: показываем, если трек ещё тот."""
        if seq != self._lyrics_seq:
            return  # трек сменился / панель закрыли — результат не актуален
        self._lyrics_state = {"key": key, "result": result}
        if self._lyrics_open and self.lyrics_panel is not None:
            try:
                self.lyrics_panel.set_result(result)
            except tk.TclError:
                pass

    def _lyrics_seek(self, sec):
        """Клик по строке текста — перемотка песни к этой строке."""
        try:
            if self.player.is_playing:
                self.player.seek(float(sec))
        except Exception as e:
            log_error("Lyrics seek", e)

    def _on_lyrics_shift(self, ms):
        """Калибровка ± в шапке панели: сдвиг подсветки текста, мс.
        Глобальный (как в Spotify) — сохраняем в config."""
        self._lyrics_shift_ms = int(ms)
        self.config["lyrics_shift_ms"] = self._lyrics_shift_ms
        save_config(self.config)

    def _init_tray(self):
        try:
            import pystray
            from PIL import Image
            icon_img = Image.new("RGB", (64, 64), color=(15, 15, 15))
            menu = pystray.Menu(
                pystray.MenuItem(self.t("tray_show"), self._show_window),
                pystray.MenuItem("Play/Pause", self.toggle_play),
                pystray.MenuItem("Stop", self.stop),
                pystray.MenuItem(self.t("tray_exit"), self._exit_from_tray),
            )
            self.tray_icon = pystray.Icon("lred", icon_img, "LRed", menu)
        except ImportError:
            self.tray_icon = None

    def _show_window(self):
        self.root.deiconify()
        self.root.lift()

    def _exit_from_tray(self):
        if self.tray_icon:
            self.tray_icon.stop()
        self.root.quit()

    def _init_hotkeys(self):
        try:
            from pynput import keyboard
            def on_press(key):
                try:
                    if key == keyboard.Key.media_play_pause:
                        self._ui(self.toggle_play)
                    elif key == keyboard.Key.media_next:
                        self._ui(self.play_next)
                    elif key == keyboard.Key.media_previous:
                        self._ui(self.play_prev)
                    elif key == keyboard.Key.media_stop:
                        self._ui(self.stop)
                except:
                    pass
            keyboard.Listener(on_press=on_press).start()
        except ImportError:
            pass
        except Exception as e:
            log_error("Hotkeys", e)

    # ============================================================
    # ЭКВАЛАЙЗЕР (v1.3.19): пресеты локализованы и переживают перезапуск,
    # смена полос НЕ перезапускает трек с 0:00 — ffmpeg считает новую
    # версию в worker-потоке (GUI не замирает), затем файл подменяется
    # с сохранением позиции (swap_eq_file). Подъём полос ограничивается
    # alimiter'ом — бас +12дБ больше не хрипит на громких пиках.
    # ============================================================
    EQ_PRESET_KEYS = ("off", "bass", "vocal", "rock", "electronic", "vshape", "custom")
    EQ_PRESETS = {
        "off":        {"enabled": False, "bass": 0,  "freq": 80,  "width": 80,  "mid": 0,  "treble": 0},
        "bass":       {"enabled": True,  "bass": 10, "freq": 90,  "width": 80,  "mid": -1, "treble": 2},
        "vocal":      {"enabled": True,  "bass": -2, "freq": 80,  "width": 80,  "mid": 5,  "treble": 3},
        "rock":       {"enabled": True,  "bass": 6,  "freq": 90,  "width": 90,  "mid": 2,  "treble": 4},
        "electronic": {"enabled": True,  "bass": 9,  "freq": 70,  "width": 110, "mid": 0,  "treble": 6},
        "vshape":     {"enabled": True,  "bass": 7,  "freq": 70,  "width": 120, "mid": -3, "treble": 7},
    }

    def _eq_values(self):
        return [self.t("eq_" + k) for k in self.EQ_PRESET_KEYS]

    def _eq_key(self):
        """Ключ пресета по текущей (локализованной) подписи комбо."""
        label = self.eq_preset_var.get()
        for k in self.EQ_PRESET_KEYS:
            if label == self.t("eq_" + k):
                return k
        return "custom"

    def refresh_eq_combo(self):
        """Язык сменился — переподписываем значения комбо, ключ сохраняем."""
        self.eq_preset_combo.configure(values=self._eq_values())
        key = getattr(self.player, "eq_preset", "off")
        if key not in self.EQ_PRESET_KEYS:
            key = "off"
        self.eq_preset_var.set(self.t("eq_" + key))

    def _save_eq_config(self):
        self.config["eq"] = {
            "preset": getattr(self.player, "eq_preset", "off") or "off",
            "enabled": bool(self.player.eq_enabled),
            "bass": float(self.eq_bass_var.get()),
            "freq": int(self.eq_bass_freq_var.get()),
            "width": int(self.eq_bass_w_var.get()),
            "mid": float(self.eq_mid_var.get()),
            "treble": float(self.eq_treble_var.get()),
        }
        save_config(self.config)

    def _restore_eq_config(self):
        cfg = self.config.get("eq") or {}
        key = cfg.get("preset", "off")
        if key not in self.EQ_PRESET_KEYS:
            key = "off"
        p = self.EQ_PRESETS.get(key) or {}
        self.eq_preset_var.set(self.t("eq_" + key))
        # «Свои» — дефолты слайдеров (как были до персиста)
        self.eq_bass_var.set(float(cfg.get("bass", p.get("bass", 5))))
        self.eq_bass_freq_var.set(float(cfg.get("freq", p.get("freq", 80))))
        self.eq_bass_w_var.set(float(cfg.get("width", p.get("width", 80))))
        self.eq_mid_var.set(float(cfg.get("mid", p.get("mid", 0))))
        self.eq_treble_var.set(float(cfg.get("treble", p.get("treble", 2))))
        self.player.eq_enabled = bool(cfg.get("enabled", p.get("enabled", False)))
        self.player.eq_preset = key
        self.player.eq_bass_gain = float(self.eq_bass_var.get())
        self.player.eq_bass_freq = int(self.eq_bass_freq_var.get())
        self.player.eq_bass_width = int(self.eq_bass_w_var.get())
        self.player.eq_mid_gain = float(self.eq_mid_var.get())
        self.player.eq_treble_gain = float(self.eq_treble_var.get())

    def _on_eq_preset(self, event=None):
        key = self._eq_key()
        if key not in self.EQ_PRESET_KEYS and key != "custom":
            return
        # Двигаем слайдеры сами: tk.Scale шлёт command при программном
        # var.set — флаг не даёт пресету мгновенно стать «Свои»
        self._eq_preset_guard = True
        try:
            if key != "custom":
                p = self.EQ_PRESETS[key]
                self.eq_bass_var.set(p["bass"])
                self.eq_bass_freq_var.set(p["freq"])
                self.eq_bass_w_var.set(p["width"])
                self.eq_mid_var.set(p["mid"])
                self.eq_treble_var.set(p["treble"])
        finally:
            self._eq_preset_guard = False
        self.player.eq_enabled = True if key == "custom" else self.EQ_PRESETS[key]["enabled"]
        self.player.eq_preset = key
        self.player.eq_bass_gain = self.eq_bass_var.get()
        self.player.eq_bass_freq = self.eq_bass_freq_var.get()
        self.player.eq_bass_width = self.eq_bass_w_var.get()
        self.player.eq_mid_gain = self.eq_mid_var.get()
        self.player.eq_treble_gain = self.eq_treble_var.get()
        log_info(f"[EQ] Preset: {key}")
        self._save_eq_config()
        self._eq_apply_now()

    def _on_eq_param(self, val=None):
        if getattr(self, "_eq_preset_guard", False):
            return
        if self._eq_key() != "custom":
            self.eq_preset_var.set(self.t("eq_custom"))
        self.player.eq_enabled = True
        self.player.eq_preset = "custom"
        self.player.eq_bass_gain = self.eq_bass_var.get()
        self.player.eq_bass_freq = self.eq_bass_freq_var.get()
        self.player.eq_bass_width = self.eq_bass_w_var.get()
        self.player.eq_mid_gain = self.eq_mid_var.get()
        self.player.eq_treble_gain = self.eq_treble_var.get()
        self._save_eq_config()
        # Debounced live apply
        if hasattr(self, '_eq_restart_id'):
            self.root.after_cancel(self._eq_restart_id)
        self._eq_restart_id = self.root.after(400, self._eq_apply_now)

    def _eq_apply_now(self):
        """Пересчитать EQ для играющего трека. ffmpeg в worker-потоке —
        GUI не зависает на секунды, как раньше (subprocess.run блокировал
        главный поток до 90 с). Не играем — параметры уже сохранены,
        следующий трек возьмёт их при старте."""
        if not self.player.is_playing:
            return
        if self.current_track_idx < 0 or self.current_track_idx >= len(self.current_results):
            return
        orig = getattr(self.player, "_current_original", None)
        if not orig or not os.path.exists(orig):
            return  # нет исходника (трек ещё качается) — применится при следующем старте
        self._eq_seq += 1
        seq = self._eq_seq
        play_seq = self._play_seq
        self._ui_set_status(self.t("eq_processing"))
        log_info(f"[EQ] Live apply: enabled={self.player.eq_enabled} preset={self.player.eq_preset}")

        def worker():
            try:
                if self.player.eq_enabled:
                    eqf = self.player.apply_eq(orig)
                else:
                    eqf = orig  # «Выкл» — подменяем обратно исходником
            except Exception as e:
                log_error("EQ worker", e)
                eqf = None
            self._ui(lambda f=eqf, s=seq, ps=play_seq: self._eq_swapped(f, s, ps))

        threading.Thread(target=worker, daemon=True).start()

    def _eq_swapped(self, eqf, seq, play_seq):
        """ffmpeg закончил: подменяем файл, если трек и позиция актуальны."""
        if seq != self._eq_seq or play_seq != self._play_seq:
            return  # трек сменили / пресет трогают снова — результат не актуален
        if not eqf:
            self._ui_set_status(self.t("eq_error"))
            self.root.after(1500, self._restore_status)
            return
        ok = self.player.swap_eq_file(eqf)
        self._ui_set_status(self.t("eq_applied") if ok else self.t("eq_error"))
        try:
            gc.collect()  # после пайплайна ffmpeg/PIL cycles не копим
        except Exception:
            pass
        self.root.after(1500, self._restore_status)

    # ============================================================
    # ДИАГНОСТИКА СЕТИ (v1.3.26): «фичи не работают» -> видимая причина
    # Проверяет доступность каждого источника и текст-сервера прямо на
    # машине пользователя: блокировка провайдера, гео-лимиты, перехват
    # HTTPS (антивирус/прокси) перестают быть невидимыми.
    # ============================================================
    DIAG_PROBES = (
        # (ключ-метка, URL) — любой HTTP-ответ значит «сеть до сервера дошла»
        ("soundcloud", "https://api.soundcloud.com/tracks?limit=1"),
        ("audius", "https://api.audius.co"),
        ("hearthis", "https://hearthis.at/api/v2/categories/?depth=1"),
        ("ccmixter", "https://ccmixter.org/api/query?f=json&sinced=1d&limit=1"),
        ("itunes", "https://itunes.apple.com/search?term=a&limit=1"),
        ("deezer", "https://api.deezer.com/search?q=a&limit=1"),
        ("bandcamp", "https://bandcamp.com"),
        ("youtube", "https://www.youtube.com/generate_204"),
        ("lrclib", "https://lrclib.net/api/search?q=test&limit=1"),
    )

    def _net_diagnostics(self, parent=None):
        """Окно самодиагностики: строка на источник, статус в главном потоке,
        сама сеть — в worker-потоке (UI не блокируем)."""
        win = tk.Toplevel(parent or self.root)
        win.title(self.t("diag_title"))
        win.configure(bg=COLORS["bg"])
        win.transient(parent or self.root)
        win.geometry("560x380")
        win.minsize(500, 340)
        self._dialog_themed = []
        dlg = lambda w, **spec: self._dialog_themed.append((w, spec)) or w

        def _diag_destroyed(e=None):
            if e is not None and e.widget is not win:
                return
            self._dialog_themed = []

        win.bind("<Destroy>", _diag_destroyed)

        dlg(tk.Label(win, text=self.t("diag_title"), bg=COLORS["bg"], fg=COLORS["fg"],
                     font=(self.ui_family, 12, "bold"), anchor="w"),
            bg="bg", fg="fg").pack(fill="x", padx=14, pady=(12, 2))
        dlg(tk.Label(win, text=self.t("diag_hint"), bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                     font=(self.ui_family, 8), anchor="w", justify=tk.LEFT),
            bg="bg", fg="fg_secondary").pack(fill="x", padx=14, pady=(0, 6))

        body = dlg(tk.Frame(win, bg=COLORS["bg"]), bg="bg")
        body.pack(fill="both", expand=True, padx=14)
        rows = {}
        for key, _url in self.DIAG_PROBES:
            name = SOURCE_LABELS.get(key, key)
            lbl_name = tk.Label(body, text=name, bg=COLORS["bg"], fg=COLORS["fg"],
                                font=(self.ui_family, 10), anchor="w")
            lbl_name.pack(fill="x", pady=(6, 0))
            lbl_st = tk.Label(body, text=self.t("diag_run"), bg=COLORS["bg"],
                              fg=COLORS["fg_secondary"], font=(self.ui_family, 9), anchor="w")
            lbl_st.pack(fill="x")
            rows[key] = lbl_st

        summary = dlg(tk.Label(win, text="", bg=COLORS["bg"], fg=COLORS["accent"],
                               font=(self.ui_family, 9), anchor="w"),
                      bg="bg", fg="accent")
        summary.pack(fill="x", padx=14, pady=(8, 10))

        import requests as _rq

        def probe_one(key, url):
            """Любой HTTP-ответ = сеть до сервера дошла; SSL/таймаут/DNS = нет."""
            if key == "soundcloud" and self.sc_api.client_id:
                url += f"&client_id={self.sc_api.client_id}"
            try:
                r = _rq.get(url, timeout=6, headers={
                    "User-Agent": f"LRed/{VERSION}"})
                return True, r.status_code, ""
            except Exception as e:
                reason = str(getattr(e, "reason", e) or e)[:60]
                return False, 0, reason

        def worker():
            results = []
            for key, url in self.DIAG_PROBES:
                ok, code, err = probe_one(key, url)
                results.append((key, ok, code, err))
                def paint(key=key, ok=ok, code=code, err=err):
                    try:
                        if ok:
                            rows[key].configure(
                                text=self.t("diag_ok", code) if code == 200
                                else self.t("diag_alive", code),
                                fg=COLORS["accent"] if code == 200 else COLORS["fg_secondary"])
                        else:
                            rows[key].configure(text=self.t("diag_dead", err),
                                                fg=COLORS["fg"])
                    except tk.TclError:
                        pass
                self._ui(paint)
            alive_n = sum(1 for _, ok, _, _ in results if ok)
            total = len(results)
            sc = self.sc_api.client_id
            def finish():
                try:
                    summary.configure(text=self.t("diag_done", alive_n, total))
                except tk.TclError:
                    pass
                log_info(f"[DIAG] {alive_n}/{total} alive; "
                         + "; ".join(f"{k}={'OK' if ok else 'FAIL:' + err}"
                                     for k, ok, _, err in results)
                         + f"; sc_client_id={'yes' if sc else 'no'}")
            self._ui(finish)

        threading.Thread(target=worker, daemon=True).start()
        return win

    # ============================================================
    # НАСТРОЙКИ (шестерёнка ⚙) — очередь, fallback и иконки
    # ============================================================
    def _open_layout_menu(self):
        """Меню выбора вида интерфейса (v1.3.32): радиопункты Default/Spotify/Nuclear.
        Выбор применяется сразу и пишется в конфиг — без визита в ⚙."""
        m = tk.Menu(self.root, tearoff=0, bg=COLORS["bg_tertiary"],
                    fg=COLORS["fg"], activebackground=COLORS["hover"],
                    activeforeground=COLORS["fg"])
        for key in INTERFACES:
            m.add_radiobutton(label=self.t(INTERFACES[key]["name_key"]),
                              variable=self._layout_var, value=key,
                              command=lambda k=key: self._apply_interface(k, save=True))
        m.tk_popup(self.layout_btn.winfo_rootx(),
                   self.layout_btn.winfo_rooty() + self.layout_btn.winfo_height())
        return "break"

    # ============================================================
    # ВИДЫ ИНТЕРФЕЙСА (v1.3.32): Default / Spotify / Nuclear
    # Один набор живых виджетов (notebook, карточка, пульт, статус),
    # три оболочки перестраивают их в разные раскладки. Пересоздания
    # деревьев нет — поиск/избранное/лента/плейлисты живут как жили.
    # ============================================================
    def _nav_label(self, key):
        """Подпись пункта сайдбара Spotify: «иконка  Название»."""
        for nav_key, icon, txt in _NAV_ITEMS:
            if nav_key == key:
                return f"{FA[icon]}  {self.t(txt)}"
        return key

    def _rail_icon(self, key):
        """Иконка кнопки рейки Nuclear (только глиф, без подписи)."""
        for nav_key, icon, _txt in _NAV_ITEMS:
            if nav_key == key:
                return FA[icon]
        return ""

    def _build_shell_default(self):
        """Default — интерфейс как был: вкладки сверху, карточка и пульт снизу."""
        sh = self._reg(tk.Frame(self.root, bg=COLORS["bg"]), bg="bg")
        self._shells["default"] = sh

    def _build_shell_spotify(self):
        """Spotify — как веб-плеер: слева сайдбар-навигация, вкладки спрятаны,
        снизу узкий player-бар (карточка трека + пульт), EQ прячется."""
        sh = self._reg(tk.Frame(self.root, bg=COLORS["bg"]), bg="bg")
        self._shells["spotify"] = sh

        side = self._reg(tk.Frame(sh, bg=COLORS["bg"], padx=10, pady=10), bg="bg")
        self.sp_sidebar = side
        self.sp_logo = self._reg(tk.Label(side, text="LRed Music", bg=COLORS["bg"],
                                          fg=COLORS["fg"], font=(self.ui_family, 13, "bold"),
                                          anchor="w"), bg="bg", fg="fg")
        self.sp_logo.pack(fill=tk.X, pady=(0, 12))
        self.sp_nav = {}
        for key, _icon, _txt in _NAV_ITEMS:
            btn = tk.Button(side, text=self._nav_label(key), anchor="w",
                            relief=tk.FLAT, bd=0, cursor="hand2",
                            font=(self.ui_family, 11), padx=10, pady=6,
                            activebackground=COLORS["hover"], activeforeground=COLORS["fg"],
                            command=lambda k=key: self._nav_to(k))
            btn.pack(fill=tk.X, pady=1)
            self.sp_nav[key] = btn

        content = self._reg(tk.Frame(sh, bg=COLORS["bg"]), bg="bg")
        self.sp_content = content

        bar = self._reg(tk.Frame(sh, bg=COLORS["bg_secondary"], pady=6), bg="bg_secondary")
        self.sp_bar = bar

    def _build_shell_nuclear(self):
        """Nuclear — как плеер Nuclear: слева узкая иконочная рейка, сверху
        баннер «сейчас играет» (карточка + пульт), справа панель Очереди."""
        sh = self._reg(tk.Frame(self.root, bg=COLORS["bg"]), bg="bg")
        self._shells["nuclear"] = sh

        top = self._reg(tk.Frame(sh, bg=COLORS["bg_secondary"], pady=8), bg="bg_secondary")
        self.nu_top = top

        body = self._reg(tk.Frame(sh, bg=COLORS["bg"]), bg="bg")
        self.nu_body = body

        rail = self._reg(tk.Frame(body, bg=COLORS["bg"], padx=4, pady=6), bg="bg")
        self.nu_rail = rail
        self.nu_nav = {}
        for key, _icon, _txt in _NAV_ITEMS:
            btn = tk.Button(rail, text=self._rail_icon(key), relief=tk.FLAT, bd=0,
                            cursor="hand2", width=3,
                            font=(self.ui_family, 15), pady=6,
                            activebackground=COLORS["hover"], activeforeground=COLORS["fg"],
                            command=lambda k=key: self._nav_to(k))
            btn.pack(fill=tk.X, pady=2)
            self.nu_nav[key] = btn

        content = self._reg(tk.Frame(body, bg=COLORS["bg"]), bg="bg")
        self.nu_content = content

        qpanel = self._reg(tk.Frame(body, bg=COLORS["bg_secondary"], padx=8, pady=6),
                           bg="bg_secondary")
        self.nu_queue = qpanel
        self.queue_head = self._reg(tk.Label(qpanel, text=self.t("queue_title"),
                                             bg=COLORS["bg_secondary"], fg=COLORS["fg"],
                                             font=(self.ui_family, 11, "bold"), anchor="w"),
                                    bg="bg_secondary", fg="fg")
        self.queue_head.pack(fill=tk.X, pady=(0, 4))
        self.queue_tree = ttk.Treeview(qpanel, columns=("n", "artist", "title"),
                                       show="headings", style="Custom.Treeview",
                                       selectmode="browse", height=20)
        self.queue_tree.heading("n", text="#", anchor=tk.W)
        self.queue_tree.heading("artist", text=self.t("col_artist"), anchor=tk.W)
        self.queue_tree.heading("title", text=self.t("col_title"), anchor=tk.W)
        self.queue_tree.column("n", width=28, minwidth=28, anchor=tk.W, stretch=False)
        self.queue_tree.column("artist", width=90, minwidth=60, anchor=tk.W)
        self.queue_tree.column("title", width=120, minwidth=80, anchor=tk.W)
        self.queue_tree.tag_configure("even", background=COLORS["zebra"])
        self.queue_tree.tag_configure("odd", background=COLORS["bg_secondary"])
        self.queue_tree.tag_configure("playing", foreground=COLORS["accent"])
        self.queue_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        q_sb = ttk.Scrollbar(qpanel, orient=tk.VERTICAL, command=self.queue_tree.yview,
                             style="Custom.Vertical.TScrollbar")
        self.queue_tree.configure(yscrollcommand=q_sb.set)
        q_sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.queue_tree.bind("<Double-1>", self._on_queue_double_click)

    def _nb_forget_all(self):
        """Официально снимает все страницы с notebook (pane-менеджер их отпускает) —
        виджеты остаются живыми и могут показываться напрямую в слотах оболочек.
        Обратная операция — _nb_restore()."""
        for tid in list(self.notebook.tabs()):
            try:
                self.notebook.forget(tid)
            except tk.TclError:
                pass

    def _nb_restore(self):
        """Возвращает страницы на notebook (вид Default) и восстанавливает
        выбор активной вкладки."""
        if self.notebook.tabs():
            return  # страницы уже на месте
        for key in self._tab_order:
            self.notebook.add(self._tabs[key], text=self._tab_texts.get(key, key))
        try:
            self.notebook.select(self._tabs.get(self._active_tab_key, self._tabs["search"]))
        except tk.TclError:
            self.notebook.select(0)

    def _show_tab_page(self):
        """Spotify/Nuclear: notebook не упакован — активная страница кладётся
        в контент-слот напрямую (заголовки вкладок скрыты целиком; страницы —
        дети root, поэтому in_-упаковка легальна). В Default notebook сам
        управляет страницами — там вызов no-op."""
        if self.layout_key == "default" or not getattr(self, "_tabs", None):
            return
        slot = self._content_slot()
        if slot is None:
            return
        for w in self._tabs.values():
            w.pack_forget()
        w = self._tabs.get(getattr(self, "_active_tab_key", "search"))
        if w is not None:
            w.pack(in_=slot, fill=tk.BOTH, expand=True)

    def _page_anchor(self):
        """Виджет, перед которым ставится панель лирики в текущем виде:
        notebook в Default, активная страница в Spotify/Nuclear."""
        if self.layout_key != "default":
            return self._tabs.get(getattr(self, "_active_tab_key", "search"), self.notebook)
        return self.notebook

    def _content_slot(self):
        """Контейнер, в котором сейчас живёт notebook (для панели лирики)."""
        return {"default": self._shells.get("default"),
                "spotify": getattr(self, "sp_content", None),
                "nuclear": getattr(self, "nu_content", None)}.get(self.layout_key)

    def _nav_to(self, key):
        """Навигация сайдбара Spotify / рейки Nuclear: смена активной вкладки.
        В не-Default видах notebook скрыт — страница меняется напрямую,
        лента лениво грузится при первом открытии «Главная»."""
        if key not in self._tabs:
            return
        self._active_tab_key = key
        self._show_tab_page()
        if key == "rec" and not self._feed_loaded and not self._feed_refreshing:
            self._refresh_feed(manual=False)  # ленивая загрузка ленты
        self._apply_nav_highlight()

    def _current_nav_key(self):
        if self.notebook.tabs():  # Default: выбор живёт в notebook
            try:
                sel = str(self.notebook.select())
            except Exception:
                sel = None
            for key, w in self._tabs.items():
                if str(w) == sel:
                    return key
            return None
        return getattr(self, "_active_tab_key", None)

    def _apply_nav_highlight(self):
        """Активный пункт сайдбара/рейки: акцент + подложка, остальные — тихие."""
        active = self._current_nav_key()
        for nav in (getattr(self, "sp_nav", None), getattr(self, "nu_nav", None)):
            if not nav:
                continue
            for key, btn in nav.items():
                on = (key == active)
                try:
                    btn.configure(bg=COLORS["hover"] if on else COLORS["bg"],
                                  fg=COLORS["accent"] if on else COLORS["fg_secondary"])
                except tk.TclError:
                    pass

    def _apply_shell_theme(self):
        """Хук перекраски оболочек: сайдбар Spotify, рейка Nuclear, панель Очереди."""
        self._apply_nav_highlight()
        tree = getattr(self, "queue_tree", None)
        if tree is not None:
            tree.tag_configure("playing", foreground=COLORS["accent"])
            tree.tag_configure("even", background=COLORS["zebra"])
            tree.tag_configure("odd", background=COLORS["bg_secondary"])

    def _refresh_queue_panel(self):
        """Очередь Nuclear = текущий список воспроизведения (self.current_results).
        Дешёвая перерисовка; вызывается из _highlight_playing (список/позиция
        изменились) и _apply_interface (переключение вида)."""
        tree = getattr(self, "queue_tree", None)
        if tree is None or self.layout_key != "nuclear":
            return
        tree.delete(*tree.get_children())
        results = self.current_results or []
        for i, tr in enumerate(results, 1):
            playing = (i - 1 == self.current_track_idx and self.player.is_playing)
            tag = "playing" if playing else ("even" if (i - 1) % 2 == 0 else "odd")
            tree.insert("", tk.END,
                        values=(i, tr.get("artist", ""), tr.get("title", "")),
                        tags=(str(i - 1), tag))
        self.queue_head.configure(
            text=f"{self.t('queue_title')} · {len(results)}" if results else self.t("queue_title"))

    def _on_queue_double_click(self, event=None):
        """Двойной клик по Очереди Nuclear играет этот трек (тот же список)."""
        item = self.queue_tree.focus()
        if not item:
            return
        try:
            idx = int(self.queue_tree.item(item, "tags")[0])
        except Exception:
            return
        if 0 <= idx < len(self.current_results or []):
            self.play_track(idx)

    def _apply_interface(self, key, save=True):
        """Применяет вид интерфейса (v1.3.32): три настоящие раскладки на одних
        виджетах. Каждый вид — своя упаковка notebook/карточки/пульта и набор
        видимости (карточка/био/EQ/вкладки). save=True пишет config.ui.layout
        сразу (кнопка 🖼); в ⚙ применяется save=False — конфиг сохраняет _save.
        Старые значения v1.3.31 мигрируют в default (_INTERFACE_ALIASES)."""
        if key not in INTERFACES:
            return
        self.layout_key = key
        self._layout_var.set(key)
        spec = INTERFACES[key]
        try:
            self.root.geometry(spec["geometry"])
            self.root.minsize(*spec["minsize"])
        except tk.TclError:
            pass
        # --- спрятать всё, что переезжает между оболочками
        for sh in self._shells.values():
            sh.pack_forget()
        for w in (self.notebook, self.meta_panel, self.ctrl, self.status_label):
            w.pack_forget()
        # --- карточка трека: ВСЕГДА forget -> pack в каноническом порядке.
        # pack() на уже упакованном виджете переносит его в КОНЕЦ очереди
        # упаковщика — без forget обложка уезжает вправо от текста, а EQ —
        # мимо громкости. Поэтому: спрятать всё, показать нужное по порядку.
        for w in (self.cover_label, self.info_frame):
            w.pack_forget()
        if spec["card_cover"]:
            self.cover_label.pack(side=tk.LEFT, padx=(0, 12))
        self.info_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        for w in (self.meta_album_label, self.meta_genre_label, self.meta_bio_label):
            w.pack_forget()
        if spec["card_details"]:
            self.meta_album_label.pack(fill=tk.X)
            self.meta_genre_label.pack(fill=tk.X)
        if spec["card_bio"]:
            self.meta_bio_label.pack(fill=tk.X)
        # --- эквалайзер: frame целиком (пресет + ползунки неразделимы по месту)
        self.eq_frame.pack_forget()
        if spec["eq"]:
            self.eq_frame.pack(side=tk.RIGHT, padx=(0, 8))
        # --- вкладки: в Default видны, в Spotify/Nuclear навигация из сайдбара.
        # Notebook в этих видах вообще не показывается — активная страница
        # кладётся в слот напрямую (_show_tab_page), заголовков нет вовсе.
        self.notebook.configure(style="Custom.TNotebook" if spec["tabs"] else "NoTabs.TNotebook")
        sh = self._shells[key]
        if key == "default":
            # порядок как в v1.3.30: пульт, статус, карточка — снизу вверх
            self.ctrl.pack(in_=sh, fill=tk.X, side=tk.BOTTOM)
            self.status_label.pack(in_=sh, fill=tk.X, side=tk.BOTTOM)
            self.meta_panel.pack(in_=sh, fill=tk.X, side=tk.BOTTOM, padx=12, pady=(0, 6))
            for page in self._tabs.values():
                page.pack_forget()  # pages возвращает под управление notebook
            self._nb_restore()
            self.notebook.pack(in_=sh, fill=tk.BOTH, expand=True, padx=0, pady=0)
        elif key == "spotify":
            # player-бар: карточка слева, пульт занимает остальное;
            # статус — самая нижняя полоса окна
            self.status_label.pack(in_=sh, fill=tk.X, side=tk.BOTTOM)
            self.sp_bar.pack(side=tk.BOTTOM, fill=tk.X)
            self.meta_panel.pack(in_=self.sp_bar, side=tk.LEFT, fill=tk.Y)
            self.ctrl.pack(in_=self.sp_bar, side=tk.LEFT, fill=tk.BOTH, expand=True)
            self.sp_sidebar.pack(side=tk.LEFT, fill=tk.Y)
            self.sp_content.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            self._nb_forget_all()  # pane-менеджер отпускает страницы для прямого показа
            self._show_tab_page()
        else:  # nuclear
            # баннер «сейчас играет» сверху, рейка слева, Очередь справа
            self.nu_top.pack(side=tk.TOP, fill=tk.X)
            self.status_label.pack(in_=sh, fill=tk.X, side=tk.BOTTOM)
            self.nu_body.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
            self.meta_panel.pack(in_=self.nu_top, side=tk.LEFT, fill=tk.Y)
            self.ctrl.pack(in_=self.nu_top, side=tk.LEFT, fill=tk.BOTH, expand=True)
            self.nu_queue.pack(side=tk.RIGHT, fill=tk.Y)
            self.nu_rail.pack(side=tk.LEFT, fill=tk.Y)
            self.nu_content.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            self._nb_forget_all()  # pane-менеджер отпускает страницы для прямого показа
            self._show_tab_page()
        sh.pack(fill=tk.BOTH, expand=True)
        # Виджеты, упакованные через in_, остаются ДЕТЬМИ root — а оболочка
        # создана позже них и без этого рисуется ПОВЕРХ (контент не виден).
        # Опускаем шелл в самый низ стека root: контент (notebook/карточка/
        # пульт/статус/лирика) всегда выше и не перекрывается.
        sh.lower()
        # --- панель лирики переезжает вместе с содержимым (если открыта)
        if self._lyrics_open and getattr(self, "lyrics_panel", None) is not None:
            try:
                self.lyrics_panel.pack_forget()
                self.lyrics_panel.pack(in_=self._content_slot(), fill=tk.X,
                                       side=tk.BOTTOM, before=self._page_anchor())
            except tk.TclError:
                pass
        self._apply_nav_highlight()
        self._refresh_queue_panel()
        if save:
            self.config.setdefault("ui", {})["layout"] = key
            save_config(self.config)
            self._ui_set_status(self.t("status_layout", self.t(spec["name_key"])))

    def _open_settings(self):

        win = tk.Toplevel(self.root)
        win.title(self.t("settings_title"))
        win.configure(bg=COLORS["bg"])
        win.transient(self.root)
        win.resizable(False, False)
        self._dialog_themed = []
        dlg = lambda w, **spec: self._dialog_themed.append((w, spec)) or w
        _settings_hooks = []  # хуки чипов темы — снимаются при закрытии окна

        def _settings_destroyed(e=None):
            if e is not None and e.widget is not win:
                return
            self._dialog_themed = []
            for h in _settings_hooks:
                if h in self._theme_ui_hooks:
                    self._theme_ui_hooks.remove(h)

        win.bind("<Destroy>", _settings_destroyed)

        dlg(tk.Label(win, text=self.t("settings_queue"), bg=COLORS["bg"], fg=COLORS["accent"],
                 font=(self.ui_family, 10, "bold"), anchor="w"),
                 bg="bg", fg="accent").pack(fill="x", padx=16, pady=(14, 4))

        var_loop = tk.BooleanVar(value=self.loop_enabled)
        var_rec = tk.BooleanVar(value=self.recommend_on_end)
        var_fb = tk.BooleanVar(value=self.fallback_enabled)
        var_resume = tk.BooleanVar(value=self.resume_enabled)   # v1.3.29: ⏵ возобновление
        for var, label in ((var_loop, self.t("set_loop")),
                           (var_rec, self.t("set_rec")),
                           (var_fb, self.t("set_fb")),
                           (var_resume, self.t("set_resume"))):
            dlg(tk.Checkbutton(win, text=label, variable=var, bg=COLORS["bg"], fg=COLORS["fg"],
                           selectcolor=COLORS["bg_tertiary"], activebackground=COLORS["bg"],
                           activeforeground=COLORS["fg"], highlightthickness=0,
                           font=(self.ui_family, 9), anchor="w"),
                           bg="bg", fg="fg", selectcolor="bg_tertiary",
                           activebackground="bg", activeforeground="fg").pack(fill="x", padx=16, pady=2)

        row = dlg(tk.Frame(win, bg=COLORS["bg"]), bg="bg")
        row.pack(fill="x", padx=16, pady=(4, 6))
        dlg(tk.Label(row, text=self.t("set_fb_limit"), bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                 font=(self.ui_family, 9)), bg="bg", fg="fg_secondary").pack(side=tk.LEFT, padx=(0, 6))
        var_limit = tk.IntVar(value=self.fallback_limit)
        dlg(tk.Spinbox(row, from_=1, to=10, textvariable=var_limit, width=4,
                   bg=COLORS["bg_tertiary"], fg=COLORS["fg"], buttonbackground=COLORS["bg_tertiary"],
                   insertbackground=COLORS["fg"], relief=tk.FLAT,
                   font=(self.ui_family, 9)),
                   bg="bg_tertiary", fg="fg", buttonbackground="bg_tertiary", insertbackground="fg").pack(side=tk.LEFT)

        # ===== YouTube и 18+ =====
        dlg(tk.Label(win, text=self.t("set_yt_header"), bg=COLORS["bg"], fg=COLORS["accent_yt"],
                 font=(self.ui_family, 10, "bold"), anchor="w"),
                 bg="bg", fg="accent_yt").pack(fill="x", padx=16, pady=(10, 4))
        var_yt18 = tk.BooleanVar(value=self.yt18_enabled)
        dlg(tk.Checkbutton(win, text=self.t("set_yt18"), variable=var_yt18, bg=COLORS["bg"], fg=COLORS["fg"],
                       selectcolor=COLORS["bg_tertiary"], activebackground=COLORS["bg"],
                       activeforeground=COLORS["fg"], highlightthickness=0,
                       font=(self.ui_family, 9), anchor="w"),
                       bg="bg", fg="fg", selectcolor="bg_tertiary",
                       activebackground="bg", activeforeground="fg").pack(fill="x", padx=16, pady=2)
        dlg(tk.Label(win, text=self.t("set_yt_cookies"), bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                 font=(self.ui_family, 9), anchor="w"),
                 bg="bg", fg="fg_secondary").pack(fill="x", padx=16, pady=(4, 1))
        var_cookies = tk.StringVar(value=self.yt_cookies)
        dlg(tk.Entry(win, textvariable=var_cookies, bg=COLORS["bg_tertiary"], fg=COLORS["fg"],
                 insertbackground=COLORS["fg"], font=(self.ui_family, 9), relief=tk.FLAT,
                 highlightthickness=1, highlightcolor=COLORS["accent_yt"],
                 highlightbackground=COLORS["border"]),
                 bg="bg_tertiary", fg="fg", insertbackground="fg", highlightbackground="border"
                 ).pack(fill="x", padx=16, ipady=3)

        # ===== yt-dlp: версия + обновление одной кнопкой (v1.3.22) =====
        # Устаревший yt-dlp -> YouTube-поиск молча приходит пустым. Версию
        # узнаём в воркере (yt_dlp живёт и умирает в потомке), обновляем pip'ом.
        ytdlp_ver_lbl = dlg(tk.Label(win, text=self.t("set_ytdlp_ver", "..."),
                             bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                             font=(self.ui_family, 9), anchor="w"),
                            bg="bg", fg="fg_secondary")
        ytdlp_ver_lbl.pack(fill="x", padx=16, pady=(6, 1))

        from youtube_api import _version_tuple, MIN_YTDLP_VERSION

        def _set_ytdlp_ver_label(ver):
            try:
                vt = _version_tuple(ver)
                old = bool(vt) and vt < MIN_YTDLP_VERSION
                ytdlp_ver_lbl.configure(text=self.t("set_ytdlp_ver", ver or "?")
                                        + (self.t("set_ytdlp_old") if old else ""))
            except tk.TclError:
                pass  # окно настроек закрыли до ответа воркера

        ytdlp_btn = dlg(tk.Button(win, text=self.t("set_ytdlp_update"),
                        bg=COLORS["btn_bg"], fg=COLORS["fg"], relief=tk.FLAT, cursor="hand2",
                        font=(self.ui_family, 9), padx=10, pady=3),
                        bg="btn_bg", fg="fg")
        ytdlp_btn.pack(anchor="w", padx=16, pady=(2, 0))

        def _update_ytdlp_done(ok, ver, err=""):
            try:
                ytdlp_btn.configure(state="normal", text=self.t("set_ytdlp_update"))
                _set_ytdlp_ver_label(ver)
                self.status_label.configure(text=self.t("set_ytdlp_done", ver) if ok and ver
                                            else self.t("set_ytdlp_fail", err or "pip"))
            except Exception:
                pass

        def _update_ytdlp_click():
            ytdlp_btn.configure(state="disabled", text=self.t("set_ytdlp_updating"))
            self.status_label.configure(text=self.t("set_ytdlp_updating"))

            def worker():
                if getattr(sys, "frozen", False):
                    # v1.3.24: portable-сборка — pip внутри exe нет, обновление
                    # yt-dlp возможно только новой версией самого плеера
                    self._ui(lambda: _update_ytdlp_done(False, "", "portable: обновите плеер целиком"))
                    return
                err = ""
                try:
                    r = subprocess.run(
                        [sys.executable, "-m", "pip", "install", "-U", "yt-dlp"],
                        capture_output=True, text=True, timeout=600,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
                        if os.name == "nt" else 0,
                    )
                    ok = (r.returncode == 0)
                    err = (r.stderr or "").strip().splitlines()[-1][:60] if r.stderr and r.returncode else ""
                except Exception as e:
                    ok, err = False, str(e)[:60]
                try:
                    ver = self.yt_api.probe_version()
                except Exception:
                    ver = ""
                self._ui(lambda: _update_ytdlp_done(ok, ver, err))

            threading.Thread(target=worker, daemon=True).start()

        ytdlp_btn.configure(command=_update_ytdlp_click)
        if getattr(sys, "frozen", False):
            # v1.3.24: в переносимой сборке pip-обновление yt-dlp невозможно —
            # скрываем кнопку, версия встроенного yt-dlp остаётся видна в ⚙.
            ytdlp_btn.pack_forget()

        def _probe_ytdlp_async():
            threading.Thread(target=lambda: self._ui(
                lambda v=(self.yt_api.probe_version() or ""): _set_ytdlp_ver_label(v)
            ), daemon=True).start()

        _probe_ytdlp_async()

        # ===== SoundCloud =====
        dlg(tk.Label(win, text=self.t("set_sc_header"), bg=COLORS["bg"], fg=COLORS["accent_bc"],
                 font=(self.ui_family, 10, "bold"), anchor="w"),
                 bg="bg", fg="accent_bc").pack(fill="x", padx=16, pady=(10, 4))
        dlg(tk.Label(win, text=self.t("set_sc_cid"), bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                 font=(self.ui_family, 9), anchor="w"),
                 bg="bg", fg="fg_secondary").pack(fill="x", padx=16, pady=(4, 1))
        var_sc_cid = tk.StringVar(value=self.sc_cid_manual)
        dlg(tk.Entry(win, textvariable=var_sc_cid, bg=COLORS["bg_tertiary"], fg=COLORS["fg"],
                 insertbackground=COLORS["fg"], font=(self.ui_family, 9), relief=tk.FLAT,
                 highlightthickness=1, highlightcolor=COLORS["accent_bc"],
                 highlightbackground=COLORS["border"]),
                 bg="bg_tertiary", fg="fg", insertbackground="fg", highlightbackground="border"
                 ).pack(fill="x", padx=16, ipady=3)
        dlg(tk.Label(win, text=self.t("set_sc_cid_hint"), bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                 font=(self.ui_family, 8), anchor="w"),
                 bg="bg", fg="fg_secondary").pack(fill="x", padx=16, pady=(1, 0))

        # ===== Кэш (v1.3.20): лимит реально работает, разбивка, очистка =====
        dlg(tk.Label(win, text=self.t("set_cache_header"), bg=COLORS["bg"], fg=COLORS["accent_hh"],
                 font=(self.ui_family, 10, "bold"), anchor="w"),
                 bg="bg", fg="accent_hh").pack(fill="x", padx=16, pady=(10, 4))
        cm = get_cache_manager()
        st = cm.stats(force=True)
        cache_info_lbl = dlg(tk.Label(win, text=self.t("set_cache_info", st["audio"], st["covers"], st["lyrics"]),
                                  bg=COLORS["bg"], fg=COLORS["fg_secondary"], font=(self.ui_family, 9), anchor="w"),
                             bg="bg", fg="fg_secondary")
        cache_info_lbl.pack(fill="x", padx=16, pady=(0, 2))
        var_cache_limit = tk.IntVar(value=self.cache_limit_mb)
        cache_row = dlg(tk.Frame(win, bg=COLORS["bg"]), bg="bg")
        cache_row.pack(fill="x", padx=16, pady=(2, 2))
        dlg(tk.Label(cache_row, text=self.t("set_cache_limit"), bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                 font=(self.ui_family, 9)), bg="bg", fg="fg_secondary").pack(side=tk.LEFT, padx=(0, 6))
        dlg(tk.Spinbox(cache_row, from_=50, to=5000, increment=50, textvariable=var_cache_limit, width=7,
                   bg=COLORS["bg_tertiary"], fg=COLORS["fg"], buttonbackground=COLORS["bg_tertiary"],
                   insertbackground=COLORS["fg"], relief=tk.FLAT, font=(self.ui_family, 9)),
                   bg="bg_tertiary", fg="fg", buttonbackground="bg_tertiary", insertbackground="fg").pack(side=tk.LEFT)
        var_keep_audio = tk.BooleanVar(value=self.keep_audio_on_exit)
        dlg(tk.Checkbutton(win, text=self.t("set_cache_keep"), variable=var_keep_audio, bg=COLORS["bg"], fg=COLORS["fg"],
                       selectcolor=COLORS["bg_tertiary"], activebackground=COLORS["bg"],
                       activeforeground=COLORS["fg"], highlightthickness=0,
                       font=(self.ui_family, 9), anchor="w"),
                       bg="bg", fg="fg", selectcolor="bg_tertiary",
                       activebackground="bg", activeforeground="fg").pack(fill="x", padx=16, pady=2)

        def _clear_cache_click():
            if not messagebox.askyesno(self.t("settings_title"), self.t("cache_confirm")):
                return
            freed = cm.clear()
            st2 = cm.stats(force=True)
            cache_info_lbl.configure(text=self.t("set_cache_info", st2["audio"], st2["covers"], st2["lyrics"]))
            self.status_label.configure(text=self.t("cache_cleared", freed))
            log_info(f"[CACHE] Очищено из настроек: {freed} MB")

        dlg(tk.Button(win, text=self.t("set_cache_clear"), command=_clear_cache_click,
                  bg=COLORS["btn_bg"], fg=COLORS["fg"], relief=tk.FLAT, cursor="hand2",
                  font=(self.ui_family, 9), padx=10, pady=3),
                  bg="btn_bg", fg="fg").pack(anchor="w", padx=16, pady=(2, 0))

        # v1.3.26: самодиагностика — «фичи не работают» превращается в видимый
        # ответ, какой источник жив, а какой недоступен на этой машине
        dlg(tk.Button(win, text=self.t("diag_btn"), command=lambda: self._net_diagnostics(win),
                  bg=COLORS["btn_bg"], fg=COLORS["fg"], relief=tk.FLAT, cursor="hand2",
                  font=(self.ui_family, 9), padx=10, pady=3),
                  bg="btn_bg", fg="fg").pack(anchor="w", padx=16, pady=(2, 0))

        dlg(tk.Label(win, text=self.t("set_ui"), bg=COLORS["bg"], fg=COLORS["accent"],
                 font=(self.ui_family, 10, "bold"), anchor="w"),
                 bg="bg", fg="accent").pack(fill="x", padx=16, pady=(10, 4))
        var_icons = tk.BooleanVar(value=self.icon_mode == "emoji")
        dlg(tk.Checkbutton(win, text=self.t("set_icons"), variable=var_icons, bg=COLORS["bg"], fg=COLORS["fg"],
                       selectcolor=COLORS["bg_tertiary"], activebackground=COLORS["bg"],
                       activeforeground=COLORS["fg"], highlightthickness=0,
                       font=(self.ui_family, 9), anchor="w"),
                       bg="bg", fg="fg", selectcolor="bg_tertiary",
                       activebackground="bg", activeforeground="fg").pack(fill="x", padx=16, pady=2)

        # v1.3.32: вид интерфейса — радио-ряд (Default/Spotify/Nuclear).
        # Применяется в _save (там же пишется config.ui.layout); отмена возвращает
        # прежний вид. Быстрая смена — кнопка 🖼 в верхней панели.
        layout_row = dlg(tk.Frame(win, bg=COLORS["bg"]), bg="bg")
        layout_row.pack(fill="x", padx=16, pady=(4, 0))
        dlg(tk.Label(layout_row, text=self.t("set_layout"), bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                 font=(self.ui_family, 9)), bg="bg", fg="fg_secondary").pack(side=tk.LEFT, padx=(0, 8))
        self._layout_var.set(self.layout_key)
        for key in INTERFACES:
            dlg(tk.Radiobutton(layout_row, text=self.t(INTERFACES[key]["name_key"]),
                           variable=self._layout_var, value=key,
                           bg=COLORS["bg"], fg=COLORS["fg"], selectcolor=COLORS["bg_tertiary"],
                           activebackground=COLORS["bg"], activeforeground=COLORS["fg"],
                           highlightthickness=0, font=(self.ui_family, 9)),
                           bg="bg", fg="fg", selectcolor="bg_tertiary",
                           activebackground="bg", activeforeground="fg").pack(side=tk.LEFT, padx=(0, 8))

        # ===== Тема: свотчи-чипы — живой предпросмотр одним кликом без выпадающих списков =====
        theme_row = dlg(tk.Frame(win, bg=COLORS["bg"]), bg="bg")
        theme_row.pack(fill="x", padx=16, pady=(4, 0))
        dlg(tk.Label(theme_row, text=self.t("set_theme"), bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                 font=(self.ui_family, 9)), bg="bg", fg="fg_secondary").pack(side=tk.LEFT, padx=(0, 8))
        _theme_before_dialog = self.theme_key
        chips = {}
        for key in THEME_ORDER:
            pal = THEMES[key]
            chip = tk.Frame(theme_row, bg=pal["bg"], width=34, height=34, cursor="hand2",
                            highlightthickness=2, highlightbackground=pal["border"],
                            highlightcolor=pal["border"])
            chip.pack(side=tk.LEFT, padx=(0, 5), pady=2)
            chip.pack_propagate(False)
            tk.Frame(chip, bg=pal["accent"], height=8).pack(side=tk.BOTTOM, fill=tk.X)
            chips[key] = chip
            self._add_tooltip(chip, f"theme_{key}")
        self._settings_chips = chips  # доступ для тестов

        def _chip_handler(key):
            def handler(_e):
                self._theme_preview(key)
                return "break"
            return handler

        for key, chip in chips.items():
            LRed._bind_tree(chip, "<Button-1>", _chip_handler(key))

        theme_name_lbl = dlg(tk.Label(win, text=self._theme_name(self.theme_key),
                                      bg=COLORS["bg"], fg=COLORS["fg"],
                                      font=(self.ui_family, 9, "bold"), anchor="w"),
                             bg="bg", fg="fg")
        theme_name_lbl.pack(anchor="w", padx=16, pady=(2, 0))

        def _chip_rings():
            for k, ch in chips.items():
                ring = COLORS["fg"] if k == self.theme_key else THEMES[k]["border"]
                ch.configure(highlightbackground=ring, highlightcolor=ring)
            theme_name_lbl.configure(text=self._theme_name(self.theme_key))

        self._theme_ui_hooks.append(_chip_rings)
        _settings_hooks.append(_chip_rings)
        _chip_rings()

        btns = dlg(tk.Frame(win, bg=COLORS["bg"]), bg="bg")
        btns.pack(fill="x", padx=16, pady=(10, 14))

        def _save():
            self.loop_enabled = bool(var_loop.get())
            self.recommend_on_end = bool(var_rec.get())
            self.fallback_enabled = bool(var_fb.get())
            try:
                self.fallback_limit = max(1, min(10, int(var_limit.get())))
            except Exception:
                self.fallback_limit = MAX_FALLBACK_DEPTH
            self.config["queue"] = {
                "loop": self.loop_enabled,
                "repeat_one": self.repeat_one,  # 🔁 кнопка повтора — не затирается при сохранении ⚙
                "shuffle": self.shuffle_mode,   # 🔀 кнопка перемешивания — не затирается (v1.3.29)
                "recommend_on_end": self.recommend_on_end,
                "fallback_enabled": self.fallback_enabled,
                "fallback_limit": self.fallback_limit,
            }
            # ⏵ возобновление (v1.3.29): галочка применяется сразу;
            # last (трек+позиция) сохраняется в self.config и переживает ⚙
            self.resume_enabled = bool(var_resume.get())
            self.config.setdefault("playback", {})["resume"] = self.resume_enabled
            # YouTube 18+ и cookies — применяются сразу к следующему треку
            self.yt18_enabled = bool(var_yt18.get())
            self.yt_cookies = var_cookies.get().strip()
            self.config["youtube"] = {
                "allow_explicit": self.yt18_enabled,
                "cookies": self.yt_cookies,
            }
            self.icon_mode = "emoji" if var_icons.get() else "plain"
            self.config.setdefault("ui", {})["icon_mode"] = self.icon_mode
            # Вид интерфейса (v1.3.32): применяем выбранный и пишем в конфиг
            self._apply_interface(self._layout_var.get(), save=False)
            self.config.setdefault("ui", {})["layout"] = self.layout_key
            # Тема: сохраняем выбранную (предпросмотр уже применён на лету)
            self.config.setdefault("ui", {})["theme"] = self.theme_key
            self.config.setdefault("soundcloud", {})["client_id"] = var_sc_cid.get().strip() or None
            # Кэш (v1.3.20): лимит и персистентность аудио между запусками
            try:
                self.cache_limit_mb = max(50, min(5000, int(var_cache_limit.get())))
            except Exception:
                self.cache_limit_mb = 500
            self.config["cache_limit_mb"] = self.cache_limit_mb
            self.keep_audio_on_exit = bool(var_keep_audio.get())
            self.config["cache"] = {"keep_audio_on_exit": self.keep_audio_on_exit}
            get_cache_manager().set_limit(self.cache_limit_mb)
            get_cache_manager().cleanup(force=True)  # новый лимит применяем сразу
            save_config(self.config)
            # SoundCloud client_id — перепроверяем в фоне ПОСЛЕ сохранения конфига
            sc_cid = var_sc_cid.get().strip()
            if sc_cid != self.sc_cid_manual:
                self.sc_cid_manual = sc_cid
                threading.Thread(target=self._sc_reinit_worker, args=(sc_cid or None,), daemon=True).start()
            self._apply_icon_mode()
            log_info(f"[SETTINGS] loop={self.loop_enabled} repeat={self.repeat_one} rec={self.recommend_on_end} "
                     f"fb={self.fallback_enabled} limit={self.fallback_limit} shuffle={self.shuffle_mode} "
                     f"resume={self.resume_enabled} icons={self.icon_mode} "
                     f"theme={self.theme_key} "
                     f"yt18={self.yt18_enabled} cookies={'да' if self.yt_cookies else 'нет'} "
                     f"cache={self.cache_limit_mb}MB keep_audio={self.keep_audio_on_exit}")
            win.destroy()

        def _cancel():
            # Отмена возвращает тему, которая была до открытия окна
            if self.theme_key != _theme_before_dialog:
                self._set_theme(_theme_before_dialog, save=False)
            self._layout_var.set(self.layout_key)  # и режим интерфейса (v1.3.31)
            win.destroy()

        dlg(tk.Button(btns, text=self.t("set_save"), command=_save,
                  bg=COLORS["accent"], fg=COLORS["accent_fg"], relief=tk.FLAT, cursor="hand2",
                  font=(self.ui_family, 9, "bold"), padx=14, pady=4),
                  bg="accent", fg="accent_fg").pack(side=tk.RIGHT)
        dlg(tk.Button(btns, text=self.t("set_cancel"), command=_cancel,
                  bg=COLORS["btn_bg"], fg=COLORS["fg"], relief=tk.FLAT, cursor="hand2",
                  font=(self.ui_family, 9), padx=14, pady=4),
                  bg="btn_bg", fg="fg").pack(side=tk.RIGHT, padx=(0, 8))

        # Центрируем окно настроек над главным окном
        win.update_idletasks()
        try:
            w, h = win.winfo_reqwidth(), win.winfo_reqheight()
            x = self.root.winfo_x() + max(0, (self.root.winfo_width() - w) // 2)
            y = self.root.winfo_y() + max(0, (self.root.winfo_height() - h) // 3)
            win.geometry(f"+{x}+{y}")
        except Exception:
            pass

    def _sc_reinit_worker(self, manual):
        """Перечитывает SoundCloud client_id в фоне (настройки)."""
        try:
            self.sc_api.reinit_client_id(manual)
            ok = self.t("status_ok") if self.sc_api.client_id else self.t("status_no")
            self._ui_set_status(f"SC:{ok} | {self.t('ready')}")
        except Exception as e:
            log_error("SC reinit", e)

    def _apply_icon_mode(self):
        """Перерисовывает все иконки после смены набора (emoji <-> plain)."""
        FA.update(build_icons(self.icon_mode))
        emoji_font = self.icon_mode == "emoji"
        self.fa_font = load_font(self.root, size=14, emoji=emoji_font)
        self.fa_font_big = load_font(self.root, size=18, emoji=emoji_font)
        self.fa_font_small = load_font(self.root, size=11, emoji=emoji_font)

        self.settings_btn.configure(text=FA["settings"], font=self.fa_font_small)
        self.theme_btn.configure(text=FA["theme"], font=self.fa_font_small)
        self.layout_btn.configure(text=FA["layout"], font=self.fa_font_small)
        self.lang_ru_btn.configure(text=FA["flag_ru"])
        self.lang_en_btn.configure(text=FA["flag_us"])
        self.search_btn.configure(text=FA["search"], font=self.fa_font)
        self.prev_btn.configure(text=FA["prev"], font=self.fa_font_big)
        self.rewind_btn.configure(text=FA["rewind"], font=self.fa_font_big)
        self.forward_btn.configure(text=FA["forward"], font=self.fa_font_big)
        self.next_btn.configure(text=FA["next"], font=self.fa_font_big)
        self.stop_btn.configure(text=FA["stop"], font=self.fa_font_big)
        self.play_btn.configure(
            text=FA["pause"] if self.player.is_playing and not self.player.is_paused else FA["play"],
            font=self.fa_font_big)
        self.play_all_fav_btn.configure(text=FA["fav_play_all"], font=self.fa_font_big)
        self.del_fav_btn.configure(text=FA["fav_del"], font=self.fa_font_big)
        self.clear_fav_btn.configure(text=FA["fav_clear"], font=self.fa_font_big)
        # v1.3.32: навигация Spotify (иконка+текст) и рейки Nuclear (иконки)
        for _nav_key, _nav_btn in getattr(self, "sp_nav", {}).items():
            _nav_btn.configure(text=self._nav_label(_nav_key))
        for _nav_key, _nav_btn in getattr(self, "nu_nav", {}).items():
            _nav_btn.configure(text=self._rail_icon(_nav_key))

    def on_close(self):
        self._play_seq += 1
        # ⏵ возобновление (v1.3.29): запоминаем последний трек и секунду,
        # чтобы следующий запуск мог продолжить с того же места.
        self._save_resume_snapshot()
        self._cancel_sleep()
        # v1.3.20: аудио-кэш по умолчанию ПЕРЕЖИВАЕТ перезапуск (быстрый повтор
        # треков после закрытия) — при выходе только LRU-подрезка по лимиту.
        # Старое поведение (полная очистка) включается чекбоксом в ⚙.
        if self.keep_audio_on_exit:
            self.status_label.configure(text="Trimming cache...")
            self.root.update()
            self.player.trim_cache()
        else:
            self.status_label.configure(text="Cleaning cache before exit...")
            self.root.update()
            self.player.cleanup_all()
        save_config(self.config)
        self.player.cleanup()
        if self.tray_icon:
            try:
                self.tray_icon.stop()
            except:
                pass
        if self._update_job:
            self.root.after_cancel(self._update_job)
        log_info(f"[INFO] Exit. Version {VERSION}")
        self.root.destroy()
        os._exit(0)


def _set_low_priority():
    """Пониженный приоритет процесса: игра на low-end ПК всегда важнее музыки.
    Плееру CPU хватает и так (аудио — копеечная нагрузка), а при конкуренции
    за CPU планировщик сначала обслуживает игру, звук за счёт буфера
    микшера не заикается. Best-effort: не критично, если не сработало."""
    try:
        if sys.platform == "win32":
            import ctypes
            BELOW_NORMAL_PRIORITY_CLASS = 0x00004000
            handle = ctypes.windll.kernel32.GetCurrentProcess()
            ctypes.windll.kernel32.SetPriorityClass(handle, BELOW_NORMAL_PRIORITY_CLASS)
            log_info("[INFO] Приоритет процесса: BELOW_NORMAL (играм важнее)")
        elif hasattr(os, "nice"):
            os.nice(5)
            log_info("[INFO] Приоритет процесса понижен (nice +5)")
    except Exception as e:
        log_error("Приоритет процесса не изменён", e)


def main():
    _set_low_priority()
    # ===== МАСТЕР ПЕРВОГО ЗАПУСКА (v1.3.20) =====
    # Показывается ровно один раз: config.json создаётся load_config() на
    # первом старте, флага setup_done в нём ещё нет -> мастер -> выбор темы,
    # языка и базовых настроек -> setup_done=True. Все последующие запуски
    # (и обновления со старых версий, где пользователь уже всё настроил,
    # пропустив мастер через MP_SETUP=0) работают без мастера.
    # Тестам и kiosk-сценариям: MP_SETUP=0 отключает мастер без правки конфига.
    if os.environ.get("MP_SETUP", "1") != "0":
        try:
            cfg_probe = load_config()
        except Exception:
            cfg_probe = {}
        if not cfg_probe.get("setup_done"):
            try:
                import wizard
                wroot = tk.Tk()
                ok = wizard.run_wizard(wroot, app_version=VERSION)
                wroot.destroy()
                log_info(f"[INFO] Setup wizard finished={ok}")
            except Exception as e:
                # Мастер не должен уметь ломать запуск плеера: упал — пишем
                # в лог и продолжаем с дефолтами.
                log_error("Setup wizard", e)
                try:
                    cfg = load_config()
                    cfg["setup_done"] = True
                    save_config(cfg)
                except Exception:
                    pass
    root = tk.Tk()
    try:
        LRed(root)
    except Exception as e:
        # Краш при построении интерфейса больше не «молчит»: причина попадает
        # в player.log с полным трейсом, и если окно уже можно показать —
        # пользователь видит сообщение вместо тихо умершего процесса.
        log_error("КРАШ ПРИ ЗАПУСКЕ ИНТЕРФЕЙСА", e)
        try:
            messagebox.showerror(
                "LRed — ошибка запуска",
                f"Не удалось запустить плеер:\n{e}\n\nПодробности в player.log рядом с программой.")
        except Exception:
            pass
        raise
    root.mainloop()


if __name__ == "__main__":
    # v1.3.24: переносимая сборка (PyInstaller) — yt-dlp воркер живёт в том же
    # exe и запускается флагом --yt-worker (youtube_api._spawn_worker в frozen).
    # Протокол тот же, что у yt_worker.py: JSON в stdin, @@RESULT@ в stdout.
    if len(sys.argv) >= 2 and sys.argv[1] == "--yt-worker":
        import json as _json
        try:
            import yt_worker as _ytw
            _raw = sys.stdin.read()
            _params = _json.loads(_raw) if _raw.strip() else {}
            _params["cmd"] = sys.argv[2] if len(sys.argv) > 2 else ""
            _ytw._out(_ytw.run_params(_params))
        except Exception as _we:
            try:
                import yt_worker as _ytw
                _ytw._out({"status": "error", "err": str(_we)[:300]})
            except Exception:
                print("@@RESULT@" + _json.dumps({"status": "error", "err": str(_we)[:300]},
                                                ensure_ascii=True), flush=True)
            sys.exit(1)
        sys.exit(0)
    main()
