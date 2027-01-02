// Bots and other players who are new characters (docs/new-characters.md, "Bodies of others"). The game draws all of them with the body of the same character
// (roster.HOST), and a draw does not say whose it is, only where. The emulator (/player-others, server/bodies.py) says who is where: a line for each with that
// body, "7 h904 1.0 2.0 3.0": a number that stays his, the role ("me": the player), and the feet. The client shows them a little later than that, so what counts
// is where somebody was drawn in the last picture, and only who was not is looked for where the emulator has him.
#include "own_others.h"
#include <windows.h>
#include <ctype.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define STEP .7f     // metres from one picture to the next. Ours
#define FAR_ 3.5f    // metres between where he is drawn and where the emulator has him: a run of 9 m/s, 0.3 s late. Ours
#define STANDS 1.0   // seconds without a step, after which he has to be drawn just there: otherwise it is somebody else. Ours
#define OFF 1.f
#define SILENT 6.0   // seconds without an answer of the emulator. Ours
typedef struct { long number; char role[OTHERS_ROLE + 1]; float there[3], drawn[3]; double moved, began; long frame; } one;  // began: first.dat, or 0
static SRWLOCK g_lock = SRWLOCK_INIT;  // all below
static one g_ones[OTHERS_MOST];
static int g_count;
typedef struct { long number; char role[OTHERS_ROLE + 1]; double began; float takes, from[3], to[3]; } flight;
static flight g_flights[OTHERS_KNIVES];
static int g_flying;
static volatile LONG g_any;

