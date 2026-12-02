/* In-game chat: T opens the box, Enter sends, Esc closes. New lines pop up for a few seconds
 * even when the box is closed. Drawn by the host over the picture; the game itself is untouched. */
#include "smw_ingame_chat.h"
#include "smw_i18n.h"
#include "smw_overlay.h"
#include "smw_netplay_lobby.h"
#include "smw_character.h"
#if !defined(SMW_NATIVE_NETPLAY) && !defined(SMW_COOP_BUILD)
/* Builds without netplay: no transport, the chat is never enabled. */
void SmwNetplayChatSetPeer(const char *p) { (void)p; }
int SmwNetplayLobbySlotForName(const char *n) { (void)n; return -1; }
int SmwNetplayLobbyNameForSlot(int slot, char *out, unsigned cap) { (void)slot; if (out && cap) out[0] = 0; return 0; }
int SmwNetplayChatDebugState(void) { return 0; }
int SmwNetplayChatSend(const char *n, const char *t) { (void)n; (void)t; return -1; }
int SmwNetplayChatPoll(char *f, unsigned fc, char *t, unsigned tc, int *m, const char *l) {
  (void)f; (void)fc; (void)t; (void)tc; (void)m; (void)l; return 0;
}
#endif
#include <string.h>
#include <ctype.h>
#include <stdlib.h>
#include <stdint.h>
#include <stdio.h>
#include "smw_userdata.h"

#define MAXMSG 120
#define LINELEN 190
typedef struct { char name[32]; char text[LINELEN]; unsigned t; int mine; int system; int slot; } Msg;
static Msg g_msg[MAXMSG];
static int g_count;
static int g_open, g_active, g_scroll, g_online, g_quit;
static char g_in[LINELEN];
static int g_len;
static char g_local[32] = "";

static int g_local_slot;
static char g_myid[24];
typedef struct { char name[32]; char id[20]; } PeerId;
static PeerId g_peer[8];
static int g_npeer;
static const char *MyId(void) {
  if (!g_myid[0] && !SmwUserData_NetplayId(g_myid, sizeof(g_myid))) snprintf(g_myid, sizeof(g_myid), "?");
  return g_myid;
}
static void RememberId(const char *name, const char *id) {
  for (int i = 0; i < g_npeer; i++)
    if (!strcmp(g_peer[i].name, name)) { snprintf(g_peer[i].id, sizeof(g_peer[i].id), "%s", id); return; }
  if (g_npeer < 8) {
    snprintf(g_peer[g_npeer].name, sizeof(g_peer[0].name), "%s", name);
    snprintf(g_peer[g_npeer].id, sizeof(g_peer[0].id), "%s", id);
    g_npeer++;
  }
}
static const char *IdOf(const char *name) {
  for (int i = 0; i < g_npeer; i++) if (!strcmp(g_peer[i].name, name)) return g_peer[i].id;
  return NULL;
}
static unsigned g_pal_next;
static int g_pal_got, g_pal_reply;
static void Add(const char *name, const char *text, int mine, int system) {
  if (g_count == MAXMSG) { memmove(&g_msg[0], &g_msg[1], sizeof(Msg) * (MAXMSG - 1)); g_count--; }
  Msg *m = &g_msg[g_count++];
  memset(m, 0, sizeof(*m));
  snprintf(m->name, sizeof(m->name), "%s", name ? name : "");
  if (system && text) SmwI18n_Ascii(SmwTr(text), m->text, sizeof(m->text));   /* translated, accents folded for the overlay font */
  else snprintf(m->text, sizeof(m->text), "%s", text ? text : "");
  m->t = SmwOverlay_Now(); m->mine = mine; m->system = system;
  if (mine) m->slot = g_local_slot;
  else {
    int sl = SmwNetplayLobbySlotForName(m->name);   /* lobby/LAN room members */
    m->slot = sl >= 0 ? sl : (g_local_slot == 0 ? 1 : 0);
  }
}

