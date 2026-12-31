// The sound device of the voice engine (voice.c): stand-ins for the Java classes that it brings on Android
// (org.webrtc.voiceengine under NetEase's name; what each method does is from the open WebRTC sources).
// WebRtcAudioTrack plays through audio_out.c. WebRtcAudioRecord gives the microphone of this computer (audio_in.c), while the
// mic button of the game is on and if the player has allowed it when the game asked. For tests:
//  --voice-file WAV, --voice-tone HZ: a sound in its place, to try voice without anybody speaking;
//  --hidden: never the microphone.
#include "jni.h"
#include "audio_out.h"
#include "audio_in.h"
#include "elf.h"
#include <timeapi.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define JAVA "com/netease/cc/org/webrtc/voiceengine/"
enum { RATE = 48000, CHANNELS = 1, PARTS = 100 };  // PARTS: buffers a second, as in WebRTC

int g_voice_tone;  // --voice-tone: how high its voice is (Hz), 0 is silence
const char *g_voice_file;  // --voice-file: again and again

typedef SYSV void (*cache_fn)(void *env, jobj *self, jobj *buffer, int64_t engine);
typedef SYSV void (*data_fn)(void *env, jobj *self, int32_t bytes, int64_t engine);
typedef SYSV void (*parameters_fn)(void *env, jobj *self, int32_t record_rate, int32_t play_rate, int32_t in, int32_t out, uint8_t aec, uint8_t agc,
                                   uint8_t ns, uint8_t low_latency, int32_t out_frames, int32_t in_frames, int64_t engine);

typedef struct {
    int64_t engine;   // what the constructor got, and each native function wants
    jobj *self, *buffer;
    int rate, channels, bytes;
    HANDLE thread;
    volatile LONG runs;
} stream;
static stream g_play, g_record;
static int64_t g_manager;

#define H(name) static jval name(jmeth *m, jobj *self, const jval *a)
#define NOTHING return (jval){ 0 }
H(h_yes) { return (jval){ .z = 1 }; }
H(h_no) { NOTHING; }

static void *native(jobj *self, const char *name) {
    for (jnative *n = self->cls->natives; n; n = n->next)
        if (!strcmp(n->name, name)) return n->fn;
    LOGW("voice: %s has no %s", self->cls->name, name);
    return NULL;
}

H(h_manager_new) { g_manager = a[1].j; NOTHING; }
H(h_manager_init) {
    parameters_fn cache = (parameters_fn)native(self, "nativeCacheAudioParameters");
    if (cache) cache(g_jni_env, self, RATE, RATE, CHANNELS, CHANNELS, 0, 0, 0, 0, RATE / PARTS, RATE / PARTS, g_manager);
    return (jval){ .z = cache != NULL };
}

static void prepare(stream *s, jobj *self, int rate, int channels) {
    s->self = self;
    s->rate = rate > 0 ? rate : RATE;
    s->channels = channels > 0 ? channels : CHANNELS;
    s->bytes = s->rate / PARTS * s->channels * (int)sizeof(int16_t);
    s->buffer = jni_new_object("java/nio/DirectByteBuffer", "voice");
    s->buffer->kind = K_BUFFER;
    s->buffer->buf = calloc(1, (size_t)s->bytes);
    s->buffer->cap = s->bytes;
    cache_fn cache = (cache_fn)native(self, "nativeCacheDirectBufferAddress");
    if (cache) cache(g_jni_env, self, s->buffer, s->engine);
}

static void start(stream *s, LPTHREAD_START_ROUTINE run) {
    if (s->thread || !s->buffer) return;
    s->runs = 1;
    s->thread = CreateThread(NULL, 4 * 1024 * 1024, run, s, 0, NULL);  // engine code runs in it: a committed stack
}
static void stop(stream *s) {
    if (!s->thread) return;
    s->runs = 0;
    WaitForSingleObject(s->thread, INFINITE);
    CloseHandle(s->thread);
    s->thread = NULL;
}

// Once in two seconds with sound: how loud it is and how much of the time, so that a test can see what arrives.
static void watch(const char *what, const int16_t *samples, int count, int channels, int rate) {
    static struct { const char *what; int peak, parts, seen; } all[2];
    int i = all[0].what == what || !all[0].what ? 0 : 1;
    all[i].what = what;
    int peak = 0;
    for (int k = 0; k < count; k += channels) if (abs(samples[k]) > peak) peak = abs(samples[k]);
    if (peak > all[i].peak) all[i].peak = peak;
    all[i].parts += peak > 200;
    all[i].seen += count / channels;
    if (all[i].seen < 2 * rate) return;
    if (all[i].peak > 200) LOGI("voice: %s, loudest %d, %d %% of the time", what, all[i].peak, all[i].parts / 2);
    all[i].peak = all[i].parts = all[i].seen = 0;
}

