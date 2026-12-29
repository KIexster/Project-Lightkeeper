#include "common.h"
#include <android/log.h>
#include <sys/statvfs.h>
#include <time.h>
#include <unistd.h>

int g_log_level = LOG_INFO;
options_t g_opt;
static FILE *g_file;
static pthread_mutex_t g_lock = PTHREAD_MUTEX_INITIALIZER;
static int64_t g_t0;
static size_t g_size;

int64_t now_ms(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1000LL + t.tv_nsec / 1000000;
}
void log_init(const char *path) {
    g_t0 = now_ms();
    g_file = fopen(path, "w");
}
void log_msg(int level, const char *tag, const char *fmt, ...) {
    static const char lv[] = "EWIDT";
    char buf[4096];
    int64_t t = now_ms() - g_t0;
    int n = snprintf(buf, sizeof buf, "%5lld.%03d %c %5d %-7s ", (long long)(t / 1000), (int)(t % 1000), lv[level < 5 ? level : 4], gettid(), tag);
    int head = n;
    va_list ap;
    va_start(ap, fmt);
    int m = vsnprintf(buf + n, sizeof buf - n - 2, fmt, ap);
    va_end(ap);
    n += m < 0 ? 0 : m;
    if (n > (int)sizeof buf - 2) n = sizeof buf - 2;
    if (buf[n - 1] != '\n') buf[n++] = '\n';
    buf[n] = 0;
    __android_log_write(level == LOG_ERR ? ANDROID_LOG_ERROR : level == LOG_WARN ? ANDROID_LOG_WARN : ANDROID_LOG_INFO, "Lightkeeper", buf + head);
    pthread_mutex_lock(&g_lock);
    if (g_file && g_size < 32u << 20) {  // a log that somebody has to send stays small
        fwrite(buf, 1, (size_t)n, g_file);
        fflush(g_file);
        g_size += (size_t)n;
    }
    pthread_mutex_unlock(&g_lock);
}

typedef struct { void *(*fn)(void *); void *arg; } job;
bool run_thread(void *(*fn)(void *), void *arg) {
    pthread_attr_t a;
    pthread_t t;
    pthread_attr_init(&a);
    pthread_attr_setstacksize(&a, 4 << 20);
    pthread_attr_setdetachstate(&a, PTHREAD_CREATE_DETACHED);
    int r = pthread_create(&t, &a, fn, arg);
    pthread_attr_destroy(&a);
    return !r;
}
long long free_space(const char *path) {
    struct statvfs s;
    return statvfs(path, &s) ? 0 : (long long)s.f_bavail * (long long)s.f_frsize;
}
