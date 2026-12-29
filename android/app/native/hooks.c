// dlsym for the game: it looks its Vulkan functions up by name, and those that vk_bc.c watches come from there.
#include <dlfcn.h>
#include "common.h"
void *vk_bc_hook(const char *name, void *fn);

static void *(*real_dlsym)(void *, const char *);
__attribute__((visibility("default"))) void *dlsym(void *handle, const char *name) {
    if (!real_dlsym) real_dlsym = (void *(*)(void *, const char *))dlvsym(dlopen("libdl.so", RTLD_NOW), "dlsym", "LIBC");
    if (!real_dlsym) { LOGE("the phone's own dlsym was not found"); return NULL; }
    void *f = real_dlsym(handle, name);
    return f && name && name[0] == 'v' && name[1] == 'k' ? vk_bc_hook(name, f) : f;
}
