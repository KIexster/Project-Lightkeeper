// Android path -> Windows path translation, plus synthetic /proc and /sys files.
//
// Mappings (longest prefix wins) come from defaults and from <data_root>\vfs.ini, one per line:
//   /android/prefix = C:\windows\folder
// Paths with no mapping go to <data_root>\rootfs\<path>.
#include "common.h"
#include "elf.h"
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>

// target = writable upper layer (runtime\...). lower = optional read-only layer (the untouched dump):
// reads fall back to it, writes copy the file up first, so the dump is never modified.
typedef struct { char prefix[256]; size_t plen; wchar_t target[1024]; wchar_t lower[1024]; } vfs_map;
#define MAX_MAPS 64
static vfs_map g_map[MAX_MAPS];
static int g_nmap;
static char g_cwd[1024] = "/data/user/0/com.netease.g108na";
static SRWLOCK g_cwd_lock = SRWLOCK_INIT;

int utf8_to_w(const char *s, wchar_t *out, int n) {
    int r = MultiByteToWideChar(CP_UTF8, 0, s, -1, out, n);
    if (!r && n) out[0] = 0;
    return r;
}
int w_to_utf8(const wchar_t *s, char *out, int n) {
    int r = WideCharToMultiByte(CP_UTF8, 0, s, -1, out, n, NULL, NULL);
    if (!r && n) out[0] = 0;
    return r > 0 ? r - 1 : 0;
}

static void add_map(const char *prefix, const char *target_utf8, const char *lower_utf8) {
    if (g_nmap >= MAX_MAPS) return;
    vfs_map *m = &g_map[g_nmap];
    snprintf(m->prefix, sizeof m->prefix, "%s", prefix);
    m->plen = strlen(m->prefix);
    while (m->plen > 1 && m->prefix[m->plen - 1] == '/') m->prefix[--m->plen] = 0;
    utf8_to_w(target_utf8, m->target, 1024);
    m->lower[0] = 0;
    if (lower_utf8 && *lower_utf8) {
        utf8_to_w(lower_utf8, m->lower, 1024);
        if (GetFileAttributesW(m->lower) == INVALID_FILE_ATTRIBUTES) {
            LOGW("vfs: lower layer %s does not exist, ignored", lower_utf8);
            m->lower[0] = 0;
        }
    }
    for (int i = 0; i < g_nmap; i++)  // later definitions override earlier ones
        if (!strcmp(g_map[i].prefix, m->prefix)) { g_map[i] = *m; return; }
    g_nmap++;
}

static void ensure_dir_w(const wchar_t *path) {
    wchar_t tmp[1024];
    wcsncpy(tmp, path, 1023);
    tmp[1023] = 0;
    for (wchar_t *p = tmp + 3; *p; p++) {
        if (*p == L'\\' || *p == L'/') { wchar_t c = *p; *p = 0; CreateDirectoryW(tmp, NULL); *p = c; }
    }
    CreateDirectoryW(tmp, NULL);
}

