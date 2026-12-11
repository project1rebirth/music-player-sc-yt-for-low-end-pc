#!/usr/bin/env python3
"""Ребрендинг: Music Player -> LRed (LowRamed Music Player), v1.3.27.

Точные замены с контролем числа вхождений (никаких слепых sed по истории:
старые записи CHANGELOG/music_player/README и служебные скрипты прошлых
релизов (make_release_1324/1325, inspect_release, push_release,
poll_build_1325) НЕ трогаем — там исторические имена реальных релизов).
"""
import io
import os
import re
import sys

ROOT = "/home/z/my-project"
fails = []


def rep(path, old, new, expect):
    p = os.path.join(ROOT, path)
    s = io.open(p, encoding="utf-8").read()
    n = s.count(old)
    if n != expect:
        fails.append(f"{path}: {n}x (ожидалось {expect}) :: {old[:60]!r}")
        return
    io.open(p, "w", encoding="utf-8").write(s.replace(old, new))
    print(f"ok  {path}: {n}x {old[:52]!r}")


def rex(path, pattern, repl):
    p = os.path.join(ROOT, path)
    s = io.open(p, encoding="utf-8").read()
    new, n = re.subn(pattern, repl, s)
    if n == 0:
        print(f"--  {path}: 0x {pattern} (без изменений)")
        return
    io.open(p, "w", encoding="utf-8").write(new)
    print(f"rx  {path}: {n}x {pattern}")


# --- 1. Класс/идентификатор LRed -> LRed в живых файлах -------------
LIVE = [
    "music_player/main.py",
    "music_player/utils.py",
    "music_player/lyrics.py",
    "music_player/metadata_api.py",
    "music_player/audius_api.py",
    "packaging/music_player.spec",
    ".github/workflows/release_exe.yml",
]
HISTORICAL = {
    "scripts/make_release_1324.py", "scripts/make_release_1325.py",
    "scripts/inspect_release.py", "scripts/push_release.py",
    "scripts/poll_build_1325.py",
}
for name in sorted(os.listdir(os.path.join(ROOT, "scripts"))):
    if name.endswith(".py") and os.path.join("scripts", name) not in HISTORICAL:
        LIVE.append(os.path.join("scripts", name))

for p in LIVE:
    rex(p, r"\bMusicPlayer\b", "LRed")

# --- 2. Слаг репозитория в живых файлах ------------------------------------
for p, n in [("music_player/lyrics.py", 1), ("README.md", 2),
             ("README.en.md", 2), ("scripts/make_social_preview.py", 2),
             ("scripts/probe_features_live.py", 1)]:
    s = io.open(os.path.join(ROOT, p), encoding="utf-8").read()
    c = s.count("music-player-sc-yt-for-low-end-pc")
    if c != n:
        fails.append(f"{p}: слаг репо {c}x (ожидалось {n})")
    else:
        io.open(os.path.join(ROOT, p), "w", encoding="utf-8").write(
            s.replace("music-player-sc-yt-for-low-end-pc", "LRed-Music-Player"))
        print(f"ok  {p}: слаг репо {c}x")

# --- 3. Точные замены -------------------------------------------------------
R = rep

R("music_player/main.py",
  "Music Player v1.3.24 (8 Engines + Metadata + Favorites + i18n + Icons + Threaded Playback)",
  "LRed (LowRamed Music Player) v1.3.27 (8 Engines + Metadata + Favorites + i18n + Icons + Threaded Playback)", 1)
R("music_player/main.py",
  'self.root.title(f"Music Player v{VERSION}")',
  'self.root.title(f"LRed v{VERSION}")', 2)
R("music_player/main.py",
  'pystray.Icon("music_player", icon_img, "Music Player", menu)',
  'pystray.Icon("lred", icon_img, "LRed", menu)', 1)
R("music_player/main.py",
  '"Music Player — ошибка запуска",', '"LRed — ошибка запуска",', 1)
R("music_player/main.py", 'VERSION = "1.3.26"', 'VERSION = "1.3.27"', 1)
# историческая точность: v1.3.24 вводил сборку именно под именем MusicPlayer.exe
# (этот файл сам применил на себя \bMusicPlayer\b->LRed — строки ниже восстановлены)
R("music_player/main.py",
  "v1.3.24: переносимая сборка Windows (LRed.exe, PyInstaller",
  "v1.3.24: переносимая сборка Windows (MusicPlayer.exe, PyInstaller", 1)