static int g_swallow_key;      /* key that closed the chat: its press must not reach the game (Enter = Start = pause) */
static unsigned g_swallow_until;
static void CloseChat(int key) {
  g_open = 0;
  g_swallow_key = key; g_swallow_until = SmwOverlay_Now() + 600;
}
int SmwChat_IsOpen(void) {
  if (g_open) return 1;
  /* keep the keyboard muted until the closing key is let go (or 600 ms) */
  return g_swallow_key && (int)(g_swallow_until - SmwOverlay_Now()) > 0;
}

static void SendPalette(void) {
  int32_t c[15];
  char t[128];
  SmwCharacter_GetOwnColors(c);
  strcpy(t, "~PAL1~");
  for (int i = 0; i < 15; i++) {
    char one[8];
    if (c[i] < 0) strcpy(one, "------"); else snprintf(one, sizeof(one), "%06X", (unsigned)c[i] & 0xFFFFFFu);
    strcat(t, one);
  }
  { static const char *const lc[6] = {"N", "L", "T", "W", "X", "Y"}; int ol = SmwCharacter_GetOwnLook(); strcat(t, lc[(ol >= 0 && ol < 6) ? ol : 0]); }
  { int y = SmwCharacter_GetOwnYoshi(); size_t tl = strlen(t); t[tl] = y == 4 ? '0' : y == 6 ? '1' : y == 8 ? '2' : y == 10 ? '3' : '-'; t[tl + 1] = 0; }   /* Yoshi colour */   /* character look: one message carries both */
  SmwNetplayChatSend(g_local[0] ? g_local : "Player", t);
  { char idm[40]; snprintf(idm, sizeof(idm), "~PID~%s", MyId()); SmwNetplayChatSend(g_local[0] ? g_local : "Player", idm); }   /* netplay id, never shown */
}

/* Palette sync lines travel through the chat transport but are never shown. */
static int HandleControl(const char *from, const char *text, int mine) {
  if (!strncmp(text, "~PID~", 5)) { if (!mine && strlen(text) >= 5 + 16) { char id[20]; memcpy(id, text + 5, 16); id[16] = 0; RememberId(from, id); } return 1; }
  if (strncmp(text, "~PAL", 4) != 0) return 0;
  if (mine) return 1;
  if (!strncmp(text, "~PALQ~", 6)) { g_pal_reply = 1; return 1; }
  if (!strncmp(text, "~PAL1~", 6) && strlen(text) >= 6 + 90) {
    int32_t c[15];
    for (int i = 0; i < 15; i++) {
      char one[8]; memcpy(one, text + 6 + i * 6, 6); one[6] = 0;
      c[i] = one[0] == '-' ? -1 : (int32_t)strtoul(one, NULL, 16);
    }
    int sl = SmwNetplayLobbySlotForName(from);
    if (sl < 0 || sl == g_local_slot) sl = g_local_slot == 0 ? 1 : 0;
    SmwCharacter_SetRemoteColors(sl, c);
#ifndef SMW_NO_CONSOLE   /* debug build only: shows who the colors were stored for */
    { char msg[120]; snprintf(msg, sizeof(msg), "[sync] colors from '%s' -> seat %d (you are seat %d) look=%c", from, sl, g_local_slot, text[6 + 90]); Add("", msg, 0, 1); }
#endif
    SmwCharacter_SetRemoteLook(sl, strlen(text) > 6 + 90 ? (text[6 + 90] == 'L' ? 1 : text[6 + 90] == 'T' ? 2 : text[6 + 90] == 'W' ? 3 : text[6 + 90] == 'X' ? 4 : text[6 + 90] == 'Y' ? 5 : 0) : 0);
    { int yc = strlen(text) > 6 + 91 ? text[6 + 91] : 0; SmwCharacter_SetRemoteYoshi(sl, yc == '0' ? 4 : yc == '1' ? 6 : yc == '2' ? 8 : yc == '3' ? 10 : 0); }
    g_pal_got = 1;
  }
  return 1;
}

