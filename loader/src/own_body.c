// Bodies of the player's own over that of a character: Osiris (docs/osiris.md) and new ones (docs/new-characters.md), over Tan-2's. They come from the
// player's own files, osiris/body.osm and characters/<id>/body.osm in the data root; they are never in the repository, and without one nothing here
// runs. The game's body stays with everybody else: it changes only while the emulator says who of these the player is (/player-role), and only for
// the body that the camera follows, and for bots and other players who are one of these (own_others.c).
// Which draws are the body, its constants, the bones of each draw and how to put the game's state back: after the CN Character Lab by
// criersjs7030-ux (github.com/criersjs7030-ux/Lightkeeper-CN-Character-Lab, AGPL-3.0), profiles/h113/lightkeeper. Seen the same in our client.
#include "own_body.h"
#include "own_body_spv.h"
#include "own_clip.h"
#include "own_knives.h"
#include "own_threads.h"
#include "own_others.h"
#include <windows.h>
#include <ctype.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

void window_size(int *w, int *h);

enum { MAGIC = 0x314D534F, VERSION = 2, BONES = 68, SIDE = 1024, MOST = 1 << 20, LEVELS = 11, WHOLE = 1398101 };  // WHOLE: the texels of a picture with its smaller ones
enum { ACTORS = 128, ACTOR = 4096, CONSTANTS = 6340, SHADOW_CONSTANTS = 6256, LIGHT = 212 * 4, LIGHT_CONSTANTS = 288, CLOCK = 254 * 4, OVER = 4096, HELMET = 32768, SWORD = 65536, HEAD = 2097152 };  // the last three of a vertex' picture: light over the rest; what the player can take off; his sword
enum { SKIN = 0x3e207b6e, SKIN_NEAR = 0xa0257461, SKIN_COLOUR = 0x76e5588e, FIRE = 0x36644d17, FIRE_COLOUR = 0x09bb9647, SHADE = 0x57328f53, SHADE_COLOUR = 0xf2be3069, OUTLINE_COLOUR = 0xf8c24a6f };
enum { GLOW = 0x1dd325ca, GLOW_COLOUR = 0x75776e6a, GLOW_CONSTANTS = 6308, FIRE_CONSTANTS = 6304 };  // the light around the whole body while Kabr's kit casts, seen with the Ward of Dawn
enum { FORMS_COLOUR = 0x1a52c3a7, FORMS_CONSTANTS = 6320 };  // the same body while it forms out of light, after a revive: what its constants have begins four floats earlier
enum { BLADE = 0x241f254f, BLADE_COLOUR = 0x0b1ed367, BLADE_INDICES = 24264, BLADE_CONSTANTS = 6320 };  // Tan-2's sword, as she holds it
enum { SHIELD = 0x0db7735e, SHIELD_COLOUR = 0x0b61e4d2, SHIELD_INDICES = 13734, SHIELD_FAR = 7524, SHIELD_LIGHT = 2220, SHIELD_THROWN = 46824, SHIELD_CONSTANTS = 6324 };  // Jolder's shield with her kit, the same from farther away (in an emote the camera goes back), what shines on it, and the one that she throws
enum { SHIELD_SHADE = 1884, SHIELD_GOES = 0x5b9b581d, SHIELD_GOES_COLOUR = 0xee9eb5a5, SHIELD_NEAR = 0xf2646f2d, BLADE_NEAR = 0x5567d780 };  // the shadow of the one on her back; the thrown one while it fades away; in the hand in first person, while it forms and then
typedef struct { uint32_t magic, version, vertices, indices, bones, stride, pictures, side; } header;
typedef struct { float at[3], normal[3], uv[2]; uint8_t bone[4], weight[4]; uint32_t picture; } vertex;
typedef struct { VkBuffer b; VkDeviceMemory m; uint8_t *at; } buffer;

// The bones of the body from afar (27153 indices) and of the shadow (3342), by the number that they have in the body from nearby
static const uint8_t g_far[BONES] = { 39, 8, 15, 50, 30, 21, 24, 6, 25, 52, 2, 49, 41, 48, 19, 62, 9, 65, 42, 26, 13, 59, 57, 27, 43, 1, 29, 3, 55, 16, 44, 7, 11, 63,
    28, 12, 60, 38, 56, 46, 47, 61, 58, 53, 37, 54, 18, 10, 22, 20, 51, 17, 31, 32, 23, 33, 45, 40, 5, 35, 36, 64, 4, 0, 67, 14, 34, 66 };
static const uint8_t g_shade[BONES] = { 72, 63, 36, 5, 50, 57, 78, 28, 9, 28, 68, 31, 30, 43, 14, 82, 48, 70, 81, 2, 53, 55, 8, 71, 79, 84, 51, 91, 90, 6, 75, 37, 16, 86,
    4, 64, 1, 69, 59, 47, 79, 85, 61, 62, 83, 22, 60, 89, 34, 12, 26, 62, 0, 11, 54, 80, 88, 17, 58, 15, 23, 10, 5, 25, 73, 19, 13, 65 };
// First person: the hands (17229) have these bones from the fifth on; the sleeves (12024) have the upper arms and the twist of the wrists
static const uint8_t g_hand[34] = { 52, 27, 16, 0, 10, 24, 3, 26, 40, 62, 58, 14, 46, 36, 17, 18, 64, 21, 25, 55, 2, 23, 7, 51, 47, 9, 43, 1, 19, 50, 31, 15, 34, 54 };
static const uint8_t g_sleeve[4][2] = { { 49, 4 }, { 22, 1 }, { 61, 3 }, { 57, 9 } };

// The film of the most valuable player and the results screen have the body of the menus, in more pieces with bones of their own. Which piece
// (g_stage_piece) and which of its bones ours is; found like the joints of the skeleton (docs/osiris.md)
static const uint32_t g_stage_piece[3] = { 15762, 16899, 17814 };
static const uint8_t g_stage[BONES][2] = { {0, 30}, {0, 17}, {0, 10}, {0, 33}, {0, 0}, {1, 15}, {1, 12}, {0, 12}, {1, 0}, {0, 15}, {0, 31}, {2, 7}, {0, 4}, {1, 21}, {0, 38}, {0, 21}, {0, 29},
    {0, 41}, {0, 42}, {0, 18}, {2, 1}, {0, 7}, {0, 6}, {0, 11}, {0, 32}, {0, 8}, {0, 34}, {0, 28}, {0, 1}, {1, 9}, {1, 7}, {0, 20}, {1, 19}, {2, 5},
    {0, 22}, {2, 12}, {0, 40}, {1, 3}, {2, 11}, {2, 2}, {0, 35}, {2, 6}, {0, 2}, {0, 16}, {1, 1}, {1, 10}, {0, 39}, {0, 14}, {1, 17}, {0, 26}, {0, 19},
    {0, 13}, {0, 27}, {1, 8}, {0, 23}, {0, 9}, {1, 20}, {0, 24}, {0, 37}, {0, 5}, {2, 9}, {0, 44}, {0, 36}, {0, 25}, {0, 43}, {1, 14}, {0, 3}, {1, 23} };

static char g_preview_path[1100];
static VkDevice g_dev;
static VkPhysicalDeviceMemoryProperties g_memory;
static PFN_vkGetDeviceProcAddr g_gdpa;
static bool g_blends;
static buffer g_actors;
static VkShaderModule g_vert, g_frag;
static VkDescriptorSetLayout g_set_layout;
// The bodies that the player has: that of Osiris, and one for each of the new characters who has any (docs/new-characters.md). A body is read when
// it is first wanted, and stays. Indices: all, then those of the arms, then the solid ones again from both sides, then the whole arms. In each what is only light comes
// last. In the first and the third the pieces of the helmet are in front of the body and the head that is only there without it behind the body, so that either is one
// piece with the body. In the first his sword is after all that
enum { BODIES = 9, NAME = 4 };  // Osiris and roster.MOST of the server
typedef struct {
    char role[NAME + 1], path[1100], preview_path[1100];
    bool osiris;  // the light, the feathers and the crystal of the character screen are his alone
    volatile LONG ready;
    buffer mesh, pictures, held;  // held: what he has in his hand on the character screen
    uint32_t vertices, indices, helmet, bare, solid, light, over, sword, arms, arms_over, whole, whole_over;  // whole: the arms with the upper arms
    VkDeviceSize at_indices, at_streams[STREAMS], at_far, at_shade;
    VkDescriptorSet set;
    float (*idle)[BONES][12];
    uint32_t idle_frames, idle_fps, held_indices;
    bool idle_crystal;
    VkDeviceSize held_at;
    int void_at;  // the first of the two pictures of the Void (void.pic), or -1
} own_body;
static own_body g_bodies[BODIES], g_shields[BODIES];  // the shield of each one who has his own (shield.osm), instead of Jolder's
static own_body g_guns[BODIES];  // the gun of his Super (gun.osm), all on the bone of the right hand and placed as in the hand of the body at rest
static own_body g_supers[BODIES];  // super.osm: another body while he is in his Super, for one who changes his form in it (docs/antonio.md)
static own_body g_helds[BODIES], g_knife[BODIES];  // what he throws: in his hand (knife-hand.osm, placed as the gun is), and as it flies (knife.osm, its point to +Z)
static float g_backs[BODIES][12];  // from the shield on the back, as the game has it, to where his own hangs
static bool g_unseen[BODIES];  // "hidden" in shield.txt: there is none on his back, only the one that he throws
// The swarm that closes around him when his Super begins: who has swarm.txt has one (docs/antonio.md). Its movement is in own_body.vert (nanite)
enum { NANITE = 131072, AIR = 262144, ON_HIM = 524288, THREAD = 1048576,  SWARM_ROWS = 240 * 4, AURA_ROW = 244 * 4, SWARM_MOST = 60000 };
typedef struct { bool there; float number, air, closed, bursts, gone, wide, high, size, bright, colour[3], second[3], share, arm, aura, thread, mark, dart; buffer mesh, on_him, threads, marks, darts; uint32_t indices, airy, arm_indices, arm_airy, thread_indices, thread_airy, mark_indices, mark_airy;     float bracer;  // how bright the nanites in the glass of his right bracer are
    float blow;  // how many nanites each third of the claw has with which he strikes in his Super
    buffer blows;
    uint32_t blow_indices, blow_airy, dart_indices, dart_airy;
} swarm;
static swarm g_swarms[BODIES];
static volatile LONG g_swarm_at = -1;  // milliseconds since it began; below 0: there is none
// While he is in his Super nanites crawl over his right arm, and the Void burns on the rest of him (ON_HIM, and aura in own_body.vert)
static volatile LONG g_holds_at = -1, g_holds = 0;  // milliseconds since he has the body of his Super; how much of it is there, 0 to 1000: it goes in half a second
static int g_count;
static own_body *body(LONG place) { own_body *m = place ? &g_bodies[place - 1] : NULL; return m && m->ready ? m : NULL; }
static LONG nth(const own_body *m) { return (LONG)(m >= g_supers && m < g_supers + BODIES ? m - g_supers : m - g_bodies); }  // whose body it is, from 0
static LONG place_of(const char *role) {  // "h113", also with something behind it: "h113-bare"
    for (int i = 0; i < g_count; i++) if (!strncmp(role, g_bodies[i].role, NAME) && (!role[NAME] || role[NAME] == '-')) return i + 1;
    return 0;
}
static VkPipelineLayout g_layout;
static volatile LONG g_in_super;  // the emulator says "-super" behind the role
static volatile LONG g_mine, g_page;  // whose body the player has in the world, and whose the character screen shows: its place in g_bodies + 1, or 0
static volatile LONG g_bare_there, g_bare_here, g_staged, g_frame, g_slot;
static volatile LONG g_like_him, g_like_him_now;  // how many bodies as his the last picture of a film had
static volatile LONG g_preview_frame;
static ULONGLONG g_preview_started;
static SRWLOCK g_last_lock = SRWLOCK_INIT;  // where his body was drawn last, and in which light
static struct { LONG frame; float at[3], light[LIGHT_CONSTANTS / 4]; } g_last = { .frame = -9 };
static volatile LONG g_sword_frame = -9, g_shield_frame = -9, g_flies = -9;
static struct { LONG frame; float at[12]; bool arms; } g_behind = { .frame = -9 };  // where the game has the shield on his back, also in first person. Under g_last_lock
static SRWLOCK g_nearest_lock = SRWLOCK_INIT;
static float g_nearest = 1e9f, g_nearest_now = 1e9f;
static volatile LONG g_wanted[BODIES];  // those that others have
static SRWLOCK g_theirs_lock = SRWLOCK_INIT;  // of the others: when the body was drawn last, and where the game has the shield on the back
static struct { long number; LONG frame, place; float back_[12]; } g_theirs[OTHERS_MOST];

#define VKF(n) ((PFN_vk##n)g_gdpa(g_dev, "vk" #n))

// Where the game has Jolder's shield on the back, as a place in the body at rest: it hangs on the bone of the upper back (42) and never moves there. Measured
static const float g_on_back[12] = { .07378f, -.76712f, -.12819f, .01029f, -.00363f, -.12910f, .77050f, 1.37469f, -.77775f, -.07217f, -.01576f, .17598f };
// His own hangs upright behind the back of the body at rest, its middle at x, y, z (metres; the back is at +Z). shield.txt: "x y z size", or what fits Zavala,
// and "hidden" for none on his back. True: hidden
static bool hang(const char *path, float *o) {
    float at[4] = { 0, 1.30f, .285f, 1 }, is[4];
    char all[256] = "";
    FILE *f = fopen(path, "r");
    if (f) {
        all[fread(all, 1, sizeof all - 1, f)] = 0;
        if (sscanf(all, "%f %f %f %f", &is[0], &is[1], &is[2], &is[3]) == 4 && fabsf(is[0]) < 2 && fabsf(is[1]) < 3 && fabsf(is[2]) < 2 && is[3] > .1f && is[3] < 5) memcpy(at, is, sizeof at);
        fclose(f);
    }
    const float *a = g_on_back, s = a[0] * a[0] + a[4] * a[4] + a[8] * a[8];
    for (int i = 0; i < 3; i++) {
        o[4 * i + 3] = 0;
        for (int k = 0; k < 3; k++) { o[4 * i + k] = a[4 * k + i] / s * at[3]; o[4 * i + 3] += a[4 * k + i] / s * (at[k] - a[4 * k + 3]); }
    }
    return strstr(all, "hidden") != NULL;
}
// swarm.txt: a name and its numbers in each line, all of them may be left out. What is no number, or out of bounds, stays as it is here
static void read_swarm(const char *path, swarm *s) {
    FILE *f = fopen(path, "r");
    if (!f) return;
    *s = (swarm){ .there = true, .number = 30000, .air = 3000, .closed = .45f, .bursts = .88f, .gone = 1.95f, .wide = .97f, .high = 1.38f, .size = .022f, .bright = 1,
        .colour = { 1, .035f, .012f }, .second = { .42f, .06f, 1 }, .share = .2f, .arm = 5000, .aura = 1, .thread = 260, .mark = 420, .bracer = 1, .blow = 1500, .dart = 110 };
    const struct { const char *name; float *to, least, most; int n; } known[] = { { "number", &s->number, 100, SWARM_MOST, 1 }, { "air", &s->air, 0, SWARM_MOST / 4, 1 }, { "closed", &s->closed, .05f, 5, 1 }, { "bursts", &s->bursts, .1f, 10, 1 },
        { "gone", &s->gone, .2f, 12, 1 }, { "wide", &s->wide, .2f, 4, 1 }, { "high", &s->high, .2f, 4, 1 }, { "size", &s->size, .005f, .3f, 1 }, { "bright", &s->bright, 0, 5, 1 },
        { "colour", s->colour, 0, 1, 3 }, { "second", s->second, 0, 1, 3 }, { "share", &s->share, 0, 1, 1 }, { "arm", &s->arm, 0, SWARM_MOST / 4, 1 }, { "aura", &s->aura, 0, 4, 1 }, { "thread", &s->thread, 0, 2000, 1 }, { "mark", &s->mark, 0, 2000, 1 }, { "bracer", &s->bracer, 0, 4, 1 }, { "blow", &s->blow, 0, 4000, 1 }, { "dart", &s->dart, 0, 1000, 1 } };
    char line[256], name[32];
    while (fgets(line, sizeof line, f)) {
        float v[3];
        const int n = sscanf(line, "%31s %f %f %f", name, &v[0], &v[1], &v[2]) - 1;
        for (size_t i = 0; i < sizeof known / sizeof *known; i++) {
            if (strcmp(name, known[i].name) || n < known[i].n) continue;
            bool ok = true;
            for (int k = 0; k < known[i].n; k++) ok = ok && v[k] >= known[i].least && v[k] <= known[i].most;
            if (ok) memcpy(known[i].to, v, (size_t)known[i].n * sizeof(float));
            else LOGW("own body: %s: %s is out of bounds", path, name);
        }
    }
    fclose(f);
    s->bursts = fmaxf(s->bursts, s->closed); s->gone = fmaxf(s->gone, s->bursts + .2f);
}
static void there_is(const char *role, const char *folder) {
    if (g_count == BODIES) return;
    own_body *m = &g_bodies[g_count];
    snprintf(m->role, sizeof m->role, "%s", role);
    snprintf(m->path, sizeof m->path, "%s\\%s\\body.osm", g_opt.data_root, folder);
    snprintf(m->preview_path, sizeof m->preview_path, "%s\\%s\\preview.dat", g_opt.data_root, folder);
    m->osiris = !strcmp(role, "h113");
    own_body *s = &g_shields[g_count];
    snprintf(s->role, sizeof s->role, "%s", role);
    snprintf(s->path, sizeof s->path, "%s\\%s\\shield.osm", g_opt.data_root, folder);
    snprintf(g_guns[g_count].role, sizeof g_guns[g_count].role, "%s", role);
    snprintf(g_guns[g_count].path, sizeof g_guns[g_count].path, "%s\\%s\\gun.osm", g_opt.data_root, folder);
    snprintf(g_helds[g_count].role, sizeof g_helds[g_count].role, "%s", role);
    snprintf(g_helds[g_count].path, sizeof g_helds[g_count].path, "%s\\%s\\knife-hand.osm", g_opt.data_root, folder);
    snprintf(g_knife[g_count].role, sizeof g_knife[g_count].role, "%s", role);
    snprintf(g_knife[g_count].path, sizeof g_knife[g_count].path, "%s\\%s\\knife.osm", g_opt.data_root, folder);
    snprintf(g_supers[g_count].role, sizeof g_supers[g_count].role, "%s", role);
    snprintf(g_supers[g_count].path, sizeof g_supers[g_count].path, "%s\\%s\\super.osm", g_opt.data_root, folder);
    if (GetFileAttributesA(m->path) == INVALID_FILE_ATTRIBUTES) return;
    snprintf(s->preview_path, sizeof s->preview_path, "%s\\%s\\shield.txt", g_opt.data_root, folder);
    char swarm_path[1100];
    snprintf(swarm_path, sizeof swarm_path, "%s\\%s\\swarm.txt", g_opt.data_root, folder);
    read_swarm(swarm_path, &g_swarms[g_count]);
    g_unseen[g_count] = hang(s->preview_path, g_backs[g_count]);
    g_count++;
}
static BOOL CALLBACK start(PINIT_ONCE o, void *p, void **c) {
    snprintf(g_preview_path, sizeof g_preview_path, "%s\\sdcard\\lightkeeper-preview-role", g_opt.data_root);
    there_is("h113", "osiris");
    char all[1100], folder[32];
    snprintf(all, sizeof all, "%s\\characters\\h???", g_opt.data_root);
    WIN32_FIND_DATAA found;
    HANDLE f = FindFirstFileA(all, &found);
    if (f != INVALID_HANDLE_VALUE) {
        do {
            const char *n = found.cFileName;
            if (!(found.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) || strlen(n) != NAME || (n[1] != '9' && strcmp(n, "h111")) || n[0] != 'h' || !isdigit((unsigned char)n[2]) || !isdigit((unsigned char)n[3])) continue;
            snprintf(folder, sizeof folder, "characters\\%s", n);
            there_is(n, folder);
        } while (FindNextFileA(f, &found));
        FindClose(f);
    }
    *(bool *)p = g_count > 0;
    if (g_count) DeleteFileA(g_preview_path);
    return TRUE;
}
bool own_body_on(void) {
    static INIT_ONCE once = INIT_ONCE_STATIC_INIT;
    static bool on;
    InitOnceExecuteOnce(&once, start, &on, NULL);
    return on;
}

