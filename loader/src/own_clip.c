// While a new character makes an emote or uses an ability, his body does what the player's own file says, and not what Tan-2 does:
// characters/<id>/emote.dat, first.dat, second.dat or super.dat, or one for a way that he goes, such as second-back.dat.
// tools/clip.py makes such a file. It is never in the repository, and without one nothing here changes a bone.
// The emulator says when (/player-clip, server/clips.py): "h904-3" is the third one, an emote of his, "h904-4-super" the next, his Super; nothing is the end of it.
// "-h" behind it: he is in his Super, and he has the pose of super-hold.dat, again and again, under what else plays; super-shot.dat, each attack of
// the Super, is laid over it. From the back up he is that of the clip, looks where his body in the world does and bends up and down with the camera: the game
// turns its own body to a side and up at each shot. His legs are those of the clip as well while he stands, and those of the game while he moves.
// "h903-5-first-bare": his hands are empty while it plays, whatever the game has in them ("bare" in character.json). "h903-0-first-wait": they are
// already, and first.dat is still to come: the game draws the guns of the ability when the button goes down. "h904-6-second-bare-jump": he jumps with it.
// "h904-7-super-empty-h": a Super in which he goes where he likes (server/roaming.py). His hands are empty as long as the stance lasts, super-charge.dat is laid
// over it like a shot, and if there are super-move.dat, -back, -left and -right, all four, he has those while he moves, legs and all: he floats.
#include "own_clip.h"
#include <windows.h>
#include <ctype.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

enum { MAGIC = 0x3143574f, MOST_FRAMES = 1800, NAME = 4 };  // "OWC1"
#define FADE_IN .20
#define BLOW_IN .12  // a blow comes faster
#define FADE_OUT .25
typedef struct { uint32_t magic, frames, fps; float joints[CLIP_BONES][3]; } header;  // where the joints are at rest
typedef struct { header h; float (*frames)[CLIP_BONES][12]; } clip;

static SRWLOCK g_lock = SRWLOCK_INIT;  // all below
static clip g_clip;
static char g_role[NAME + 1];
static clip g_hold;
static double g_hold_began, g_hold_ended;
enum { AHEAD, BACK, LEFTWARD, RIGHTWARD, WAYS };
static clip g_move[WAYS];  // the same while he moves: all four, or none
enum { DRAWS, HOLDS, SHOOTS, ENDS };
static clip g_near[4];  // of the arms, for the same Super: all four, or none
static double g_near_began;
static clip g_first;  // of the arms, for the first ability. As long as the game has something else in them
static char g_name[16];  // which file g_clip is
static bool g_aims;  // g_clip is a shot out of the stance
static bool g_gathers;  // g_clip is super-charge.dat
static clip g_gathered;  // the last one of these, and when it began: the blast comes out of the pose that it ended in
static double g_gathered_began;
static bool g_gathered_goes;  // it is a blow that the next one follows, and no gathering: it goes on to its end under that
static struct { float at[3]; double when; float moves, go[2]; } g_way;  // where he was, how much of the legs is that of the game: 0 while he stands; and metres a second to his left and ahead
static double g_began, g_ended;  // seconds; g_ended 0: it is not to stop before its end
enum { FULL, BARE, WAITS, EMPTY };
static int g_hands;  // BARE: nothing is in them while g_clip plays; WAITS: from now on, until something else is said; EMPTY: while it plays and as long as the stance lasts
static float g_joints[CLIP_BONES][3];  // of the clip that is still to come
// The body as it was drawn last with a clip or with empty hands: when, whether it is just that of the game, where, the bones that the game had for it, and ours
static struct { double when; bool same, bare; float world[12], theirs[CLIP_BONES][12], ours[CLIP_BONES][12], joints[CLIP_BONES][3]; } g_drawn;

static bool is_blow(const char *name) { return !strncmp(name, "super-blow-", 11); }  // one of his right arm (server/roaming.py)
static double seconds(void) {
    LARGE_INTEGER f, n;
    QueryPerformanceFrequency(&f); QueryPerformanceCounter(&n);
    return (double)n.QuadPart / (double)f.QuadPart;
}
static bool sound(const float *f, size_t n) { for (size_t i = 0; i < n; i++) if (!isfinite(f[i]) || fabsf(f[i]) > 10) return false; return true; }
static bool read_clip(const char *path, clip *c) {
    FILE *f = fopen(path, "rb");
    if (!f) return false;
    bool ok = fread(&c->h, sizeof c->h, 1, f) == 1 && c->h.magic == MAGIC && c->h.frames >= 2 && c->h.frames <= MOST_FRAMES && c->h.fps >= 1 && c->h.fps <= 60
        && sound(&c->h.joints[0][0], CLIP_BONES * 3);
    if (ok) {
        c->frames = malloc((size_t)c->h.frames * sizeof *c->frames);
        ok = c->frames && fread(c->frames, sizeof *c->frames, c->h.frames, f) == c->h.frames && fgetc(f) == EOF && sound(&c->frames[0][0][0], (size_t)c->h.frames * CLIP_BONES * 12);
    }
    fclose(f);
    if (!ok) { free(c->frames); c->frames = NULL; LOGW("own clip: %s is not a sound clip", path); }
    return ok;
}

