// What a new character throws (docs/new-characters.md, "release"): see own_knives.c.
#pragma once
#include "common.h"
enum { KNIVES = 6, KNIVES_MOST = 12 };  // of one throw, and at once: with those that lie there
void own_knives_start(void);  // once: from then on the emulator says what flies
double own_knives_release(const char *role);  // seconds of first.dat until they leave his hand; below 0: he throws nothing
// The 3x4 in the world of each that flies or lies there now, at most KNIVES_MOST. hand: where the hand of the body that is just drawn is. flies: how many of them are on their way
int own_knives(const float *hand, float (*o)[12], int *flies);