R("music_player/wizard.py",
  '"title": "Music Player — Первая настройка",', '"title": "LRed — Первая настройка",', 1)
R("music_player/wizard.py",
  '"app": "Music Player",', '"app": "LRed",', 2)
R("music_player/wizard.py",
  '"title": "Music Player — First-time Setup",', '"title": "LRed — First-time Setup",', 1)
R("music_player/wizard.py", 'WIZ_VERSION = "1.3.26"', 'WIZ_VERSION = "1.3.27"', 1)

R("music_player/lyrics.py", 'VERSION_TXT = "1.3.26"', 'VERSION_TXT = "1.3.27"', 1)

R("packaging/music_player.spec",
  '"""PyInstaller spec: переносимая сборка Music Player для Windows (v1.3.24).',
  '"""PyInstaller spec: переносимая сборка LRed (LowRamed Music Player) для Windows (v1.3.27).', 1)

R("LICENSE",
  "Copyright (c) 2026 Music Player contributors",
  "Copyright (c) 2026 LRed (LowRamed Music Player) contributors", 1)

# README.md (RU)
R("README.md", "# Music Player\n\n[English](README.en.md)",
  "# LRed (LowRamed Music Player)\n\n[English](README.en.md)", 1)
R("README.md", "версия-1.3.26-orange", "версия-1.3.27-orange", 1)
R("README.md", "[LRed portable для Windows]", "[LRed portable для Windows]", 1)
R("README.md", "Легковесный музыкальный плеер для low-end ПК",
  "**LRed** (LowRamed) — легковесный музыкальный плеер для low-end ПК", 1)
R("README.md", "`winget install Project1Rebirth.LRed`",
  "`winget install Project1Rebirth.LRed`", 1)
R("README.md", "scoop install musicplayer`", "scoop install lred`", 1)
R("README.md",
  "git clone https://github.com/<ваш-аккаунт>/music-player.git\ncd music-player",
  "git clone https://github.com/project1rebirth/LRed-Music-Player.git\ncd LRed-Music-Player", 1)

# README.en.md (EN)
R("README.en.md", "# Music Player\n\n[Русский](README.md)",
  "# LRed (LowRamed Music Player)\n\n[Русский](README.md)", 1)
R("README.en.md", "version-1.3.26-orange", "version-1.3.27-orange", 1)
R("README.en.md", "[LRed portable for Windows]", "[LRed portable for Windows]", 1)
R("README.en.md", "A lightweight music player for low-end PCs",
  "**LRed** (LowRamed) — a lightweight music player for low-end PCs", 1)
R("README.en.md", "`winget install Project1Rebirth.LRed`",
  "`winget install Project1Rebirth.LRed`", 1)
R("README.en.md", "scoop install musicplayer`", "scoop install lred`", 1)
R("README.en.md",
  "git clone https://github.com/<your-account>/music-player.git\ncd music-player",
  "git clone https://github.com/project1rebirth/LRed-Music-Player.git\ncd LRed-Music-Player", 1)

# music_player/README.md — заголовок + новая секция v1.3.27
R("music_player/README.md", "# Music Player v1.3.26", "# LRed v1.3.27", 1)
R("music_player/README.md",
  "## Что нового в v1.3.26 (текст для локальных файлов и ремиксов + самодиагностика)",
  "## Что нового в v1.3.27 (ренейм: LRed)\n"
  "- Проект переименован в **LRed** (расшифровка — LowRamed): заголовок окна, трей и мастер — «LRed»; "
  "User-Agent всех API — `LRed/<версия>` (контакт LRCLIB ведёт на новый адрес репо); Audius `app_name` — `LRed`; "
  "класс плеера — `LRed`; LICENSE — «LRed contributors».\n"
  "- Портативная сборка — `LRed.exe` в зипе `LRed_v1.3.27_win64_portable.zip` (PyInstaller spec и release-workflow переехали на новое имя).\n"
  "- Репозиторий: `project1rebirth/LRed-Music-Player` — GitHub сам редиректит старый адрес, ссылки из прошлых версий продолжают работать.\n"
  "- Код-логика не менялась: только бренд, ссылки и версия (1.3.27). Social preview перерисован под LRed.\n\n"
  "## Что нового в v1.3.26 (текст для локальных файлов и ремиксов + самодиагностика)", 1)

