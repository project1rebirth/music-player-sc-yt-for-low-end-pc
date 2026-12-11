/* main.c — склейка: плейлист, события, приложения действий + headless self-тест.
   Прототип нативного плеера на C (ветка experiment/c-port). Python-версия не меняется. */
#define _DEFAULT_SOURCE

#include <dirent.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

#include <SDL.h>

#include "audio.h"
#include "config.h"
#include "ui.h"

/* ---------- плейлист ---------- */

typedef struct {
    char **items;
    int n, cap;
} Playlist;

static const char *EXTS[] = {
    ".mp3", ".wav", ".flac", ".ogg", ".oga", ".opus", ".aiff", ".aif", NULL
};

static bool audio_ext(const char *name)
{
    const char *e = strrchr(name, '.');
    if (!e) return false;
    for (int i = 0; EXTS[i]; i++)
        if (!strcasecmp(e, EXTS[i])) return true;
    return false;
}

static void pl_add(Playlist *pl, const char *path)
{
    if (pl->n == pl->cap) {
        pl->cap = pl->cap ? pl->cap * 2 : 32;
        char **ni = realloc(pl->items, (size_t)pl->cap * sizeof *pl->items);
        if (!ni) return;
        pl->items = ni;
    }
    pl->items[pl->n++] = strdup(path);
}

static int cmp_str(const void *a, const void *b)
{
    return strcmp(*(char *const *)a, *(char *const *)b);
}

static void pl_scan(Playlist *pl, const char *dirpath, int depth)
{
    if (depth > 6) return;
    DIR *d = opendir(dirpath);
    if (!d) return;
    char *names[4096];
    int nn = 0;
    struct dirent *e;
    while ((e = readdir(d)) != NULL && nn < 4096) {
        if (e->d_name[0] == '.') continue;
        names[nn++] = strdup(e->d_name);
    }
    closedir(d);
    qsort(names, (size_t)nn, sizeof *names, cmp_str);
    char sub[1024];
    for (int i = 0; i < nn; i++) {
        snprintf(sub, sizeof sub, "%s/%s", dirpath, names[i]);
        struct stat sb;
        if (stat(sub, &sb) == 0 && S_ISDIR(sb.st_mode))
            pl_scan(pl, sub, depth + 1);
        else if (audio_ext(names[i]))
            pl_add(pl, sub);
        free(names[i]);
    }
}

static int pl_add_path(Playlist *pl, const char *path)
{
    struct stat sb;
    int before = pl->n;
    if (stat(path, &sb) == 0 && S_ISDIR(sb.st_mode))
        pl_scan(pl, path, 0);
    else if (audio_ext(path))
        pl_add(pl, path);
    return pl->n - before;
}

static void pl_remove(Playlist *pl, int i)
{
    if (i < 0 || i >= pl->n) return;
    free(pl->items[i]);
    memmove(pl->items + i, pl->items + i + 1,
            (size_t)(pl->n - i - 1) * sizeof *pl->items);
    pl->n--;
}

static void pl_free(Playlist *pl)
{
    for (int i = 0; i < pl->n; i++) free(pl->items[i]);
    free(pl->items);
    pl->items = NULL;
    pl->n = pl->cap = 0;
}

/* ---------- приложение ---------- */

typedef struct {
    Player *p;
    Playlist *pl;
    int cur, sel;
    char title[512];
    char status[256];
    SDL_Window *win;
} App;

static void display_name(char *out, size_t n, const char *path)
{
    const char *base = strrchr(path, '/');
    base = base ? base + 1 : path;
    snprintf(out, n, "%s", base);
    char *dot = strrchr(out, '.');
    if (dot && dot != out) *dot = '\0';
}

static void app_play_index(App *a, int i)
{
    if (i < 0 || i >= a->pl->n) return;
    if (player_load(a->p, a->pl->items[i]) != 0) {
        snprintf(a->status, sizeof a->status, "Не удалось открыть: %s",
                 a->pl->items[i]);
        return;
    }
    a->cur = i;
    a->sel = i;
    char name[512];
    display_name(name, sizeof name, a->pl->items[i]);
    snprintf(a->title, sizeof a->title, "%s", name);
    snprintf(a->status, sizeof a->status, "Играет: %d / %d", i + 1, a->pl->n);
    char wt[600];
    snprintf(wt, sizeof wt, "LRed C — %s", name);
    SDL_SetWindowTitle(a->win, wt);
}

static void app_stop(App *a)
{
    player_stop(a->p);
    a->cur = -1;
    a->title[0] = '\0';
    snprintf(a->status, sizeof a->status, "Остановлено");
    SDL_SetWindowTitle(a->win, "LRed C — прототип (ветка experiment/c-port)");
}

