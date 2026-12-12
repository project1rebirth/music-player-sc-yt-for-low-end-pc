"""
Иконки — два набора:
1) EMOJI — нормальные цветные эмодзи (Segoe UI Emoji на Windows 10+,
   variation selector FE0F, чтобы ▶ ⏸ ⏹ ⏮ ⏭ рендерились иконками).
2) PLAIN — классические Unicode-символы из базового набора (стиль v1.3.5).

Переключаются в настройках (шестерёнка ⚙ в верхней панели).
Без внешних шрифтов и скачиваний.
"""
import tkinter.font as tkfont

# VS16 (\uFE0F) — переключает символ в "эмодзи"-режим, чтобы Windows
# рендерил ▶ ⏸ ⏹ ⏮ ⏭ цветными иконками, а не квадратиками/текстом.
_VS = "\ufe0f"

# Ключи совпадают с FA в main.py
ICONS_EMOJI = {
    "play": "▶" + _VS,           # ▶️
    "pause": "⏸" + _VS,          # ⏸️
    "stop": "⏹" + _VS,           # ⏹️
    "rewind": "⏪",              # ⏪
    "forward": "⏩",             # ⏩
    "prev": "⏮" + _VS,           # ⏮️
    "next": "⏭" + _VS,           # ⏭️
    "search": "🔍",              # лупа (была ⌕ — квадратик в большинстве шрифтов)
    "volume": "🔊",              # динамик
    "fav_play_all": "🎵",        # Play all (была ▶)
    "fav_del": "🗑" + _VS,        # корзина (была ❌)
    "fav_clear": "🧹",           # метла (была ✕)
    "fav_add": "♥",              # в дереве монохром надёжнее
    "fav_remove": "♡",
    "settings": "⚙" + _VS,       # шестерёнка
    "theme": "🎨",               # быстрая смена темы
    "lyrics": "🎤",              # текст песни (Spotify-стиль)
    "rec_refresh": "🔄",         # обновить ленту рекомендаций (v1.3.21)
    "repeat": "🔁",              # повтор текущего трека (v1.3.23)
    "shuffle": "🔀",             # перемешивание очереди (v1.3.29)
    "sleep": "⏱" + _VS,          # таймер сна (v1.3.29)
    "layout": "🖼" + _VS,        # режим интерфейса (v1.3.31)
    "pl_import": "📥",          # импорт плейлиста (v1.3.28)
    "pl_match": "🎯",           # подобрать треки плейлиста (v1.3.28)
    "pl_export": "📤",          # экспорт плейлиста (v1.3.28)
    "home": "🏠",               # «Главная» — навигация Spotify/Nuclear (v1.3.32)
    "library": "📚",            # «Медиатека» — навигация (v1.3.32)
    "playlist": "🎼",           # «Плейлисты» — навигация (v1.3.32)
    "queue": "📋",              # заголовок панели Очереди (v1.3.32)
    "flag_ru": "🇷🇺",
    "flag_us": "🇺🇸",
}

ICONS_PLAIN = {
    "play": "▶",
    "pause": "⏸",
    "stop": "⏹",
    "rewind": "⏪",
    "forward": "⏩",
    "prev": "⏮",
    "next": "⏭",
    "search": "⌕",
    "volume": "♪",
    "fav_play_all": "♫",
    "fav_del": "✖",
    "fav_clear": "✕",
    "fav_add": "♥",
    "fav_remove": "♡",
    "settings": "⚙",
    "theme": "◐",               # полукруг — классический символ темы
    "lyrics": "≡",               # строки текста песни
    "rec_refresh": "↻",          # обновить ленту (v1.3.21)
    "repeat": "↺",               # повтор текущего трека (v1.3.23)
    "shuffle": "⇄",              # перемешивание (U+21C4 — есть в DejaVu Sans)
    "sleep": "◷",                # таймер сна (U+25F7 — есть в DejaVu Sans;
                                 # U+23F1 stopwatch в DejaVu НЕТ — был бы квадрат)
    "layout": "▤",              # режим интерфейса (U+25A4 — есть в DejaVu Sans)
    "pl_import": "⤓",           # импорт плейлиста (v1.3.28)
    "pl_match": "◎",            # подобрать треки плейлиста (v1.3.28)
    "pl_export": "⤒",           # экспорт плейлиста (v1.3.28)
    # v1.3.32: навигация Spotify/Nuclear — только глифы из DejaVu Sans
    "home": "⌂",                # U+2302 house
    "library": "♫",             # библиотека (музыкальный стек)
    "playlist": "♬",            # U+266C beamed sixteenth notes
    "queue": "≣",               # U+2263 строки очереди
    # Флаги-эмодзи есть даже в старых системах — оставляем в обоих наборах
    "flag_ru": "🇷🇺",
    "flag_us": "🇺🇸",
}

_SETS = {"emoji": ICONS_EMOJI, "plain": ICONS_PLAIN}


def build_icons(mode="emoji"):
    """Возвращает словарь иконок для режима 'emoji' или 'plain'."""
    icons = dict(ICONS_EMOJI)  # база — на случай недостающих ключей
    icons.update(_SETS.get(mode, ICONS_EMOJI))
    return icons


_UI_FAMILY = None


def ui_family(root=None):
    """Семейство шрифта для текста интерфейса: "Segoe UI" на Windows (родной вид),
    на прочих системах — первый реально доступный шрифт с кириллицей.
    Раньше "Segoe UI" был захардкожен: Tk молча подставлял фолбэк, который на
    некоторых системах не имел кириллицы — текст превращался в квадратики."""
    global _UI_FAMILY
    if _UI_FAMILY is not None:
        return _UI_FAMILY
    try:
        fams = set(tkfont.families(root)) if root is not None else set(tkfont.families())
    except Exception:
        fams = set()
    for cand in ("Segoe UI", "Noto Sans", "DejaVu Sans", "Tahoma",
                 "Noto Sans SC", "Arial", "Helvetica"):
        if cand in fams:
            _UI_FAMILY = cand
            break
    else:
        _UI_FAMILY = "TkDefaultFont"  # последнее средство — встроенный шрифт Tk
    return _UI_FAMILY


def load_font(root, size=14, emoji=True):
    """Возвращает tkinter Font. Для эмодзи — Segoe UI Emoji / Noto Color Emoji."""
    candidates = (
        ["Segoe UI Emoji", "Noto Color Emoji", "Segoe UI Symbol", "DejaVu Sans",
         "Noto Sans Symbols", "Arial Unicode MS", "Lucida Sans Unicode"]
        if emoji else
        ["Segoe UI Symbol", "Segoe UI Emoji", "DejaVu Sans",
         "Noto Sans Symbols", "Arial Unicode MS", "Lucida Sans Unicode"]
    )
    for family in candidates:
        try:
            f = tkfont.Font(family=family, size=size)
            actual = f.actual("family")
            if actual and actual.lower() == family.lower():
                return f
        except Exception:
            continue
    return tkfont.Font(family="Arial", size=size)


def get_icon(name, mode="emoji"):
    """Возвращает unicode-символ иконки по имени (совместимость)."""
    return build_icons(mode).get(name, "")