void vfs_init(void) {
    char t[1200];
    const char *r = g_opt.data_root;
    // lower = subfolder of --dump-root (the preserved copy), NULL = no lower layer
    static const struct { const char *prefix, *sub, *lower; } defaults[] = {
        { "/data/user/0/com.netease.g108na", "internal", "internal\\com.netease.g108na" },
        { "/data/data/com.netease.g108na", "internal", "internal\\com.netease.g108na" },
        { "/storage/emulated/0/Android/data/com.netease.g108na", "external", "data\\com.netease.g108na" },
        { "/sdcard/Android/data/com.netease.g108na", "external", "data\\com.netease.g108na" },
        { "/data/app/com.netease.g108na", "app", "apk" },
        { "/storage/emulated/0/Android/obb/com.netease.g108na", "obb", NULL },
        { "/sdcard/Android/obb/com.netease.g108na", "obb", NULL },
        { "/storage/emulated/0", "sdcard", NULL },
        { "/sdcard", "sdcard", NULL },
    };
    for (size_t i = 0; i < sizeof defaults / sizeof *defaults; i++) {
        char low[1200] = "";
        snprintf(t, sizeof t, "%s\\%s", r, defaults[i].sub);
        if (defaults[i].lower && g_opt.dump_root[0]) snprintf(low, sizeof low, "%s\\%s", g_opt.dump_root, defaults[i].lower);
        add_map(defaults[i].prefix, t, low);
    }
    snprintf(t, sizeof t, "%s\\vfs.ini", r);
    FILE *f = fopen(t, "r");
    if (f) {
        char line[1400];
        while (fgets(line, sizeof line, f)) {
            char *eq = strchr(line, '=');
            if (line[0] != '/' || !eq) continue;
            *eq = 0;
            char *k = line, *v = eq + 1;
            for (char *e = eq - 1; e >= k && (*e == ' ' || *e == '\t'); e--) *e = 0;
            while (*v == ' ' || *v == '\t') v++;
            v[strcspn(v, "\r\n")] = 0;
            // optional lower layer: "/prefix = upper | lower"
            char *bar = strchr(v, '|'), *low = NULL;
            if (bar) {
                *bar = 0; low = bar + 1;
                while (*low == ' ' || *low == '\t') low++;
                for (char *e = bar - 1; e >= v && (*e == ' ' || *e == '\t'); e--) *e = 0;
            }
            add_map(k, v, low);
            LOGI("vfs.ini: %s -> %s%s%s", k, v, low ? " | " : "", low ? low : "");
        }
        fclose(f);
    }
    for (int i = 0; i < g_nmap; i++) {
        ensure_dir_w(g_map[i].target);
        char t8[1100], l8[1100];
        w_to_utf8(g_map[i].target, t8, sizeof t8);
        w_to_utf8(g_map[i].lower, l8, sizeof l8);
        LOGI("vfs: %-55s -> %s%s%s%s", g_map[i].prefix, t8, l8[0] ? "  [read-only lower: " : "", l8, l8[0] ? "]" : "");
    }
    snprintf(t, sizeof t, "%s\\rootfs", r);
    wchar_t w[1200];
    utf8_to_w(t, w, 1200);
    ensure_dir_w(w);
}

// Absolute, normalized Android path (resolves ".", ".." and duplicate slashes).
static void normalize(const char *in, char *out, size_t n) {
    char tmp[2048];
    if (in[0] == '/') snprintf(tmp, sizeof tmp, "%s", in);
    else {
        AcquireSRWLockShared(&g_cwd_lock);
        snprintf(tmp, sizeof tmp, "%s/%s", g_cwd, in);
        ReleaseSRWLockShared(&g_cwd_lock);
    }
    char *parts[256]; int np = 0;
    for (char *tok = strtok(tmp, "/"); tok && np < 256; tok = strtok(NULL, "/")) {
        if (!strcmp(tok, ".")) continue;
        if (!strcmp(tok, "..")) { if (np) np--; continue; }
        parts[np++] = tok;
    }
    size_t o = 0;
    if (!np) { snprintf(out, n, "/"); return; }
    for (int i = 0; i < np && o < n - 1; i++) o += snprintf(out + o, n - o, "/%s", parts[i]);
}

// ---- whiteouts: dump files the game deleted. Kept in <data_root>\whiteouts.txt; the dump is never touched.
static char **g_wo;
static int g_nwo, g_capwo;
static SRWLOCK g_wo_lock = SRWLOCK_INIT;
static bool g_wo_loaded;