static bool host_buffer(buffer *o, VkDeviceSize n, VkBufferUsageFlags use) {
    VkBufferCreateInfo ci = { VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO, .size = n, .usage = use };
    if (VKF(CreateBuffer)(g_dev, &ci, NULL, &o->b)) return false;
    VkMemoryRequirements r;
    VKF(GetBufferMemoryRequirements)(g_dev, o->b, &r);
    const VkMemoryPropertyFlags host = VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
    for (int pass = 0; pass < 2; pass++)  // on the GPU itself if it lets us write there
        for (uint32_t i = 0; i < g_memory.memoryTypeCount; i++) {
            VkMemoryPropertyFlags want = pass ? host : host | VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT;
            if (!(r.memoryTypeBits >> i & 1) || (g_memory.memoryTypes[i].propertyFlags & want) != want) continue;
            VkMemoryAllocateInfo a = { VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .allocationSize = r.size, .memoryTypeIndex = i };
            if (VKF(AllocateMemory)(g_dev, &a, NULL, &o->m)) continue;
            return !VKF(BindBufferMemory)(g_dev, o->b, o->m, 0) && !VKF(MapMemory)(g_dev, o->m, 0, VK_WHOLE_SIZE, 0, (void **)&o->at);
        }
    return false;
}

// ---- the file ----
static bool sound(const header *h, const vertex *v, const uint32_t *index) {  // a wrong index would make the GPU read past the end
    for (uint32_t k = 0; k < h->vertices; k++) {
        uint32_t sum = 0;
        for (int j = 0; j < 4; j++) { sum += v[k].weight[j]; if (v[k].bone[j] >= BONES) return false; }
        if (sum != 255 || (v[k].picture & 255) * 2 + 1 >= h->pictures) return false;
    }
    for (uint32_t k = 0; k < h->indices; k++) if (index[k] >= h->vertices) return false;
    return true;
}
// Most of its weight is below the elbow: with a gun the upper arm would be right in front of the eye. whole: also above it, for a clip of ours with bare hands
// (NEAR_BARE), which stretches the arms: without it their cut ends and the inside of the sleeves are in the picture
static bool of_arm(const vertex *v, bool whole) {
    static const uint8_t more[] = { 61, 57 }, upper[] = { 49, 22 };
    int sum = 0;
    for (int j = 0; j < 4; j++) sum += v->weight[j] * (memchr(g_hand, v->bone[j], sizeof g_hand) || memchr(more, v->bone[j], sizeof more) || (whole && memchr(upper, v->bone[j], sizeof upper)));
    return sum > 127;
}
static void smaller(uint32_t *to) {  // each level from the one before
    for (int side = SIDE; side > 1; side /= 2) {
        const uint8_t *from = (const uint8_t *)to;
        to += side * side;
        uint8_t *o = (uint8_t *)to;
        for (int y = 0; y < side / 2; y++) for (int x = 0; x < side / 2; x++) for (int c = 0; c < 4; c++)
            *o++ = (uint8_t)((from[(2 * y * side + 2 * x) * 4 + c] + from[(2 * y * side + 2 * x + 1) * 4 + c] + from[((2 * y + 1) * side + 2 * x) * 4 + c] + from[((2 * y + 1) * side + 2 * x + 1) * 4 + c] + 2) / 4);
    }
}
static int16_t snorm(float f) { return (int16_t)(fmaxf(-1, fminf(1, f)) * 32767); }
static int part_of(const vertex *v) { return v->picture & HEAD ? 4 : v->picture & SWORD ? 3 : v->picture & OVER ? 2 : v->picture & HELMET ? 1 : 0; }
static uint32_t solid(const own_body *m, bool bare) { return bare ? m->bare : m->solid; }
static uint32_t from(const own_body *m, bool bare) { return bare ? m->helmet : 0; }
static const int g_order[] = { 1, 0, 4, 2, 3 };  // the helmet, the body, the head without the helmet, the light, the sword
static bool place(own_body *m, const header *h, const vertex *v, const uint32_t *index) {  // the mesh as our shader wants it, and once more as the game's fire and shadow do
    const VkDeviceSize n = h->vertices, i = (VkDeviceSize)h->indices * 4;
    m->vertices = h->vertices; m->indices = h->indices;
    m->at_indices = n * sizeof *v;
    VkDeviceSize at = m->at_indices + i * 5;
    static const uint32_t stride[STREAMS] = { 24, 16, 8 };
    for (int s = 0; s < STREAMS; s++) { m->at_streams[s] = at; at += n * stride[s]; }
    m->at_far = at; m->at_shade = at + n * 8;
    if (!host_buffer(&m->mesh, at + n * 16, VK_BUFFER_USAGE_VERTEX_BUFFER_BIT | VK_BUFFER_USAGE_INDEX_BUFFER_BIT)) return false;
    memcpy(m->mesh.at, v, n * sizeof *v);
    uint32_t *o = (uint32_t *)(m->mesh.at + m->at_indices);
    for (int p = 0, at_ = 0, arm = 0, whole = 0; p < 5; p++) {
        const int part = g_order[p];
        for (uint32_t k = 0; k < h->indices; k += 3) {
            const vertex *a = &v[index[k]];
            if (part_of(a) != part) continue;
            memcpy(o + at_, index + k, 12); at_ += 3;
            // Without what glows but is solid: so near, it hides the arm
            if (part == 3 || (a->picture & 256)) continue;
            const vertex *c = &v[index[k + 1]], *d = &v[index[k + 2]];
            if (of_arm(a, false) && of_arm(c, false) && of_arm(d, false)) { memcpy(o + h->indices + arm, index + k, 12); arm += 3; }
            if (of_arm(a, true) && of_arm(c, true) && of_arm(d, true)) { memcpy(o + 4 * (size_t)h->indices + whole, index + k, 12); whole += 3; }
        }
        if (part == 1) m->helmet = at_;
        if (part == 0) m->solid = at_;
        if (part == 4) { m->light = at_; m->bare = at_ - m->helmet; m->arms = arm; m->whole = whole; }
        if (part == 2) { m->over = at_ - m->light; m->arms_over = arm - m->arms; m->whole_over = whole - m->whole; }
        if (part == 3) m->sword = at_ - m->light - m->over;
    }
    o += 2 * (size_t)h->indices;
    for (int p = 0; p < 3; p++) for (uint32_t k = 0; k < h->indices; k += 3) if (part_of(&v[index[k]]) == g_order[p]) { o[0] = o[3] = index[k]; o[1] = o[5] = index[k + 1]; o[2] = o[4] = index[k + 2]; o += 6; }
    for (uint32_t k = 0; k < h->vertices; k++) {
        struct { float at[3]; uint8_t colour[4]; float uv[2]; } a = { { v[k].at[0], v[k].at[1], v[k].at[2] }, { 255, 255, 255, 255 }, { v[k].uv[0], v[k].uv[1] } };
        const float *up = v[k].normal, along = fabsf(up[1]) < .9f ? 1.f : 0.f;
        float t[3] = { along ? up[2] : 0, along ? 0 : -up[2], along ? -up[0] : up[1] }, len = sqrtf(t[0] * t[0] + t[1] * t[1] + t[2] * t[2]);
        if (len < 1e-6f) len = 1;
        const int16_t b[8] = { snorm(up[0]), snorm(up[1]), snorm(up[2]), 32767, snorm(t[0] / len), snorm(t[1] / len), snorm(t[2] / len), 32767 };
        uint8_t c[8], f[8], s[8];
        memcpy(c, v[k].weight, 4); memcpy(f, v[k].weight, 4); memcpy(s, v[k].weight, 4);
        for (int j = 0; j < 4; j++) { c[4 + j] = v[k].bone[j]; f[4 + j] = g_far[v[k].bone[j]]; s[4 + j] = g_shade[v[k].bone[j]]; }
        memcpy(m->mesh.at + m->at_streams[0] + (size_t)k * 24, &a, 24);
        memcpy(m->mesh.at + m->at_streams[1] + (size_t)k * 16, b, 16);
        memcpy(m->mesh.at + m->at_streams[2] + (size_t)k * 8, c, 8);
        memcpy(m->mesh.at + m->at_far + (size_t)k * 8, f, 8);
        memcpy(m->mesh.at + m->at_shade + (size_t)k * 8, s, 8);
    }
    return true;
}
static void make_swarm(swarm *s) {  // four triangles for each, long and thin; the shader puts them where they are
    static const float tip[4][3] = { { 0, 0, 1.25f }, { .5f, 0, -.6f }, { -.3f, .42f, -.6f }, { -.3f, -.42f, -.6f } };
    static const uint8_t side[4][3] = { { 0, 1, 2 }, { 0, 2, 3 }, { 0, 3, 1 }, { 1, 3, 2 } };
    const uint32_t n = (uint32_t)s->number, air = (uint32_t)fminf(s->air, s->number);
    if (!s->there || !host_buffer(&s->mesh, ((VkDeviceSize)n * 12 + air * 6) * sizeof(vertex), VK_BUFFER_USAGE_VERTEX_BUFFER_BIT)) return;
    vertex *o = (vertex *)s->mesh.at;
    for (uint32_t i = 0; i < n; i++) for (int f = 0; f < 4; f++) {
        const float *a = tip[side[f][0]], *b = tip[side[f][1]], *c = tip[side[f][2]];
        const float x[3] = { b[0] - a[0], b[1] - a[1], b[2] - a[2] }, y[3] = { c[0] - a[0], c[1] - a[1], c[2] - a[2] };
        const float up[3] = { x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0] }, len = sqrtf(up[0] * up[0] + up[1] * up[1] + up[2] * up[2]);
        for (int k = 0; k < 3; k++) {
            const float *t = tip[side[f][k]];
            *o++ = (vertex){ { t[0], t[1], t[2] }, { up[0] / len, up[1] / len, up[2] / len }, { (float)i, (float)k }, { 0 }, { 255 }, NANITE };
        }
    }
    static const float corner[6][2] = { { -1, -1 }, { 1, -1 }, { 1, 1 }, { -1, -1 }, { 1, 1 }, { -1, 1 } };
    for (uint32_t i = 0; i < air; i++) for (int k = 0; k < 6; k++) *o++ = (vertex){ { corner[k][0], corner[k][1], 0 }, { 0, 0, 1 }, { (float)i, 0 }, { 0 }, { 255 }, AIR };
    s->airy = air * 6;
    s->indices = n * 12;
}
// The threads of nanites from his hands (own_threads.c). Each strand is a ribbon that looks at the eye, with nanites that go along it and a soft light around them; the
// shader has their way (strand). bone: to whom, and which hand; uv: the number of the thing, and which corner of a nanite
static bool make_strands(buffer *b, uint8_t people, uint8_t hands, uint32_t n, uint32_t puffs, uint32_t ribbons, uint32_t *solid, uint32_t *airy) {
    enum { STEPS = 48 };
    static const float corner[6][2] = { { 0, -1 }, { 0, 1 }, { 1, 1 }, { 0, -1 }, { 1, 1 }, { 1, -1 } };
    const uint32_t each = n * 12 + (puffs + ribbons * STEPS) * 6;
    if (!host_buffer(b, (VkDeviceSize)each * hands * people * sizeof(vertex), VK_BUFFER_USAGE_VERTEX_BUFFER_BIT)) return false;
    vertex *o = (vertex *)b->at, *soft = o + (size_t)n * 12 * hands * people;
    for (uint8_t to = 0; to < people; to++) for (uint8_t hand = 0; hand < hands; hand++) {
        for (uint32_t i = 0; i < n; i++) for (int k = 0; k < 12; k++) *o++ = (vertex){ .uv = { (float)i, (float)k }, .bone = { to, hand }, .picture = THREAD | NANITE };
        for (uint32_t i = 0; i < puffs; i++) for (int k = 0; k < 6; k++)
            *soft++ = (vertex){ .at = { corner[k][0] * 2 - 1, corner[k][1], 0 }, .uv = { (float)i, 0 }, .bone = { to, hand }, .picture = THREAD | AIR };
        for (uint32_t i = 0; i < ribbons; i++) for (int step = 0; step < STEPS; step++) for (int k = 0; k < 6; k++)
            *soft++ = (vertex){ .at = { ((float)step + corner[k][0]) / STEPS, corner[k][1], 1 }, .uv = { (float)i, 0 }, .bone = { to, hand }, .picture = THREAD | AIR };
    }
    *solid = n * 12 * hands * people;
    *airy = (puffs + ribbons * STEPS) * 6 * hands * people;
    return true;
}
static void make_threads(swarm *s) {
    const uint32_t n = (uint32_t)s->thread, marks = (uint32_t)s->mark;
    if (s->there && n) make_strands(&s->threads, THREADS, 2, n, n / 4, 9, &s->thread_indices, &s->thread_airy);
    if (s->there && marks) make_strands(&s->marks, THREADS, 1, marks, 30, 16, &s->mark_indices, &s->mark_airy);  // as many as the shader (marks) has a use for
    if (s->there && s->blow >= 1) make_strands(&s->blows, THREADS, 1, (uint32_t)s->blow, 40, 14, &s->blow_indices, &s->blow_airy);  // here "to" is a part of it: see blows in the shader
    if (s->there && s->dart >= 1) make_strands(&s->darts, DARTS, 1, (uint32_t)s->dart, 22, 6, &s->dart_indices, &s->dart_airy);
}
// What is on him: each thing starts at a point of his skin and goes along it, with the two bones that hold that point. normal: the way that it goes; bone[2],
// bone[3] and weight[2]: where the skin looks; weight[3]: how far along the arm, from the shoulder
static float chance(uint32_t *seed) { *seed = *seed * 1664525u + 1013904223u; return (float)(*seed >> 8) / 16777216.f; }
static int arm_weight(const vertex *v) {
    int sum = 0;
    for (int j = 0; j < 4; j++) sum += v->weight[j] * (v->bone[j] == 22 || memchr(g_hand + 17, v->bone[j], sizeof g_hand - 17) != NULL);
    return sum;
}
static vertex on_skin(const vertex *v, const uint32_t *t, uint32_t *seed) {  // somewhere on a triangle
    float a = chance(seed), b = chance(seed);
    if (a + b > 1) { a = 1 - a; b = 1 - b; }
    const float w[3] = { 1 - a - b, a, b };
    vertex o = v[t[w[0] >= a && w[0] >= b ? 0 : a >= b ? 1 : 2]];
    for (int k = 0; k < 3; k++) { o.at[k] = 0; for (int i = 0; i < 3; i++) o.at[k] += w[i] * v[t[i]].at[k]; }
    int one = 0, two = 0;
    for (int j = 1; j < 4; j++) if (o.weight[j] > o.weight[one]) one = j;
    for (int j = 0; j < 4; j++) if (j != one && (two == one || o.weight[j] > o.weight[two])) two = j;
    const int sum = o.weight[one] + o.weight[two];
    const uint8_t bones[2] = { o.bone[one], o.bone[two] }, much = (uint8_t)(sum ? o.weight[one] * 255 / sum : 255);
    o.bone[0] = bones[0]; o.bone[1] = bones[1]; o.weight[0] = much; o.weight[1] = 255 - much;
    o.bone[2] = (uint8_t)((o.normal[0] + 1) * 127.5f); o.bone[3] = (uint8_t)((o.normal[1] + 1) * 127.5f); o.weight[2] = (uint8_t)((o.normal[2] + 1) * 127.5f);
    return o;
}
static void make_on_him(swarm *s, const own_body *m) {
    if (!s->there || !m->ready || s->arm < 1 || !m->solid) return;
    enum { WISPS = 160 };
    const uint32_t crawl = (uint32_t)s->arm, glow = crawl / 8, all = m->solid / 3;
    vertex *v = malloc(m->vertices * sizeof *v);
    uint32_t *index = malloc((size_t)m->solid * 4), *near_ = malloc((size_t)m->vertices * 4), seed = 7, arm_points = 0;
    float *upto = malloc((size_t)all * 8), sums[2] = { 0, 0 }, top[3] = { 1e9f, 0, 0 }, longest = .01f;  // the area so far: of the arm, then of the rest
    if (v && index && near_ && upto) {
        memcpy(v, m->mesh.at, m->vertices * sizeof *v);
        memcpy(index, m->mesh.at + m->at_indices, (size_t)m->solid * 4);
        for (uint32_t i = 0; i < m->vertices; i++) if (arm_weight(&v[i]) > 127) { near_[arm_points++] = i; if (fabsf(v[i].at[0]) < fabsf(top[0])) memcpy(top, v[i].at, sizeof top); }
        #define FAR_(p, q) sqrtf((p[0] - q[0]) * (p[0] - q[0]) + (p[1] - q[1]) * (p[1] - q[1]) + (p[2] - q[2]) * (p[2] - q[2]))
        for (uint32_t i = 0; i < arm_points; i++) longest = fmaxf(longest, FAR_(v[near_[i]].at, top));
        for (uint32_t t = 0; t < all; t++) {
            const float *a = v[index[3 * t]].at, *b = v[index[3 * t + 1]].at, *c = v[index[3 * t + 2]].at;
            const float x[3] = { b[0] - a[0], b[1] - a[1], b[2] - a[2] }, y[3] = { c[0] - a[0], c[1] - a[1], c[2] - a[2] };
            const float n[3] = { x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0] }, area = sqrtf(n[0] * n[0] + n[1] * n[1] + n[2] * n[2]);
            sums[arm_weight(&v[index[3 * t]]) <= 127] += area;
            upto[t] = sums[0]; upto[all + t] = sums[1];
        }
    }
    const uint32_t n = crawl * 12 + (glow + WISPS) * 6;
    if (arm_points && sums[0] > 0 && sums[1] > 0 && host_buffer(&s->on_him, (VkDeviceSize)n * sizeof(vertex), VK_BUFFER_USAGE_VERTEX_BUFFER_BIT)) {
        vertex *o = (vertex *)s->on_him.at;
        for (uint32_t i = 0; i < crawl + glow + WISPS; i++) {
            const bool rest_ = i >= crawl + glow;
            const float *sum = upto + (rest_ ? all : 0), want = chance(&seed) * sums[rest_];
            uint32_t lo = 0, hi = all - 1;
            while (lo < hi) { const uint32_t mid = (lo + hi) / 2; if (sum[mid] > want) hi = mid; else lo = mid + 1; }
            vertex p = on_skin(v, index + 3 * lo, &seed);
            float to[3] = { .05f * p.normal[0], .22f + .2f * chance(&seed), .05f * p.normal[2] };  // the Void rises from him
            if (!rest_) {  // along the arm, and a little around it
                const float *up = p.normal, far_ = fmaxf(FAR_(p.at, top), 1e-4f), side = (chance(&seed) - .5f) * 1.5f, step = .05f + .06f * chance(&seed);
                float way[3], across[3], goal[3], least = 1e9f;
                for (int k = 0; k < 3; k++) way[k] = (p.at[k] - top[k]) / far_;
                for (int k = 0; k < 3; k++) across[k] = up[(k + 1) % 3] * way[(k + 2) % 3] - up[(k + 2) % 3] * way[(k + 1) % 3];
                for (int k = 0; k < 3; k++) goal[k] = p.at[k] + step * (way[k] + side * across[k]);
                for (uint32_t q = 0; q < arm_points; q++) {
                    const float *c = v[near_[q]].at, d = FAR_(c, goal);
                    if (d < least) { least = d; for (int k = 0; k < 3; k++) to[k] = c[k] - p.at[k]; }
                }
                p.weight[3] = (uint8_t)(255 * fminf(1, far_ / longest));
            } else p.weight[3] = 0;
            memcpy(p.normal, to, sizeof to);
            p.picture = ON_HIM | (i < crawl ? NANITE : AIR);
            for (int k = 0; k < (i < crawl ? 12 : 6); k++) { p.uv[0] = (float)i; p.uv[1] = (float)(k + (rest_ ? 6 : 0)); *o++ = p; }
        }
        s->arm_airy = (glow + WISPS) * 6;
        s->arm_indices = crawl * 12;
        LOGI("own body of %s: %u nanites for his arm, which is %.2f m long", m->role, crawl, longest);
    }
    #undef FAR_
    free(v); free(index); free(near_); free(upto);
}
// A local, sampled clip and a separate rigid mesh for the right hand. Neither is required to load a body.
static bool read_preview(own_body *m, uint32_t pictures, uint32_t *level) {
    FILE *f = fopen(m->preview_path, "rb");
    if (!f) return false;
    uint32_t h[5] = {0};
    bool ok = fread(h, sizeof h, 1, f) == 1 && (h[0] == 0x3157504f || h[0] == 0x3257504f || (h[0] == 0x3357504f && pictures <= 60)) &&
        h[1] >= 2 && h[1] <= 600 && h[2] >= 1 && h[2] <= 60 &&
        h[3] && h[3] <= MOST && h[4] && h[4] <= 4 * MOST && h[4] % 3 == 0;
    float (*poses)[BONES][12] = NULL;
    vertex *verts = NULL;
    uint32_t *indices = NULL;
    if (ok) {
        poses = malloc((size_t)h[1] * sizeof *poses);
        verts = malloc((size_t)h[3] * sizeof *verts);
        indices = malloc((size_t)h[4] * sizeof *indices);
        ok = poses && verts && indices && fread(poses, sizeof *poses, h[1], f) == h[1] &&
            fread(verts, sizeof *verts, h[3], f) == h[3] &&
            fread(indices, sizeof *indices, h[4], f) == h[4];
        for (uint32_t i = 0; i < (h[0] == 0x3357504f ? 3u : 2u) && ok; i++) {
            if (h[0] != 0x3157504f) ok = fread(level, 4, SIDE * SIDE, f) == SIDE * SIDE;
            else for (int k = 0; k < SIDE * SIDE; k++) level[k] = i ? 0xc0598080 : 0xff498dd5;
            if (ok) {
                smaller(level);
                memcpy(m->pictures.at + (size_t)(pictures + i) * WHOLE * 4, level, (size_t)WHOLE * 4);
            }
        }
        ok = ok && fgetc(f) == EOF;
    }
    fclose(f);
    for (uint32_t i = 0; ok && i < h[1]; i++)
        for (int b = 0; b < BONES && ok; b++)
            for (int j = 0; j < 12; j++)
                if (!isfinite(poses[i][b][j]) || fabsf(poses[i][b][j]) > 10) { ok = false; break; }
    bool crystals = false;
    for (uint32_t i = 0; ok && i < h[3]; i++) {
        for (int j = 0; j < 3; j++)
            if (!isfinite(verts[i].at[j]) || !isfinite(verts[i].normal[j])) ok = false;
        const bool crystal = verts[i].picture == 2048 && verts[i].bone[0] == 27;
        crystals |= crystal;
        verts[i].bone[0] = crystal ? 27 : 25;
        for (int j = 1; j < 4; j++) verts[i].bone[j] = verts[i].weight[j] = 0;
        verts[i].weight[0] = 255;
        if (!isfinite(verts[i].uv[0]) || !isfinite(verts[i].uv[1])) ok = false;
        verts[i].picture = pictures / 2 | (crystal ? 2048u : h[0] == 0x3357504f ? 1024u : 0u);
    }
    for (uint32_t i = 0; ok && i < h[4]; i++) ok = indices[i] < h[3];
    if (ok) {
        const size_t vb = (size_t)h[3] * sizeof *verts, ib = (size_t)h[4] * sizeof *indices;
        ok = host_buffer(&m->held, vb + ib, VK_BUFFER_USAGE_VERTEX_BUFFER_BIT | VK_BUFFER_USAGE_INDEX_BUFFER_BIT);
        if (ok) {
            memcpy(m->held.at, verts, vb);
            memcpy(m->held.at + vb, indices, ib);
            m->held_at = vb;
            m->held_indices = h[4];
            m->idle_frames = h[1];
            m->idle_fps = h[2];
            m->idle_crystal = crystals;
            m->idle = poses;
            LOGI("own body: preview idle %u samples at %u FPS, %u triangles of what he holds", h[1], h[2], h[4] / 3);
        }
    }
    if (!ok) { free(poses); LOGW("own body: invalid optional preview data"); }
    free(verts); free(indices);
    return ok;
}

