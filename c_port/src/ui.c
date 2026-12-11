/* ui.c — отрисовка: шапка с названием, ползунки, транспорт (векторные иконки), плейлист, статус */
#include "ui.h"

#include <stdio.h>
#include <string.h>

/* палитра (тёмная, акцент LRed) */
static const SDL_Color C_BG     = {23, 23, 28, 255};
static const SDL_Color C_LISTBG = {26, 26, 32, 255};
static const SDL_Color C_TRACK  = {44, 44, 52, 255};
static const SDL_Color C_ACC    = {229, 72, 77, 255};
static const SDL_Color C_ACC_TX = {238, 110, 113, 255};
static const SDL_Color C_BTN    = {36, 36, 44, 255};
static const SDL_Color C_BTN_H  = {52, 52, 62, 255};
static const SDL_Color C_THUMB  = {240, 240, 245, 255};
static const SDL_Color C_TXT    = {232, 232, 236, 255};
static const SDL_Color C_DIM    = {150, 150, 160, 255};
static const SDL_Color C_ICON   = {225, 225, 230, 255};
static const SDL_Color C_ROWCUR = {66, 34, 38, 255};
static const SDL_Color C_ROWSEL = {52, 52, 64, 255};
static const SDL_Color C_ROWHOV = {34, 34, 42, 255};

static const char *FONT_CANDIDATES[] = {
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/chinese/NotoSansSC-Regular.ttf",
    NULL
};

int ui_init(Ui *u, int w, int h)
{
    memset(u, 0, sizeof *u);
    if (TTF_Init() != 0)
        return -1;
    for (int i = 0; FONT_CANDIDATES[i]; i++) {
        u->font = TTF_OpenFont(FONT_CANDIDATES[i], 15);
        u->font_big = TTF_OpenFont(FONT_CANDIDATES[i], 20);
        if (u->font && u->font_big)
            break;
        if (u->font) TTF_CloseFont(u->font);
        if (u->font_big) TTF_CloseFont(u->font_big);
        u->font = u->font_big = NULL;
    }
    ui_resize(u, w, h);
    return 0;
}

void ui_resize(Ui *u, int w, int h)
{
    u->w = w;
    u->h = h;
    u->row_h = 26;

    u->seek.x = 16;
    u->seek.y = 58;
    u->seek.w = w - 32;
    u->seek.h = 10;

    int bw = 44, gap = 12;
    int bx = (w - (4 * bw + 3 * gap)) / 2;
    int by = 86;
    u->btn_prev.x = bx;             u->btn_prev.y = by;
    u->btn_prev.w = bw;             u->btn_prev.h = 36;
    u->btn_play.x = bx + bw + gap;  u->btn_play.y = by;
    u->btn_play.w = bw;             u->btn_play.h = 36;
    u->btn_stop.x = bx + 2 * (bw + gap); u->btn_stop.y = by;
    u->btn_stop.w = bw;             u->btn_stop.h = 36;
    u->btn_next.x = bx + 3 * (bw + gap); u->btn_next.y = by;
    u->btn_next.w = bw;             u->btn_next.h = 36;

    u->vol.w = 170;
    u->vol.x = w - u->vol.w - 48;
    u->vol.y = by + 13;
    u->vol.h = 10;

    u->list.x = 16;
    u->list.y = 140;
    u->list.w = w - 32;
    u->list.h = h - u->list.y - 34;
    u->rows = (u->list.h > 0) ? u->list.h / u->row_h : 0;
}

int ui_row_at(const Ui *u, int x, int y, int n_items)
{
    if (x < u->list.x || x >= u->list.x + u->list.w)
        return -1;
    if (y < u->list.y || y >= u->list.y + u->list.h)
        return -1;
    int idx = u->scroll + (y - u->list.y) / u->row_h;
    if (idx < 0 || idx >= n_items) return -1;
    return idx;
}

/* --- вспомогательные вещи --- */

static const char *fit_text(TTF_Font *f, const char *s, int max_w)
{
    static char buf[512];
    size_t len = strlen(s);
    if (len >= sizeof buf) len = sizeof buf - 1;
    memcpy(buf, s, len);
    buf[len] = '\0';
    int w = 0, h = 0;
    if (TTF_SizeUTF8(f, buf, &w, &h) != 0) return buf;
    if (w <= max_w) return buf;
    int dw = 0, dh = 0;
    if (TTF_SizeUTF8(f, "\xe2\x80\xa6", &dw, &dh) != 0) dw = 10; /* «…» */
    while (len > 0) {
        --len;
        while (len > 0 && ((unsigned char)buf[len] & 0xC0) == 0x80)
            --len;
        buf[len] = '\0';
        if (TTF_SizeUTF8(f, buf, &w, &h) != 0) continue;
        if (w + dw <= max_w) {
            size_t bl = strlen(buf);
            if (bl + 3 < sizeof buf) {
                buf[bl] = '\xe2'; buf[bl + 1] = '\x80'; buf[bl + 2] = '\xa6';
                buf[bl + 3] = '\0';
            }
            return buf;
        }
    }
    buf[0] = '\0';
    return buf;
}

