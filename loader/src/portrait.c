// The pictures of new characters (at the end), and Osiris' pictures, from the player's own osiris/portrait.dat (tools/osiris_mod.py makes it). See docs/osiris.md.
//
// The game has none for him, and finds a picture only by the names in its own index. So the server gives him the names of pictures
// that nothing in the game shows any more (server/osiris.py), and here they are recognised on their way to the GPU, as the logo is.
// The icon of the Telesto's catalyst goes the same way (server/telesto.py, tools/telesto_icon.py): ours, or the player's own telesto/icon.dat.
#include "portrait.h"
#include "common.h"
#include "title_logo.h"
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

// In the order of the file, after its 4 letters
static const struct { uint64_t hash; uint32_t w, h; const char *what; } g_game[] = {
    { 0x68477217b257dd5c, 148, 148, "role_head_centurion" },
    { 0x430c5e29db8f124a, 148, 148, "role_h403" },
    { 0x82a243fba1d97ae1, 148, 148, "role_h402" },
    { 0xe4ed15cb7cc3c8c1, 52, 52, "icon_creation_305" },
    { 0x72572d7a7830f3e4, 2048, 2048, "bg_et_cs_wp_share" },
    { 0xffc12cafe5315b02, 632, 1080, "cloth_yx_h303_t1_0001_xl" },
    { 0x18f42c40f327b39d, 1476, 1916, "card_l_Donovan17" },
    { 0x535432e51973aaca, 804, 956, "bg_event_reappearday_book01" },
    { 0x51d47aaf623f96ff, 624, 1272, "bg_clan_create_flag" },
    { 0x3aa0b4d66d3a01cd, 956, 1140, "bg_event_roletopic_yx_h312" },
    { 0x5afd21642c14346d, 312, 480, "card_Ata" },
    { 0x861b4063c26526d3, 324, 332, "icon_battlepass_advanced" },
    { 0x03ff33fcec45a31d, 340, 168, "bg_event_tab09" },
    { 0x34c21531f72adebf, 1476, 1916, "card_l_Pandora7" },
};
enum { PICTURES = sizeof g_game / sizeof *g_game };
static uint8_t *g_file;
static size_t bytes_of(size_t i) { return (size_t)g_game[i].w * g_game[i].h; }  // BC7: a byte for each texel

static BOOL CALLBACK start(PINIT_ONCE o, PVOID p, PVOID *c) {
    char path[MAX_PATH * 2];
    snprintf(path, sizeof path, "%s\\osiris\\portrait.dat", g_opt.data_root);
    FILE *f = fopen(path, "rb");
    if (!f) return TRUE;
    size_t size = 4;
    for (size_t i = 0; i < PICTURES; i++) size += bytes_of(i);
    g_file = malloc(size + 1);  // one more, to see that the file ends
    *(bool *)p = g_file && fread(g_file, 1, size + 1, f) == size && !memcmp(g_file, "OPT6", 4);
    fclose(f);
    if (!*(bool *)p) LOGW("portrait: %s has not the pictures of OPT6", path);
    return TRUE;
}
static bool ready(void) {
    static INIT_ONCE once = INIT_ONCE_STATIC_INIT;
    static bool on;
    InitOnceExecuteOnce(&once, start, &on, NULL);
    return on;
}

extern const uint8_t telesto_icon_data[];  // telesto_icon.S

