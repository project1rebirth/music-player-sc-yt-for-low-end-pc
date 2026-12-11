CC        ?= gcc
SDLDEP    ?= .deps/usr

CFLAGS   += -Wall -Wextra -std=gnu11 -I$(SDLDEP)/include/SDL2 -I$(SDLDEP)/include/x86_64-linux-gnu
CFLAGS   += $(shell pkg-config --cflags libmpg123 sndfile)
LDLIBS    = $(shell pkg-config --libs libmpg123 sndfile)
LDLIBS   += -L$(SDLDEP)/lib/x86_64-linux-gnu -l:libSDL2-2.0.so.0 -l:libSDL2_ttf-2.0.so.0 -lm
LDLIBS   += -Wl,-rpath,'$$ORIGIN/$(SDLDEP)/lib/x86_64-linux-gnu'

SRC = src/main.c src/audio.c src/decoder.c src/ui.c src/config.c
OBJ = $(SRC:.c=.o)

lred_c: $(OBJ)
	$(CC) $(CFLAGS) -o $@ $(OBJ) $(LDLIBS)

src/%.o: src/%.c src/*.h
	$(CC) $(CFLAGS) -c $< -o $@

clean:
	rm -f lred_c $(OBJ)

.PHONY: clean
