// Starts the game inside our own activity. The phone gives this library a real ANativeActivity; the game gets one that looks the same but has
// the stand-in for Java (jni.c), and every event of the phone is passed on. The window, the touches and the sound are the real ones.
#include <jni.h>
#include <signal.h>
#include <sys/uio.h>
#include <ucontext.h>
#include "activity_java.inc"

#define PUBLIC __attribute__((visibility("default")))

void *elf_sym(struct elf_lib *l, const char *name) { return dlsym(l, name); }

// ---- the phone's side: Game.java ----
static JavaVM *g_vm;      // the real one
static jobject g_game;    // Game.java's activity
static jmethodID g_text_field, g_tell;
static void on_java(void (*fn)(JNIEnv *env, void *arg), void *arg) {
    JNIEnv *env = NULL;
    if (!g_vm || !g_game) return;
    bool mine = (*g_vm)->GetEnv(g_vm, (void **)&env, JNI_VERSION_1_6) != JNI_OK;
    if (mine && (*g_vm)->AttachCurrentThread(g_vm, &env, NULL) != JNI_OK) return;
    fn(env, arg);
    if ((*env)->ExceptionCheck(env)) (*env)->ExceptionClear(env);
    if (mine) (*g_vm)->DetachCurrentThread(g_vm);
}
struct field { bool open; const char *text; int limit; };
static void do_field(JNIEnv *env, void *p) {
    struct field *f = p;
    jstring s = (*env)->NewStringUTF(env, f->text);
    if (g_text_field) (*env)->CallVoidMethod(env, g_game, g_text_field, f->open, s, f->limit);
    (*env)->DeleteLocalRef(env, s);
}
void ui_text_field(bool open, const char *text, int limit) { on_java(do_field, &(struct field){ open, text, limit }); }
static void do_tell(JNIEnv *env, void *p) {
    jstring s = (*env)->NewStringUTF(env, p);
    if (g_tell) (*env)->CallVoidMethod(env, g_game, g_tell, s);
    (*env)->DeleteLocalRef(env, s);
}
static void tell(const char *text) {  // something the player has to know
    LOGE("%s", text);
    on_java(do_tell, (void *)text);
}

// ---- what the game prints, and crashes ----
static void *printed(void *arg) {
    int fd = (int)(intptr_t)arg;
    char b[2048];
    size_t n = 0;
    for (;;) {
        ssize_t r = read(fd, b + n, sizeof b - 1 - n);
        if (r <= 0) return NULL;
        n += (size_t)r;
        b[n] = 0;
        char *at = b, *nl;
        while ((nl = strchr(at, '\n')) || (n == sizeof b - 1 && at == b && *at)) {
            if (nl) *nl = 0;
            if (*at) log_msg(LOG_INFO, "game", "%s", at);
            at = nl ? nl + 1 : b + n;
        }
        n = strlen(at);
        memmove(b, at, n);
    }
}
static void listen_to_prints(void) {
    int p[2];
    if (pipe(p)) return;
    setvbuf(stdout, NULL, _IOLBF, 0);
    dup2(p[1], 1);
    dup2(p[1], 2);
    run_thread(printed, (void *)(intptr_t)p[0]);
}
static bool peek(uintptr_t at, void *out, size_t n) {
    struct iovec l = { out, n }, r = { (void *)at, n };
    return process_vm_readv(getpid(), &l, 1, &r, 1, 0) == (ssize_t)n;
}
static void where(const char *what, uintptr_t pc) {
    Dl_info d = { 0 };
    if (dladdr((void *)pc, &d) && d.dli_fname) {
        const char *s = strrchr(d.dli_fname, '/');
        LOGE("  %s %#lx %s+%#lx %s", what, (unsigned long)pc, s ? s + 1 : d.dli_fname, (unsigned long)(pc - (uintptr_t)d.dli_fbase), d.dli_sname ? d.dli_sname : "");
    } else LOGE("  %s %#lx", what, (unsigned long)pc);
}
static struct sigaction g_before[32];
static void crashed(int sig, siginfo_t *i, void *u) {
    static atomic_int once;
    if (!atomic_exchange(&once, 1)) {
        ucontext_t *c = u;
        LOGE("CRASH: signal %d, code %d, address %p, thread %d", sig, i->si_code, i->si_addr, gettid());
#if defined(__aarch64__)
        uintptr_t pc = c->uc_mcontext.pc, fp = c->uc_mcontext.regs[29];
        where("at", pc);
        where("from", c->uc_mcontext.regs[30]);
        for (int k = 0; k < 28; k += 4) LOGE("  x%d %#llx %#llx %#llx %#llx", k, c->uc_mcontext.regs[k], c->uc_mcontext.regs[k + 1], c->uc_mcontext.regs[k + 2], c->uc_mcontext.regs[k + 3]);
#else
        uintptr_t pc = (uintptr_t)c->uc_mcontext.gregs[REG_RIP], fp = (uintptr_t)c->uc_mcontext.gregs[REG_RBP];
        where("at", pc);
#endif
        for (int k = 0; k < 40 && fp; k++) {
            uintptr_t f[2];
            if (!peek(fp, f, sizeof f) || f[0] <= fp) break;
            where("called from", f[1]);
            fp = f[0];
        }
    }
    sigaction(sig, &g_before[sig], NULL);
    if (sig == SIGABRT) raise(sig);
}
static void watch_crashes(void) {
    static char stack[65536];
    sigaltstack(&(stack_t){ .ss_sp = stack, .ss_size = sizeof stack }, NULL);
    struct sigaction a = { .sa_sigaction = crashed, .sa_flags = SA_SIGINFO | SA_ONSTACK };
    static const int sigs[] = { SIGSEGV, SIGBUS, SIGILL, SIGABRT, SIGFPE, SIGTRAP };
    for (size_t i = 0; i < sizeof sigs / sizeof *sigs; i++) sigaction(sigs[i], &a, &g_before[sigs[i]]);
}

