/* Shows "Playing Super Mario World EXCOOP" on the player's Discord profile.
 * The Discord application id is read from discord_app_id.txt in the userdata folder
 * (or compiled in with -DSMW_DISCORD_APP_ID="..."). Without an id nothing happens. */
#include "smw_discord.h"
#include "smw_userdata.h"
#ifdef _WIN32
#include <windows.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

#ifndef SMW_DISCORD_APP_ID
#define SMW_DISCORD_APP_ID "1575270428044427395"
#endif

static HANDLE g_pipe = INVALID_HANDLE_VALUE;
static char g_id[40];
static int g_id_loaded, g_ready, g_sent_mode = -1, g_sent_players = -1;
static DWORD g_next_try, g_next_send;
static long long g_start;
/* Presence context: 0 launcher, 1 in a lobby, 2 online match, 3 local co-op. */
static int g_where, g_cur, g_max, g_sent_where = -1, g_sent_max = -1;
static unsigned g_frame, g_lobby_frame = 0xFFFFFF00u;
#ifdef SMW_NO_CONSOLE
#define SMW_DISCORD_NAME "SMWexcoop"
#define SMW_DISCORD_VER " - Beta"
#else
#define SMW_DISCORD_NAME "SMWexcoop (Debug Version)"
#define SMW_DISCORD_VER " - Beta (Debug)"
#endif

static void LoadId(void) {
  g_id_loaded = 1;
  snprintf(g_id, sizeof(g_id), "%s", SMW_DISCORD_APP_ID);
  { char b[48]; int n = 0;
    if (SmwUserData_CfgGet("discord", "app_id", b, sizeof(b))) {
      for (int i = 0; b[i]; i++) if (b[i] >= '0' && b[i] <= '9') g_id[n++] = b[i];
      if (n) { g_id[n] = 0; return; }
    } }
  const char *ad = getenv("APPDATA");
  if (ad) {
    char path[700];
    const char *ud = getenv("SMW_EXCOOP_USERDATA_DIR");
    if (ud && ud[0]) snprintf(path, sizeof(path), "%s/discord_app_id.txt", ud);
    else snprintf(path, sizeof(path), "%s\\SMW EXCOOP USERDATA\\discord_app_id.txt", ad);
    FILE *f = fopen(path, "r");
    if (f) {
      char b[48] = {0};
      if (fgets(b, sizeof(b), f)) {
        int n = 0;
        for (int i = 0; b[i]; i++) if (b[i] >= '0' && b[i] <= '9') g_id[n++] = b[i];
        if (n) g_id[n] = 0;
      }
      fclose(f);
    }
  }
}

static int Send(unsigned op, const char *json) {
  unsigned len = (unsigned)strlen(json);
  char buf[1400];
  if (len > sizeof(buf) - 8) return 0;
  memcpy(buf, &op, 4); memcpy(buf + 4, &len, 4); memcpy(buf + 8, json, len);
  DWORD w = 0;
  return WriteFile(g_pipe, buf, len + 8, &w, NULL) && w == len + 8;
}

static void Drop(void) {
  if (g_pipe != INVALID_HANDLE_VALUE) CloseHandle(g_pipe);
  g_pipe = INVALID_HANDLE_VALUE; g_ready = 0; g_sent_mode = -1; g_sent_where = -1;
}

static void Drain(void) {
  DWORD avail = 0;
  char tmp[2048];
  while (PeekNamedPipe(g_pipe, NULL, 0, NULL, &avail, NULL) && avail) {
    DWORD got = 0;
    if (!ReadFile(g_pipe, tmp, avail > sizeof(tmp) - 1 ? (DWORD)(sizeof(tmp) - 1) : avail, &got, NULL) || !got) break;
    tmp[got] = 0;
    for (DWORD i = 0; i < got; i++) if (!tmp[i]) tmp[i] = ' ';
    if (!g_ready && strstr(tmp, "READY")) g_ready = 1;
  }
  DWORD t;
  if (!PeekNamedPipe(g_pipe, NULL, 0, NULL, &t, NULL)) Drop();   /* Discord closed */
}

/* Optional: discord-rpc.dll (Discord's Rich Presence library) beside the exe. When it is present it is used;
 * otherwise the built-in IPC pipe below does the same job without it. */
typedef struct { const char *state, *details; long long startTimestamp, endTimestamp;
  const char *largeImageKey, *largeImageText, *smallImageKey, *smallImageText, *partyId;
  int partySize, partyMax; const char *matchSecret, *joinSecret, *spectateSecret; signed char instance; } RpcPresence;
static HMODULE g_dll;
static int g_dll_state;   /* 0 untried, 1 in use, -1 unavailable */
static void (*p_Init)(const char *, void *, int, const char *);
static void (*p_Update)(const RpcPresence *);
static void (*p_Run)(void);

static int DllTry(void) {
  if (g_dll_state) return g_dll_state > 0;
  g_dll_state = -1;
  g_dll = LoadLibraryA("discord-rpc.dll");
  if (!g_dll) return 0;
  p_Init = (void (*)(const char *, void *, int, const char *))GetProcAddress(g_dll, "Discord_Initialize");
  p_Update = (void (*)(const RpcPresence *))GetProcAddress(g_dll, "Discord_UpdatePresence");
  p_Run = (void (*)(void))GetProcAddress(g_dll, "Discord_RunCallbacks");
  if (!p_Init || !p_Update) { FreeLibrary(g_dll); g_dll = NULL; return 0; }
  void *handlers[16] = {0};   /* no callbacks needed */
  p_Init(g_id, handlers, 1, NULL);
  g_dll_state = 1;
  return 1;
}

