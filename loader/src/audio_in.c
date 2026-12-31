// The microphone of Windows, see audio_in.h. The sound stays in memory, a quarter of a second at the most; nothing here writes it anywhere.
#define COBJMACROS
#include "audio_in.h"
#include <mmdeviceapi.h>
#include <audioclient.h>
#include <avrt.h>
#include <stdlib.h>
#include <string.h>

// Defined here: the import libraries do not have them (as in audio_out.c).
static const GUID clsid_enumerator = { 0xbcde0395, 0xe52f, 0x467c, { 0x8e, 0x3d, 0xc4, 0x57, 0x92, 0x91, 0x69, 0x2e } };
static const GUID iid_enumerator = { 0xa95664d2, 0x9614, 0x4f35, { 0xa7, 0x46, 0xde, 0x8d, 0xb6, 0x36, 0x17, 0xe6 } };
static const GUID iid_client = { 0x1cb9ad4c, 0xdbfa, 0x4c32, { 0xb1, 0x78, 0xc2, 0xf5, 0x68, 0xa7, 0x03, 0xb2 } };
static const GUID iid_capture = { 0xc8adbd64, 0xe71e, 0x48a0, { 0xa4, 0xde, 0x18, 0x5c, 0x39, 0x5c, 0xd3, 0x17 } };

struct audio_in {
    IAudioClient *client;
    IAudioCaptureClient *capture;
    int16_t *kept;  // what has come and nobody has read yet
    int channels, has, most;  // in frames
    HANDLE priority;
    bool com;
};

audio_in *audio_in_open(int rate, int channels) {
    audio_in *a = calloc(1, sizeof *a);
    if (!a) return NULL;
    WAVEFORMATEX format = { WAVE_FORMAT_PCM, (WORD)channels, (DWORD)rate, (DWORD)(rate * channels * 2), (WORD)(channels * 2), 16, 0 };
    a->channels = channels;
    a->most = rate / 4;
    a->kept = malloc((size_t)a->most * format.nBlockAlign);
    a->com = SUCCEEDED(CoInitializeEx(NULL, COINIT_MULTITHREADED));
    IMMDeviceEnumerator *devices = NULL;
    IMMDevice *device = NULL;
    HRESULT hr = a->kept ? CoCreateInstance(&clsid_enumerator, NULL, CLSCTX_ALL, &iid_enumerator, (void **)&devices) : E_OUTOFMEMORY;
    if (SUCCEEDED(hr)) hr = IMMDeviceEnumerator_GetDefaultAudioEndpoint(devices, eCapture, eCommunications, &device);
    if (SUCCEEDED(hr)) hr = IMMDevice_Activate(device, &iid_client, CLSCTX_ALL, NULL, (void **)&a->client);
    if (SUCCEEDED(hr)) hr = IAudioClient_Initialize(a->client, AUDCLNT_SHAREMODE_SHARED, AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM |
                                                    AUDCLNT_STREAMFLAGS_SRC_DEFAULT_QUALITY, 2000000, 0, &format, NULL);  // 200 ms
    if (SUCCEEDED(hr)) hr = IAudioClient_GetService(a->client, &iid_capture, (void **)&a->capture);
    if (SUCCEEDED(hr)) hr = IAudioClient_Start(a->client);
    if (device) IMMDevice_Release(device);
    if (devices) IMMDeviceEnumerator_Release(devices);
    if (FAILED(hr)) {
        if (hr == E_ACCESSDENIED) LOGW("voice: Windows does not let programs use the microphone (Settings, Privacy & security, Microphone)");
        else LOGW("voice: no microphone (0x%lx)", (unsigned long)hr);
        audio_in_close(a);
        return NULL;
    }
    DWORD task = 0;
    a->priority = AvSetMmThreadCharacteristicsW(L"Audio", &task);
    return a;
}

int audio_in_read(audio_in *a, int16_t *to, int frames) {
    UINT32 waits;
    HRESULT hr;
    size_t block = (size_t)a->channels * sizeof *a->kept;
    while (SUCCEEDED(hr = IAudioCaptureClient_GetNextPacketSize(a->capture, &waits)) && waits) {
        BYTE *from;
        DWORD flags;
        if (FAILED(hr = IAudioCaptureClient_GetBuffer(a->capture, &from, &waits, &flags, NULL, NULL))) break;
        int come = (int)waits < a->most ? (int)waits : a->most, over = a->has + come - a->most;
        if (over > 0) {  // the reader was away for long: the oldest goes
            a->has -= over;
            memmove(a->kept, a->kept + over * a->channels, (size_t)a->has * block);
        }
        int16_t *end = a->kept + a->has * a->channels;
        if (flags & AUDCLNT_BUFFERFLAGS_SILENT) memset(end, 0, (size_t)come * block);
        else memcpy(end, from + (waits - (UINT32)come) * block, (size_t)come * block);
        a->has += come;
        IAudioCaptureClient_ReleaseBuffer(a->capture, waits);
    }
    if (FAILED(hr)) return -1;
    if (a->has < frames) return 0;
    memcpy(to, a->kept, (size_t)frames * block);
    a->has -= frames;
    memmove(a->kept, a->kept + frames * a->channels, (size_t)a->has * block);
    return 1;
}

void audio_in_close(audio_in *a) {
    if (!a) return;
    if (a->priority) AvRevertMmThreadCharacteristics(a->priority);
    if (a->client) IAudioClient_Stop(a->client);
    if (a->capture) IAudioCaptureClient_Release(a->capture);
    if (a->client) IAudioClient_Release(a->client);
    if (a->kept) SecureZeroMemory(a->kept, (size_t)a->most * a->channels * sizeof *a->kept);
    free(a->kept);
    if (a->com) CoUninitialize();
    free(a);
}