static void wo_load(void) {
    if (g_wo_loaded) return;
    g_wo_loaded = true;
    char p[1200], line[2048];
    snprintf(p, sizeof p, "%s\\whiteouts.txt", g_opt.data_root);
    FILE *f = fopen(p, "r");
    if (!f) return;
    while (fgets(line, sizeof line, f)) {
        line[strcspn(line, "\r\n")] = 0;
        if (!line[0]) continue;
        if (g_nwo == g_capwo) { g_capwo = g_capwo ? g_capwo * 2 : 64; g_wo = realloc(g_wo, g_capwo * sizeof *g_wo); }
        g_wo[g_nwo++] = _strdup(line);
    }
    fclose(f);
}
static void wo_save(void) {
    char p[1200];
    snprintf(p, sizeof p, "%s\\whiteouts.txt", g_opt.data_root);
    FILE *f = fopen(p, "w");
    if (!f) return;
    for (int i = 0; i < g_nwo; i++) fprintf(f, "%s\n", g_wo[i]);
    fclose(f);
}
// True if norm or one of its parent directories was deleted.
static bool wo_hidden(const char *norm) {
    AcquireSRWLockExclusive(&g_wo_lock);
    wo_load();
    bool hit = false;
    for (int i = 0; i < g_nwo && !hit; i++) {
        size_t l = strlen(g_wo[i]);
        hit = !strncmp(norm, g_wo[i], l) && (norm[l] == 0 || norm[l] == '/');
    }
    ReleaseSRWLockExclusive(&g_wo_lock);
    return hit;
}
static void wo_set(const char *norm, bool on) {
    AcquireSRWLockExclusive(&g_wo_lock);
    wo_load();
    int i = 0;
    for (; i < g_nwo; i++) if (!strcmp(g_wo[i], norm)) break;
    bool changed = false;
    if (on && i == g_nwo) {
        if (g_nwo == g_capwo) { g_capwo = g_capwo ? g_capwo * 2 : 64; g_wo = realloc(g_wo, g_capwo * sizeof *g_wo); }
        g_wo[g_nwo++] = _strdup(norm);
        changed = true;
    } else if (!on && i < g_nwo) {
        free(g_wo[i]);
        g_wo[i] = g_wo[--g_nwo];
        changed = true;
    }
    if (changed) wo_save();
    ReleaseSRWLockExclusive(&g_wo_lock);
}
// Hides a dump file/directory from now on (called after deleting or renaming it away).
void vfs_whiteout(const char *path) {
    char norm[2048];
    normalize(path, norm, sizeof norm);
    wo_set(norm, true);
    LOGD("vfs: whiteout %s", norm);
}
// True when this dump entry was deleted by the game (used by directory listings).
bool vfs_is_whiteout(const char *path) {
    char norm[2048];
    normalize(path, norm, sizeof norm);
    return wo_hidden(norm);
}

// The dump's entries in this directory, and the directory itself, are not deleted any more.
static void wo_forget(const char *dir) {
    size_t l = strlen(dir);
    AcquireSRWLockExclusive(&g_wo_lock);
    wo_load();
    int kept = 0;
    for (int i = 0; i < g_nwo; i++) {
        if (!strncmp(g_wo[i], dir, l) && (g_wo[i][l] == 0 || g_wo[i][l] == '/')) free(g_wo[i]);
        else g_wo[kept++] = g_wo[i];
    }
    bool changed = kept < g_nwo;
    g_nwo = kept;
    if (changed) wo_save();
    ReleaseSRWLockExclusive(&g_wo_lock);
}

// Computes the upper (writable) path and, when the mapping has one, the lower (read-only) path.
static bool map_paths(const char *path, wchar_t *upper, wchar_t *lower, size_t n) {
    if (!path || !*path) return false;
    char norm[2048];
    normalize(path, norm, sizeof norm);
    const vfs_map *best = NULL;
    for (int i = 0; i < g_nmap; i++) {
        const vfs_map *m = &g_map[i];
        if (!strncmp(norm, m->prefix, m->plen) && (norm[m->plen] == 0 || norm[m->plen] == '/') && (!best || m->plen > best->plen))
            best = m;
    }
    wchar_t rest[2048];
    lower[0] = 0;
    if (best) {
        utf8_to_w(norm + best->plen, rest, 2048);
        _snwprintf(upper, n, L"%ls%ls", best->target, rest);
        if (best->lower[0]) _snwprintf(lower, n, L"%ls%ls", best->lower, rest);
    } else {
        utf8_to_w(norm, rest, 2048);
        wchar_t root[1100];
        utf8_to_w(g_opt.data_root, root, 1100);
        _snwprintf(upper, n, L"%ls\\rootfs%ls", root, rest);
    }
    upper[n - 1] = lower[n - 1] = 0;
    for (wchar_t *p = upper; *p; p++) if (*p == L'/') *p = L'\\';
    for (wchar_t *p = lower; *p; p++) if (*p == L'/') *p = L'\\';
    return true;
}

static bool exists_w(const wchar_t *p) { return GetFileAttributesW(p) != INVALID_FILE_ATTRIBUTES; }

static void trace(const char *what, const char *path, const wchar_t *out) {
    if (!g_opt.trace_fs) return;
    char o8[2048];
    w_to_utf8(out, o8, sizeof o8);
    log_msg(LOG_INFO, "vfs", "%s %s -> %s", what, path, o8);
}