// Pictures with a file of their own, square and in one or more sizes: 4 letters, then the picture in each of them.
// The mark on an enemy with the weak point of Burn: Reflection takes the place of the only texture of an effect that nothing in the game uses
// (server/osiris.py: MARK), the signature on the page where he ascends that of an unused picture (SIGNATURE_PICTURE).
static struct { const char *file, *letters; struct { uint64_t hash; uint32_t size; } in[8]; const uint8_t *ours; } g_more[] = {
    { "osiris\\mark.dat", "OMK1", {
        { 0xa05159c87f833e8a, 512 }, { 0x4d3d388cd2b4b0c6, 256 }, { 0x9ed34175cdfab886, 128 }, { 0xc4acb22867feb1b7, 64 },
        { 0x0e625b4ac8ebd048, 32 }, { 0x28f49e00c11b1c8e, 16 }, { 0x12dadbbeffba36ad, 8 }, { 0x49c3c55add59da98, 4 },
    } },
    { "osiris\\signature.dat", "OSG1", { { 0x0d44d6527373916d, 320 } } },
    { "telesto\\icon.dat", "TIC1", { { 0x22087cc74cd941ba, 252 }, { 0x3cb09944cc351b30, 140 } }, telesto_icon_data },  // icon_estriction_gift01, _l and _s
};
enum { MORE = sizeof g_more / sizeof *g_more, SIZES = 8 };
static BOOL CALLBACK start_more(PINIT_ONCE o, PVOID p, PVOID *c) {
    for (size_t m = 0; m < MORE; m++) {
        char path[MAX_PATH * 2];
        snprintf(path, sizeof path, "%s\\%s", g_opt.data_root, g_more[m].file);
        FILE *f = fopen(path, "rb");
        if (!f) continue;
        size_t size = 4;
        for (size_t i = 0; i < SIZES; i++) size += (size_t)g_more[m].in[i].size * g_more[m].in[i].size;
        uint8_t *b = malloc(size + 1);
        if (b && fread(b, 1, size + 1, f) == size && !memcmp(b, g_more[m].letters, 4)) g_more[m].ours = b;
        else { LOGW("portrait: %s is not what it should be", path); free(b); }
        fclose(f);
    }
    return TRUE;
}
static size_t more_bytes(uint32_t w, uint32_t h) {
    static INIT_ONCE once = INIT_ONCE_STATIC_INIT;
    for (size_t m = 0; w == h && m < MORE; m++) for (size_t i = 0; i < SIZES; i++) {
        if (g_more[m].in[i].size != w) continue;
        InitOnceExecuteOnce(&once, start_more, NULL, NULL);
        if (g_more[m].ours) return (size_t)w * w;
    }
    return 0;
}
static bool more_draw(uint8_t *px, uint32_t w, uint32_t h) {
    size_t n = more_bytes(w, h);
    if (!n) return false;
    const uint64_t have = picture_hash(px, n);
    for (size_t m = 0; m < MORE; m++) {
        const uint8_t *from = g_more[m].ours + 4;
        for (size_t i = 0; g_more[m].ours && i < SIZES; from += (size_t)g_more[m].in[i].size * g_more[m].in[i].size, i++) {
            if (g_more[m].in[i].size != w || g_more[m].in[i].hash != have) continue;
            memcpy(px, from, n);
            LOGI("portrait: %s, %ux%u", g_more[m].file, w, h);
            return true;
        }
    }
    return false;
}

