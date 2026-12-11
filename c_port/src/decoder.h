/* decoder.h — унифицированный интерфейс декодера (MP3 через libmpg123, остальное через libsndfile) */
#ifndef LRED_DECODER_H
#define LRED_DECODER_H

typedef struct Decoder Decoder;

/* Открыть файл; при успехе заполняет rate, channels (>0), duration (сек; <0 если неизвестна). */
Decoder *dec_open(const char *path, int *rate, int *channels, double *duration);

/* Прочитать до max_frames интерливнутых s16-кадров. Возвращает число кадров (0 = конец/ошибка). */
long dec_read(Decoder *d, short *buf, long max_frames);

/* Перейти к абсолютному кадру. Возвращает позицию или -1 при ошибке. */
long dec_seek(Decoder *d, long frame);

void dec_close(Decoder *d);

#endif
