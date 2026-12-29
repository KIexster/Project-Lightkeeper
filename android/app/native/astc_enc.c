// A fast ASTC 4x4 encoder. One partition, one line through the colours, all 16 weights stored:
//   opaque blocks   RGB endpoints (6 values of 192 levels), weights of 4 bits
//   with alpha      RGBA endpoints (8 values of 192 levels), weights of 3 bits, or two planes (colour, alpha) with weights of 2 bits
//   one colour      a void-extent block, exact
// Block layout and tables: Khronos Data Format Specification, ASTC.
#include "common.h"
#include "astc_enc.h"

// ---- integer sequences ----
typedef struct { uint64_t lo, hi; } bits128;
static inline void put(bits128 *b, unsigned at, unsigned n, uint64_t v) {
    v &= n < 64 ? (1ull << n) - 1 : ~0ull;
    if (at < 64) { b->lo |= v << at; if (at + n > 64) b->hi |= v >> (64 - at); } else b->hi |= v << (at - 64);
}
static uint8_t g_trits[243];     // five trits (base 3 number, the first one lowest) -> the 8 bits T
typedef struct { int levels, bits; uint8_t un[192], near[256]; } quant;  // trit * 2^bits + low bits -> 0..255, and back
static quant g_q192, g_q48;

static void decode_trits(int T, int t[5]) {
    int b[8], C;
    for (int i = 0; i < 8; i++) b[i] = T >> i & 1;
    if ((T >> 2 & 7) == 7) { C = (T >> 5 & 7) << 2 | (T & 3); t[4] = t[3] = 2; }
    else {
        C = T & 31;
        if ((T >> 5 & 3) == 3) { t[4] = 2; t[3] = b[7]; } else { t[4] = b[7]; t[3] = T >> 5 & 3; }
    }
    if ((C & 3) == 3) { t[2] = 2; t[1] = C >> 4 & 1; t[0] = (C >> 3 & 1) << 1 | ((C >> 2 & 1) & ~(C >> 3 & 1) & 1); }
    else if ((C >> 2 & 3) == 3) { t[2] = 2; t[1] = 2; t[0] = C & 3; }
    else { t[2] = C >> 4 & 1; t[1] = C >> 2 & 3; t[0] = (C >> 1 & 1) << 1 | ((C & 1) & ~(C >> 1 & 1) & 1); }
}
static void make_quant(quant *q, int bits) {  // the colour values of a range with trits
    static const int mul[7] = { 0, 204, 93, 44, 22, 11, 5 };
    q->bits = bits;
    q->levels = 3 << bits;
    for (int v = 0; v < q->levels; v++) {
        int trit = v >> bits, m = v & ((1 << bits) - 1), A = m & 1 ? 0x1ff : 0, x = m >> 1, B = 0;
        switch (bits) {
        case 3: B = x << 7 | x << 2 | x; break;                             // cb000cbcb
        case 4: B = x << 6 | x; break;                                      // dcb000dcb
        case 5: B = x << 5 | x >> 2; break;                                 // edcb000ed
        case 6: B = x << 4 | x >> 4; break;                                 // fedcb000f
        }
        int T = trit * mul[bits] + B;
        T ^= A;
        q->un[v] = (uint8_t)((A & 0x80) | T >> 2);
    }
    for (int c = 0; c < 256; c++) {
        int best = 1 << 30;
        for (int v = 0; v < q->levels; v++) { int d = abs(q->un[v] - c); if (d < best) { best = d; q->near[c] = (uint8_t)v; } }
    }
}
void astc_enc_init(void) {
    static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
    static bool done;
    pthread_mutex_lock(&lock);
    if (!done) {
        for (int T = 255; T >= 0; T--) {
            int t[5];
            decode_trits(T, t);
            g_trits[t[0] + 3 * t[1] + 9 * t[2] + 27 * t[3] + 81 * t[4]] = (uint8_t)T;
        }
        make_quant(&g_q48, 4);
        make_quant(&g_q192, 6);
        done = true;
    }
    pthread_mutex_unlock(&lock);
}
static void put_colours(bits128 *b, unsigned at, const quant *q, const uint8_t *v, int n) {
    int k = q->bits;
    static const uint8_t from[5] = { 0, 2, 4, 5, 7 }, many[5] = { 2, 2, 1, 2, 1 };
    for (int i = 0; i < n; i += 5) {
        int num = 0, mul = 1;
        for (int j = 0; j < 5; j++, mul *= 3) num += (i + j < n ? v[i + j] >> k : 0) * mul;
        int T = g_trits[num];
        for (int j = 0; j < 5 && i + j < n; j++) {
            put(b, at, (unsigned)k, v[i + j] & ((1u << k) - 1));
            at += (unsigned)k;
            put(b, at, many[j], (uint64_t)(T >> from[j]));
            at += many[j];
        }
    }
}
static inline uint64_t reverse64(uint64_t x) {
    x = (x >> 1 & 0x5555555555555555ull) | (x & 0x5555555555555555ull) << 1;
    x = (x >> 2 & 0x3333333333333333ull) | (x & 0x3333333333333333ull) << 2;
    x = (x >> 4 & 0x0F0F0F0F0F0F0F0Full) | (x & 0x0F0F0F0F0F0F0F0Full) << 4;
    return __builtin_bswap64(x);
}