// ---- between two poses: the joint goes straight, the bone turns ----
static void turn_of(const float *m, float *q) {  // of a 3x4 whose bone is not scaled
    const float t = m[0] + m[5] + m[10];
    if (t > 0) { const float s = sqrtf(t + 1) * 2; q[3] = s / 4; q[0] = (m[9] - m[6]) / s; q[1] = (m[2] - m[8]) / s; q[2] = (m[4] - m[1]) / s; }
    else if (m[0] > m[5] && m[0] > m[10]) { const float s = sqrtf(1 + m[0] - m[5] - m[10]) * 2; q[3] = (m[9] - m[6]) / s; q[0] = s / 4; q[1] = (m[1] + m[4]) / s; q[2] = (m[2] + m[8]) / s; }
    else if (m[5] > m[10]) { const float s = sqrtf(1 + m[5] - m[0] - m[10]) * 2; q[3] = (m[2] - m[8]) / s; q[0] = (m[1] + m[4]) / s; q[1] = s / 4; q[2] = (m[6] + m[9]) / s; }
    else { const float s = sqrtf(1 + m[10] - m[0] - m[5]) * 2; q[3] = (m[4] - m[1]) / s; q[0] = (m[2] + m[8]) / s; q[1] = (m[6] + m[9]) / s; q[2] = s / 4; }
}
static void between(const float *a, const float *b, float w, const float *rest, float *o) {
    float p[4], q[4], r[4], at[3], len = 0, dot = 0;
    turn_of(a, p); turn_of(b, q);
    for (int i = 0; i < 4; i++) dot += p[i] * q[i];
    for (int i = 0; i < 4; i++) { r[i] = p[i] * (1 - w) + (dot < 0 ? -q[i] : q[i]) * w; len += r[i] * r[i]; }
    len = sqrtf(len);
    if (!(len > 1e-6f)) { memcpy(o, b, 48); return; }
    for (int i = 0; i < 4; i++) r[i] /= len;
    for (int i = 0; i < 3; i++) {
        float x = a[4 * i + 3], y = b[4 * i + 3];
        for (int k = 0; k < 3; k++) { x += a[4 * i + k] * rest[k]; y += b[4 * i + k] * rest[k]; }
        at[i] = x + (y - x) * w;
    }
    const float x = r[0], y = r[1], z = r[2], v = r[3];
    const float m[9] = { 1 - 2 * (y * y + z * z), 2 * (x * y - z * v), 2 * (x * z + y * v), 2 * (x * y + z * v), 1 - 2 * (x * x + z * z), 2 * (y * z - x * v), 2 * (x * z - y * v), 2 * (y * z + x * v), 1 - 2 * (x * x + y * y) };
    for (int i = 0; i < 3; i++) {
        o[4 * i + 3] = at[i];
        for (int k = 0; k < 3; k++) { o[4 * i + k] = m[3 * i + k]; o[4 * i + 3] -= m[3 * i + k] * rest[k]; }
    }
}
static bool fresh(void) { return g_drawn.when > 0 && seconds() - g_drawn.when < .1; }
static float ease(double t) { t = t < 0 ? 0 : t > 1 ? 1 : t; return (float)(t * t * (3 - 2 * t)); }
// How much of the clip there is at a time, 0 to 1: it comes, and goes before its end or when it was ended
static double comes_in(void) { return is_blow(g_name) ? BLOW_IN : FADE_IN; }
static float share(double t, double length, double ended) {
    if (t < 0 || t >= length) return 0;
    const double in = ease(t / comes_in()), out = ease((length - t) / FADE_OUT), end = ended < 0 ? 1 : ease((ended + FADE_OUT - t) / FADE_OUT);
    return (float)(in < out ? in < end ? in : end : out < end ? out : end);
}
static bool moved(const float *joint) { return joint[0] || joint[1] || joint[2]; }  // the clip has this bone
static void times(const float *a, const float *b, float *o) {  // first b, then a
    float r[12];
    for (int i = 0; i < 3; i++) for (int k = 0; k < 4; k++) r[4 * i + k] = a[4 * i] * b[k] + a[4 * i + 1] * b[4 + k] + a[4 * i + 2] * b[8 + k] + (k == 3 ? a[4 * i + 3] : 0);
    memcpy(o, r, sizeof r);
}
static void back(const float *a, float *o) {  // the other way; a turns and moves, and may have one scale
    const float s = a[0] * a[0] + a[1] * a[1] + a[2] * a[2];
    float r[12];
    for (int i = 0; i < 3; i++) {
        for (int k = 0; k < 3; k++) r[4 * i + k] = a[4 * k + i] / s;
        r[4 * i + 3] = -(r[4 * i] * a[3] + r[4 * i + 1] * a[7] + r[4 * i + 2] * a[11]);
    }
    memcpy(o, r, sizeof r);
}
enum { SPINE = 42, LEFT = 27, RIGHT = 25, DONE = 64 };  // the upper back and the hands (SLOTS of tools/clip.py)
enum { PELVIS = 48, SPINE1 = 4, SPINE2 = 28 };
static bool of_legs(int i) {
    static const uint8_t legs[9] = { PELVIS, 65, 39, 20, 60, 5, 11, 33, 41 };
    return memchr(legs, i, sizeof legs) != NULL;
}
static void joint_at(const float *m, const float *r, float *o) { for (int i = 0; i < 3; i++) o[i] = m[4 * i] * r[0] + m[4 * i + 1] * r[1] + m[4 * i + 2] * r[2] + m[4 * i + 3]; }
static void frame(const clip *c, uint32_t a, uint32_t b, float w, int i, float *m) {
    between(c->frames[a][i], c->frames[b][i], w, c->h.joints[i], m);
    for (int k = 0; k < 4; k++) { m[k] = -m[k]; m[8 + k] = -m[8 + k]; }  // a clip looks to -Z like the body at rest, the game's bodies to +Z
}
typedef struct { const float *pelvis; float up, moves; } aim;  // the game's pelvis; how far he looks up, in radians; 1: the legs are the game's
static void bend(const float *before, const float *joint, float up, float *o) {  // a turn around the axis from one shoulder to the other, at a joint, and then before
    const float c = cosf(up), d = sinf(up), y = joint[1], z = joint[2];
    const float r[12] = { 1, 0, 0, 0,  0, c, d, y - c * y - d * z,  0, -d, c, z + d * y - c * z };
    times(before, r, o);
}
static void lay(const clip *c, uint32_t a, uint32_t b, float x, float w, const aim *to, float (*bones)[12]) {  // the clip over the pose in bones
    float up[3][12];  // for the bones of the back, from below; what is above goes with the last
    if (to) {
        static const uint8_t back_[3] = { SPINE1, SPINE2, SPINE };
        float m[12], his[3], ours[3], from[12] = { 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0 };
        frame(c, a, b, x, PELVIS, m); joint_at(m, c->h.joints[PELVIS], ours); joint_at(to->pelvis, c->h.joints[PELVIS], his);
        for (int i = 0; i < 3; i++) from[4 * i + 3] = (his[i] - ours[i]) * to->moves;
        for (int i = 0; i < 3; i++) { frame(c, a, b, x, back_[i], m); joint_at(m, c->h.joints[back_[i]], ours); bend(i ? up[i - 1] : from, ours, to->up / 3, up[i]); }
    }
    for (int i = 0; i < CLIP_BONES; i++) {
        float m[12];
        if (!moved(c->h.joints[i])) continue;
        frame(c, a, b, x, i, m);
        const bool legs = to && of_legs(i);
        if (to && !legs) times(up[i == SPINE1 ? 0 : i == SPINE2 ? 1 : 2], m, m);
        between(bones[i], m, legs ? w * (1 - to->moves) : w, c->h.joints[i], bones[i]);
    }
}
static bool pose(const clip *c, double t, double ended, const aim *to, float (*bones)[12]) {
    const float w = share(t, (c->h.frames - 1) / (double)c->h.fps, ended);
    if (w <= 0) return false;
    const double x = t * c->h.fps;
    const uint32_t a = (uint32_t)x < c->h.frames - 2 ? (uint32_t)x : c->h.frames - 2;
    lay(c, a, a + 1, (float)(x - a), w, to, bones);
    return true;
}
// What he gathers for a blast stays in its last pose until the blast is there or the emulator says that it is over. If it never says so, it goes
#define LINGERS 10.  // seconds: longer than he can hold it (server/roaming.py), which ends it. Ours
static bool gathers(const clip *c, double t, double ended, const aim *to, float (*bones)[12]) {
    const double length = (c->h.frames - 1) / (double)c->h.fps;
    const float in = ease(t / FADE_IN), out = ease((length + LINGERS + FADE_OUT - t) / FADE_OUT), end = ended < 0 ? 1 : ease((ended + FADE_OUT - t) / FADE_OUT), least = in < out ? in : out, w = least < end ? least : end;
    if (t <= 0 || w <= 0) return false;
    const double x = fmin(t, length) * c->h.fps;
    const uint32_t a = (uint32_t)x < c->h.frames - 2 ? (uint32_t)x : c->h.frames - 2;
    lay(c, a, a + 1, (float)(x - a), w, to, bones);
    return true;
}
static bool hold(const clip *c, double t, double ended, const aim *to, float (*bones)[12]) {  // again and again, until it is ended
    const float in = ease(t / FADE_IN), out = ended < 0 ? 1 : ease((ended + FADE_OUT - t) / FADE_OUT), w = in < out ? in : out;
    if (t <= 0 || w <= 0) return false;
    const double x = fmod(t * c->h.fps, c->h.frames);
    const uint32_t a = (uint32_t)x < c->h.frames ? (uint32_t)x : c->h.frames - 1;
    lay(c, a, (a + 1) % c->h.frames, (float)(x - a), w, to, bones);
    return true;
}
#define HOVERS .25f  // metres that who floats is above the ground, whatever he does meanwhile, and seconds until he is up. Ours
#define RISES .45
static float hovers(double t, double ended) {
    const float in = ease(t / RISES), out = ended < 0 ? 1 : ease((ended + FADE_OUT - t) / FADE_OUT);
    return HOVERS * (in < out ? in : out);
}
// The stance of who floats: of the clip for standing and the four for moving there is as much as he goes that way
static bool floats(double t, double ended, const aim *to, float (*bones)[12]) {
    const float in = ease(t / FADE_IN), out = ended < 0 ? 1 : ease((ended + FADE_OUT - t) / FADE_OUT), w = in < out ? in : out;
    if (t <= 0 || w <= 0) return false;
    const float left = g_way.go[0], ahead = g_way.go[1], all = left * left + ahead * ahead, side = all > 0 ? left * left / all : 0;
    const float parts[WAYS] = { ahead > 0 ? to->moves * (1 - side) : 0, ahead > 0 ? 0 : to->moves * (1 - side), left > 0 ? to->moves * side : 0, left > 0 ? 0 : to->moves * side };
    const aim still = { .pelvis = to->pelvis, .up = to->up };  // the legs are those of the clip
    float mix[CLIP_BONES][12], sum = 1 - to->moves;
    memcpy(mix, bones, sizeof mix);
    for (int i = -1; i < WAYS; i++) {
        const clip *c = i < 0 ? &g_hold : &g_move[i];
        const double x = fmod(t * c->h.fps, c->h.frames);
        const uint32_t a = (uint32_t)x < c->h.frames ? (uint32_t)x : c->h.frames - 1;
        if (i >= 0) { if (parts[i] <= 0) continue; sum += parts[i]; }
        lay(c, a, (a + 1) % c->h.frames, (float)(x - a), i < 0 ? 1 : parts[i] / sum, &still, mix);
    }
    for (int i = 0; i < CLIP_BONES; i++) if (moved(g_hold.h.joints[i])) between(bones[i], mix[i], w, g_hold.h.joints[i], bones[i]);
    return true;
}
#define TURNS .12f  // seconds until the stance has gone over to another way. Ours
#define STANDS .5f  // metres a second: slower than that he stands. Ours
#define EYES 1.5f  // metres above his feet: what the camera turns around, about. Ours
static aim aims(const float *world, const float *pelvis, double t) {
    aim to = { .pelvis = pelvis };
    const double past = t - g_way.when;
    float d[3], far_ = 0;
    if (past > .001) {  // once a picture
        for (int i = 0; i < 3; i++) { d[i] = world[4 * i + 3] - g_way.at[i]; far_ += d[i] * d[i]; g_way.at[i] = world[4 * i + 3]; }
        const float goal = past < .5 && sqrtf(far_) > STANDS * past ? 1.f : 0.f, step = past < .5 ? (float)(past / FADE_IN) : 1;
        const float over = past < .5 ? (float)fmin(1, past / TURNS) : 1;
        for (int k = 0; k < 2; k++) {  // his left is at +X when he looks to +Z
            const float go = (d[0] * world[2 * k] + d[1] * world[4 + 2 * k] + d[2] * world[8 + 2 * k]) / (float)past;
            g_way.go[k] += ((past < .5 && isfinite(go) ? go : 0) - g_way.go[k]) * over;
        }
        g_way.moves = g_way.moves < goal ? fminf(goal, g_way.moves + step) : fmaxf(goal, g_way.moves - step);
        g_way.when = t;
    }
    to.moves = ease(g_way.moves);
    const float x = world[3] - world[12], y = world[7] + EYES - world[13], z = world[11] - world[14], flat = sqrtf(x * x + z * z);
    if (isfinite(flat) && isfinite(y) && flat > .3f && flat < 9) to.up = fmaxf(-1, fminf(1, atan2f(y, flat)));  // the camera is behind him and looks past him
    return to;
}
static bool bare(double t) {
    if (g_hands == EMPTY && g_hold.frames && !(g_hold_ended > 0)) return true;
    if (g_hands != BARE && g_hands != EMPTY) return g_hands == WAITS;
    return g_clip.frames && t - g_began < (g_clip.h.frames - 1) / (double)g_clip.h.fps && (!(g_ended > 0) || t - g_ended < FADE_OUT);
}
bool own_clip_pose(const char *role, float (*bones)[12], const float *world) {
    float theirs[CLIP_BONES][12];
    AcquireSRWLockExclusive(&g_lock);
    bool did = (g_clip.frames || g_hold.frames || g_hands) && !strncmp(role, g_role, NAME), empty = false;
    if (did) {
        // The fire may share this place in memory and have been there first (own_clip_shadow): then it already is the clip, and not the game's pose
        memcpy(theirs, fresh() && !memcmp(bones, g_drawn.ours, sizeof g_drawn.ours) ? g_drawn.theirs : bones, sizeof theirs);
        memcpy(bones, theirs, sizeof theirs);
        const double t = seconds();
        empty = bare(t);
        const aim to = aims(world, theirs[PELVIS], t);
        const double since = t - g_hold_began, until = g_hold_ended > 0 ? g_hold_ended - g_hold_began : -1;
        did = g_hold.frames && (g_move[AHEAD].frames ? floats(since, until, &to, bones) : hold(&g_hold, since, until, &to, bones));
        float pelvis[12];  // what is laid over the stance stands on the legs that he has by now
        memcpy(pelvis, did && g_move[AHEAD].frames ? bones[PELVIS] : theirs[PELVIS], sizeof pelvis);
        const aim on = { .pelvis = pelvis, .up = to.up, .moves = is_blow(g_name) ? 0 : to.moves };  // a blow is with all of him, legs too: he floats, so nothing slides over the ground
        const double ended = g_ended > 0 ? g_ended - g_began : -1;
        if (g_clip.frames && g_gathers) did = gathers(&g_clip, t - g_began, ended, &on, bones) || did;
        else {
            if (g_clip.frames && g_gathered.frames && t - g_began < comes_in()) did = (g_gathered_goes ? pose : gathers)(&g_gathered, t - g_gathered_began, -1, &on, bones) || did;
            did = (g_clip.frames && pose(&g_clip, t - g_began, ended, g_aims ? &on : NULL, bones)) || did;
        }
        if (g_hold.frames && g_move[AHEAD].frames) { const float up = hovers(since, until); for (int i = 0; i < CLIP_BONES && up > 0; i++) bones[i][7] += up; }
    }
    if (did || empty) {
        g_drawn.when = seconds(); g_drawn.same = !did; g_drawn.bare = empty;
        memcpy(g_drawn.world, world, sizeof g_drawn.world);
        memcpy(g_drawn.theirs, theirs, sizeof theirs);
        memcpy(g_drawn.ours, bones, sizeof g_drawn.ours);
        memcpy(g_drawn.joints, g_hands == WAITS ? g_joints : g_clip.frames ? g_clip.h.joints : g_hold.h.joints, sizeof g_drawn.joints);
    } else g_drawn.when = 0;
    ReleaseSRWLockExclusive(&g_lock);
    return did;
}

