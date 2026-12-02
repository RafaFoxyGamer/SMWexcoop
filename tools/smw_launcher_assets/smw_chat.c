/* smw_chat.c - see smw_chat.h. Wire format: one line per message,
 *   "M|<name>|<text>\n"   (name/text never contain '|' or control characters). */
#include "smw_chat.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <winsock2.h>
#include <ws2tcpip.h>
typedef SOCKET sk_t;
#define SK_INVALID INVALID_SOCKET
static void sk_startup(void) {
    static int started;
    WSADATA w;
    if (!started && WSAStartup(MAKEWORD(2, 2), &w) == 0) started = 1;
}
static void sk_close(sk_t s) { if (s != SK_INVALID) closesocket(s); }
static void sk_nonblock(sk_t s) { u_long m = 1; ioctlsocket(s, FIONBIO, &m); }
static int  sk_would_block(void) {
    int e = WSAGetLastError();
    return e == WSAEWOULDBLOCK || e == WSAEINPROGRESS || e == WSAEALREADY;
}
#define SK_SEND_FLAGS 0
#else
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <netdb.h>
#include <netinet/in.h>
#include <sys/select.h>
#include <sys/socket.h>
#include <unistd.h>
typedef int sk_t;
#define SK_INVALID (-1)
static void sk_startup(void) {}
static void sk_close(sk_t s) { if (s != SK_INVALID) close(s); }
static void sk_nonblock(sk_t s) { int f = fcntl(s, F_GETFL, 0); fcntl(s, F_SETFL, f | O_NONBLOCK); }
static int  sk_would_block(void) { return errno == EWOULDBLOCK || errno == EAGAIN || errno == EINPROGRESS || errno == EALREADY; }
#ifdef MSG_NOSIGNAL
#define SK_SEND_FLAGS MSG_NOSIGNAL
#else
#define SK_SEND_FLAGS 0
#endif
#endif

#define MAX_PEERS 8
#define LOG_MAX   100
#define LINE_MAX_BYTES 400
#define CONNECT_TIMEOUT_S 8

typedef struct { sk_t s; char buf[LINE_MAX_BYTES + 8]; int len; } Peer;

static struct {
    int         mode;
    sk_t        listener;
    sk_t        pending;
    time_t      pending_since;
    Peer        peers[MAX_PEERS];
    char        status[160];
    SmwChatLine log[LOG_MAX];
    int         log_count;       /* total lines ever added, capped view below */
} G;
static int g_init;

static void init_peers(void) {
    if (g_init) return;
    G.mode = SMW_CHAT_OFF;
    G.listener = SK_INVALID;
    G.pending = SK_INVALID;
    for (int i = 0; i < MAX_PEERS; ++i) G.peers[i].s = SK_INVALID;
    snprintf(G.status, sizeof(G.status), "Not connected.");
    g_init = 1;
}

static void set_status(const char* fmt, const char* a) { snprintf(G.status, sizeof(G.status), fmt, a ? a : ""); }

static void add_line(const char* name, const char* text, int kind) {
    SmwChatLine* l;
    if (G.log_count >= LOG_MAX) {
        memmove(&G.log[0], &G.log[1], sizeof(G.log[0]) * (LOG_MAX - 1));
        G.log_count = LOG_MAX - 1;
    }
    l = &G.log[G.log_count++];
    snprintf(l->name, sizeof(l->name), "%s", name ? name : "");
    snprintf(l->text, sizeof(l->text), "%s", text ? text : "");
    l->kind = kind;
}

/* Copy src into dst (cap incl. NUL) dropping '|', control characters and edge blanks. */
static void clean(char* dst, size_t cap, const char* src) {
    size_t n = 0;
    if (!src) src = "";
    while (*src == ' ') ++src;
    for (; *src && n + 1 < cap; ++src) {
        unsigned char c = (unsigned char)*src;
        if (c == '|' || c < 32 || c == 127) continue;
        dst[n++] = (char)c;
    }
    while (n > 0 && dst[n - 1] == ' ') --n;
    dst[n] = '\0';
}

