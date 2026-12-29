// The mod menu: a layered window over that of the game, opened with F1 or Insert. The server says what is in it, as lines of text
// (GET /mods, server/mods.py), and hears what the player changes (GET /mods?set=ID&v=VALUE). A second, see-through window shows the
// position while the menu is closed. Both belong to the thread of the game's window, and never take the focus from it.
//
//   page|Name                                             the rows after it are on this page
//   head|Text        note|Text        info|id|Label|Text
//   toggle|id|Label|0 or 1|Hint       button|id|Label|Hint
//   slider|id|Label|value|from|to|step|unit
//   search|Hint                       a line to type in: only the "go" rows with this text are shown
//   go|id|Label|Hint                  one of a long list
//   hud|Text                          what is shown while the menu is closed
//   say|number|Text                   a short message, once for each number
#include "menu.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int net_local_http_get(const char *url, char **body, size_t *len);
#define OPEN_KEY VK_F1
#define OPEN_KEY2 VK_INSERT
#define WM_MODEL (WM_APP + 1)

// ---- GDI+, by its flat interface ----
typedef struct { float x, y, w, h; } rectf;
#define GP(X) X(GdiplusStartup, (ULONG_PTR *, const void *, void *)) X(GdipCreateBitmapFromScan0, (int, int, int, int, void *, void **)) X(GdipGetImageGraphicsContext, (void *, void **)) \
    X(GdipDeleteGraphics, (void *)) X(GdipDisposeImage, (void *)) X(GdipSetSmoothingMode, (void *, int)) X(GdipSetTextRenderingHint, (void *, int)) X(GdipGraphicsClear, (void *, UINT32)) \
    X(GdipCreateSolidFill, (UINT32, void **)) X(GdipDeleteBrush, (void *)) X(GdipCreatePen1, (UINT32, float, int, void **)) X(GdipDeletePen, (void *)) X(GdipFillRectangle, (void *, void *, float, float, float, float)) \
    X(GdipCreatePath, (int, void **)) X(GdipAddPathArc, (void *, float, float, float, float, float, float)) X(GdipClosePathFigure, (void *)) X(GdipDeletePath, (void *)) X(GdipFillPath, (void *, void *, void *)) X(GdipDrawPath, (void *, void *, void *)) \
    X(GdipFillEllipse, (void *, void *, float, float, float, float)) X(GdipCreateFontFamilyFromName, (const wchar_t *, void *, void **)) X(GdipCreateFont, (void *, float, int, int, void **)) X(GdipDeleteFont, (void *)) \
    X(GdipStringFormatGetGenericTypographic, (void **)) X(GdipCloneStringFormat, (void *, void **)) X(GdipSetStringFormatFlags, (void *, int)) X(GdipSetStringFormatTrimming, (void *, int)) X(GdipSetStringFormatAlign, (void *, int)) X(GdipSetStringFormatLineAlign, (void *, int)) \
    X(GdipDrawString, (void *, const wchar_t *, int, void *, const rectf *, void *, void *)) X(GdipMeasureString, (void *, const wchar_t *, int, void *, const rectf *, void *, rectf *, int *, int *)) X(GdipSetClipRect, (void *, float, float, float, float, int)) X(GdipResetClip, (void *))
#define X(n, a) static int (WINAPI *n) a;
GP(X)
#undef X
static void *g_format, *g_family[2];

static bool gdip(void) {
    static int ok;
    if (ok) return ok > 0;
    HMODULE m = LoadLibraryW(L"gdiplus.dll");
    ok = m ? 1 : -1;
#define X(n, a) if (m && !(n = (void *)GetProcAddress(m, #n))) ok = -1;
    GP(X)
#undef X
    ULONG_PTR token; struct { UINT32 v; void *cb; BOOL a, b; } in = { 1 };
    if (ok < 0 || GdiplusStartup(&token, &in, NULL)) { ok = -1; LOGW("menu: no GDI+"); return false; }
    void *f = NULL;
    GdipStringFormatGetGenericTypographic(&f); GdipCloneStringFormat(f, &g_format);
    GdipSetStringFormatFlags(g_format, 0x1000 | 0x800); GdipSetStringFormatTrimming(g_format, 3); GdipSetStringFormatLineAlign(g_format, 1);
    const wchar_t *names[2][3] = { { L"Segoe UI", L"Arial", L"Liberation Sans" }, { L"Segoe UI Semibold", L"Arial", L"Liberation Sans" } };
    for (int k = 0; k < 2; k++) for (int i = 0; i < 3 && !g_family[k]; i++) if (GdipCreateFontFamilyFromName(names[k][i], NULL, &g_family[k])) g_family[k] = NULL;
    return true;
}

