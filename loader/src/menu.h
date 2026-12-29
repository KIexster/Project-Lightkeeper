// The mod menu over the game's window. What is in it comes from the local server (server/mods.py); this only draws it. See menu.c.
#pragma once
#include "common.h"
#include <windows.h>

void menu_start(HWND game);  // from the window's thread
bool menu_message(HWND game, UINT msg, WPARAM wp, LPARAM lp, LRESULT *res);  // true: not for the game
bool menu_is_open(void);
void menu_follow(void);      // the game's window has moved
void menu_game_input(bool on);  // window.c: gives the keys and the mouse back to the game, or takes them