static void peer_drop(int i) {
    sk_close(G.peers[i].s);
    G.peers[i].s = SK_INVALID;
    G.peers[i].len = 0;
}

static int peer_count(void) {
    int n = 0;
    for (int i = 0; i < MAX_PEERS; ++i) if (G.peers[i].s != SK_INVALID) ++n;
    return n;
}

static int peer_send(int i, const char* data, int len) {
    int off = 0;
    while (off < len) {
        int n = (int)send(G.peers[i].s, data + off, len - off, SK_SEND_FLAGS);
        if (n > 0) { off += n; continue; }
        if (n < 0 && sk_would_block()) return 0;   /* buffer full: drop this message */
        peer_drop(i);
        return 0;
    }
    return 1;
}

static void broadcast(const char* wire, int len, int except) {
    for (int i = 0; i < MAX_PEERS; ++i)
        if (i != except && G.peers[i].s != SK_INVALID) peer_send(i, wire, len);
}

static int make_wire(char* out, size_t cap, const char* name, const char* text) {
    char n[SMW_CHAT_NAME_MAX], t[SMW_CHAT_TEXT_MAX];
    clean(n, sizeof(n), name);
    clean(t, sizeof(t), text);
    if (!n[0]) snprintf(n, sizeof(n), "Player");
    if (!t[0]) return 0;
    return snprintf(out, cap, "M|%s|%s\n", n, t);
}

static void handle_line(int from, char* line) {
    char *name, *text, *bar;
    if (line[0] != 'M' || line[1] != '|') return;
    name = line + 2;
    bar = strchr(name, '|');
    if (!bar) return;
    *bar = '\0';
    text = bar + 1;
    {
        char n[SMW_CHAT_NAME_MAX], t[SMW_CHAT_TEXT_MAX], wire[LINE_MAX_BYTES];
        clean(n, sizeof(n), name);
        clean(t, sizeof(t), text);
        if (!t[0]) return;
        if (!n[0]) snprintf(n, sizeof(n), "Player");
        add_line(n, t, SMW_CHAT_LINE_CHAT);
        if (G.mode == SMW_CHAT_HOSTING) {   /* relay to everyone else */
            int w = make_wire(wire, sizeof(wire), n, t);
            if (w > 0) broadcast(wire, w, from);
        }
    }
}

static void peer_read(int i) {
    Peer* p = &G.peers[i];
    for (;;) {
        char tmp[256];
        int n = (int)recv(p->s, tmp, sizeof(tmp), 0);
        if (n > 0) {
            for (int k = 0; k < n; ++k) {
                char c = tmp[k];
                if (c == '\n') {
                    p->buf[p->len] = '\0';
                    handle_line(i, p->buf);
                    p->len = 0;
                } else if (p->len < LINE_MAX_BYTES) {
                    p->buf[p->len++] = c;
                } else {            /* line too long: drop the sender */
                    peer_drop(i);
                    return;
                }
            }
            continue;
        }
        if (n == 0) { peer_drop(i); return; }
        if (sk_would_block()) return;
        peer_drop(i);
        return;
    }
}

int smw_chat_mode(void) { init_peers(); return G.mode; }
int smw_chat_peers(void) { init_peers(); return peer_count(); }
const char* smw_chat_status(void) { init_peers(); return G.status; }
int smw_chat_line_count(void) { init_peers(); return G.log_count; }
const SmwChatLine* smw_chat_line(int i) { init_peers(); return (i >= 0 && i < G.log_count) ? &G.log[i] : NULL; }

void smw_chat_stop(void) {
    int was;
    init_peers();
    was = G.mode;
    sk_close(G.listener); G.listener = SK_INVALID;
    sk_close(G.pending);  G.pending = SK_INVALID;
    for (int i = 0; i < MAX_PEERS; ++i) peer_drop(i);
    G.mode = SMW_CHAT_OFF;
    set_status("%s", "Not connected.");
    if (was != SMW_CHAT_OFF) add_line("", "Disconnected.", SMW_CHAT_LINE_SYSTEM);
}