// ---- events of the phone, passed on ----
static ANativeActivityCallbacks g_cb;
static ANativeActivity g_act;
static struct elf_lib *g_lib;
static bool g_started;
void sdk_started(struct elf_lib *game);
#define PASS(name, params, ...) static void pass_##name params { LOGI("phone: " #name); if (g_cb.name) g_cb.name(&g_act, ##__VA_ARGS__); }
PASS(onStart, (ANativeActivity *a)) PASS(onResume, (ANativeActivity *a)) PASS(onPause, (ANativeActivity *a)) PASS(onStop, (ANativeActivity *a))
PASS(onLowMemory, (ANativeActivity *a)) PASS(onConfigurationChanged, (ANativeActivity *a))
PASS(onWindowFocusChanged, (ANativeActivity *a, int f), f)
PASS(onNativeWindowResized, (ANativeActivity *a, ANativeWindow *w), w) PASS(onNativeWindowRedrawNeeded, (ANativeActivity *a, ANativeWindow *w), w)
PASS(onNativeWindowDestroyed, (ANativeActivity *a, ANativeWindow *w), w)
PASS(onInputQueueDestroyed, (ANativeActivity *a, AInputQueue *q), q)
static void pass_onNativeWindowCreated(ANativeActivity *a, ANativeWindow *w) {
    LOGI("phone: onNativeWindowCreated, %d x %d", ANativeWindow_getWidth(w), ANativeWindow_getHeight(w));
    if (g_cb.onNativeWindowCreated) g_cb.onNativeWindowCreated(&g_act, w);
}
static void pass_onInputQueueCreated(ANativeActivity *a, AInputQueue *q) {
    LOGI("phone: onInputQueueCreated");
    if (g_cb.onInputQueueCreated) g_cb.onInputQueueCreated(&g_act, q);
    if (!g_started) { g_started = true; sdk_started(g_lib); }
}
static void pass_onDestroy(ANativeActivity *a) {
    LOGI("phone: onDestroy");
    jni_report();
    _exit(0);  // the engine is not made to be started twice in one process
}

