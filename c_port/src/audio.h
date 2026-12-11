/* audio.h — плеер: SDL-аудио + поток декодирования с кольцевым буфером */
#ifndef LRED_AUDIO_H
#define LRED_AUDIO_H

#include <stdbool.h>

typedef struct Player Player;

Player *player_create(void);

/* Загрузить файл и сразу начать воспроизведение. 0 — успех. */
int  player_load(Player *p, const char *path);
void player_play(Player *p);            /* продолжить после паузы */
void player_pause(Player *p);
void player_stop(Player *p);            /* остановить и выгрузить */
void player_seek(Player *p, double sec);

double player_position(Player *p);
double player_duration(Player *p);
bool   player_playing(Player *p);       /* реально выводит звук */
bool   player_finished(Player *p);      /* дошёл до конца — основному циклу нужен следующий трек */
bool   player_loaded(Player *p);

void  player_set_volume(Player *p, float v);   /* 0..1 */
float player_get_volume(Player *p);

void player_destroy(Player *p);

#endif
