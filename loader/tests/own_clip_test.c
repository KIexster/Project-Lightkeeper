// own_clip.c without the game: own_clip_test.exe. Makes a small clip of its own and looks at how it comes, goes and is ended.
#include "../src/own_clip.c"
options_t g_opt;
int g_log_level;
static int g_bad;
void log_msg(int level, const char *tag, const char *fmt, ...) { }
int net_local_http_get(const char *url, char **body, size_t *len) { *body = NULL; *len = 0; return 0; }
void window_jump(void) { }
#define CHECK(x) do { if (!(x)) { g_bad++; printf("WRONG, line %d: %s\n", __LINE__, #x); } } while (0)

static void turned(float *m, float yaw, float pitch, const float *rest, const float *at) {  // the joint rest goes to at
    const float a = cosf(yaw), b = sinf(yaw), c = cosf(pitch), d = sinf(pitch);
    const float r[9] = { a, b * d, b * c, 0, c, -d, -b, a * d, a * c };
    for (int i = 0; i < 3; i++) { m[4 * i + 3] = at[i]; for (int k = 0; k < 3; k++) { m[4 * i + k] = r[3 * i + k]; m[4 * i + 3] -= r[3 * i + k] * rest[k]; } }
}
static float apart(const float *a, const float *b) { float d = 0; for (int i = 0; i < 12; i++) d = fmaxf(d, fabsf(a[i] - b[i])); return d; }
static bool stiff(const float *m) {  // no bone is squeezed
    for (int i = 0; i < 3; i++) for (int k = 0; k < 3; k++) {
        const float s = m[4 * i] * m[4 * k] + m[4 * i + 1] * m[4 * k + 1] + m[4 * i + 2] * m[4 * k + 2];
        if (fabsf(s - (i == k)) > 1e-3f) return false;
    }
    return true;
}
static void joint(const float *m, const float *rest, float *o) { for (int i = 0; i < 3; i++) o[i] = m[4 * i] * rest[0] + m[4 * i + 1] * rest[1] + m[4 * i + 2] * rest[2] + m[4 * i + 3]; }

