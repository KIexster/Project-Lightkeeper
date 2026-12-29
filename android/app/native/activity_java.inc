// Plays the part of the Android framework: builds the activity objects, calls the engine's JNI
// registration entry points and ANativeActivity_onCreate, then drives the activity lifecycle.
#include "jni.h"
#include <stdio.h>
#include <stdlib.h>

#include "dlfcn.h"
#include <android/native_activity.h>
#include <android/native_window.h>
#include <sys/stat.h>
#include <unistd.h>

#define PKG "com.netease.g108na"
#define INTERNAL_DIR g_opt.state
static const char *in(const char *dir, const char *sub) {  // dir/sub, valid for a while
    static _Thread_local char buf[8][1100];
    static _Thread_local int k;
    char *b = buf[k++ & 7];
    snprintf(b, sizeof *buf, "%s%s%s", dir, *sub ? "/" : "", sub);
    return b;
}
static jobj *g_activity, *g_app_context, *g_asset_mgr;

// ---- Java handlers ----
static jobj *file_obj(const char *path) {
    jobj *f = jni_new_object("java/io/File", NULL);
    f->native = strdup(path);
    snprintf(f->tag, sizeof f->tag, "File(%s)", path);
    return f;
}
#define H(fn) static jval fn(jmeth *m, jobj *self, const jval *a)
#define RET_OBJ(o) do { jval r_ = { 0 }; r_.l = (o); return r_; } while (0)
#define RET_INT(v) do { jval r_ = { 0 }; r_.i = (v); return r_; } while (0)
#define RET_BOOL(v) do { jval r_ = { 0 }; r_.z = (v); return r_; } while (0)

// The announcements view has no renderer. Return a distinct handle so the native
// failure callback can find the right listener. Never open or log the requested URL.
#define WEBVIEW "com/netease/messiah/MessiahWebView"
typedef SYSV void (*web_fail_fn)(void *env, jclass_s *cls, int32_t id, jobj *url);
static web_fail_fn web_fail;

H(h_web_create) {
    static int next_id;
    int id = (__atomic_add_fetch(&next_id, 1, __ATOMIC_SEQ_CST));
    LOGI("webview: create %d", id);
    RET_INT(id);
}
H(h_web_config) {
    LOGD("webview: %s on %d", m->name, a[0].i);
    return (jval){ 0 };
}
H(h_web_load) {
    LOGI("webview: offline, reporting didFailLoading for %d", a[0].i);
    web_fail(g_jni_env, jni_class(WEBVIEW), a[0].i, a[1].l);
    return (jval){ 0 };
}

static void register_webview(struct elf_lib *game) {
    web_fail = (web_fail_fn)elf_sym(game, "Java_com_netease_messiah_MessiahWebView_didFailLoading");
    if (!web_fail) {
        LOGW("webview: didFailLoading unavailable");
        return;
    }
    jni_register(WEBVIEW, "createWebView", "(Ljava/lang/String;)I", h_web_create);
    jni_register(WEBVIEW, "setBackgroundColor", "(II)V", h_web_config);
    jni_register(WEBVIEW, "setVisible", "(IZZ)V", h_web_config);
    jni_register(WEBVIEW, "removeWebView", "(I)V", h_web_config);
    jni_register(WEBVIEW, "setJavascriptInterfaceScheme", "(ILjava/lang/String;)V", h_web_config);
    jni_register(WEBVIEW, "loadUrl", "(ILjava/lang/String;Z)V", h_web_load);
}

