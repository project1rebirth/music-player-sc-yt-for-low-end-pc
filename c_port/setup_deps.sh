#!/usr/bin/env bash
# Скачивает и распаковывает dev-пакеты SDL2/SDL2_ttf в c_port/.deps (без root).
# Нужен только для сборки; рантайм-библиотеки (libSDL2, libmpg123, libsndfile)
# уже есть в системе.
set -e
cd "$(dirname "$0")"
mkdir -p .deps
cd .deps
apt-get download libsdl2-dev libsdl2-ttf-dev libsdl2-ttf-2.0-0
for f in *.deb; do dpkg -x "$f" .; done
rm -f *.deb
echo "OK: $(ls usr/include/SDL2/*.h | wc -l) заголовков SDL2 в .deps/usr/include/SDL2"
