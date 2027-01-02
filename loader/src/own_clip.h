// Movements of the player's own for a body of his own (docs/new-characters.md): see own_clip.c.
#pragma once
#include "common.h"
enum { CLIP_BONES = 68 };
void own_clip_start(void);  // once: from then on the emulator says when a clip begins and ends
// The game's bones in, ours out; world: the 3x4 of the body in the world, and behind it the place of the camera (15 floats, as in actor()). False, and nothing changed, while no clip plays
bool own_clip_pose(const char *role, float (*bones)[12], const float *world);
void own_clip_read_other(const char *role);  // first.dat of a character whom somebody else is, once
bool own_clip_other(const char *role, double t, float (*bones)[12]);  // his body after so many seconds of it. False, and nothing changed: he has none, or it is over
double own_clip_holds(const char *role);  // for how many seconds he is in his Super, with the stance of super-hold.dat; below 0: he is not
// The blow of his right arm that plays now ("blows" of a Super with "roam"), 1 to 5, for how many seconds and how long it is; 0: none. And where his elbow and his hand
// are in it at a time, as the clip has them, for a body that looks to +Z: what the hand leaves behind it in the air is made of that
int own_clip_blow(const char *role, double *since, double *length);
bool own_clip_blow_arm(double t, float *elbow, float *hand);
double own_clip_plays(const char *role, const char *name);  // for how many seconds this clip has been playing; below 0: it is not
// First person, for a Super with a gun of its own: super-near.dat (he draws it), super-hold-near.dat, super-shot-near.dat and super-end-near.dat, made by tools/near_clip.py.
// NEAR_OURS: the bones are those of the arms now, ahead at +Z with the eye at 0, NEAR_EYE, 0, and that of NEAR_GUN is for gun.osm. NEAR_BACK: they are the game's again,
// and come up from *down metres below. NEAR_BARE: like NEAR_OURS, but without a gun, for the first ability (first-near.dat). NEAR_NONE, and nothing changed: there is nothing of ours
#define NEAR_EYE 1.66f  // as high as the game has the eye over his feet; the clips fit to that
enum { NEAR_GUN = 6 };
enum { NEAR_NONE, NEAR_OURS, NEAR_BARE, NEAR_BACK };
int own_clip_near(const char *role, float (*bones)[12], float *down);
bool own_clip_on(void);  // the body was drawn with a clip or with empty hands just now
// The same pose for the bones of the shadow or of the fire, ours i is theirs order[i] (NULL: i). False, and nothing changed, if they are not in the pose of the game's body
bool own_clip_shadow(float *bones, const uint8_t *order);
// Something that hangs on the back or in a hand of the game's body goes to that of ours; anything else stays, also what is at his feet.
// With empty hands ("bare" in character.json) nothing in a hand of the game's body is to be drawn. While super-hold.dat is on he has one gun: that of the left hand of the game's body is not to be drawn, or lies in the other. n: the indices of the draw
enum { CLIP_STAYS, CLIP_MOVED, CLIP_HIDDEN };
int own_clip_carried(float *world, uint32_t n);
