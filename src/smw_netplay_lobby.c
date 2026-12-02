#include "smw_netplay_lobby.h"

#if defined(SMW_COOP_BUILD) || defined(SMW_NATIVE_NETPLAY)

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#ifdef _WIN32
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#else
#include <arpa/inet.h>
#include <sys/socket.h>
#include <unistd.h>
#endif

#include "smw_userdata.h"
#include "recomp_net/address.h"
#include "recomp_net/lan_lobby.h"
#include "snes_lobby_client.h"
#include "recomp_net/lobby_client.h"
#include "recomp_net/host_ice.h"
#include "recomp_net/host_relay.h"

#define SMW_NETPLAY_GAME "Super Mario World Co-op"
#define SMW_NETPLAY_MAX_LOCAL_ADDRESSES 32

static char g_lobby_url[256];
static char g_external_ip[RNET_IPV4_ADDRESS_TEXT_MAX];
static RNetIpv4Address g_local_addresses[SMW_NETPLAY_MAX_LOCAL_ADDRESSES];
static int g_local_address_count;
static int g_hosting_lan;
static int g_joined_lan;
static int g_remote_ready_requested;
static int g_hub_ice;
static char g_runtime_error[64];
static RecompLauncherCNetplayLaunch g_lan_launch;

static int LobbyDebugEnabled(void) {
  const char *value = getenv("SNES_NET_DEBUG");
  return value && value[0] && strcmp(value, "0") != 0;
}

static const char *LanLobbyPath(void) {
  /* Kept in the user-data folder, not next to the exe. */
  static char path[1024];
  if (!path[0] && !SmwUserData_Path("netplay_lan_lobby.txt", path, sizeof(path)))
    snprintf(path, sizeof(path), "%s", "netplay_lan_lobby.txt");
  return path;
}

static int ReadLanState(RNetLanLobby *state) {
  return rnet_lan_lobby_read(LanLobbyPath(), SMW_NETPLAY_GAME,
                             SNES_GAME_VERSION, state) == RNET_LAN_LOBBY_OK;
}

/* Build label shown in the lobby browser's Version column. It travels in the room name as a suffix
 * " {#Beta}" / " {#Beta (Debug)}" and is stripped again before the name is displayed. */
#ifdef SMW_NO_CONSOLE
#define SMW_BUILD_LABEL "Beta"
#else
#define SMW_BUILD_LABEL "Beta (Debug)"
#endif
static void TagRoomName(const char *name, char *out, size_t cap) {
  char tag[40];
  snprintf(tag, sizeof(tag), " {#%s}", SMW_BUILD_LABEL);
  size_t keep = cap > strlen(tag) + 1 ? cap - strlen(tag) - 1 : 0;
  snprintf(out, cap, "%.*s%s", (int)keep, name && name[0] ? name : "SMW Co-op Lobby", tag);
}
static void SplitRoomName(const char *in, char *name, size_t ncap, char *ver, size_t vcap) {
  const char *p = in ? strstr(in, " {#") : NULL;
  size_t len = in ? strlen(in) : 0;
  if (ver && vcap) ver[0] = 0;
  if (p && len && in[len - 1] == '}' && p < in + len - 3) {
    snprintf(name, ncap, "%.*s", (int)(p - in), in);
    if (ver && vcap) snprintf(ver, vcap, "%.*s", (int)(in + len - 1 - (p + 3)), p + 3);
  } else {
    snprintf(name, ncap, "%s", in ? in : "");
  }
}

static int CreateLanState(const char *name, const char *endpoint,
                          const char *password) {
  RNetLanLobby state;
  const char *player_name = snes_lobby_display_name();
  char advertised[RNET_LAN_LOBBY_ENDPOINT_MAX];
  const char *stored_endpoint = endpoint;
  memset(&state, 0, sizeof(state));
  TagRoomName(name, state.name, sizeof(state.name));
  snprintf(state.game, sizeof(state.game), "%s", SMW_NETPLAY_GAME);
  snprintf(state.game_version, sizeof(state.game_version), "%s",
           SNES_GAME_VERSION);
  /* Online hosts bind all interfaces (0.0.0.0), but that wildcard is not a
   * routable guest destination. The remote service keeps the wildcard bind;
   * the merged LAN row advertises the preferred concrete local address. */
  if (endpoint && strncmp(endpoint, "0.0.0.0:", 8) == 0) {
    RNetIpv4Address address;
    if (rnet_ipv4_enumerate(&address, 1) > 0 && address.address[0]) {
      snprintf(advertised, sizeof(advertised), "%s:%s", address.address,
               endpoint + 8);
      stored_endpoint = advertised;
    }
  }
  snprintf(state.endpoint, sizeof(state.endpoint), "%s",
           stored_endpoint && stored_endpoint[0]
               ? stored_endpoint : "127.0.0.1:7777");
  snprintf(state.host_name, sizeof(state.host_name), "%s",
           player_name && player_name[0] ? player_name : "Host");
  snprintf(state.password, sizeof(state.password), "%s",
           password ? password : "");
  state.host_slot = 0;
  if (rnet_lan_lobby_publish(LanLobbyPath(), &state) !=
      RNET_LAN_LOBBY_OK)
    return 0;
  g_hosting_lan = 1;
  g_joined_lan = 0;
  memset(&g_lan_launch, 0, sizeof(g_lan_launch));
  return 1;
}

static int FillLanLobbyRow(RecompLauncherCNetplayLobby *out) {
  RNetLanLobby state;
  if (!out || !ReadLanState(&state)) return 0;
  memset(out, 0, sizeof(*out));
  snprintf(out->lobby_id, sizeof(out->lobby_id), "lan:%s", state.endpoint);
  {
    char clean[64], ver[32];
    SplitRoomName(state.name, clean, sizeof(clean), ver, sizeof(ver));
    snprintf(out->name, sizeof(out->name), "LAN - %s", clean[0] ? clean : "Lobby");
    snprintf(out->game_version, sizeof(out->game_version), "%s", ver);
  }
  snprintf(out->game_name, sizeof(out->game_name), "%s", state.game);
  out->player_count = state.joiner_name[0] ? 2 : 1;
  out->max_slots = 2;
  out->has_password = state.password[0] != '\0';
  return 1;
}