void SmwChat_Tick(int active, const char *peer, const char *local_name, int local_slot) {
  g_local_slot = local_slot;
  if (local_name && local_name[0]) snprintf(g_local, sizeof(g_local), "%s", local_name);
  if (active == 1) {   /* the room's name for this seat (it carries the "(2)" suffix on LAN duplicates) */
    char rn[48];
    if (SmwNetplayLobbyNameForSlot(local_slot, rn, sizeof(rn)) && rn[0]) snprintf(g_local, sizeof(g_local), "%s", rn);
  }
  if (active == 1 && !g_online) { g_count = 0; g_scroll = 0; g_pal_got = 0; g_pal_reply = 0; g_pal_next = SmwOverlay_Now() + 1500; }
  g_online = (active == 1);
  g_active = active != 0;
  if (!active) { g_open = 0; return; }
  if (!g_online) return;   /* local co-op: chat window only for commands, no network */
  SmwNetplayChatSetPeer(peer);
  char from[48], text[256]; int mine;
  for (int i = 0; i < 8 && SmwNetplayChatPoll(from, sizeof(from), text, sizeof(text), &mine, g_local); i++)
    if (!HandleControl(from, text, mine)) Add(from, text, mine, 0);
  unsigned now = SmwOverlay_Now();
  if (g_pal_reply) { g_pal_reply = 0; SendPalette(); }
#ifndef SMW_NO_CONSOLE   /* debug build only: why the other player's colors have not arrived */
  {
    static unsigned dbg_next;
    if (!g_pal_got && (int)(now - dbg_next) >= 0) {
      dbg_next = now + 6000;
      int st = SmwNetplayChatDebugState();
      char msg[120];
      snprintf(msg, sizeof(msg), "[sync] waiting for the other player's colors: %s, address %s, packets %s%s",
               (st & 1) ? "via lobby" : "direct (UDP)", (st & 2) ? "known" : "NOT known",
               (st & 4) ? "received" : "none yet", (st & 8) ? ", chat port FAILED" : "");
      Add("", msg, 0, 1);
    }
  }
#endif
  if (!g_pal_got && (int)(now - g_pal_next) >= 0) {   /* keep asking until the other side answered */
    g_pal_next = now + 3000;
    SmwNetplayChatSend(g_local[0] ? g_local : "Player", "~PALQ~");
    SendPalette();
  } else if (g_pal_got && (int)(now - g_pal_next) >= 0) {
    /* slow or lagging links drop messages: keep re-sending our colours now and then (silent) */
    g_pal_next = now + 12000;
    SendPalette();
  }
}

static char ShiftChar(int k) {
  if (k >= 'a' && k <= 'z') return (char)(k - 32);
  switch (k) {
    case '1': return '!'; case '2': return '@'; case '3': return '#'; case '5': return '%';
    case '8': return '*'; case '9': return '('; case '0': return ')'; case '-': return '_';
    case '=': return '+'; case ';': return ':'; case '\'': return '"'; case ',': return '<';
    case '.': return '>'; case '/': return '?';
    default: return 0;
  }
}

