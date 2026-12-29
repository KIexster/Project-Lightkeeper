// The game's videos (com.netease.messiah.CCLive, loader/src/cclive.c). This version cannot play them yet: it reports each one as completed
// at once, so that the game goes on.
#include "jni.h"
#include <unistd.h>

#define CCLIVE "com/netease/messiah/CCLive"
jobj *android_singleton(const char *cls);
static void (*g_notify)(void *env, jobj *self, jobj *msg);
static void (*g_close)(void *env, jobj *cls);
static atomic_int g_session, g_loops = 1;

static void *skip(void *arg) {
    int session = (int)(intptr_t)arg, loops = g_loops;
    usleep(20000);  // let StartLiveWithLocalVideo return first
    if (g_close) g_close(g_jni_env, &jni_class(CCLIVE)->obj);
    static const char *const said[] = { "prepare", "open", "buffer:100", "onPlayCompleted, finish" };
    for (int i = 0; i < (loops == 1 ? 4 : 3) && session == g_session; i++) g_notify(g_jni_env, android_singleton(CCLIVE), jni_new_string(said[i]));
    return NULL;
}
#define H(fn) static jval fn(jmeth *m, jobj *self, const jval *a)
H(h_nothing) { return (jval){ 0 }; }
H(h_loops) { g_loops = a[0].i; return (jval){ 0 }; }
H(h_start) {
    LOGI("video: %s is left out", jni_str(a[0].l));
    if (g_notify) run_thread(skip, (void *)(intptr_t)++g_session);
    return (jval){ 0 };
}
H(h_stop) { g_session++; return (jval){ 0 }; }

void cclive_register(struct elf_lib *game) {
    g_notify = (void (*)(void *, jobj *, jobj *))elf_sym(game, "Java_com_netease_messiah_CCLive_OnNotify");
    g_close = (void (*)(void *, jobj *))elf_sym(game, "Java_com_netease_messiah_CCLive_NativeOnClose");
    static const char *const quiet[] = { "SetEnableMediaCodec", "SetLogEnable", "SetVolume" };
    for (size_t i = 0; i < 3; i++) jni_register(CCLIVE, quiet[i], "*", h_nothing);
    jni_register(CCLIVE, "SetLoopCount", "*", h_loops);
    jni_register(CCLIVE, "StartLiveWithLocalVideo", "*", h_start);
    jni_register(CCLIVE, "StopLive", "*", h_stop);
}
