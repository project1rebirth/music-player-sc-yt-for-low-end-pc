/* config.c — простой key=value конфиг + автосохранение плейлиста в m3u */
#include "config.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

void conf_dir(char *out, size_t n)
{
    const char *xdg = getenv("XDG_CONFIG_HOME");
    const char *home = getenv("HOME");
    if (xdg && *xdg)
        snprintf(out, n, "%s/lred-c", xdg);
    else if (home && *home)
        snprintf(out, n, "%s/.config/lred-c", home);
    else
        snprintf(out, n, ".");
}

static void conf_path(char *out, size_t n, const char *fname)
{
    char dir[640];
    conf_dir(dir, sizeof dir);
    snprintf(out, n, "%s/%s", dir, fname);
}

void conf_defaults(Config *c)
{
    c->volume = 0.8f;
    c->win_w = 860;
    c->win_h = 540;
    c->last_dir[0] = '\0';
}

int conf_load(Config *c)
{
    conf_defaults(c);
    char path[760];
    conf_path(path, sizeof path, "player.conf");
    FILE *f = fopen(path, "r");
    if (!f) return 0;
    char line[760];
    while (fgets(line, sizeof line, f)) {
        int wi, hi;
        float v;
        if (sscanf(line, "volume=%f", &v) == 1)
            c->volume = v;
        else if (sscanf(line, "win_w=%d", &wi) == 1)
            c->win_w = wi;
        else if (sscanf(line, "win_h=%d", &hi) == 1)
            c->win_h = hi;
        else if (strncmp(line, "last_dir=", 9) == 0) {
            snprintf(c->last_dir, sizeof c->last_dir, "%s", line + 9);
            size_t l = strlen(c->last_dir);
            while (l > 0 && (c->last_dir[l - 1] == '\n' || c->last_dir[l - 1] == '\r'))
                c->last_dir[--l] = '\0';
        }
    }
    fclose(f);
    if (c->volume < 0) c->volume = 0;
    if (c->volume > 1) c->volume = 1;
    if (c->win_w < 720) c->win_w = 720;
    if (c->win_h < 480) c->win_h = 480;
    return 1;
}

void conf_save(const Config *c)
{
    char dir[640], path[760];
    conf_dir(dir, sizeof dir);
    mkdir(dir, 0755);
    conf_path(path, sizeof path, "player.conf");
    FILE *f = fopen(path, "w");
    if (!f) return;
    fprintf(f, "volume=%.2f\nwin_w=%d\nwin_h=%d\nlast_dir=%s\n",
            (double)c->volume, c->win_w, c->win_h, c->last_dir);
    fclose(f);
}

int playlist_save(char **items, int n)
{
    char dir[640], path[760];
    conf_dir(dir, sizeof dir);
    mkdir(dir, 0755);
    conf_path(path, sizeof path, "playlist.m3u");
    FILE *f = fopen(path, "w");
    if (!f) return -1;
    fprintf(f, "#EXTM3U\n");
    for (int i = 0; i < n; i++)
        fprintf(f, "%s\n", items[i]);
    fclose(f);
    return n;
}

int playlist_restore(char ***out_items, int *out_n)
{
    *out_items = NULL;
    *out_n = 0;
    char path[760];
    conf_path(path, sizeof path, "playlist.m3u");
    FILE *f = fopen(path, "r");
    if (!f) return 0;
    char line[1024];
    int cap = 16, n = 0;
    char **items = malloc((size_t)cap * sizeof *items);
    if (!items) { fclose(f); return 0; }
    while (fgets(line, sizeof line, f)) {
        size_t l = strlen(line);
        while (l > 0 && (line[l - 1] == '\n' || line[l - 1] == '\r'))
            line[--l] = '\0';
        if (l == 0 || line[0] == '#') continue;
        if (access(line, F_OK) != 0) continue;
        if (n == cap) {
            cap *= 2;
            char **ni = realloc(items, (size_t)cap * sizeof *items);
            if (!ni) break;
            items = ni;
        }
        items[n++] = strdup(line);
    }
    fclose(f);
    if (n == 0) { free(items); return 0; }
    *out_items = items;
    *out_n = n;
    return n;
}