static DWORD WINAPI play(void *arg) {
    stream *s = arg;
    data_fn want = (data_fn)native(s->self, "nativeGetPlayoutData");
    WAVEFORMATEX format = { WAVE_FORMAT_PCM, (WORD)s->channels, (DWORD)s->rate, (DWORD)(s->rate * s->channels * 2), (WORD)(s->channels * 2), 16, 0 };
    HANDLE ready = CreateEventW(NULL, FALSE, FALSE, NULL);
    audio_out *out = NULL;
    int frames = s->rate / PARTS;
    uint64_t next = GetTickCount64(), again = 0;
    while (s->runs && want) {
        if (!out && GetTickCount64() >= again) {
            out = audio_out_open(&format, ready);
            if (out) audio_out_start(out);
            else again = GetTickCount64() + 2000;
        }
        if (out) {
            int room = audio_out_room(out, NULL);
            if (room < 0) { audio_out_close(out); out = NULL; continue; }
            if (room < frames) { WaitForSingleObject(ready, 20); continue; }
        } else {  // no device: the engine goes on at the same pace
            uint64_t now = GetTickCount64();
            if (now < next) { Sleep((DWORD)(next - now)); continue; }
            next = (now - next > 200 ? now : next) + 1000 / PARTS;
        }
        want(g_jni_env, s->self, s->bytes, s->engine);
        watch("heard", s->buffer->buf, frames * s->channels, s->channels, s->rate);
        if (out) audio_out_write(out, s->buffer->buf, (uint32_t)frames);
    }
    if (out) audio_out_close(out);
    CloseHandle(ready);
    return 0;
}

// ---- what he says ----
// The engine starts this thread when the player presses the mic button and ends it when he turns it off, leaves the room or
// loses the connection. The microphone is open only while it runs.
static int16_t *g_file;  // --voice-file: its samples, one channel at 48000 Hz
static int g_file_size;

static void file_load(void) {
    if (g_file || !g_voice_file) return;
    FILE *f = fopen(g_voice_file, "rb");
    uint8_t head[12], part[8], form[16] = { 0 };
    bool ok = f && fread(head, 12, 1, f) && !memcmp(head, "RIFF", 4) && !memcmp(head + 8, "WAVE", 4);
    while (ok && fread(part, 8, 1, f)) {
        uint32_t size;
        memcpy(&size, part + 4, 4);
        if (!memcmp(part, "fmt ", 4) && size >= 16) {
            if (!fread(form, 16, 1, f)) break;
            size -= 16;
        } else if (!memcmp(part, "data", 4)) {
            static const uint8_t want[16] = { 1, 0, 1, 0, 0x80, 0xbb, 0, 0, 0, 0x77, 1, 0, 2, 0, 16, 0 };  // PCM, 1 channel, 48000, 16 bits
            if (memcmp(form, want, 16) || size < 2 || size > 64u << 20 || !(g_file = malloc(size))) break;
            g_file_size = (int)(fread(g_file, 2, size / 2, f));
            break;
        }
        fseek(f, (long)(size + (size & 1)), SEEK_CUR);
    }
    if (f) fclose(f);
    if (!g_file_size) LOGW("voice: %s is no WAV file with 48000 Hz, 16 bits and one channel", g_voice_file);
}

static bool test_sound(void) { return g_voice_file || g_voice_tone; }

// ---- may the game use the microphone? ----
// As on Android: the first time that the player turns it on, the game asks him, and after his yes it asks the system (requestPermission). That is
// kept beside the game's own note that it has asked (UserCustom), because it never asks twice: whoever copies one has the other as well. Without ours
// the microphone would stay shut for good, so it is written each time that the game asks, whatever the answer is.
static volatile bool g_asked;  // in this run: also if the file cannot be written
static void asked_path(char *to, size_t size) { snprintf(to, size, "%s\\external\\files\\LocalData\\MicrophoneAllowed", g_opt.data_root); }

static bool was_asked(void) {
    char path[1200];
    asked_path(path, sizeof path);
    return g_asked || GetFileAttributesA(path) != INVALID_FILE_ATTRIBUTES;
}

