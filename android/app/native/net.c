// The network, as in loader/src/shim_net.c: the game reaches nothing but the emulator on this phone. These functions take the place of
// bionic's for libraries that are loaded after this one (-z global), so for libGame.so.
//  - Every host name gets an address of its own, 127.77.x.y. A TCP connection to it, or to any public address, goes to the emulator at
//    127.0.0.1:PORT, which first gets the line "DRLOADER <host> <port>\n".
//  - UDP datagrams (the game server) go to the same port, with the 6 bytes of the address that the game meant in front; replies as well.
//  - Everything else is refused.
#include "common.h"
#include <arpa/inet.h>
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <netdb.h>
#include <netinet/in.h>
#include <poll.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>

int g_net_server_port;
static void *libc_sym(const char *name) {
    static void *h;
    if (!h) h = dlopen("libc.so", RTLD_NOW);
    return dlsym(h, name);
}
#define REAL(name) static __typeof__(&name) real; if (!real) real = (__typeof__(&name))libc_sym(#name)
#define PUBLIC __attribute__((visibility("default")))

#define MAX_HOSTS 1024
static char *g_hosts[MAX_HOSTS];
static int g_nhosts;
static pthread_mutex_t g_lock = PTHREAD_MUTEX_INITIALIZER;
static uint32_t fake_ip_for(const char *host) {
    pthread_mutex_lock(&g_lock);
    int i = 0;
    while (i < g_nhosts && strcasecmp(g_hosts[i], host)) i++;
    if (i == g_nhosts && g_nhosts < MAX_HOSTS) {
        g_hosts[g_nhosts++] = strdup(host);
        LOGI("net: %s -> the local server", host);
    }
    pthread_mutex_unlock(&g_lock);
    uint8_t b[4] = { 127, 77, (uint8_t)((i + 1) >> 8), (uint8_t)(i + 1) };
    uint32_t v;
    memcpy(&v, b, 4);
    return v;
}
static const char *host_for(const uint8_t *b) {
    int i = (b[2] << 8 | b[3]) - 1;
    return b[0] == 127 && b[1] == 77 && i >= 0 && i < g_nhosts ? g_hosts[i] : NULL;
}

// The IPv4 address in a sockaddr, also as ::ffff:a.b.c.d. False for anything else.
static bool v4_of(const struct sockaddr *a, socklen_t l, uint8_t ip[4], uint8_t port[2]) {
    if (a && a->sa_family == AF_INET && l >= sizeof(struct sockaddr_in)) {
        const struct sockaddr_in *x = (const void *)a;
        memcpy(ip, &x->sin_addr, 4);
        memcpy(port, &x->sin_port, 2);
        return true;
    }
    if (a && a->sa_family == AF_INET6 && l >= sizeof(struct sockaddr_in6)) {
        const struct sockaddr_in6 *x = (const void *)a;
        memcpy(ip, x->sin6_addr.s6_addr + 12, 4);
        memcpy(port, &x->sin6_port, 2);
        return IN6_IS_ADDR_V4MAPPED(&x->sin6_addr);
    }
    return false;
}
static socklen_t emulator(int family, struct sockaddr_storage *out) {
    memset(out, 0, sizeof *out);
    out->ss_family = (sa_family_t)family;
    if (family == AF_INET6) {
        struct sockaddr_in6 *x = (void *)out;
        x->sin6_port = htons((uint16_t)g_net_server_port);
        inet_pton(AF_INET6, "::ffff:127.0.0.1", &x->sin6_addr);
        return sizeof *x;
    }
    struct sockaddr_in *x = (void *)out;
    x->sin_port = htons((uint16_t)g_net_server_port);
    x->sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    return sizeof *x;
}

#define UDP_FDS 4096
static struct { atomic_bool on; uint8_t peer[6]; } g_udp[UDP_FDS];