// Those of new characters (docs/new-characters.md), characters/<id>/pictures.dat: "CPT1", how many, for each the hash, width and height of the
// picture of the game whose place it takes, and then the pictures themselves in BC7. tools/new_character_pictures.py makes it.
typedef struct { uint64_t hash; uint32_t w, h; } place;
enum { FILES = 8, PLACES = 16, LARGEST = 4096 };
static struct { char role[8]; uint32_t n; place at[PLACES]; uint8_t *ours; } g_theirs[FILES];
static int g_files;
static bool read_theirs(FILE *f, int k) {
    char letters[4];
    uint32_t n;
    if (fread(letters, 4, 1, f) != 1 || memcmp(letters, "CPT1", 4) || fread(&n, 4, 1, f) != 1 || !n || n > PLACES) return false;
    if (fread(g_theirs[k].at, sizeof(place), n, f) != n) return false;
    size_t size = 0;
    for (uint32_t i = 0; i < n; i++) {
        const place *p = &g_theirs[k].at[i];
        if (!p->w || !p->h || p->w > LARGEST || p->h > LARGEST || p->w % 4 || p->h % 4) return false;
        size += (size_t)p->w * p->h;
    }
    uint8_t *b = malloc(size + 1);  // one more, to see that the file ends
    if (!b || fread(b, 1, size + 1, f) != size) { free(b); return false; }
    g_theirs[k].n = n;
    g_theirs[k].ours = b;
    return true;
}
static BOOL CALLBACK start_theirs(PINIT_ONCE o, PVOID p, PVOID *c) {
    char all[MAX_PATH * 2];
    snprintf(all, sizeof all, "%s\\characters\\h???", g_opt.data_root);
    WIN32_FIND_DATAA found;
    HANDLE h = FindFirstFileA(all, &found);
    if (h == INVALID_HANDLE_VALUE) return TRUE;
    do {
        if (!(found.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) || strlen(found.cFileName) != 4 || (found.cFileName[1] != '9' && strcmp(found.cFileName, "h111"))) continue;
        char path[MAX_PATH * 3];
        snprintf(path, sizeof path, "%s\\characters\\%s\\pictures.dat", g_opt.data_root, found.cFileName);
        FILE *f = fopen(path, "rb");
        if (!f) continue;
        if (read_theirs(f, g_files)) memcpy(g_theirs[g_files++].role, found.cFileName, 5);
        else LOGW("portrait: %s is not what it should be", path);
        fclose(f);
    } while (g_files < FILES && FindNextFileA(h, &found));
    FindClose(h);
    return TRUE;
}
static size_t their_bytes(uint32_t w, uint32_t h) {
    static INIT_ONCE once = INIT_ONCE_STATIC_INIT;
    InitOnceExecuteOnce(&once, start_theirs, NULL, NULL);
    for (int k = 0; k < g_files; k++) for (uint32_t i = 0; i < g_theirs[k].n; i++)
        if (g_theirs[k].at[i].w == w && g_theirs[k].at[i].h == h) return (size_t)w * h;
    return 0;
}
static bool their_draw(uint8_t *px, uint32_t w, uint32_t h) {
    size_t n = their_bytes(w, h);
    if (!n) return false;
    const uint64_t have = picture_hash(px, n);
    for (int k = 0; k < g_files; k++) {
        const uint8_t *from = g_theirs[k].ours;
        for (uint32_t i = 0; i < g_theirs[k].n; from += (size_t)g_theirs[k].at[i].w * g_theirs[k].at[i].h, i++) {
            const place *p = &g_theirs[k].at[i];
            if (p->hash != have || p->w != w || p->h != h) continue;
            memcpy(px, from, n);
            LOGI("portrait: picture %u of %s, %ux%u", i, g_theirs[k].role, w, h);
            return true;
        }
    }
    return false;
}

size_t portrait_bytes(uint32_t w, uint32_t h) {
    const size_t theirs = their_bytes(w, h);
    if (theirs) return theirs;
    for (size_t i = 0; i < PICTURES; i++)
        if (g_game[i].w == w && g_game[i].h == h) return ready() ? bytes_of(i) : 0;
    return more_bytes(w, h);
}

bool portrait_draw(uint8_t *px, uint32_t w, uint32_t h) {
    if (more_draw(px, w, h) || their_draw(px, w, h)) return true;
    size_t n = portrait_bytes(w, h);
    if (!n || !ready()) return false;
    uint64_t have = picture_hash(px, n);
    const uint8_t *from = g_file + 4;
    for (size_t i = 0; i < PICTURES; from += bytes_of(i), i++) {
        if (g_game[i].hash != have || g_game[i].w != w || g_game[i].h != h) continue;
        memcpy(px, from, n);
        LOGI("portrait: Osiris in the place of %s", g_game[i].what);
        return true;
    }
    return false;
}