// void.pic beside the body: two pictures more, of which own_body.frag (the_void) makes the threads. They are of the player's own copy of the game (docs/antonio.md)
static FILE *void_pictures(const own_body *m) {
    char path[1100];
    snprintf(path, sizeof path, "%s", m->path);
    char *name = strrchr(path, '\\');
    if (!name || name + sizeof "\\void.pic" > path + sizeof path) return NULL;
    strcpy(name, "\\void.pic");
    FILE *f = fopen(path, "rb");
    if (!f) return NULL;
    if (!fseek(f, 0, SEEK_END) && ftell(f) == 2L * SIDE * SIDE * 4 && !fseek(f, 0, SEEK_SET)) return f;
    LOGW("own body: %s is not two pictures of %d x %d", path, SIDE, SIDE);
    fclose(f);
    return NULL;
}
static bool read_body(own_body *m) {
    FILE *f = fopen(m->path, "rb");
    m->void_at = -1;
    if (!f) return false;
    header h;
    vertex *v = NULL;
    uint32_t *index = NULL, *level = malloc((size_t)WHOLE * 4);  // the levels are made here: reading back from the GPU's memory is slow
    bool ok = level && fread(&h, sizeof h, 1, f) == 1 && h.magic == MAGIC && h.version == VERSION && h.bones == BONES && h.stride == sizeof(vertex) && h.side == SIDE
        && h.vertices && h.vertices <= MOST && h.indices && h.indices <= 4 * MOST && h.indices % 3 == 0 && h.pictures && h.pictures <= 64 && h.pictures % 2 == 0;
    FILE *more = ok && h.pictures <= 59 ? void_pictures(m) : NULL;
    if (ok) {
        v = malloc((size_t)h.vertices * sizeof *v); index = malloc((size_t)h.indices * 4);
        ok = v && index && fread(v, sizeof *v, h.vertices, f) == h.vertices && fread(index, 4, h.indices, f) == h.indices && sound(&h, v, index)
            && place(m, &h, v, index) && host_buffer(&m->pictures, (VkDeviceSize)(h.pictures + (h.pictures <= 60 ? 3 : h.pictures <= 62 ? 2 : 0) + (more ? 2 : 0)) * WHOLE * 4,
                           VK_BUFFER_USAGE_STORAGE_BUFFER_BIT);
        for (uint32_t k = 0; ok && k < h.pictures; k++) {
            ok = fread(level, 4, SIDE * SIDE, f) == SIDE * SIDE;
            if (ok) { smaller(level); memcpy(m->pictures.at + (size_t)k * WHOLE * 4, level, (size_t)WHOLE * 4); }
        }
        ok = ok && fgetc(f) == EOF;
        if (ok && h.pictures <= 62) read_preview(m, h.pictures, level);
        bool all = ok && more;
        for (uint32_t k = 0; all && k < 2; k++) {
            all = fread(level, 4, SIDE * SIDE, more) == SIDE * SIDE;
            if (all) { smaller(level); memcpy(m->pictures.at + (size_t)(h.pictures + 3 + k) * WHOLE * 4, level, (size_t)WHOLE * 4); }
        }
        if (all) m->void_at = (int)h.pictures + 3;
    }
    fclose(f);
    if (more) fclose(more);
    free(v); free(index); free(level);
    if (ok) LOGI("own body of %s: %u vertices, %u triangles (%u of the arms, %u of light, %u of the sword), %u pictures", m->role, m->vertices, m->indices / 3, m->arms / 3, m->over / 3, m->sword / 3, h.pictures);
    else LOGW("own body: %s is not a sound body, the game's own stays", m->path);
    return ok;
}

