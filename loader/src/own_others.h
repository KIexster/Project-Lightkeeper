// Who stands where, of all who have the body that the new characters are drawn over: see own_others.c.
#pragma once
#include <stdbool.h>
#include <stdint.h>
enum { OTHERS_MOST = 12, OTHERS_ROLE = 4, OTHERS_KNIVES = 4 };
enum { WHO_UNKNOWN, WHO_ME, WHO_GAMES, WHO_OTHER };  // UNKNOWN: the emulator speaks of nobody there. GAMES: a character of the game, who keeps her body
void own_others_start(void);  // once
int own_others_knives(char (*role)[OTHERS_ROLE + 1], float (*o)[12]);  // the knives of bots in the air now, at most OTHERS_KNIVES: whose, and the place
double own_others_plays(long number);  // for how many seconds he has been doing what his first.dat is; below 0: he is not
bool own_others_any(void);    // whether there is anybody but the player
int own_others_who(const float *at, long frame, char *role, long *number);  // at: the feet, x, y, z. role: OTHERS_ROLE + 1 letters, only for WHO_OTHER. number: the one that the emulator gave him