static void app_toggle(App *a)
{
    if (a->cur < 0) {
        if (a->pl->n > 0) app_play_index(a, 0);
        else snprintf(a->status, sizeof a->status, "Плейлист пуст");
        return;
    }
    if (player_playing(a->p)) {
        player_pause(a->p);
        snprintf(a->status, sizeof a->status, "Пауза");
    } else if (player_loaded(a->p)) {
        player_play(a->p);
        snprintf(a->status, sizeof a->status, "Продолжаю");
    }
}

static void app_next(App *a)
{
    if (a->pl->n == 0) return;
    app_play_index(a, (a->cur + 1) % a->pl->n);
}

static void app_prev(App *a)
{
    if (a->pl->n == 0) return;
    app_play_index(a, (a->cur - 1 + a->pl->n) % a->pl->n);
}

static void fmt_time(char *out, size_t n, double t)
{
    if (t < 0) { snprintf(out, n, "--:--"); return; }
    int s = (int)t;
    snprintf(out, n, "%d:%02d", s / 60, s % 60);
}

/* ---------- self-тест (headless, без GUI) ---------- */

static int checks_n = 0;

#define CHECK(cond, msg) do { \
    if (!(cond)) { fprintf(stderr, "SELFTEST FAIL: %s\n", msg); player_destroy(p); SDL_Quit(); return 1; } \
    checks_n++; \
} while (0)

static int selftest(char **files, int n)
{
    if (n < 1) {
        fprintf(stderr, "SELFTEST FAIL: нет файлов для теста\n");
        return 1;
    }
    if (SDL_Init(SDL_INIT_AUDIO) != 0) {
        fprintf(stderr, "SELFTEST FAIL: SDL_Init: %s\n", SDL_GetError());
        return 1;
    }
    Player *p = player_create();
    if (!p) {
        fprintf(stderr, "SELFTEST FAIL: player_create\n");
        SDL_Quit();
        return 1;
    }

    for (int i = 0; i < n; i++) {
        char msg[600];
        if (player_load(p, files[i]) != 0) {
            snprintf(msg, sizeof msg, "не открылся %s", files[i]);
            fprintf(stderr, "SELFTEST FAIL: %s\n", msg);
            player_destroy(p);
            SDL_Quit();
            return 1;
        }
        checks_n++;

        SDL_Delay(400);
        double pos = player_position(p), dur = player_duration(p);
        snprintf(msg, sizeof msg, "воспроизведение %s (pos=%.2f dur=%.2f)",
                 files[i], pos, dur);
        CHECK(player_loaded(p) && player_playing(p) && pos > 0.10 && pos < 0.50, msg);

        double target = (dur > 0) ? dur * 0.5 : 0.5;
        if (target > 1.0) target = 1.0;
        player_seek(p, target);
        SDL_Delay(200);
        pos = player_position(p);
        snprintf(msg, sizeof msg, "seek %.2f -> %.2f (%s)", target, pos, files[i]);
        CHECK(pos > target - 0.45 && pos <= target + 0.65, msg);

        player_pause(p);
        double p1 = player_position(p);
        SDL_Delay(220);
        pos = player_position(p);
        snprintf(msg, sizeof msg, "пауза: %.2f -> %.2f (%s)", p1, pos, files[i]);
        CHECK(pos < p1 + 0.10, msg);

        player_play(p);
        SDL_Delay(220);
        pos = player_position(p);
        snprintf(msg, sizeof msg, "продолжение: %.2f -> %.2f (%s)", p1, pos, files[i]);
        CHECK(pos > p1 + 0.03, msg);
    }

    /* автоматическая пометка «finished» на коротком файле */
    if (player_load(p, files[n - 1]) == 0 && player_duration(p) > 0 &&
        player_duration(p) <= 1.3) {
        SDL_Delay((Uint32)(player_duration(p) * 1000.0) + 900);
        CHECK(player_finished(p), "файл не достиг конца (finished)");
    }

    player_set_volume(p, 0.5f);
    CHECK(player_get_volume(p) > 0.49f && player_get_volume(p) < 0.51f, "громкость");

    printf("SELFTEST OK (%d проверок, %d файлов)\n", checks_n, n);
    player_destroy(p);
    SDL_Quit();
    return 0;
}

/* ---------- main (GUI) ---------- */