// ---- who plays: the emulator answers at once when it is somebody else than we think, or after some seconds ----
int net_local_http_get(const char *url, char **body, size_t *len);
static bool settle(own_body *m) {  // where our shader finds what it needs of this body
    if (!read_body(m)) return false;
    VkDescriptorBufferInfo b[2] = { { g_actors.b, 0, VK_WHOLE_SIZE }, { m->pictures.b, 0, VK_WHOLE_SIZE } };
    VkWriteDescriptorSet w[2];
    for (uint32_t i = 0; i < 2; i++) w[i] = (VkWriteDescriptorSet){ VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET, .dstSet = m->set, .dstBinding = i, .descriptorCount = 1, .descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, .pBufferInfo = &b[i] };
    VKF(UpdateDescriptorSets)(g_dev, 2, w, 0, NULL);
    InterlockedExchange(&m->ready, 1);
    return true;
}
static DWORD WINAPI reading(void *p) {  // each body once, when it is wanted; until then, and without a sound file, the game's own is there
    bool tried[BODIES] = { false };
    for (int left = g_count; left;) {
        LONG wanted[2 + BODIES] = { g_page, g_mine };
        for (int i = 0; i < BODIES; i++) wanted[2 + i] = g_wanted[i] ? i + 1 : 0;
        bool did = false;
        for (int i = 0; i < 2 + BODIES; i++) if (wanted[i] && !tried[wanted[i] - 1]) { tried[wanted[i] - 1] = did = true; left--; settle(&g_bodies[wanted[i] - 1]); settle(&g_shields[wanted[i] - 1]); settle(&g_guns[wanted[i] - 1]); settle(&g_helds[wanted[i] - 1]); settle(&g_knife[wanted[i] - 1]); settle(&g_supers[wanted[i] - 1]); make_swarm(&g_swarms[wanted[i] - 1]); make_threads(&g_swarms[wanted[i] - 1]); make_on_him(&g_swarms[wanted[i] - 1], &g_supers[wanted[i] - 1]); }
        if (!did) Sleep(50);
    }
    return 0;
}
static DWORD WINAPI work(void *p) {
    char role[32] = "";
    for (;;) {
        char url[96], *body = NULL;
        size_t n = 0;
        snprintf(url, sizeof url, "http://drloader.local/player-role?was=%s", role);
        bool ok = net_local_http_get(url, &body, &n) == 200 && n < sizeof role;
        char now[32] = "";
        if (ok) memcpy(now, body, n);
        free(body);
        for (char *c = now; *c; c++) if (!isalnum((unsigned char)*c) && *c != '-') *c = 0;
        if (strcmp(now, role)) LOGI("own body: the player is %s", *now ? now : "nobody");  // "h113-bare": without the helmet where he is; "-menu": on the character screen
        memcpy(role, now, sizeof role);
        InterlockedExchange(&g_mine, place_of(role));
        InterlockedExchange(&g_in_super, strstr(role, "-super") != NULL);
        InterlockedExchange(&g_bare_there, strstr(role, "-bare") != NULL);
        InterlockedExchange(&g_bare_here, strstr(role, "-menu") != NULL);
        if (!ok) Sleep(2000);
    }
}
// Light laid over the rest changes two of the five pictures: that takes a feature which the game may not ask for
void own_body_features(VkPhysicalDevice pd, VkInstance inst, PFN_vkGetInstanceProcAddr gipa, VkDeviceCreateInfo *c) {
    static VkPhysicalDeviceFeatures f;
    if (!own_body_on()) return;
    VkPhysicalDeviceFeatures has;
    ((PFN_vkGetPhysicalDeviceFeatures)gipa(inst, "vkGetPhysicalDeviceFeatures"))(pd, &has);
    g_blends = has.independentBlend;
    if (!g_blends) { LOGW("own body: this GPU cannot lay light over the body"); return; }
    for (VkBaseOutStructure *p = (VkBaseOutStructure *)c->pNext; p; p = p->pNext)
        if (p->sType == VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2) { ((VkPhysicalDeviceFeatures2 *)p)->features.independentBlend = VK_TRUE; return; }  // the game's own list, for this call
    if (c->pEnabledFeatures) f = *c->pEnabledFeatures;
    f.independentBlend = VK_TRUE;
    c->pEnabledFeatures = &f;
}
void own_body_device(VkPhysicalDevice pd, VkDevice dev, VkInstance inst, PFN_vkGetInstanceProcAddr gipa, PFN_vkGetDeviceProcAddr gdpa) {
    if (!own_body_on() || g_dev) return;
    ((PFN_vkGetPhysicalDeviceMemoryProperties)gipa(inst, "vkGetPhysicalDeviceMemoryProperties"))(pd, &g_memory);
    VkPhysicalDeviceProperties props;
    ((PFN_vkGetPhysicalDeviceProperties)gipa(inst, "vkGetPhysicalDeviceProperties"))(pd, &props);
    if (props.limits.maxStorageBufferRange < 64u * WHOLE * 4) { LOGW("own body: this GPU cannot read so much at once, the game's own stays"); return; }
    g_gdpa = gdpa; g_dev = dev;
    VkShaderModuleCreateInfo v = { VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO, .codeSize = sizeof own_body_vert, .pCode = own_body_vert }, f = v;
    f.codeSize = sizeof own_body_frag; f.pCode = own_body_frag;
    VkDescriptorSetLayoutBinding b[2] = { { 0, VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 1, VK_SHADER_STAGE_VERTEX_BIT | VK_SHADER_STAGE_FRAGMENT_BIT, NULL }, { 1, VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 1, VK_SHADER_STAGE_FRAGMENT_BIT, NULL } };
    VkDescriptorSetLayoutCreateInfo s = { VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO, .bindingCount = 2, .pBindings = b };
    VkPipelineLayoutCreateInfo l = { VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO, .setLayoutCount = 1, .pSetLayouts = &g_set_layout };
    VkDescriptorPoolSize size = { VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 12 * BODIES };
    VkDescriptorPoolCreateInfo p = { VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO, .maxSets = 6 * BODIES, .poolSizeCount = 1, .pPoolSizes = &size };
    VkDescriptorPool pool = VK_NULL_HANDLE;
    bool ok = !VKF(CreateShaderModule)(dev, &v, NULL, &g_vert) && !VKF(CreateShaderModule)(dev, &f, NULL, &g_frag) && !VKF(CreateDescriptorSetLayout)(dev, &s, NULL, &g_set_layout)
        && !VKF(CreatePipelineLayout)(dev, &l, NULL, &g_layout) && !VKF(CreateDescriptorPool)(dev, &p, NULL, &pool);
    VkDescriptorSetAllocateInfo a = { VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO, .descriptorPool = pool, .descriptorSetCount = 1, .pSetLayouts = &g_set_layout };
    for (int i = 0; i < g_count; i++) ok = ok && !VKF(AllocateDescriptorSets)(dev, &a, &g_bodies[i].set) && !VKF(AllocateDescriptorSets)(dev, &a, &g_shields[i].set) && !VKF(AllocateDescriptorSets)(dev, &a, &g_guns[i].set) && !VKF(AllocateDescriptorSets)(dev, &a, &g_helds[i].set) && !VKF(AllocateDescriptorSets)(dev, &a, &g_knife[i].set) && !VKF(AllocateDescriptorSets)(dev, &a, &g_supers[i].set);
    ok = ok && host_buffer(&g_actors, ACTORS * ACTOR, VK_BUFFER_USAGE_STORAGE_BUFFER_BIT);
    HANDLE r = ok ? CreateThread(NULL, 0, reading, NULL, 0, NULL) : NULL, t = r ? CreateThread(NULL, 0, work, NULL, 0, NULL) : NULL;
    if (t) { own_clip_start(); own_knives_start(); own_threads_start(); own_others_start(); }
    if (r) CloseHandle(r);
    if (t) CloseHandle(t);
    else { LOGW("own body: Vulkan refuses it, the game's own stays"); g_layout = VK_NULL_HANDLE; }
}
static void swarm_time(void) {  // it begins with super.dat, or with the Super if that is known first
    static LONGLONG began;
    static LONG was;
    const LONG place_ = g_mine, in = g_in_super, rises = in && !was;
    was = in;
    if (!place_ || !g_swarms[place_ - 1].there) { InterlockedExchange(&g_swarm_at, -1); began = 0; return; }
    const double plays = own_clip_plays(g_bodies[place_ - 1].role, "super");
    const LONGLONG now = (LONGLONG)GetTickCount64();
    const LONG long_ = (LONG)(g_swarms[place_ - 1].gone * 1000);
    if (began && now - began > long_ && plays < 0) began = 0;
    if (!began && (rises || plays >= 0)) began = now - (LONGLONG)(fmax(0, plays) * 1000);
    InterlockedExchange(&g_swarm_at, began && now - began <= long_ ? (LONG)(now - began) : -1);
}
static bool hidden_yet(LONG place_) {  // he changes his form inside the swarm, where nobody sees it
    const LONG at = g_swarm_at;
    return at >= 0 && g_swarms[place_ - 1].indices && at < g_swarms[place_ - 1].closed * 1000;
}
static void holds_time(void) {
    static LONGLONG began, left;
    const LONG place_ = g_mine;
    const LONGLONG now = (LONGLONG)GetTickCount64();
    if (!place_ || !g_swarms[place_ - 1].arm_indices) { InterlockedExchange(&g_holds, 0); began = left = 0; return; }
    if (g_in_super && !hidden_yet(place_)) { if (!began || left) began = now; left = 0; }
    else if (began && !left) left = now;
    const LONG gone = left ? (LONG)(now - left) * 2 : 0;
    if (gone >= 1000) began = left = 0;
    InterlockedExchange(&g_holds_at, began ? (LONG)(now - began) : -1);
    InterlockedExchange(&g_holds, began ? 1000 - gone : 0);
}
void own_body_frame(void) {
    if (!g_actors.at) return;
    swarm_time();
    holds_time();
    if (g_frame % 8 == 0) {
        char role[NAME + 2] = "";
        FILE *f = fopen(g_preview_path, "rb");
        const bool four = f && fread(role, 1, NAME + 1, f) == NAME;
        if (f) fclose(f);
        const LONG selected = four ? place_of(role) : 0;
        InterlockedExchange(&g_staged, four && !memcmp(role, "film", NAME));  // hotfix.osiris_mark
        if (selected && selected != g_page) g_preview_started = GetTickCount64();
        InterlockedExchange(&g_page, selected);
    }
    InterlockedIncrement(&g_frame);
    InterlockedExchange(&g_like_him, InterlockedExchange(&g_like_him_now, 0));
    AcquireSRWLockExclusive(&g_nearest_lock);
    g_nearest = g_nearest_now; g_nearest_now = 1e9f;
    ReleaseSRWLockExclusive(&g_nearest_lock);
}

// ---- the pipelines ----
uint32_t own_body_shader(const VkShaderModuleCreateInfo *ci) {
    uint32_t h = 2166136261u;
    for (size_t k = 0; k < ci->codeSize / 4; k++) h = (h ^ ci->pCode[k]) * 16777619u;
    return h;
}
void own_body_pipeline(VkDevice d, const VkGraphicsPipelineCreateInfo *ci, look *l) {
    static const uint32_t stride[STREAMS] = { 24, 16, 8 };
    if (ci->pColorBlendState) l->colors = ci->pColorBlendState->attachmentCount;
    const VkPipelineVertexInputStateCreateInfo *in = ci->pVertexInputState;
    for (uint32_t i = 0; in && i < in->vertexBindingDescriptionCount; i++) {
        const VkVertexInputBindingDescription *b = &in->pVertexBindingDescriptions[i];
        if (!i) l->stride = b->stride;
        l->streams |= b->binding < STREAMS && b->stride == stride[b->binding] && b->inputRate == VK_VERTEX_INPUT_RATE_VERTEX ? 1u << b->binding : 1u << 31;
    }
    l->culls = ci->pRasterizationState && ci->pRasterizationState->cullMode != VK_CULL_MODE_NONE;
    if (!g_layout || d != g_dev || !(((l->vertex == SKIN || l->vertex == SKIN_NEAR) && l->fragment == SKIN_COLOUR) || (l->vertex == BLADE && l->fragment == BLADE_COLOUR) || (l->vertex == SHIELD && l->fragment == SHIELD_COLOUR) || (l->vertex == SHIELD_GOES && l->fragment == SHIELD_GOES_COLOUR) || (l->fragment == FORMS_COLOUR && l->streams == 7)) || l->colors != 5 || !ci->pRasterizationState) return;
    const VkPipelineShaderStageCreateInfo stages[2] = {
        { VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, .stage = VK_SHADER_STAGE_VERTEX_BIT, .module = g_vert, .pName = "main" },
        { VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, .stage = VK_SHADER_STAGE_FRAGMENT_BIT, .module = g_frag, .pName = "main" } };
    const VkVertexInputBindingDescription b = { 0, sizeof(vertex), VK_VERTEX_INPUT_RATE_VERTEX };
    const VkVertexInputAttributeDescription a[6] = { { 0, 0, VK_FORMAT_R32G32B32_SFLOAT, 0 }, { 1, 0, VK_FORMAT_R32G32B32_SFLOAT, 12 }, { 2, 0, VK_FORMAT_R32G32_SFLOAT, 24 },
        { 3, 0, VK_FORMAT_R8G8B8A8_UINT, 32 }, { 4, 0, VK_FORMAT_R8G8B8A8_UNORM, 36 }, { 5, 0, VK_FORMAT_R32_UINT, 40 } };
    const VkPipelineVertexInputStateCreateInfo vi = { VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO, .vertexBindingDescriptionCount = 1, .pVertexBindingDescriptions = &b,
        .vertexAttributeDescriptionCount = 6, .pVertexAttributeDescriptions = a };
    VkPipelineRasterizationStateCreateInfo r = *ci->pRasterizationState;
    r.cullMode = VK_CULL_MODE_NONE;
    VkGraphicsPipelineCreateInfo c = *ci;
    c.flags = 0; c.stageCount = 2; c.pStages = stages; c.pVertexInputState = &vi; c.pRasterizationState = &r; c.layout = g_layout; c.basePipelineHandle = VK_NULL_HANDLE; c.basePipelineIndex = -1;
    if (VKF(CreateGraphicsPipelines)(d, VK_NULL_HANDLE, 1, &c, NULL, &l->ours)) l->ours = VK_NULL_HANDLE;
    // The same for what is only light: over the light and the colour that are there, and nothing else of the picture changes
    if (!g_blends || !ci->pDepthStencilState) return;
    VkPipelineColorBlendAttachmentState m[5];
    for (int i = 0; i < 5; i++) m[i] = (VkPipelineColorBlendAttachmentState){ .blendEnable = i == 0 || i == 2, .srcColorBlendFactor = VK_BLEND_FACTOR_ONE, .dstColorBlendFactor = VK_BLEND_FACTOR_ONE_MINUS_SRC_ALPHA,
        .srcAlphaBlendFactor = VK_BLEND_FACTOR_ZERO, .dstAlphaBlendFactor = VK_BLEND_FACTOR_ONE, .colorWriteMask = i == 0 || i == 2 ? 7 : 0 };
    VkPipelineColorBlendStateCreateInfo mix = *ci->pColorBlendState;
    VkPipelineDepthStencilStateCreateInfo deep = *ci->pDepthStencilState;
    mix.logicOpEnable = VK_FALSE; mix.pAttachments = m; deep.depthWriteEnable = VK_FALSE;
    // No mark either: in first person the world comes after the arms and stays out of what is marked, which would leave a hole of the sky's colour
    deep.front.passOp = deep.front.failOp = deep.front.depthFailOp = deep.back.passOp = deep.back.failOp = deep.back.depthFailOp = VK_STENCIL_OP_KEEP;
    c.pColorBlendState = &mix; c.pDepthStencilState = &deep;
    if (VKF(CreateGraphicsPipelines)(d, VK_NULL_HANDLE, 1, &c, NULL, &l->over)) l->over = VK_NULL_HANDLE;
}