// ---- what is in the menu ----
enum kind { HEAD, NOTE, INFO, TOGGLE, BUTTON, SLIDER, SEARCH, GO };
typedef struct { enum kind kind; int page; char id[64]; wchar_t label[96], hint[192]; float v, lo, hi, step; wchar_t unit[8]; } row;
enum { PAGES = 8 };
typedef struct { int pages, n; wchar_t page[PAGES][24]; wchar_t hud[600], say[200]; int said; row *rows; } model;
static model *g_model;

static void wide(const char *s, wchar_t *out, int n) { if (!MultiByteToWideChar(CP_UTF8, 0, s, -1, out, n)) out[n - 1] = 0; }
static model *parse(char *text) {
    model *m = calloc(1, sizeof *m);
    int cap = 0;
    for (char *line = text, *next; line && *line; line = next) {
        if ((next = strchr(line, '\n'))) *next++ = 0;
        char *f[9] = { line };
        int n = 1;
        for (char *p = line; *p && n < 9; p++) if (*p == '|') { *p = 0; f[n++] = p + 1; }
        for (int i = n; i < 9; i++) f[i] = "";
        if (!strcmp(f[0], "page")) { if (m->pages < PAGES) wide(f[1], m->page[m->pages++], 24); continue; }
        if (!strcmp(f[0], "hud")) { wide(f[1], m->hud, 600); continue; }
        if (!strcmp(f[0], "say")) { m->said = atoi(f[1]); wide(f[2], m->say, 200); continue; }
        static const char *const kinds[] = { "head", "note", "info", "toggle", "button", "slider", "search", "go" };
        int k = 0;
        while (k < 8 && strcmp(kinds[k], f[0])) k++;
        if (k == 8 || !m->pages) continue;
        if (m->n == cap) { cap = cap ? cap * 2 : 64; m->rows = realloc(m->rows, cap * sizeof *m->rows); }
        row *r = &m->rows[m->n++];
        memset(r, 0, sizeof *r);
        r->kind = k; r->page = m->pages - 1;
        if (k == HEAD || k == NOTE || k == SEARCH) { wide(f[1], r->label, 96); if (k == NOTE) wide(f[1], r->hint, 192); continue; }
        snprintf(r->id, sizeof r->id, "%s", f[1]);
        wide(f[2], r->label, 96);
        if (k == TOGGLE) { r->v = (float)atof(f[3]); wide(f[4], r->hint, 192); }
        else if (k == SLIDER) { r->v = (float)atof(f[3]); r->lo = (float)atof(f[4]); r->hi = (float)atof(f[5]); r->step = (float)atof(f[6]); wide(f[7], r->unit, 8); }
        else wide(f[3], r->hint, 192);
    }
    return m;
}
static void drop(model *m) { if (m) { free(m->rows); free(m); } }

// ---- the server ----
static HANDLE g_wake;
static SRWLOCK g_lock = SRWLOCK_INIT;
static struct { char id[64]; char v[32]; } g_out[64];
static int g_nout;
static HWND g_menu, g_hud, g_game;
static volatile LONG g_open;

static void tell(const char *id, const char *v) {  // the last value of a slider is enough
    AcquireSRWLockExclusive(&g_lock);
    int i = g_nout - 1;
    if (!(i >= 0 && !strcmp(g_out[i].id, id) && strcmp(v, "press")) && g_nout < 64) i = g_nout++;
    if (i >= 0) { snprintf(g_out[i].id, sizeof g_out[i].id, "%s", id); snprintf(g_out[i].v, sizeof g_out[i].v, "%s", v); }
    ReleaseSRWLockExclusive(&g_lock);
    SetEvent(g_wake);
}
static void tell_number(const char *id, float v) { char s[32]; snprintf(s, sizeof s, "%.4g", v); tell(id, s); }
static DWORD WINAPI courier(void *unused) {
    for (;;) {
        WaitForSingleObject(g_wake, g_open ? 150 : 250);
        for (;;) {
            char url[256] = "http://drloader.local/mods", *body;
            size_t len;
            AcquireSRWLockExclusive(&g_lock);
            bool more = g_nout > 0;
            if (more) {
                snprintf(url, sizeof url, "http://drloader.local/mods?set=%s&v=%s", g_out[0].id, g_out[0].v);
                memmove(g_out, g_out + 1, --g_nout * sizeof g_out[0]);
            }
            ReleaseSRWLockExclusive(&g_lock);
            if (net_local_http_get(url, &body, &len) == 200) {
                model *m = parse(body);
                if (!PostMessageW(g_menu, WM_MODEL, 0, (LPARAM)m)) drop(m);
            } else if (!more) Sleep(1000);  // not there yet
            free(body);
            if (!more) break;
        }
    }
}