static int UseLanMembers(RNetLanLobby *state) {
  RNetLanLobby local;
  if (!state) state = &local;
  if (!ReadLanState(state)) return 0;
  if (g_joined_lan) return 1;
  if (!g_hosting_lan) return 0;
  /* Prefer the remote room once it has two seated members. Until then the
   * host-owned record makes the waiting room immediate and deterministic. */
  return state->joiner_name[0] || snes_lobby_member_count() < 2;
}

static SnesLobbyMatchCaps MatchCaps(const RecompLauncherCSettings *settings) {
  SnesLobbyMatchCaps caps;
  memset(&caps, 0, sizeof(caps));
  caps.valid = 1;
  caps.widescreen = 0;
  caps.widescreen_hud = 0;
  caps.ignore_aspect = settings ? settings->ignore_aspect != 0 : 0;
  caps.input_delay = 2;
  caps.ws_extra = 0;
  return caps;
}

/* Lobby server address: SMW_config.ini [lobby] url = ... (older: lobby_url.txt, one line, e.g.
 * ws://myserver:8765) overrides the framework default. */
static const char *DefaultLobbyUrl(void) {
  static char file_url[256];
  static int tried;
  if (!tried) {
    tried = 1;
    char path[512];
    if (SmwUserData_CfgGet("lobby", "url", file_url, sizeof(file_url))) {}
    else if (SmwUserData_Path("lobby_url.txt", path, sizeof(path))) {
      FILE *f = fopen(path, "rb");
      if (f) {
        if (fgets(file_url, sizeof(file_url), f)) {
          size_t n = strlen(file_url);
          while (n && (file_url[n - 1] == '\r' || file_url[n - 1] == '\n' || file_url[n - 1] == ' ')) file_url[--n] = 0;
        }
        fclose(f);
      }
    }
  }
  return file_url[0] ? file_url : snes_lobby_default_url();
}

static const char *DefaultUrl(void *ctx) {
  (void)ctx;
  return g_lobby_url[0] ? g_lobby_url : DefaultLobbyUrl();
}

static void SetUrl(void *ctx, const char *url) {
  (void)ctx;
  snprintf(g_lobby_url, sizeof(g_lobby_url), "%s",
           url && url[0] ? url : DefaultLobbyUrl());
}

static int Connect(void *ctx) {
  (void)ctx;
  /* Waiting-room ICE agents never connected on player-hosted servers (host launch failed with
   * ice_not_connected): use the advertised-UDP-port host transport instead. */
  rnet_lobby_set_relay_via_ice(0);
  /* No host relay: the server then starts the match as plain peer-to-peer ICE (STUN, signalled
   * through the lobby), which needs no waiting-room proof and no open port on LAN. */
  rnet_lobby_set_relay_host_pref(0);
  snes_lobby_set_game_identity(SMW_NETPLAY_GAME, SNES_GAME_VERSION);
  return snes_lobby_connect(DefaultUrl(NULL));
}

static int Connected(void *ctx) {
  (void)ctx;
  return snes_lobby_connected();
}

static void Pump(void *ctx) {
  (void)ctx;
  snes_lobby_pump();
  /* The current room UI treats a connected guest as ready and only exposes
   * Play to the host, while the deployed lobby service still requires both
   * sockets to send set_ready before accepting start. Bridge that protocol
   * detail here so the UI remains a simple wait-room flow. */
  /* Guests now press READY themselves (launcher button); no automatic ready. */
  if (!snes_lobby_in_lobby()) g_remote_ready_requested = 0;
}

static void SetPlayerName(void *ctx, const char *name) {
  (void)ctx;
  snes_lobby_set_display_name(name && name[0] ? name : "Player");
}

void SmwNetplayLobbySetSavedName(const char *name) {
  if (name && name[0]) snes_lobby_set_display_name(name);
}

static const char *PlayerName(void *ctx) {
  (void)ctx;
  return snes_lobby_display_name();
}

static void RequestList(void *ctx) {
  (void)ctx;
  snes_lobby_request_list();
}

static int ListCount(void *ctx) {
  RecompLauncherCNetplayLobby lan;
  (void)ctx;
  return snes_lobby_list_count() + (FillLanLobbyRow(&lan) ? 1 : 0);
}

static int ListGet(void *ctx, int index, RecompLauncherCNetplayLobby *out) {
  SnesLobbyRow row;
  int remote_count;
  (void)ctx;
  if (!out || index < 0) return 0;
  remote_count = snes_lobby_list_count();
  if (index >= remote_count)
    return index == remote_count ? FillLanLobbyRow(out) : 0;
  if (!snes_lobby_list_get(index, &row)) return 0;
  memset(out, 0, sizeof(*out));
  snprintf(out->lobby_id, sizeof(out->lobby_id), "%s", row.lobby_id);
  {
    char ver[32];
    SplitRoomName(row.name, out->name, sizeof(out->name), ver, sizeof(ver));
    snprintf(out->game_version, sizeof(out->game_version), "%s", ver);   /* "" = a build that predates the label */
  }
  snprintf(out->game_name, sizeof(out->game_name), "%s", row.game_name);
  out->player_count = row.player_count;
  out->max_slots = row.max_slots;
  out->has_password = row.has_password;
  return 1;
}

static int RefreshLocalAddresses(void) {
  int count = rnet_ipv4_enumerate(g_local_addresses,
                                  SMW_NETPLAY_MAX_LOCAL_ADDRESSES);
  if (count < 0) count = 0;
  if (count > SMW_NETPLAY_MAX_LOCAL_ADDRESSES)
    count = SMW_NETPLAY_MAX_LOCAL_ADDRESSES;
  g_local_address_count = count;
  return count;
}

static int LocalAddressGet(void *ctx, int index,
                           RecompLauncherCNetplayLocalAddress *out) {
  (void)ctx;
  if (!out || index < 0) return 0;
  if (index == 0) RefreshLocalAddresses();
  if (index >= g_local_address_count) return 0;
  memset(out, 0, sizeof(*out));
  snprintf(out->address, sizeof(out->address), "%s",
           g_local_addresses[index].address);
  snprintf(out->label, sizeof(out->label), "%s",
           g_local_addresses[index].interface_label);
  return 1;
}

