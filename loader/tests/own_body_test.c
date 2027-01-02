// The shield of own_body.c without the game: own_body_test.exe. What shield.txt says, and which draws are left out with "hidden" in it.
#include "../src/own_body.c"
options_t g_opt;
int g_log_level;
static int g_bad;
static float g_u[SHIELD_CONSTANTS / 4];
void log_msg(int level, const char *tag, const char *fmt, ...) { }
void window_size(int *w, int *h) { *w = 1280; *h = 720; }
const void *follow_read(VkBuffer b, VkDeviceSize at, size_t n) { return g_u; }
void own_clip_start(void) { }
bool own_clip_pose(const char *role, float (*bones)[12], const float *world) { return false; }
double own_clip_plays(const char *role, const char *name) { return -1; }
void own_knives_start(void) { }
void own_others_start(void) { }
double own_others_plays(long number) { return -1; }
bool own_clip_other(const char *role, double t, float (*bones)[12]) { return false; }
bool own_others_any(void) { return false; }
int own_others_who(const float *at, long frame, char *role, long *number) { return WHO_UNKNOWN; }
int own_others_knives(char (*role)[OTHERS_ROLE + 1], float (*o)[12]) { return 0; }
double own_knives_release(const char *role) { return -1; }
int own_knives(const float *hand, float (*o)[12], int *flies) { return 0; }
int own_clip_near(const char *role, float (*bones)[12], float *down) { return NEAR_NONE; }
bool own_clip_on(void) { return false; }
double own_clip_holds(const char *role) { return -1; }
bool own_clip_shadow(float *bones, const uint8_t *order) { return false; }
int own_clip_carried(float *world, uint32_t n) { return CLIP_STAYS; }
int net_local_http_get(const char *url, char **body, size_t *len) { *body = NULL; *len = 0; return 0; }
#define CHECK(x) do { if (!(x)) { g_bad++; printf("WRONG, line %d: %s\n", __LINE__, #x); } } while (0)

