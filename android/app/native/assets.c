// The files that the game opens in its APK (Engine.mpk, Resources.mpk and what belongs to them). The app has unpacked them from the player's
// own base.apk into lib_dir/../assets, so these take the place of libandroid's for libGame.so.
#include "common.h"
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

#define PUBLIC __attribute__((visibility("default")))
typedef struct { int fd; int64_t size; } asset;

PUBLIC void *AAssetManager_fromJava(void *env, void *mgr) { return (void *)1; }
PUBLIC void *AAssetManager_open(void *mgr, const char *name, int mode) {
    char p[1200];
    snprintf(p, sizeof p, "%s/assets/%s", g_opt.state, name);
    int fd = open(p, O_RDONLY | O_CLOEXEC);
    struct stat s;
    if (fd < 0 || fstat(fd, &s)) { LOGI("asset: %s is not there", name); return NULL; }
    LOGI("asset: %s, %lld bytes", name, (long long)s.st_size);
    asset *a = malloc(sizeof *a);
    *a = (asset){ fd, s.st_size };
    return a;
}
PUBLIC void AAsset_close(asset *a) { if (a) { close(a->fd); free(a); } }
PUBLIC int AAsset_openFileDescriptor64(asset *a, off64_t *start, off64_t *len) {
    *start = 0;
    *len = a->size;
    return dup(a->fd);
}
PUBLIC int AAsset_read(asset *a, void *b, size_t n) { return (int)read(a->fd, b, n); }

// The other things that take what the game got from us (g_act, activity.c) to the phone's own library
void *g_real_assets;
static void *android_sym(const char *name) { return dlsym(dlopen("libandroid.so", RTLD_NOW), name); }
PUBLIC void AConfiguration_fromAssetManager(void *config, void *mgr) {  // the language and the like
    void (*real)(void *, void *) = (void (*)(void *, void *))android_sym("AConfiguration_fromAssetManager");
    if (real && g_real_assets) real(config, g_real_assets);
}
PUBLIC void *ANativeWindow_fromSurface(void *env, void *surface) {  // for films and web pages, which are left out: no surface of ours is a real one
    LOGW("a window for surface %p was asked for", surface);
    return NULL;
}