static int LocalIp(void *ctx, char *out, size_t out_len) {
  RecompLauncherCNetplayLocalAddress address;
  if (!out || !out_len || !LocalAddressGet(ctx, 0, &address)) return 0;
  snprintf(out, out_len, "%s", address.address);
  return out[0] != '\0';
}

static int ExternalIp(void *ctx, char *out, size_t out_len) {
  RNetExternalIpv4Config config;
  int rc;
  (void)ctx;
  if (!out || !out_len) return 0;
  if (!g_external_ip[0]) {
    rnet_external_ipv4_config_init(&config);
    config.timeout_ms = 900;
    rc = rnet_external_ipv4_discover(&config, g_external_ip,
                                     sizeof(g_external_ip));
    if (rc != RNET_EXTERNAL_IPV4_OK) {
      snprintf(out, out_len, "Unavailable");
      return 0;
    }
  }
  snprintf(out, out_len, "%s", g_external_ip);
  return out[0] != '\0';
}

static void AutoSleepMs(unsigned ms);
/* Creating a room right after (re)connecting failed: the server welcome had not
 * arrived yet. Make sure the lobby socket is up and welcomed (up to ~5 s). */
static int EnsureLobbyReady(void) {
  int i;
  if (snes_lobby_connected() && snes_lobby_player_id()[0]) return 1;
  if (!snes_lobby_connected()) {
    snes_lobby_set_game_identity(SMW_NETPLAY_GAME, SNES_GAME_VERSION);
    snes_lobby_connect(DefaultUrl(NULL));
  }
  for (i = 0; i < 500; ++i) {
    snes_lobby_pump();
    if (snes_lobby_connected() && snes_lobby_player_id()[0]) return 1;
    AutoSleepMs(10);
  }
  return 0;
}

static int Create(void *ctx, const char *name, char *host_endpoint,
                  const char *password,
                  const RecompLauncherCSettings *settings, int lan_only,
                  int max_slots) {
  SnesLobbyMatchCaps caps = MatchCaps(settings);
  const char *endpoint;
  (void)ctx;
  /* EXPERIMENTAL: 2..4 seats online (the lobby's Max Players box); LAN/Direct stays 2. */
  int slots = lan_only ? 2 : (max_slots < 2 ? 2 : max_slots > 8 ? 8 : max_slots);
  if (!host_endpoint || !host_endpoint[0]) return -1;
  g_remote_ready_requested = 0;
  endpoint = host_endpoint;
  if (lan_only) {
    return CreateLanState(name, endpoint, password) ? 0 : -1;
  }
  if (!EnsureLobbyReady()) return -1;
  /* More than two seats cannot run peer-to-peer: the host carries the match over ICE (hub). */
  {
    const char *hub = getenv("SMW_NET_HUB");
    g_hub_ice = (hub && hub[0]=='i') ? 1 : 0;
  }
  rnet_lobby_set_relay_via_ice((slots > 2 && g_hub_ice) ? 1 : 0);
  rnet_lobby_set_relay_host_pref(slots > 2 ? 1 : 0);
  fprintf(stderr, "[netplay] create: %d seats, host relay %s\n", slots, slots > 2 ? (g_hub_ice ? "ON (ICE hub)" : "ON (direct UDP hub)") : "OFF (p2p ICE)");
  g_hosting_lan = 0;
  g_joined_lan = 0;
  memset(&g_lan_launch, 0, sizeof(g_lan_launch));
  /* snes_lobby_create() drops the relay flags (its caps struct has none), and the server only
   * starts a 3+ seat room when the caps say relay=host. Build the RNet caps here and ask for it. */
  {
    RNetLobbyMatchCaps rcaps;
    snes_lobby_configure();
    snes_lobby_caps_to_rnet(&caps, &rcaps);
    rcaps.relay_host = slots > 2 ? 1 : 0;
    char tagged[64];
    TagRoomName(name, tagged, sizeof(tagged));
    return rnet_lobby_create(tagged,
                             SMW_NETPLAY_GAME, SNES_GAME_VERSION,
                             password ? password : "",
                             endpoint, &rcaps, slots);
  }
}

/* Host carries the match (3+ seats). The launcher words its start errors from these. */
static int RelayHostGet(void *ctx) {
  const RNetLobbyMatchCaps *c;
  (void)ctx;
  if (g_hosting_lan || g_joined_lan) return 0;
  c = rnet_lobby_match_caps();
  return (c && c->valid && snes_lobby_in_lobby()) ? (c->relay_host ? 1 : 0) : 0;
}
static int RelayViaIceGet(void *ctx) {
  const RNetLobbyMatchCaps *c;
  (void)ctx;
  if (g_hosting_lan || g_joined_lan || !rnet_host_ice_available()) return 0;
  c = rnet_lobby_match_caps();
  return (c && c->valid && snes_lobby_in_lobby()) ? ((c->relay_host && c->relay_via_ice) ? 1 : 0) : 0;
}
static int RelayStatus(void *ctx, char *out, size_t cap) {
  const RNetLobbyMatchCaps *c;
  RNetHostRelayStatus st;
  int have_st;
  (void)ctx;
  if (!out || !cap) return 0;
  out[0] = 0;
  if (g_hosting_lan || g_joined_lan || !snes_lobby_in_lobby()) return 0;
  if (snes_lobby_member_count() < 3) return 0;
  c = rnet_lobby_match_caps();
  memset(&st, 0, sizeof(st));
  have_st = rnet_lobby_host_relay_status(&st);
  /* Diagnostic for 3+ seat rooms (the server refuses silently): what this build can actually do. */
  snprintf(out, cap, "[3+ seats] ICE=%d caps=%d relay_host=%d via_ice=%d | port: %s%s%s",
           rnet_host_ice_available() ? 1 : 0,
           (c && c->valid) ? 1 : 0, (c && c->relay_host) ? 1 : 0, (c && c->relay_via_ice) ? 1 : 0,
           have_st ? (st.port.done ? "done" : "opening") : "none",
           (have_st && st.port.endpoint[0]) ? " ep=" : "",
           (have_st && st.port.endpoint[0]) ? st.port.endpoint : (have_st ? st.port.detail : ""));
  return 1;
}

