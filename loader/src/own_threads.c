// Threads of nanites from the hands of a new character to somebody else: the emulator (/player-threads, server/threads.py) says to whom, and own_body.c draws them.
// "7 h111": the seventh thing that it says, and whose they are. Then a line for each: its number, where it ends, and 0. It is gone when its line is.
// With 1 instead of 0 it is a mark: somebody at whom a thread burst, with nanites around him.
#include "own_threads.h"
#include <windows.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define GOES .45  // seconds, in which it comes loose and is drawn into his hands. Ours
#define FADES .8  // the same for a mark, whose nanites fly away. Ours
#define FOLLOWS 14.  // how fast its end is where the emulator says, which is some ten times a second. Ours
typedef struct { long long id; float at[3], goal[3]; double began, ended; bool there; } thread;
static SRWLOCK g_lock = SRWLOCK_INIT;  // all below
static thread g_all[2][THREADS];
static char g_role[5];
static double g_then[2];

static double seconds(void) {
    LARGE_INTEGER f, n;
    QueryPerformanceFrequency(&f); QueryPerformanceCounter(&n);
    return (double)n.QuadPart / (double)f.QuadPart;
}
static void said(const char *s, double now) {  // all that the emulator says, without its number
    char role[5] = "";
    bool still[2][THREADS] = { { false } };
    if (sscanf(s, "%4[h0-9]", role) != 1 || strlen(role) != 4) role[0] = 0;
    AcquireSRWLockExclusive(&g_lock);
    // First those that are there already, so that what is no longer said makes room for what is new: with all places taken, a second mark on the same three would be lost
    for (int new_ = 0; new_ < 2; new_++) {
    for (const char *l = role[0] ? strchr(s, '\n') : NULL; l; l = strchr(l + 1, '\n')) {
        long long id;
        int kind;
        float to[3];
        char line[96];
        snprintf(line, sizeof line, "%.*s", (int)strcspn(l + 1, "\n"), l + 1);
        if (sscanf(line, "%lld %f %f %f %d", &id, &to[0], &to[1], &to[2], &kind) != 5 || kind < 0 || kind > 1 || !isfinite(to[0]) || !isfinite(to[1]) || !isfinite(to[2])) continue;
        thread *g_threads = g_all[kind];
        int at = -1;
        for (int i = 0; i < THREADS; i++) if (g_threads[i].there && g_threads[i].id == id) at = i;
        if (at < 0 && !new_) continue;
        for (int i = 0; i < THREADS && at < 0; i++) if (!g_threads[i].there) at = i;
        for (int i = 0; i < THREADS && at < 0; i++) if (g_threads[i].ended > 0) at = i;  // one that goes makes room
        if (at < 0) continue;
        thread *t = &g_threads[at];
        if (!t->there || t->id != id) { *t = (thread){ .id = id, .began = now, .there = true }; memcpy(t->at, to, sizeof to); }
        memcpy(t->goal, to, sizeof to);
        still[kind][at] = true;
    }
    for (int k = 0; k < 2; k++) for (int i = 0; i < THREADS; i++) if (g_all[k][i].there && !still[k][i] && !(g_all[k][i].ended > 0)) g_all[k][i].ended = now;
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

int net_local_http_get(const char *url, char **body, size_t *len);
static DWORD WINAPI work(void *p) {
    char was[24] = "";
    for (;;) {
        char url[96], now[512] = "", *body = NULL;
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