// Windows Settings, Privacy & security, Microphone: for all programs, and for those that are not from the Store.
static bool windows_allows(void) {
    static const wchar_t *const keys[] = { L"Software\\Microsoft\\Windows\\CurrentVersion\\CapabilityAccessManager\\ConsentStore\\microphone",
                                           L"Software\\Microsoft\\Windows\\CurrentVersion\\CapabilityAccessManager\\ConsentStore\\microphone\\NonPackaged" };
    HKEY roots[] = { HKEY_CURRENT_USER, HKEY_LOCAL_MACHINE };
    for (int i = 0; i < 4; i++) {
        wchar_t value[16];
        DWORD size = sizeof value;
        if (!RegGetValueW(roots[i / 2], keys[i % 2], L"Value", RRF_RT_REG_SZ, NULL, value, &size) && !_wcsicmp(value, L"Deny")) return false;
    }
    return true;
}
static bool can_record(void) { return test_sound() || (!g_silent && windows_allows()); }

// Of the test sounds. at: how many frames there were before.
static int16_t made(uint64_t at, int rate, double *angle) {
    if (g_voice_file) return g_file_size && rate == RATE ? g_file[at % (uint64_t)g_file_size] : 0;
    if (!g_voice_tone) return 0;
    // like a voice: overtones, a pitch that moves, syllables and pauses. The engine filters out an even tone as noise
    double t = (double)at / rate, value = 0, loud = fmod(t, 2.0) < 1.6 ? 0.5 - 0.5 * cos(6.283185307179586 * 4 * t) : 0;
    for (int k = 1; k <= 12; k++) value += sin(k * *angle) / k;
    *angle += 6.283185307179586 * g_voice_tone * (1 + 0.15 * sin(6.283185307179586 * 0.7 * t)) / rate;
    return (int16_t)(6000 * loud * value);
}

static DWORD WINAPI record(void *arg) {
    stream *s = arg;
    data_fn give = (data_fn)native(s->self, "nativeDataIsRecorded");
    int16_t *samples = s->buffer->buf;
    int frames = s->rate / PARTS;
    double angle = 0;
    uint64_t count = 0, again = 0, next = GetTickCount64(), last = next;
    // a test never listens: neither with a sound of its own nor in a hidden window
    bool listens = !test_sound() && !g_silent && was_asked();
    audio_in *mic = NULL;
    timeBeginPeriod(1);
    while (s->runs && give) {
        uint64_t now = GetTickCount64();
        if (listens && !mic && now >= again) {
            mic = audio_in_open(s->rate, s->channels);
            if (mic) LOGI("voice: the microphone is open");
            else again = now + 2000;
            next = last = now = GetTickCount64();
        }
        if (mic) {
            int got = audio_in_read(mic, samples, frames);
            if (got < 0 || (!got && now - last > 2000)) {  // another one is the default now, unplugged, or it has gone quiet for good
                audio_in_close(mic);
                mic = NULL;
                again = now + 200;
                LOGI("voice: another microphone, or it is gone: looking for the one that Windows uses now");
                continue;
            }
            if (!got) { Sleep(2); continue; }
            last = now;
        } else {
            if (now < next) { Sleep((DWORD)(next - now)); continue; }
            next = (now - next > 200 ? now : next) + 1000 / PARTS;
            for (int i = 0; i < frames; i++, count++) {
                int16_t value = made(count, s->rate, &angle);
                for (int c = 0; c < s->channels; c++) samples[i * s->channels + c] = value;
            }
        }
        watch("said", samples, frames * s->channels, s->channels, s->rate);
        give(g_jni_env, s->self, s->bytes, s->engine);
    }
    if (mic) {
        audio_in_close(mic);
        LOGI("voice: the microphone is closed");
    }
    memset(samples, 0, (size_t)s->bytes);
    timeEndPeriod(1);
    return 0;
}

H(h_track_new) { g_play.engine = a[1].j; NOTHING; }
H(h_track_init) {
    LOGI("voice: the speaker, %d %d %d", a[0].i, a[1].i, a[2].i);
    prepare(&g_play, self, a[0].i, a[1].i);
    NOTHING;
}
H(h_track_start) { start(&g_play, play); return (jval){ .z = g_play.thread != NULL }; }
H(h_track_stop) { stop(&g_play); return (jval){ .z = 1 }; }
H(h_volume) { return (jval){ .i = 15 }; }  // of 15, as on a phone. Windows has its own volume

H(h_record_new) { g_record.engine = a[1].j; NOTHING; }
H(h_record_init) {
    LOGI("voice: the microphone is %s, %d %d %d", g_voice_file ? "a sound file" : g_voice_tone ? "a test tone" : !g_silent ? "a real one" : "silent", a[0].i, a[1].i, a[2].i);
    file_load();
    prepare(&g_record, self, a[0].i, a[1].i);
    return (jval){ .i = g_record.rate / PARTS };
}
H(h_record_start) { start(&g_record, record); return (jval){ .i = 0 }; }
H(h_record_stop) { stop(&g_record); return (jval){ .z = 1 }; }

