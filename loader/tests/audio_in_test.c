// The microphone (src/audio_in.c) with made-up devices: Windows has another default one, it is unplugged, there is none, it is not allowed.
// The real microphone is never opened: CoCreateInstance is ours here.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <objbase.h>
#include <stdio.h>
static HRESULT fake_create(REFCLSID, LPUNKNOWN, DWORD, REFIID, LPVOID *);
#define CoCreateInstance fake_create
#include "../src/audio_in.c"

void log_msg(int level, const char *tag, const char *format, ...) { (void)level; (void)tag; (void)format; }

typedef struct { const void *vt; int number; } thing;  // number: of its microphone
static int g_default, g_open, g_started, g_alive, g_loud = 480;
static HRESULT g_refuses;
static bool g_unplugged;
static IMMNotificationClient *g_listener;
static BYTE g_sound[480 * 2];

static thing *make(const void *vt, int number) {
    thing *t = malloc(sizeof *t);
    *t = (thing){ vt, number };
    g_alive++;
    return t;
}
static ULONG STDMETHODCALLTYPE release(void *t) { free(t); g_alive--; return 0; }

static HRESULT STDMETHODCALLTYPE next_size(IAudioCaptureClient *c, UINT32 *frames) { *frames = (UINT32)g_loud; return g_unplugged ? AUDCLNT_E_DEVICE_INVALIDATED : S_OK; }
static HRESULT STDMETHODCALLTYPE get_buffer(IAudioCaptureClient *c, BYTE **data, UINT32 *frames, DWORD *flags, UINT64 *a, UINT64 *b) {
    for (int i = 0; i < 480; i++) ((int16_t *)g_sound)[i] = (int16_t)((thing *)c)->number;
    *data = g_sound; *frames = 480; *flags = 0;
    return S_OK;
}
static HRESULT STDMETHODCALLTYPE release_buffer(IAudioCaptureClient *c, UINT32 frames) { g_loud = 0; return S_OK; }
static IAudioCaptureClientVtbl capture_vt = { .Release = (void *)release, .GetNextPacketSize = next_size, .GetBuffer = get_buffer, .ReleaseBuffer = release_buffer };

static HRESULT STDMETHODCALLTYPE initialize(IAudioClient *c, AUDCLNT_SHAREMODE m, DWORD f, REFERENCE_TIME a, REFERENCE_TIME b, const WAVEFORMATEX *w, LPCGUID g) { return g_refuses; }
static HRESULT STDMETHODCALLTYPE service(IAudioClient *c, REFIID iid, void **out) { *out = make(&capture_vt, ((thing *)c)->number); return S_OK; }
static HRESULT STDMETHODCALLTYPE begin(IAudioClient *c) { g_started++; g_open = ((thing *)c)->number; return S_OK; }
static HRESULT STDMETHODCALLTYPE end(IAudioClient *c) { g_open = 0; return S_OK; }
static IAudioClientVtbl client_vt = { .Release = (void *)release, .Initialize = initialize, .GetService = service, .Start = begin, .Stop = end };

static HRESULT STDMETHODCALLTYPE activate(IMMDevice *d, REFIID iid, DWORD ctx, PROPVARIANT *p, void **out) { *out = make(&client_vt, ((thing *)d)->number); return S_OK; }
static IMMDeviceVtbl device_vt = { .Release = (void *)release, .Activate = activate };

static HRESULT STDMETHODCALLTYPE get_default(IMMDeviceEnumerator *e, EDataFlow flow, ERole role, IMMDevice **out) {
    if (flow != eCapture || role != eCommunications || !g_default) return HRESULT_FROM_WIN32(ERROR_NOT_FOUND);
    *out = (IMMDevice *)make(&device_vt, g_default);
    return S_OK;
}
static HRESULT STDMETHODCALLTYPE listen_(IMMDeviceEnumerator *e, IMMNotificationClient *n) { g_listener = n; return S_OK; }
static HRESULT STDMETHODCALLTYPE unlisten(IMMDeviceEnumerator *e, IMMNotificationClient *n) { if (g_listener == n) g_listener = NULL; return S_OK; }
static IMMDeviceEnumeratorVtbl enumerator_vt = { .Release = (void *)release, .GetDefaultAudioEndpoint = get_default,
                                                 .RegisterEndpointNotificationCallback = listen_, .UnregisterEndpointNotificationCallback = unlisten };
static HRESULT fake_create(REFCLSID c, LPUNKNOWN o, DWORD x, REFIID i, LPVOID *out) { *out = make(&enumerator_vt, 0); return S_OK; }

static int g_failed;
static void check(const char *what, bool ok) { printf("%s %s\n", ok ? "ok  " : "FAIL", what); g_failed += !ok; }
static void choose(int number) {  // what Windows says when the player picks another device: once for each role
    g_default = number;
    for (int role = eConsole; role <= eCommunications; role++)
        if (g_listener) IMMNotificationClient_OnDefaultDeviceChanged(g_listener, eCapture, role, L"");
}

int main(void) {
    int16_t heard[480];
    g_default = 1;
    audio_in *a = audio_in_open(48000, 1);
    check("the first microphone is open", a && g_open == 1);
    check("its sound comes", audio_in_read(a, heard, 480) == 1 && heard[0] == 1);
    check("and nothing twice", audio_in_read(a, heard, 480) == 0);
    IMMNotificationClient_OnDefaultDeviceChanged(g_listener, eRender, eCommunications, L"");
    IMMNotificationClient_OnDefaultDeviceChanged(g_listener, eCapture, eConsole, L"");
    check("another speaker, or a microphone for something else: it stays", audio_in_read(a, heard, 480) == 0);

    choose(2);
    g_loud = 480;
    check("another one is chosen: no more sound of the first", audio_in_read(a, heard, 480) == -1);
    audio_in_close(a);
    check("the first is closed, nothing is left of it", !g_open && !g_listener && !g_alive);
    a = audio_in_open(48000, 1);
    check("the second is open", a && g_open == 2 && audio_in_read(a, heard, 480) == 1 && heard[0] == 2);

    g_unplugged = true;
    check("unplugged while he speaks", audio_in_read(a, heard, 480) == -1);
    audio_in_close(a);
    g_unplugged = false;
    choose(0);
    check("no microphone at all: none is open", !audio_in_open(48000, 1) && !g_open && !g_listener && !g_alive);
    choose(3);
    a = audio_in_open(48000, 1);
    check("one is plugged in", a && g_open == 3);
    audio_in_close(a);
    g_refuses = E_ACCESSDENIED;
    int before = g_started;
    check("Windows does not allow it: it never starts", !audio_in_open(48000, 1) && g_started == before && !g_listener && !g_alive);
    printf(g_failed ? "%d failed\n" : "all right\n", g_failed);
    return g_failed != 0;
}