int smw_chat_host(int port) {
    struct sockaddr_in a;
    sk_t s;
    init_peers();
    smw_chat_stop();
    if (port < 1024 || port > 65535) { set_status("%s", "Pick a port between 1024 and 65535."); return 0; }
    sk_startup();
    s = socket(AF_INET, SOCK_STREAM, 0);
    if (s == SK_INVALID) { set_status("%s", "Could not create a socket."); return 0; }
#ifndef _WIN32
    { int one = 1; setsockopt(s, SOL_SOCKET, SO_REUSEADDR, (const char*)&one, sizeof(one)); }
#endif
    memset(&a, 0, sizeof(a));
    a.sin_family = AF_INET;
    a.sin_addr.s_addr = htonl(INADDR_ANY);
    a.sin_port = htons((unsigned short)port);
    if (bind(s, (struct sockaddr*)&a, sizeof(a)) != 0 || listen(s, MAX_PEERS) != 0) {
        sk_close(s);
        set_status("%s", "That port is busy. Try another one.");
        return 0;
    }
    sk_nonblock(s);
    G.listener = s;
    G.mode = SMW_CHAT_HOSTING;
    snprintf(G.status, sizeof(G.status), "Hosting on port %d. Share your address with your friends.", port);
    add_line("", "Room opened.", SMW_CHAT_LINE_SYSTEM);
    return 1;
}

int smw_chat_join(const char* host, int port) {
    struct sockaddr_in a;
    sk_t s;
    int r;
    init_peers();
    smw_chat_stop();
    if (!host || !host[0] || port < 1 || port > 65535) { set_status("%s", "Type an address and a port."); return 0; }
    sk_startup();
    memset(&a, 0, sizeof(a));
    a.sin_family = AF_INET;
    a.sin_port = htons((unsigned short)port);
    if (inet_pton(AF_INET, host, &a.sin_addr) != 1) {
        struct addrinfo hints, *res = NULL;
        memset(&hints, 0, sizeof(hints));
        hints.ai_family = AF_INET;
        hints.ai_socktype = SOCK_STREAM;
        if (getaddrinfo(host, NULL, &hints, &res) != 0 || !res) { set_status("%s", "Could not find that address."); return 0; }
        a.sin_addr = ((struct sockaddr_in*)res->ai_addr)->sin_addr;
        freeaddrinfo(res);
    }
    s = socket(AF_INET, SOCK_STREAM, 0);
    if (s == SK_INVALID) { set_status("%s", "Could not create a socket."); return 0; }
    sk_nonblock(s);
    r = connect(s, (struct sockaddr*)&a, sizeof(a));
    if (r != 0 && !sk_would_block()) { sk_close(s); set_status("%s", "Could not connect."); return 0; }
    G.pending = s;
    G.pending_since = time(NULL);
    G.mode = SMW_CHAT_CONNECTING;
    set_status("%s", "Connecting...");
    return 1;
}

static void poll_connecting(void) {
    fd_set w, e;
    struct timeval tv = {0, 0};
    int err = 0;
    socklen_t len = (socklen_t)sizeof(err);
    FD_ZERO(&w); FD_ZERO(&e);
    FD_SET(G.pending, &w); FD_SET(G.pending, &e);
    if (select((int)G.pending + 1, NULL, &w, &e, &tv) > 0) {
        if (FD_ISSET(G.pending, &e) || getsockopt(G.pending, SOL_SOCKET, SO_ERROR, (char*)&err, &len) != 0 || err != 0) {
            sk_close(G.pending); G.pending = SK_INVALID;
            G.mode = SMW_CHAT_OFF;
            set_status("%s", "Could not connect. Check the address, the port and the host's firewall.");
            return;
        }
        G.peers[0].s = G.pending; G.peers[0].len = 0; G.pending = SK_INVALID;
        G.mode = SMW_CHAT_CONNECTED;
        set_status("%s", "Connected.");
        add_line("", "Connected to the room.", SMW_CHAT_LINE_SYSTEM);
        return;
    }
    if (time(NULL) - G.pending_since > CONNECT_TIMEOUT_S) {
        sk_close(G.pending); G.pending = SK_INVALID;
        G.mode = SMW_CHAT_OFF;
        set_status("%s", "Connection timed out.");
    }
}

