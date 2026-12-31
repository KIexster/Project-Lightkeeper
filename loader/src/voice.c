// Voice chat. The game's own voice engine (CCMini) is in the user's copy of the APK, in libAudioEngine.so and
// the libraries it needs. It is not part of this repository: it is loaded from there, like libGame.so.
// The game opens it when the server has voice chat. What it says on the network obeys the rules of shim_net.c (nothing, or loopback only).
//  --no-voice: not even then. The game gets a stand-in that does nothing, as when the engine cannot be loaded: without one it crashes.
//  What is said into the room is in voice_device.c (the microphone; --voice-file, --voice-tone).
//  --voice-probe FILE: without the game; starts the engine, gives it the commands of a file (JSON, one per line;
//    "wait MS" lets it work) and logs each of its answers. Details: docs/voice.md.
#include "jni.h"
#include "elf.h"
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define ENGINE "com/netease/cc/voice/CCVoiceEngine"
static const char *const g_names[] = {  // each after those it needs
    "libAudioCommon.so", "libAudioWebRTC.so", "libAudioMNN.so", "libAudioProcessing.so", "libAudioCCReName.so", "libAudioCore.so", "libAudioEngine.so",
};

typedef SYSV int32_t (*onload_fn)(void *vm, void *reserved);
typedef SYSV int32_t (*load_fn)(void *env, jobj *cls, jobj *context);
typedef SYSV int32_t (*start_fn)(void *env, jobj *cls, jobj *context, uint8_t flag, jobj *more);
typedef SYSV jobj *(*control_fn)(void *env, jobj *cls, jobj *json, int32_t context);
typedef SYSV jobj *(*data_fn)(void *env, jobj *cls);
typedef SYSV int32_t (*close_fn)(void *env, jobj *cls);
static struct { load_fn load; start_fn start; control_fn control; data_fn data; close_fn close; } g_engine;

static bool voice_load(void) {
    static int state;  // 1: ready, -1: cannot be used
    if (state) return state > 0;
    state = -1;
    void voice_device_register(void);
    voice_device_register();
    elf_lib *libs[sizeof g_names / sizeof *g_names];
    for (size_t i = 0; i < sizeof g_names / sizeof *g_names; i++) {
        char path[1200];
        snprintf(path, sizeof path, "%s\\%s", g_opt.lib_dir, g_names[i]);
        libs[i] = elf_load(path);
        if (!libs[i]) { LOGW("voice: %s cannot be loaded, there is no voice chat", g_names[i]); return false; }
    }
    for (size_t i = 0; i < sizeof g_names / sizeof *g_names; i++) elf_run_init(libs[i]);
    for (size_t i = 0; i < sizeof g_names / sizeof *g_names; i++) {
        onload_fn onload = (onload_fn)elf_sym(libs[i], "JNI_OnLoad");
        if (onload) LOGI("voice: JNI_OnLoad of %s -> %#x", g_names[i], onload(g_java_vm, NULL));
    }
    elf_lib *engine = libs[sizeof g_names / sizeof *g_names - 1];
#define ENTRY(field, name) g_engine.field = (void *)elf_sym(engine, "Java_com_netease_cc_voice_CCVoiceEngine_" name "JNI")
    ENTRY(load, "Load"); ENTRY(start, "StartCCMini"); ENTRY(control, "ControlMini"); ENTRY(data, "GetJsonData"); ENTRY(close, "CloseCCMini");
#undef ENTRY
    if (!g_engine.load || !g_engine.start || !g_engine.control || !g_engine.data || !g_engine.close) {
        LOGW("voice: this version of the engine has other entry points, there is no voice chat");
        return false;
    }
    state = 1;
    return true;
}

// The game's engine opens the library itself (dlopen) and calls it directly; CCChat gives it the context.
bool g_voice = true;
#define NO_ENGINE ((void *)&g_engine)
void *voice_library(const char *name) {
    if (strcmp(name, "libAudioEngine.so")) return NULL;
    return g_voice && voice_load() ? (void *)elf_find_by_name(name) : NO_ENGINE;
}

