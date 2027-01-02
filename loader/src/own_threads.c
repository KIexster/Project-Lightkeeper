// Threads of nanites from the hands of a new character to somebody else: the emulator (/player-threads, server/threads.py) says to whom, and own_body.c draws them.
// "7 h111": the seventh thing that it says, and whose they are. Then a line for each: its number, where it ends, and 0. It is gone when its line is.
// With 1 instead of 0 it is a mark: somebody at whom a thread burst, with nanites around him. With 2 it is a dart, nanites that fly there: then how many
// seconds they take and, if that is not his arm, where they begin. A dart goes its way to the end, whether its line is still there or not.
#include "own_threads.h"
#include <windows.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define GOES .45  // seconds, in which it comes loose and is drawn into his hands. Ours
#define FADES .8  // the same for a mark, whose nanites fly away. Ours
#define FOLLOWS 14.  // how fast its end is where the emulator says, which is some ten times a second. Ours
#define TRAIL .65  // seconds that the trail of a dart, and what it does where it ends, last after it. Ours
typedef struct { long long id; float at[3], goal[3], from[3], takes; double began, ended; bool there, begins; } thread;
static SRWLOCK g_lock = SRWLOCK_INIT;  // all below
static thread g_all[3][DARTS];
static const int g_most[3] = { THREADS, THREADS, DARTS };
static char g_role[5];
static double g_then[3];

static double seconds(void) {
    LARGE_INTEGER f, n;
    QueryPerformanceFrequency(&f); QueryPerformanceCounter(&n);
    return (double)n.QuadPart / (double)f.QuadPart;
}
static void said(const char *s, double now) {  // all that the emulator says, without its number
    char role[5] = "";
    bool still[3][DARTS] = { { false } };
    if (sscanf(s, "%4[h0-9]", role) != 1 || strlen(role) != 4) role[0] = 0;
    AcquireSRWLockExclusive(&g_lock);
    // First those that are there already, so that what is no longer said makes room for what is new: with all places taken, a second mark on the same three would be lost
    for (int new_ = 0; new_ < 2; new_++) {
    for (const char *l = role[0] ? strchr(s, '\n') : NULL; l; l = strchr(l + 1, '\n')) {
        long long id;
        int kind;
        float to[3], takes = 0, from[3];
        char line[128];
        snprintf(line, sizeof line, "%.*s", (int)strcspn(l + 1, "\n"), l + 1);
        const int n = sscanf(line, "%lld %f %f %f %d %f %f %f %f", &id, &to[0], &to[1], &to[2], &kind, &takes, &from[0], &from[1], &from[2]);
        if (n < 5 || kind < 0 || kind > 2 || (kind == THREAD_DARTS && (n < 6 || !(takes > .01f && takes < 20))) || !isfinite(to[0]) || !isfinite(to[1]) || !isfinite(to[2])) continue;
        thread *g_threads = g_all[kind];
        int at = -1;
        for (int i = 0; i < g_most[kind]; i++) if (g_threads[i].there && g_threads[i].id == id) at = i;
        if (at < 0 && !new_) continue;
        for (int i = 0; i < g_most[kind] && at < 0; i++) if (!g_threads[i].there) at = i;
        for (int i = 0; i < g_most[kind] && at < 0; i++) if (g_threads[i].ended > 0) at = i;  // one that goes makes room
        if (at < 0) continue;
        thread *t = &g_threads[at];
        if (!t->there || t->id != id) {
            *t = (thread){ .id = id, .began = now, .there = true, .takes = takes, .begins = n == 9 && isfinite(from[0]) && isfinite(from[1]) && isfinite(from[2]) };
            memcpy(t->at, to, sizeof to);
            if (t->begins) memcpy(t->from, from, sizeof from);
        }
        memcpy(t->goal, to, sizeof to);
        still[kind][at] = true;
    }
    for (int k = 0; k < 3; k++) for (int i = 0; i < g_most[k]; i++) if (g_all[k][i].there && !still[k][i] && !(g_all[k][i].ended > 0)) g_all[k][i].ended = now;
    }
    if (role[0]) memcpy(g_role, role, sizeof g_role);
    ReleaseSRWLockExclusive(&g_lock);
}
static bool threads(int kind, const char *role, double now, float (*to)[4], float *age, float *gone) {
    bool any = false;
    AcquireSRWLockExclusive(&g_lock);
    const float step = (float)(1 - exp(-FOLLOWS * fmin(.2, fmax(0, now - g_then[kind]))));
    const double goes = kind == THREAD_MARKS ? FADES : GOES;
    g_then[kind] = now;
    for (int i = 0; i < THREADS; i++) {
        thread *t = &g_all[kind][i];
        to[i][0] = to[i][1] = to[i][2] = to[i][3] = age[i] = gone[i] = 0;
        if (t->there && t->ended > 0 && now - t->ended >= goes) t->there = false;
        if (!t->there || strncmp(role, g_role, 4)) continue;
        for (int k = 0; k < 3; k++) to[i][k] = t->at[k] += (t->goal[k] - t->at[k]) * step;
        to[i][3] = 1; age[i] = (float)(now - t->began);
        gone[i] = t->ended > 0 ? (float)((now - t->ended) / goes) : 0;
        any = true;
    }
    ReleaseSRWLockExclusive(&g_lock);
    return any;
}
bool own_threads(int kind, const char *role, float (*to)[4], float *age, float *gone) { return threads(kind, role, seconds(), to, age, gone); }

bool own_darts(const char *role, const float arm[3], own_dart *o) {
    const double now = seconds();
    bool any = false;
    AcquireSRWLockExclusive(&g_lock);
    const float step = (float)(1 - exp(-FOLLOWS * fmin(.2, fmax(0, now - g_then[THREAD_DARTS]))));
    g_then[THREAD_DARTS] = now;
    for (int i = 0; i < DARTS; i++) {
        thread *t = &g_all[THREAD_DARTS][i];
        o[i].there = false;
        if (t->there && now - t->began >= t->takes + TRAIL) t->there = false;
        if (!t->there || strncmp(role, g_role, 4)) continue;
        if (!t->begins) { memcpy(t->from, arm, sizeof t->from); t->begins = true; }  // it stays where his arm was then
        for (int k = 0; k < 3; k++) { o[i].from[k] = t->from[k]; o[i].to[k] = t->at[k] += (t->goal[k] - t->at[k]) * step; }
        o[i].takes = t->takes; o[i].age = (float)(now - t->began); o[i].which = (float)(t->id % 997);
        o[i].there = any = true;
    }
    ReleaseSRWLockExclusive(&g_lock);
    return any;
}

int net_local_http_get(const char *url, char **body, size_t *len);
static DWORD WINAPI work(void *p) {
    char was[24] = "";
    for (;;) {
        char url[96], now[1024] = "", *body = NULL;
        size_t n = 0;
        snprintf(url, sizeof url, "http://drloader.local/player-threads?was=%s", was);
        const bool ok = net_local_http_get(url, &body, &n) == 200 && n < sizeof now;
        if (ok) memcpy(now, body, n);
        free(body);
        const size_t d = strspn(now, "0123456789");
        if (ok && d && d < sizeof was && now[d] == ' ') { memcpy(was, now, d); was[d] = 0; said(now + d + 1, seconds()); }
        else { said("", seconds()); Sleep(2000); }
    }
}
void own_threads_start(void) {
    HANDLE t = CreateThread(NULL, 0, work, NULL, 0, NULL);
    if (t) CloseHandle(t);
}