// ---- the picture ----
enum { WIDTH = 440, HEIGHT = 640, TOP = 52, TABS = 40, FOOT = 30, SIDE = 16 };
#undef TEXT
#define TEXT 0xFFF0F3F8
#define MUTED 0xFFA3B0C6
#define BLUE 0xFF6F9BEA
#define CONTROL 0xFF15223D
#define HOVER 0xFF25375A
#define BORDER 0xFF1E2D4B
static void *g_g;           // the graphics being drawn to
static float g_s = 1;       // pixels for one unit
static int g_w, g_h;        // of the menu, in pixels
static int g_page, g_focus = -1, g_hover = -1, g_drag = -1;
static float g_scroll, g_full;   // in units
static wchar_t g_search[40];
static POINT g_at = { 24, 24 };  // from the corner of the game's picture
static bool g_moving; static POINT g_grip;
static struct { char id[64]; float v; ULONGLONG until; } g_mine[8];  // what the player has just changed: the server may not know yet
static wchar_t g_toast[200]; static int g_said = -1; static ULONGLONG g_toast_until;

static void fill(rectf r, UINT32 c) { void *b; GdipCreateSolidFill(c, &b); GdipFillRectangle(g_g, b, r.x * g_s, r.y * g_s, r.w * g_s, r.h * g_s); GdipDeleteBrush(b); }
static void round_(rectf r, float d, UINT32 c, UINT32 line) {
    void *p, *b;
    float x = r.x * g_s + 0.5f, y = r.y * g_s + 0.5f, w = r.w * g_s - 1, h = r.h * g_s - 1;
    d *= 2 * g_s; if (d > h) d = h;
    GdipCreatePath(0, &p);
    GdipAddPathArc(p, x, y, d, d, 180, 90); GdipAddPathArc(p, x + w - d, y, d, d, 270, 90); GdipAddPathArc(p, x + w - d, y + h - d, d, d, 0, 90); GdipAddPathArc(p, x, y + h - d, d, d, 90, 90);
    GdipClosePathFigure(p);
    if (c >> 24) { GdipCreateSolidFill(c, &b); GdipFillPath(g_g, b, p); GdipDeleteBrush(b); }
    if (line >> 24) { GdipCreatePen1(line, g_s, 2, &b); GdipDrawPath(g_g, b, p); GdipDeletePen(b); }
    GdipDeletePath(p);
}
static void dot(float x, float y, float d, UINT32 c) { void *b; GdipCreateSolidFill(c, &b); GdipFillEllipse(g_g, b, (x - d / 2) * g_s, (y - d / 2) * g_s, d * g_s, d * g_s); GdipDeleteBrush(b); }
static void text(const wchar_t *s, rectf r, float size, bool strong, UINT32 c, int align) {  // align: 0 left, 1 middle, 2 right
    void *f, *b;
    rectf p = { r.x * g_s, r.y * g_s, r.w * g_s, r.h * g_s };
    if (!s[0] || GdipCreateFont(g_family[strong], size * g_s, 0, 2, &f)) return;
    GdipCreateSolidFill(c, &b);
    GdipSetStringFormatAlign(g_format, align);
    GdipDrawString(g_g, s, -1, f, &p, g_format, b);
    GdipDeleteBrush(b); GdipDeleteFont(f);
}