static void draw_text(SDL_Renderer *ren, TTF_Font *f, const char *s,
                      int x, int y, SDL_Color c, int max_w)
{
    if (!f || !s || !*s) return;
    if (max_w > 0) s = fit_text(f, s, max_w);
    SDL_Surface *sur = TTF_RenderUTF8_Blended(f, s, c);
    if (!sur) return;
    SDL_Texture *tex = SDL_CreateTextureFromSurface(ren, sur);
    if (tex) {
        SDL_Rect dst = {x, y, sur->w, sur->h};
        SDL_RenderCopy(ren, tex, NULL, &dst);
        SDL_DestroyTexture(tex);
    }
    SDL_FreeSurface(sur);
}

static void draw_text_right(SDL_Renderer *ren, TTF_Font *f, const char *s,
                            int right_x, int y, SDL_Color c)
{
    if (!f) return;
    int tw = 0, th = 0;
    if (TTF_SizeUTF8(f, s, &tw, &th) != 0) return;
    draw_text(ren, f, s, right_x - tw, y, c, 0);
}

static void draw_text_center(SDL_Renderer *ren, TTF_Font *f, const char *s,
                             int cx, int y, SDL_Color c)
{
    if (!f) return;
    int tw = 0, th = 0;
    if (TTF_SizeUTF8(f, s, &tw, &th) != 0) return;
    draw_text(ren, f, s, cx - tw / 2, y, c, 0);
}

static void fill_tri(SDL_Renderer *ren, float x1, float y1, float x2, float y2,
                     float x3, float y3, SDL_Color c)
{
    SDL_Vertex v[3] = {
        {{x1, y1}, c, {0, 0}},
        {{x2, y2}, c, {0, 0}},
        {{x3, y3}, c, {0, 0}},
    };
    SDL_RenderGeometry(ren, NULL, v, 3, NULL, 0);
}

static const char *basename_of(const char *p)
{
    const char *s = strrchr(p, '/');
    return s ? s + 1 : p;
}

static void draw_btn(SDL_Renderer *ren, SDL_Rect b, bool hover)
{
    if (hover) SDL_SetRenderDrawColor(ren, C_BTN_H.r, C_BTN_H.g, C_BTN_H.b, 255);
    else       SDL_SetRenderDrawColor(ren, C_BTN.r, C_BTN.g, C_BTN.b, 255);
    SDL_RenderFillRect(ren, &b);
}

