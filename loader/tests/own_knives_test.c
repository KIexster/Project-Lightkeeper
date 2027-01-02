// The way of the knives without the game: own_knives_test.exe
#include "../src/own_knives.c"
int g_log_level;
void log_msg(int level, const char *tag, const char *fmt, ...) { }
int net_local_http_get(const char *url, char **body, size_t *len) { *body = NULL; *len = 0; return 0; }
static int g_bad;
#define CHECK(x) do { if (!(x)) { g_bad++; printf("WRONG, line %d: %s\n", __LINE__, #x); } } while (0)
int main(void) {
    const float hand[3] = { 1, 2, 3 }, other[3] = { 50, 50, 50 };
    float o[KNIVES_MOST][12];
    int fly;
    said("", 1); CHECK(own_knives_release("h903") < 0); CHECK(!flying(hand, 1, o, &fly));
    said("h903 0.200", 1); CHECK(fabs(own_knives_release("h903") - .2) < 1e-6); CHECK(own_knives_release("h904") < 0);
    said("h903 0.200\n70 0 1.00 1 2 13\n71 5 1.00 1 2 13\nrubbish\n72 9 1 1 1 1", 10);
    CHECK(flying(hand, 10, o, &fly) == 2);
    CHECK(fabsf(o[0][3] - 1) < .01f && fabsf(o[0][7] - 2) < .01f && fabsf(o[0][11] - 3) < .01f);  // from his hand
    CHECK(flying(other, 10.5, o, &fly) == 2);  // the hand goes on, they don't go with it
    CHECK(fabsf(o[0][11] - 8) < .01f && fabsf(o[0][3] - o[1][3]) > .5f);  // half way, and spread
    for (int k = 0; k < 2; k++) {
        const float *m = o[k], d = m[0] * (m[5] * m[10] - m[6] * m[9]) - m[1] * (m[4] * m[10] - m[6] * m[8]) + m[2] * (m[4] * m[9] - m[5] * m[8]);
        CHECK(fabsf(d - 1) < .001f); CHECK(m[10] > .9f);  // turned only, the point ahead
    }
    said("h903 0.200\n70 0 1.00 1 2 23\n71 5 1.00 1 2 13", 10.6);  // it has hit elsewhere
    CHECK(flying(other, 10.99, o, &fly) == 2); CHECK(o[0][11] > 22 && o[1][11] < 13.1f);
    CHECK(!flying(other, 11, o, &fly));
    said("h903 0.200", 12); CHECK(!flying(hand, 12, o, &fly));
    said("h903 0.200\n80 0 1.00 1 2 13 1.5 0 13 0\n81 1 1.00 1 2 13", 20);  // the first one stays, and the second does not read on in the next line
    CHECK(flying(hand, 20.5, o, &fly) == 2 && fly == 2);
    CHECK(flying(hand, 21.15, o, &fly) == 1 && !fly); CHECK(o[0][7] < 2 && o[0][7] > .2f);  // it falls
    CHECK(flying(hand, 29, o, &fly) == 1); CHECK(fabsf(o[0][3] - 1.5f) < .001f && fabsf(o[0][7] - DEEP) < .001f && o[0][6] < -.8f);  // and lies there, its tip down
    CHECK(fabsf(o[0][0] * o[0][0] + o[0][4] * o[0][4] + o[0][8] * o[0][8] - 1) < .001f);
    said("h903 0.200\n80 0 1.00 1 2 13 1.5 0 13 0\n90 0 1.00 1 2 13 1.5 0 13 0", 30); CHECK(flying(hand, 30.5, o, &fly) == 2 && fly == 1);  // another throw
    said("h903 0.200", 31); CHECK(!flying(hand, 31, o, &fly));  // picked up
    puts(g_bad ? "own_knives: WRONG" : "own_knives: all right");
    return g_bad != 0;
}
