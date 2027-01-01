// The knives of a new character: the emulator (/player-knives, server/knives.py) says where they go, and own_body.c draws them there.
// "7 h903 0.200": the seventh thing that it says, whose, and when they leave his hand, in seconds of first.dat. Then a line for each that flies: its
// number, its place in the fan, the seconds that it takes, and where to. That place can still change under way, when the bullet of the game has hit.
// Then, if it stays, where it lies and which way it leans there: it falls to that place, and is there until the emulator leaves out its line.
// They leave the hand all at once, spread to both sides, and come together again where they go. The point (+Z of knife.osm) is always ahead.
#include "own_knives.h"
#include <windows.h>
#include <ctype.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define WIDE .16f  // metres between two of them at most, half way. Ours
#define HIGH .10f  // as high above the line the middle ones go, half way. Ours
#define PI 3.14159265f
#define FALLS .3  // seconds from the hit to the ground, as in server/knives.py
#define DEEP .15f  // metres from the ground to its middle: the tip is in it. Ours
#define LEANS .5f  // how far it leans: 0 upright. Ours
typedef struct { long long id; int place; float takes, to[3], lies[3], turn, from[3]; double when; bool stays, left; } knife;
static SRWLOCK g_lock = SRWLOCK_INIT;  // all below
static knife g_knives[KNIVES_MOST];
static int g_count;
static char g_role[5];
static double g_release = -1;