static int CreateMaxSlots(void *ctx, int lan_only) {
  (void)ctx;
  return lan_only ? 2 : 8;   /* EXPERIMENTAL: online rooms offer 2..8 seats (multitap on both ports) */
}

static int Join(void *ctx, const char *lobby_id, const char *password,
                char *guest_bind) {
  RNetLanLobby state;
  const char *name;
  (void)ctx;
  g_remote_ready_requested = 0;
  memset(&g_lan_launch, 0, sizeof(g_lan_launch));
  if (lobby_id && strncmp(lobby_id, "lan:", 4) == 0) {
    static char unique[64];
    name = snes_lobby_display_name();
    snprintf(unique, sizeof(unique), "%s", name && name[0] ? name : "Player");
    {
      /* Same name as someone already in the room: "Name (2)", "Name (3)", ... */
      RNetLanLobby cur;
      if (ReadLanState(&cur)) {
        char base[64];
        snprintf(base, sizeof(base), "%s", unique);
        for (int n = 2; n < 9 && (!strcmp(unique, cur.host_name) || !strcmp(unique, cur.joiner_name)); n++)
          snprintf(unique, sizeof(unique), "%s (%d)", base, n);
      }
    }
    if (rnet_lan_lobby_join(LanLobbyPath(), SMW_NETPLAY_GAME,
                            SNES_GAME_VERSION, password ? password : "",
                            unique, &state) !=
        RNET_LAN_LOBBY_OK)
      return -1;
    g_hosting_lan = 0;
    g_joined_lan = 1;
    return 0;
  }
  g_hosting_lan = 0;
  g_joined_lan = 0;
  g_remote_ready_requested = 0;
  /* Preserve the launcher's selected free UDP bind. The engine also handles
   * NULL for unattended auto-launch and other callers without a UI bind. */
  return snes_lobby_join(lobby_id, password ? password : "", guest_bind);
}

static int Leave(void *ctx) {
  int rc;
  (void)ctx;
  if (g_hosting_lan)
    (void)rnet_lan_lobby_leave(LanLobbyPath(), 1);
  else if (g_joined_lan)
    (void)rnet_lan_lobby_leave(LanLobbyPath(), 0);
  g_hosting_lan = 0;
  g_joined_lan = 0;
  g_remote_ready_requested = 0;
  memset(&g_lan_launch, 0, sizeof(g_lan_launch));
  rc = snes_lobby_leave();
  return rc;
}

static int InLobby(void *ctx) {
  (void)ctx;
  return g_hosting_lan || g_joined_lan || snes_lobby_in_lobby();
}

static int IsHost(void *ctx) {
  (void)ctx;
  if (g_hosting_lan || g_joined_lan) return g_hosting_lan ? 1 : 0;
  return snes_lobby_is_host();
}

static int MemberCount(void *ctx) {
  (void)ctx;
  RNetLanLobby state;
  return UseLanMembers(&state) ? 2 : snes_lobby_member_count();
}

static int MemberGet(void *ctx, int index,
                     RecompLauncherCNetplayMember *out) {
  SnesLobbyMember member;
  RNetLanLobby state;
  (void)ctx;
  if (!out) return 0;
  memset(out, 0, sizeof(*out));
  if (UseLanMembers(&state)) {
    if (index < 0 || index > 1) return 0;
    out->slot = index == 0 ? state.host_slot : 1 - state.host_slot;
    out->ready = index == 0 || state.joiner_name[0] != '\0';
    out->is_host = index == 0;
    snprintf(out->display_name, sizeof(out->display_name), "%s",
             index == 0 ? state.host_name : state.joiner_name);
    return 1;
  }
  if (!snes_lobby_member_get(index, &member)) return 0;
  out->slot = member.slot;
  out->ready = member.ready;
  out->is_host = member.slot == 0;
  snprintf(out->display_name, sizeof(out->display_name), "%s",
           member.display_name);
  return 1;
}

static int MoveMember(void *ctx, int from_slot, int to_slot) {
  RNetLanLobby state;
  (void)ctx;
  if (g_hosting_lan && from_slot >= 0 && from_slot <= 1 &&
      to_slot >= 0 && to_slot <= 1 && from_slot != to_slot &&
      ReadLanState(&state))
    return rnet_lan_lobby_set_host_slot(LanLobbyPath(),
                                        1 - state.host_slot);
  return -1;
}

static int KickMember(void *ctx, int slot) {
  RNetLanLobby state;
  (void)ctx;
  if (UseLanMembers(&state)) {
    if (!g_hosting_lan || !state.joiner_name[0] ||
        slot != 1 - state.host_slot)
      return -1;
    return rnet_lan_lobby_leave(LanLobbyPath(), 0);
  }
  return snes_lobby_kick(slot);
}

static int LocalReady(void *ctx) {
  RNetLanLobby state;
  (void)ctx;
  if (UseLanMembers(&state)) return 1;
  return snes_lobby_local_ready();
}

static int AllReady(void *ctx) {
  (void)ctx;
  RNetLanLobby state;
  if (UseLanMembers(&state)) return state.joiner_name[0] != '\0';
  return snes_lobby_all_ready();
}

static int SetReady(void *ctx, int ready) {
  RNetLanLobby state;
  int use_lan;
  (void)ctx;
  use_lan = UseLanMembers(&state);
  if (LobbyDebugEnabled())
    fprintf(stderr, "[netplay lobby] set_ready=%d route=%s\n",
            ready, use_lan ? "lan" : "server");
  if (use_lan) return 0;
  return snes_lobby_set_ready(ready);
}