// ---- the first ability of a bot (own_others.c) ----
static struct { char role[NAME + 1]; clip c; } g_others[8];  // stay as they are once they are there
static volatile LONG g_others_count;
void own_clip_read_other(const char *role) {  // only the thread of own_others.c
    const LONG n = g_others_count;
    char path[1100];
    if (strlen(role) != NAME || n == 8) return;
    for (LONG i = 0; i < n; i++) if (!strcmp(g_others[i].role, role)) return;
    snprintf(path, sizeof path, "%s\\characters\\%s\\first.dat", g_opt.data_root, role);
    memcpy(g_others[n].role, role, NAME + 1);
    read_clip(path, &g_others[n].c);
    InterlockedExchange(&g_others_count, n + 1);
}
bool own_clip_other(const char *role, double t, float (*bones)[12]) {
    const LONG n = g_others_count;
    for (LONG i = 0; i < n; i++) if (!strcmp(g_others[i].role, role)) return g_others[i].c.frames && pose(&g_others[i].c, t, -1, NULL, bones);
    return false;
}

// ---- what goes with the body ----
bool own_clip_on(void) {
    AcquireSRWLockShared(&g_lock);
    const bool on = fresh();
    ReleaseSRWLockShared(&g_lock);
    return on;
}
double own_clip_holds(const char *role) {
    AcquireSRWLockShared(&g_lock);
    const double since = g_hold.frames && !g_hold_ended && !strncmp(role, g_role, NAME) ? fmax(0, seconds() - g_hold_began) : -1;
    ReleaseSRWLockShared(&g_lock);
    return since;
}
// The arms in first person. Each clip begins and ends in the pose of the stance, so only a shot into the draw and the end are blended
#define SWIFT .05  // seconds. Ours
#define AWAY 2.  // the frame of first-near.dat with both hands out of the picture
#define COMES .28  // seconds, in which the game's own arms come up again, and from how far below. Ours
#define BELOW .34f
#define OUT_OF_SIGHT .5f  // metres under the eye: where both hands are there at the end of first-near.dat, the game's arms come up after it. Ours
static void near_at(const clip *c, double t, bool again, float (*o)[12]) {
    double x = t * c->h.fps;
    x = again ? fmod(x, c->h.frames - 1) : x < c->h.frames - 1 ? x : c->h.frames - 1;
    const uint32_t a = (uint32_t)x < c->h.frames - 1 ? (uint32_t)x : c->h.frames - 2;
    for (int i = 0; i < CLIP_BONES; i++) if (moved(c->h.joints[i])) frame(c, a, a + 1, (float)(x - a), i, o[i]);
}
static bool sinks(const clip *c) {  // whether its last picture has no hands in it
    for (int hand = 0; hand < 2; hand++) {
        static const uint8_t which[2] = { LEFT, RIGHT };
        float m[12], at[3];
        frame(c, c->h.frames - 2, c->h.frames - 1, 1, which[hand], m);
        joint_at(m, c->h.joints[which[hand]], at);
        if (!(at[1] < NEAR_EYE - OUT_OF_SIGHT)) return false;
    }
    return true;
}
static double lasts(int which) { return (g_near[which].h.frames - 1) / (double)g_near[which].h.fps; }
static void near_in(double now, float (*o)[12]) {  // while the Super lasts
    const double t = now - g_near_began, shot = g_began > g_near_began && !strcmp(g_name, "super-shot") ? now - g_began : -1;
    if (shot >= lasts(SHOOTS) || shot < 0) { if (t < lasts(DRAWS) && shot < 0) near_at(&g_near[DRAWS], t, false, o); else near_at(&g_near[HOLDS], t, true, o); return; }
    near_at(&g_near[SHOOTS], shot, false, o);
    const double late = g_began - g_near_began;
    if (shot < SWIFT && late < lasts(DRAWS)) {
        float was[CLIP_BONES][12];
        near_at(&g_near[DRAWS], late, false, was);
        for (int i = 0; i < CLIP_BONES; i++) if (moved(g_near[DRAWS].h.joints[i])) between(was[i], o[i], ease(shot / SWIFT), g_near[DRAWS].h.joints[i], o[i]);
    }
}
static int near_now(const char *role, double now, float (*o)[12], float *down) {
    if (g_first.frames && g_hands == WAITS && !strncmp(role, g_role, NAME)) {  // the button is down: they are below the picture
        near_at(&g_first, AWAY / g_first.h.fps, false, o);
        return NEAR_BARE;
    }
    if (g_first.frames && !strcmp(g_name, "first") && !strncmp(role, g_role, NAME) && now - g_began < (g_first.h.frames - 1) / (double)g_first.h.fps) {
        near_at(&g_first, now - g_began, false, o);
        return NEAR_BARE;
    }
    if (g_first.frames && !strcmp(g_name, "first") && !strncmp(role, g_role, NAME) && (!g_hold.frames || g_hold_ended > 0)) {
        const double after = now - g_began - (g_first.h.frames - 1) / (double)g_first.h.fps;
        if (after < COMES && sinks(&g_first)) { *down = BELOW * (1 - ease(after / COMES)); return NEAR_BACK; }
    }
    if (!g_near[ENDS].frames || !g_hold.frames || strncmp(role, g_role, NAME)) return NEAR_NONE;
    if (!(g_hold_ended > 0)) { near_in(now, o); return NEAR_OURS; }
    const double t = now - g_hold_ended, end = lasts(ENDS);
    if (t < end) {
        float was[CLIP_BONES][12];
        near_in(g_hold_ended, was);
        near_at(&g_near[ENDS], t, false, o);
        if (t < SWIFT) for (int i = 0; i < CLIP_BONES; i++) if (moved(g_near[ENDS].h.joints[i])) between(was[i], o[i], ease(t / SWIFT), g_near[ENDS].h.joints[i], o[i]);
        return NEAR_OURS;
    }
    if (t >= end + COMES) return NEAR_NONE;
    *down = BELOW * (1 - ease((t - end) / COMES));
    return NEAR_BACK;
}
int own_clip_near(const char *role, float (*bones)[12], float *down) {
    AcquireSRWLockShared(&g_lock);
    const int is = near_now(role, seconds(), bones, down);
    ReleaseSRWLockShared(&g_lock);
    return is;
}
double own_clip_plays(const char *role, const char *name) {
    AcquireSRWLockShared(&g_lock);
    const double t = seconds() - g_began, since = g_clip.frames && !(g_ended > 0) && t < (g_clip.h.frames - 1) / (double)g_clip.h.fps && !strncmp(role, g_role, NAME) && !strcmp(name, g_name) ? fmax(0, t) : -1;
    ReleaseSRWLockShared(&g_lock);
    return since;
}
int own_clip_blow(const char *role, double *since, double *length) {
    AcquireSRWLockShared(&g_lock);
    const double t = seconds() - g_began, all = g_clip.frames ? (g_clip.h.frames - 1) / (double)g_clip.h.fps : 0;
    const int n = g_clip.frames && !(g_ended > 0) && t >= 0 && t < all && is_blow(g_name) && !strncmp(role, g_role, NAME) ? g_name[11] - '0' : 0;
    *since = t; *length = all;
    ReleaseSRWLockShared(&g_lock);
    return n;
}
bool own_clip_blow_arm(double t, float *elbow, float *hand) {
    enum { FOREARM = 21 };
    AcquireSRWLockShared(&g_lock);
    const bool ok = g_clip.frames && is_blow(g_name);
    if (ok) {
        const double x = fmax(0, fmin(t * g_clip.h.fps, g_clip.h.frames - 1.001));
        const uint32_t a = (uint32_t)x;
        float m[12];
        frame(&g_clip, a, a + 1, (float)(x - a), FOREARM, m); joint_at(m, g_clip.h.joints[FOREARM], elbow);
        frame(&g_clip, a, a + 1, (float)(x - a), RIGHT, m); joint_at(m, g_clip.h.joints[RIGHT], hand);
    }
    ReleaseSRWLockShared(&g_lock);
    return ok;
}
static float apart_from(const float *bones, const uint8_t *order, float (*pose_)[12]) {  // on average, of the joints
    float sum = 0;
    int n = 0;
    for (int i = 0; i < CLIP_BONES; i++) {
        float a[3], b[3];
        if (!moved(g_drawn.joints[i])) continue;
        joint_at(bones + 12 * (order ? order[i] : i), g_drawn.joints[i], a); joint_at(pose_[i], g_drawn.joints[i], b);
        sum += sqrtf((a[0] - b[0]) * (a[0] - b[0]) + (a[1] - b[1]) * (a[1] - b[1]) + (a[2] - b[2]) * (a[2] - b[2])); n++;
    }
    return n && isfinite(sum) ? sum / n : 1e9f;
}
#define ALIKE .5f  // metres, on average: the pose is that of the picture before, after a stall an older one (0.2 seen; 0.05 at most otherwise). Ours
bool own_clip_shadow(float *bones, const uint8_t *order) {
    AcquireSRWLockShared(&g_lock);
    const bool his = fresh() && !g_drawn.same && (apart_from(bones, order, g_drawn.theirs) < ALIKE || apart_from(bones, order, g_drawn.ours) < ALIKE);  // ours: this place in memory has it already
    if (his) for (int i = 0; i < CLIP_BONES; i++) if (moved(g_drawn.joints[i])) memcpy(bones + 12 * (order ? order[i] : i), g_drawn.ours[i], 48);
    ReleaseSRWLockShared(&g_lock);
    return his;
}
#define FEET .1f  // metres: what begins at the height of his feet stands there, like the body of somebody else. Ours
static bool turns(const float *m) {  // a place in the world: it turns, moves and has at most one scale
    const float a = m[0] * m[0] + m[1] * m[1] + m[2] * m[2], b = m[4] * m[4] + m[5] * m[5] + m[6] * m[6], c = m[8] * m[8] + m[9] * m[9] + m[10] * m[10];
    return a > .01f && a < 100 && fabsf(a - b) < .02f * a && fabsf(a - c) < .02f * a && fabsf(m[0] * m[4] + m[1] * m[5] + m[2] * m[6]) < .02f * a;
}
#define GRIP .25f  // metres from the joint of the hand: what he holds in it. Ours
#define REACH .5f  // metres from the joint. Ours: far enough for a shield on the back, and nobody's feet are there
// The guns of the stance. The game's body twirls them and may bring one to the other hand, so where a gun is does not always tell which one it is. What has
// been still in the right hand for some pictures is his gun, and from then on each thing with as many indices is put there in just that way: the two guns of
// the game have one mesh, and lie in each other. What was only ever seen in the left hand is not drawn.
enum { KINDS = 16, STILL = 5 };
#define ALIKE_GRIP .03f
#define ARMS 1.3f  // metres from the upper back: as far as a gun in a hand gets. Ours
static struct { uint32_t n; int right; bool left; double when; float grip[12]; } g_kinds[KINDS];  // right: in how many pictures it was still there; STILL: it is his
static float to_joint(int bone, const float *item) {  // of the game's body
    const float *r = g_drawn.joints[bone];
    float w[12], at[3], d = 0;
    if (!moved(r)) return 1e9f;
    times(g_drawn.world, g_drawn.theirs[bone], w); joint_at(w, r, at);
    for (int i = 0; i < 3; i++) d += (at[i] - item[4 * i + 3]) * (at[i] - item[4 * i + 3]);
    return isfinite(d) ? sqrtf(d) : 1e9f;
}
static int gun(const float *item, uint32_t n, float *grip) {  // CLIP_STAYS: not known as one, CLIP_MOVED: at grip in the right hand, CLIP_HIDDEN
    if (!n || !g_hold.frames || g_hold_ended || to_joint(SPINE, item) > ARMS) return CLIP_STAYS;
    const float l = to_joint(LEFT, item), r = to_joint(RIGHT, item);
    int k = 0;
    while (k < KINDS && g_kinds[k].n && g_kinds[k].n != n) k++;
    if (k == KINDS || (!g_kinds[k].n && l > GRIP && r > GRIP)) return CLIP_STAYS;
    g_kinds[k].n = n;
    if (g_kinds[k].right < STILL && r < GRIP && r < l) {
        float w[12], m[12], most = 0;
        times(g_drawn.world, g_drawn.theirs[RIGHT], w); back(w, w); times(w, item, m);
        for (int i = 0; i < 12; i++) most = fmaxf(most, fabsf(m[i] - g_kinds[k].grip[i]));
        if (!(most < ALIKE_GRIP)) { memcpy(g_kinds[k].grip, m, 48); g_kinds[k].right = 1; g_kinds[k].when = g_drawn.when; }
        else if (g_kinds[k].when != g_drawn.when) { g_kinds[k].right++; g_kinds[k].when = g_drawn.when; }
    } else if (l < GRIP && l < r) g_kinds[k].left = true;
    if (g_kinds[k].right >= STILL) { memcpy(grip, g_kinds[k].grip, 48); return CLIP_MOVED; }
    return g_kinds[k].left && (!g_kinds[k].right || (l < GRIP && l < r)) ? CLIP_HIDDEN : CLIP_STAYS;
}
int own_clip_carried(float *item, uint32_t n) {
    static struct { const float *at; float is[12]; } done[DONE];  // several draws share one place in memory: it is moved once
    static int next;
    static const int bones[3] = { SPINE, LEFT, RIGHT };
    int did = CLIP_STAYS;
    AcquireSRWLockExclusive(&g_lock);
    if (fresh()) {
        for (int i = 0; i < DONE; i++) if (done[i].at == item && !memcmp(done[i].is, item, 48)) { ReleaseSRWLockExclusive(&g_lock); return CLIP_MOVED; }
        if (!turns(item) || fabsf(item[7] - g_drawn.world[7]) < FEET) { ReleaseSRWLockExclusive(&g_lock); return CLIP_STAYS; }
        const bool back_ = n == 13734 || n == 2220;  // Jolder's shield on the back and what shines on it: never in a hand (own_body.c)
        if (g_drawn.bare && !back_) {  // what is in a hand of the game's body, but not what is on the back
            const float hand = fminf(to_joint(LEFT, item), to_joint(RIGHT, item));
            if (hand < GRIP && hand < to_joint(SPINE, item)) { ReleaseSRWLockExclusive(&g_lock); return CLIP_HIDDEN; }
        }
        if (g_drawn.same) { ReleaseSRWLockExclusive(&g_lock); return CLIP_STAYS; }
        float best = REACH, m[12], w[12];
        int bone = -1;
        const int is = gun(item, n, m);
        if (is == CLIP_HIDDEN) { ReleaseSRWLockExclusive(&g_lock); return CLIP_HIDDEN; }
        if (is == CLIP_MOVED) bone = RIGHT;
        else for (int k = 0; k < (back_ ? 1 : 3); k++) {
            const float d = to_joint(bones[k], item);
            if (d < best) { best = d; bone = bones[k]; }
        }
        if (bone >= 0) {  // from where it is to the bone of the game's body, and from ours to the world
            if (is != CLIP_MOVED) { times(g_drawn.world, g_drawn.theirs[bone], w); back(w, w); times(w, item, m); }
            times(g_drawn.ours[bone], m, m); times(g_drawn.world, m, m);
            if (isfinite(m[3]) && isfinite(m[7]) && isfinite(m[11])) {
                did = CLIP_MOVED;
                memcpy(item, m, 48);
                done[next].at = item; memcpy(done[next].is, m, 48); next = (next + 1) % DONE;
            }
        }
    }
    ReleaseSRWLockExclusive(&g_lock);
    return did;
}

