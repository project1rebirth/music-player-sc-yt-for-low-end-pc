# LRed (LowRamed Music Player)

[Русский](README.md)

![Version](https://img.shields.io/badge/version-1.3.32-orange)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Tests](https://img.shields.io/badge/tests-800%2B%20checks-brightgreen)
![CI](https://github.com/project1rebirth/LRed-Music-Player/actions/workflows/ci.yml/badge.png)

**LRed** (LowRamed) — a lightweight music player for low-end PCs (Windows 10 1607+ and Linux). The point: on a weak machine with 2–4 GB of RAM the player barely touches memory or CPU — so you can play games while listening to music.

## Download (no installation)

- **Single EXE**: [LRed portable for Windows](https://github.com/project1rebirth/LRed-Music-Player/releases/latest) — download the zip, unzip, run. No Python, no ffmpeg needed.
- **Via winget** (once the PR lands): `winget install Project1Rebirth.LRed`
- **Via scoop**: `scoop bucket add extras && scoop install lred` (once the PR lands)

## Screenshots

| Search (8 sources) | Spotify-style synced lyrics |
|---|---|
| ![Main window](docs/screenshots/main_dark.png) | ![Lyrics](docs/screenshots/lyrics_dark.png) |

| Recommendations feed | Artist profile |
|---|---|
| ![Recommendations](docs/screenshots/recs_dark.png) | ![Artist](docs/screenshots/artist_dark.png) |

| 9-theme gallery | First-run wizard |
|---|---|
| ![Themes](docs/screenshots/themes_dark.png) | ![Wizard](docs/screenshots/wizard_theme.png) |

Main window in the Cyberpunk theme: ![Cyberpunk](docs/screenshots/main_cyber.png)

## Features

- **8 audio sources, zero API keys** — SoundCloud, Bandcamp, YouTube, Deezer (30-sec previews), iTunes (30-sec previews), Audius, HearThis.at (remixes/bootlegs), ccMixter (Creative Commons remixes).
- **Artist profile** — right-click "Artist profile" (or double-click the artist column) opens the author's tracks from 6 sources; double-click starts a track and queues the whole artist list.
- **Three interface shells (v1.3.32)** — 🖼 in the top bar or radios in ⚙, three real layouts over the same live lists: **Default** (tabs on top, track card and controls at the bottom — as it was), **Spotify** (sidebar navigation "Home / Search / Your Library / Playlists", tabs hidden, slim player bar at the bottom with cover, progress and volume) and **Nuclear** (icon rail on the left, "now playing" banner with controls and EQ on top, Queue panel on the right — double-click plays a track). The choice survives relaunch (v1.3.31 values migrate to Default) and combines with all 9 themes.
- **Reliable storage (v1.3.30)** — config.json, history.json and playlists are written atomically with a .bak backup: a power cut or killed process no longer wipes settings/history to defaults; None durations from APIs and 404 covers no longer crash search or spam requests.
- **Quality-of-life (v1.3.29)** — 🔀 shuffle that never repeats within a pass, ⏱ sleep timer (15–90 min with countdown), hotkeys (Space — play/pause, Ctrl+→/← — track, Ctrl+↑/↓ — volume, Delete — remove from favorites/playlist, Ctrl+1..4 — tabs, F5 — refresh), "Copy: artist — track" in all context menus, and ⏵ resume of the last track from the saved second after relaunch.
- **Playlist import (v1.3.28)** — the "♦ Playlists" tab: by link (YouTube / Spotify / Deezer — no keys or login), by file (M3U/M3U8, PLS, XSPF, Exportify CSV, TXT, JSON) or by pasting an "Artist - Track" list (VK Music, Yandex Music, Apple Music and any other service). Tracks are matched automatically in the player's sources (YouTube full tracks first, then Deezer/Audius/HearThis); unmatched rows stay marked. Local mp3 files and radio streams from M3U/PLS play directly. Export back to M3U/TXT/JSON.
- **Recommendations feed** — the "✨ Recommendations" tab: personal picks from favorites and listening history ("Similar to: …"), global Audius trends with genre and period filters; already-heard tracks are excluded.
- **Spotify-style synced lyrics** — current line highlighted in time with the vocals (LRCLIB.net, local .lrc/.txt files), click a line to seek, ±0.5 s calibration, auto-scroll with manual mode.
- **Equalizer** — 3 bands + 6 presets; changing a preset does not restart the track (position and pause survive), limiter anti-clipping.
- **9 UI themes** with live preview (3×3 gallery, Ctrl+T) and a WCAG contrast validator.
- **First-run wizard** styled like a Windows installer: theme → language → extras.
- **Metadata without keys** — Deezer/iTunes/MusicBrainz/Wikipedia: covers, genre, year, artist bio, "About track" window.
- **Smart queue and fallback** — broken/18+ tracks never break the queue; after the list ends — recommendations.

## Sources

| Source | Content | API-key free |
|--------|---------|--------------|
| SoundCloud | Full tracks | ✅ client_id parsed automatically (or set in ⚙) |
| Bandcamp | Full tracks | ✅ Search via autocomplete_elastic |
| YouTube | Full tracks | ✅ yt-dlp in a separate process, incl. 18+ via cookies |
| Deezer | 30-sec previews | ✅ Public API |
| iTunes | 30-sec previews | ✅ Public API |
| Audius | Full tracks | ✅ Decentralized, host registry api.audius.co |
| HearThis | Full tracks (remixes) | ✅ Public API v2 |
| ccMixter | Full tracks (CC remixes) | ✅ Public API |

## Why it is cheap on low-end hardware

- **yt-dlp lives in a separate process** (`yt_worker.py`) — the main process never imports yt_dlp (that is 45–70 MB of RAM saved); the worker only runs while YouTube search/download is active, then the memory goes back to the system.
- **Full player import — 63 MB RSS**, running player — ~70–80 MB RAM (bench measurements).
- Covers are decoded via `Image.draft()`, PIL buffers are closed immediately; `gc.collect()` after heavy pipelines.
- Below-normal process priority (BELOW_NORMAL / nice +5) — the game is always served first; adaptive UI timer 50/150 ms.
- A single CacheManager (audio+covers+lyrics) with an LRU budget of 50–5000 MB configurable in ⚙; the file being played is protected from eviction.

## Install and run

```bash
git clone https://github.com/project1rebirth/LRed-Music-Player.git
cd LRed-Music-Player
pip install -r requirements.txt
python music_player/main.py
```

No need to install FFmpeg separately — the `imageio-ffmpeg` pip package ships a working binary. The first launch opens the setup wizard (theme → language → extras); it never nags again.

On Windows, Python 3.9+ with "tcl/tk" enabled (on by default in official installers) is enough.

## Controls

- **Ctrl+T** — next theme (🎨 opens the gallery with live preview)
- **Ctrl+F** — jump to the search box
- **Ctrl+L** — lyrics panel
- **Right-click a track** — Play / Favorite / About track / Artist profile
- **Double-click** — the track becomes a queue (search, favorites, feed, playlists, artist profile)
- **♦ Playlists** — "Import…" (link / file / pasted list), "Match tracks" (in background, button turns into "Stop"), double-click an unmatched row = match & play; right-click a playlist — export to M3U/TXT/JSON
- **🔁 (next to ⏭)** — repeat the current track; the active button is highlighted with the theme accent
- **Click the progress bar** — seek
- ⚙ — settings: sources, EQ, cache, yt-dlp (version + one-click update), loop, fallback

## Tests

The bench is 800+ checks in `scripts/` (unit + UI checks under Xvfb + live e2e). Offline ones:

```bash
pip install -r requirements.txt
python scripts/test_player_logic.py    # 88 logic checks
python scripts/test_themes_units.py    # 69 palette checks
python scripts/test_lyrics_units.py    # 50 lyrics checks
python scripts/test_sc_hls.py          # 27 SoundCloud HLS checks
python scripts/test_recommendations.py # 66 feed checks
python scripts/test_artist_profile.py  # 52 artist profile checks
python scripts/test_history.py         # 26 history checks
python scripts/test_favorites.py       # 31 favorites checks
python scripts/test_playlist_import.py # 87 playlist import checks
```

UI tests need a display or Xvfb (`xvfb-run -a python scripts/test_lyrics_ui.py`, audio — `SDL_AUDIODRIVER=dummy`). Live tests (`test_sources_live.py` etc.) hit real APIs and mark datacenter blocks as SKIP, not FAIL.

CI (`.github/workflows/ci.yml`) runs the offline part of the bench under `xvfb-run` on every push.

## Structure

```
music_player/          # the app (run: python music_player/main.py)
  main.py              # UI and orchestration (Tkinter)
  audio_player.py      # pygame mixer, HLS assembly, ffmpeg EQ
  yt_worker.py         # yt-dlp worker in a separate process
  *_api.py             # sources: soundcloud/bandcamp/youtube/deezer/itunes/audius/hearthis/ccmixter
  artist_profile.py    # artist profile dispatcher (6 sources)
  recommendations.py   # feed builder (Audius trends + personalization)
  history.py           # listening history (feed seeds)
  playlist_manager.py  # playlists storage (playlists.json, atomic + backup)
  playlist_import.py   # import: YouTube/Spotify/Deezer links, M3U/PLS/XSPF/CSV/TXT/JSON, matcher
  lyrics.py            # LRC parser, LRCLIB, lyrics panel
  themes.py            # 9 palettes + contrast validator
  wizard.py            # first-run wizard
  cache_manager.py     # single LRU cache audio/covers/lyrics
  favorites_manager.py # favorites (atomic write + backup)
scripts/               # test bench (800+ checks)
docs/screenshots/      # screenshots used by the README
```

Detailed per-version history (with the reasoning behind each decision) — [music_player/README.md](music_player/README.md); a compact list — [CHANGELOG.md](CHANGELOG.md).

## Legal notice

This is a client of the public APIs of the listed services; the player does not host or distribute content itself. Deezer and iTunes only provide official 30-second previews. Full tracks are played via the public interfaces of the respective platforms (SoundCloud, Audius, HearThis, ccMixter) — please follow their terms of use. The project is not affiliated with these platforms and is not intended to bypass paid content; the YouTube functionality is based on yt-dlp (Unlicense). Music in the screenshots is demo data.

## License

[MIT](LICENSE)