static double seconds(void) {
    LARGE_INTEGER f, n;
    QueryPerformanceFrequency(&f); QueryPerformanceCounter(&n);
    return (double)n.QuadPart / (double)f.QuadPart;
}
static float apart(const float *a, const float *b) {
    const float x = a[0] - b[0], y = a[1] - b[1], z = a[2] - b[2];
    return sqrtf(x * x + y * y + z * z);
}
static void said(const char *s, double now) {
    one next[OTHERS_MOST];
    flight fly[OTHERS_KNIVES];
    int n = 0, flies = 0;
    bool other = false;
    for (; s && *s; s = strchr(s, '\n'), s = s ? s + 1 : NULL) {
        char line[120];
        snprintf(line, sizeof line, "%.*s", (int)strcspn(s, "\n"), s);
        if (line[0] == 'k') {  // a knife: "k 8 h903 0.05 0.30" and from where to where
            flight *k = &fly[flies];
            float age;
            if (flies == OTHERS_KNIVES || sscanf(line, "k %ld %4[a-z0-9] %f %f %f %f %f %f %f %f", &k->number, k->role, &age, &k->takes, &k->from[0], &k->from[1], &k->from[2], &k->to[0], &k->to[1], &k->to[2]) != 10) continue;
            if (!(k->takes > .01f && k->takes < 10) || !isfinite(age) || !isfinite(k->from[0] + k->from[1] + k->from[2] + k->to[0] + k->to[1] + k->to[2])) continue;
            k->began = now - age;
            flies++;
            continue;
        }
        if (line[0] == 'c') {  // "c 7 0.15": he has been doing what first.dat is for so long. After the line that he is in
            long whose;
            float age;
            if (sscanf(line, "c %ld %f", &whose, &age) == 2 && isfinite(age)) for (int i = 0; i < n; i++) if (next[i].number == whose) next[i].began = now - age;
            continue;
        }
        if (n == OTHERS_MOST) continue;
        one *o = &next[n];
        memset(o, 0, sizeof *o);
        if (sscanf(line, "%ld %4[a-z0-9] %f %f %f", &o->number, o->role, &o->there[0], &o->there[1], &o->there[2]) != 5) continue;
        if (!isfinite(o->there[0]) || !isfinite(o->there[1]) || !isfinite(o->there[2])) continue;
        o->moved = now; o->frame = -9;
        if (strcmp(o->role, "me")) other = true;
        n++;
    }
    AcquireSRWLockExclusive(&g_lock);
    for (int i = 0; i < n; i++) for (int j = 0; j < g_count; j++) if (next[i].number == g_ones[j].number) {
        one *a = &next[i];
        const one *b = &g_ones[j];
        if (a->began > 0 && fabs(a->began - b->began) < .3) a->began = b->began;  // evenly
        a->frame = b->frame; memcpy(a->drawn, b->drawn, sizeof a->drawn);
        if (apart(a->there, b->there) < .05f) a->moved = b->moved;
        if (now - a->moved > STANDS && apart(a->there, a->drawn) > OFF) a->frame = -9;  // that is somebody else, or he: look again
    }
    for (int i = 0; i < flies; i++) for (int j = 0; j < g_flying; j++) if (fly[i].number == g_flights[j].number) fly[i].began = g_flights[j].began;
    memcpy(g_flights, fly, (size_t)flies * sizeof *fly);
    g_flying = flies;
    memcpy(g_ones, next, (size_t)n * sizeof *next);
    g_count = other ? n : 0;
    InterlockedExchange(&g_any, other);
    ReleaseSRWLockExclusive(&g_lock);
}
static int in_the_air(double now, char (*role)[OTHERS_ROLE + 1], float (*o)[12]) {
    int n = 0;
    AcquireSRWLockShared(&g_lock);
    for (int i = 0; i < g_flying; i++) {
        const flight *k = &g_flights[i];
        const float s = (float)((now - k->began) / k->takes), x = k->to[0] - k->from[0], y = k->to[1] - k->from[1], z = k->to[2] - k->from[2];
        const float flat = sqrtf(x * x + z * z), all = sqrtf(flat * flat + y * y);
        if (s < 0 || s >= 1 || flat < .01f) continue;
        const float f[3] = { x / all, y / all, z / all }, r[3] = { z / flat, 0, -x / flat }, u[3] = { f[1] * r[2], f[2] * r[0] - f[0] * r[2], -f[1] * r[0] };
        for (int a = 0; a < 3; a++) { o[n][4 * a] = r[a]; o[n][4 * a + 1] = u[a]; o[n][4 * a + 2] = f[a]; o[n][4 * a + 3] = k->from[a] + (k->to[a] - k->from[a]) * s; }  // its point is at +Z
        memcpy(role[n++], k->role, sizeof k->role);
    }
    ReleaseSRWLockShared(&g_lock);
    return n;
}
int own_others_knives(char (*role)[OTHERS_ROLE + 1], float (*o)[12]) { return g_any ? in_the_air(seconds(), role, o) : 0; }
double own_others_plays(long number) {
    double t = -1;
    AcquireSRWLockShared(&g_lock);
    for (int i = 0; i < g_count; i++) if (g_ones[i].number == number && g_ones[i].began > 0) t = seconds() - g_ones[i].began;
    ReleaseSRWLockShared(&g_lock);
    return t;
}
bool own_others_any(void) { return g_any != 0; }
int own_others_who(const float *at, long frame, char *role, long *number) {
    if (!g_any) return WHO_UNKNOWN;
    int found = -1;
    float least = STEP;
    AcquireSRWLockExclusive(&g_lock);
    for (int i = 0; i < g_count; i++) if (frame - g_ones[i].frame <= 3) {
        const float d = apart(at, g_ones[i].drawn);
        if (d < least) { least = d; found = i; }
    }
    if (found < 0) {
        least = FAR_;
        for (int i = 0; i < g_count; i++) if (frame - g_ones[i].frame > 3) {
            const float d = apart(at, g_ones[i].there);
            if (d < least) { least = d; found = i; }
        }
    }
    int is = WHO_UNKNOWN;
    if (found >= 0) {
        one *o = &g_ones[found];
        o->frame = frame; memcpy(o->drawn, at, sizeof o->drawn);
        is = !strcmp(o->role, "me") ? WHO_ME : !strcmp(o->role, "none") ? WHO_GAMES : WHO_OTHER;
        if (role) memcpy(role, o->role, sizeof o->role);
        if (number) *number = o->number;
    }
    ReleaseSRWLockExclusive(&g_lock);
    return is;
}
#ifndef OWN_OTHERS_TEST
void own_clip_read_other(const char *role);
int net_local_http_get(const char *url, char **body, size_t *len);
static DWORD WINAPI work(void *p) {
    double heard = seconds();
    for (;;) {
        char *body = NULL;
        size_t n = 0;
        const bool ok = net_local_http_get("http://drloader.local/player-others", &body, &n) == 200 && n < 4096;
        const double now = seconds();
        char *text = ok ? malloc(n + 1) : NULL;
        if (text) { memcpy(text, body, n); text[n] = 0; said(text, now); heard = now; free(text);
            for (int i = 0; i < g_count; i++) own_clip_read_other(g_ones[i].role); }  // only this thread writes them
        else if (now - heard > SILENT) said("", now);
        free(body);
        Sleep(ok ? 10 : 2000);  // the emulator answers when it has something, or after a while
    }
    return 0;
}
void own_others_start(void) {
    HANDLE t = CreateThread(NULL, 0, work, NULL, 0, NULL);
    if (t) CloseHandle(t);
}
#endif