static bool has(const wchar_t *s, const wchar_t *part) {
    size_t n = wcslen(part);
    for (; *s; s++) if (!_wcsnicmp(s, part, n)) return true;
    return !n;
}
static bool shown(const row *r) {
    if (r->page != g_page) return false;
    if (!g_search[0] || (r->kind != GO && r->kind != HEAD)) return true;
    if (r->kind == GO) return has(r->label, g_search) || has(r->hint, g_search);
    for (const row *end = g_model->rows + g_model->n; ++r < end && r->kind != HEAD && r->page == g_page;) if (shown(r)) return true;  // its rows
    return false;
}
static float height(const row *r) {
    static const float h[] = { 34, 24, 30, 46, 40, 56, 40, 42 };
    return r->kind == TOGGLE && !r->hint[0] ? 38 : h[r->kind];
}
static bool live(const row *r) { return r->kind >= TOGGLE; }
static rectf view(void) { return (rectf){ 0, TOP + TABS, g_w / g_s, g_h / g_s - TOP - TABS - FOOT }; }
static bool place_of(int index, rectf *out) {  // where a row is now
    float y = view().y + 6 - g_scroll;
    for (int i = 0; g_model && i < g_model->n; i++) {
        if (!shown(&g_model->rows[i])) continue;
        float h = height(&g_model->rows[i]);
        if (i == index) { *out = (rectf){ SIDE, y, g_w / g_s - 2 * SIDE, h }; return true; }
        y += h;
    }
    return false;
}
static rectf track(rectf r) { return (rectf){ r.x + 10, r.y + 38, r.w - 20, 6 }; }
static void number(const row *r, wchar_t *out, int n) {
    int digits = r->step >= 1 ? 0 : r->step >= 0.1f ? 1 : 2;
    _snwprintf(out, n, L"%.*f%ls", digits, r->v, r->unit); out[n - 1] = 0;
}

static void draw_row(int i, rectf r) {
    const row *w = &g_model->rows[i];
    bool on = i == g_focus || i == g_hover;
    rectf in = { r.x, r.y + 2, r.w, r.h - 4 };
    if (live(w)) round_(in, 6, w->kind == BUTTON ? (on ? HOVER : CONTROL) : on ? 0xFF111C33 : 0, i == g_focus ? BLUE : w->kind == BUTTON ? BORDER : 0);
    rectf label = { r.x + 10, r.y, r.w - 90, r.h };
    switch (w->kind) {
    case HEAD: text(w->label, (rectf){ r.x + 2, r.y + 8, r.w, r.h - 8 }, 11.5f, true, BLUE, 0); break;
    case NOTE: text(w->hint, (rectf){ r.x + 10, r.y, r.w - 12, r.h }, 12, false, MUTED, 0); break;
    case INFO:
        text(w->label, label, 13.5f, false, MUTED, 0);
        text(w->hint, (rectf){ r.x + 100, r.y, r.w - 110, r.h }, 13.5f, true, TEXT, 2);
        break;
    case TOGGLE: {
        if (w->hint[0]) { label.h = 26; label.y += 3; text(w->hint, (rectf){ r.x + 10, r.y + 25, r.w - 76, 16 }, 11.5f, false, MUTED, 0); }
        text(w->label, label, 14.5f, true, TEXT, 0);
        float x = r.x + r.w - 52, y = r.y + r.h / 2;
        round_((rectf){ x, y - 11, 42, 22 }, 11, w->v ? BLUE : CONTROL, w->v ? 0 : 0xFF33466E);
        dot(w->v ? x + 31 : x + 11, y, 15, w->v ? 0xFFFFFFFF : MUTED);
        break;
    }
    case BUTTON: {
        rectf t = { r.x + 12, r.y, r.w - 24, r.h };
        text(w->label, t, 14, true, TEXT, w->hint[0] ? 0 : 1);
        text(w->hint, t, 12, false, MUTED, 2);
        break;
    }
    case SLIDER: {
        wchar_t v[32];
        number(w, v, 32);
        text(w->label, (rectf){ r.x + 10, r.y + 5, r.w - 100, 26 }, 14.5f, true, TEXT, 0);
        text(v, (rectf){ r.x + r.w - 110, r.y + 5, 100, 26 }, 14, true, BLUE, 2);
        rectf t = track(r);
        float at = w->hi > w->lo ? (w->v - w->lo) / (w->hi - w->lo) : 0;
        at = at < 0 ? 0 : at > 1 ? 1 : at;
        round_(t, 3, CONTROL, 0);
        if (at > 0.01f) round_((rectf){ t.x, t.y, t.w * at < 6 ? 6 : t.w * at, t.h }, 3, BLUE, 0);
        dot(t.x + t.w * at, t.y + 3, 15, 0xFFFFFFFF);
        break;
    }
    case SEARCH:
        round_(in, 6, 0xFF0C172C, i == g_focus ? BLUE : BORDER);
        text(g_search[0] ? g_search : w->label, (rectf){ r.x + 12, r.y, r.w - 24, r.h }, 14, false, g_search[0] ? TEXT : MUTED, 0);
        break;
    case GO:
        text(w->label, (rectf){ r.x + 10, r.y + 3, r.w - 20, 21 }, 14, true, TEXT, 0);
        text(w->hint, (rectf){ r.x + 10, r.y + 22, r.w - 20, 16 }, 11.5f, false, MUTED, 0);
        break;
    }
}
static rectf tab(int k) { float w = (g_w / g_s - 2 * SIDE) / (g_model && g_model->pages ? g_model->pages : 1); return (rectf){ SIDE + k * w, TOP, w, TABS }; }