// Block modes with a 4 x 4 grid: weights of 4 bits (range 0..15), of 3 bits (0..7), and two planes of 2 bits (0..3)
#define MODE(r, h, d) (((r) >> 1 & 3) | ((r) & 1) << 4 | 2 << 5 | (h) << 9 | (d) << 10)
enum { MODE_16 = MODE(4, 1, 0), MODE_8 = MODE(7, 0, 0), MODE_4D = MODE(4, 0, 1) };

static void finish(uint8_t out[16], int mode, int cem, const quant *q, const uint8_t *v, int n, uint64_t weights, int plane2) {
    bits128 b = { 0, 0 };
    put(&b, 0, 11, (uint64_t)mode);
    put(&b, 13, 4, (uint64_t)cem);  // bits 11 and 12: one partition
    put_colours(&b, 17, q, v, n);
    b.hi |= reverse64(weights);     // the weights come from the top of the block, bit by bit
    if (plane2 >= 0) put(&b, 62, 2, (uint64_t)plane2);  // the channel of the second plane, right below the weights
    memcpy(out, &b.lo, 8);
    memcpy(out + 8, &b.hi, 8);
}
static void void_extent(const uint8_t c[4], uint8_t out[16]) {
    static const uint8_t head[8] = { 0xFC, 0xFD, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF };
    memcpy(out, head, 8);
    for (int i = 0; i < 4; i++) out[8 + 2 * i] = out[9 + 2 * i] = c[i];
}

// ---- the encoder ----
static const uint8_t W16[16] = { 0, 4, 8, 12, 17, 21, 25, 29, 35, 39, 43, 47, 52, 56, 60, 64 };
static const uint8_t W8[8] = { 0, 9, 18, 27, 37, 46, 55, 64 };
static const uint8_t W4[4] = { 0, 21, 43, 64 };

// The ends of the line through n channels of the 16 pixels
static void fit(const uint8_t *px, int n, float lo[4], float hi[4]) {
    float mean[4] = { 0 }, d[16][4], c[4][4] = { { 0 } };
    for (int i = 0; i < 16; i++) for (int k = 0; k < n; k++) mean[k] += px[4 * i + k];
    for (int k = 0; k < n; k++) mean[k] /= 16;
    for (int i = 0; i < 16; i++) for (int k = 0; k < n; k++) d[i][k] = px[4 * i + k] - mean[k];
    for (int a = 0; a < n; a++) for (int b = a; b < n; b++) {
        float s = 0;
        for (int i = 0; i < 16; i++) s += d[i][a] * d[i][b];
        c[a][b] = c[b][a] = s;
    }
    int big = 0;
    for (int k = 1; k < n; k++) if (c[k][k] > c[big][big]) big = k;
    float v[4] = { 0 };
    for (int k = 0; k < n; k++) v[k] = c[big][k];
    for (int it = 0; it < 4; it++) {
        float w[4] = { 0 }, m = 1e-9f;
        for (int a = 0; a < n; a++) for (int b = 0; b < n; b++) w[a] += c[a][b] * v[b];
        for (int k = 0; k < n; k++) m = __builtin_fabsf(w[k]) > m ? __builtin_fabsf(w[k]) : m;
        for (int k = 0; k < n; k++) v[k] = w[k] / m;
    }
    float len = 1e-9f, a = 1e9f, z = -1e9f;
    for (int k = 0; k < n; k++) len += v[k] * v[k];
    for (int i = 0; i < 16; i++) {
        float t = 0;
        for (int k = 0; k < n; k++) t += d[i][k] * v[k];
        t /= len;
        if (t < a) a = t;
        if (t > z) z = t;
    }
    for (int k = 0; k < n; k++) { lo[k] = mean[k] + a * v[k]; hi[k] = mean[k] + z * v[k]; }
}
static inline int clamp8(float x) { return x <= 0 ? 0 : x >= 255 ? 255 : (int)(x + 0.5f); }