static bool says(const char *text, float *o) {
    char path[MAX_PATH];
    GetTempPathA(sizeof path - 20, path); strcat(path, "own_body_test.txt");
    if (!text) { DeleteFileA(path); return hang(path, o); }
    FILE *f = fopen(path, "wb"); fputs(text, f); fclose(f);
    const bool is = hang(path, o);
    DeleteFileA(path);
    return is;
}
enum { REST, FORMS, SHADOW };
static bool left_out(int what, uint32_t n, const float *place, float x, bool turned) {
    static const uint32_t vertex[3] = { BLADE, SHIELD, SHADE }, range[3] = { BLADE_CONSTANTS, SHIELD_CONSTANTS, SHADOW_CONSTANTS }, at[3] = { 1568, 1568, 1552 };
    bound_now b = { .have_look = true, .have_set = true };
    b.l.vertex = vertex[what]; b.l.colors = what == SHADOW ? 0 : 5;
    b.set.s[0].buffer = (VkBuffer)(uintptr_t)1; b.set.s[0].range = range[what];
    memset(g_u, 0, sizeof g_u);
    float *m = g_u + at[what];
    memcpy(m, place, 48);
    if (turned) for (int i = 0; i < 3; i++) { m[4 * i] = -m[4 * i]; m[4 * i + 1] = -m[4 * i + 1]; }  // half a turn around its third axis
    m[3] += x;
    return unseen(&b, n);
}
int main(void) {
    float usual[12], other[12];
    CHECK(!says(NULL, usual)); CHECK(!says("", other)); CHECK(!memcmp(usual, other, 48));
    CHECK(says("hidden\n", other)); CHECK(!memcmp(usual, other, 48));
    CHECK(!says("0 1.2 .3 .9", other)); CHECK(memcmp(usual, other, 48));
    float same[12];
    CHECK(says("0 1.2 .3 .9 hidden", same)); CHECK(!memcmp(same, other, 48));
    CHECK(!says("0 99 .3 .9", other)); CHECK(!memcmp(usual, other, 48));

    const float world[12] = { 0, 0, 1, 5,  0, 1, 0, 2,  -1, 0, 0, -7 }, spine[12] = { 1, 0, 0, .1f,  0, 1, 0, .2f,  0, 0, 1, 0 };
    float back_[12];
    g_frame = 100; behind(world, spine); memcpy(back_, g_behind.at, sizeof back_);
#define NEXT do { g_frame++; behind(world, spine); } while (0)
    // at rest, also a little behind while he runs: the shield, what shines on it and the shadow
    CHECK(left_out(REST, SHIELD_INDICES, back_, 0, false)); CHECK(left_out(REST, SHIELD_FAR, back_, 0, false)); CHECK(!left_out(REST, SHIELD_FAR, back_, 20, false)); CHECK(left_out(REST, SHIELD_INDICES, back_, .4f, false)); CHECK(left_out(SHADOW, SHIELD_SHADE, back_, 0, false));
    CHECK(left_out(FORMS, SHIELD_LIGHT, back_, 0, false)); CHECK(left_out(FORMS, SHIELD_INDICES, back_, 0, false));
    // the same model with the camera near it
    CHECK(left_out(REST, SHIELD_THROWN, back_, 0, false)); CHECK(left_out(FORMS, SHIELD_THROWN, back_, 0, false));
    // things that are something else
    CHECK(!left_out(REST, SHIELD_LIGHT, back_, 0, false)); CHECK(!left_out(SHADOW, 2358, back_, 0, false)); CHECK(!left_out(REST, SHIELD_SHADE, back_, 0, false));
    // another player's Jolder
    CHECK(!left_out(REST, SHIELD_INDICES, back_, 1, false)); CHECK(!left_out(SHADOW, SHIELD_SHADE, back_, 1, false)); CHECK(!left_out(REST, SHIELD_INDICES, back_, 20, false));
    // the throw: it forms in his hand and stays drawn there with its shadow, also close to his back, until it is gone
    NEXT; CHECK(!left_out(FORMS, SHIELD_LIGHT, back_, .47f, true));
    NEXT; CHECK(!left_out(SHADOW, SHIELD_SHADE, back_, .5f, true)); CHECK(!left_out(FORMS, SHIELD_INDICES, back_, .5f, true));
    NEXT; CHECK(!left_out(REST, SHIELD_INDICES, back_, .2f, true));
    NEXT; NEXT; NEXT; NEXT;
    CHECK(left_out(FORMS, SHIELD_INDICES, back_, .02f, false)); CHECK(left_out(SHADOW, SHIELD_SHADE, back_, .02f, false));
    // one forms in the hand of somebody beside him: his own stays hidden
    NEXT; CHECK(!left_out(FORMS, SHIELD_INDICES, back_, 1.5f, true)); CHECK(left_out(REST, SHIELD_INDICES, back_, .03f, false)); CHECK(left_out(SHADOW, SHIELD_SHADE, back_, .03f, false));
    // the thrown one far away, and in his hand without having formed there
    for (int i = 0; i < 5; i++) NEXT;
    CHECK(!left_out(REST, SHIELD_THROWN, back_, 5, true)); CHECK(!left_out(REST, SHIELD_THROWN, back_, .5f, true));
    // his body was not drawn just now: left out near the camera (which is at 0 here), and its shadow with it, unless one of his flies
    g_frame += 9; back_[3] = 1; back_[7] = 2; back_[11] = 1;
    CHECK(!left_out(SHADOW, SHIELD_SHADE, back_, 0, false)); CHECK(!left_out(REST, SHIELD_INDICES, back_, 9, false)); CHECK(left_out(REST, SHIELD_INDICES, back_, 0, false)); CHECK(left_out(SHADOW, SHIELD_SHADE, back_, 0, false));
    g_flies = g_frame; CHECK(!left_out(REST, SHIELD_THROWN, back_, 0, false));
    // first person: what is in his hand is never on his back
    g_frame += 9; behind(world, NULL); memcpy(back_, g_behind.at, sizeof back_); CHECK(!left_out(REST, SHIELD_THROWN, back_, .3f, false));
    // the thrown one: gone when it lies still, and there again with the next throw
    float p[12] = { 1, 0, 0, 0,  0, 1, 0, 0,  0, 0, 1, 0 };
    for (int i = 0; i < 10; i++) { g_frame++; p[3] += .2f; CHECK(!lies(p)); }
    for (int i = 1; i < 10; i++) { g_frame++; CHECK(lies(p) == (i >= LIES)); }
    g_frame += 9; CHECK(!lies(p));
    for (int k = 0; k < BODIES; k++) CHECK(nth(&g_bodies[k]) == k && nth(&g_supers[k]) == k);  // the second body of somebody has his shield, gun and clips
    printf(g_bad ? "%d wrong\n" : "all right\n", g_bad);
    return g_bad != 0;
}