static int RequestStart(void *ctx,
                        const RecompLauncherCSettings *settings) {
  SnesLobbyMatchCaps caps = MatchCaps(settings);
  RNetLanLobby state;
  int use_lan;
  (void)ctx;
  use_lan = UseLanMembers(&state);
  if (LobbyDebugEnabled())
    fprintf(stderr, "[netplay lobby] request_start route=%s remote_members=%d\n",
            use_lan ? "lan" : "server", snes_lobby_member_count());
  if (g_hosting_lan && use_lan && state.joiner_name[0])
    return rnet_lan_lobby_set_started(LanLobbyPath(), 1);
  /* The start message's caps override the room's: keep relay=host for 3+ seats (snes_lobby_request_start
   * would drop it, and the server then refuses with "ice_needs_two_players"). */
  {
    RNetLobbyMatchCaps rcaps;
    snes_lobby_caps_to_rnet(&caps, &rcaps);
    int rc;
    rcaps.relay_host = snes_lobby_member_count() > 2 ? 1 : 0;
    rc = rnet_lobby_request_start(&rcaps);
    fprintf(stderr, "[netplay] request_start: members=%d valid=%d relay_host=%d ice_pref=%d ice_avail=%d -> rc=%d%s\n",
            snes_lobby_member_count(), rcaps.valid, rcaps.relay_host, rnet_lobby_relay_via_ice(),
            rnet_host_ice_available(), rc, "");
    return rc;
  }
}

static int LaunchPending(void *ctx) {
  RNetLanLobby state;
  const char *colon;
  const char *port;
  (void)ctx;
  if ((g_hosting_lan || g_joined_lan) && !g_lan_launch.enabled &&
      ReadLanState(&state) && state.started) {
    memset(&g_lan_launch, 0, sizeof(g_lan_launch));
    g_lan_launch.enabled = 1;
    g_lan_launch.local_slot = g_hosting_lan
                                ? state.host_slot : 1 - state.host_slot;
    g_lan_launch.input_player = 0;
    g_lan_launch.session_id = 1;
    g_lan_launch.input_delay = 2;
    if (g_hosting_lan) {
      colon = strrchr(state.endpoint, ':');
      port = colon ? colon + 1 : "7777";
      snprintf(g_lan_launch.bind_hostport,
               sizeof(g_lan_launch.bind_hostport), "0.0.0.0:%s", port);
    } else {
      snprintf(g_lan_launch.bind_hostport,
               sizeof(g_lan_launch.bind_hostport), "0.0.0.0:0");
      snprintf(g_lan_launch.peer_hostport,
               sizeof(g_lan_launch.peer_hostport), "%s", state.endpoint);
    }
  }
  return g_lan_launch.enabled || snes_lobby_launch_pending();
}

static void ClearLaunchPending(void *ctx) {
  (void)ctx;
  memset(&g_lan_launch, 0, sizeof(g_lan_launch));
  snes_lobby_clear_launch_pending();
}

static const char *LastError(void *ctx) {
  const SnesLobbyJoinInfo *join;
  (void)ctx;
  if (g_runtime_error[0]) return g_runtime_error;
  join = snes_lobby_join_info();
  return join ? join->last_error : "";
}

static void ClearLastError(void *ctx) {
  (void)ctx;
  g_runtime_error[0] = '\0';
  snes_lobby_clear_last_error();
}

static int FillLaunch(void *ctx, RecompLauncherCNetplayLaunch *out) {
  SnesLobbyJoinInfo join;
  const SnesLobbyMatchCaps *caps;
  (void)ctx;
  if (!out) return 0;
  if (g_lan_launch.enabled) {
    *out = g_lan_launch;
    return 1;
  }
  if (!snes_lobby_try_fill_launch(&join)) return 0;
  caps = snes_lobby_match_caps();
  memset(out, 0, sizeof(*out));
  out->enabled = 1;
  out->local_slot = join.local_slot;
  out->input_player = 0;
  out->session_id = join.session_id;
  out->input_delay = caps && caps->valid ? caps->input_delay : 2;
  out->transport_host = join.transport_host ? 1 : 0;
  out->transport_ice_hub = join.transport_ice_hub ? 1 : 0;
  out->force_input_relay = join.force_input_relay ? 1 : 0;
  out->max_slots = join.max_slots >= 2 ? join.max_slots : 2;
  out->player_count = join.player_count > 0 ? join.player_count : out->max_slots;
  snprintf(out->bind_hostport, sizeof(out->bind_hostport), "%s",
           join.bind_hostport);
  snprintf(out->peer_hostport, sizeof(out->peer_hostport), "%s",
           join.peer_hostport);
  /* Host hub (3+ seats): the host must not be pinned to one guest, or the engine starts a plain pair. */
  if (out->transport_host && out->local_slot == 0 && out->player_count >= 3 && !out->transport_ice_hub)
    out->peer_hostport[0] = '\0';
  /* Guest behind the same NAT as the host: the host's public IP is not reachable from inside
   * (no hairpin). Dial the local address instead; the host listens on every interface. */
  if (out->transport_host && out->local_slot != 0 && out->player_count >= 3 && !out->transport_ice_hub) {
    /* Every guest got the same bind port from the server; two guests on one PC would fight over it. */
    snprintf(out->bind_hostport, sizeof(out->bind_hostport), "0.0.0.0:0");
  }
  if (out->transport_host && out->local_slot != 0 && !out->transport_ice_hub && out->peer_hostport[0]) {
    char ext[64], loc[64], *colon;
    ext[0] = loc[0] = '\0';
    if (ExternalIp(NULL, ext, sizeof(ext)) && LocalIp(NULL, loc, sizeof(loc))) {
      colon = strrchr(out->peer_hostport, ':');
      if (colon && (size_t)(colon - out->peer_hostport) == strlen(ext) &&
          strncmp(out->peer_hostport, ext, strlen(ext)) == 0) {
        char port[16];
        snprintf(port, sizeof(port), "%s", colon);
        snprintf(out->peer_hostport, sizeof(out->peer_hostport), "%s%s", loc, port);
        fprintf(stderr, "[netplay] same NAT as the host -> dialing %s\n", out->peer_hostport);
      }
    }
  }
  return 1;
}