int main(int argc, char **argv)
{
    if (argc > 1 && strcmp(argv[1], "--selftest") == 0)
        return selftest(argv + 2, argc - 2);

    Config cfg;
    conf_load(&cfg);
    if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_AUDIO) != 0) {
        fprintf(stderr, "SDL_Init: %s\n", SDL_GetError());
        return 1;
    }

    SDL_Window *win = SDL_CreateWindow(
        "LRed C — прототип (ветка experiment/c-port)",
        SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED,
        cfg.win_w, cfg.win_h, SDL_WINDOW_RESIZABLE);
    if (!win) {
        fprintf(stderr, "SDL_CreateWindow: %s\n", SDL_GetError());
        return 1;
    }
    SDL_SetWindowMinimumSize(win, 720, 480);
    SDL_Renderer *ren = SDL_CreateRenderer(
        win, -1, SDL_RENDERER_ACCELERATED | SDL_RENDERER_PRESENTVSYNC);
    if (!ren)
        ren = SDL_CreateRenderer(win, -1, 0);
    if (!ren) {
        fprintf(stderr, "SDL_CreateRenderer: %s\n", SDL_GetError());
        return 1;
    }
    SDL_EventState(SDL_DROPFILE, SDL_ENABLE);

    int w = cfg.win_w, h = cfg.win_h;
    SDL_GetWindowSize(win, &w, &h);
    Ui ui;
    ui_init(&ui, w, h);   /* без шрифта текст не рисуется, но окно живёт */

    Playlist pl = {0};
    int added = 0;
    for (int i = 1; i < argc; i++)
        added += pl_add_path(&pl, argv[i]);
    int restored = (added == 0) ? playlist_restore(&pl.items, &pl.n) : 0;

    Player *p = player_create();
    player_set_volume(p, cfg.volume);

    App a = {p, &pl, -1, -1, "", "", win};
    char status[256];
    if (added > 0)
        app_play_index(&a, 0);   /* файлы переданы аргументами — стартуем сразу */
    else if (restored > 0)
        snprintf(status, sizeof status, "Плейлист восстановлен: %d трек(ов)", pl.n);
    else
        snprintf(status, sizeof status, "Готово — плейлист пуст");

    bool quit = false;
    bool seek_drag = false, vol_drag = false;
    double seek_drag_pos = 0.0;
    int mx = 0, my = 0;
    Uint32 last_frame = SDL_GetTicks();

    while (!quit) {
        SDL_Event ev;
        while (SDL_PollEvent(&ev)) {
            switch (ev.type) {
            case SDL_QUIT:
                quit = true;
                break;

            case SDL_DROPFILE:
                if (ev.drop.file) {
                    int na = pl_add_path(&pl, ev.drop.file);
                    if (na > 0) {
                        snprintf(status, sizeof status, "Добавлено: %d", na);
                        if (a.cur < 0) app_play_index(&a, 0);
                    } else {
                        snprintf(status, sizeof status,
                                 "Нет аудиофайлов: %s", ev.drop.file);
                    }
                    SDL_free(ev.drop.file);
                }
                break;

            case SDL_WINDOWEVENT:
                if (ev.window.event == SDL_WINDOWEVENT_SIZE_CHANGED) {
                    SDL_GetWindowSize(win, &w, &h);
                    ui_resize(&ui, w, h);
                }
                break;

            case SDL_MOUSEMOTION:
                mx = ev.motion.x;
                my = ev.motion.y;
                if (seek_drag) {
                    double f = (double)(mx - ui.seek.x) / (double)ui.seek.w;
                    if (f < 0) f = 0;
                    if (f > 1) f = 1;
                    seek_drag_pos = f;
                    double dur = player_duration(p);
                    if (dur > 0) player_seek(p, f * dur);
                } else if (vol_drag) {
                    double f = (double)(mx - ui.vol.x) / (double)ui.vol.w;
                    if (f < 0) f = 0;
                    if (f > 1) f = 1;
                    player_set_volume(p, (float)f);
                }
                break;

            case SDL_MOUSEBUTTONDOWN:
                if (ev.button.button != SDL_BUTTON_LEFT) break;
                mx = ev.button.x;
                my = ev.button.y;
                if (SDL_PointInRect(&(SDL_Point){mx, my}, &ui.btn_play)) {
                    app_toggle(&a);
                } else if (SDL_PointInRect(&(SDL_Point){mx, my}, &ui.btn_stop)) {
                    app_stop(&a);
                } else if (SDL_PointInRect(&(SDL_Point){mx, my}, &ui.btn_prev)) {
                    app_prev(&a);
                } else if (SDL_PointInRect(&(SDL_Point){mx, my}, &ui.btn_next)) {
                    app_next(&a);
                } else if (mx >= ui.seek.x - 6 && mx <= ui.seek.x + ui.seek.w + 6 &&
                           my >= ui.seek.y - 8 && my <= ui.seek.y + ui.seek.h + 8 &&
                           player_duration(p) > 0) {
                    seek_drag = true;
                    double f = (double)(mx - ui.seek.x) / (double)ui.seek.w;
                    if (f < 0) f = 0;
                    if (f > 1) f = 1;
                    seek_drag_pos = f;
                    player_seek(p, f * player_duration(p));
                } else if (mx >= ui.vol.x - 6 && mx <= ui.vol.x + ui.vol.w + 6 &&
                           my >= ui.vol.y - 8 && my <= ui.vol.y + ui.vol.h + 8) {
                    vol_drag = true;
                    double f = (double)(mx - ui.vol.x) / (double)ui.vol.w;
                    if (f < 0) f = 0;
                    if (f > 1) f = 1;
                    player_set_volume(p, (float)f);
                } else {
                    int idx = ui_row_at(&ui, mx, my, pl.n);
                    if (idx >= 0) {
                        a.sel = idx;
                        app_play_index(&a, idx);
                    }
                }
                break;

            case SDL_MOUSEBUTTONUP:
                seek_drag = false;
                vol_drag = false;
                break;

            case SDL_MOUSEWHEEL: {
                bool in_list = mx >= ui.list.x && mx < ui.list.x + ui.list.w &&
                               my >= ui.list.y && my < ui.list.y + ui.list.h;
                if (in_list) {
                    ui.scroll += (ev.wheel.y > 0) ? -3 : 3;
                    int maxs = pl.n - ui.rows;
                    if (ui.scroll > maxs) ui.scroll = (maxs > 0) ? maxs : 0;
                    if (ui.scroll < 0) ui.scroll = 0;
                } else {
                    float v = player_get_volume(p) + ((ev.wheel.y > 0) ? 0.05f : -0.05f);
                    player_set_volume(p, v);
                }
                break;
            }

            case SDL_KEYDOWN:
                switch (ev.key.keysym.sym) {
                case SDLK_SPACE: app_toggle(&a); break;
                case SDLK_s:     app_stop(&a); break;
                case SDLK_n:     app_next(&a); break;
                case SDLK_p:     app_prev(&a); break;
                case SDLK_LEFT:  player_seek(p, player_position(p) - 5.0);
                                 snprintf(status, sizeof status, "Перемотка −5 c"); break;
                case SDLK_RIGHT: player_seek(p, player_position(p) + 5.0);
                                 snprintf(status, sizeof status, "Перемотка +5 c"); break;
                case SDLK_UP:    player_set_volume(p, player_get_volume(p) + 0.05f); break;
                case SDLK_DOWN:  player_set_volume(p, player_get_volume(p) - 0.05f); break;
                case SDLK_DELETE:
                    if (a.sel >= 0 && a.sel < pl.n) {
                        if (a.sel == a.cur) {
                            player_stop(p);
                            a.cur = -1;
                            a.title[0] = '\0';
                        }
                        pl_remove(&pl, a.sel);
                        if (a.cur > a.sel) a.cur--;
                        a.sel = -1;
                        snprintf(status, sizeof status, "Убрано из плейлиста");
                    }
                    break;
                case SDLK_q: quit = true; break;
                }
                break;
            }
        }

        /* автопереход к следующему треку */
        if (a.cur >= 0 && player_finished(p)) {
            if (pl.n > 1) app_play_index(&a, (a.cur + 1) % pl.n);
            else app_stop(&a);
        }

        /* отрисовка */
        if (pl.n > 0 && ui.rows > 0) {
            int maxs = pl.n - ui.rows;
            if (ui.scroll > maxs) ui.scroll = (maxs > 0) ? maxs : 0;
            if (ui.scroll < 0) ui.scroll = 0;
        }

        UiState st;
        memset(&st, 0, sizeof st);
        st.title = a.title[0] ? a.title : "Ничего не играет";
        st.pos = player_position(p);
        st.dur = player_duration(p);
        st.playing = player_playing(p);
        st.loaded = player_loaded(p);
        st.volume = player_get_volume(p);
        st.items = pl.items;
        st.n_items = pl.n;
        st.scroll = ui.scroll;
        st.selected = a.sel;
        st.current = a.cur;
        st.mouse_x = mx;
        st.mouse_y = my;
        st.seek_drag = seek_drag;
        st.seek_drag_pos = seek_drag_pos;
        st.vol_drag = vol_drag;
        st.status = status;
        char tpos[16], tdur[16];
        fmt_time(tpos, sizeof tpos, st.pos);
        fmt_time(tdur, sizeof tdur, st.dur);
        snprintf(st.time_buf, sizeof st.time_buf, "%s / %s", tpos, tdur);
        ui_draw(ren, &ui, &st);

        /* ~60 fps */
        Uint32 now = SDL_GetTicks();
        if (now - last_frame < 15) SDL_Delay(15 - (now - last_frame));
        last_frame = now;
    }

    /* сохранение состояния */
    playlist_save(pl.items, pl.n);
    cfg.volume = player_get_volume(p);
    SDL_GetWindowSize(win, &cfg.win_w, &cfg.win_h);
    conf_save(&cfg);

    player_destroy(p);
    pl_free(&pl);
    ui_quit(&ui);
    SDL_DestroyRenderer(ren);
    SDL_DestroyWindow(win);
    SDL_Quit();
    return 0;
}
