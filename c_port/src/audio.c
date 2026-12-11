/* audio.c — вывод через SDL audio callback + отдельный поток декодирования, кольцевой буфер s16 */
#include "audio.h"
#include "decoder.h"

#include <SDL.h>
#include <stdlib.h>
#include <string.h>

#define RING_CAP   (1u << 20)   /* 1 МиБ ~ 5.9 c стерео 44.1 кГц s16 */
#define CHUNK_FRAMES 4096
#define MAX_CHANNELS 8

struct Player {
    SDL_AudioDeviceID dev;
    SDL_AudioSpec spec;
    SDL_Thread *thread;
    SDL_mutex *lock;
    Decoder *dec;
    char *path;
    double duration;

    unsigned char *ring;
    size_t ring_cap;
    size_t ring_head, ring_tail, ring_used;

    volatile bool run;      /* поток жив */
    volatile bool active;   /* есть что декодировать */
    volatile bool paused;
    volatile bool finished;
    long decoded_frames;    /* кадров положено в кольцо (монотонно) */
    long played_frames;     /* кадров отдано в устройство */
    long seek_target;       /* -1 если перемотки нет */
    float volume;
};

static void SDLCALL fill_cb(void *ud, Uint8 *stream, int len)
{
    Player *p = (Player *)ud;
    SDL_LockMutex(p->lock);
    size_t want = (size_t)len;
    size_t take = want < p->ring_used ? want : p->ring_used;
    size_t done = 0;
    while (done < take) {
        size_t step = p->ring_cap - p->ring_head;
        if (step > take - done) step = take - done;
        memcpy(stream + done, p->ring + p->ring_head, step);
        p->ring_head = (p->ring_head + step) % p->ring_cap;
        done += step;
    }
    p->ring_used -= take;
    if (take < want)
        memset(stream + take, 0, want - take);
    p->played_frames += (long)(take / (size_t)(p->spec.channels * (int)sizeof(short)));
    float v = p->volume;
    Sint16 *s = (Sint16 *)stream;
    for (int i = 0; i < len / 2; i++)
        s[i] = (Sint16)(s[i] * v);
    SDL_UnlockMutex(p->lock);
}

static int SDLCALL decode_thread(void *arg)
{
    Player *p = (Player *)arg;
    short buf[CHUNK_FRAMES * MAX_CHANNELS];

    while (p->run) {
        if (!p->active || p->paused) { SDL_Delay(15); continue; }

        SDL_LockMutex(p->lock);
        long target = p->seek_target;
        if (target >= 0) {
            p->seek_target = -1;
            p->ring_head = p->ring_tail = p->ring_used = 0;
            p->decoded_frames = target;
            p->played_frames = target;
        }
        SDL_UnlockMutex(p->lock);
        if (target >= 0 && p->dec) {
            if (dec_seek(p->dec, target) < 0) { SDL_Delay(10); continue; }
        }

        size_t need = (size_t)CHUNK_FRAMES * (size_t)p->spec.channels * sizeof(short);
        SDL_LockMutex(p->lock);
        size_t free_space = p->ring_cap - p->ring_used;
        SDL_UnlockMutex(p->lock);
        if (free_space < need) { SDL_Delay(10); continue; }

        long frames = p->dec ? dec_read(p->dec, buf, CHUNK_FRAMES) : 0;
        if (frames <= 0) {
            SDL_LockMutex(p->lock);
            if (p->ring_used == 0)
                p->finished = true;
            SDL_UnlockMutex(p->lock);
            SDL_Delay(10);
            continue;
        }

        size_t nbytes = (size_t)frames * (size_t)p->spec.channels * sizeof(short);
        SDL_LockMutex(p->lock);
        {
            const unsigned char *data = (const unsigned char *)buf;
            size_t n = nbytes;
            while (n > 0) {
                size_t step = p->ring_cap - p->ring_tail;
                if (step > n) step = n;
                memcpy(p->ring + p->ring_tail, data, step);
                p->ring_tail = (p->ring_tail + step) % p->ring_cap;
                data += step;
                n -= step;
            }
            p->ring_used += nbytes;
            p->decoded_frames += frames;
        }
        SDL_UnlockMutex(p->lock);
    }
    return 0;
}

Player *player_create(void)
{
    Player *p = calloc(1, sizeof *p);
    if (!p) return NULL;
    p->lock = SDL_CreateMutex();
    p->ring = malloc(RING_CAP);
    p->ring_cap = RING_CAP;
    p->seek_target = -1;
    p->volume = 0.8f;
    if (!p->lock || !p->ring) {
        free(p->ring);
        if (p->lock) SDL_DestroyMutex(p->lock);
        free(p);
        return NULL;
    }
    return p;
}

