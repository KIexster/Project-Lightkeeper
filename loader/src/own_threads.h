// Threads of nanites from his hands to somebody else (docs/new-characters.md, "look": "nanites"): see own_threads.c.
#pragma once
#include "common.h"
enum { THREADS = 3, DARTS = 6, THREAD_ENDS = 0, THREAD_MARKS = 1, THREAD_DARTS = 2 };  // at once. own_body.vert has room for as many
void own_threads_start(void);  // once: from then on the emulator says to whom they go
// Where each ends in the world (the fourth is 1 if it is there), the seconds since it began, and how much of it is gone, 0 to 1. False: there is none
// kind: THREAD_ENDS, or THREAD_MARKS for who has nanites around him: a burst when it begins
bool own_threads(int kind, const char *role, float (*to)[4], float *age, float *gone);
// Nanites that fly from his arm (where it is now: for those that have just begun) to somebody, or from there on to the next one. o: DARTS of them
typedef struct { float from[3], to[3], takes, age, which; bool there; } own_dart;
bool own_darts(const char *role, const float arm[3], own_dart *o);