int SmwChat_HandleKey(int key, int mod, int pressed) {
  if (!g_active) return 0;
  if (g_swallow_key && (int)(g_swallow_until - SmwOverlay_Now()) <= 0) g_swallow_key = 0;
  if (g_swallow_key && !g_open && !pressed && key == g_swallow_key) { g_swallow_key = 0; return 1; }
  if (g_swallow_key && !g_open && pressed && key == g_swallow_key) return 1;
  if (!g_open) {
    if (pressed && key == 't' && !(mod & 0x00c0) /* no Ctrl */) {
      g_open = 1; g_len = 0; g_in[0] = 0; g_scroll = 0;
      return 1;
    }
    return 0;
  }
  if (!pressed) return 1;
  if (key == 27) { CloseChat(key); return 1; }                  /* Esc */
  if (key == 13 || key == 0x40000058 /* keypad enter */) {       /* Enter */
    if (g_len > 0 && g_in[0] == '/') {
      char cmd[64]; int n = 0;
      while (g_in[1 + n] && g_in[1 + n] != ' ' && n < 62) { cmd[n] = (char)tolower((unsigned char)g_in[1 + n]); n++; }
      cmd[n] = 0;
      if (!strcmp(cmd, "players") || !strcmp(cmd, "jogadores")) {
        Add("", "Players:", 0, 1);
        int shown = 0;
        for (int sl = 0; sl < 4; sl++) {
          char nm[48];
          if (!g_online && sl > 0) break;
          if (g_online) { if (!SmwNetplayLobbyNameForSlot(sl, nm, sizeof(nm)) || !nm[0]) continue; }
          else snprintf(nm, sizeof(nm), "%s", g_local[0] ? g_local : "Player");
          const char *id = (g_online && sl != g_local_slot) ? IdOf(nm) : MyId();
          char line[120];
          snprintf(line, sizeof(line), "%d. %s - %s", sl + 1, nm, id ? id : "...");
          Add("", line, 0, 1); shown++;
        }
        if (!shown) Add("", "No players found.", 0, 1);
      }
      else if (!strcmp(cmd, "help") || !strcmp(cmd, "ajuda") || !strcmp(cmd, "?")) { Add("", "Commands:", 0, 1);
        Add("", "/help - list all commands", 0, 1);
        Add("", "/players - list the players and their IDs", 0, 1);
      }
      else Add("", "Unknown command. Type /help.", 0, 1);
    } else if (g_len > 0 && !g_online) {
      Add("", "Chat needs an online or LAN match. Commands: /help", 0, 1);
    } else if (g_len > 0) {
      int r = SmwNetplayChatSend(g_local[0] ? g_local : "Player", g_in);
      if (r == 1) Add(g_local[0] ? g_local : "Player", g_in, 1, 0);
      else if (r == -3) Add("", "Waiting for the other player's chat link. Try again in a few seconds.", 0, 1);
      else if (r < 0) Add("", "Chat unavailable (could not open the chat port).", 0, 1);
    }
    CloseChat(key); return 1;
  }
  if (key == 8) { if (g_len > 0) g_in[--g_len] = 0; return 1; }  /* Backspace */
  if (key == 0x40000052) { g_scroll++; return 1; }               /* Up */
  if (key == 0x40000051) { if (g_scroll > 0) g_scroll--; return 1; } /* Down */
  char c = 0;
  if (key >= 32 && key < 127) {
    int shift = (mod & 0x0003) != 0, caps = (mod & 0x2000) != 0;   /* KMOD_CAPS */
    if (key >= 'a' && key <= 'z') c = (char)((shift != caps) ? key - 32 : key);   /* Caps Lock flips letters only */
    else if (shift) c = ShiftChar(key);
    else c = (char)key;
    if (!c && !(mod & 0x0003)) c = (char)key;
    if (c == 0) c = (char)key;
  }
  if (c && g_len < 150) { g_in[g_len++] = c; g_in[g_len] = 0; }
  return 1;
}

typedef struct { char text[LINELEN + 40]; const Msg *m; int first; } VLine;

static int Wrap(VLine *out, int max, int maxc) {
  int n = 0;
  for (int i = 0; i < g_count && n < max - 8; i++) {
    const Msg *m = &g_msg[i];
    char full[LINELEN + 48];
    if (m->system) snprintf(full, sizeof(full), "%s", m->text);
    else snprintf(full, sizeof(full), "%s: %s", m->name, m->text);
    int len = (int)strlen(full), p = 0, first = 1;
    while (p < len && n < max) {
      int take = len - p < maxc ? len - p : maxc;
      if (take == maxc && p + take < len) { /* break at a space if there is one */
        int q = take; while (q > maxc / 2 && full[p + q] != ' ') q--;
        if (full[p + q] == ' ') take = q + 1;
      }
      memcpy(out[n].text, full + p, take); out[n].text[take] = 0;
      out[n].m = m; out[n].first = first; n++; p += take; first = 0;
    }
  }
  return n;
}

