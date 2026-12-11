/* decoder.c — MP3 через libmpg123, WAV/FLAC/OGG/Opus/AIFF через libsndfile */
#include "decoder.h"

#include <mpg123.h>
#include <sndfile.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>

typedef enum { DEC_MPG123, DEC_SNDFILE } DecKind;

struct Decoder {
    DecKind kind;
    mpg123_handle *mh;
    SNDFILE *sf;
    int channels;
};

Decoder *dec_open(const char *path, int *rate, int *channels, double *duration)
{
    *rate = 0; *channels = 0; *duration = -1.0;

    const char *ext = strrchr(path, '.');
    DecKind kind = DEC_SNDFILE;
    if (ext && (!strcasecmp(ext, ".mp3") || !strcasecmp(ext, ".mp2") || !strcasecmp(ext, ".mpga")))
        kind = DEC_MPG123;

    Decoder *d = calloc(1, sizeof *d);
    if (!d) return NULL;

    if (kind == DEC_MPG123) {
        static int mpg_inited = 0;
        if (!mpg_inited) { mpg123_init(); mpg_inited = 1; }

        d->mh = mpg123_new(NULL, NULL);
        int err = d->mh ? MPG123_OK : MPG123_ERR;
        long r = 0; int ch = 0, enc = 0;
        if (err == MPG123_OK) err = mpg123_open(d->mh, path);
        if (err == MPG123_OK) err = mpg123_getformat(d->mh, &r, &ch, &enc);
        if (err == MPG123_OK) {
            mpg123_format_none(d->mh);
            err = (mpg123_format(d->mh, r, ch, MPG123_ENC_SIGNED_16) == MPG123_OK) ? MPG123_OK : MPG123_ERR;
        }
        if (err != MPG123_OK || r <= 0 || ch <= 0) {
            if (d->mh) { mpg123_close(d->mh); mpg123_delete(d->mh); }
            free(d);
            return NULL;
        }
        off_t len = mpg123_length(d->mh);
        d->kind = DEC_MPG123;
        d->channels = ch;
        *rate = (int)r;
        *channels = ch;
        *duration = (len > 0) ? (double)len / (double)r : -1.0;
        return d;
    }

    SF_INFO si;
    memset(&si, 0, sizeof si);
    d->sf = sf_open(path, SFM_READ, &si);
    if (!d->sf || si.samplerate <= 0 || si.channels <= 0) {
        if (d->sf) sf_close(d->sf);
        free(d);
        return NULL;
    }
    d->kind = DEC_SNDFILE;
    d->channels = si.channels;
    *rate = si.samplerate;
    *channels = si.channels;
    *duration = (si.frames > 0) ? (double)si.frames / (double)si.samplerate : -1.0;
    return d;
}

long dec_read(Decoder *d, short *buf, long max_frames)
{
    if (d->kind == DEC_MPG123) {
        size_t done = 0;
        size_t bytes = (size_t)max_frames * (size_t)d->channels * sizeof(short);
        int rc = mpg123_read(d->mh, (unsigned char *)buf, bytes, &done);
        long frames = (long)(done / (size_t)(d->channels * (int)sizeof(short)));
        if (rc != MPG123_OK && rc != MPG123_DONE && frames == 0)
            return 0;
        return frames;
    }
    return (long)sf_readf_short(d->sf, buf, (sf_count_t)max_frames);
}

long dec_seek(Decoder *d, long frame)
{
    if (d->kind == DEC_MPG123) {
        off_t pos = mpg123_seek(d->mh, (off_t)frame, SEEK_SET);
        return (pos >= 0) ? (long)pos : -1;
    }
    sf_count_t pos = sf_seek(d->sf, (sf_count_t)frame, SEEK_SET);
    return (pos >= 0) ? (long)pos : -1;
}

void dec_close(Decoder *d)
{
    if (!d) return;
    if (d->kind == DEC_MPG123) {
        if (d->mh) { mpg123_close(d->mh); mpg123_delete(d->mh); }
    } else if (d->sf) {
        sf_close(d->sf);
    }
    free(d);
}
