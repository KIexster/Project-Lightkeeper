// The Android build of the loader: what the ported files of loader/src share. The real bionic, Vulkan and sound of the
// phone are used, so of the Windows loader only the stand-ins for the game's Java side, login and network remain.
#pragma once
#include <pthread.h>
#include <stdarg.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>

#define SYSV  // the platform's own calling convention
enum { LOG_ERR = 0, LOG_WARN, LOG_INFO, LOG_DEBUG, LOG_TRACE };
extern int g_log_level;
void log_init(const char *path);
void log_msg(int level, const char *tag, const char *fmt, ...) __attribute__((format(printf, 3, 4)));
#define LOGE(...) log_msg(LOG_ERR, "loader", __VA_ARGS__)
#define LOGW(...) log_msg(LOG_WARN, "loader", __VA_ARGS__)
#define LOGI(...) log_msg(LOG_INFO, "loader", __VA_ARGS__)
#define LOGD(...) do { if (g_log_level >= LOG_DEBUG) log_msg(LOG_DEBUG, "loader", __VA_ARGS__); } while (0)

typedef struct {
    char files[512];    // the game's files folder (LocalData and so on), read and written in place
    char apk[512];      // the player's own base.apk
    char lib_dir[512];  // where libGame.so and libNgSocialNet.so were unpacked to
    char state[512];    // our own files: the log, the device id
    int width, height;
    float hz;
    char model[64], brand[64], release[16];
    char maker[64], device[64], product[64], hardware[64], board[64], print[160], build[64];  // android.os.Build's
    int sdk, memory_mb;
} options_t;
extern options_t g_opt;

struct elf_lib;  // here: the handle that dlopen gave for libGame.so
void *elf_sym(struct elf_lib *l, const char *name);
int64_t now_ms(void);
bool run_thread(void *(*fn)(void *), void *arg);  // detached, with the 4 MB of stack that game code needs
long long free_space(const char *path);
extern int g_net_server_port;
int net_local_http_get(const char *url, char **body, size_t *len);
