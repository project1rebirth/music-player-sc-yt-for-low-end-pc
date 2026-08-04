# Music Player v1.3.2

Легковесный аудиоплеер для low-end ПК (Windows 10 1607+).

## 6 источников аудио
| Источник | Тип | Без API-ключа |
|----------|-----|---------------|
| SoundCloud | Полные треки | ✅ client_id парсится автоматически |
| Bandcamp | Полные треки | ✅ Парсинг TralbumData |
| YouTube | Полные треки | ✅ yt-dlp, без FFmpeg |
| Deezer | 30-сек превью | ✅ Публичный API |
| iTunes | 30-сек превью | ✅ Публичный API |
| Audius | Полные треки | ✅ Децентрализованная платформа |

## Метаданные (без ключей)
- **Deezer** — жанры, обложки, альбомы
- **iTunes** — HQ обложки (1000x1000), жанры, год
- **MusicBrainz** — год релиза, альбом, Cover Art Archive
- **Wikipedia** — краткая биография артиста (ru/en)

Переключатель «Мета» в UI: Авто / Deezer / iTunes / MusicBrainz / Выкл.

## Архитектура
- Все мета-запросы через `urllib.request` (без `requests`)
- Сетевые запросы в `threading` — UI не фризит
- ОЗУ-кэш метаданных — повторные треки не грузятся из сети
- Мягкая обработка ошибок: нет интернета → просто пропускаем шаг

## Запуск
```bash
pip install -r requirements.txt
python main.py
```

## Зависимости
requests, Pillow, pygame, yt-dlp. Опционально: pystray, pynput.