static void draw_menu(void) {
    float w = g_w / g_s, h = g_h / g_s;
    round_((rectf){ 0, 0, w, h }, 10, 0xF205080F, 0xFF2A4270);
    text(L"LIGHTKEEPER", (rectf){ SIDE + 2, 0, 200, TOP }, 17, true, TEXT, 0);
    text(L"MOD MENU", (rectf){ SIDE + 122, 1, 120, TOP }, 11.5f, true, BLUE, 0);
    text(L"\x00D7", (rectf){ w - 44, 0, 30, TOP }, 22, false, MUTED, 1);
    if (!g_model || !g_model->pages) { text(L"Waiting for the offline server...", (rectf){ 0, 0, w, h }, 14, false, MUTED, 1); return; }
    for (int k = 0; k < g_model->pages; k++) {
        rectf t = tab(k);
        text(g_model->page[k], t, 13.5f, true, k == g_page ? TEXT : MUTED, 1);
        if (k == g_page) round_((rectf){ t.x + 10, t.y + t.h - 5, t.w - 20, 3 }, 1.5f, BLUE, 0);
    }
    rectf v = view();
    fill((rectf){ 1, v.y - 1, w - 2, 1 }, BORDER);
    GdipSetClipRect(g_g, 0, v.y * g_s, g_w, v.h * g_s, 0);
    g_full = 12;
    float y = v.y + 6 - g_scroll;

    for (int i = 0; i < g_model->n; i++) {
        if (!shown(&g_model->rows[i])) continue;
        float rh = height(&g_model->rows[i]);
        if (y + rh > v.y && y < v.y + v.h) draw_row(i, (rectf){ SIDE, y, w - 2 * SIDE, rh });
        y += rh; g_full += rh;
    }
    if (g_full > v.h) {
        float bar = v.h * v.h / g_full; if (bar < 24) bar = 24;
        round_((rectf){ w - 8, v.y + 2 + (v.h - 4 - bar) * g_scroll / (g_full - v.h), 4, bar }, 2, 0xFF33466E, 0);
    }
    GdipResetClip(g_g);
    fill((rectf){ 1, v.y + v.h, w - 2, 1 }, BORDER);
    if (GetTickCount64() < g_toast_until) text(g_toast, (rectf){ SIDE, h - FOOT, w - 2 * SIDE, FOOT }, 12.5f, true, 0xFFFFD27A, 1);
    else text(L"F1 close   \x2022   Tab next page   \x2022   Arrows and Enter, or the mouse", (rectf){ SIDE, h - FOOT, w - 2 * SIDE, FOOT }, 11.5f, false, MUTED, 1);
}
static void draw_hud(void) {
    round_((rectf){ 0, 0, g_w / g_s, g_h / g_s }, 6, 0xA805080F, 0);
    text(g_model->hud, (rectf){ 10, 0, g_w / g_s - 14, g_h / g_s }, 13, true, TEXT, 0);
}

// Draws into memory and gives that to Windows, with how much of the game shines through at each pixel
static void show(HWND to, int x, int y, int w, int h, void (*draw)(void)) {
    BITMAPINFO bi = { { sizeof bi.bmiHeader, w, -h, 1, 32, BI_RGB } };
    void *bits = NULL, *image = NULL;
    HDC screen = GetDC(NULL), dc = CreateCompatibleDC(screen);
    HBITMAP bm = CreateDIBSection(screen, &bi, DIB_RGB_COLORS, &bits, NULL, 0);
    if (bm) {
        HGDIOBJ old = SelectObject(dc, bm);
        g_w = w; g_h = h;
        GdipCreateBitmapFromScan0(w, h, w * 4, 0xE200B, bits, &image);
        GdipGetImageGraphicsContext(image, &g_g);
        GdipSetSmoothingMode(g_g, 4); GdipSetTextRenderingHint(g_g, 4);
        GdipGraphicsClear(g_g, 0);
        draw();
        GdipDeleteGraphics(g_g); GdipDisposeImage(image);
        POINT at = { x, y }, from = { 0, 0 };
        SIZE size = { w, h };
        BLENDFUNCTION f = { AC_SRC_OVER, 0, 255, AC_SRC_ALPHA };
        UpdateLayeredWindow(to, screen, &at, &size, dc, &from, 0, &f, ULW_ALPHA);
        SelectObject(dc, old); DeleteObject(bm);
    }
    DeleteDC(dc); ReleaseDC(NULL, screen);
}