void ui_draw(SDL_Renderer *ren, Ui *u, const UiState *st)
{
    SDL_SetRenderDrawColor(ren, C_BG.r, C_BG.g, C_BG.b, 255);
    SDL_RenderClear(ren);

    SDL_Point mp = {st->mouse_x, st->mouse_y};

    /* шапка: название + время */
    draw_text(ren, u->font_big, st->title, 16, 12, C_TXT, u->w - 250);
    draw_text_right(ren, u->font, st->time_buf, u->w - 16, 20, C_DIM);

    /* ползунок перемотки */
    SDL_SetRenderDrawColor(ren, C_TRACK.r, C_TRACK.g, C_TRACK.b, 255);
    SDL_RenderFillRect(ren, &u->seek);
    double frac = st->seek_drag ? st->seek_drag_pos
                                : (st->dur > 0 ? st->pos / st->dur : 0.0);
    if (frac < 0) frac = 0;
    if (frac > 1) frac = 1;
    SDL_Rect sf = u->seek;
    sf.w = (int)(u->seek.w * frac);
    SDL_SetRenderDrawColor(ren, C_ACC.r, C_ACC.g, C_ACC.b, 255);
    SDL_RenderFillRect(ren, &sf);
    SDL_Rect thumb = {(int)(u->seek.x + u->seek.w * frac) - 5,
                      u->seek.y - 4, 10, u->seek.h + 8};
    SDL_SetRenderDrawColor(ren, C_THUMB.r, C_THUMB.g, C_THUMB.b, 255);
    SDL_RenderFillRect(ren, &thumb);

    /* транспорт */
    draw_btn(ren, u->btn_prev, SDL_PointInRect(&mp, &u->btn_prev));
    draw_btn(ren, u->btn_play, SDL_PointInRect(&mp, &u->btn_play));
    draw_btn(ren, u->btn_stop, SDL_PointInRect(&mp, &u->btn_stop));
    draw_btn(ren, u->btn_next, SDL_PointInRect(&mp, &u->btn_next));

    SDL_Rect bar;
    /* prev: планка + треугольник влево */
    bar.x = u->btn_prev.x + 8; bar.y = u->btn_prev.y + 9;
    bar.w = 4;                 bar.h = 18;
    SDL_SetRenderDrawColor(ren, C_ICON.r, C_ICON.g, C_ICON.b, 255);
    SDL_RenderFillRect(ren, &bar);
    fill_tri(ren, (float)u->btn_prev.x + 30, (float)u->btn_prev.y + 9,
                  (float)u->btn_prev.x + 30, (float)u->btn_prev.y + 27,
                  (float)u->btn_prev.x + 14, (float)u->btn_prev.y + 18, C_ICON);

    /* play/pause */
    if (st->playing) {
        bar.x = u->btn_play.x + 13; bar.y = u->btn_play.y + 9;
        bar.w = 6;                  bar.h = 18;
        SDL_RenderFillRect(ren, &bar);
        bar.x = u->btn_play.x + 25;
        SDL_RenderFillRect(ren, &bar);
    } else {
        fill_tri(ren, (float)u->btn_play.x + 15, (float)u->btn_play.y + 9,
                      (float)u->btn_play.x + 15, (float)u->btn_play.y + 27,
                      (float)u->btn_play.x + 33, (float)u->btn_play.y + 18, C_ICON);
    }

    /* stop: квадрат */
    bar.x = u->btn_stop.x + 14; bar.y = u->btn_stop.y + 11;
    bar.w = 16;                 bar.h = 14;
    SDL_RenderFillRect(ren, &bar);

    /* next: треугольник вправо + планка */
    fill_tri(ren, (float)u->btn_next.x + 14, (float)u->btn_next.y + 9,
                  (float)u->btn_next.x + 14, (float)u->btn_next.y + 27,
                  (float)u->btn_next.x + 30, (float)u->btn_next.y + 18, C_ICON);
    bar.x = u->btn_next.x + 32; bar.y = u->btn_next.y + 9;
    bar.w = 4;                  bar.h = 18;
    SDL_RenderFillRect(ren, &bar);

    /* громкость */
    SDL_SetRenderDrawColor(ren, C_TRACK.r, C_TRACK.g, C_TRACK.b, 255);
    SDL_RenderFillRect(ren, &u->vol);
    SDL_Rect vf = u->vol;
    vf.w = (int)(u->vol.w * st->volume);
    SDL_SetRenderDrawColor(ren, C_ACC.r, C_ACC.g, C_ACC.b, 255);
    SDL_RenderFillRect(ren, &vf);
    SDL_Rect vthumb = {u->vol.x + vf.w - 4, u->vol.y - 3, 9, u->vol.h + 6};
    SDL_SetRenderDrawColor(ren, C_THUMB.r, C_THUMB.g, C_THUMB.b, 255);
    SDL_RenderFillRect(ren, &vthumb);
    char vol_label[16];
    snprintf(vol_label, sizeof vol_label, "%d%%", (int)(st->volume * 100.0f + 0.5f));
    draw_text(ren, u->font, vol_label, u->vol.x + u->vol.w + 10, u->vol.y - 4, C_DIM, 0);
    draw_text_right(ren, u->font, "Громкость:", u->vol.x - 10, u->vol.y - 4, C_DIM);

    /* плейлист */
    SDL_SetRenderDrawColor(ren, C_LISTBG.r, C_LISTBG.g, C_LISTBG.b, 255);
    SDL_RenderFillRect(ren, &u->list);
    if (st->n_items == 0) {
        draw_text_center(ren, u->font, "Плейлист пуст — перетащите сюда файлы или папку",
                         u->w / 2, u->list.y + u->list.h / 2 - 22, C_DIM);
        draw_text_center(ren, u->font, "или запустите: ./lred_c музыка.mp3 [папка ...]",
                         u->w / 2, u->list.y + u->list.h / 2 + 4, C_DIM);
    } else {
        for (int i = 0; i < u->rows; i++) {
            int idx = st->scroll + i;
            if (idx >= st->n_items) break;
            SDL_Rect row = {u->list.x, u->list.y + i * u->row_h, u->list.w, u->row_h};
            if (idx == st->current) {
                SDL_SetRenderDrawColor(ren, C_ROWCUR.r, C_ROWCUR.g, C_ROWCUR.b, 255);
                SDL_RenderFillRect(ren, &row);
            } else if (idx == st->selected) {
                SDL_SetRenderDrawColor(ren, C_ROWSEL.r, C_ROWSEL.g, C_ROWSEL.b, 255);
                SDL_RenderFillRect(ren, &row);
            } else if (SDL_PointInRect(&mp, &row)) {
                SDL_SetRenderDrawColor(ren, C_ROWHOV.r, C_ROWHOV.g, C_ROWHOV.b, 255);
                SDL_RenderFillRect(ren, &row);
            }
            char label[640];
            snprintf(label, sizeof label, "%2d. %s", idx + 1, basename_of(st->items[idx]));
            SDL_Color tc = (idx == st->current) ? C_ACC_TX : ((idx == st->selected) ? C_TXT : C_DIM);
            draw_text(ren, u->font, label, row.x + 8, row.y + 4, tc, row.w - 20);
        }
    }

    /* статус */
    draw_text(ren, u->font, st->status, 16, u->h - 24, C_DIM, u->w - 260);
    draw_text_right(ren, u->font, "C-прототип: SDL2 + mpg123/sndfile",
                    u->w - 16, u->h - 24, C_DIM);

    SDL_RenderPresent(ren);
}

void ui_quit(Ui *u)
{
    if (u->font) TTF_CloseFont(u->font);
    if (u->font_big) TTF_CloseFont(u->font_big);
    u->font = u->font_big = NULL;
    TTF_Quit();
}
