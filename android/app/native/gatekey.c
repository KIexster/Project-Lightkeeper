// The key with which the game encrypts its session key for the game server, as in loader/src/gate_key.c: with our own server, the game has
// to use the key of that server. The entry of set_login_key in the method table of asiocore is replaced by a function that hands the
// native encrypter the key of the emulator. No code of the game is changed, and its own key is neither used nor kept.
#include "common.h"
#include <link.h>
#include <sys/mman.h>
#include <unistd.h>

typedef void *(*getter_fn)(void);
typedef void (*setter_fn)(void *enc, const void *key, int ispub);
static getter_fn g_get_encrypter;
static setter_fn g_set_key;
static void *(*g_original)(void *, void *);
static struct { size_t cap, size; char *data; } g_key;  // libc++ std::string, long form (little endian: bit 0 of the capacity)

typedef struct { uintptr_t base; uintptr_t lo[16], hi[16]; int prot[16], n; } image;
static int find_image(struct dl_phdr_info *i, size_t size, void *arg) {
    image *m = arg;
    if (!i->dlpi_name || !strstr(i->dlpi_name, "libGame.so")) return 0;
    m->base = i->dlpi_addr;
    for (int k = 0; k < i->dlpi_phnum && m->n < 16; k++) {
        const ElfW(Phdr) *p = &i->dlpi_phdr[k];
        if (p->p_type != PT_LOAD) continue;
        m->lo[m->n] = i->dlpi_addr + p->p_vaddr;
        m->hi[m->n] = m->lo[m->n] + p->p_memsz;
        m->prot[m->n++] = p->p_flags;
    }
    return 1;
}
static bool is_code(const image *m, uintptr_t a) {
    for (int i = 0; i < m->n; i++) if (a >= m->lo[i] && a < m->hi[i]) return m->prot[i] & PF_X;
    return false;
}

static void *my_set_login_key(void *self, void *args) {
    if (!g_key.data) {
        char *body;
        size_t len;
        int st = net_local_http_get("http://drloader.local/gate-login-key", &body, &len);
        if (st != 200 || len < 64 || !strstr(body, "BEGIN PUBLIC KEY")) {
            LOGE("gate key: the local server gave no key (HTTP %d)", st);
            free(body);
        } else {
            g_key.data = body;
            g_key.size = len;
            g_key.cap = ((len + 16) & ~(size_t)15) | 1;
            LOGI("gate key: the game uses the key of the local server");
        }
    }
    void *none = g_original(self, args);  // it returns None, and checks what it was given; ours comes after it
    if (g_key.data) g_set_key(g_get_encrypter(), &g_key, 1);
    return none;
}

void gate_key_install(void) {
    static const char name[] = "set_login_key";
    image m = { 0 };
    dl_iterate_phdr(find_image, &m);
    // the method table entry {name, function, flags, doc}: its name is this text
    uintptr_t *def = NULL;
    for (int i = 0; i < m.n && !def; i++) {
        if (m.prot[i] & PF_X) continue;
        for (uintptr_t *q = (uintptr_t *)((m.lo[i] + 7) & ~(uintptr_t)7); (uintptr_t)(q + 4) <= m.hi[i]; q++) {
            uintptr_t s = q[0];
            if (s < m.lo[0] || !is_code(&m, q[1]) || q[2] > 0xff) continue;
            bool in = false;
            for (int k = 0; k < m.n; k++) in |= s >= m.lo[k] && s <= m.hi[k] - sizeof name;
            if (in && !memcmp((void *)s, name, sizeof name)) { def = q; break; }
        }
    }
    if (!def) { LOGW("gate key: set_login_key was not found; the game keeps its own key"); return; }
    // What it calls, in this order: PyArg_UnpackTuple, PyUnicode_AsUTF8AndSize, the string's constructor, the getter of the encrypter,
    // PyObject_IsTrue, set_key
    uintptr_t calls[8];
    int nc = 0;
#if defined(__aarch64__)
    const uint32_t *f = (const uint32_t *)def[1];
    for (int i = 0; i < 80 && nc < 8; i++) {
        if ((f[i] & 0xFC000000) != 0x94000000) { if (f[i] == 0xD65F03C0) break; continue; }
        int64_t d = (int64_t)((uint64_t)(f[i] & 0x3FFFFFF) << 38) >> 36;
        calls[nc++] = (uintptr_t)&f[i] + (uintptr_t)d;
    }
#else
    const uint8_t *f = (const uint8_t *)def[1];
    for (int i = 0; i < 0x98 && nc < 8; i++) {
        int32_t d;
        memcpy(&d, f + i + 1, 4);
        uintptr_t t = (uintptr_t)(f + i + 5) + (uintptr_t)(intptr_t)d;
        if (f[i] == 0xe8 && is_code(&m, t)) { calls[nc++] = t; i += 4; }
    }
#endif
    for (int i = 0; i < nc; i++) LOGD("gate key: call %d goes to +%#lx", i, (unsigned long)(calls[i] - m.base));
    if (g_log_level >= LOG_DEBUG) for (int i = 0; i < 72; i += 8) {
        const uint32_t *w = (const uint32_t *)def[1] + i;
        LOGD("gate key: code %08x %08x %08x %08x %08x %08x %08x %08x", w[0], w[1], w[2], w[3], w[4], w[5], w[6], w[7]);
    }
    if (nc < 6) { LOGW("gate key: set_login_key looks different (%d calls); the game keeps its own key", nc); return; }
    g_get_encrypter = (getter_fn)calls[3];
    g_set_key = (setter_fn)calls[5];
    g_original = (void *(*)(void *, void *))def[1];
    uintptr_t page = (uintptr_t)&def[1] & ~(uintptr_t)(getpagesize() - 1);
    if (mprotect((void *)page, (size_t)getpagesize(), PROT_READ | PROT_WRITE)) { LOGW("gate key: the method table cannot be changed"); return; }
    def[1] = (uintptr_t)my_set_login_key;
    LOGI("gate key: set_login_key (+%#lx) will use the key of the local server", (unsigned long)((uintptr_t)g_original - m.base));
}