static float limit(float v, float lo, float hi) { return v < lo ? lo : v > hi ? hi : v; }
static void size_up(int *w, int *h) {  // sets the scale: that of the screen, but the menu has to fit
    RECT c;
    GetClientRect(g_game, &c);
    float s = GetDpiForWindow(g_game) / 96.0f;
    if (c.bottom > 1200 * s) s *= limit(c.bottom / (1200 * s), 1, 1.6f);
    s = limit(s, 0.6f, limit((c.right - 16) / (float)WIDTH, 0.6f, 4));
    g_s = s;
    *w = (int)(WIDTH * s);
    *h = (int)limit(HEIGHT * s, 200, max(200, c.bottom - 32));
}
static void redraw(void) {
    if (!g_menu || !gdip()) return;
    POINT o = { 0, 0 };
    RECT c;
    int w, h;
    ClientToScreen(g_game, &o); GetClientRect(g_game, &c);
    size_up(&w, &h);
    if (g_open) {
        g_at.x = (int)limit((float)g_at.x, 0, (float)max(0, c.right - w)); g_at.y = (int)limit((float)g_at.y, 0, (float)max(0, c.bottom - h));
        g_w = w; g_h = h;
        g_scroll = limit(g_scroll, 0, max(0, g_full - view().h));
        show(g_menu, o.x + g_at.x, o.y + g_at.y, w, h, draw_menu);
        g_scroll = limit(g_scroll, 0, max(0, g_full - view().h));
    }
    bool hud = !g_open && g_model && g_model->hud[0] && !IsIconic(g_game);
    if (hud) show(g_hud, o.x + (int)(12 * g_s), o.y + c.bottom - (int)(42 * g_s), (int)min(c.right - 24, (8 * wcslen(g_model->hud) + 20) * g_s), (int)(28 * g_s), draw_hud);
    ShowWindow(g_menu, g_open ? SW_SHOWNOACTIVATE : SW_HIDE);
    ShowWindow(g_hud, hud ? SW_SHOWNOACTIVATE : SW_HIDE);
}
void menu_follow(void) { if (g_menu && (g_open || IsWindowVisible(g_hud))) redraw(); }
bool menu_is_open(void) { return g_open != 0; }

// ---- the player ----
static void changed(row *r) {
    int k = 0;
    for (int i = 0; i < 8; i++) { if (!strcmp(g_mine[i].id, r->id)) { k = i; break; } if (g_mine[i].until < g_mine[k].until) k = i; }
    snprintf(g_mine[k].id, sizeof g_mine[k].id, "%s", r->id); g_mine[k].v = r->v; g_mine[k].until = GetTickCount64() + 700;
    tell_number(r->id, r->v);
}
static void set_slider(row *r, float v) {
    v = r->lo + roundf((v - r->lo) / r->step) * r->step;
    v = limit(v, r->lo, r->hi);
    if (fabsf(v - r->v) < r->step / 4) return;
    r->v = v; changed(r);
}
static void use(int i) {
    row *r = &g_model->rows[i];
    if (r->kind == TOGGLE) { r->v = !r->v; changed(r); }
    else if (r->kind == BUTTON || r->kind == GO) tell(r->id, "press");
}
static void turn(int page) { if (g_model && g_model->pages) { g_page = (page + g_model->pages) % g_model->pages; g_scroll = 0; g_focus = g_hover = g_drag = -1; g_search[0] = 0; } }
static void step_focus(int by) {
    if (!g_model) return;
    int i = g_focus;
    if (i < 0) i = by > 0 ? -1 : g_model->n;
    for (i += by; i >= 0 && i < g_model->n; i += by) if (shown(&g_model->rows[i]) && live(&g_model->rows[i])) break;
    if (i < 0 || i >= g_model->n) return;
    g_focus = i;
    rectf r, v = view();
    if (place_of(i, &r)) { if (r.y < v.y + 6) g_scroll -= v.y + 6 - r.y; else if (r.y + r.h > v.y + v.h - 6) g_scroll += r.y + r.h - (v.y + v.h - 6); }
}
static void open_menu(bool on) {
    if (on == menu_is_open()) return;
    InterlockedExchange(&g_open, on);
    g_drag = -1; g_moving = false;
    menu_game_input(!on);
    SetEvent(g_wake);
    redraw();
}
static int row_at(float x, float y) {
    rectf v = view(), r;
    if (!g_model || y < v.y || y >= v.y + v.h) return -1;
    for (int i = 0; i < g_model->n; i++) if (shown(&g_model->rows[i]) && live(&g_model->rows[i]) && place_of(i, &r) && x >= r.x && x < r.x + r.w && y >= r.y && y < r.y + r.h) return i;
    return -1;
}
static void slide_to(float x) { rectf r; if (place_of(g_drag, &r)) { rectf t = track(r); row *w = &g_model->rows[g_drag]; set_slider(w, w->lo + limit((x - t.x) / t.w, 0, 1) * (w->hi - w->lo)); } }