// ---- the draws ----
static const float *constants(const bound_now *b, size_t n) {
    const slot_info *s = &b->set.s[0];
    if (!b->have_set || !s->buffer || s->range != n) return NULL;
    return follow_read(s->buffer, s->offset + ((b->set.dynamic & 1) && b->s[0].n ? b->s[0].dynamic[0] : 0), n);
}
// The light that the game gives to its own body, for ours. False: it is not known, and the game's own is drawn
static bool light(const bound_now *b, float *o) {
    const slot_info *s = &b->skin.s[0];
    if (!b->s[1].set || !s->buffer || (s->range != VK_WHOLE_SIZE && s->range < LIGHT_CONSTANTS)) return false;
    const float *u = follow_read(s->buffer, s->offset + ((b->skin.dynamic & 1) && b->s[1].n ? b->s[1].dynamic[0] : 0), LIGHT_CONSTANTS);
    if (u) memcpy(o + LIGHT, u, LIGHT_CONSTANTS);
    return u != NULL;
}
static void put_back(VkCommandBuffer cb, const bound_now *b) {
    VKF(CmdBindPipeline)(cb, VK_PIPELINE_BIND_POINT_GRAPHICS, b->pipe);
    for (uint32_t i = 0; i < BOUND_SETS; i++) if (b->s[i].set && b->s[i].layout == b->s[0].layout)
        VKF(CmdBindDescriptorSets)(cb, VK_PIPELINE_BIND_POINT_GRAPHICS, b->s[i].layout, i, 1, &b->s[i].set, b->s[i].n, b->s[i].dynamic);
}
static void vertices_back(VkCommandBuffer cb, const bound_now *b, uint32_t streams) {
    for (uint32_t i = 0; i < STREAMS; i++) if ((streams >> i & 1) && b->vertices[i]) VKF(CmdBindVertexBuffers)(cb, i, 1, &b->vertices[i], &b->vertices_at[i]);
    VKF(CmdBindIndexBuffer)(cb, b->indices, b->indices_at, b->type);
}
static float *actor(uint32_t *slot) { *slot = (uint32_t)InterlockedIncrement(&g_slot) % ACTORS; float *o = (float *)(g_actors.at + *slot * ACTOR); o[31] = o[AURA_ROW] = o[AURA_ROW + 2] = 0; return o; }
// n solid indices, and as many as over of light from light on
static void draw(const own_body *m, VkCommandBuffer cb, const bound_now *b, uint32_t slot, uint32_t first, uint32_t n, uint32_t light, uint32_t over, bool blade) {
    const VkDeviceSize zero = 0;
    ((float *)(g_actors.at + slot * ACTOR))[CLOCK] = (float)(GetTickCount64() % 20000) / 1000;  // what moves in the glass is back where it was after 20 s
    float *glass = (float *)(g_actors.at + slot * ACTOR) + AURA_ROW + 2;  // bracer() in own_body.frag
    glass[0] = g_swarms[nth(m)].there ? g_swarms[nth(m)].bracer : 0;
    glass[1] = (float)(GetTickCount64() % 3600000) / 1000;  // its nanites do not come back to where they were: once in an hour they jump
    VKF(CmdBindPipeline)(cb, VK_PIPELINE_BIND_POINT_GRAPHICS, b->l.ours);
    VKF(CmdBindDescriptorSets)(cb, VK_PIPELINE_BIND_POINT_GRAPHICS, g_layout, 0, 1, &m->set, 0, NULL);
    VKF(CmdBindVertexBuffers)(cb, 0, 1, &m->mesh.b, &zero);
    VKF(CmdBindIndexBuffer)(cb, m->mesh.b, m->at_indices, VK_INDEX_TYPE_UINT32);
    VKF(CmdDrawIndexed)(cb, n, 1, first, 0, slot);
    if (blade && m->held_indices) {
        VKF(CmdBindVertexBuffers)(cb, 0, 1, &m->held.b, &zero);
        VKF(CmdBindIndexBuffer)(cb, m->held.b, m->held_at, VK_INDEX_TYPE_UINT32);
        VKF(CmdDrawIndexed)(cb, m->held_indices, 1, 0, 0, slot);
    }
    if (over && b->l.over) {
        VKF(CmdBindPipeline)(cb, VK_PIPELINE_BIND_POINT_GRAPHICS, b->l.over);
        VKF(CmdBindVertexBuffers)(cb, 0, 1, &m->mesh.b, &zero);
        VKF(CmdBindIndexBuffer)(cb, m->mesh.b, m->at_indices, VK_INDEX_TYPE_UINT32);
        VKF(CmdDrawIndexed)(cb, over, 1, light, 0, slot);
    }
    put_back(cb, b);
    vertices_back(cb, b, 1);
}
static void draw_swarm(const own_body *m, const bound_now *b, uint32_t slot) {  // with the bones of the body that was just drawn
    const swarm *s = &g_swarms[nth(m)];
    const LONG at = g_swarm_at;
    const VkDeviceSize zero = 0;
    if (at < 0 || !s->indices) return;
    uint32_t next;
    float *o = actor(&next);
    memcpy(o, g_actors.at + slot * ACTOR, ACTOR);
    const float rows[16] = { at / 1000.f, s->closed, s->bursts, s->gone, s->wide, s->high, s->size, s->bright, s->colour[0], s->colour[1], s->colour[2], 0, s->second[0], s->second[1], s->second[2], s->share };
    memcpy(o + SWARM_ROWS, rows, sizeof rows);
    VKF(CmdBindPipeline)(b->cb, VK_PIPELINE_BIND_POINT_GRAPHICS, b->l.ours);
    VKF(CmdBindDescriptorSets)(b->cb, VK_PIPELINE_BIND_POINT_GRAPHICS, g_layout, 0, 1, &m->set, 0, NULL);
    VKF(CmdBindVertexBuffers)(b->cb, 0, 1, &s->mesh.b, &zero);
    VKF(CmdDraw)(b->cb, s->indices, 1, 0, next);
    if (s->airy && b->l.over) {
        VKF(CmdBindPipeline)(b->cb, VK_PIPELINE_BIND_POINT_GRAPHICS, b->l.over);
        VKF(CmdDraw)(b->cb, s->airy, 1, s->indices, next);
    }
    put_back(b->cb, b);
    vertices_back(b->cb, b, 1);
}
// The Void on him and the nanites of his arm, with the bones of the body that was just drawn. near_: in first person, where there are only his arms
static void draw_on_him(const own_body *m, const bound_now *b, uint32_t slot, bool near_) {
    const swarm *s = &g_swarms[nth(m)];
    const float much = g_holds / 1000.f, t = g_holds_at / 1000.f;
    const VkDeviceSize zero = 0;
    if (much <= 0 || t < 0 || !s->arm_indices) return;
    uint32_t next;
    float *o = actor(&next);
    memcpy(o, g_actors.at + slot * ACTOR, ACTOR);
    const float rows[24] = { t, s->closed, s->bursts, s->gone, s->wide, s->high, s->size, s->bright, s->colour[0], s->colour[1], s->colour[2], 0, s->second[0], s->second[1], s->second[2], s->share,
        s->aura * much * fminf(1, t / .6f), near_, 0, 0, t, much, 0, 0 };
    memcpy(o + SWARM_ROWS, rows, sizeof rows);
    VKF(CmdBindDescriptorSets)(b->cb, VK_PIPELINE_BIND_POINT_GRAPHICS, g_layout, 0, 1, &m->set, 0, NULL);
    VKF(CmdBindPipeline)(b->cb, VK_PIPELINE_BIND_POINT_GRAPHICS, b->l.ours);
    VKF(CmdBindVertexBuffers)(b->cb, 0, 1, &s->on_him.b, &zero);
    VKF(CmdDraw)(b->cb, s->arm_indices, 1, 0, next);
    if (b->l.over) {
        VKF(CmdBindPipeline)(b->cb, VK_PIPELINE_BIND_POINT_GRAPHICS, b->l.over);
        VKF(CmdDraw)(b->cb, s->arm_airy, 1, s->arm_indices, next);
        if (s->aura > 0) {
            VKF(CmdBindVertexBuffers)(b->cb, 0, 1, &m->mesh.b, &zero);
            VKF(CmdBindIndexBuffer)(b->cb, m->mesh.b, m->at_indices, VK_INDEX_TYPE_UINT32);
            VKF(CmdDrawIndexed)(b->cb, near_ ? m->arms : solid(m, g_bare_there), 1, near_ ? m->indices : from(m, g_bare_there), 0, next);
        }
    }
    put_back(b->cb, b);
    vertices_back(b->cb, b, 1);
}
// The gun of his Super, or NULL: as long as he has the stance of it. The game has no model for that weapon then (roster.armed)
static const own_body *gun(const own_body *m) {
    const own_body *g = &g_guns[nth(m)];
    return g->ready && own_clip_holds(m->role) >= 0 ? g : NULL;
}
// In first person the hand is as the game holds its guns, a little (20 degrees) turned from that of the clips, for which the gun was placed: around its
// handle until the barrel points where he looks. Before the bone of the right hand, measured while he stands
#define IN_HAND .78  // seconds: until then the game still has his own gun in that hand (abilities.DRAWN). In third person it is gone with the clip
enum { RIGHT_HAND = 25 };
static const float g_near_grip[12] = { 0.88830f, 0.45771f, 0.03775f, -0.42872f, -0.45468f, 0.86486f, 0.21280f, 0.40656f, 0.06475f, -0.20619f, 0.97637f, 0.18484f };
static void draw_gun(const own_body *m, const bound_now *b, uint32_t slot) {  // with the bones of the body that was just drawn
    const own_body *g = gun(m);
    if (g) draw(g, b->cb, b, slot, 0, g->solid, g->light, g->over, false);
}
// The body that the camera follows is the nearest one; the others are of other players and of people. For a Super the camera goes away from him, too
// fast or too far for that: then it is the one that is where he was in the last picture. If the two do not agree for longer, the nearest one is right
static bool followed(const float *u) {
    static LONG there_frame = -9;  // when somebody was where he had been
    static ULONGLONG agreed;
    const float x = u[1575] - u[4], y = u[1579] - u[5], z = u[1583] - u[6], d = sqrtf(x * x + y * y + z * z);
    AcquireSRWLockShared(&g_last_lock);
    const float a = u[1575] - g_last.at[0], b = u[1579] - g_last.at[1], c = u[1583] - g_last.at[2];
    const bool there = g_frame - g_last.frame <= 2 && a * a + b * b + c * c < 1.5f * 1.5f;
    ReleaseSRWLockShared(&g_last_lock);
    AcquireSRWLockExclusive(&g_nearest_lock);
    if (d < g_nearest_now) g_nearest_now = d;
    const bool nearest = d < 9 && d <= g_nearest + .5f;
    const ULONGLONG now = GetTickCount64();
    if (there) there_frame = g_frame;
    if (there && nearest) agreed = now;
    const bool yes = g_frame - there_frame <= 1 && now - agreed < 2000 ? there : nearest;
    ReleaseSRWLockExclusive(&g_nearest_lock);
    return yes;
}
// Whose body is drawn at this place (3x4): the player's (mine), that of another one with a body of his own (number: who), or NULL for one that the game keeps
static const own_body *whose(const own_body *mine, const float *place, long *number) {
    const float at[3] = { place[3], place[7], place[11] };
    char role[OTHERS_ROLE + 1];
    *number = -1;
    const int is = own_others_who(at, g_frame, role, number);
    if (is == WHO_ME || is == WHO_UNKNOWN) { *number = -1; return is == WHO_ME ? mine : NULL; }
    const LONG n = is == WHO_OTHER ? place_of(role) : 0;
    if (n) InterlockedExchange(&g_wanted[n - 1], 1);
    if (!body(n)) *number = -1;
    return body(n);
}
static bool knows(const float *place) {  // whether the emulator says who that is
    const float at[3] = { place[3], place[7], place[11] };
    return own_others_who(at, g_frame, NULL, NULL) != WHO_UNKNOWN;
}
static void remember(const float *o) {
    AcquireSRWLockExclusive(&g_last_lock);
    g_last.frame = g_frame;
    for (int i = 0; i < 3; i++) g_last.at[i] = o[19 + 4 * i];
    memcpy(g_last.light, o + LIGHT, sizeof g_last.light);
    ReleaseSRWLockExclusive(&g_last_lock);
}
static void times(const float *a, const float *b, float *o) {  // first b, then a
    for (int i = 0; i < 3; i++) for (int k = 0; k < 4; k++) o[4 * i + k] = a[4 * i] * b[k] + a[4 * i + 1] * b[4 + k] + a[4 * i + 2] * b[8 + k] + (k == 3 ? a[4 * i + 3] : 0);
}
// spine: the upper back of the game's body, or NULL in first person, where it is not known: then it is as at rest. world: his 3x4
static void behind(const float *world, const float *spine) {
    static const float none[12] = { -1, 0, 0, 0, 0, 1, 0, 0, 0, 0, -1, 0 };  // the body at rest looks the other way than the game's bodies
    float a[12], b[12];
    times(spine ? spine : none, g_on_back, a); times(world, a, b);
    AcquireSRWLockExclusive(&g_last_lock);
    g_behind.frame = g_frame; g_behind.arms = !spine;
    memcpy(g_behind.at, b, sizeof b);
    ReleaseSRWLockExclusive(&g_last_lock);
}
// First person: two draws, in any order, whose bones come together in ours
// The threads from his hands go over the world, and in first person that comes after his arms: they wait for the end of the pass, with the bones of the body that was just drawn
static _Thread_local struct { VkCommandBuffer cb; LONG frame; uint32_t slot[4]; bool there[4]; const own_body *m; VkPipeline ours, over; VkViewport view; bool viewed; } g_wait;
// The claw of his blow (blows in own_body.vert). The rows of the bones are of no use to it, so they have where his hand and the point of the claw were, the last
// of them first: as the clip has it at those times, moved to where his hand is now. So it is as round with few pictures a second as with many
enum { BLOW = 2, DART = 3, PAST = 24, FOREARM = 21, RIGHT_ARM = 25 };
#define PAST_SECONDS .10
#define PAST_ENDS .05  // seconds after the blow: then the last moments stay as they are, and with them the scratches in the air
#define CLAW 1.5f  // metres from his hand to its point
#define FLIES 7.f  // metres that the scratches in the air go on ahead, so that one sees how far a blow reaches ("reach" in character.json). Ours
static const float g_blow_lands[5] = { .24f, .24f, .20f, .23f, .27f };  // seconds: when the arm is out, in the clips that docs/antonio.md is about; as "hits" in character.json
static struct { double at; int which; } g_struck[4];  // his last blows, when they landed: what they leave on an enemy (threads_wait)
static unsigned g_strikes;
static bool blow_waits(const own_body *m, const swarm *s, uint32_t slot) {
    double since, length;
    const int which = s->blow_indices ? own_clip_blow(m->role, &since, &length) : 0;
    if (!which) return false;
    float *o = actor(&g_wait.slot[BLOW]), now[2][3], rest[2][3];
    memcpy(o, g_actors.at + slot * ACTOR, ACTOR);
    // The joints at rest in every clip of ours: those of Tan-2
    static const float joints[2][3] = { { .324f, 1.274f, -.077f }, { .392f, 1.156f, -.292f } };
    for (int k = 0; k < 2; k++) {
        const float *b = o + 32 + 12 * (k ? RIGHT_ARM : FOREARM);
        for (int i = 0; i < 3; i++) rest[k][i] = b[4 * i] * joints[k][0] + b[4 * i + 1] * joints[k][1] + b[4 * i + 2] * joints[k][2] + b[4 * i + 3];
        for (int i = 0; i < 3; i++) now[k][i] = o[16 + 4 * i] * rest[k][0] + o[17 + 4 * i] * rest[k][1] + o[18 + 4 * i] * rest[k][2] + o[19 + 4 * i];
    }
    float clip[2][3], past[PAST][8], ahead[3], len = 0;
    if (!own_clip_blow_arm(since, clip[0], clip[1])) return false;
    for (int i = 0; i < 3; i++) { ahead[i] = now[1][i] - now[0][i]; len += ahead[i] * ahead[i]; }
    len = sqrtf(len);
    if (!(len > .01f)) return false;
    for (int n = 0; n < PAST; n++) {
        float was[2][3], way[3], l = 0;
        own_clip_blow_arm(fmax(0, fmin(since, g_blow_lands[which - 1] + PAST_ENDS) - n * PAST_SECONDS / (PAST - 1)), was[0], was[1]);
        for (int i = 0; i < 3; i++) { way[i] = was[1][i] - was[0][i]; l += way[i] * way[i]; }
        l = fmaxf(sqrtf(l), .01f);
        for (int i = 0; i < 3; i++) {
            const float *w = o + 16 + 4 * i;
            past[n][i] = now[1][i];
            past[n][4 + i] = 0;
            for (int k = 0; k < 3; k++) { past[n][i] += w[k] * (was[1][k] - clip[1][k]); past[n][4 + i] += w[k] * way[k] / l; }
        }
        past[n][3] = past[n][7] = 0;
    }
    memcpy(o + 32, past, sizeof past);
    const float *palm = o + 32 + 12 * RIGHT_ARM;  // not one of those that were written over
    memset(o + SWARM_ROWS, 0, 12 * 4 * sizeof *o);
    const float lands = g_blow_lands[which - 1], rows[16] = { (float)(GetTickCount64() % 1000000) / 1000, BLOW, (float)m->void_at, (float)which, (float)since, lands, s->size, s->bright, s->colour[0], s->colour[1], s->colour[2], CLAW,
        s->second[0], s->second[1], s->second[2], s->share };
    memcpy(o + SWARM_ROWS, rows, sizeof rows);
    float *more = o + SWARM_ROWS + 6 * 4;
    for (int i = 0; i < 3; i++) {
        more[i] = now[1][i];
        more[4 + i] = ahead[i] / len;
        more[8 + i] = 0;  // the way from the small finger to the first one at rest, turned with the hand
        for (int k = 0; k < 3; k++) more[8 + i] += o[16 + 4 * i + k] * (palm[4 * k] * -.36f + palm[4 * k + 1] * .68f + palm[4 * k + 2] * -.64f);
    }
    more[3] = (float)length;
    more[7] = FLIES;
    // The talons stand side by side across the way that the arm swings, or they would not tear: that is what its way before the blow and at it are both square to
    float arm[2][2][3], way[2][3], across[3];
    for (int k = 0; k < 2; k++) {
        own_clip_blow_arm(fmax(0, lands - (k ? -.005 : .045)), arm[k][0], arm[k][1]);
        for (int i = 0; i < 3; i++) way[k][i] = arm[k][1][i] - arm[k][0][i];
    }
    for (int i = 0; i < 3; i++) across[i] = way[0][(i + 1) % 3] * way[1][(i + 2) % 3] - way[0][(i + 2) % 3] * way[1][(i + 1) % 3];
    for (int i = 0; i < 3; i++) { more[12 + i] = 0; for (int k = 0; k < 3; k++) more[12 + i] += o[16 + 4 * i + k] * across[k]; }
    const double landed = GetTickCount64() / 1000. - since + lands;
    if (since >= lands && fabs(landed - g_struck[g_strikes % 4].at) > .15) { g_strikes++; g_struck[g_strikes % 4].at = landed; g_struck[g_strikes % 4].which = which; }
    return true;
}
// The nanites that fly from his gauntlet (darts in own_body.vert). Here, too, rows of bones are of no use and have where each begins, where it ends and how old it is
static bool darts_wait(const own_body *m, const swarm *s, uint32_t slot) {
    static const float gauntlet[3] = { .366f, 1.201f, -.210f };  // at rest, on his right forearm; its bone is FOREARM
    const float *from = (const float *)(g_actors.at + slot * ACTOR), *b = from + 32 + 12 * FOREARM;
    float his[3], arm[3];
    own_dart all_of[DARTS];
    if (!s->dart_indices) return false;
    for (int i = 0; i < 3; i++) his[i] = b[4 * i] * gauntlet[0] + b[4 * i + 1] * gauntlet[1] + b[4 * i + 2] * gauntlet[2] + b[4 * i + 3];
    for (int i = 0; i < 3; i++) arm[i] = from[16 + 4 * i] * his[0] + from[17 + 4 * i] * his[1] + from[18 + 4 * i] * his[2] + from[19 + 4 * i];
    if (!own_darts(m->role, arm, all_of)) return false;
    float *o = actor(&g_wait.slot[DART]);
    memcpy(o, from, ACTOR);
    memset(o + SWARM_ROWS, 0, 12 * 4 * sizeof *o);
    const float rows[16] = { (float)(GetTickCount64() % 1000000) / 1000, DART, (float)m->void_at, 0, 0, 0, s->size, s->bright, s->colour[0], s->colour[1], s->colour[2], 0, s->second[0], s->second[1], s->second[2], s->share };
    memcpy(o + SWARM_ROWS, rows, sizeof rows);
    for (int i = 0; i < DARTS; i++) {
        const own_dart *d = &all_of[i];
        const float its[12] = { d->from[0], d->from[1], d->from[2], d->takes, d->to[0], d->to[1], d->to[2], d->there, d->age, d->which, 0, 0 };
        if (d->there) memcpy(o + 32 + 12 * i, its, sizeof its); else memset(o + 32 + 12 * i, 0, sizeof its);
    }
    return true;
}
static void threads_wait(const own_body *m, const bound_now *b, uint32_t slot) {
    const swarm *s = &g_swarms[nth(m)];
    bool any = false;
    for (int kind = 0; kind < 2; kind++) {
        float to[THREADS][4], age[4] = { 0 }, gone[4] = { 0 };
        const bool there = (kind == THREAD_MARKS ? s->mark_indices : s->thread_indices) && own_threads(kind, m->role, to, age, gone);
        if (kind == 0) memset(g_wait.there, 0, sizeof g_wait.there);
        if (!(g_wait.there[kind] = there)) continue;
        float *o = actor(&g_wait.slot[kind]);
        memcpy(o, g_actors.at + slot * ACTOR, ACTOR);
        memset(o + SWARM_ROWS, 0, 12 * 4 * sizeof *o);
        const float rows[16] = { (float)(GetTickCount64() % 1000000) / 1000, (float)kind, (float)m->void_at, 0, 0, 0, s->size, s->bright, s->colour[0], s->colour[1], s->colour[2], 0, s->second[0], s->second[1], s->second[2], s->share };
        memcpy(o + SWARM_ROWS, rows, sizeof rows);
        memcpy(o + SWARM_ROWS + 6 * 4, to, sizeof to);
        memcpy(o + SWARM_ROWS + 9 * 4, age, sizeof age);
        memcpy(o + SWARM_ROWS + 10 * 4, gone, sizeof gone);
        if (kind == THREAD_MARKS) for (int who = 0; who < THREADS; who++) for (int n = 0; n < 4; n++)  // from a blow: then the claw has torn him
            if (g_struck[n].which && fabs(GetTickCount64() / 1000. - age[who] - g_struck[n].at) < .2) o[SWARM_ROWS + 11 * 4 + who] = (float)g_struck[n].which;
        any = true;
    }
    if ((g_wait.there[BLOW] = blow_waits(m, s, slot))) any = true;
    if ((g_wait.there[DART] = darts_wait(m, s, slot))) any = true;
    g_wait.m = any ? m : NULL;
    g_wait.cb = b->cb; g_wait.frame = g_frame; g_wait.ours = b->l.ours; g_wait.over = b->l.over; g_wait.view = b->view; g_wait.viewed = b->viewed;
}
void own_body_pass_ends(const bound_now *b) {
    if (!g_wait.m || g_wait.cb != b->cb) return;
    const own_body *m = g_wait.m;
    const swarm *s = &g_swarms[nth(m)];
    const VkDeviceSize zero = 0;
    g_wait.m = NULL;
    if (g_wait.frame != g_frame) return;
    if (g_wait.viewed) VKF(CmdSetViewport)(b->cb, 0, 1, &g_wait.view);
    for (int light = 0; light < (g_wait.over ? 2 : 1); light++) {  // all that is solid first
        VKF(CmdBindPipeline)(b->cb, VK_PIPELINE_BIND_POINT_GRAPHICS, light ? g_wait.over : g_wait.ours);
        VKF(CmdBindDescriptorSets)(b->cb, VK_PIPELINE_BIND_POINT_GRAPHICS, g_layout, 0, 1, &m->set, 0, NULL);
        for (int kind = 0; kind < 4; kind++) {
            if (!g_wait.there[kind]) continue;
            const uint32_t solid = kind == DART ? s->dart_indices : kind == BLOW ? s->blow_indices : kind == THREAD_MARKS ? s->mark_indices : s->thread_indices, airy = kind == DART ? s->dart_airy : kind == BLOW ? s->blow_airy : kind == THREAD_MARKS ? s->mark_airy : s->thread_airy;
            VKF(CmdBindVertexBuffers)(b->cb, 0, 1, kind == DART ? &s->darts.b : kind == BLOW ? &s->blows.b : kind == THREAD_MARKS ? &s->marks.b : &s->threads.b, &zero);
            VKF(CmdDraw)(b->cb, light ? airy : solid, 1, light ? solid : 0, g_wait.slot[kind]);
        }
    }
    put_back(b->cb, b);
    if (b->vertices[0]) VKF(CmdBindVertexBuffers)(b->cb, 0, 1, &b->vertices[0], &b->vertices_at[0]);
    if (b->viewed) VKF(CmdSetViewport)(b->cb, 0, 1, &b->view);
    static volatile LONG said[4];
    for (int kind = 0; kind < 4; kind++)
        if (g_wait.there[kind] && !InterlockedExchange(&said[kind], 1)) LOGI("own body of %s: %s", m->role, kind == DART ? "nanites that fly from his gauntlet" : kind == BLOW ? "the claw of his blow" : kind == THREAD_MARKS ? "nanites around whom he marked" : "threads from his hands");
}
// What he throws: in his hand until it leaves it, and on its way. slot: the actor of the body that was just drawn, or of the arms
static void draw_knives(const own_body *m, const bound_now *b, uint32_t slot, bool holds) {
    const own_body *held = &g_helds[nth(m)], *flies = &g_knife[nth(m)];
    const float *o = (const float *)(g_actors.at + slot * ACTOR), *bone = o + 32 + 12 * RIGHT_HAND;
    float ways[KNIVES_MOST][12], hand[3], his[3];
    int fly;
    if (!held->ready || !flies->ready) return;
    const double release = own_knives_release(m->role), plays = release < 0 ? -1 : own_clip_plays(m->role, "first");
    if (release < 0) return;
    const float *grip = ((const vertex *)held->mesh.at)->at;  // any corner of it: it is in the hand
    for (int i = 0; i < 3; i++) his[i] = bone[4 * i] * grip[0] + bone[4 * i + 1] * grip[1] + bone[4 * i + 2] * grip[2] + bone[4 * i + 3];
    for (int i = 0; i < 3; i++) hand[i] = o[16 + 4 * i] * his[0] + o[17 + 4 * i] * his[1] + o[18 + 4 * i] * his[2] + o[19 + 4 * i];
    const int n = own_knives(hand, ways, &fly);
    if (holds && !fly && plays >= 0 && plays < release) draw(held, b->cb, b, slot, 0, held->solid, held->light, held->over, false);
    for (int i = 0; i < n; i++) {
        uint32_t next;
        float *k = actor(&next);
        memcpy(k, o, ACTOR);
        memcpy(k + 16, ways[i], 48);
        memset(k + 32 + 12 * RIGHT_HAND, 0, 48);
        k[32 + 12 * RIGHT_HAND] = k[32 + 12 * RIGHT_HAND + 5] = k[32 + 12 * RIGHT_HAND + 10] = 1;
        draw(flies, b->cb, b, next, 0, flies->solid, flies->light, flies->over, false);
    }
}
static uint32_t place_at(VkDeviceSize range);
static bool of_body(uint32_t n);
// First person with arms of ours (own_clip_near): what the game has in its hands is not to be drawn, or comes up with them again. cam: the 4x4 of a draw
#define AT_HAND .9f  // metres from the eye. Ours
static volatile LONG g_near_frame = -9;  // the last picture with the arms in it
static void view_of(const float *cam, float (*to)[3]) {  // to the right, up and ahead
    for (int i = 0; i < 3; i++) {
        const float *r = cam + (i == 2 ? 12 : 4 * i), len = sqrtf(r[0] * r[0] + r[1] * r[1] + r[2] * r[2]);
        for (int k = 0; k < 3; k++) to[i][k] = r[k] / len;
    }
}
static float g_near_eye[3];  // where the eye was in it
// What shines on the gun and the glass of its sight are drawn apart, with one colour: the former has the constants of no other thing (6400 bytes: where its place is
// in them is not known), but as many indices as the piece of the gun that it lies on. lies: this piece is not drawn now
static bool near_shines(uint32_t n, bool lies) {
    static volatile struct { uint32_t n; LONG frame; } on[8];
    static volatile LONG next;
    for (int i = 0; i < 8; i++) if (on[i].n == n && g_frame - on[i].frame <= 2) { if (lies) on[i].frame = g_frame; return true; }
    if (lies) { const LONG i = InterlockedIncrement(&next) & 7; on[i].frame = g_frame; on[i].n = n; }
    return false;
}
static bool near_hides(const own_body *m, const bound_now *b, uint32_t n) {
    static struct { const float *at; float is[3]; } done[16];
    static int next;
    static SRWLOCK lock = SRWLOCK_INIT;
    if (!b->have_look || !b->have_set || (b->l.colors != 5 && b->l.colors != 1) || g_frame - g_near_frame > 60 || g_frame - g_last.frame <= 1 || of_body(n)) return false;
    float none[BONES][12], down = 0;
    const int is = own_clip_near(m->role, none, &down);
    if (is == NEAR_NONE) return false;
    const VkDeviceSize range = b->set.s[0].range;
    if (b->l.colors == 1) {
        if (near_shines(n, false)) return true;
        const float *c = range == SHADOW_CONSTANTS ? constants(b, range) : NULL;
        if (!c) return false;
        float away = 0;
        for (int i = 0; i < 3; i++) { const float d = c[place_at(range) + 3 + 4 * i] - g_near_eye[i]; away += d * d; }
        return away < AT_HAND * AT_HAND;
    }
    const uint32_t at = place_at(range), eye = range == CONSTANTS ? 4 : 0;
    float *u = at ? (float *)constants(b, range) : NULL;
    if (!u) return false;
    float *place = u + at, far_ = 0, to[3][3];
    for (int i = 0; i < 3; i++) { const float d = place[3 + 4 * i] - u[eye + i]; far_ += d * d; }
    if (!(far_ < AT_HAND * AT_HAND)) return false;
    near_shines(n, true);
    if (is != NEAR_BACK) return true;
    view_of(u + eye + 16, to);
    AcquireSRWLockExclusive(&lock);  // several draws share one place in memory: it is moved once
    bool did = false;
    for (int i = 0; i < 16; i++) did |= done[i].at == place && done[i].is[0] == place[3] && done[i].is[1] == place[7] && done[i].is[2] == place[11];
    if (!did) {
        for (int i = 0; i < 3; i++) done[next].is[i] = place[3 + 4 * i] -= to[1][i] * down;
        done[next].at = place; next = (next + 1) % 16;
    }
    ReleaseSRWLockExclusive(&lock);
    return false;
}
static bool arms(const own_body *m, const bound_now *b, uint32_t n) {
    static _Thread_local struct { LONG frame; VkCommandBuffer cb; int have; float hand[34][12], sleeve[10][12]; } t;
    const float *u = constants(b, CONSTANTS);
    if (!u) return false;
    if (t.frame != g_frame || t.cb != b->cb) { t.frame = g_frame; t.cb = b->cb; t.have = 0; }
    if (n == 17229) { memcpy(t.hand, u + 36, sizeof t.hand); t.have |= 1; }
    else { memcpy(t.sleeve, u + 36, sizeof t.sleeve); t.have |= 2; }
    if (t.have != 3) return true;
    t.have = 0;
    uint32_t slot;
    float *o = actor(&slot);
    memset(o, 0, ACTOR);
    memcpy(o, u + 20, 16 * 4); memcpy(o + 16, u + 1572, 12 * 4); memcpy(o + 28, u + 4, 3 * 4);
    for (int i = 0; i < 34; i++) memcpy(o + 32 + 12 * g_hand[i], t.hand[i], 48);
    for (int i = 0; i < 4; i++) memcpy(o + 32 + 12 * g_sleeve[i][0], t.sleeve[g_sleeve[i][1]], 48);
    behind(o + 16, NULL);
    if (!light(b, o)) return false;
    AcquireSRWLockExclusive(&g_last_lock);
    memcpy(g_last.light, o + LIGHT, sizeof g_last.light);
    ReleaseSRWLockExclusive(&g_last_lock);
    const uint32_t drawn = slot;
    float to[3][3], down = 0;
    InterlockedExchange(&g_near_frame, g_frame);
    memcpy(g_near_eye, o + 28, sizeof g_near_eye);
    const int is = own_clip_near(m->role, (float (*)[12])(o + 32), &down);
    if (is != NEAR_NONE) view_of(o, to);
    if (is == NEAR_OURS || is == NEAR_BARE) for (int i = 0; i < 3; i++) {
        float *row = o + 16 + 4 * i;
        row[0] = -to[0][i]; row[1] = to[1][i]; row[2] = to[2][i]; row[3] = o[28 + i] - to[1][i] * NEAR_EYE;
    }
    if (is == NEAR_BACK) for (int i = 0; i < 3; i++) o[19 + 4 * i] -= to[1][i] * down;
    if (is == NEAR_BARE) draw(m, b->cb, b, slot, 4 * m->indices, m->whole, 4 * m->indices + m->whole, m->whole_over, false);
    else draw(m, b->cb, b, slot, m->indices, m->arms, m->indices + m->arms, m->arms_over, false);
    draw_on_him(m, b, slot, true);
    threads_wait(m, b, drawn);
    const own_body *his_gun = &g_guns[nth(m)];
    if (is == NEAR_OURS && his_gun->ready) {
        float *his = actor(&slot);
        memcpy(his, o, ACTOR);
        memcpy(his + 32 + 12 * RIGHT_HAND, o + 32 + 12 * NEAR_GUN, 48);
        draw(his_gun, b->cb, b, slot, 0, his_gun->solid, his_gun->light, his_gun->over, false);
    } else if (is == NEAR_NONE && own_clip_holds(m->role) > IN_HAND && gun(m)) {  // an actor of its own: the arms are drawn from theirs later
        float *his = actor(&slot), *hand = his + 32 + 12 * RIGHT_HAND;
        memcpy(his, o, ACTOR);
        for (int i = 0; i < 3; i++) for (int k = 0; k < 4; k++) {
            const float *a = o + 32 + 12 * RIGHT_HAND + 4 * i, *c = g_near_grip + k;
            hand[4 * i + k] = a[0] * c[0] + a[1] * c[4] + a[2] * c[8] + (k == 3 ? a[3] : 0);
        }
        draw_gun(m, b, slot);
    }
    draw_knives(m, b, drawn, is == NEAR_BARE);
    return true;
}
// The body of the menus: true with the last of its three pieces, which come in any order, and then the bones are ours
static bool together(const bound_now *b, uint32_t n, const float *u, float bones[BONES][12]) {
    static _Thread_local struct { LONG frame; VkCommandBuffer cb; int have; float bones[3][50][12]; } t;
    int k = 0;
    while (k < 3 && g_stage_piece[k] != n) k++;
    if (k == 3) return false;
    if (t.frame != g_frame || t.cb != b->cb) { t.frame = g_frame; t.cb = b->cb; t.have = 0; }
    memcpy(t.bones[k], u + 20, sizeof t.bones[k]);
    t.have |= 1 << k;
    if (t.have != 7) return false;
    t.have = 0;
    for (int i = 0; i < BONES; i++) memcpy(bones[i], t.bones[g_stage[i][0]][g_stage[i][1]], 48);
    return true;
}
// On the two screens after an activity: he does what the game's body does there
static bool staged(const own_body *m, const bound_now *b, uint32_t n) {
    const look *l = &b->l;
    const bool piece = n == 15762 || n == 16899 || n == 17814 || n == 1152 || n == 4656 || n == 17982;  // the last one has her head and braids where there is no 28440
    if (!piece && n != 28440) return false;
    if (l->vertex == SHADE || l->vertex == 0x7f790f83) return true;  // shadows of a body that is not there would lie on ours
    if (l->fragment == OUTLINE_COLOUR || n == 28440) return true;  // her outline, her braids
    if (l->vertex != SKIN || !l->ours) return false;
    const float *u = constants(b, CONSTANTS);
    if (!u) return false;
    if (n == g_stage_piece[0]) InterlockedIncrement(&g_like_him_now);
    if (!followed(u) && g_like_him > 1) return false;  // alone he may be far away, or suddenly further than before
    float bones[BONES][12];
    if (!together(b, n, u, bones)) return true;
    uint32_t slot;
    float *o = actor(&slot);
    if (!light(b, o)) return false;
    memcpy(o, u + 1556, 28 * 4); memcpy(o + 28, u + 4, 3 * 4);
    memcpy(o + 32, bones, sizeof bones);
    remember(o);
    draw(m, b->cb, b, slot, from(m, g_bare_there), solid(m, g_bare_there), m->light, m->over, false);
    return true;
}
// With the game's own pipeline: the fire of the Super, and the shadow
static bool with_theirs(const own_body *m, const bound_now *b, VkDeviceSize skin, uint32_t first, uint32_t n) {
    const VkDeviceSize at[STREAMS] = { m->at_streams[0], m->at_streams[1], skin };
    if ((b->l.streams & 5) != 5 || b->l.streams >> STREAMS) return false;
    for (uint32_t i = 0; i < STREAMS; i++) if (b->l.streams >> i & 1) { if (!b->vertices[i]) return false; }
    for (uint32_t i = 0; i < STREAMS; i++) if (b->l.streams >> i & 1) VKF(CmdBindVertexBuffers)(b->cb, i, 1, &m->mesh.b, &at[i]);
    VKF(CmdBindIndexBuffer)(b->cb, m->mesh.b, m->at_indices, VK_INDEX_TYPE_UINT32);
    VKF(CmdDrawIndexed)(b->cb, n, 1, first, 0, 0);
    vertices_back(b->cb, b, b->l.streams);
    return true;
}
// The sword of the Super and of the film: his own, where the game has Tan-2's. That of another player's Tan-2 is not near our body
static bool sword(const own_body *m, const bound_now *b) {
    const look *l = &b->l;
    if (l->vertex != BLADE) {
        if (g_frame - g_sword_frame > 1) return false;
        if (l->fragment == OUTLINE_COLOUR) return true;
        return ((l->vertex == FIRE && l->fragment == FIRE_COLOUR) || (l->vertex == SHADE && l->fragment == SHADE_COLOUR)) && with_theirs(m, b, m->at_streams[2], m->light + m->over, m->sword);
    }
    const float *u = l->ours ? constants(b, BLADE_CONSTANTS) : NULL;
    if (!u) return false;
    uint32_t slot;
    float *o = actor(&slot), far_ = 0;
    memcpy(o, u + 1552, 28 * 4); memcpy(o + 28, u, 3 * 4); memcpy(o + 32, u + 16, 48);
    AcquireSRWLockShared(&g_last_lock);
    for (int i = 0; i < 3; i++) far_ += (o[19 + 4 * i] - g_last.at[i]) * (o[19 + 4 * i] - g_last.at[i]);
    const bool his = g_frame - g_last.frame <= 1 && far_ < 9;
    memcpy(o + LIGHT, g_last.light, sizeof g_last.light);
    ReleaseSRWLockShared(&g_last_lock);
    if (!his) return false;
    draw(m, b->cb, b, slot, m->light + m->over, m->sword, 0, 0, false);
    InterlockedExchange(&g_sword_frame, g_frame);
    return true;
}
// After the last hit the game lets hers fade while it goes on, and for five seconds more it lies unseen where that ended. Ours doesn't fade: it is gone when it lies
#define LIES 4  // pictures. Ours
static bool lies(const float *place) {
    static float at[3];
    static LONG frame = -9, since;
    static SRWLOCK lock = SRWLOCK_INIT;
    AcquireSRWLockExclusive(&lock);
    float d = 0;
    for (int i = 0; i < 3; i++) d += (place[3 + 4 * i] - at[i]) * (place[3 + 4 * i] - at[i]);
    if (g_frame - frame > 2 || d > .01f * .01f) since = g_frame;
    for (int i = 0; i < 3; i++) at[i] = place[3 + 4 * i];
    frame = g_frame;
    const bool yes = g_frame - since >= LIES;
    ReleaseSRWLockExclusive(&lock);
    return yes;
}
// Jolder's shield, wherever the game has it: 13734 indices, 7524 from farther away, or 46824 with the camera near it and when it is thrown. It is one model, so the place tells
// whether it hangs on the back. Ours has its middle at 0, its front to +Z and up at +Y; hers has the front to -X and up at +Z
#define ON_BACK .75f  // metres from where it has to be: he moves from one picture to the next. Ours
#define FORMS_OFF .35f  // so far off it does not form on his back, or turned by so much (the cosine). Ours
#define FORMS_TURNED .75f
#define HANGS .12f  // 0.02 to 0.03 seen while he stands, 0.47 and more in his hand. Ours
static uint32_t rigid_at(VkDeviceSize range);
static bool clip_logs(void);
enum { APART, ON_HIS_BACK, IN_HIS_HAND, UNKNOWN };  // UNKNOWN: his body was not drawn just now
static int where(const float *place, uint32_t n, bool forms) {
    static volatile LONG held = -9;  // the last picture with it in his hand. For the throw it forms there, and it stays that until it is gone
    float far_ = 0, same = 0, size = 0;
    AcquireSRWLockShared(&g_last_lock);
    for (int i = 0; i < 3; i++) far_ += (place[3 + 4 * i] - g_behind.at[3 + 4 * i]) * (place[3 + 4 * i] - g_behind.at[3 + 4 * i]);
    for (int i = 0; i < 12; i++) if (i % 4 < 3) { same += place[i] * g_behind.at[i]; size += place[i] * place[i]; }
    const bool here = g_frame - g_behind.frame <= 1, arms = g_behind.arms;
    ReleaseSRWLockShared(&g_last_lock);
    if (!here) return UNKNOWN;
    if (!(far_ < 9)) return APART;
    far_ = sqrtf(far_); same /= size;  // 1: turned just like the one on his back; the trace of the turn between them is three times that
    const bool shade = n == SHIELD_SHADE, hangs = far_ < HANGS && same > .95f;  // that is his own, whatever forms in the hand of another one beside him
    const bool off = (forms && far_ > FORMS_OFF) || ((forms || n == SHIELD_THROWN) && same < FORMS_TURNED) || (arms && n == SHIELD_THROWN);
    if (!hangs && (g_frame - held <= 2 || (off && !shade))) {
        if (!shade) {
            if (clip_logs() && g_frame - held > 2) LOGI("own shield: in his hand, %u indices, %.2f m from where it hangs on his back, turned %.2f", n, far_, same);
            InterlockedExchange(&held, g_frame);
        }
        return IN_HIS_HAND;
    }
    return far_ > ON_BACK ? APART : ON_HIS_BACK;
}
#define SHIELD_SIZE 1.1f  // of the thrown one, next to the game's
static bool shield(const own_body *m, const bound_now *b, uint32_t n) {
    const bool near_ = b->l.vertex == SHIELD_NEAR || b->l.vertex == BLADE_NEAR, forms = b->l.vertex == SHIELD || b->l.vertex == SHIELD_NEAR;
    const float *u = constants(b, forms ? SHIELD_CONSTANTS : BLADE_CONSTANTS);
    if (!u) return false;
    const bool back_ = where(&u[1568], n, forms) == ON_HIS_BACK;
    if (near_) return true;  // first person: the arms are Tan-2's and hold it right before the eye, where it would hide everything for 0.2 s. It is seen when it flies
    if (!b->l.ours) return false;
    AcquireSRWLockShared(&g_last_lock);
    const bool third = g_frame - g_last.frame <= 1, first = !third && g_behind.arms && g_frame - g_behind.frame <= 1;
    float far_ = 0;
    for (int i = 0; i < 3; i++) { const float d = u[1571 + 4 * i] - (first ? g_behind.at[3 + 4 * i] : g_last.at[i]); far_ += d * d; }
    // The one that he has thrown is far away, but then there is none on his back. That of another player's Jolder is not near our body
    // Once it flies it stays his until it is gone, also when the next one is on his back already
    const bool his = (third || first) && (far_ < 9 || (n == SHIELD_THROWN && (g_frame - g_shield_frame > 1 || g_frame - g_flies <= 2) && far_ < 60 * 60));
    if (his && n == SHIELD_THROWN && !back_) InterlockedExchange(&g_flies, g_frame);
    if (his && b->l.vertex == SHIELD_GOES && lies(&u[1568])) { ReleaseSRWLockShared(&g_last_lock); return true; }
    if (his && back_) InterlockedExchange(&g_shield_frame, g_frame);
    uint32_t slot = 0;
    float *o = his && n != SHIELD_LIGHT ? actor(&slot) : NULL;
    if (o) memcpy(o + LIGHT, g_last.light, sizeof g_last.light);
    ReleaseSRWLockShared(&g_last_lock);
    if (!o) return his;
    memcpy(o, u + 1552, 28 * 4); memcpy(o + 28, u, 3 * 4); memcpy(o + 32, u + 16, 48);
    const float *hangs = g_backs[m - g_shields];
    for (int i = 0; i < 3; i++) {
        float *row = o + 32 + 4 * i;
        const float x = row[0], y = row[1], z = row[2];
        if (!back_) { row[0] = -y * SHIELD_SIZE; row[1] = z * SHIELD_SIZE; row[2] = -x * SHIELD_SIZE; }
        else for (int k = 0; k < 4; k++) row[k] = x * hangs[k] + y * hangs[4 + k] + z * hangs[8 + k] + (k == 3 ? row[3] : 0);
    }
    draw(m, b->cb, b, slot, 0, m->solid, 0, 0, false);
    return true;
}
// "hidden": the one on his back is not drawn, and its shadow neither. The one in his hand and the thrown one are. Another player's Jolder keeps hers unless it is
// just where his would be
#define EYE 6.f  // metres from the camera: as far as his own is while his body isn't drawn yet, after a return from death. Ours
static void theirs(long number, LONG place, const float *back_) {
    AcquireSRWLockExclusive(&g_theirs_lock);
    int k = 0;
    for (int i = 0; i < OTHERS_MOST; i++) { if (g_theirs[i].number == number) { k = i; break; } if (g_theirs[i].frame < g_theirs[k].frame) k = i; }
    g_theirs[k].number = number; g_theirs[k].frame = g_frame; g_theirs[k].place = place;
    memcpy(g_theirs[k].back_, back_, sizeof g_theirs[k].back_);
    ReleaseSRWLockExclusive(&g_theirs_lock);
}
static bool their_shield(const bound_now *b, uint32_t n) {  // on the back of another one who has none there
    if (!own_others_any() || !b->have_look || !b->have_set) return false;
    if (n != SHIELD_INDICES && n != SHIELD_FAR && n != SHIELD_THROWN && n != SHIELD_LIGHT && n != SHIELD_SHADE) return false;
    const uint32_t at = rigid_at(b->set.s[0].range);
    const float *u = at ? constants(b, b->set.s[0].range) : NULL;
    bool yes = false;
    if (!u) return false;
    u += at;
    AcquireSRWLockShared(&g_theirs_lock);
    for (int i = 0; i < OTHERS_MOST && !yes; i++) if (g_theirs[i].place && g_frame - g_theirs[i].frame <= 2 && g_unseen[g_theirs[i].place - 1]) {
        const float *is = g_theirs[i].back_;
        float d = 0, same = 0, size = 0;
        for (int k = 0; k < 3; k++) d += (u[3 + 4 * k] - is[3 + 4 * k]) * (u[3 + 4 * k] - is[3 + 4 * k]);
        for (int k = 0; k < 12; k++) if (k % 4 < 3) { same += u[k] * is[k]; size += u[k] * u[k]; }
        yes = d < FORMS_OFF * FORMS_OFF && size > 0 && same / size > FORMS_TURNED;
    }
    ReleaseSRWLockShared(&g_theirs_lock);
    return yes;
}
// The shield that another one of ours has thrown: it begins beside him, off his back, and from then on it is the one that is near where it was in the last picture
#define HIS_ARM 2.f  // metres. Ours
#define FLIES_ON 4.f  // metres from one picture to the next: 40 m/s, and a slow picture. Ours
static bool their_throw(const bound_now *b, uint32_t n) {
    static struct { LONG frame, place; float at[3]; } last = { .frame = -9 };  // under g_theirs_lock
    const bool forms = b->l.vertex == SHIELD || b->l.vertex == SHIELD_GOES, rests = b->l.vertex == BLADE;
    if (!own_others_any() || !b->have_look || !b->have_set || !b->l.ours || (!forms && !rests) || (n != SHIELD_INDICES && n != SHIELD_FAR && n != SHIELD_LIGHT && n != SHIELD_THROWN)) return false;
    const float *u = constants(b, forms ? SHIELD_CONSTANTS : BLADE_CONSTANTS);
    if (!u) return false;
    LONG his = 0;
    AcquireSRWLockExclusive(&g_theirs_lock);
    float d = 0;
    for (int k = 0; k < 3; k++) d += (u[1571 + 4 * k] - last.at[k]) * (u[1571 + 4 * k] - last.at[k]);
    if (g_frame - last.frame <= 2 && d < FLIES_ON * FLIES_ON) his = last.place;
    for (int i = 0; i < OTHERS_MOST && !his; i++) if (g_theirs[i].place && g_frame - g_theirs[i].frame <= 2 && g_shields[g_theirs[i].place - 1].ready) {
        d = 0;
        for (int k = 0; k < 3; k++) d += (u[1571 + 4 * k] - g_theirs[i].back_[3 + 4 * k]) * (u[1571 + 4 * k] - g_theirs[i].back_[3 + 4 * k]);
        if (d < HIS_ARM * HIS_ARM) his = g_theirs[i].place;
    }
    if (his) { last.frame = g_frame; last.place = his; for (int k = 0; k < 3; k++) last.at[k] = u[1571 + 4 * k]; }
    ReleaseSRWLockExclusive(&g_theirs_lock);
    if (!his || n == SHIELD_LIGHT) return his != 0;
    uint32_t slot;
    float *o = actor(&slot);
    AcquireSRWLockShared(&g_last_lock);
    memcpy(o + LIGHT, g_last.light, sizeof g_last.light);
    ReleaseSRWLockShared(&g_last_lock);
    memcpy(o, u + 1552, 28 * 4); memcpy(o + 28, u, 3 * 4); memcpy(o + 32, u + 16, 48);
    for (int i = 0; i < 3; i++) {
        float *row = o + 32 + 4 * i;
        const float x = row[0], y = row[1], z = row[2];
        row[0] = -y * SHIELD_SIZE; row[1] = z * SHIELD_SIZE; row[2] = -x * SHIELD_SIZE;
    }
    const own_body *m = &g_shields[his - 1];
    draw(m, b->cb, b, slot, 0, m->solid, 0, 0, false);
    return true;
}
static bool unseen(const bound_now *b, uint32_t n) {
    static volatile LONG left = -9;  // the last picture in which it was left out
    const bool shade = n == SHIELD_SHADE && b->l.vertex == SHADE && !b->l.colors, forms = b->l.vertex == SHIELD;
    if (!b->have_look || !b->have_set || (!shade && !forms && b->l.vertex != BLADE) || (!shade && n != SHIELD_INDICES && n != SHIELD_FAR && n != SHIELD_THROWN && (n != SHIELD_LIGHT || !forms))) return false;
    const VkDeviceSize range = b->set.s[0].range;
    const uint32_t at = rigid_at(range);
    const float *u = at ? constants(b, range) : NULL;
    if (!u) return false;
    const int is = where(u + at, n, forms);
    bool his = is == ON_HIS_BACK;
    if (is == UNKNOWN && !g_staged) {
        float eye = 0;
        for (int i = 0; i < 3; i++) eye += (u[at + 3 + 4 * i] - u[i]) * (u[at + 3 + 4 * i] - u[i]);
        his = shade ? g_frame - left <= 2 : eye < EYE * EYE && g_frame - g_flies > 2;
    }
    if (his && !shade) { InterlockedExchange(&left, g_frame); InterlockedExchange(&g_shield_frame, g_frame); }
    return his;
}
// Where the crystal over his left hand is, for the shaders: how much of it there is, and whether it comes apart. From Character Lab's
// profiles/h113/presentation/idle.h (c12_place). While it comes apart it stays where the hand held it.
static float ramp(float a, float b, float t) { t = fminf(1, fmaxf(0, (t - a) / (b - a))); return t * t * (3 - 2 * t); }
static void lamp(const own_body *m, float *o, float t) {  // t: of the last twelve seconds of the idle
    float *p = o + 252 * 4, there = ramp(3.19f, 4.17f, t);
    if (!m->idle_crystal || t < 0 || there < .001f || t >= 8.42f) { memset(p, 0, 32); return; }
    const float *held = m->idle[m->idle_frames - 12 * m->idle_fps + (uint32_t)(7.36f * m->idle_fps)][27], *hand = o + 32 + 12 * 27, let_go = ramp(7.14f, 7.58f, t);
    const float above[3] = { -.02f * there, .118f + there * (.064f + .009f * sinf(4.1f * t)), -.025f };
    for (int i = 0; i < 3; i++) {
        float now = hand[4 * i] * -.409f + hand[4 * i + 1] * 1.121f + hand[4 * i + 2] * -.351f + hand[4 * i + 3];
        float then = held[4 * i] * -.409f + held[4 * i + 1] * 1.121f + held[4 * i + 2] * -.351f + held[4 * i + 3];
        p[i] = now + let_go * (then - now) + above[i];
    }
    p[3] = there;
    p[4] = t >= 6.68f;
}