# CHANGELOG.md — новая запись сверху
R("CHANGELOG.md",
  "## v1.3.26 — текст для локальных файлов и ремиксов + самодиагностика сети",
  "## v1.3.27 — ренейм: LRed (LowRamed Music Player)\n"
  "- **Проект переименован в LRed** (расшифровка — LowRamed): репозиторий — `LRed-Music-Player`; "
  "заголовок окна/трей/мастер — «LRed»; User-Agent всех API — `LRed/<версия>` (LRCLIB-контакт ведёт на новый адрес); "
  "Audius `app_name` — `LRed`; класс плеера — `LRed`; LICENSE — «LRed contributors».\n"
  "- **Портативная сборка** — теперь `LRed.exe` в зипе `LRed_v1.3.27_win64_portable.zip` (PyInstaller spec и release_exe.yml переехали на новое имя).\n"
  "- Social preview перерисован под LRed (`assets/social_preview.png`); README (ru/en) — новый бренд, бейдж версии 1.3.27, имена winget (`Project1Rebirth.LRed`) и scoop (`lred`) на будущее.\n"
  "- Код-логика не менялась — только бренд, ссылки и версия. Старые ссылки GitHub редиректятся автоматически.\n\n"
  "## v1.3.26 — текст для локальных файлов и ремиксов + самодиагностика сети", 1)

# Social preview: заголовок и подзаголовок
R("scripts/make_social_preview.py", '"MUSIC PLAYER"', '"LRED"', 1)
R("scripts/make_social_preview.py",
  '"Лёгкий музыкальный плеер для слабых ПК — 2–4 ГБ ОЗУ",',
  '"LowRamed — лёгкий музыкальный плеер для слабых ПК — 2–4 ГБ ОЗУ",', 1)

# Тестовые стенды: докстринги и ассерт заголовка окна
R("scripts/test_player_logic.py", "Тесты Music Player v1.3.9:", "Тесты LRed (с v1.3.9):", 1)
R("scripts/test_player_logic.py",
  'root.title() == f"Music Player v{M.VERSION}"',
  'root.title() == f"LRed v{M.VERSION}"', 1)
R("scripts/test_sources_live.py", "Живой e2e-тест всех 6 источников Music Player:",
  "Живой e2e-тест всех 8 источников LRed:", 1)
R("scripts/test_themes_units.py", "Юнит-тесты системы тем Music Player v1.3.17:",
  "Юнит-тесты системы тем LRed (с v1.3.17):", 1)

# --- 4. Остаточные проверки -------------------------------------------------
print("\n=== ОСТАТКИ (ожидаются только исторические) ===")
pat = re.compile(r"\bMusicPlayer\b|music-player-sc-yt-for-low-end-pc")
for dirp, skipnames in [("music_player", None), ("packaging", None),
                        (".github/workflows", None), ("scripts", None),
                        (".", {"README.md", "README.en.md", "CHANGELOG.md",
                               "LICENSE", "make_social_preview.py"})]:
    d = os.path.join(ROOT, dirp)
    for name in sorted(os.listdir(d)):
        if skipnames is not None and name not in skipnames:
            continue
        if skipnames is None and not (name.endswith((".py", ".spec", ".yml", ".md"))):
            continue
        if dirp == "scripts" and name in HISTORICAL:
            continue
        p = os.path.join(d, name)
        if not os.path.isfile(p):
            continue
        s = io.open(p, encoding="utf-8", errors="replace").read()
        hits = [f"L{i+1}" for i, ln in enumerate(s.splitlines())
                if pat.search(ln)]
        if hits:
            print(f"    {os.path.join(dirp, name)}: {', '.join(hits[:8])}")

if fails:
    print("\n!!! ПРОВАЛЫ:")
    for f in fails:
        print("   ", f)
    sys.exit(1)
print("\nREBRAND OK")
