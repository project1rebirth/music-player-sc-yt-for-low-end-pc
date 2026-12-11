/* ui.h — окно, виджеты и отрисовка прототипа (SDL2 + SDL2_ttf) */
#ifndef LRED_UI_H
#define LRED_UI_H

#include <SDL.h>
#include <SDL_ttf.h>
#include <stdbool.h>

typedef struct {
    const char *title;
    char time_buf[40];
    double pos, dur;
    bool playing, loaded;
    float volume;
    char **items;
    int n_items;
    int scroll, selected, current;
    int mouse_x, mouse_y;
    bool seek_drag, vol_drag;
    double seek_drag_pos;   /* 0..1 при перетаскивании ползунка перемотки */
    const char *status;
} UiState;

typedef struct {
    int w, h;
    TTF_Font *font, *font_big;
    SDL_Rect seek, vol, btn_prev, btn_play, btn_stop, btn_next, list;
    int row_h, rows;
    int scroll;   /* прокрутка списка плейлиста */
} Ui;

int  ui_init(Ui *u, int w, int h);
void ui_resize(Ui *u, int w, int h);
int  ui_row_at(const Ui *u, int x, int y, int n_items);  /* индекс строки плейлиста или -1 */
void ui_draw(SDL_Renderer *ren, Ui *u, const UiState *st);
void ui_quit(Ui *u);

#endif