// ---- when ----
int net_local_http_get(const char *url, char **body, size_t *len);
void window_jump(void);
static void holding(const char *role, bool on, double after) {  // after: seconds until the stance comes in
    static const char *const near_[4] = { "super", "super-hold", "super-shot", "super-end" };
    static const char *const moves_[WAYS] = { "super-move", "super-move-back", "super-move-left", "super-move-right" };
    clip c = { 0 }, n[4] = { 0 }, m[WAYS] = { 0 };
    float (*old)[CLIP_BONES][12] = NULL;
    AcquireSRWLockShared(&g_lock);
    const bool is = g_hold.frames && !g_hold_ended && !strncmp(role, g_role, NAME);
    ReleaseSRWLockShared(&g_lock);
    if (is == on) return;
    if (on) {
        char path[1200];
        snprintf(path, sizeof path, "%s\\characters\\%s\\super-hold.dat", g_opt.data_root, role);
        if (!read_clip(path, &c)) return;
        bool all = true;
        for (int i = 0; i < 4 && all; i++) {
            snprintf(path, sizeof path, "%s\\characters\\%s\\%s-near.dat", g_opt.data_root, role, near_[i]);
            all = read_clip(path, &n[i]);
        }
        if (!all) for (int i = 0; i < 4; i++) { free(n[i].frames); n[i].frames = NULL; }
        bool ways = true;
        for (int i = 0; i < WAYS && ways; i++) {
            snprintf(path, sizeof path, "%s\\characters\\%s\\%s.dat", g_opt.data_root, role, moves_[i]);
            ways = GetFileAttributesA(path) != INVALID_FILE_ATTRIBUTES && read_clip(path, &m[i]);
        }
        if (!ways) for (int i = 0; i < WAYS; i++) { free(m[i].frames); m[i].frames = NULL; }
    }
    AcquireSRWLockExclusive(&g_lock);
    if (on) { old = g_hold.frames; g_hold = c; g_hold_began = seconds() + after; g_hold_ended = 0; for (int i = 0; i < 4; i++) { clip was = g_near[i]; g_near[i] = n[i]; n[i] = was; } for (int i = 0; i < WAYS; i++) { clip was = g_move[i]; g_move[i] = m[i]; m[i] = was; } g_near_began = seconds(); }
    else g_hold_ended = seconds();
    if (strncmp(role, g_role, NAME)) memset(g_kinds, 0, sizeof g_kinds);
    snprintf(g_role, sizeof g_role, "%s", role);
    ReleaseSRWLockExclusive(&g_lock);
    free(old);
    if (on) for (int i = 0; i < 4; i++) free(n[i].frames);
    if (on) for (int i = 0; i < WAYS; i++) free(m[i].frames);
}
static clip first_near(const char *role, const char *name) {
    char path[1200];
    clip c = { 0 };
    snprintf(path, sizeof path, "%s\\characters\\%s\\first-near.dat", g_opt.data_root, role);
    if (!strcmp(name, "first")) read_clip(path, &c);
    return c;
}
static void begin(const char *role, const char *name, int hands) {
    char path[1200];
    clip c = { 0 };
    snprintf(path, sizeof path, "%s\\characters\\%s\\%s.dat", g_opt.data_root, role, name);
    const bool ok = read_clip(path, &c);  // each time: so another one can be tried without a new start
    const clip n = first_near(role, name);
    AcquireSRWLockExclusive(&g_lock);
    const clip was = g_first;
    g_first = n;
    float (*old)[CLIP_BONES][12] = g_clip.frames, (*older)[CLIP_BONES][12] = g_gathered.frames;
    g_gathered.frames = NULL;
    const bool follows = is_blow(name) && is_blow(g_name);
    if (ok && !(g_ended > 0) && ((g_gathers && !strcmp(name, "super-shot")) || follows) && !strncmp(role, g_role, NAME)) { g_gathered_goes = follows; g_gathered = g_clip; g_gathered_began = g_began; old = NULL; }
    g_gathers = !strcmp(name, "super-charge");
    g_clip = c; g_hands = hands; g_began = seconds(); g_ended = 0; g_aims = !strcmp(name, "super-shot") || !strcmp(name, "super-charge") || is_blow(name);
    snprintf(g_name, sizeof g_name, "%s", name);
    snprintf(g_role, sizeof g_role, "%s", role);
    ReleaseSRWLockExclusive(&g_lock);
    free(old);
    free(older);
    free(was.frames);
    if (ok) LOGI("own clip: %s begins with %s, %u frames at %u FPS", role, name, c.h.frames, c.h.fps);
}
static void waits(const char *role, const char *name) {  // its clip begins later, and his hands are empty until then
    char path[1200];
    clip c = { 0 };
    snprintf(path, sizeof path, "%s\\characters\\%s\\%s.dat", g_opt.data_root, role, name);
    const bool ok = read_clip(path, &c);
    const clip n = first_near(role, name);
    AcquireSRWLockExclusive(&g_lock);
    const clip was = g_first;
    g_first = n;
    if (g_clip.frames && !g_ended) g_ended = seconds();
    g_hands = ok ? WAITS : FULL;
    memcpy(g_joints, c.h.joints, sizeof g_joints);
    snprintf(g_role, sizeof g_role, "%s", role);
    ReleaseSRWLockExclusive(&g_lock);
    free(c.frames);
    free(was.frames);
}
static void end(void) {
    AcquireSRWLockExclusive(&g_lock);
    if (g_hands == WAITS || g_hands == EMPTY) g_hands = FULL;
    if (g_hold.frames && !g_hold_ended) g_hold_ended = seconds();
    if (g_clip.frames && !g_ended) g_ended = seconds();
    ReleaseSRWLockExclusive(&g_lock);
}
static const char *named(const char *s) {  // which of the files, or NULL: the name of a file is never what somebody sent
    static const char *const names[] = { "first", "second", "super", "melee", "melee-back", "melee-left", "melee-right", "first-back", "first-left", "first-right", "second-back", "second-left", "second-right", "super-shot", "super-back", "super-left", "super-right",
        "super-charge", "super-blink", "super-blink-back", "super-blink-left", "super-blink-right",
        "super-blow-1", "super-blow-2", "super-blow-3", "super-blow-4", "super-blow-5" };
    if (s[0] != 'h' || !isdigit((unsigned char)s[1]) || !isdigit((unsigned char)s[2]) || !isdigit((unsigned char)s[3]) || s[4] != '-' || !isdigit((unsigned char)s[5])) return NULL;
    for (s += 5; isdigit((unsigned char)*s); s++) { }
    if (!*s) return "emote";
    for (size_t i = 0; *s == '-' && i < sizeof names / sizeof *names; i++) if (!strcmp(s + 1, names[i])) return names[i];
    return NULL;
}
static bool ends(char *s, const char *with) {  // and takes it off
    const size_t l = strlen(s), n = strlen(with);
    if (l <= n || strcmp(s + l - n, with)) return false;
    s[l - n] = 0;
    return true;
}
static DWORD WINAPI work(void *p) {
    char was[48] = "", playing[48] = "";  // playing: was without "-h"
    for (;;) {
        char url[112], now[48] = "", *body = NULL;
        size_t n = 0;
        snprintf(url, sizeof url, "http://drloader.local/player-clip?was=%s", was);
        const bool ok = net_local_http_get(url, &body, &n) == 200 && n < sizeof now;
        if (ok) memcpy(now, body, n);
        free(body);
        for (char *c = now; *c; c++) if (!isalnum((unsigned char)*c) && *c != '-') *c = 0;
        if (strcmp(was, now)) {
            memcpy(was, now, sizeof was);
            const bool held = ends(now, "-h");
            char all[48]; memcpy(all, now, sizeof all);
            const bool jump = ends(now, "-jump");
            const int hands = ends(now, "-empty") ? EMPTY : ends(now, "-bare") ? BARE : FULL;
            const bool later = !hands && ends(now, "-wait");
            const char *name = named(now);
            if (!name) { playing[0] = 0; end(); }
            else {
                const bool new_ = strcmp(playing, all) != 0;  // otherwise only the Super has begun or ended
                memcpy(playing, all, sizeof playing);
                now[NAME] = 0;
                holding(now, held, new_ && !strcmp(name, "super") ? FADE_IN : 0);  // under the cast, when that has come in
                if (new_ && later) waits(now, name);
                else if (new_) { if (jump) window_jump(); begin(now, name, hands); }
            }
        }
        if (!ok) Sleep(2000);
    }
}
void own_clip_start(void) {
    HANDLE t = CreateThread(NULL, 0, work, NULL, 0, NULL);
    if (t) CloseHandle(t);
}