/* One visual line: the sender's name in the player's colour (same as the name tag), the rest white. */
static void DrawLine(void *r, int x, int y, const VLine *vl, int s, int alpha) {
  const Msg *m = vl->m;
  unsigned char a = (unsigned char)alpha;
  if (m->system) { SmwOverlay_Text(r, x, y, vl->text, s, 190, 190, 190, a); return; }
  int pre = vl->first ? (int)strlen(m->name) + 1 : 0;   /* "name:" */
  int len = (int)strlen(vl->text);
  if (pre > len) pre = len;
  unsigned char rgb[3];
  SmwCharacter_TagColor(m->slot, rgb);
  if (pre > 0) {
    char head[LINELEN + 40];
    memcpy(head, vl->text, pre); head[pre] = 0;
    SmwOverlay_Text(r, x, y, head, s, rgb[0], rgb[1], rgb[2], a);
  }
  SmwOverlay_Text(r, x + pre * 6 * s, y, vl->text + pre, s, 255, 255, 255, a);
}

void SmwChat_Draw(void *r, int x, int y, int w, int h) {
  if (!g_active || w <= 0 || h <= 0) return;
  int s = h / 220; if (s < 2) s = 2;
  int cw = 6 * s, lh = 9 * s;
  int maxc = (int)(w * 0.55) / cw; if (maxc < 20) maxc = 20; if (maxc > 80) maxc = 80;
  static VLine v[400];
  int n = Wrap(v, 400, maxc);
  unsigned now = SmwOverlay_Now();
  int x0 = x + 3 * s, base = y + h - 3 * s;
  if (g_open) {
    int rows = 12;
    int maxscroll = n > rows ? n - rows : 0;
    if (g_scroll > maxscroll) g_scroll = maxscroll;
    int last = n - g_scroll, first = last - rows; if (first < 0) first = 0;
    int boxh = (rows + 2) * lh;
    int boxw = maxc * cw + 4 * s;
    SmwOverlay_Rect(r, x0 - 2 * s, base - boxh, boxw, boxh + s, 0, 0, 0, 150);
    int ly = base - 2 * lh;
    for (int i = last - 1; i >= first; i--, ly -= lh) {
      DrawLine(r, x0, ly, &v[i], s, 255);
    }
    if (n == 0) { char nm[48]; SmwI18n_Ascii(SmwTr("No messages yet."), nm, sizeof(nm)); SmwOverlay_Text(r, x0, base - 2 * lh, nm, s, 190, 190, 190, 255); }
    char line[LINELEN + 8];
    snprintf(line, sizeof(line), "> %s%s", g_in, (now / 400) % 2 ? "_" : " ");
    int show = (int)strlen(line) > maxc ? (int)strlen(line) - maxc : 0;
    SmwOverlay_Rect(r, x0 - 2 * s, base - lh, boxw, lh + s, 20, 20, 60, 200);
    SmwOverlay_Text(r, x0, base - lh + s, line + show, s, 255, 255, 120, 255);
    return;
  }
  /* closed: only fresh lines, fading out */
  int ly = base - lh, shown = 0;
  for (int i = n - 1; i >= 0 && shown < 6; i--) {
    unsigned age = now - v[i].m->t;
    if (age > 7000) break;
    int a = age > 5500 ? (int)(255 - (age - 5500) * 255 / 1500) : 255;
    if (a < 0) a = 0;
    int bw = (int)strlen(v[i].text) * cw + 4 * s;
    SmwOverlay_Rect(r, x0 - 2 * s, ly - s, bw, lh, 0, 0, 0, (unsigned char)(a * 140 / 255));
    DrawLine(r, x0, ly, &v[i], s, a);
    ly -= lh; shown++;
  }
}

int SmwChat_QuitRequested(void) { return g_quit; }