static void take(model *m) {  // from the server: the player stays where he is in the menu
    char focus[64] = "", drag[64] = "";
    ULONGLONG now = GetTickCount64();
    int page_rows = -1;
    if (g_model) {
        if (g_focus >= 0) { snprintf(focus, sizeof focus, "%s", g_model->rows[g_focus].id); if (g_model->rows[g_focus].kind == SEARCH) page_rows = 1; }
        if (g_drag >= 0) snprintf(drag, sizeof drag, "%s", g_model->rows[g_drag].id);
    }
    bool hud = !g_model || wcscmp(g_model->hud, m->hud);
    drop(g_model); g_model = m;
    g_focus = g_drag = g_hover = -1;
    for (int i = 0; i < m->n; i++) {
        row *r = &m->rows[i];
        for (int k = 0; k < 8; k++) if (r->id[0] && g_mine[k].until > now && !strcmp(g_mine[k].id, r->id)) r->v = g_mine[k].v;
        if (r->page != g_page) continue;
        if (r->id[0] && !strcmp(r->id, focus)) g_focus = i;
        if (page_rows == 1 && r->kind == SEARCH) g_focus = i;
        if (r->id[0] && !strcmp(r->id, drag)) g_drag = i;
    }
    if (g_page >= m->pages) g_page = 0;
    if (g_said >= 0 && m->said != g_said && m->say[0]) { wcscpy(g_toast, m->say); g_toast_until = now + 4000; }
    g_said = m->said;
    if (g_open) { POINT p; GetCursorPos(&p); ScreenToClient(g_menu, &p); g_hover = row_at(p.x / g_s, p.y / g_s); redraw(); }
    else if (hud) redraw();
}

static LRESULT CALLBACK menu_proc(HWND h, UINT msg, WPARAM wp, LPARAM lp) {
    float x = (short)LOWORD(lp) / g_s, y = (short)HIWORD(lp) / g_s;
    switch (msg) {
    case WM_MODEL: take((model *)lp); return 0;
    case WM_MOUSEACTIVATE: return MA_NOACTIVATE;
    case WM_LBUTTONDOWN: case WM_LBUTTONDBLCLK: {
        SetCapture(h);
        if (y < TOP) {
            if (x > g_w / g_s - 48) { open_menu(false); return 0; }
            g_moving = true; GetCursorPos(&g_grip); g_grip.x -= g_at.x; g_grip.y -= g_at.y;
            return 0;
        }
        if (y < TOP + TABS) { for (int k = 0; g_model && k < g_model->pages; k++) { rectf t = tab(k); if (x >= t.x && x < t.x + t.w) turn(k); } redraw(); return 0; }
        int i = row_at(x, y);
        g_focus = i;
        if (i >= 0) { if (g_model->rows[i].kind == SLIDER) { g_drag = i; slide_to(x); } else use(i); }
        redraw();
        return 0;
    }
    case WM_MOUSEMOVE:
        if (g_moving) { POINT p; GetCursorPos(&p); g_at.x = p.x - g_grip.x; g_at.y = p.y - g_grip.y; redraw(); }
        else if (g_drag >= 0) { slide_to(x); redraw(); }
        else { int i = row_at(x, y); if (i != g_hover) { g_hover = i; redraw(); } }
        return 0;
    case WM_LBUTTONUP: ReleaseCapture(); return 0;
    case WM_CAPTURECHANGED: g_moving = false; g_drag = -1; return 0;
    case WM_SETCURSOR: SetCursor(LoadCursorW(NULL, (LPCWSTR)IDC_ARROW)); return TRUE;
    case WM_MOUSEWHEEL: g_scroll -= (short)HIWORD(wp) / 120.0f * 60; redraw(); return 0;
    }
    return DefWindowProcW(h, msg, wp, lp);
}