H(h_getFilesDir) { RET_OBJ(file_obj(in(INTERNAL_DIR, "internal"))); }
H(h_getCacheDir) { RET_OBJ(file_obj(in(INTERNAL_DIR, "cache"))); }
H(h_getDataDir) { RET_OBJ(file_obj(INTERNAL_DIR)); }
H(h_getExternalFilesDir) {
    const char *sub = jni_str(a[0].l);
    RET_OBJ(file_obj(in(g_opt.files, sub)));
}
H(h_getExternalCacheDir) { RET_OBJ(file_obj(in(INTERNAL_DIR, "cache"))); }
H(h_getObbDir) { RET_OBJ(file_obj(in(INTERNAL_DIR, "obb"))); }
H(h_getExternalStorageDirectory) { RET_OBJ(file_obj("/storage/emulated/0")); }
H(h_getDir) {
    char d[128];
    snprintf(d, sizeof d, "app_%s", jni_str(a[0].l));
    const char *p = in(INTERNAL_DIR, d);
    mkdir(p, 0700);
    RET_OBJ(file_obj(p));
}
H(h_file_path) { RET_OBJ(jni_new_string(self && self->native ? (const char *)self->native : "")); }
H(h_file_exists) {
    RET_BOOL(self && self->native && !access(self->native, F_OK));
}
H(h_file_mkdirs) { RET_BOOL(1); }
H(h_getPackageName) { RET_OBJ(jni_new_string(PKG)); }
H(h_getPackageCodePath) { RET_OBJ(jni_new_string(g_opt.apk)); }
H(h_getAssets) { RET_OBJ(g_asset_mgr); }
H(h_getApplicationContext) { RET_OBJ(g_app_context); }
H(h_getClassLoader) { RET_OBJ(jni_new_object("java/lang/ClassLoader", "ClassLoader")); }
H(h_loadClass) { RET_OBJ((jobj *)jni_class(jni_str(a[0].l))); }
H(h_getApplicationInfo) {
    jobj *ai = jni_new_object("android/content/pm/ApplicationInfo", "ApplicationInfo");
    jval v;
    v.l = jni_new_string(g_opt.apk); jni_set_field(ai, "sourceDir", "Ljava/lang/String;", v);
    v.l = jni_new_string(g_opt.apk); jni_set_field(ai, "publicSourceDir", "Ljava/lang/String;", v);
    v.l = jni_new_string(g_opt.lib_dir); jni_set_field(ai, "nativeLibraryDir", "Ljava/lang/String;", v);
    v.l = jni_new_string(INTERNAL_DIR); jni_set_field(ai, "dataDir", "Ljava/lang/String;", v);
    v.l = jni_new_string(PKG); jni_set_field(ai, "packageName", "Ljava/lang/String;", v);
    v.raw = 0; v.i = 34; jni_set_field(ai, "targetSdkVersion", "I", v);
    RET_OBJ(ai);
}
H(h_getSystemService) {
    char t[64];
    snprintf(t, sizeof t, "Service(%s)", jni_str(a[0].l));
    RET_OBJ(jni_new_object("java/lang/Object", t));
}
H(h_getResources) { RET_OBJ(jni_new_object("android/content/res/Resources", "Resources")); }
H(h_getWindow) { RET_OBJ(jni_new_object("android/view/Window", "Window")); }
H(h_getDecorView) { RET_OBJ(jni_new_object("android/view/View", "DecorView")); }
H(h_ret_true) { RET_BOOL(1); }
H(h_ret_zero) { RET_INT(0); }
H(h_toString) { RET_OBJ(jni_new_string(self ? self->tag : "null")); }
H(h_ret_false) { RET_BOOL(0); }
H(h_empty_string) { RET_OBJ(jni_new_string("")); }
// Files that were downloaded in an emulator are PC-quality ones
static bool emulator_files(void) {
    char p[600], q[16] = "";
    snprintf(p, sizeof p, "%s/LocalData/Patch/patch_quality", g_opt.files);
    FILE *f = fopen(p, "r");
    if (f) { if (!fgets(q, sizeof q, f)) q[0] = 0; fclose(f); }
    return strstr(q, "emulator") != NULL;
}
// A phone is no emulator, and nothing has to be said. Only if the launcher has stopped because it took the phone for one (Files.java looks at
// its log and leaves the note), it is told the one name with which it goes on.
static bool taken_for_emulator(void) {
    char p[600];
    snprintf(p, sizeof p, "%s/taken_for_emulator", g_opt.state);
    return getenv("LIGHTKEEPER_MAC") || !access(p, F_OK);
}
H(h_build_id) { RET_OBJ(jni_new_string(emulator_files() && taken_for_emulator() ? "W528JS" : "")); }
H(h_void) { jval r = { 0 }; return r; }
// Messiah's Java helpers are singletons: X.getInstance() returns one object per class.
jobj *android_singleton(const char *cls) {
    jclass_s *c = jni_class(cls);
    if (!c->obj.native) {
        const char *short_name = strrchr(c->name, '/');
        c->obj.native = jni_new_object(c->name, short_name ? short_name + 1 : c->name);
    }
    return (jobj *)c->obj.native;
}
H(h_getInstance) { RET_OBJ(android_singleton(m->cls->name)); }
// Free space where the game writes, in KB (the launcher divides by 1024*1024 for GB).
H(h_getAvailableSize) {
    long long kb = free_space(g_opt.files) >> 10;
    RET_INT(kb > 0x7fffffff ? 0x7fffffff : (int)kb);
}
H(h_getFrameRate) { return (jval){ .f = g_opt.hz > 1 ? g_opt.hz : 60 }; }  // the game divides by it
H(h_getTotalMemory) { RET_INT(g_opt.memory_mb); }
// Dump.getDeviceInfo: "key=value" pairs separated by commas; the launcher (LaunchRule.getMemory) looks for total_mem, in GB.
H(h_dump_device_info) {
    char s[48];
    snprintf(s, sizeof s, "total_mem=%.1fGB", g_opt.memory_mb / 1024.0);
    RET_OBJ(jni_new_string(s));
}
H(h_lock_cursor) { return (jval){ 0 }; }
H(h_getNetworkType) { RET_INT(1); }  // ConnectivityManager.TYPE_WIFI
H(h_getCountryCode) { RET_OBJ(jni_new_string("US")); }
H(h_getLanguage) { RET_OBJ(jni_new_string("en")); }
H(h_getAppFileDirectory) { RET_OBJ(jni_new_string(g_opt.files)); }
H(h_getDensityDpi) { RET_INT(420); }
H(h_getOsVersion) { RET_OBJ(jni_new_string(g_opt.release)); }
// Platform.getDeviceInfo: "brand#model#Android version". The scripts look for the model in lists of known devices.
H(h_platform_device_info) {
    char t[160];
    snprintf(t, sizeof t, "%s#%s#%s", g_opt.brand, g_opt.model, g_opt.release);
    RET_OBJ(jni_new_string(t));
}
atomic_int g_battery = 100, g_charging = 1;  // Game.java tells
H(h_getBatteryLevel) { return (jval){ .f = (float)g_battery }; }
H(h_isBatteryCharging) { RET_BOOL(g_charging != 0); }
H(h_getDeviceInfo_key) {
    const char *k = jni_str(a[0].l);
    const char *v = "";
    if (g_log_level >= LOG_DEBUG) LOGD("getDeviceInfo(%s)", k);
    if (!strcasecmp(k, "model")) v = g_opt.model;
    else if (!strcasecmp(k, "brand") || !strcasecmp(k, "manufacturer")) v = g_opt.brand;
    else if (!strcasecmp(k, "os") || !strcasecmp(k, "osversion")) v = g_opt.release;
    RET_OBJ(jni_new_string(v));
}