static RecompLauncherCNetplayCallbacks g_callbacks = {
    .ctx = NULL,
    .default_url = DefaultUrl,
    .set_lobby_url = SetUrl,
    .connect = Connect,
    .connected = Connected,
    .pump = Pump,
    .set_player_name = SetPlayerName,
    .player_name = PlayerName,
    .request_list = RequestList,
    .list_count = ListCount,
    .list_get = ListGet,
    .local_ip = LocalIp,
    .external_ip = ExternalIp,
    .create = Create,
#ifdef RECOMP_LAUNCHER_HAS_CREATE_MAX_SLOTS
    .create_max_slots = CreateMaxSlots,
#endif
    .relay_host_get = RelayHostGet,
    .relay_via_ice_get = RelayViaIceGet,
    .relay_status = RelayStatus,
    .join = Join,
    .leave = Leave,
    .in_lobby = InLobby,
    .is_host = IsHost,
    .member_count = MemberCount,
    .member_get = MemberGet,
    .move_member = MoveMember,
    .local_ready = LocalReady,
    .all_ready = AllReady,
    .set_ready = SetReady,
    .request_start = RequestStart,
    .launch_pending = LaunchPending,
    .clear_launch_pending = ClearLaunchPending,
    .fill_launch = FillLaunch,
    .local_address_get = LocalAddressGet,
    .kick_member = KickMember,
    .last_error = LastError,
    .clear_last_error = ClearLastError,
};

static uint64_t AutoNowMs(void) {
#ifdef _WIN32
  return (uint64_t)GetTickCount64();
#else
  struct timespec ts;
  clock_gettime(CLOCK_MONOTONIC, &ts);
  return (uint64_t)ts.tv_sec * 1000u + (uint64_t)ts.tv_nsec / 1000000u;
#endif
}

static void AutoSleepMs(unsigned ms) {
#ifdef _WIN32
  Sleep(ms);
#else
  struct timespec ts;
  ts.tv_sec = (time_t)(ms / 1000u);
  ts.tv_nsec = (long)(ms % 1000u) * 1000000L;
  nanosleep(&ts, NULL);
#endif
}

static int AutoTimedOut(uint64_t deadline) {
  return AutoNowMs() >= deadline;
}

static void AutoLog(const char *role, const char *stage) {
  fprintf(stderr, "[netplay selftest] role=%s stage=%s members=%d ready=%d "
                  "in_lobby=%d error=%s\n",
          role, stage, snes_lobby_member_count(), snes_lobby_all_ready(),
          snes_lobby_in_lobby(), LastError(NULL));
}

int SmwNetplayLauncherAutoLaunch(const char *role, const char *player_name,
                                 const char *lobby_name,
                                 unsigned timeout_ms,
                                 RecompLauncherCNetplayLaunch *out) {
  RecompLauncherCSettings settings;
  RecompLauncherCNetplayLobby row;
  uint64_t deadline;
  uint64_t next_list = 0;
  int is_host;
  int joined = 0;
  int host_ready_sent = 0;
  int start_sent = 0;
  int i;

  if (!role || !lobby_name || !lobby_name[0] || !out) return -1;
  is_host = strcmp(role, "host") == 0;
  if (!is_host && strcmp(role, "guest") != 0) return -1;
  if (timeout_ms < 1000u) timeout_ms = 60000u;
  deadline = AutoNowMs() + timeout_ms;
  memset(&settings, 0, sizeof(settings));
  memset(out, 0, sizeof(*out));
  SetPlayerName(NULL, player_name && player_name[0] ? player_name
                                                    : (is_host ? "HostTest"
                                                               : "GuestTest"));
  if (Connect(NULL) != 0) {
    AutoLog(role, "connect_failed");
    return -2;
  }

  /* Wait for the server welcome, not merely the completed TCP connect. */
  while (!snes_lobby_player_id()[0]) {
    Pump(NULL);
    if (!Connected(NULL)) {
      AutoLog(role, "handshake_disconnected");
      return -3;
    }
    if (AutoTimedOut(deadline)) {
      AutoLog(role, "welcome_timeout");
      return -4;
    }
    AutoSleepMs(10);
  }
  AutoLog(role, "connected");

  if (is_host) {
    char endpoint[64] = "0.0.0.0:7777";
    if (Create(NULL, lobby_name, endpoint, "", &settings, 0, 2) != 0) {
      AutoLog(role, "create_failed");
      return -5;
    }
  }

  while (!LaunchPending(NULL)) {
    Pump(NULL);
    if (!Connected(NULL)) {
      AutoLog(role, "lobby_disconnected");
      return -6;
    }

    if (!is_host && !joined && AutoNowMs() >= next_list) {
      RequestList(NULL);
      next_list = AutoNowMs() + 500u;
    }
    if (!is_host && !joined) {
      for (i = 0; i < snes_lobby_list_count(); ++i) {
        if (ListGet(NULL, i, &row) &&
            strcmp(row.name, lobby_name) == 0 &&
            strcmp(row.game_name, SMW_NETPLAY_GAME) == 0) {
          if (Join(NULL, row.lobby_id, "", NULL) != 0) {
            AutoLog(role, "join_failed");
            return -7;
          }
          joined = 1;
          AutoLog(role, "join_sent");
          break;
        }
      }
    }

    if (is_host && InLobby(NULL) && MemberCount(NULL) >= 2 &&
        !host_ready_sent) {
      if (SetReady(NULL, 1) != 0) {
        AutoLog(role, "ready_failed");
        return -8;
      }
      host_ready_sent = 1;
      AutoLog(role, "ready_sent");
    }
    if (is_host && host_ready_sent && AllReady(NULL) && !start_sent) {
      if (RequestStart(NULL, &settings) != 0) {
        AutoLog(role, "start_failed");
        return -9;
      }
      start_sent = 1;
      AutoLog(role, "start_sent");
    }

    if (AutoTimedOut(deadline)) {
      AutoLog(role, "launch_timeout");
      return -10;
    }
    AutoSleepMs(10);
  }
  if (!FillLaunch(NULL, out)) {
    AutoLog(role, "invalid_launch");
    return -11;
  }
  fprintf(stderr,
          "[netplay selftest] role=%s stage=launch slot=%d session=%u "
          "bind=%s peer=%s\n",
          role, out->local_slot, (unsigned)out->session_id,
          out->bind_hostport, out->peer_hostport);
  return 0;
}

const RecompLauncherCNetplayCallbacks *SmwNetplayLauncherCallbacks(void) {
  return &g_callbacks;
}