void smw_chat_poll(void) {
    init_peers();
    if (G.mode == SMW_CHAT_OFF) return;
    if (G.mode == SMW_CHAT_CONNECTING) { poll_connecting(); return; }
    if (G.mode == SMW_CHAT_HOSTING) {
        for (;;) {
            sk_t c = accept(G.listener, NULL, NULL);
            int slot = -1;
            if (c == SK_INVALID) break;
            for (int i = 0; i < MAX_PEERS; ++i) if (G.peers[i].s == SK_INVALID) { slot = i; break; }
            if (slot < 0) { sk_close(c); continue; }
            sk_nonblock(c);
            G.peers[slot].s = c; G.peers[slot].len = 0;
            add_line("", "Someone joined the room.", SMW_CHAT_LINE_SYSTEM);
        }
    }
    {
        int before = peer_count();
        for (int i = 0; i < MAX_PEERS; ++i) if (G.peers[i].s != SK_INVALID) peer_read(i);
        if (G.mode == SMW_CHAT_HOSTING && peer_count() < before)
            add_line("", "Someone left the room.", SMW_CHAT_LINE_SYSTEM);
        if (G.mode == SMW_CHAT_CONNECTED && G.peers[0].s == SK_INVALID) {
            G.mode = SMW_CHAT_OFF;
            set_status("%s", "The host closed the room.");
            add_line("", "The host closed the room.", SMW_CHAT_LINE_SYSTEM);
        }
    }
}

int smw_chat_send(const char* my_name, const char* text) {
    char wire[LINE_MAX_BYTES], n[SMW_CHAT_NAME_MAX], t[SMW_CHAT_TEXT_MAX];
    int w;
    init_peers();
    if (G.mode != SMW_CHAT_HOSTING && G.mode != SMW_CHAT_CONNECTED) return 0;
    w = make_wire(wire, sizeof(wire), my_name, text);
    if (w <= 0) return 0;
    clean(n, sizeof(n), my_name);
    clean(t, sizeof(t), text);
    if (!n[0]) snprintf(n, sizeof(n), "Player");
    add_line(n, t, SMW_CHAT_LINE_SELF);
    broadcast(wire, w, -1);
    return 1;
}

int smw_chat_local_ip(char* out, int cap) {
    /* UDP "connect" sends nothing; it only makes the OS pick the outgoing interface. */
    struct sockaddr_in a, me;
    socklen_t len = (socklen_t)sizeof(me);
    sk_t s;
    int ok = 0;
    if (!out || cap < 16) return 0;
    out[0] = '\0';
    sk_startup();
    s = socket(AF_INET, SOCK_DGRAM, 0);
    if (s == SK_INVALID) return 0;
    memset(&a, 0, sizeof(a));
    a.sin_family = AF_INET;
    a.sin_port = htons(9);
    inet_pton(AF_INET, "192.0.2.1", &a.sin_addr);   /* TEST-NET, never routed */
    if (connect(s, (struct sockaddr*)&a, sizeof(a)) == 0 &&
        getsockname(s, (struct sockaddr*)&me, &len) == 0 &&
        inet_ntop(AF_INET, &me.sin_addr, out, (socklen_t)cap) != NULL)
        ok = out[0] && strcmp(out, "0.0.0.0") != 0;
    sk_close(s);
    return ok;
}