static void reg(const char *sym, void *arg) {
    void (*fn)(void *, void *) = (void (*)(void *, void *))elf_sym(g_lib, sym);
    if (fn) fn(g_jni_env, arg);
    else LOGW("%s is not there", sym);
}
static bool start_game(ANativeActivity *real) {
    char p[1100];
    int64_t t = now_ms();
    snprintf(p, sizeof p, "%s/libNgSocialNet.so", g_opt.lib_dir);
    void *net = dlopen(p, RTLD_NOW | RTLD_GLOBAL);
    if (!net) { snprintf(p, sizeof p, "libNgSocialNet.so could not be loaded: %s", dlerror()); tell(p); return false; }
    snprintf(p, sizeof p, "%s/libGame.so", g_opt.lib_dir);
    g_lib = dlopen(p, RTLD_NOW);
    if (!g_lib) { snprintf(p, sizeof p, "libGame.so could not be loaded: %s", dlerror()); tell(p); return false; }
    LOGI("libGame.so is loaded (%lld ms)", (long long)(now_ms() - t));

    void gate_key_install(void), cclive_register(struct elf_lib *), sdk_register(void), text_input_register(struct elf_lib *);
    gate_key_install();
    jni_init();
    cclive_register(g_lib);
    sdk_register();
    register_webview(g_lib);
    register_handlers();
    text_input_register(g_lib);
    g_activity = jni_new_object("com/netease/game/MessiahNativeActivity", "MessiahNativeActivity");
    g_app_context = jni_new_object("android/app/Application", "Application");
    g_asset_mgr = jni_new_object("android/content/res/AssetManager", "AssetManager");
    reg("Java_com_netease_game_MessiahNativeActivity_NativeRegisterClass", jni_class("com/netease/game/MessiahNativeActivity"));
    reg("Java_com_netease_game_MessiahNativeActivity_NativeRegisterActivity", g_activity);
    static const char *const messiah[] = { "Platform", "Channel", "Font", "Dump", "SystemInterface", "MessiahEditText", "MessiahWebView", "Photo",
                                           "Photographer", "Push", "Record", "Social", "CCChat", "CCLive", "MessiahSpeechRecognizer" };
    for (size_t i = 0; i < sizeof messiah / sizeof *messiah; i++) {
        char sym[160], cls[96];
        snprintf(sym, sizeof sym, "Java_com_netease_messiah_%s_NativeRegisterClass", messiah[i]);
        snprintf(cls, sizeof cls, "com/netease/messiah/%s", messiah[i]);
        reg(sym, jni_class(cls));
    }
    void (*create)(ANativeActivity *, void *, size_t) = (void (*)(ANativeActivity *, void *, size_t))elf_sym(g_lib, "ANativeActivity_onCreate");
    if (!create) { tell("ANativeActivity_onCreate is not in this libGame.so"); return false; }
    static char internal[600], obb[600];
    snprintf(internal, sizeof internal, "%s/internal", g_opt.state);
    snprintf(obb, sizeof obb, "%s/obb", g_opt.state);
    mkdir(internal, 0700);
    mkdir(obb, 0700);
    g_act = *real;
    g_act.callbacks = &g_cb;
    g_act.vm = g_java_vm;
    g_act.env = g_jni_env;
    g_act.clazz = (jobject)g_activity;
    g_act.internalDataPath = internal;
    g_act.externalDataPath = g_opt.files;
    g_act.obbPath = obb;
    g_act.assetManager = (void *)1;  // assets.c
    extern void *g_real_assets;
    g_real_assets = real->assetManager;
    g_act.instance = NULL;
    create(&g_act, NULL, 0);
    LOGI("the game's onCreate has returned (%lld ms)", (long long)(now_ms() - t));
    return true;
}
PUBLIC void ANativeActivity_onCreate(ANativeActivity *a, void *saved, size_t size) {
    JNIEnv *env = a->env;
    if (env) {
        g_vm = a->vm;
        g_game = (*env)->NewGlobalRef(env, a->clazz);
        jclass c = (*env)->GetObjectClass(env, g_game);
        g_text_field = (*env)->GetMethodID(env, c, "textField", "(ZLjava/lang/String;I)V");
        g_tell = (*env)->GetMethodID(env, c, "tell", "(Ljava/lang/String;)V");
        if ((*env)->ExceptionCheck(env)) (*env)->ExceptionClear(env);
    }
    if (!start_game(a)) return;
    *a->callbacks = (ANativeActivityCallbacks){ .onStart = pass_onStart, .onResume = pass_onResume, .onPause = pass_onPause, .onStop = pass_onStop,
        .onDestroy = pass_onDestroy, .onWindowFocusChanged = pass_onWindowFocusChanged, .onNativeWindowCreated = pass_onNativeWindowCreated,
        .onNativeWindowResized = pass_onNativeWindowResized, .onNativeWindowRedrawNeeded = pass_onNativeWindowRedrawNeeded,
        .onNativeWindowDestroyed = pass_onNativeWindowDestroyed, .onInputQueueCreated = pass_onInputQueueCreated,
        .onInputQueueDestroyed = pass_onInputQueueDestroyed, .onConfigurationChanged = pass_onConfigurationChanged, .onLowMemory = pass_onLowMemory };
}