// For reading: the upper file if it exists, otherwise the lower one, otherwise the upper path.
bool vfs_translate(const char *path, wchar_t *out, size_t out_chars) {
    wchar_t lower[2048];
    if (!map_paths(path, out, lower, out_chars < 2048 ? out_chars : 2048)) return false;
    if (lower[0] && !exists_w(out) && exists_w(lower) && !vfs_is_whiteout(path)) wcsncpy(out, lower, out_chars);
    trace("R", path, out);
    return true;
}

static void ensure_parent_w(const wchar_t *path) {
    wchar_t tmp[2048];
    wcsncpy(tmp, path, 2047);
    tmp[2047] = 0;
    wchar_t *s = wcsrchr(tmp, L'\\');
    if (!s) return;
    *s = 0;
    if (!exists_w(tmp)) ensure_dir_w(tmp);
}

// For writing: always the upper path. Parents are created; with copy_up an existing lower-only
// file is copied first so that modifications start from its content.
bool vfs_translate_write(const char *path, wchar_t *out, size_t out_chars, bool copy_up) {
    wchar_t lower[2048];
    if (!map_paths(path, out, lower, out_chars < 2048 ? out_chars : 2048)) return false;
    ensure_parent_w(out);
    bool hidden = lower[0] && vfs_is_whiteout(path);
    // A file re-created where the game deleted a dump file keeps its whiteout: the upper copy wins
    // anyway, and clearing it would expose the old dump content until the new file exists (the
    // game deletes and rewrites its PSO cache lists this way, from several threads).
    // A re-created directory does clear it, so that new children are not hidden by their parent.
    DWORD la = hidden ? GetFileAttributesW(lower) : INVALID_FILE_ATTRIBUTES;
    if (la != INVALID_FILE_ATTRIBUTES && (la & FILE_ATTRIBUTE_DIRECTORY)) {  // re-creating a deleted directory
        char norm[2048];
        normalize(path, norm, sizeof norm);
        wo_set(norm, false);
        // a re-created directory starts empty: hide the dump's children individually
        {
            wchar_t pat[2100];
            _snwprintf(pat, 2100, L"%ls\\*", lower);
            WIN32_FIND_DATAW fd;
            HANDLE h = FindFirstFileW(pat, &fd);
            if (h != INVALID_HANDLE_VALUE) {
                do {
                    if (!wcscmp(fd.cFileName, L".") || !wcscmp(fd.cFileName, L"..")) continue;
                    char name[512], child[2600];
                    w_to_utf8(fd.cFileName, name, sizeof name);
                    snprintf(child, sizeof child, "%s/%s", norm, name);
                    wo_set(child, true);
                } while (FindNextFileW(h, &fd));
                FindClose(h);
            }
        }
    }
    if (copy_up && !hidden && lower[0] && !exists_w(out) && exists_w(lower)) {
        DWORD a = GetFileAttributesW(lower);
        if (a & FILE_ATTRIBUTE_DIRECTORY) CreateDirectoryW(out, NULL);
        else {
            // Copy under a temporary name and rename it into place: readers on other threads pick the
            // upper file as soon as it exists, so it must never be visible half-copied.
            wchar_t tmp[2100];
            _snwprintf(tmp, 2100, L"%ls.cow%lu", out, GetCurrentThreadId());
            bool ok = CopyFileW(lower, tmp, FALSE);
            if (ok) SetFileAttributesW(tmp, FILE_ATTRIBUTE_NORMAL);
            if (ok && !MoveFileExW(tmp, out, 0)) {  // another thread won the race: keep its copy
                DeleteFileW(tmp);
                ok = false;
            }
            if (!ok) goto copied;
            char p8[1024];
            snprintf(p8, sizeof p8, "%s", path);
            LOGD("vfs: copy-up %s", p8);
        }
    }
copied:
    trace("W", path, out);
    return true;
}

// Lower-layer directory for merging listings (empty string when there is none).
bool vfs_lower_dir(const char *path, wchar_t *out, size_t out_chars) {
    wchar_t upper[2048];
    if (!map_paths(path, upper, out, out_chars < 2048 ? out_chars : 2048)) return false;
    return out[0] && exists_w(out) && !vfs_is_whiteout(path);
}

const char *vfs_cwd(void) { return g_cwd; }
int vfs_chdir(const char *path) {
    char norm[1024];
    normalize(path, norm, sizeof norm);
    AcquireSRWLockExclusive(&g_cwd_lock);
    snprintf(g_cwd, sizeof g_cwd, "%s", norm);
    ReleaseSRWLockExclusive(&g_cwd_lock);
    return 0;
}