PUBLIC int getaddrinfo(const char *node, const char *service, const struct addrinfo *hints, struct addrinfo **res) {
    *res = NULL;
    int fam = hints ? hints->ai_family : AF_UNSPEC;
    if (fam != AF_UNSPEC && fam != AF_INET) return EAI_FAMILY;
    uint16_t port = 0;
    if (service) {
        char *end;
        long p = strtol(service, &end, 10);
        if (*end) p = !strcmp(service, "https") ? 443 : !strcmp(service, "http") ? 80 : -1;
        if (p < 0) return EAI_SERVICE;
        port = (uint16_t)p;
    }
    struct in_addr v = { htonl(INADDR_LOOPBACK) };
    if (node && strcasecmp(node, "localhost") && !inet_aton(node, &v)) v.s_addr = fake_ip_for(node);
    static const int types[2][2] = { { SOCK_STREAM, IPPROTO_TCP }, { SOCK_DGRAM, IPPROTO_UDP } };
    struct addrinfo **tail = res;
    for (int i = 0; i < 2; i++) {
        if (hints && hints->ai_socktype && hints->ai_socktype != types[i][0]) continue;
        struct addrinfo *ai = calloc(1, sizeof *ai + sizeof(struct sockaddr_in));
        struct sockaddr_in *sa = (void *)(ai + 1);
        sa->sin_family = AF_INET;
        sa->sin_port = htons(port);
        sa->sin_addr = v;
        ai->ai_family = AF_INET;
        ai->ai_socktype = types[i][0];
        ai->ai_protocol = types[i][1];
        ai->ai_addrlen = sizeof *sa;
        ai->ai_addr = (void *)sa;
        if (hints && hints->ai_flags & AI_CANONNAME && node) ai->ai_canonname = strdup(node);
        *tail = ai;
        tail = &ai->ai_next;
    }
    return 0;
}
PUBLIC void freeaddrinfo(struct addrinfo *r) {
    while (r) {
        struct addrinfo *n = r->ai_next;
        free(r->ai_canonname);
        free(r);
        r = n;
    }
}
PUBLIC int getnameinfo(const struct sockaddr *a, socklen_t l, char *h, size_t hl, char *s, size_t sl, int f) {
    uint8_t ip[4], port[2];
    if (!v4_of(a, l, ip, port)) return EAI_FAMILY;
    const char *name = f & NI_NUMERICHOST ? NULL : host_for(ip);
    if (h && hl) { if (name) snprintf(h, hl, "%s", name); else snprintf(h, hl, "%u.%u.%u.%u", ip[0], ip[1], ip[2], ip[3]); }
    if (s && sl) snprintf(s, sl, "%u", port[0] << 8 | port[1]);
    return 0;
}
PUBLIC struct hostent *gethostbyname(const char *name) {
    static _Thread_local struct { struct hostent h; uint32_t ip; char *list[2], *none[1]; char name[256]; } r;
    struct in_addr v = { htonl(INADDR_LOOPBACK) };
    if (strcasecmp(name, "localhost") && !inet_aton(name, &v)) v.s_addr = fake_ip_for(name);
    r.ip = v.s_addr;
    snprintf(r.name, sizeof r.name, "%s", name);
    r.list[0] = (char *)&r.ip;
    r.h = (struct hostent){ r.name, r.none, AF_INET, 4, r.list };
    return &r.h;
}

static bool send_all(int fd, const char *b, size_t n) {
    while (n) {
        ssize_t k = send(fd, b, n, MSG_NOSIGNAL);
        if (k <= 0) { if (k < 0 && errno == EINTR) continue; return false; }
        b += k;
        n -= (size_t)k;
    }
    return true;
}
PUBLIC int connect(int fd, const struct sockaddr *a, socklen_t l) {
    REAL(connect);
    uint8_t ip[4], port[2];
    int type = 0;
    socklen_t tl = sizeof type;
    if (!a || a->sa_family == AF_UNIX || a->sa_family == AF_UNSPEC) return real(fd, a, l);
    getsockopt(fd, SOL_SOCKET, SO_TYPE, &type, &tl);
    if (!v4_of(a, l, ip, port)) { errno = ENETUNREACH; return -1; }
    const char *host = host_for(ip);
    bool here = ip[0] == 127 && !host;
    if (type == SOCK_DGRAM && fd >= 0 && fd < UDP_FDS) atomic_store(&g_udp[fd].on, false);
    if (here) {  // on this phone, but only the server: a proxy or another app could lead out of it
        if ((port[0] << 8 | port[1]) == g_net_server_port) return real(fd, a, l);
        LOGW("net: a connection to port %d of this phone is refused", port[0] << 8 | port[1]);
        errno = ECONNREFUSED;
        return -1;
    }
    struct sockaddr_storage to;
    socklen_t n = emulator(a->sa_family, &to);
    if (type == SOCK_DGRAM) {
        if (fd >= UDP_FDS) { errno = ENETUNREACH; return -1; }
        memcpy(g_udp[fd].peer, ip, 4);
        memcpy(g_udp[fd].peer + 4, port, 2);
        atomic_store(&g_udp[fd].on, true);
        LOGI("net: udp fd %d to %u.%u.%u.%u:%u, by way of the local server", fd, ip[0], ip[1], ip[2], ip[3], port[0] << 8 | port[1]);
        return real(fd, (void *)&to, n);
    }
    char line[400];
    if (host) snprintf(line, sizeof line, "DRLOADER %s %u\n", host, port[0] << 8 | port[1]);
    else snprintf(line, sizeof line, "DRLOADER %u.%u.%u.%u %u\n", ip[0], ip[1], ip[2], ip[3], port[0] << 8 | port[1]);
    int flags = fcntl(fd, F_GETFL);
    fcntl(fd, F_SETFL, flags & ~O_NONBLOCK);  // it is on this phone: there at once
    int r = real(fd, (void *)&to, n);
    int e = errno;
    if (!r && !send_all(fd, line, strlen(line))) { r = -1; e = errno; }
    fcntl(fd, F_SETFL, flags);
    if (r) LOGW("net: the local server does not answer on port %d (%s) for %.*s", g_net_server_port, strerror(e), (int)strcspn(line, "\n"), line);
    errno = e;
    return r;
}
PUBLIC int bind(int fd, const struct sockaddr *a, socklen_t l) {
    REAL(bind);
    struct sockaddr_storage s;
    if (!a || l > sizeof s) return real(fd, a, l);
    memcpy(&s, a, l);
    if (s.ss_family == AF_INET && ((struct sockaddr_in *)&s)->sin_addr.s_addr == INADDR_ANY) ((struct sockaddr_in *)&s)->sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    return real(fd, (void *)&s, l);
}

