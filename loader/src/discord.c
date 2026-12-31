// The Discord buttons on the title screen and in the settings open the project's Discord in the player's browser
// (docs/sdk.md). This is the only address that this program ever opens, and it is written here: nothing that the game
// or a server says can change it.
//
// The button (AccountManager.ClickDiscordBtn in the scripts) wants to link a Discord account through NetEase's server.
// With a package as old as ours it stops before that and says "You must update to the latest version". The first thing
// it does is ask for the player's age group (IsChildNeedProtection: getPropStr("MINOR_STATUS")). Other places ask the
// same, so we look at which function of the scripts asks, in the interpreter's own list of running functions, and let the
// button's function end there. No code of the game is changed.
#include "common.h"
#include <windows.h>
#include <objbase.h>
#include <shellapi.h>
#include <string.h>

#define ADDRESS L"https://discord.gg/Xt4vbE3Q7k"
#define AGAIN_MS 2000  // a double click is one click

extern bool g_window_hidden;

static bool readable(const void *p, size_t n) {
    MEMORY_BASIC_INFORMATION m;
    if (((uintptr_t)p & 7) || (uintptr_t)p < 0x10000 || (uintptr_t)p >> 47) return false;
    if (!VirtualQuery(p, &m, sizeof m) || m.State != MEM_COMMIT || (m.Protect & (PAGE_NOACCESS | PAGE_GUARD))) return false;
    return (const uint8_t *)p + n <= (const uint8_t *)m.BaseAddress + m.RegionSize;
}

// The game's CPython 3.11, measured in the running game: a running function (_PyInterpreterFrame) has its code at 32 and
// the one that called it at 48, code has its full name (co_qualname) at 128 and its
// instructions, two bytes each, at 184 (their number at 16); the last one that ran is at 56 of the function. Plain text has its length at 16 and starts at 56.
enum { FRAME_CODE = 32, FRAME_PREVIOUS = 48, FRAME_AT = 56, FRAME_SIZE = 72, CODE_COUNT = 16, CODE_NAME = 128, CODE_START = 184, STR_LENGTH = 16, STR_TEXT = 56 };
static bool runs(const uint8_t *frame, const char *function) {
    size_t n = strlen(function);
    if (!readable(frame, FRAME_SIZE)) return false;
    const uint8_t *code = *(const uint8_t *const *)(frame + FRAME_CODE);
    if (!readable(code, CODE_NAME + 8)) return false;
    const uint8_t *name = *(const uint8_t *const *)(code + CODE_NAME);
    return readable(name, STR_TEXT + n) && *(const uint64_t *)(name + STR_LENGTH) == n && !memcmp(name + STR_TEXT, function, n);
}

// The last two instructions of what a function runs, "LOAD_CONST x; RETURN_VALUE"; NULL if anything does not fit.
static const uint8_t *ending(const uint8_t *frame) {
    const uint8_t *code = *(const uint8_t *const *)(frame + FRAME_CODE), *start = code + CODE_START;
    uint64_t n = *(const uint64_t *)(code + CODE_COUNT);
    if (n < 4 || n > 0x8000 || !readable(code, CODE_START + n * 2)) return NULL;
    const uint8_t *at = *(const uint8_t *const *)(frame + FRAME_AT);
    return at >= start && at < start + (n - 2) * 2 && !((at - start) & 1) ? start + (n - 2) * 2 : NULL;
}

enum { NOT_THE_BUTTON, ENDED, STILL_RUNS };
static int button_asks(void) {
    const uint8_t *here = (const uint8_t *)((uintptr_t)__builtin_frame_address(0) & ~(uintptr_t)7);
    MEMORY_BASIC_INFORMATION m;
    if (!VirtualQuery(here, &m, sizeof m)) return NOT_THE_BUTTON;
    const uint8_t *end = (const uint8_t *)m.BaseAddress + m.RegionSize, *last = NULL;
    if (end > here + 0x10000) end = here + 0x10000;  // the interpreter is a few calls away
    for (; here + 8 <= end; here += 8) {
        const uint8_t *frame = *(const uint8_t *const *)here;
        if (frame == last) continue;
        last = frame;
        if (!runs(frame, "AccountManager.IsChildNeedProtection")) continue;
        const uint8_t *button = *(const uint8_t *const *)(frame + FRAME_PREVIOUS);
        if (!runs(button, "AccountManager.ClickDiscordBtn")) return NOT_THE_BUTTON;
        // Both functions end with the same two instructions, whatever numbers NetEase gave them. The button's one goes on at
        // its own "return None" when this question is answered.
        const uint8_t *a = ending(frame), *b = ending(button);
        if (!a || !b || a[0] != b[0] || a[2] != b[2] || a[3] || b[3]) return STILL_RUNS;
        *(const uint8_t **)(button + FRAME_AT) = b - 2;
        return ENDED;
    }
    return NOT_THE_BUTTON;
}

static DWORD WINAPI open_task(void *arg) {
    (void)arg;
    CoInitializeEx(NULL, COINIT_APARTMENTTHREADED | COINIT_DISABLE_OLE1DDE);
    INT_PTR r = (INT_PTR)ShellExecuteW(NULL, L"open", ADDRESS, NULL, NULL, SW_SHOWNORMAL);
    if (r <= 32) LOGW("discord: Windows could not open the browser (%d)", (int)r);
    CoUninitialize();
    return 0;
}

// Called when the game asks for the age group: what to answer. "105" (a child's account) also ends the button, but with
// a message about parents; it is only for a copy of the game in which the function does not look as expected.
const char *discord_button(void) {
    static ULONGLONG last;
    int button = button_asks();
    if (button == NOT_THE_BUTTON) return "";
    const char *answer = button == ENDED ? "" : "105";
    ULONGLONG now = GetTickCount64();
    if (last && now - last < AGAIN_MS) return answer;
    last = now;
    LOGI("discord: %ls%s", ADDRESS, g_window_hidden ? " (hidden window: not opened)" : "");
    if (g_window_hidden) return answer;
    HANDLE t = CreateThread(NULL, 0, open_task, NULL, 0, NULL);
    if (t) CloseHandle(t);
    return answer;
}
