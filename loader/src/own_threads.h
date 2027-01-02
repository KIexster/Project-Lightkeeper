// Threads of nanites from his hands to somebody else (docs/new-characters.md, "look": "nanites"): see own_threads.c.
#pragma once
#include "common.h"
enum { THREADS = 3, THREAD_ENDS = 0, THREAD_MARKS = 1 };  // at once. own_body.vert has room for as many
void own_threads_start(void);  // once: from then on the emulator says to whom they go
// Where each ends in the world (the fourth is 1 if it is there), the seconds since it began, and how much of it is gone, 0 to 1. False: there is none
// kind: THREAD_ENDS, or THREAD_MARKS for who has nanites around him: a burst when it begins
bool own_threads(int kind, const char *role, float (*to)[4], float *age, float *gone);
