#!/usr/bin/env bash
# Сборка + headless self-тест C-прототипа:
# генерирует короткие тестовые файлы через ffmpeg (mp3/ogg/flac/wav),
# запускает ./lred_c --selftest с dummy-драйверами SDL (без звука и экрана).
set -e
cd "$(dirname "$0")"

make -s

MEDIA=.deps/test_media
mkdir -p "$MEDIA"
if [ ! -f "$MEDIA/a.mp3" ]; then
    ffmpeg -loglevel error -y -f lavfi -i "sine=frequency=440:duration=3" -codec:a libmp3lame -q:a 4 "$MEDIA/a.mp3"
    ffmpeg -loglevel error -y -f lavfi -i "sine=frequency=660:duration=3" -codec:a libvorbis  "$MEDIA/b.ogg"
    ffmpeg -loglevel error -y -f lavfi -i "sine=frequency=520:duration=3" -codec:a flac       "$MEDIA/c.flac"
    ffmpeg -loglevel error -y -f lavfi -i "sine=frequency=380:duration=3"                     "$MEDIA/d.wav"
    ffmpeg -loglevel error -y -f lavfi -i "sine=frequency=590:duration=1" -codec:a libmp3lame -q:a 4 "$MEDIA/s.mp3"
fi

export SDL_VIDEODRIVER=dummy
export SDL_AUDIODRIVER=dummy
./lred_c --selftest "$MEDIA/a.mp3" "$MEDIA/b.ogg" "$MEDIA/c.flac" "$MEDIA/d.wav" "$MEDIA/s.mp3"
