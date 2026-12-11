/* config.h — настройки и плейлист прототипа (~/.config/lred-c) */
#ifndef LRED_CONFIG_H
#define LRED_CONFIG_H

#include <stddef.h>

typedef struct {
    float volume;
    int win_w, win_h;
    char last_dir[512];
} Config;

void conf_defaults(Config *c);
void conf_dir(char *out, size_t n);
int  conf_load(Config *c);                 /* 1 если файл был */
void conf_save(const Config *c);

int  playlist_save(char **items, int n);   /* в playlist.m3u, возвращает n */
int  playlist_restore(char ***out_items, int *out_n); /* только существующие файлы */

#endif
