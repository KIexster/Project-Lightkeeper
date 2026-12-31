// The microphone (WASAPI, shared mode). Only voice_device.c uses it, and only while the mic button of the game is on.
#pragma once
#include "common.h"
#include <windows.h>

typedef struct audio_in audio_in;

// Opens the default microphone, 16 bits a sample; Windows converts. NULL if there is none or Windows does not allow it (Settings, Privacy).
// All functions belong to the thread that opened it.
audio_in *audio_in_open(int rate, int channels);
// So many frames, if they are there already: 1 yes, 0 not yet, -1 the player has chosen another one in Windows, or it is unplugged: close it and open the next.
int audio_in_read(audio_in *a, int16_t *to, int frames);
void audio_in_close(audio_in *a);