// Quantises the ends, picks the weights, and says how large the error is. The brighter end has to come second (else the block means
// something different, "blue contraction").
static uint32_t choose(const uint8_t *px, int n, const float lo[4], const float hi[4], const quant *q, const uint8_t *W, int levels,
                       uint8_t code[8], uint8_t w[16]) {
    int e0[4], e1[4], c0[4], c1[4], s0 = 0, s1 = 0;
    for (int k = 0; k < n; k++) {
        c0[k] = q->near[clamp8(lo[k])];
        c1[k] = q->near[clamp8(hi[k])];
        e0[k] = q->un[c0[k]];
        e1[k] = q->un[c1[k]];
        if (k < 3) { s0 += e0[k]; s1 += e1[k]; }
    }
    if (n >= 3 && s1 < s0) for (int k = 0; k < n; k++) { int t = e0[k]; e0[k] = e1[k]; e1[k] = t; t = c0[k]; c0[k] = c1[k]; c1[k] = t; }
    float dir[4], len = 1e-9f;
    for (int k = 0; k < n; k++) { dir[k] = (float)(e1[k] - e0[k]); len += dir[k] * dir[k]; }
    uint32_t err = 0;
    int pal[16][4];
    for (int j = 0; j < levels; j++) for (int k = 0; k < n; k++) pal[j][k] = (e0[k] * (64 - W[j]) + e1[k] * W[j] + 32) >> 6;
    for (int i = 0; i < 16; i++) {
        float t = 0;
        for (int k = 0; k < n; k++) t += (px[4 * i + k] - e0[k]) * dir[k];
        int j = (int)(t / len * (float)(levels - 1) + 0.5f);
        j = j < 0 ? 0 : j >= levels ? levels - 1 : j;
        w[i] = (uint8_t)j;
        for (int k = 0; k < n; k++) { int x = px[4 * i + k] - pal[j][k]; err += (uint32_t)(x * x); }
    }
    for (int k = 0; k < n; k++) { code[2 * k] = (uint8_t)c0[k]; code[2 * k + 1] = (uint8_t)c1[k]; }
    return err;
}
// Better ends for the weights that were chosen (least squares)
static bool refine(const uint8_t *px, int n, const uint8_t *W, const uint8_t w[16], float lo[4], float hi[4]) {
    float aa = 0, ab = 0, bb = 0, ax[4] = { 0 }, bx[4] = { 0 };
    for (int i = 0; i < 16; i++) {
        float b = W[w[i]] / 64.0f, a = 1 - b;
        aa += a * a; ab += a * b; bb += b * b;
        for (int k = 0; k < n; k++) { ax[k] += a * px[4 * i + k]; bx[k] += b * px[4 * i + k]; }
    }
    float det = aa * bb - ab * ab;
    if (det < 1e-4f) return false;
    for (int k = 0; k < n; k++) { lo[k] = (ax[k] * bb - bx[k] * ab) / det; hi[k] = (bx[k] * aa - ax[k] * ab) / det; }
    return true;
}
static uint32_t best_line(const uint8_t *px, int n, const quant *q, const uint8_t *W, int levels, uint8_t code[8], uint8_t w[16]) {
    float lo[4], hi[4];
    fit(px, n, lo, hi);
    uint32_t err = choose(px, n, lo, hi, q, W, levels, code, w);
    if (err > 8 && refine(px, n, W, w, lo, hi)) {
        uint8_t c2[8], w2[16];
        uint32_t e2 = choose(px, n, lo, hi, q, W, levels, c2, w2);
        if (e2 < err) { err = e2; memcpy(code, c2, 8); memcpy(w, w2, 16); }
    }
    return err;
}

