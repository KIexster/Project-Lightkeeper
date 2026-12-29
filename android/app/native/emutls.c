// Thread-local variables without the linker's help (-femulated-tls): what clang calls for each access
#include "common.h"
typedef struct { size_t size, align; union { uintptr_t index; void *address; } object; void *value; } control;
static pthread_key_t g_key;
static pthread_once_t g_once = PTHREAD_ONCE_INIT;
static pthread_mutex_t g_lock = PTHREAD_MUTEX_INITIALIZER;
static uintptr_t g_count;
#define MOST 64
static void drop(void *p) {
    for (int i = 0; i < MOST; i++) free(((void **)p)[i]);
    free(p);
}
static void make_key(void) { pthread_key_create(&g_key, drop); }
__attribute__((visibility("hidden"))) void *__emutls_get_address(control *c) {
    pthread_once(&g_once, make_key);
    uintptr_t i = __atomic_load_n(&c->object.index, __ATOMIC_ACQUIRE);
    if (!i) {
        pthread_mutex_lock(&g_lock);
        i = c->object.index;
        if (!i) { i = ++g_count; if (i > MOST) abort(); __atomic_store_n(&c->object.index, i, __ATOMIC_RELEASE); }
        pthread_mutex_unlock(&g_lock);
    }
    void **mine = pthread_getspecific(g_key);
    if (!mine) { mine = calloc(MOST, sizeof *mine); pthread_setspecific(g_key, mine); }
    if (!mine[i - 1]) {
        void *p = NULL;
        if (posix_memalign(&p, c->align < 16 ? 16 : c->align, c->size)) abort();
        if (c->value) memcpy(p, c->value, c->size); else memset(p, 0, c->size);
        mine[i - 1] = p;
    }
    return mine[i - 1];
}