// What the game's stage has behind Tan-2 there, and for Osiris as well: the light on the floor, that of the horizon, and the haze. Her
// threads, beams and trails have the same shaders, so that it takes the count or the material to know them.
bool own_body_backdrop(const bound_now *b, uint32_t n) {
    if (!body(g_page) || !b->have_look || g_preview_frame <= 0 || g_frame - g_preview_frame > 1) return false;
    const uint32_t v = b->l.vertex, f = b->l.fragment;
    if ((v == 0x4a3adc11 && f == 0xf7fa2d2c && n == 6) || (v == 0x57dc2e3e && f == 0x54c92ac5 && n == 504)) return true;
    if ((v != 0x95a6416d && v != 0xea88678f) || f != 0x92fc2a6e) return false;
    const slot_info *s = &b->skin.s[0];
    const float *m = b->s[1].set && s->buffer && s->range == 100 ? follow_read(s->buffer, s->offset + ((b->skin.dynamic & 1) && b->s[1].n ? b->s[1].dynamic[0] : 0), 100) : NULL;
    return m && fabsf(m[11] - .2f) < .001f;  // how much of it is seen: 1 for her trails
}

// The replacement only owns these effects while the Osiris overview body is being drawn.
bool own_body_preview_effect(const bound_now *b, uint32_t n, bool indexed) {
    if (!body(g_page) || !b->have_look || g_preview_frame <= 0 || g_frame - g_preview_frame > 1)
        return false;
    if (own_body_backdrop(b, n)) return false;
    const look *l = &b->l;
    if (indexed && l->colors == 5) {
        if (l->vertex == SKIN && l->fragment == SKIN_COLOUR && (n == 17982 || n == 4656)) return true;
        if (n == 4560 && l->vertex == 0x1097c845 && l->fragment == 0xf89f0484) return true;
        if (n == 3600 && l->vertex == 0xccb9b6a3 && l->fragment == 0xfc14d0af) return true;
        if (n == 288 && l->vertex == 0xde6d2d75 &&
            (l->fragment == 0x3f74c628 || l->fragment == 0xc2a6c857 || l->fragment == 0x285448fd)) return true;
    }
    if (indexed && l->vertex == 0xcf8d1b62 && l->fragment == 0xf8c24a6f &&
        (n == 1152 || n == 15762 || n == 17982 || n == 17814 || n == 16899 || n == 4656)) return true;
    if (indexed && n == 402 && l->vertex == 0xedccf2cd && l->fragment == 0x69a0e456) return true;
    if (indexed && n == 6 && l->vertex == 0xde48701f && l->fragment == 0xa466d9dc) return true;
    if (l->colors != 1) return false;
    if (!indexed && l->stride == 24 && l->vertex == 0xab7f1ea9 && l->fragment == 0x567d29c0) return true;
    if (!indexed && n == 6 && l->stride == 24 && l->vertex == 0x536b6d5c && l->fragment == 0x103a48ff) return true;
    if (indexed && n == 6 && l->stride == 8 && l->fragment == 0x48c31a15 &&
        (l->vertex == 0xe065ef40 || l->vertex == 0x7712cbd1)) return true;
    switch (l->vertex) {
    case 0x4a3adc11: case 0x57dc2e3e: case 0x95a6416d: case 0xea88678f:
    case 0x491c9fbd: case 0x880fe6db: case 0x0e5c6838: case 0x6caa69a3:
    case 0x67178160: case 0x75fc0788: return true;
    default: return false;
    }
}