static SYSV int32_t not_started(void) { return -1; }
static SYSV int32_t nothing(void) { return 0; }  // no answer, no event
void *voice_stand_in(void *library, const char *symbol) {
    if (library != NO_ENGINE) return NULL;
    return !strcmp(symbol, "StartAudioSvc") ? (void *)not_started : (void *)nothing;
}

#define CCCHAT "com/netease/messiah/CCChat"
jobj *android_singleton(const char *cls);
static jobj *g_context;
static jval chat_instance(jmeth *m, jobj *self, const jval *a) { return (jval){ .l = android_singleton(CCCHAT) }; }
static jval chat_context(jmeth *m, jobj *self, const jval *a) { return (jval){ .l = g_context }; }
static jval chat_init(jmeth *m, jobj *self, const jval *a) {
    if (g_voice && voice_load()) LOGI("voice: LoadJNI -> %d", g_engine.load(g_jni_env, &jni_class(ENGINE)->obj, g_context));
    return (jval){ 0 };
}
void voice_register(jobj *context) {
    g_context = context;
    jni_register(CCCHAT, "getInstance", "*", chat_instance);
    jni_register(CCCHAT, "getContext", "*", chat_context);
    jni_register(CCCHAT, "InitCCVoiceEngineContext", "*", chat_init);
}

static jval field(jobj *o, const char *name) {
    for (jfield_val *v = o ? o->fields : NULL; v; v = v->next)
        if (!strcmp(v->f->name, name)) return v->v;
    return (jval){ 0 };
}

static void listen(int ms) {
    for (uint64_t end = GetTickCount64() + ms;;) {
        jobj *found = g_engine.data(g_jni_env, &jni_class(ENGINE)->obj);
        const char *text = found ? jni_str(field(found, "result").l) : "";
        if (*text) { LOGI("voice: -> %s (context %d, %d)", text, field(found, "context").i, field(found, "retVal").i); continue; }
        if (GetTickCount64() >= end) return;
        Sleep(10);
    }
}

static jval probe_dir(jmeth *m, jobj *self, const jval *a) {
    jobj *file = jni_new_object("java/io/File", "voice files");
    return (jval){ .l = file };
}
static jval probe_path(jmeth *m, jobj *self, const jval *a) {
    return (jval){ .l = jni_new_string("/storage/emulated/0/Android/data/com.netease.g108na/files/ccmini") };
}

int voice_probe(const char *path) {
    FILE *f = fopen(path, "r");
    if (!f) { LOGE("--voice-probe: %s cannot be read", path); return 1; }
    jni_init();
    jni_register("*", "getExternalFilesDir", "*", probe_dir);
    jni_register("java/io/File", "getAbsolutePath", "*", probe_path);
    if (!voice_load()) { fclose(f); return 1; }
    jobj *cls = &jni_class(ENGINE)->obj, *context = jni_new_object("android/content/Context", "Context");
    LOGI("voice: LoadJNI -> %d", g_engine.load(g_jni_env, cls, context));
    LOGI("voice: StartCCMini -> %d", g_engine.start(g_jni_env, cls, context, 1, NULL));
    listen(500);
    static char line[8192];
    for (int number = 1; fgets(line, sizeof line, f); number++) {
        line[strcspn(line, "\r\n")] = 0;
        if (!strncmp(line, "wait ", 5)) { listen(atoi(line + 5)); continue; }
        if (*line != '{') continue;
        LOGI("voice: <- [%d] %s", number, line);
        jobj *answer = g_engine.control(g_jni_env, cls, jni_new_string(line), number);
        LOGI("voice: [%d] = %s (%d)", number, jni_str(field(answer, "result").l), field(answer, "retVal").i);
        listen(100);
    }
    fclose(f);
    LOGI("voice: CloseCCMini -> %d", g_engine.close(g_jni_env, cls));
    return 0;
}
