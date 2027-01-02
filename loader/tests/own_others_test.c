// own_others.c without the game: own_others_test.exe
#define OWN_OTHERS_TEST
#include "../src/own_others.c"
static int g_bad;
#define CHECK(x) do { if (!(x)) { g_bad++; printf("WRONG, line %d: %s\n", __LINE__, #x); } } while (0)
static int who(float x, float z, long frame, char *role) { const float at[3] = { x, 1, z }; role[0] = 0; return own_others_who(at, frame, role, NULL); }
int main(void) {
    char r[OTHERS_ROLE + 1];
    double t = seconds();
    CHECK(who(0, 0, 1, r) == WHO_UNKNOWN); CHECK(!own_others_any());
    said("1 me 0 1 0", t); CHECK(!own_others_any()); CHECK(who(0, 0, 1, r) == WHO_UNKNOWN);  // nobody but the player
    said("1 me 0 1 0\n2 h904 3 1 0\n3 none -3 1 0", t); CHECK(own_others_any());
    CHECK(who(.2f, 0, 1, r) == WHO_ME); CHECK(who(2.8f, 0, 1, r) == WHO_OTHER && !strcmp(r, "h904")); CHECK(who(-3, 0, 1, r) == WHO_GAMES);
    CHECK(who(30, 0, 1, r) == WHO_UNKNOWN);  // of nobody
    // two run through each other: each stays who he is
    float a = 0, b = 2.8f;
    for (int f = 2; f < 60; f++) { a += .05f; b -= .05f; CHECK(who(a, .5f, f, r) == WHO_ME); CHECK(who(b, 0, f, r) == WHO_OTHER); }
    // the emulator is ahead of what the client shows
    said("1 me 5 1 0\n2 h904 2 1 0\n3 none -3 1 0", t + .1); CHECK(who(b, 0, 60, r) == WHO_OTHER);
    // a second game's place is gone: nothing is left of it
    said("", t + 1); CHECK(!own_others_any()); CHECK(who(b, 0, 61, r) == WHO_UNKNOWN);
    // mixed up, and both have stood for a while: set right again
    said("1 me 0 1 0\n2 h903 2 1 0", t); CHECK(who(1.9f, 0, 70, r) == WHO_OTHER);
    g_ones[0].drawn[0] = 2; g_ones[0].drawn[1] = 1; g_ones[0].frame = 70; g_ones[1].frame = -9;
    said("1 me 0 1 0\n2 h903 2 1 0", t + 2); CHECK(who(2, 0, 71, r) == WHO_OTHER); CHECK(who(0, 0, 71, r) == WHO_ME);
    said("x\n4 h904 nan 1 0\n5 h904 1 1\n", t); CHECK(!own_others_any());
    char k[OTHERS_KNIVES][OTHERS_ROLE + 1];
    float o[OTHERS_KNIVES][12];
    said("1 me 0 1 0\n2 h903 2 1 0\nk 8 h903 0.1 0.5 0 1 0 0 1 10\nk 9 h903 x", 50);
    CHECK(in_the_air(50.15, k, o) == 1 && !strcmp(k[0], "h903")); CHECK(fabsf(o[0][11] - 5) < .01f && fabsf(o[0][7] - 1) < .01f && o[0][10] > .99f);
    CHECK(o[0][0] * (o[0][5] * o[0][10] - o[0][6] * o[0][9]) - o[0][1] * (o[0][4] * o[0][10] - o[0][6] * o[0][8]) + o[0][2] * (o[0][4] * o[0][9] - o[0][5] * o[0][8]) > .99f);
    said("1 me 0 1 0\n2 h903 2 1 0\nk 8 h903 0.3 0.5 0 1 0 0 1 10", 50.1); in_the_air(50.15, k, o); CHECK(fabsf(o[0][11] - 5) < .01f);  // it goes on evenly
    CHECK(!in_the_air(50.45, k, o));
    said("1 me 0 1 0\n2 h903 2 1 0\nc 2 0.15", seconds()); CHECK(own_others_plays(2) > .14 && own_others_plays(2) < .3); CHECK(own_others_plays(1) < 0);
    printf(g_bad ? "%d wrong\n" : "all right\n", g_bad);
    return g_bad != 0;
}