PUBLIC ssize_t sendto(int fd, const void *b, size_t n, int f, const struct sockaddr *a, socklen_t l) {
    REAL(sendto);
    uint8_t pre[6];
    struct sockaddr_storage to;
    socklen_t tl = 0;
    if (fd < 0 || fd >= UDP_FDS) return real(fd, b, n, f, a, l);
    if (a) {
        if (a->sa_family == AF_UNIX) return real(fd, b, n, f, a, l);
        if (!v4_of(a, l, pre, pre + 4) || (pre[0] == 127 && !host_for(pre) && (pre[4] << 8 | pre[5]) != g_net_server_port)) { errno = ENETUNREACH; return -1; }
        if (pre[0] == 127 && !host_for(pre)) return real(fd, b, n, f, a, l);
        tl = emulator(a->sa_family, &to);
        if (!atomic_exchange(&g_udp[fd].on, true)) LOGI("net: udp fd %d to %u.%u.%u.%u:%u, by way of the local server", fd, pre[0], pre[1], pre[2], pre[3], pre[4] << 8 | pre[5]);
    } else if (atomic_load(&g_udp[fd].on)) memcpy(pre, g_udp[fd].peer, 6);
    else return real(fd, b, n, f, NULL, 0);
    struct iovec v[2] = { { pre, 6 }, { (void *)b, n } };
    struct msghdr m = { .msg_name = tl ? &to : NULL, .msg_namelen = tl, .msg_iov = v, .msg_iovlen = 2 };
    static __typeof__(&sendmsg) real_msg;
    if (!real_msg) real_msg = (__typeof__(&sendmsg))libc_sym("sendmsg");
    ssize_t r = real_msg(fd, &m, f);
    return r >= 6 ? r - 6 : r;
}
PUBLIC ssize_t recvfrom(int fd, void *b, size_t n, int f, struct sockaddr *a, socklen_t *l) {
    REAL(recvfrom);
    if (fd < 0 || fd >= UDP_FDS || !atomic_load(&g_udp[fd].on)) return real(fd, b, n, f, a, l);
    uint8_t pre[6];
    struct sockaddr_storage from;
    struct iovec v[2] = { { pre, 6 }, { b, n } };
    struct msghdr m = { .msg_name = &from, .msg_namelen = sizeof from, .msg_iov = v, .msg_iovlen = 2 };
    static __typeof__(&recvmsg) real_msg;
    if (!real_msg) real_msg = (__typeof__(&recvmsg))libc_sym("recvmsg");
    ssize_t r = real_msg(fd, &m, f);
    if (r < 0) return r;
    if (r < 6) { errno = EAGAIN; return -1; }
    if (a && l) {
        union { struct sockaddr_in in; struct sockaddr_in6 in6; } s;
        memset(&s, 0, sizeof s);
        socklen_t sl = sizeof s.in;
        if (from.ss_family == AF_INET6) {
            s.in6.sin6_family = AF_INET6;
            s.in6.sin6_addr.s6_addr[10] = s.in6.sin6_addr.s6_addr[11] = 0xff;
            memcpy(s.in6.sin6_addr.s6_addr + 12, pre, 4);
            memcpy(&s.in6.sin6_port, pre + 4, 2);
            sl = sizeof s.in6;
        } else {
            s.in.sin_family = AF_INET;
            memcpy(&s.in.sin_addr, pre, 4);
            memcpy(&s.in.sin_port, pre + 4, 2);
        }
        memcpy(a, &s, *l < sl ? *l : sl);
        *l = sl;
    }
    return r - 6;
}
PUBLIC ssize_t sendmsg(int fd, const struct msghdr *m, int f) {
    REAL(sendmsg);
    bool ours = fd >= 0 && fd < UDP_FDS && atomic_load(&g_udp[fd].on);
    const struct sockaddr *a = m->msg_name;
    if (!ours && (!a || a->sa_family == AF_UNIX)) return real(fd, m, f);
    char *b = NULL;
    size_t n = 0;
    for (size_t i = 0; i < m->msg_iovlen; i++) n += m->msg_iov[i].iov_len;
    b = malloc(n + 1);
    n = 0;
    for (size_t i = 0; i < m->msg_iovlen; i++) { memcpy(b + n, m->msg_iov[i].iov_base, m->msg_iov[i].iov_len); n += m->msg_iov[i].iov_len; }
    ssize_t r = sendto(fd, b, n, f, a, m->msg_namelen);
    int e = errno;
    free(b);
    errno = e;
    return r;
}
PUBLIC ssize_t recvmsg(int fd, struct msghdr *m, int f) {
    REAL(recvmsg);
    if (fd < 0 || fd >= UDP_FDS || !atomic_load(&g_udp[fd].on)) return real(fd, m, f);
    char *b = malloc(65536);
    ssize_t r = recvfrom(fd, b, 65536, f, m->msg_name, m->msg_name ? &m->msg_namelen : NULL);
    int e = errno;
    size_t at = 0;
    for (size_t i = 0; i < m->msg_iovlen && r > 0 && at < (size_t)r; i++) {
        size_t k = m->msg_iov[i].iov_len < (size_t)r - at ? m->msg_iov[i].iov_len : (size_t)r - at;
        memcpy(m->msg_iov[i].iov_base, b + at, k);
        at += k;
    }
    m->msg_controllen = 0;
    m->msg_flags = 0;
    free(b);
    errno = e;
    return r;
}
PUBLIC int close(int fd) {
    REAL(close);
    if (fd >= 0 && fd < UDP_FDS) atomic_store(&g_udp[fd].on, false);
    return real(fd);
}