// ---- before the start ----
PUBLIC void lightkeeper_setup(const options_t *o, int port, int level) {
    char p[600];
    g_opt = *o;
    g_net_server_port = port;
    g_log_level = level;
    snprintf(p, sizeof p, "%s/game.log", g_opt.state);
    log_init(p);
#ifdef __aarch64__
    mallopt(-204, 0);  // M_BIONIC_SET_HEAP_TAGGING_LEVEL, none: the game keeps things in the top byte of pointers, and its own app turns the tags off, too
#endif
    watch_crashes();
    listen_to_prints();
    snprintf(p, sizeof p, "%s/server_pki/ca.crt", g_opt.state);  // the server's own certificate authority; the game's OpenSSL looks here
    setenv("SSL_CERT_FILE", p, 1);
    static const char *const proxies[] = { "http_proxy", "https_proxy", "all_proxy", "ftp_proxy", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "FTP_PROXY" };
    for (size_t i = 0; i < sizeof proxies / sizeof *proxies; i++) unsetenv(proxies[i]);  // the game's Python would go by way of them
    snprintf(p, sizeof p, "%s/cache", g_opt.state);
    mkdir(p, 0700);
    setenv("TMPDIR", p, 1);
    snprintf(p, sizeof p, "%s/LocalData/vulkan-initialize-failed-fallback.tag", g_opt.files);  // a run that ended while Vulkan started
    remove(p);
    LOGI("Lightkeeper for Android: %s %s, Android %s (%d), %d MB, %d x %d at %.0f Hz, server on port %d", g_opt.brand, g_opt.model, g_opt.release, g_opt.sdk,
         g_opt.memory_mb, g_opt.width, g_opt.height, g_opt.hz, port);
}
static void take(JNIEnv *env, jobjectArray a, int i, char *out, size_t n) {
    jstring s = (*env)->GetObjectArrayElement(env, a, i);
    const char *u = s ? (*env)->GetStringUTFChars(env, s, NULL) : NULL;
    snprintf(out, n, "%s", u ? u : "");
    if (u) (*env)->ReleaseStringUTFChars(env, s, u);
}
// Boot.setup(String[] {files, apk, libs, state, model, brand, release, manufacturer, device, product, hardware, board, fingerprint, incremental}, int[] {width, height, sdk, memory, port, log level}, float hz)
PUBLIC void Java_lightkeeper_android_Boot_setup(JNIEnv *env, jclass c, jobjectArray texts, jintArray numbers, jfloat hz) {
    options_t o = { 0 };
    jint n[6];
    take(env, texts, 0, o.files, sizeof o.files);
    take(env, texts, 1, o.apk, sizeof o.apk);
    take(env, texts, 2, o.lib_dir, sizeof o.lib_dir);
    take(env, texts, 3, o.state, sizeof o.state);
    take(env, texts, 4, o.model, sizeof o.model);
    take(env, texts, 5, o.brand, sizeof o.brand);
    take(env, texts, 6, o.release, sizeof o.release);
    take(env, texts, 7, o.maker, sizeof o.maker);
    take(env, texts, 8, o.device, sizeof o.device);
    take(env, texts, 9, o.product, sizeof o.product);
    take(env, texts, 10, o.hardware, sizeof o.hardware);
    take(env, texts, 11, o.board, sizeof o.board);
    take(env, texts, 12, o.print, sizeof o.print);
    take(env, texts, 13, o.build, sizeof o.build);
    (*env)->GetIntArrayRegion(env, numbers, 0, 6, n);
    o.width = n[0], o.height = n[1], o.sdk = n[2], o.memory_mb = n[3], o.hz = hz;
    lightkeeper_setup(&o, n[4], n[5]);
}
void text_input_set(const char *text, bool finish);
PUBLIC void Java_lightkeeper_android_Boot_text(JNIEnv *env, jclass c, jstring s, jboolean done) {
    const char *u = (*env)->GetStringUTFChars(env, s, NULL);
    text_input_set(u, done);
    (*env)->ReleaseStringUTFChars(env, s, u);
}
extern atomic_int g_battery, g_charging;
PUBLIC void Java_lightkeeper_android_Boot_battery(JNIEnv *env, jclass c, jint percent, jboolean charging) { g_battery = percent; g_charging = charging; }
extern atomic_uint g_frames;  // vk_bc.c
PUBLIC jint Java_lightkeeper_android_Boot_frames(JNIEnv *env, jclass c) { return (jint)g_frames; }