// What her body has besides the first piece: from nearby, and from afar the two that go with 27153 and her head, which has other counts at a
// middling distance (a camera that a wall or a ledge pushes away, the third person in Haven).
static bool rest(uint32_t n) { return n == 4656 || n == 17982 || n == 3360 || n == 6006 || n == 6720 || n == 6924 || n == 1776 || n == 3192; }
// The first piece from afar, and from farther still (with 1776 and 3192), as when the camera shows the whole dome of the Ward of Dawn: the bones are the same
static bool afar(uint32_t n) { return n == 27153 || n == 13989; }

// While he makes an emote of ours, what he carries has to go with our body: the game has it on Tan-2's, which nobody sees. The game's draw stays, with
// another place in its constants, which their size tells for any shader (place_at): the shield has that of the sword, guns may have others.
// DRLOADER_CLIP_LOG=1 writes each kind of draw near him into the log, with the float at which its place is
static void clip_log(const bound_now *b, uint32_t n) {
    static struct { uint32_t vertex, fragment, n; } seen[512];
    static volatile LONG count;
    const slot_info *s = &b->set.s[0];
    if (!b->have_set || !s->buffer || s->range < 48 || s->range > 16384) return;
    const LONG have = count < 512 ? count : 512;
    for (LONG i = 0; i < have; i++) if (seen[i].vertex == b->l.vertex && seen[i].fragment == b->l.fragment && seen[i].n == n) return;
    const float *u = constants(b, s->range);
    if (!u) return;
    float me[3];
    AcquireSRWLockShared(&g_last_lock);
    memcpy(me, g_last.at, sizeof me);
    ReleaseSRWLockShared(&g_last_lock);
    for (uint32_t i = 0; i + 12 <= s->range / 4; i += 4) {
        const float *m = u + i, x = m[3] - me[0], y = m[7] - me[1], z = m[11] - me[2], a = m[0] * m[0] + m[1] * m[1] + m[2] * m[2], c = m[4] * m[4] + m[5] * m[5] + m[6] * m[6];
        if (!(a > .5f && a < 2 && fabsf(a - c) < .02f && fabsf(m[0] * m[4] + m[1] * m[5] + m[2] * m[6]) < .02f && fabsf(x) < 1.5f && fabsf(y) < 2.5f && fabsf(z) < 1.5f)) continue;
        const LONG at = InterlockedIncrement(&count) - 1;
        if (at >= 512) return;
        seen[at].vertex = b->l.vertex; seen[at].fragment = b->l.fragment; seen[at].n = n;
        LOGI("own clip: near him %u indices, shaders %08x/%08x, constants %u, place at float %u, %.2f %.2f %.2f from his feet, %u colours, view %.0fx%.0f", n, b->l.vertex, b->l.fragment, (unsigned)s->range, i, x, y, z,
             b->l.colors, b->viewed ? b->view.width : 0, b->viewed ? b->view.height : 0);
        return;
    }
}
static bool clip_logs(void) {
    static int logs = -1;
    if (logs < 0) logs = getenv("DRLOADER_CLIP_LOG") != NULL;
    return logs;
}
// Where the place of a thing is in the constants of its draw, in floats, by their size; its bones are BONES_BEFORE floats earlier. 0: not known
enum { BONES_BEFORE = 1552 };
static uint32_t place_at(VkDeviceSize range) { return range == CONSTANTS ? 1572 : range == BLADE_CONSTANTS ? 1568 : range == SHADOW_CONSTANTS ? 1552 : range == GLOW_CONSTANTS ? 1560 : range == FIRE_CONSTANTS ? 1556 : 0; }
static uint32_t rigid_at(VkDeviceSize range) { return range == SHIELD_CONSTANTS ? 1568 : place_at(range); }
static bool of_body(uint32_t n) {  // of Tan-2: nearby, from afar, arms, braids and shadows
    return n == 39021 || afar(n) || n == 17229 || n == 12024 || n == 28440 || n == 21516 || n == 3342 || n == 312 || n == 5976 || rest(n);
}
static bool carried(const bound_now *b, uint32_t n) {  // true: it is not to be drawn
    if (!b->have_look || !b->s[0].set || !own_clip_on()) return false;
    if (clip_logs()) clip_log(b, n);
    const uint32_t at = !b->have_set ? 0 : n == SHIELD_THROWN ? rigid_at(b->set.s[0].range) : place_at(b->set.s[0].range);
    if (b->have_set && b->l.colors == 1 && near_shines(n, false)) return true;
    if (!at || of_body(n)) return false;
    const float *u = constants(b, b->set.s[0].range);
    if (!u || own_clip_carried((float *)u + at, n) != CLIP_HIDDEN) return false;
    if (b->l.colors == 5) near_shines(n, true);
    return true;
}
// The fire and the light on the body: the game's draw with our mesh, so it needs the bones of the clip as well
static void lit(const bound_now *b, const uint8_t *order) {
    const uint32_t at = b->have_set && own_clip_on() ? place_at(b->set.s[0].range) : 0;
    const float *u = at ? constants(b, b->set.s[0].range) : NULL;
    if (u) own_clip_shadow((float *)u + at - BONES_BEFORE, order);
}
// The knives of bots, once in a picture, with whatever body of ours is drawn first: who has thrown one may be out of sight
static void draw_flights(const bound_now *b, uint32_t slot) {
    static volatile LONG done = -9;
    char role[OTHERS_KNIVES][OTHERS_ROLE + 1];
    float ways[OTHERS_KNIVES][12];
    if (InterlockedExchange(&done, g_frame) == g_frame) return;
    const int n = own_others_knives(role, ways);
    for (int i = 0; i < n; i++) {
        const LONG at = place_of(role[i]);
        if (!at || !g_knife[at - 1].ready) continue;
        const own_body *m = &g_knife[at - 1];
        uint32_t next;
        float *k = actor(&next);
        memcpy(k, g_actors.at + slot * ACTOR, ACTOR);
        memcpy(k + 16, ways[i], 48);
        memset(k + 32 + 12 * RIGHT_HAND, 0, 48);
        k[32 + 12 * RIGHT_HAND] = k[32 + 12 * RIGHT_HAND + 5] = k[32 + 12 * RIGHT_HAND + 10] = 1;
        draw(m, b->cb, b, next, 0, m->solid, m->light, m->over, false);
    }
}
// The body of another one who has his own: the pose is the game's, or that of first.dat while a bot throws
#define THEIR_RELEASE .2  // seconds of first.dat until the knife leaves the hand: "release" in character.json, as bodies.py has it
static bool other(const own_body *m, const bound_now *b, uint32_t n, const float *u, bool far_, bool forms, long number) {
    if (n != 39021 && !far_) return true;  // the rest of the body: ours is in one piece
    uint32_t slot;
    float *o = actor(&slot);
    if (forms) { AcquireSRWLockShared(&g_last_lock); memcpy(o + LIGHT, g_last.light, sizeof g_last.light); ReleaseSRWLockShared(&g_last_lock); }
    else if (!light(b, o)) return false;
    memcpy(o, u + 1556, 28 * 4); memcpy(o + 28, u + 4, 3 * 4);
    for (int i = 0; i < BONES; i++) memcpy(o + 32 + 12 * i, u + 20 + 12 * (far_ ? g_far[i] : i), 48);
    float a[12], back_[12];
    times(o + 32 + 12 * 42, g_on_back, a); times(o + 16, a, back_);
    theirs(number, (LONG)nth(m) + 1, back_);
    const double plays = own_others_plays(number);
    const bool throws = plays >= 0 && own_clip_other(m->role, plays, (float (*)[12])(o + 32));
    draw(m, b->cb, b, slot, 0, m->solid, m->light, m->over, false);
    const own_body *held = &g_helds[nth(m)];
    if (throws && plays < THEIR_RELEASE && held->ready) draw(held, b->cb, b, slot, 0, held->solid, held->light, held->over, false);
    draw_flights(b, slot);
    return true;
}
bool own_body_draw(const bound_now *b, uint32_t n, uint32_t instances, uint32_t first, int32_t base, uint32_t first_instance) {
    if (own_body_preview_effect(b, n, true)) return true;
    static volatile LONG body_frame;  // the last one with the body from nearby or from afar in it
    const LONG place_ = g_mine;
    const own_body *mine = body(place_), *page = body(g_page);  // in the world and in films; on the character screen
    if (mine && g_in_super && g_supers[place_ - 1].ready && !hidden_yet(place_)) mine = &g_supers[place_ - 1];
    if (mine && g_unseen[place_ - 1] && g_shields[place_ - 1].ready && instances == 1 && unseen(b, n)) return true;
    if (!g_staged && instances == 1 && their_shield(b, n)) return true;
    if (!g_staged && !(mine && g_shields[place_ - 1].ready) && instances == 1 && their_throw(b, n)) return true;
    if (mine && !g_staged && carried(b, n)) return true;
    if (mine && !g_staged && instances == 1 && near_hides(mine, b, n)) return true;
    const bool others = own_others_any() && !g_staged;
    if ((!mine && !page && !others) || !b->have_look || instances != 1 || first || base || first_instance || !b->vertices[0] || !b->indices || !b->s[0].set) return false;
    const look *l = &b->l;
    if (g_staged && mine && staged(mine, b, n)) return true;
    const bool preview_shown = page && g_preview_frame > 0 && g_frame - g_preview_frame <= 1;
    if ((n == SHIELD_INDICES || n == SHIELD_FAR || n == SHIELD_LIGHT || n == SHIELD_THROWN) && mine && g_shields[place_ - 1].ready && ((l->vertex == SHIELD && l->fragment == SHIELD_COLOUR) || (l->vertex == BLADE && l->fragment == BLADE_COLOUR) || (n == SHIELD_THROWN && l->vertex == SHIELD_GOES && l->fragment == SHIELD_GOES_COLOUR) || (l->vertex == SHIELD_NEAR && l->fragment == SHIELD_COLOUR) || (l->vertex == BLADE_NEAR && l->fragment == BLADE_COLOUR))
        && shield(&g_shields[place_ - 1], b, n)) return true;
    if (n == BLADE_INDICES && mine && mine->sword && !preview_shown) return sword(mine, b);
    if (preview_shown) {
        // Separate pieces of the stock character preview, identified by Character Lab.
        if (n == 24264 && (l->vertex == 0x241f254f || l->vertex == 0xcf8d1b62)) return true;
        if ((n == 10797 || n == 378) && (l->vertex == SKIN || l->vertex == 0xcf8d1b62 || l->vertex == 0xb9fdcb0c))
            return true;
        if ((n == 17814 || n == 16899 || n == 1152) && l->vertex == 0xcf8d1b62 && l->fragment == 0xf8c24a6f)
            return true;
    }
    if (l->ours && l->vertex != BLADE) {
        const bool preview = n == 15762 || n == 17814 || n == 16899 || n == 1152;
        if (preview) {
            if (!page || l->vertex != SKIN) return false;
            const float *u = constants(b, CONSTANTS);
            if (!u) return false;
            float bones[BONES][12];
            if (page->idle ? n != 15762 : !together(b, n, u, bones)) return g_preview_frame > 0 && g_frame - g_preview_frame <= 1;
            uint32_t slot;
            float *o = actor(&slot);
            if (!light(b, o)) return false;
            memcpy(o, u + 1556, 28 * 4);
            memcpy(o + 28, u + 4, 3 * 4);
            if (!page->idle) memcpy(o + 32, bones, sizeof bones);  // he does what the game's body does there
            else {
                for (int r = 16; r < 28; r += 4) { o[r] = -o[r]; o[r + 2] = -o[r + 2]; }  // the idle looks the other way than the game's bodies
                for (int channel = 0; channel < 3; channel++) o[LIGHT + channel] += .16f;
                uint64_t time = (GetTickCount64() - g_preview_started) * page->idle_fps;
                // The feathers of Osiris have waves of twelve seconds, and the crystal comes in the last twelve
                const uint32_t turn = 12 * page->idle_fps;
                const bool lit = page->osiris && page->idle_frames % turn == 0;
                if (lit) o[31] = 1.f + (float)(time % ((uint64_t)turn * 1000)) / (1000.f * page->idle_fps);
                uint32_t a = (uint32_t)(time / 1000 % page->idle_frames);
                uint32_t z = (a + 1) % page->idle_frames;
                float blend = (float)(time % 1000) / 1000.f;
                for (int i = 0; i < BONES; i++)
                    for (int k = 0; k < 12; k++)
                        o[32 + 12 * i + k] = page->idle[a][i][k] + blend * (page->idle[z][i][k] - page->idle[a][i][k]);
                if (lit) lamp(page, o, a >= page->idle_frames - turn ? o[31] - 1 : -1);
            }
            draw(page, b->cb, b, slot, from(page, g_bare_here), solid(page, g_bare_here), page->light, page->over, true);
            InterlockedExchange(&g_preview_frame, g_frame);
            return true;
        }
        if (!mine && !others) return false;
        if (n == 17229 || n == 12024) return mine && arms(mine, b, n);
        const bool far_ = afar(n);
        if (n != 39021 && !far_ && !rest(n)) return false;
        const bool forms = l->fragment == FORMS_COLOUR;
        const float *u = constants(b, forms ? FORMS_CONSTANTS : CONSTANTS);
        if (u && forms) u -= 4;
        if (!u) return false;
        long number = -1;
        const own_body *him = others ? whose(mine, u + 1572, &number) : NULL;
        const bool near_ = mine && followed(u);
        if (number >= 0) return other(him, b, n, u, far_, forms, number);
        if (!mine || (others && knows(u + 1572) ? !him : !near_)) return false;
        if (n != 39021 && !far_) return g_frame - body_frame <= 1;  // the rest of the body: ours is in one piece. The character screen has some of it as well
        uint32_t slot;
        float *o = actor(&slot);
        if (forms) {  // what lights hers is laid out in another way there: that from before he died. He is there all at once, only the sparks around him are the game's
            AcquireSRWLockShared(&g_last_lock);
            memcpy(o + LIGHT, g_last.light, sizeof g_last.light);
            ReleaseSRWLockShared(&g_last_lock);
        } else if (!light(b, o)) return false;
        InterlockedExchange(&body_frame, g_frame);
        memcpy(o, u + 1556, 28 * 4); memcpy(o + 28, u + 4, 3 * 4);
        for (int i = 0; i < BONES; i++) memcpy(o + 32 + 12 * i, u + 20 + 12 * (far_ ? g_far[i] : i), 48);
        behind(o + 16, o + 32 + 12 * 42);
        own_clip_pose(mine->role, (float (*)[12])(o + 32), o + 16);  // an emote of his own
        remember(o);
        draw(mine, b->cb, b, slot, from(mine, g_bare_there), solid(mine, g_bare_there), mine->light, mine->over, false);
        draw_swarm(mine, b, slot);
        draw_on_him(mine, b, slot, false);
        threads_wait(mine, b, slot);
        draw_gun(mine, b, slot);
        draw_knives(mine, b, slot, true);
        if (others) draw_flights(b, slot);
        return true;
    }
    const bool shown = mine && body_frame > 0 && g_frame - body_frame <= 1;
    if ((shown || preview_shown) && !others && (n == 28440 || n == 21516) && ((l->vertex == 0x3589d9b4 && l->fragment == 0x5235bc33) || (l->vertex == 0x252515b5 && l->fragment == 0xf8c24a6f) || (shown && l->fragment == FORMS_COLOUR))) return true;  // her braids, and those from afar
    if (n == 402 && l->vertex == 0xedccf2cd && l->fragment == 0x69a0e456) {  // the light in Tan-2's throat. A neck that one sees would have it in front of it
        const float *u = constants(b, SHADOW_CONSTANTS), *place = u ? u + place_at(SHADOW_CONSTANTS) : NULL;
        long number = -1;
        if (place && others && knows(place)) return whose(mine, place, &number) != NULL;
        if (!place || !shown) return false;
        AcquireSRWLockShared(&g_last_lock);
        const float x = place[3] - g_last.at[0], y = place[7] - g_last.at[1], z = place[11] - g_last.at[2];
        ReleaseSRWLockShared(&g_last_lock);
        return x * x + y * y + z * z < 1.5f * 1.5f;
    }
    if (others && of_body(n)) {  // what the game lays over the body, and its shadow: with that of whom it belongs to
        const uint32_t at = b->have_set ? place_at(b->set.s[0].range) : 0;
        const float *u = at ? constants(b, b->set.s[0].range) : NULL;
        long number = -1;
        const own_body *him = u ? whose(mine, u + at, &number) : NULL;
        if (number >= 0) {
            if ((l->vertex == FIRE && l->fragment == FIRE_COLOUR) || (l->vertex == GLOW && l->fragment == GLOW_COLOUR))
                return n == 39021 ? with_theirs(him, b, him->at_streams[2], 0, him->solid) : afar(n) ? with_theirs(him, b, him->at_far, 0, him->solid) : true;
            if (l->vertex == SHADE && l->fragment == SHADE_COLOUR && !l->colors)
                return n != 3342 || with_theirs(him, b, him->at_shade, l->culls ? 2 * him->indices : 0, him->solid * (l->culls ? 2 : 1));
            return n == 28440 || n == 21516;
        }
        if (u && !him && knows(u + at)) return false;  // she is a character of the game
    }
    if (!mine) return false;
    if ((l->vertex == FIRE && l->fragment == FIRE_COLOUR) || (l->vertex == GLOW && l->fragment == GLOW_COLOUR)) {
        if (!shown) return false;
        if (n == 39021 || afar(n)) lit(b, afar(n) ? g_far : NULL);
        if (n == 39021) return with_theirs(mine, b, mine->at_streams[2], from(mine, g_bare_there), solid(mine, g_bare_there));
        if (afar(n)) return with_theirs(mine, b, mine->at_far, from(mine, g_bare_there), solid(mine, g_bare_there));
        return rest(n);
    }
    if (l->vertex == SHADE && l->fragment == SHADE_COLOUR && !l->colors && (n == 3342 || n == 312 || n == 5976)) {
        if (n == 5976) return shown;  // of the braids
        const float *u = l->streams == 7 ? constants(b, SHADOW_CONSTANTS) : NULL;
        if (!u) return false;
        for (int k = 0; k < 2; k++) {  // other things have as many indices: these bones have to be there, unscaled
            const float *r = u + 12 * (n == 3342 ? k ? 92 : 34 : k ? 34 : 13), s = r[0] * r[0] + r[1] * r[1] + r[2] * r[2];
            if (!(s > .9f && s < 1.03f)) return false;
        }
        if (n != 312) own_clip_shadow((float *)u, g_shade);
        const own_body *his = n != 312 ? gun(mine) : NULL;
        if (his) with_theirs(his, b, his->at_shade, l->culls ? 2 * his->indices : 0, his->solid * (l->culls ? 2 : 1));
        return n == 312 || with_theirs(mine, b, mine->at_shade, (l->culls ? 2 * mine->indices : 0) + from(mine, g_bare_there) * (l->culls ? 2 : 1), solid(mine, g_bare_there) * (l->culls ? 2 : 1));
    }
    return false;
}