// For the emulated downloader of the SDK (sdk.c): GET by way of the emulator only
int net_local_http_get(const char *url, char **body, size_t *len) {
    *body = NULL;
    *len = 0;
    const char *h = strstr(url, "://");
    h = h ? h + 3 : url;
    const char *path = strchr(h, '/');
    char host[256];
    snprintf(host, sizeof host, "%.*s", path ? (int)(path - h) : (int)strlen(h), h);
    int port = strncmp(url, "http://", 7) ? 443 : 80;
    char *colon = strchr(host, ':');
    if (colon) { port = atoi(colon + 1); *colon = 0; }
    struct sockaddr_storage to;
    socklen_t tl = emulator(AF_INET, &to);
    int s = socket(AF_INET, SOCK_STREAM | SOCK_CLOEXEC, 0);
    if (s < 0) return 0;
    char req[2048];
    int n = snprintf(req, sizeof req, "DRLOADER %s %d\nGET %s HTTP/1.1\r\nHost: %s\r\nUser-Agent: drloader-orbit\r\nConnection: close\r\n\r\n", host, port, path ? path : "/", host);
    if (n >= (int)sizeof req || connect(s, (void *)&to, tl) || !send_all(s, req, (size_t)n)) { close(s); return 0; }
    size_t cap = 1 << 16, got = 0;
    char *buf = malloc(cap + 1);
    for (;;) {
        if (got + 65536 > cap) buf = realloc(buf, (cap *= 2) + 1);
        ssize_t r = recv(s, buf + got, 65536, 0);
        if (r < 0 && errno == EINTR) continue;
        if (r <= 0) break;
        got += (size_t)r;
    }
    close(s);
    buf[got] = 0;
    char *end = memmem(buf, got, "\r\n\r\n", 4);
    int status = 0;
    if (!end || sscanf(buf, "HTTP/%*s %d", &status) != 1) { free(buf); return 0; }
    *len = got - (size_t)(end + 4 - buf);
    *body = malloc(*len + 1);
    memcpy(*body, end + 4, *len);
    (*body)[*len] = 0;
    free(buf);
    return status;
}