// ---- synthetic files ----
static char *dup_str(const char *s, size_t *len) {
    *len = strlen(s);
    char *r = malloc(*len + 1);
    memcpy(r, s, *len + 1);
    return r;
}

char *vfs_synthetic(const char *path, size_t *len) {
    char norm[1024];
    normalize(path, norm, sizeof norm);
    SYSTEM_INFO si;
    GetSystemInfo(&si);
    int ncpu = (int)si.dwNumberOfProcessors;
    char buf[65536];
    size_t o = 0;
    if (!strcmp(norm, "/proc/cpuinfo")) {
        for (int i = 0; i < ncpu && o < sizeof buf - 512; i++)
            o += snprintf(buf + o, sizeof buf - o,
                          "processor\t: %d\nvendor_id\t: GenuineIntel\nmodel name\t: x86_64 PC\ncpu MHz\t\t: 3000.000\n"
                          "flags\t\t: fpu sse sse2 ssse3 sse4_1 sse4_2 popcnt avx avx2 aes\n\n", i);
        return dup_str(buf, len);
    }
    if (!strcmp(norm, "/proc/meminfo")) {
        MEMORYSTATUSEX ms = { sizeof ms };
        GlobalMemoryStatusEx(&ms);
        snprintf(buf, sizeof buf, "MemTotal:       %llu kB\nMemFree:        %llu kB\nMemAvailable:   %llu kB\n",
                 ms.ullTotalPhys / 1024, ms.ullAvailPhys / 1024, ms.ullAvailPhys / 1024);
        return dup_str(buf, len);
    }
    if (!strcmp(norm, "/sys/devices/system/cpu/possible") || !strcmp(norm, "/sys/devices/system/cpu/present") ||
        !strcmp(norm, "/sys/devices/system/cpu/online")) {
        snprintf(buf, sizeof buf, "0-%d\n", ncpu - 1);
        return dup_str(buf, len);
    }
    if (!strcmp(norm, "/proc/self/cmdline")) {
        static const char cmd[] = "com.netease.g108na";
        *len = sizeof cmd;  // includes the NUL terminator, as on Linux
        char *r = malloc(sizeof cmd);
        memcpy(r, cmd, sizeof cmd);
        return r;
    }
    if (!strcmp(norm, "/proc/version"))
        return dup_str("Linux version 5.15.0-android (drloader) #1 SMP PREEMPT\n", len);
    if (!strcmp(norm, "/proc/self/status")) {
        snprintf(buf, sizeof buf, "Name:\tcom.netease.g108na\nState:\tR (running)\nTgid:\t%lu\nPid:\t%lu\nTracerPid:\t0\n"
                 "Uid:\t10050\t10050\t10050\t10050\nThreads:\t1\n", GetCurrentProcessId(), GetCurrentProcessId());
        return dup_str(buf, len);
    }
    if (!strcmp(norm, "/proc/self/maps")) {
        for (int i = 0; i < elf_count() && o < sizeof buf - 512; i++) {
            elf_lib *l = elf_get(i);
            o += snprintf(buf + o, sizeof buf - o, "%llx-%llx r-xp 00000000 00:00 0 /data/app/com.netease.g108na/lib/x86_64/%s\n",
                          (unsigned long long)(uintptr_t)l->base, (unsigned long long)((uintptr_t)l->base + l->span), l->name);
        }
        return dup_str(buf, len);
    }
    return NULL;
}

// When Vulkan fails once, the game leaves a marker. At the next start it then writes CustomDriver=1 into GraphicConfig.ini and brings a graphics
// driver of its own, for phones, or goes on with OpenGL ES ("fallback"). Here there is neither, and every start from then on crashes
// (libGame.so+0x5add571). These files can also come with the copy from a phone. See docs/driver_guard.md. Returns whether something was put right.
// The paths are those that the game itself asks for: what is hidden (vfs_whiteout) is only hidden under that name.
#define LOCAL_DATA "/storage/emulated/0/Android/data/com.netease.g108na/files/LocalData/"