static void Pump(void);
static void PumpPipe(void);
static void Pump(void) {
  if (!g_id_loaded) { LoadId(); g_start = (long long)time(NULL); }
  if (!g_id[0]) return;
  if (DllTry()) {
    if (p_Run) p_Run();
    if (g_where == g_sent_where && g_cur == g_sent_mode && g_max == g_sent_max) return;
    DWORD t = GetTickCount();
    if ((int)(t - g_next_send) < 0) return;
    g_next_send = t + 5000;
    RpcPresence pr; memset(&pr, 0, sizeof(pr));
    const char *st = g_where == 1 ? "In a lobby" : g_where == 2 ? "In an online match" : g_where == 3 ? "Playing local co-op" : "In the launcher";
    char stb[96]; snprintf(stb, sizeof(stb), "%s%s", st, SMW_DISCORD_VER);
    pr.state = stb; pr.details = SMW_DISCORD_NAME; pr.startTimestamp = g_start;
    if ((g_where == 1 || g_where == 2) && g_max >= 2) { pr.partyId = "smw-excoop"; pr.partySize = g_cur < 1 ? 1 : g_cur; pr.partyMax = g_max; }
    p_Update(&pr);
    g_sent_where = g_where; g_sent_mode = g_cur; g_sent_max = g_max;
    return;
  }
  PumpPipe();
}

static void PumpPipe(void) {
  if (!g_id_loaded) { LoadId(); g_start = (long long)time(NULL); }
  if (!g_id[0]) return;
  DWORD now = GetTickCount();
  if (g_pipe == INVALID_HANDLE_VALUE) {
    if ((int)(now - g_next_try) < 0) return;
    g_next_try = now + 20000;
    for (int i = 0; i < 10; i++) {
      char name[64];
      snprintf(name, sizeof(name), "\\\\.\\pipe\\discord-ipc-%d", i);
      g_pipe = CreateFileA(name, GENERIC_READ | GENERIC_WRITE, 0, NULL, OPEN_EXISTING, 0, NULL);
      if (g_pipe != INVALID_HANDLE_VALUE) break;
    }
    if (g_pipe == INVALID_HANDLE_VALUE) return;
    char hs[96];
    snprintf(hs, sizeof(hs), "{\"v\":1,\"client_id\":\"%s\"}", g_id);
    if (!Send(0, hs)) { Drop(); return; }
    g_ready = 0; g_next_send = now + 1500;
    return;
  }
  Drain();
  if (g_pipe == INVALID_HANDLE_VALUE) return;
  if (!g_ready) { if ((int)(now - g_next_send) > 8000) Drop(); return; }
  if (g_where == g_sent_where && g_cur == g_sent_mode && g_max == g_sent_max) return;
  if ((int)(now - g_next_send) < 0) return;
  g_next_send = now + 5000;   /* Discord rate-limits presence updates */
  char js[1200], party[96] = "";
  const char *state = "In the launcher";
  char statebuf[96];
  if (g_where == 1) state = "In a lobby";
  else if (g_where == 2) state = "In an online match";
  else if (g_where == 3) state = "Playing local co-op";
  snprintf(statebuf, sizeof(statebuf), "%s%s", state, SMW_DISCORD_VER); state = statebuf;
  if ((g_where == 1 || g_where == 2) && g_max >= 2)
    snprintf(party, sizeof(party), ",\"party\":{\"id\":\"smw-excoop\",\"size\":[%d,%d]}", g_cur < 1 ? 1 : g_cur, g_max);
  snprintf(js, sizeof(js),
    "{\"cmd\":\"SET_ACTIVITY\",\"args\":{\"pid\":%lu,\"activity\":{\"details\":\"%s\","
    "\"state\":\"%s\",\"timestamps\":{\"start\":%lld}%s}},\"nonce\":\"%lu\"}",
    (unsigned long)GetCurrentProcessId(), SMW_DISCORD_NAME, state, g_start, party, (unsigned long)now);
  if (Send(1, js)) { g_sent_where = g_where; g_sent_mode = g_cur; g_sent_max = g_max; } else Drop();
}

/* In game (called every frame): mode 1 = local co-op, 2 = online match. */
void SmwDiscord_Tick(int mode, int players) {
  g_where = mode == 2 ? 2 : 3; g_cur = players; g_max = players;
  Pump();
}

/* Launcher: SmwDiscord_Lobby is called while a waiting room is drawn; SmwDiscord_LauncherFrame once per frame. */
void SmwDiscord_Lobby(int seated, int max_slots) { g_lobby_frame = g_frame; g_cur = seated; g_max = max_slots; }
void SmwDiscord_LauncherFrame(void) {
  g_frame++;
  if (g_frame - g_lobby_frame <= 2) g_where = 1; else { g_where = 0; g_cur = g_max = 0; }
  Pump();
}
#else
void SmwDiscord_Tick(int mode, int players) { (void)mode; (void)players; }
void SmwDiscord_Lobby(int a, int b) { (void)a; (void)b; }
void SmwDiscord_LauncherFrame(void) {}
#endif