static void key(unsigned vk, bool repeat) {
    if (vk == VK_ESCAPE && !repeat) { open_menu(false); return; }
    if (!g_model) return;
    row *r = g_focus >= 0 && g_focus < g_model->n ? &g_model->rows[g_focus] : NULL;
    switch (vk) {
    case VK_TAB: turn(g_page + (GetKeyState(VK_SHIFT) < 0 ? -1 : 1)); break;
    case VK_UP: step_focus(-1); break;
    case VK_DOWN: step_focus(1); break;
    case VK_PRIOR: g_scroll -= view().h - 40; break;
    case VK_NEXT: g_scroll += view().h - 40; break;
    case VK_LEFT: case VK_RIGHT: if (r && r->kind == SLIDER) set_slider(r, r->v + (vk == VK_LEFT ? -1 : 1) * r->step * (GetKeyState(VK_SHIFT) < 0 ? 5 : 1)); break;
    case VK_RETURN: if (r && !repeat) use(g_focus); break;
    case VK_BACK: if (g_search[0]) { g_search[wcslen(g_search) - 1] = 0; g_scroll = 0; } break;
    default: return;
    }
    redraw();
}
bool menu_message(HWND game, UINT msg, WPARAM wp, LPARAM lp, LRESULT *res) {
    *res = 0;
    if (!g_menu) return false;
    bool down = msg == WM_KEYDOWN || msg == WM_SYSKEYDOWN, repeat = lp & (1 << 30);
    if ((down || msg == WM_KEYUP) && (wp == OPEN_KEY || wp == OPEN_KEY2)) { if (down && !repeat) open_menu(!g_open); return true; }
    if (!g_open && down && !repeat && wp >= VK_F2 && wp <= VK_F9) {  // the server says what these do
        char id[8];
        snprintf(id, sizeof id, "key_f%d", (int)(wp - VK_F1 + 1));
        tell(id, "press");
        return true;
    }
    if (!g_open) return false;
    switch (msg) {
    case WM_KEYDOWN: key((unsigned)wp, repeat); return true;
    case WM_CHAR: {
        bool search = false;
        for (int i = 0; g_model && i < g_model->n; i++) search |= g_model->rows[i].page == g_page && g_model->rows[i].kind == SEARCH;
        size_t n = wcslen(g_search);
        if (search && wp >= 32 && wp != 127 && n < 38 && (wp != 32 || n)) { g_search[n] = (wchar_t)wp; g_search[n + 1] = 0; g_scroll = 0; if (g_focus >= 0 && !shown(&g_model->rows[g_focus])) g_focus = -1; redraw(); }
        return true;
    }
    case WM_KEYUP: case WM_INPUT: case WM_MOUSEMOVE: case WM_LBUTTONDOWN: case WM_LBUTTONUP: case WM_RBUTTONDOWN: case WM_RBUTTONUP: case WM_MBUTTONDOWN: case WM_MBUTTONUP:
        if (msg == WM_INPUT) *res = DefWindowProcW(game, msg, wp, lp);
        return true;
    case WM_MOUSEWHEEL: menu_proc(g_menu, msg, wp, lp); return true;
    case WM_SETCURSOR: if (LOWORD(lp) != HTCLIENT) return false; SetCursor(LoadCursorW(NULL, (LPCWSTR)IDC_ARROW)); *res = TRUE; return true;
    }
    return false;
}

void menu_start(HWND game) {
    WNDCLASSEXW wc = { sizeof wc };
    g_game = game;
    wc.lpfnWndProc = menu_proc; wc.hInstance = GetModuleHandleW(NULL); wc.lpszClassName = L"LightkeeperMenu"; wc.hCursor = LoadCursorW(NULL, (LPCWSTR)IDC_ARROW);
    if (!RegisterClassExW(&wc) || !gdip()) return;
    DWORD ex = WS_EX_LAYERED | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW;
    g_hud = CreateWindowExW(ex | WS_EX_TRANSPARENT, wc.lpszClassName, L"", WS_POPUP, 0, 0, 1, 1, game, NULL, wc.hInstance, NULL);
    g_wake = CreateEventW(NULL, FALSE, FALSE, NULL);
    g_menu = CreateWindowExW(ex, wc.lpszClassName, L"Lightkeeper mod menu", WS_POPUP, 0, 0, 1, 1, game, NULL, wc.hInstance, NULL);
    if (g_menu) CloseHandle(CreateThread(NULL, 0, courier, NULL, 0, NULL));
}