int main(void) {
    enum { FRAMES = 61, FPS = 30 };  // two seconds
    char path[300], folder[MAX_PATH];
    GetTempPathA(sizeof folder, folder);
    snprintf(g_opt.data_root, sizeof g_opt.data_root, "%sown_clip_test", folder);
    CreateDirectoryA(g_opt.data_root, NULL);
    snprintf(path, sizeof path, "%s\\characters", g_opt.data_root); CreateDirectoryA(path, NULL);
    snprintf(path, sizeof path, "%s\\characters\\h904", g_opt.data_root); CreateDirectoryA(path, NULL);
    snprintf(path, sizeof path, "%s\\characters\\h904\\emote.dat", g_opt.data_root);
    header h = { MAGIC, FRAMES, FPS, { { 0 } } };
    static float frames[FRAMES][CLIP_BONES][12], game[CLIP_BONES][12], now[CLIP_BONES][12], before[CLIP_BONES][12];
    for (int i = 0; i < CLIP_BONES; i++) {
        const float rest[3] = { i * .01f - .3f, 1 + i * .005f, .02f * (i % 7) };
        memcpy(h.joints[i], rest, 12);
        turned(game[i], 3 + i * .04f, i * .02f - .6f, rest, (float[3]){ -rest[0], rest[1], -rest[2] });
        for (int f = 0; f < FRAMES; f++) turned(frames[f][i], f * .05f, .3f, rest, (float[3]){ rest[0] + f * .002f, rest[1], rest[2] });
    }
    FILE *o = fopen(path, "wb");
    fwrite(&h, sizeof h, 1, o); fwrite(frames, sizeof frames, 1, o); fclose(o);

    float world[15];
    turned(world, 2, 0, (float[3]){ 0 }, (float[3]){ 5, 1, -7 });
    for (int i = 0; i < 3; i++) world[12 + i] = world[4 * i + 3] - 3 * world[4 * i + 2] + (i == 1 ? EYES : 0);  // the camera, level behind him
    clip c = { 0 };
    CHECK(read_clip(path, &c));
    // nothing before, at the first moment and after the end
    memcpy(now, game, sizeof now);
    CHECK(!pose(&c, -.1, -1, NULL, now)); CHECK(!pose(&c, 0, -1, NULL, now)); CHECK(!pose(&c, 2, -1, NULL, now)); CHECK(!pose(&c, 9, -1, NULL, now));
    CHECK(!memcmp(now, game, sizeof now));
    // in the middle it is the clip, half a turn around
    CHECK(pose(&c, 1, -1, NULL, now));
    for (int i = 0; i < CLIP_BONES; i++) {
        float m[12]; memcpy(m, frames[30][i], 48);
        for (int k = 0; k < 4; k++) { m[k] = -m[k]; m[8 + k] = -m[8 + k]; }
        CHECK(apart(now[i], m) < 1e-4f);
    }
    // it comes and goes without a jump, no bone is squeezed, and each joint stays between the two
    for (int run = 0; run < 2; run++) {
        float most = 0;
        memcpy(before, game, sizeof before);
        for (double t = 0; t < 2.1; t += .002) {
            memcpy(now, game, sizeof now);
            pose(&c, t, run ? .7 : -1, NULL, now);
            for (int i = 0; i < CLIP_BONES; i++) {
                float a[3], b[3];
                CHECK(stiff(now[i]));
                joint(now[i], h.joints[i], a); joint(before[i], h.joints[i], b);
                for (int k = 0; k < 3; k++) most = fmaxf(most, fabsf(a[k] - b[k]));
            }
            memcpy(before, now, sizeof before);
        }
        printf("run %d: a joint moves at most %.4f m in 2 ms\n", run, most);
        CHECK(most < .01f);
    }
    memcpy(now, game, sizeof now); CHECK(!pose(&c, .7 + FADE_OUT + .01, .7, NULL, now));  // ended early
    // through the front door
    memcpy(now, game, sizeof now); CHECK(!own_clip_pose("h904", now, world)); CHECK(!own_clip_on());
    begin("h904", "emote", false); Sleep(400);
    CHECK(!own_clip_pose("h903", now, world)); CHECK(own_clip_pose("h904", now, world)); CHECK(own_clip_pose("h904-bare", now, world));
    // what hangs on the back: as far from the bone of our body as it was from that of the game's, in the world
    memcpy(now, game, sizeof now);
    CHECK(own_clip_pose("h904", now, world)); CHECK(own_clip_on());
    float hang[12], item[12], want[12], own[12];
    turned(hang, 1, .4f, (float[3]){ 0 }, (float[3]){ h.joints[SPINE][0] + .1f, h.joints[SPINE][1] + .1f, h.joints[SPINE][2] - .15f });
    times(world, game[SPINE], item); times(item, hang, item);
    times(world, now[SPINE], want); times(want, hang, want);
    CHECK(own_clip_carried(item, 7)); CHECK(apart(item, want) < 1e-4f); CHECK(stiff(item));
    CHECK(own_clip_carried(item, 7)); CHECK(apart(item, want) < 1e-4f);  // a second draw with the same place in memory
    memcpy(own, world, sizeof own); memcpy(item, world, sizeof item);
    CHECK(!own_clip_carried(item, 7)); CHECK(!memcmp(own, item, sizeof own));  // somebody who stands there
    // what is in his hand goes with that hand; what is at the height of his feet, or is no place at all, stays
    turned(hang, 2, .1f, (float[3]){ 0 }, (float[3]){ h.joints[RIGHT][0] + .02f, h.joints[RIGHT][1] - .03f, h.joints[RIGHT][2] });
    times(world, game[RIGHT], item); times(item, hang, item);
    times(world, now[RIGHT], want); times(want, hang, want);
    float held[12], low[12], flat[12] = { 0 };
    memcpy(held, item, sizeof held); memcpy(low, item, sizeof low); low[7] = world[7] + .05f; memcpy(flat, item, sizeof flat); flat[0] = flat[1] = flat[2] = 0;
    CHECK(own_clip_carried(held, 7)); CHECK(apart(held, want) < 1e-4f);
    memcpy(own, low, sizeof own); CHECK(!own_clip_carried(low, 7)); CHECK(!memcmp(own, low, sizeof own));
    memcpy(own, flat, sizeof own); CHECK(!own_clip_carried(flat, 7)); CHECK(!memcmp(own, flat, sizeof own));
    // the fire has the order of the body. If it has the place of the body in memory and came first, the clip is not laid over itself
    float fire[CLIP_BONES][12];
    memcpy(fire, game, sizeof fire); CHECK(own_clip_shadow(&fire[0][0], NULL)); CHECK(!memcmp(fire, now, sizeof fire));
    CHECK(own_clip_pose("h904", fire, world)); CHECK(!memcmp(g_drawn.theirs, game, sizeof game)); memcpy(now, fire, sizeof now);
    // the stance of the Super: his arms alone, on the back that he has; one gun
    char stance[300];
    snprintf(stance, sizeof stance, "%s\\characters\\h904\\super-hold.dat", g_opt.data_root);
    o = fopen(stance, "wb"); fwrite(&h, sizeof h, 1, o); fwrite(frames, sizeof frames, 1, o); fclose(o);
    end(); Sleep(350); holding("h904", true, 0); Sleep(300);
    float two[CLIP_BONES][12];
    memcpy(two, game, sizeof two); CHECK(own_clip_pose("h904", two, world));
    for (int i = 0; i < CLIP_BONES; i++) CHECK(stiff(two[i]));
    CHECK(apart(two[RIGHT], game[RIGHT]) > .01f);
    // whatever way the game's back turns, a clip that is all there is what one sees: he stands
    float level[CLIP_BONES][12], high[CLIP_BONES][12], m[12];
    aim to = { .pelvis = game[PELVIS] };
    memcpy(level, game, sizeof level); CHECK(hold(&g_hold, 1, -1, &to, level));
    for (int i = 0; i < CLIP_BONES; i++) { frame(&g_hold, 30, 31, 0, i, m); CHECK(apart(level[i], m) < 1e-4f); }
    // he walks: the legs are the game's
    to.moves = 1; memcpy(high, game, sizeof high); CHECK(hold(&g_hold, 1, -1, &to, high));
    for (int i = 0; i < CLIP_BONES; i++) CHECK((apart(high[i], game[i]) < 1e-4f) == of_legs(i));
    // he looks up: what points ahead (+Z) goes up, the legs stay
    to.moves = 0; to.up = .5f; memcpy(high, game, sizeof high); CHECK(hold(&g_hold, 1, -1, &to, high));
    for (int k = 0; k < 3; k++) {
        float r[12]; back(level[RIGHT], r); times(high[RIGHT], r, r);
        CHECK(fabsf(r[4 * k + 2] - (k == 0 ? 0 : k == 1 ? sinf(.5f) : cosf(.5f))) < 1e-3f);
    }
    CHECK(apart(high[PELVIS], level[PELVIS]) < 1e-5f); CHECK(stiff(high[RIGHT]));
    // the camera says how far up
    float eye[15]; memcpy(eye, world, sizeof eye);
    CHECK(fabsf(aims(eye, game[PELVIS], seconds() + 10).up) < 1e-3f);
    eye[13] -= 3; CHECK(fabsf(aims(eye, game[PELVIS], seconds() + 20).up - .7854f) < .01f);
    g_way.when = 0;
    turned(hang, 2, .1f, (float[3]){ 0 }, (float[3]){ h.joints[RIGHT][0] + .01f, h.joints[RIGHT][1], h.joints[RIGHT][2] });
    times(world, game[RIGHT], item); times(item, hang, item); CHECK(own_clip_carried(item, 7) == CLIP_MOVED);
    turned(hang, 2, .1f, (float[3]){ 0 }, (float[3]){ h.joints[LEFT][0] - .01f, h.joints[LEFT][1], h.joints[LEFT][2] });
    times(world, game[LEFT], low); times(low, hang, low); memcpy(own, low, sizeof own);
    CHECK(own_clip_carried(low, 7) == CLIP_HIDDEN); CHECK(!memcmp(own, low, sizeof own));
    // two guns of one mesh: once one was still in the right hand, both are there, wherever the game's body swings them
    float in[12], swung[12], ours_[12];
    turned(hang, 2, .1f, (float[3]){ 0 }, (float[3]){ h.joints[RIGHT][0] + .01f, h.joints[RIGHT][1], h.joints[RIGHT][2] });
    times(world, game[RIGHT], in); times(in, hang, in);
    for (int i = 0; i < STILL + 1; i++) {
        memcpy(two, game, sizeof two); CHECK(own_clip_pose("h904", two, world)); Sleep(2);
        memcpy(item, in, sizeof item); CHECK(own_clip_carried(item, 500) == CLIP_MOVED);
    }
    times(world, two[RIGHT], ours_); times(ours_, hang, ours_); CHECK(apart(item, ours_) < 1e-3f);
    memcpy(swung, in, sizeof swung); swung[7] += .6f; swung[3] += .3f;
    CHECK(own_clip_carried(swung, 500) == CLIP_MOVED); CHECK(apart(swung, ours_) < 1e-3f);
    memcpy(swung, in, sizeof swung); swung[3] += 5; memcpy(own, swung, sizeof own);
    CHECK(own_clip_carried(swung, 500) == CLIP_STAYS); CHECK(!memcmp(own, swung, sizeof own));  // that of somebody else
    // a mesh of its own for the left one: gone, also away from the hand
    memcpy(low, own, sizeof low); times(world, game[LEFT], low);
    turned(hang, 2, .1f, (float[3]){ 0 }, (float[3]){ h.joints[LEFT][0] - .01f, h.joints[LEFT][1], h.joints[LEFT][2] }); times(low, hang, low);
    CHECK(own_clip_carried(low, 600) == CLIP_HIDDEN); low[7] += .5f; CHECK(own_clip_carried(low, 600) == CLIP_HIDDEN);
    memcpy(low, in, sizeof low); low[7] += .6f; CHECK(own_clip_carried(low, 900) != CLIP_HIDDEN);  // never seen in a hand
    times(world, game[LEFT], low); times(low, hang, low);
    for (double t = .3; t < 5; t += .01) {  // it goes round and does not stop
        memcpy(two, game, sizeof two); CHECK(hold(&g_hold, t, -1, &(aim){ .pelvis = game[PELVIS] }, two)); CHECK(stiff(two[LEFT]));
    }
    holding("h904", false, 0); Sleep(350);
    memcpy(two, game, sizeof two); CHECK(!own_clip_pose("h904", two, world)); CHECK(own_clip_carried(low, 7) == CLIP_STAYS);
    DeleteFileA(stance);
    begin("h904", "emote", false); Sleep(400); memcpy(now, game, sizeof now); CHECK(own_clip_pose("h904", now, world));
    // the shadow has its own order, and more bones
    static float shade[93][12];
    uint8_t order[CLIP_BONES];
    for (int i = 0; i < CLIP_BONES; i++) order[i] = (uint8_t)(92 - i);
    for (int i = 0; i < 93; i++) { shade[i][0] = shade[i][5] = shade[i][10] = 1; shade[i][3] = 5; }
    CHECK(!own_clip_shadow(&shade[0][0], order)); CHECK(shade[92][3] == 5);  // somebody else's
    memset(shade, 0, sizeof shade);
    for (int i = 0; i < CLIP_BONES; i++) { memcpy(shade[92 - i], game[i], 48); shade[92 - i][7] += .2f; }  // an older pose
    for (int twice = 0; twice < 2; twice++) {
        CHECK(own_clip_shadow(&shade[0][0], order));
        for (int i = 0; i < CLIP_BONES; i++) CHECK(!memcmp(shade[92 - i], now[i], 48));
    }
    CHECK(shade[3][5] == 0);
    end(); Sleep(350); CHECK(!own_clip_pose("h904", now, world)); CHECK(!own_clip_on()); CHECK(!own_clip_carried(item, 7));
    // empty hands: before the clip comes, while it plays, and not after it; the back keeps what it has
    float left[12], on_back[12];
    turned(hang, 2, .1f, (float[3]){ 0 }, (float[3]){ h.joints[LEFT][0] - .01f, h.joints[LEFT][1], h.joints[LEFT][2] });
    times(world, game[LEFT], left); times(left, hang, left); left[7] += .01f;
    turned(hang, 1, .4f, (float[3]){ 0 }, (float[3]){ h.joints[SPINE][0] + .1f, h.joints[SPINE][1] + .1f, h.joints[SPINE][2] - .15f });
    times(world, game[SPINE], on_back); times(on_back, hang, on_back);
    waits("h904", "emote");
    memcpy(now, game, sizeof now); CHECK(!own_clip_pose("h904", now, world)); CHECK(!memcmp(now, game, sizeof now)); CHECK(own_clip_on());
    memcpy(own, left, sizeof own); CHECK(own_clip_carried(left, 7) == CLIP_HIDDEN); CHECK(!memcmp(own, left, sizeof own));
    memcpy(item, on_back, sizeof item); CHECK(own_clip_carried(item, 7) == CLIP_STAYS); CHECK(!memcmp(item, on_back, sizeof item));
    CHECK(!own_clip_shadow(&now[0][0], NULL)); CHECK(!memcmp(now, game, sizeof now));
    CHECK(!own_clip_pose("h903", now, world)); CHECK(!own_clip_on()); CHECK(own_clip_carried(left, 7) == CLIP_STAYS);  // not in the hands of another
    end(); CHECK(!own_clip_pose("h904", now, world)); CHECK(!own_clip_on()); CHECK(own_clip_carried(left, 7) == CLIP_STAYS);  // nothing came of it
    waits("h904", "emote"); begin("h904", "emote", true); Sleep(400);
    memcpy(now, game, sizeof now); CHECK(own_clip_pose("h904", now, world));
    CHECK(own_clip_carried(left, 7) == CLIP_HIDDEN); CHECK(!memcmp(own, left, sizeof own)); CHECK(own_clip_carried(item, 7) == CLIP_MOVED);
    end(); Sleep(350); memcpy(now, game, sizeof now); CHECK(!own_clip_pose("h904", now, world)); CHECK(own_clip_carried(left, 7) == CLIP_STAYS);
    begin("h904", "emote", false); Sleep(400);
    memcpy(now, game, sizeof now); CHECK(own_clip_pose("h904", now, world)); CHECK(own_clip_carried(left, 7) == CLIP_MOVED);
    waits("h904", "x"); Sleep(350); memcpy(now, game, sizeof now); CHECK(!own_clip_pose("h904", now, world)); CHECK(!own_clip_on());  // has no file
    char said[32] = "h903-9999-second-right-bare-h";
    CHECK(ends(said, "-h") && ends(said, "-bare") && !ends(said, "-wait") && !strcmp(said, "h903-9999-second-right"));
    begin("h905", "emote", false); Sleep(100); CHECK(!own_clip_pose("h905", now, world));  // has no file
    CHECK(!strcmp(named("h904-12"), "emote")); CHECK(!strcmp(named("h904-9999-second"), "second")); CHECK(!strcmp(named("h904-1-super"), "super"));
    CHECK(!named("h904")); CHECK(!named("")); CHECK(!named("..\\x-1")); CHECK(!strcmp(named("h903-9999-second-right"), "second-right")); CHECK(!named("h903-1-second-up")); CHECK(!strcmp(named("h903-1-super-shot"), "super-shot")); CHECK(!named("h903-1-super-hold")); CHECK(!named("h904-1-x")); CHECK(!named("h904-1-")); CHECK(!named("h904-1..\\super"));
    // a Super in which he goes where he likes: empty hands until the stance is over, and the pose is that of the way he goes, legs and all
    CHECK(!strcmp(named("h904-9999-super-blink-right"), "super-blink-right")); CHECK(!strcmp(named("h904-1-super-charge"), "super-charge")); CHECK(!named("h904-1-super-move"));
    static const char *const files[5] = { "super-hold", "super-move", "super-move-back", "super-move-left", "super-move-right" };
    static float poses[5][2][CLIP_BONES][12];
    char many[5][300];
    header two_ = h; two_.frames = 2;
    for (int n = 0; n < 5; n++) {
        for (int i = 0; i < CLIP_BONES; i++) for (int f = 0; f < 2; f++) turned(poses[n][f][i], .3f * n, .1f * n, h.joints[i], (float[3]){ h.joints[i][0] + .03f * n, h.joints[i][1], h.joints[i][2] });
        snprintf(many[n], sizeof many[n], "%s\\characters\\h904\\%s.dat", g_opt.data_root, files[n]);
        o = fopen(many[n], "wb"); fwrite(&two_, sizeof two_, 1, o); fwrite(poses[n], sizeof poses[n], 1, o); fclose(o);
    }
    end(); Sleep(350);
    holding("h904", true, 0); begin("h904", "super-blink", EMPTY);  // has no file: the stance goes on
    CHECK(g_move[AHEAD].frames && g_move[RIGHTWARD].frames);
    g_hold_began = seconds() - 2;
    static const float goes[5][2] = { { 0, 0 }, { 0, 4 }, { 0, -4 }, { 4, 0 }, { -4, 0 } };  // to his left, ahead
    for (int n = 0; n < 5; n++) {
        memset(&g_way, 0, sizeof g_way);
        float at[15]; memcpy(at, world, sizeof at);
        for (int k = 0; k < 3; k++) g_way.at[k] = at[4 * k + 3];
        for (int i = 0; i < 90; i++) {
            for (int k = 0; k < 3; k++) { const float by = (goes[n][0] * world[4 * k] + goes[n][1] * world[4 * k + 2]) * .005f; at[4 * k + 3] += by; at[12 + k] += by; }
            g_way.when = seconds() - .005;  // as if so much time had gone by
            memcpy(two, game, sizeof two); CHECK(own_clip_pose("h904", two, at));
        }
        for (int i = 0; i < CLIP_BONES; i++) { float q[12]; memcpy(q, poses[n][0][i], 48); for (int k = 0; k < 4; k++) { q[k] = -q[k]; q[8 + k] = -q[8 + k]; } q[7] += HOVERS; CHECK(stiff(two[i])); CHECK(apart(two[i], q) < 2e-2f); }
    }
    // he rises and comes down without a jump
    CHECK(hovers(0, -1) == 0 && hovers(2, -1) == HOVERS && hovers(2, 2 - FADE_OUT) == 0);
    for (double t = .01; t < 3; t += .01) CHECK(fabsf(hovers(t, 2) - hovers(t - .01, 2)) < .02f);
    memcpy(two, game, sizeof two); CHECK(own_clip_pose("h904", two, world));
    memcpy(item, own, sizeof item); CHECK(own_clip_carried(item, 7) == CLIP_HIDDEN);
    // he gathers and lets go: no joint jumps on the way from the one into the other, also if the blast comes late
    char both[2][300];
    for (int n = 0; n < 2; n++) {
        snprintf(both[n], sizeof both[n], "%s\\characters\\h904\\%s.dat", g_opt.data_root, n ? "super-shot" : "super-charge");
        o = fopen(both[n], "wb"); fwrite(&h, sizeof h, 1, o); fwrite(frames, sizeof frames, 1, o); fclose(o);
    }
    for (int i = 0; i < 3; i++) g_way.at[i] = world[4 * i + 3];
    g_way.moves = 0;
    begin("h904", "super-charge", EMPTY); g_began = seconds() - 2.2;
    memcpy(before, game, sizeof before); CHECK(own_clip_pose("h904", before, world));
    begin("h904", "super-shot", EMPTY); CHECK(g_gathered.frames);
    memcpy(now, game, sizeof now); CHECK(own_clip_pose("h904", now, world));
    for (int i = 0; i < CLIP_BONES; i++) CHECK(apart(now[i], before[i]) < 2e-2f);
    Sleep(250); memcpy(now, game, sizeof now); CHECK(own_clip_pose("h904", now, world)); CHECK(apart(now[RIGHT], before[RIGHT]) > .1f);
    begin("h904", "super-charge", EMPTY); g_began = seconds() - 8;  // he holds it, in the last pose
    memcpy(two, game, sizeof two); CHECK(own_clip_pose("h904", two, world)); CHECK(apart(two[RIGHT], before[RIGHT]) < 2e-2f);
    g_began = seconds() - 2 - LINGERS - FADE_OUT - 1;  // nobody says that it is over: the stance is back
    memcpy(now, game, sizeof now); memcpy(two, game, sizeof two); own_clip_pose("h904", now, world); floats(seconds() - g_hold_began, -1, &(aim){ .pelvis = game[PELVIS] }, two);
    two[RIGHT][7] += HOVERS;
    CHECK(apart(now[RIGHT], two[RIGHT]) < 1e-3f); CHECK(!g_gathered.frames);
    for (int n = 0; n < 2; n++) DeleteFileA(both[n]);
    holding("h904", false, 0); CHECK(!bare(seconds())); end(); Sleep(350);
    for (int n = 1; n < 5; n++) DeleteFileA(many[n]);
    holding("h904", true, 0); CHECK(g_hold.frames && !g_move[AHEAD].frames); holding("h904", false, 0); Sleep(350);
    DeleteFileA(many[0]);
    // first person: after first-near.dat the game's arms come up, but only if its own hands have gone down out of the picture
    for (int sink = 0; sink < 2; sink++) {
        static float near_[FRAMES][CLIP_BONES][12];
        for (int f = 0; f < FRAMES; f++) for (int i = 0; i < CLIP_BONES; i++) turned(near_[f][i], 0, 0, h.joints[i], (float[3]){ 0, sink && f > 50 ? .6f : 1.5f, -.5f });
        snprintf(both[0], sizeof both[0], "%s\\characters\\h904\\first-near.dat", g_opt.data_root);
        o = fopen(both[0], "wb"); fwrite(&h, sizeof h, 1, o); fwrite(near_, sizeof near_, 1, o); fclose(o);
        float down = -1;
        begin("h904", "first", BARE);
        CHECK(own_clip_near("h904", now, &down) == NEAR_BARE);
        g_began = seconds() - 2.05; CHECK(own_clip_near("h904", now, &down) == (sink ? NEAR_BACK : NEAR_NONE)); CHECK(sink ? down > .2f && down < BELOW : down < 0);
        g_began = seconds() - 2 - COMES - .1; CHECK(own_clip_near("h904", now, &down) == NEAR_NONE);
    }
    DeleteFileA(both[0]);
    // a file that is too short, or has a number that is none
    o = fopen(path, "wb"); fwrite(&h, sizeof h, 1, o); fwrite(frames, sizeof frames - 4, 1, o); fclose(o); CHECK(!read_clip(path, &c));
    frames[3][3][3] = NAN; o = fopen(path, "wb"); fwrite(&h, sizeof h, 1, o); fwrite(frames, sizeof frames, 1, o); fclose(o); CHECK(!read_clip(path, &c));
    DeleteFileA(path);
    printf(g_bad ? "%d wrong\n" : "all right\n", g_bad);
    return g_bad != 0;
}