void SmwNetplayLauncherPrepareRematch(void) {
  if (g_hosting_lan || g_joined_lan)
    (void)rnet_lan_lobby_set_started(LanLobbyPath(), 0);
  (void)snes_lobby_set_ready(0);
  g_remote_ready_requested = 0;
  snes_lobby_clear_launch_pending();
  memset(&g_lan_launch, 0, sizeof(g_lan_launch));
}

void SmwNetplayLauncherLeaveRoom(void) {
  if (g_hosting_lan || g_joined_lan || snes_lobby_in_lobby())
    (void)Leave(NULL);
  g_remote_ready_requested = 0;
  snes_lobby_clear_launch_pending();
  memset(&g_lan_launch, 0, sizeof(g_lan_launch));
}

const char *SmwNetplayLauncherResumeEndpoint(void) {
  static char endpoint[RNET_LAN_LOBBY_ENDPOINT_MAX];
  RNetLanLobby state;
  if (!(g_hosting_lan || g_joined_lan) || !ReadLanState(&state)) return NULL;
  snprintf(endpoint, sizeof(endpoint), "%s", state.endpoint);
  return endpoint;
}

void SmwNetplayLauncherSetRuntimeError(const char *error_code) {
  snprintf(g_runtime_error, sizeof(g_runtime_error), "%s",
           error_code ? error_code : "");
}

void SmwNetplayLauncherDisconnect(void) {
  if (g_hosting_lan || g_joined_lan || snes_lobby_in_lobby())
    (void)Leave(NULL);
  snes_lobby_disconnect();
  g_remote_ready_requested = 0;
}

#endif /* netplay build */

/* Display name of the player seated in `slot` (lobby or LAN room), or 0 if unknown. */
int SmwNetplayLobbyNameForSlot(int slot, char *out, unsigned cap) {
  if (!out || !cap) return 0;
  out[0] = 0;
  int n = MemberCount(NULL);
  for (int i = 0; i < n; i++) {
    RecompLauncherCNetplayMember m;
    if (!MemberGet(NULL, i, &m)) continue;
    if (m.slot == slot && m.display_name[0]) {
      snprintf(out, cap, "%s", m.display_name);
      return 1;
    }
  }
  return 0;
}

/* ---- in-game chat transport ----------------------------------------------
 * Room lobby (online / lobby-server LAN): the server relays the line and echoes it back.
 * Direct games: a small UDP side channel next to the game on port 47811, peer to peer. */
#ifdef _WIN32
typedef SOCKET ChatSock;
#define CHAT_BAD INVALID_SOCKET
#else
#include <fcntl.h>
typedef int ChatSock;
#define CHAT_BAD (-1)
#endif
#define CHAT_PORT_A 47811
#define CHAT_PORT_B 47812
static ChatSock g_cs = CHAT_BAD;
static int g_cs_failed;
static unsigned g_chat_id;            /* random per process: ignore our own packets (same-PC tests) */
static struct sockaddr_in g_chat_peer;
static int g_chat_have_peer;          /* ip known (from the room) */
static int g_chat_peer_exact;         /* ip+port learned from a received packet */
static char g_chat_peer_str[96];
static unsigned g_chat_hello_ms;
static int g_chat_got_any;
static unsigned g_chat_lobby_seq;

static unsigned ChatNowMs(void) {
#ifdef _WIN32
  return (unsigned)GetTickCount();
#else
  return (unsigned)(clock() * 1000 / CLOCKS_PER_SEC);
#endif
}

static void ChatSockOpen(void) {
  if (g_cs != CHAT_BAD || g_cs_failed) return;
#ifdef _WIN32
  WSADATA wsa;
  WSAStartup(MAKEWORD(2, 2), &wsa);
#endif
  g_cs = socket(AF_INET, SOCK_DGRAM, 0);
  if (g_cs == CHAT_BAD) { g_cs_failed = 1; return; }
  int bound = 0;
  for (int i = 0; i < 2 && !bound; i++) {
    struct sockaddr_in a;
    memset(&a, 0, sizeof(a));
    a.sin_family = AF_INET;
    a.sin_port = htons(i == 0 ? CHAT_PORT_A : CHAT_PORT_B);
    a.sin_addr.s_addr = htonl(INADDR_ANY);
    bound = bind(g_cs, (struct sockaddr *)&a, sizeof(a)) == 0;
  }
  if (!bound) {
#ifdef _WIN32
    closesocket(g_cs);
#else
    close(g_cs);
#endif
    g_cs = CHAT_BAD; g_cs_failed = 1; return;
  }
#ifdef _WIN32
  u_long nb = 1; ioctlsocket(g_cs, FIONBIO, &nb);
  { /* an ICMP "port unreachable" must not make recvfrom fail */
    DWORD ret = 0; BOOL off = FALSE;
    WSAIoctl(g_cs, _WSAIOW(IOC_VENDOR, 12), &off, sizeof(off), NULL, 0, &ret, NULL, NULL);
  }
#else
  fcntl(g_cs, F_SETFL, fcntl(g_cs, F_GETFL, 0) | O_NONBLOCK);
#endif
  { int on = 1; setsockopt(g_cs, SOL_SOCKET, SO_BROADCAST, (const char *)&on, sizeof(on)); }
  g_chat_id = (unsigned)ChatNowMs() * 2654435761u + (unsigned)(size_t)&g_cs;
}

void SmwNetplayChatSetPeer(const char *hostport) {
  if (!hostport || !hostport[0] || !strcmp(hostport, g_chat_peer_str)) return;
  snprintf(g_chat_peer_str, sizeof(g_chat_peer_str), "%s", hostport);
  char ip[64]; size_t n = 0;
  while (hostport[n] && hostport[n] != ':' && n < sizeof(ip) - 1) { ip[n] = hostport[n]; n++; }
  ip[n] = 0;
  struct in_addr ia;
  if (!strcmp(ip, "0.0.0.0") || inet_pton(AF_INET, ip, &ia) != 1) return;
  if (g_chat_peer_exact) return;
  memset(&g_chat_peer, 0, sizeof(g_chat_peer));
  g_chat_peer.sin_family = AF_INET;
  g_chat_peer.sin_addr = ia;
  g_chat_have_peer = 1;
}