int player_load(Player *p, const char *path)
{
    player_stop(p);

    int rate = 0, ch = 0;
    double dur = -1.0;
    Decoder *d = dec_open(path, &rate, &ch, &dur);
    if (!d) return -1;
    if (ch < 1 || ch > MAX_CHANNELS || rate < 4000 || rate > 384000) {
        dec_close(d);
        return -1;
    }

    SDL_AudioSpec want;
    memset(&want, 0, sizeof want);
    want.freq = rate;
    want.format = AUDIO_S16SYS;
    want.channels = ch;
    want.samples = 2048;
    want.callback = fill_cb;
    want.userdata = p;
    SDL_AudioSpec have;
    SDL_AudioDeviceID dev = SDL_OpenAudioDevice(NULL, 0, &want, &have, 0);
    if (!dev) {
        dec_close(d);
        return -1;
    }

    p->dec = d;
    p->duration = dur;
    free(p->path);
    p->path = strdup(path);
    p->spec = have;
    p->dev = dev;
    p->ring_head = p->ring_tail = p->ring_used = 0;
    p->decoded_frames = p->played_frames = 0;
    p->seek_target = -1;
    p->finished = false;
    p->paused = false;
    p->active = true;
    p->run = true;
    p->thread = SDL_CreateThread(decode_thread, "lred-decode", p);
    if (!p->thread) {
        p->active = false;
        SDL_CloseAudioDevice(dev);
        p->dev = 0;
        dec_close(d);
        p->dec = NULL;
        free(p->path);
        p->path = NULL;
        return -1;
    }
    SDL_PauseAudioDevice(dev, 0);
    return 0;
}

void player_play(Player *p)
{
    if (p->dev && p->path && p->paused) {
        p->paused = false;
        SDL_PauseAudioDevice(p->dev, 0);
    }
}

void player_pause(Player *p)
{
    if (p->dev && p->path && !p->paused) {
        p->paused = true;
        SDL_PauseAudioDevice(p->dev, 1);
    }
}

void player_stop(Player *p)
{
    p->run = false;
    p->active = false;
    if (p->thread) {
        SDL_WaitThread(p->thread, NULL);
        p->thread = NULL;
    }
    if (p->dev) {
        SDL_CloseAudioDevice(p->dev);
        p->dev = 0;
    }
    if (p->dec) {
        dec_close(p->dec);
        p->dec = NULL;
    }
    free(p->path);
    p->path = NULL;
    p->duration = 0.0;
    p->finished = false;
    p->paused = false;
    SDL_LockMutex(p->lock);
    p->ring_head = p->ring_tail = p->ring_used = 0;
    p->decoded_frames = p->played_frames = 0;
    SDL_UnlockMutex(p->lock);
}

void player_seek(Player *p, double sec)
{
    if (!p->path || p->spec.freq <= 0) return;
    double max_sec = (p->duration > 0.05) ? p->duration - 0.05 : sec;
    if (sec < 0) sec = 0;
    if (sec > max_sec) sec = max_sec;
    long frame = (long)(sec * p->spec.freq);
    SDL_LockMutex(p->lock);
    p->seek_target = frame;
    p->finished = false;
    SDL_UnlockMutex(p->lock);
}

double player_position(Player *p)
{
    if (!p->path || p->spec.freq <= 0) return 0.0;
    SDL_LockMutex(p->lock);
    long f = p->played_frames;
    SDL_UnlockMutex(p->lock);
    double pos = (double)f / (double)p->spec.freq;
    if (p->duration > 0 && pos > p->duration) pos = p->duration;
    if (pos < 0) pos = 0;
    return pos;
}

double player_duration(Player *p) { return p->path ? p->duration : 0.0; }

bool player_playing(Player *p)
{
    return p->path && !p->paused && !p->finished;
}

bool player_finished(Player *p) { return p->path && p->finished; }

bool player_loaded(Player *p) { return p->path != NULL; }

void player_set_volume(Player *p, float v)
{
    if (v < 0) v = 0;
    if (v > 1) v = 1;
    p->volume = v;
}

float player_get_volume(Player *p) { return p->volume; }

void player_destroy(Player *p)
{
    if (!p) return;
    player_stop(p);
    if (p->lock) SDL_DestroyMutex(p->lock);
    free(p->ring);
    free(p);
}