static double seconds(void) {
    LARGE_INTEGER f, n;
    QueryPerformanceFrequency(&f); QueryPerformanceCounter(&n);
    return (double)n.QuadPart / (double)f.QuadPart;
}
static void said(const char *s, double now) {  // all that the emulator says, without its number
    knife fly[KNIVES_MOST];
    char role[5] = "";
    float release = -1;
    int n = 0;
    if (sscanf(s, "%4[h0-9] %f", role, &release) != 2 || strlen(role) != 4 || !(release >= 0 && release <= 2)) { role[0] = 0; release = -1; }
    for (s = role[0] ? strchr(s, '\n') : NULL; s && n < KNIVES_MOST; s = strchr(s + 1, '\n')) {
        knife *k = &fly[n];
        memset(k, 0, sizeof *k);
        char line[160];
        snprintf(line, sizeof line, "%.*s", (int)strcspn(s + 1, "\n"), s + 1);  // or it would read on in the next one
        const int has = sscanf(line, "%lld %d %f %f %f %f %f %f %f %f", &k->id, &k->place, &k->takes, &k->to[0], &k->to[1], &k->to[2], &k->lies[0], &k->lies[1], &k->lies[2], &k->turn);
        k->stays = has == 10 && isfinite(k->lies[0]) && isfinite(k->lies[1]) && isfinite(k->lies[2]) && isfinite(k->turn);
        if ((has != 6 && has != 10) || k->place < 0 || k->place >= KNIVES || !(k->takes > .01f && k->takes < 10)) continue;
        if (!isfinite(k->to[0]) || !isfinite(k->to[1]) || !isfinite(k->to[2])) continue;
        k->when = now;
        n++;
    }
    AcquireSRWLockExclusive(&g_lock);
    for (int i = 0; i < n; i++) for (int j = 0; j < g_count; j++) if (fly[i].id == g_knives[j].id) {  // it is on its way already
        fly[i].when = g_knives[j].when; fly[i].left = g_knives[j].left;
        memcpy(fly[i].from, g_knives[j].from, sizeof fly[i].from);
    }
    memcpy(g_knives, fly, (size_t)n * sizeof *fly);
    g_count = n; g_release = release;
    memcpy(g_role, role, sizeof g_role);
    ReleaseSRWLockExclusive(&g_lock);
}
static void at(const knife *k, float s, float *o) {  // s: 0 in his hand, 1 there
    const float x = k->to[0] - k->from[0], z = k->to[2] - k->from[2], flat = sqrtf(x * x + z * z), side = sinf(PI * s) * WIDE * ((float)k->place - (KNIVES - 1) / 2.f);
    const float up = sinf(PI * s) * HIGH * (k->place % 2 ? 1.f : -.3f);
    for (int i = 0; i < 3; i++) o[i] = k->from[i] + (k->to[i] - k->from[i]) * s;
    if (flat > .01f) { o[0] += z / flat * side; o[2] -= x / flat * side; }
    o[1] += up;
}
static bool points(const float *here, const float *way, float *o) {
    float f[3] = { way[0], way[1], way[2] }, r[3], len = sqrtf(f[0] * f[0] + f[1] * f[1] + f[2] * f[2]);
    if (!(len > 1e-6f)) return false;
    for (int i = 0; i < 3; i++) f[i] /= len;
    len = sqrtf(f[0] * f[0] + f[2] * f[2]);
    if (len > 1e-3f) { r[0] = f[2] / len; r[1] = 0; r[2] = -f[0] / len; } else { r[0] = 1; r[1] = r[2] = 0; }
    const float u[3] = { f[1] * r[2] - f[2] * r[1], f[2] * r[0] - f[0] * r[2], f[0] * r[1] - f[1] * r[0] };
    for (int i = 0; i < 3; i++) { o[4 * i] = r[i]; o[4 * i + 1] = u[i]; o[4 * i + 2] = f[i]; o[4 * i + 3] = here[i]; }
    return true;
}
static bool stands(const knife *k, float s, float *o) {
    float here[3], next[3];
    at(k, s, here); at(k, s + .01f, next);
    for (int i = 0; i < 3; i++) next[i] -= here[i];
    return points(here, next, o);
}
static bool lies(const knife *k, double since, float *o) {  // since it has hit
    const float s = since < FALLS ? (float)(since / FALLS) : 1, down = s * s;
    const float rests[3] = { sinf(k->turn) * LEANS, -1, cosf(k->turn) * LEANS };
    float here[3], way[3], len = 0;
    for (int i = 0; i < 3; i++) { way[i] = k->to[i] - k->from[i]; len += way[i] * way[i]; }
    len = len > 1e-6f ? sqrtf(len) : 1;
    for (int i = 0; i < 3; i++) {
        const float there = k->lies[i] + (i == 1 ? DEEP : 0);
        here[i] = k->to[i] + (there - k->to[i]) * (i == 1 ? down : s);
        way[i] = way[i] / len * (1 - s) + rests[i] * s;
    }
    return points(here, way, o);
}
static int flying(const float *hand, double now, float (*o)[12], int *flies) {
    int n = 0;
    *flies = 0;
    AcquireSRWLockExclusive(&g_lock);
    for (int i = 0; i < g_count; i++) {
        knife *k = &g_knives[i];
        if (!k->left) { memcpy(k->from, hand, sizeof k->from); k->left = true; }
        const double s = (now - k->when) / k->takes;
        if (s >= 0 && s < 1 && stands(k, (float)s, o[n])) { n++; ++*flies; }
        else if (s >= 1 && k->stays && lies(k, now - k->when - k->takes, o[n])) n++;
    }
    ReleaseSRWLockExclusive(&g_lock);
    return n;
}
int own_knives(const float *hand, float (*o)[12], int *flies) { return flying(hand, seconds(), o, flies); }
double own_knives_release(const char *role) {
    AcquireSRWLockShared(&g_lock);
    const double is = !strncmp(role, g_role, 4) && g_role[0] ? g_release : -1;
    ReleaseSRWLockShared(&g_lock);
    return is;
}

int net_local_http_get(const char *url, char **body, size_t *len);
static DWORD WINAPI work(void *p) {
    char was[24] = "";
    for (;;) {
        char url[96], now[2048] = "", *body = NULL;
        size_t n = 0;
        snprintf(url, sizeof url, "http://drloader.local/player-knives?was=%s", was);
        const bool ok = net_local_http_get(url, &body, &n) == 200 && n < sizeof now;
        if (ok) memcpy(now, body, n);
        free(body);
        size_t d = strspn(now, "0123456789");
        if (ok && d && d < sizeof was && now[d] == ' ') { memcpy(was, now, d); was[d] = 0; said(now + d + 1, seconds()); }
        else Sleep(2000);
    }
}
void own_knives_start(void) {
    HANDLE t = CreateThread(NULL, 0, work, NULL, 0, NULL);
    if (t) CloseHandle(t);
}