/* Send one datagram to the peer: the learned address, or both chat ports of the room's ip. */
static int ChatSendRaw(const char *pkt, int len) {
  struct sockaddr_in to = g_chat_peer;
  int ok = 0;
  if (g_chat_peer_exact) {
    return sendto(g_cs, pkt, len, 0, (struct sockaddr *)&to, sizeof(to)) == len;
  }
  to.sin_port = htons(CHAT_PORT_A);
  ok |= sendto(g_cs, pkt, len, 0, (struct sockaddr *)&to, sizeof(to)) == len;
  to.sin_port = htons(CHAT_PORT_B);
  ok |= sendto(g_cs, pkt, len, 0, (struct sockaddr *)&to, sizeof(to)) == len;
  return ok;
}

static int LobbyChatActive(void) { return snes_lobby_member_count() >= 2; }

/* 1 = sent over the direct channel (caller shows its own line), 2 = sent via the lobby
 * (the server echoes it back), -1 = nothing reachable. */
int SmwNetplayChatSend(const char *name, const char *text) {
  if (!text || !text[0]) return -1;
  if (LobbyChatActive() && rnet_lobby_send_chat(text) == 0) return 2;
  ChatSockOpen();
  if (g_cs == CHAT_BAD) return -1;          /* chat port could not be opened */
  if (!g_chat_have_peer && !g_chat_peer_exact) return -3; /* other player not found yet */
  char pkt[340];
  int len = snprintf(pkt, sizeof(pkt), "SMWC1\n%08x\n%s\n%s", g_chat_id, name ? name : "Player", text);
  if (len <= 0 || len >= (int)sizeof(pkt)) return -1;
  return ChatSendRaw(pkt, len) ? 1 : -1;
}

int SmwNetplayChatPoll(char *from, unsigned fcap, char *text, unsigned tcap, int *mine,
                       const char *local_name) {
  (void)local_name;
  if (!from || !text || !fcap || !tcap) return 0;
  if (LobbyChatActive()) {
    int n = rnet_lobby_chat_count();
    for (int i = 0; i < n; i++) {
      RNetLobbyChatMsg m;
      if (!rnet_lobby_chat_get(i, &m)) continue;
      if (m.seq <= g_chat_lobby_seq) continue;
      g_chat_lobby_seq = m.seq;
      snprintf(from, fcap, "%s", m.is_system ? "" : m.from);
      snprintf(text, tcap, "%s", m.text);
      if (mine) *mine = m.is_local;
      return 1;
    }
    return 0;
  }
  ChatSockOpen();
  if (g_cs == CHAT_BAD) return 0;
  if (!g_chat_have_peer && !g_chat_peer_exact) {
    /* No address for the other player yet (a LAN host only learns it from the guest): announce
     * ourselves on the local network and on this PC so either side can find the other. */
    unsigned now = ChatNowMs();
    if (now - g_chat_hello_ms > 1500) {
      g_chat_hello_ms = now;
      char hello[48];
      int hl = snprintf(hello, sizeof(hello), "SMWC1\n%08x\n\n", g_chat_id);
      const unsigned long targets[2] = {0xFFFFFFFFul, 0x7F000001ul};
      for (int t = 0; t < 2; t++) for (int pt = 0; pt < 2; pt++) {
        struct sockaddr_in to; memset(&to, 0, sizeof(to));
        to.sin_family = AF_INET; to.sin_addr.s_addr = htonl((uint32_t)targets[t]);
        to.sin_port = htons(pt ? CHAT_PORT_B : CHAT_PORT_A);
        sendto(g_cs, hello, hl, 0, (struct sockaddr *)&to, sizeof(to));
      }
    }
  }
  if (g_chat_have_peer && !g_chat_got_any) {
    unsigned now = ChatNowMs();
    if (now - g_chat_hello_ms > 1500) {
      g_chat_hello_ms = now;
      char hello[48];
      int hl = snprintf(hello, sizeof(hello), "SMWC1\n%08x\n\n", g_chat_id);
      ChatSendRaw(hello, hl);
    }
  }
  for (;;) {
    char buf[320];
    struct sockaddr_in src;
#ifdef _WIN32
    int sl = (int)sizeof(src);
#else
    socklen_t sl = sizeof(src);
#endif
    int got = (int)recvfrom(g_cs, buf, sizeof(buf) - 1, 0, (struct sockaddr *)&src, &sl);
    if (got <= 0) return 0;
    buf[got] = 0;
    if (strncmp(buf, "SMWC1\n", 6) != 0) continue;
    char *idp = buf + 6;
    char *nl0 = strchr(idp, '\n');
    if (!nl0) continue;
    *nl0 = 0;
    if ((unsigned)strtoul(idp, NULL, 16) == g_chat_id) continue; /* our own packet */
    g_chat_peer = src; g_chat_have_peer = 1; g_chat_peer_exact = 1;
    g_chat_got_any = 1;
    char *name = nl0 + 1;
    char *nl = strchr(name, '\n');
    if (!nl) continue;
    *nl = 0;
    char *msg = nl + 1;
    if (!msg[0]) continue; /* hello */
    snprintf(from, fcap, "%s", name[0] ? name : "Player");
    snprintf(text, tcap, "%s", msg);
    if (mine) *mine = 0;
    return 1;
  }
}

/* Debug aid: 0 = nothing, bit0 = lobby route, bit1 = peer address known, bit2 = a packet arrived, bit3 = socket failed. */
int SmwNetplayChatDebugState(void) {
  return (LobbyChatActive() ? 1 : 0) | (g_chat_have_peer || g_chat_peer_exact ? 2 : 0) |
         (g_chat_got_any ? 4 : 0) | (g_cs_failed ? 8 : 0);
}

/* Slot of the player with this display name (lobby or LAN room), or -1. */
int SmwNetplayLobbySlotForName(const char *name) {
  if (!name || !name[0]) return -1;
  int n = MemberCount(NULL);
  for (int i = 0; i < n; i++) {
    RecompLauncherCNetplayMember m;
    if (MemberGet(NULL, i, &m) && !strcmp(m.display_name, name)) return m.slot;
  }
  return -1;
}