static void set_static_str(const char *cls, const char *name, const char *val) {
    jval v = { 0 };
    v.l = jni_new_string(val);
    jni_set_field((jobj *)jni_class(cls), name, "Ljava/lang/String;", v);
}
static void set_static_int(const char *cls, const char *name, int val) {
    jval v = { 0 };
    v.i = val;
    jni_set_field((jobj *)jni_class(cls), name, "I", v);
}

static void register_handlers(void) {
    jni_register("*", "getFilesDir", "*", h_getFilesDir);
    jni_register("*", "getCacheDir", "*", h_getCacheDir);
    jni_register("*", "getDataDir", "*", h_getDataDir);
    jni_register("*", "getNoBackupFilesDir", "*", h_getFilesDir);
    jni_register("*", "getExternalFilesDir", "*", h_getExternalFilesDir);
    jni_register("*", "getExternalCacheDir", "*", h_getExternalCacheDir);
    jni_register("*", "getObbDir", "*", h_getObbDir);
    jni_register("*", "getExternalStorageDirectory", "*", h_getExternalStorageDirectory);
    jni_register("*", "getDir", "*", h_getDir);
    jni_register("java/io/File", "getAbsolutePath", "*", h_file_path);
    jni_register("java/io/File", "getPath", "*", h_file_path);
    jni_register("java/io/File", "getCanonicalPath", "*", h_file_path);
    jni_register("java/io/File", "toString", "*", h_file_path);
    jni_register("java/io/File", "exists", "*", h_file_exists);
    jni_register("java/io/File", "mkdirs", "*", h_file_mkdirs);
    jni_register("*", "getPackageName", "*", h_getPackageName);
    jni_register("*", "getPackageCodePath", "*", h_getPackageCodePath);
    jni_register("*", "getPackageResourcePath", "*", h_getPackageCodePath);
    jni_register("*", "getAssets", "*", h_getAssets);
    jni_register("*", "getApplicationContext", "*", h_getApplicationContext);
    jni_register("*", "getApplication", "*", h_getApplicationContext);
    jni_register("*", "getClassLoader", "*", h_getClassLoader);
    jni_register("*", "loadClass", "*", h_loadClass);
    jni_register("*", "getApplicationInfo", "*", h_getApplicationInfo);
    jni_register("*", "getSystemService", "*", h_getSystemService);
    jni_register("*", "getResources", "*", h_getResources);
    jni_register("*", "getWindow", "*", h_getWindow);
    jni_register("*", "getDecorView", "*", h_getDecorView);
    jni_register("*", "toString", "*", h_toString);
    jni_register("*", "getInstance", "*", h_getInstance);
    jni_register("com/netease/game/MessiahNativeActivity", "getAppFileDirectory", "*", h_getAppFileDirectory);
    jni_register("com/netease/game/MessiahNativeActivity", "getDensityDpi", "*", h_getDensityDpi);
    jni_register("com/netease/game/MessiahNativeActivity", "getDeviceInfo", "(Ljava/lang/String;)Ljava/lang/String;", h_getDeviceInfo_key);
    jni_register("com/netease/game/MessiahNativeActivity", "obbMpkExists", "*", h_ret_false);
    jni_register("com/netease/game/MessiahNativeActivity", "isGameInMultiWindowMode", "*", h_ret_false);
    jni_register("com/netease/game/MessiahNativeActivity", "unzipAssets", "*", h_void);
    jni_register("com/netease/game/MessiahNativeActivity", "GetBuildId", "*", h_build_id);
    jni_register("com/netease/messiah/Platform", "lockCursor", "*", h_lock_cursor);
    jni_register("com/netease/messiah/Dump", "getDeviceInfo", "()Ljava/lang/String;", h_dump_device_info);
    jni_register("com/netease/messiah/Dump", "setEntityParam", "*", h_void);  // labels for crash reports
    jni_register("com/netease/messiah/Dump", "extendFunc", "*", h_void);      // switches ANR reports on
    jni_register("com/netease/messiah/Push", "bindAccount", "*", h_void);
    jni_register("com/netease/game/MessiahNativeActivity", "GetEmulatorHostInfo", "*", h_empty_string);
    jni_register("com/netease/game/MessiahNativeActivity", "setHasGameController", "*", h_void);
    jni_register("com/netease/messiah/Platform", "getIpInfo", "*", h_empty_string);
    // The launcher only looks for test switches in it: never hand over the user's real clipboard.
    jni_register("com/netease/messiah/Platform", "getClipboardText", "*", h_empty_string);
    jni_register("com/netease/messiah/Platform", "getOsVersion", "*", h_getOsVersion);
    jni_register("com/netease/messiah/SystemInterface", "getOsVersion", "*", h_getOsVersion);
    // The engine keeps the answer, but asks again every time as long as it is empty.
    jni_register("com/netease/messiah/Platform", "getDeviceInfo", "()Ljava/lang/String;", h_platform_device_info);
    jni_register("com/netease/messiah/Platform", "getDisplayCutout", "*", h_empty_string);  // no notch
    jni_register("com/netease/messiah/Platform", "getBatteryLevel", "()F", h_getBatteryLevel);
    jni_register("com/netease/messiah/Platform", "isBatteryCharging", "()Z", h_isBatteryCharging);
    jni_register("com/netease/messiah/Platform", "isLowPowerMode", "()Z", h_ret_false);
    jni_register("com/netease/messiah/Platform", "isSystemSilent", "*", h_ret_false);
    jni_register("com/netease/game/MessiahNativeActivity", "getAvailableSize", "*", h_getAvailableSize);
    jni_register("com/netease/messiah/Platform", "getNetworkType", "*", h_getNetworkType);
    jni_register("com/netease/game/MessiahNativeActivity", "getFrameRate", "*", h_getFrameRate);
    jni_register("com/netease/game/MessiahNativeActivity", "getTotalMemory", "*", h_getTotalMemory);
    jni_register("com/netease/messiah/Platform", "getCountryCode", "*", h_getCountryCode);
    jni_register("com/netease/messiah/SystemInterface", "getLanguage", "*", h_getLanguage);
    // What the game asks of android.os.Build
#if defined(__aarch64__)
#define ABI "arm64-v8a"
#else
#define ABI "x86_64"
#endif
    set_static_str("android/os/Build", "MODEL", g_opt.model);
    set_static_str("android/os/Build", "MANUFACTURER", g_opt.maker);
    set_static_str("android/os/Build", "BRAND", g_opt.brand);
    set_static_str("android/os/Build", "DEVICE", g_opt.device);
    set_static_str("android/os/Build", "PRODUCT", g_opt.product);
    set_static_str("android/os/Build", "HARDWARE", g_opt.hardware);
    set_static_str("android/os/Build", "BOARD", g_opt.board);
    set_static_str("android/os/Build", "CPU_ABI", ABI);
    set_static_str("android/os/Build", "FINGERPRINT", g_opt.print);
    set_static_int("android/os/Build$VERSION", "SDK_INT", g_opt.sdk);
    set_static_str("android/os/Build$VERSION", "RELEASE", g_opt.release);
    set_static_str("android/os/Build$VERSION", "INCREMENTAL", g_opt.build);
}

