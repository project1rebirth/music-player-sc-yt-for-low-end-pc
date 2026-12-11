# LRed (LowRamed Music Player)

[English](README.en.md)

![Версия](https://img.shields.io/badge/версия-1.3.28-orange)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![Лицензия](https://img.shields.io/badge/лицензия-MIT-green)
![Тесты](https://img.shields.io/badge/тесты-800%2B%20проверок-brightgreen)
![CI](https://github.com/project1rebirth/LRed-Music-Player/actions/workflows/ci.yml/badge.png)

**LRed** (LowRamed) — легковесный музыкальный плеер для low-end ПК (Windows 10 1607+ и Linux). Смысл проекта: на слабой машине с 2–4 ГБ ОЗУ плеер почти не потребляет память и CPU — чтобы можно было играть в игры под музыку.

## Скачать (без установки)

- **EXE одним файлом**: [LRed portable для Windows](https://github.com/project1rebirth/LRed-Music-Player/releases/latest) — скачал zip, распаковал, запустил. Python и ffmpeg не нужны.
- **Через winget** (когда PR примут): `winget install Project1Rebirth.LRed`
- **Через scoop**: `scoop bucket add extras && scoop install lred` (когда PR примут)

## Скриншоты

| Поиск (8 источников) | Текст песни как в Spotify |
|---|---|
| ![Главное окно](docs/screenshots/main_dark.png) | ![Текст песни](docs/screenshots/lyrics_dark.png) |

| Лента рекомендаций | Профиль артиста |
|---|---|
| ![Рекомендации](docs/screenshots/recs_dark.png) | ![Профиль артиста](docs/screenshots/artist_dark.png) |

| Галерея 9 тем | Мастер первого запуска |
|---|---|
| ![Темы](docs/screenshots/themes_dark.png) | ![Мастер](docs/screenshots/wizard_theme.png) |
| ![Плейлисты](docs/screenshots/playlists_dark.png) | ![Импорт плейлиста](docs/screenshots/pl_dialog_dark.png) |

Главное окно в теме «Киберпанк»: ![Киберпанк](docs/screenshots/main_cyber.png)

## Возможности

- **8 источников аудио без API-ключей** — SoundCloud, Bandcamp, YouTube, Deezer (30-сек превью), iTunes (30-сек превью), Audius, HearThis.at (ремиксы/бутлеги), ccMixter (ремиксы под Creative Commons).
- **Профиль артиста** — ПКМ «Профиль артиста» (или двойной клик по колонке «Артист») открывает все треки автора с 6 источников; двойной клик запускает трек и делает весь список артиста очередью.
- **Импорт плейлистов (v1.3.28)** — вкладка «♦ Плейлисты»: по ссылке (YouTube / Spotify / Deezer — без ключей и логина), файлом (M3U/M3U8, PLS, XSPF, CSV из Exportify, TXT, JSON) или вставкой списка «Исполнитель - Трек» (VK Музыка, Яндекс Музыка, Apple Music и любые сервисы). Треки автоматически подбираются в источниках плеера (YouTube полными, дальше Deezer/Audius/HearThis), неподобранное подсвечивается; локальные mp3 и радио-стримы из M3U/PLS играются напрямую. Экспорт обратно — в M3U/TXT/JSON.
- **Лента рекомендаций** — вкладка «✨ Рекомендации»: персональные подборки по избранным и истории прослушиваний («Похоже на: …»), глобальные тренды Audius с фильтром по жанру и периоду; услышанное не повторяется.
- **Синхронный текст песни как в Spotify** — подсветка строки в такт вокалу (LRCLIB.net, локальные .lrc/.txt), клик по строке = перемотка, калибровка ±0.5 с, автоскролл с ручным режимом.
- **Эквалайзер** — 3 полосы + 6 пресетов; смена пресета не перезапускает трек (позиция и пауза сохраняются), анти-клиппинг limiter.
- **9 тем оформления** с живым предпросмотром (галерея 3×3, Ctrl+T) и валидатором контраста WCAG.
- **Мастер первого запуска** в стиле установщика Windows: тема → язык → доп. настройки.
- **Метаданные без ключей** — Deezer/iTunes/MusicBrainz/Wikipedia: обложки, жанр, год, биография артиста, окно «О треке».
- **Умная очередь и fallback** — битые/18+ треки не рвут очередь; после конца списка — рекомендации.

## Источники

| Источник | Тип контента | Без API-ключа |
|----------|--------------|---------------|
| SoundCloud | Полные треки | ✅ client_id парсится автоматически (или вписывается в ⚙) |
| Bandcamp | Полные треки | ✅ Поиск через autocomplete_elastic |
| YouTube | Полные треки | ✅ yt-dlp в отдельном процессе, включая 18+ через cookies |
| Deezer | 30-сек превью | ✅ Публичный API |
| iTunes | 30-сек превью | ✅ Публичный API |
| Audius | Полные треки | ✅ Децентрализованная платформа, реестр хостов api.audius.co |
| HearThis | Полные треки (ремиксы) | ✅ Публичный API v2 |
| ccMixter | Полные треки (CC-ремиксы) | ✅ Публичный API |

## Почему это дёшево для low-end

- **yt-dlp живёт в отдельном процессе** (`yt_worker.py`) — главный процесс никогда не импортирует yt_dlp (это −45–70 МБ ОЗУ); воркер запускается только на время поиска/скачивания YouTube и отдаёт память системе.
- **Полный импорт плеера — 63 МБ RSS**, работающий плеер — ~70–80 МБ ОЗУ (замеры стенда).
- Обложки декодируются через `Image.draft()`, буферы PIL закрываются сразу; `gc.collect()` после тяжёлых пайплайнов.
- Пониженный приоритет процесса (BELOW_NORMAL / nice +5) — игра всегда обслуживается первой; адаптивный UI-таймер 50/150 мс.
- Единый CacheManager (audio+covers+lyrics) с LRU-бюджетом 50–5000 МБ, настраиваемым в ⚙; играющий файл защищён от вытеснения.

## Установка и запуск

```bash
git clone https://github.com/project1rebirth/LRed-Music-Player.git
cd LRed-Music-Player
pip install -r requirements.txt
python music_player/main.py
```

FFmpeg ставить отдельно не нужно — pip-пакет `imageio-ffmpeg` приносит рабочий бинарник. Первый запуск откроет мастер настройки (тема → язык → остальное), дальше он не появляется.

На Windows достаточно Python 3.9+ с галочкой «tcl/tk» (в официальных сборщиках включён по умолчанию).

## Управление

- **Ctrl+T** — следующая тема (или 🎨 — галерея с предпросмотром)
- **Ctrl+F** — прыжок в поле поиска
- **Ctrl+L** — панель текста песни
- **ПКМ по треку** — Воспроизвести / В избранное / О треке / Профиль артиста
- **Двойной клик** — трек становится очередью (в поиске, избранном, ленте, плейлистах и профиле артиста)
- **♦ Плейлисты** — «Импорт…» (ссылка / файл / вставка списка), «Подобрать треки» (фоном, кнопка становится «Стоп»), двойной клик по неподобранному = подбор и игра; ПКМ по плейлисту — экспорт в M3U/TXT/JSON
- **🔁 (рядом с ⏭)** — повтор текущего трека по кругу; активная кнопка подсвечена акцентом темы
- **Клик по прогресс-бару** — перемотка
- ⚙ — настройки: источники, EQ, кэш, yt-dlp (версия + обновление одной кнопкой), цикл списка, fallback

## Тесты

Стенд — это 800+ проверок в `scripts/` (юниты + UI-проверки под Xvfb + живые e2e). Без сети:

```bash
pip install -r requirements.txt
python scripts/test_player_logic.py    # 88 проверок логики
python scripts/test_themes_units.py    # 69 проверок палитр
python scripts/test_lyrics_units.py    # 50 проверок текстов
python scripts/test_sc_hls.py          # 27 проверок HLS-сборки SoundCloud
python scripts/test_recommendations.py # 66 проверок ленты
python scripts/test_artist_profile.py  # 52 проверки профиля артиста
python scripts/test_history.py         # 26 проверок истории
python scripts/test_favorites.py       # 31 проверка избранного
python scripts/test_playlist_import.py # 87 проверок импорта плейлистов
```

UI-тесты требуют дисплей или Xvfb (`xvfb-run -a python scripts/test_lyrics_ui.py`, аудио — `SDL_AUDIODRIVER=dummy`). Живые тесты (`test_sources_live.py` и т.п.) ходят в реальные API и помечают блоки датацентра как SKIP, а не FAIL.

CI (`.github/workflows/ci.yml`) гоняет офлайн-часть стенда под `xvfb-run` на каждом push.

## Структура

```
music_player/          # приложение (запуск: python music_player/main.py)
  main.py              # UI и оркестрация (Tkinter)
  audio_player.py      # pygame-микшер, HLS-сборка, EQ через ffmpeg
  yt_worker.py         # воркер yt-dlp в отдельном процессе
  *_api.py             # источники: soundcloud/bandcamp/youtube/deezer/itunes/audius/hearthis/ccmixter
  artist_profile.py    # диспетчер профилей артистов (6 источников)
  recommendations.py   # сборщик ленты (тренды Audius + персонализация)
  history.py           # история прослушиваний (семена ленты)
  lyrics.py            # LRC-парсер, LRCLIB, панель текста
  themes.py            # 9 палитр + валидатор контраста
  wizard.py            # мастер первого запуска
  cache_manager.py     # единый LRU-кэш audio/covers/lyrics
  favorites_manager.py # избранное (атомарная запись + бэкап)
scripts/               # тестовый стенд (800+ проверок)
docs/screenshots/      # скриншоты для README
```

Подробная история версий с мотивацией каждого решения — [music_player/README.md](music_player/README.md), краткий список — [CHANGELOG.md](CHANGELOG.md).

## Правовая оговорка

Это клиент публичных API перечисленных сервисов; плеер сам не хостит и не раздаёт контент. Deezer и iTunes отдают только официальные 30-секундные превью. Полные треки воспроизводятся через публичные интерфейсы соответствующих платформ (SoundCloud, Audius, HearThis, ccMixter) — соблюдайте их условия использования. Проект не связан с этими платформами и не предназначен для обхода платного контента; YouTube-функционал основан на yt-dlp (Unlicense). Музыка в скриншотах — демонстрационные данные.

## Лицензия

[MIT](LICENSE)