// "RECORD" is the microphone.
H(h_query_permission) {
    const jobj *asked = a[0].l;
    const char *what = asked && asked->str ? asked->str : "";
    return (jval){ .z = !strcmp(what, "RECORD") && was_asked() && can_record() };
}

// The game sets who is to hear the answer only after it has asked, so the answer comes later and from another thread, like that of Android.
enum { ALLOWED = 0, REFUSED = -999 };  // ChatTools.VOICE_MIC_REFUSE_FLAG
typedef SYSV void (*permission_fn)(void *env, jobj *cls, jobj *what, int32_t answer);
static DWORD WINAPI answer(void *arg) {
    elf_lib *game = elf_find_by_name("libGame.so");
    permission_fn fn = game ? (permission_fn)elf_sym(game, "Java_com_netease_messiah_Platform_OnRequestPermissionsResult") : NULL;
    bool yes = can_record();
    Sleep(300);
    LOGI("voice: may the game use the microphone? %s", yes ? "yes" : g_silent ? "not in a hidden window" : "no, Windows does not allow it");
    if (fn) fn(g_jni_env, &jni_class("com/netease/messiah/Platform")->obj, arg, yes ? ALLOWED : REFUSED);
    return 0;
}
H(h_request_permission) {
    const jobj *asked = a[0].l;
    if (!asked || !asked->str || strcmp(asked->str, "RECORD")) NOTHING;
    char path[1200];
    asked_path(path, sizeof path);
    FILE *f = fopen(path, "w");  // also if Windows says no: when the player has allowed it there, the game does not ask again
    g_asked = true;
    if (f) fclose(f);
    else LOGW("voice: %s cannot be written, the microphone stays shut after the next start", path);
    HANDLE thread = CreateThread(NULL, 4 * 1024 * 1024, answer, jni_new_string("RECORD"), 0, NULL);
    if (thread) CloseHandle(thread);
    NOTHING;
}

void voice_device_register(void) {
    jni_register("com/netease/game/MessiahNativeActivity", "queryPermission", "*", h_query_permission);
    jni_register("com/netease/game/MessiahNativeActivity", "requestPermission", "*", h_request_permission);
    jni_register(JAVA "WebRtcAudioManager", "<init>", "*", h_manager_new);
    jni_register(JAVA "WebRtcAudioManager", "init", "*", h_manager_init);
    jni_register(JAVA "WebRtcAudioManager", "isDeviceBlacklistedForOpenSLESUsage", "*", h_yes);
    static const char *const quiet[] = { "dispose", "enableLogging", "setMode", "setRecordSampleRate", "setRecording", "refreshPlaybackSampleRate",
                                         "commonCoreJson", "enableSco", "updateSpeaker", "disableAudioRouting", "init", "btA2DPPlugged",
                                         "btHeadsetPlugged", "wiredHeadsetPlugged", "enableMusic", "enableBuiltInAEC", "enableBuiltInAGC", "enableBuiltInNS" };
    for (size_t i = 0; i < sizeof quiet / sizeof *quiet; i++) {
        jni_register(JAVA "WebRtcAudioRouting", quiet[i], "*", h_no);
        jni_register(JAVA "WebRtcAudioRecord", quiet[i], "*", h_no);
        if (strcmp(quiet[i], "init")) jni_register(JAVA "WebRtcAudioManager", quiet[i], "*", h_no);
    }
    jni_register(JAVA "WebRtcAudioRouting", "<init>", "*", h_no);
    jni_register(JAVA "WebRtcAudioTrack", "<init>", "*", h_track_new);
    jni_register(JAVA "WebRtcAudioTrack", "initPlayout", "*", h_track_init);
    jni_register(JAVA "WebRtcAudioTrack", "startPlayout", "*", h_track_start);
    jni_register(JAVA "WebRtcAudioTrack", "stopPlayout", "*", h_track_stop);
    jni_register(JAVA "WebRtcAudioTrack", "getStreamMaxVolume", "*", h_volume);
    jni_register(JAVA "WebRtcAudioTrack", "getStreamVolume", "*", h_volume);
    jni_register(JAVA "WebRtcAudioTrack", "setStreamVolume", "*", h_yes);
    jni_register(JAVA "WebRtcAudioRecord", "<init>", "*", h_record_new);
    jni_register(JAVA "WebRtcAudioRecord", "initRecording", "*", h_record_init);
    jni_register(JAVA "WebRtcAudioRecord", "startRecording", "*", h_record_start);
    jni_register(JAVA "WebRtcAudioRecord", "stopRecording", "*", h_record_stop);
}