static bool forgive_marker(const char *path, bool *failed) {
    wchar_t at[2048], lower[2048];
    if (!vfs_translate(path, at, 2048) || !exists_w(at) || !map_paths(path, at, lower, 2048)) return false;
    if (exists_w(at)) {
        SetFileAttributesW(at, FILE_ATTRIBUTE_NORMAL);  // one that is read-only can't be deleted
        DeleteFileW(at);
    }
    if (lower[0] && exists_w(lower)) vfs_whiteout(path);
    if (!vfs_translate(path, at, 2048) || !exists_w(at)) return true;
    LOGW("graphics: %s can't be taken away: the game will probably crash", path);
    *failed = true;
    return false;
}

static bool forgive_driver(const char *path, bool *failed) {
    static const char on[] = "CustomDriver=1";
    wchar_t at[2048];
    FILE *f = vfs_translate(path, at, 2048) ? _wfopen(at, L"rb") : NULL;
    if (!f) return false;
    fseek(f, 0, SEEK_END);
    long size = ftell(f);
    rewind(f);
    char *text = size > 0 && size < 1 << 20 ? malloc((size_t)size + 1) : NULL;
    size_t n = text ? fread(text, 1, (size_t)size, f) : 0;
    fclose(f);
    if (text) text[n] = 0;
    char *set = text ? strstr(text, on) : NULL;
    bool done = false;
    if (set) {
        set[sizeof on - 2] = '0';
        if (n == (size_t)size && vfs_translate_write(path, at, 2048, false)) {
            if (exists_w(at)) SetFileAttributesW(at, FILE_ATTRIBUTE_NORMAL);
            if ((f = _wfopen(at, L"wb"))) {
                done = fwrite(text, 1, n, f) == n;
                done = !fclose(f) && done;
            }
        }
        if (!done) {
            LOGW("graphics: %s has %s and can't be changed: the game will probably crash", path, on);
            *failed = true;
        }
    }
    free(text);
    return done;
}

bool graphics_forgive(void) {
    bool failed = false, done = forgive_marker(LOCAL_DATA "vulkan-initialize-failed-pre.tag", &failed);
    done |= forgive_marker(LOCAL_DATA "vulkan-initialize-failed.tag", &failed);
    done |= forgive_marker(LOCAL_DATA "vulkan-initialize-failed-fallback.tag", &failed);
    done |= forgive_driver(LOCAL_DATA "GraphicConfig.ini", &failed);
    if (done && !failed) LOGW("graphics: an earlier start failed. The game would now look for a driver for phones and crash; it starts as usual instead");
    return done;
}

static bool same_content(const wchar_t *a, const wchar_t *b) {
    FILE *f = _wfopen(a, L"rb"), *g = _wfopen(b, L"rb");
    bool same = f && g;
    for (int c = 0; same && c != EOF;) same = (c = fgetc(f)) == fgetc(g);
    if (f) fclose(f);
    if (g) fclose(g);
    return same;
}

// The game compares the version of its patch with that of the server, which is the one in the dump. If its own is another one, or is gone, it
// begins to patch. It can't get to the end of that here, as the files are only on NetEase's servers, and stays on its loading screen at every start.
// It deletes its own when it finds something damaged, and an old one can lie in the writable folder after the dump was updated. So what the game has
// written and deleted in Patch is put aside, and it starts with what is in the dump. See docs/patch_state.md. Returns whether that was done.
bool patch_forgive(void) {
    static const char dir[] = LOCAL_DATA "Patch", version[] = LOCAL_DATA "Patch/patchmd5_android64_emulator.txt";
    wchar_t mine[2048], dumped[2048], to[1200];
    if (!map_paths(version, mine, dumped, 2048) || !dumped[0] || !exists_w(dumped)) return false;
    if (exists_w(mine) ? same_content(mine, dumped) : !vfs_is_whiteout(version)) return false;
    map_paths(dir, mine, dumped, 2048);
    if (exists_w(mine)) {
        char name[1200];
        int n = 0;
        do {
            snprintf(name, sizeof name, "%s\\old-patch\\%d", g_opt.data_root, ++n);
            utf8_to_w(name, to, 1200);
        } while (exists_w(to));
        ensure_parent_w(to);
        if (!MoveFileExW(mine, to, 0)) {
            LOGW("patch: an earlier start has left a patch that can't be finished, and it can't be put aside (error %lu): the game will probably stay at 4 %%", GetLastError());
            return false;
        }
        LOGW("patch: what the game had written in LocalData/Patch is in %s now", name);
    }
    wo_forget(dir);
    LOGW("patch: an earlier start has left a patch that can't be finished. The game starts with the files of the dump instead");
    return true;
}