void astc_encode_4x4(const uint8_t px[64], uint8_t out[16]) {
    uint32_t p[16], same = 1;
    uint8_t a0 = 255, a1 = 0;
    memcpy(p, px, 64);
    for (int i = 0; i < 16; i++) {
        same &= p[i] == p[0];
        if (px[4 * i + 3] < a0) a0 = px[4 * i + 3];
        if (px[4 * i + 3] > a1) a1 = px[4 * i + 3];
    }
    if (same) { void_extent(px, out); return; }
    uint8_t code[8], w[16];
    uint64_t bits = 0;
    if (a0 == 255) {
        best_line(px, 3, &g_q192, W16, 16, code, w);
        for (int i = 0; i < 16; i++) bits |= (uint64_t)w[i] << 4 * i;
        finish(out, MODE_16, 8, &g_q192, code, 6, bits, -1);
        return;
    }
    uint32_t err = best_line(px, 4, &g_q192, W8, 8, code, w);
    if (err > 16 * 4 * 16) {  // colour and alpha do not go together: a plane for each
        uint8_t cc[8], ca[8], wc[16], wa[16], al[64];
        for (int i = 0; i < 16; i++) al[4 * i] = px[4 * i + 3];
        uint32_t e2 = best_line(px, 3, &g_q48, W4, 4, cc, wc);
        float lo[4] = { a0 }, hi[4] = { a1 };
        e2 += choose(al, 1, lo, hi, &g_q48, W4, 4, ca, wa);
        if (e2 < err) {
            uint8_t v[8] = { cc[0], cc[1], cc[2], cc[3], cc[4], cc[5], ca[0], ca[1] };
            for (int i = 0; i < 16; i++) bits |= (uint64_t)(wc[i] | wa[i] << 2) << 4 * i;
            finish(out, MODE_4D, 12, &g_q48, v, 8, bits, 3);
            return;
        }
    }
    for (int i = 0; i < 16; i++) bits |= (uint64_t)w[i] << 3 * i;
    finish(out, MODE_8, 12, &g_q192, code, 8, bits, -1);
}

// BC7 mode 6 is one line, too, with 16 weights that are almost the same as ours: without alpha it can be taken over
bool astc_from_bc7_mode6(const uint8_t s[16], uint8_t out[16]) {
    if ((s[0] & 0x7f) != 0x40) return false;
    uint64_t lo, hi;
    memcpy(&lo, s, 8);
    memcpy(&hi, s + 8, 8);
    int e[4][2], p0 = (int)(lo >> 63), p1 = (int)(hi & 1), s0 = 0, s1 = 0;
    for (int k = 0; k < 4; k++) { e[k][0] = (int)(lo >> (7 + 14 * k) & 127) << 1 | p0; e[k][1] = (int)(lo >> (14 + 14 * k) & 127) << 1 | p1; }
    if (e[3][0] != 255 || e[3][1] != 255) return false;
    uint64_t w = (hi >> 1 & 7) | (hi >> 4) << 4;  // the first weight has 3 bits
    uint8_t v[6];
    for (int k = 0; k < 3; k++) { v[2 * k] = g_q192.near[e[k][0]]; v[2 * k + 1] = g_q192.near[e[k][1]]; s0 += g_q192.un[v[2 * k]]; s1 += g_q192.un[v[2 * k + 1]]; }
    if (s1 < s0) { for (int k = 0; k < 3; k++) { uint8_t t = v[2 * k]; v[2 * k] = v[2 * k + 1]; v[2 * k + 1] = t; } w = ~w; }
    finish(out, MODE_16, 8, &g_q192, v, 6, w, -1);
    return true;
}
