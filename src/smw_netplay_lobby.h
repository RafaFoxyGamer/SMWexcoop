#ifndef SMW_NETPLAY_LOBBY_H
#define SMW_NETPLAY_LOBBY_H

#if defined(SMW_COOP_BUILD) || defined(SMW_NATIVE_NETPLAY)

#include "recomp_launcher.h"

/* recomp-ui owns the lobby presentation. These callbacks adapt its generic
 * two-player UI to snesrecomp's lobby client for the SMW co-op build. */
const RecompLauncherCNetplayCallbacks *SmwNetplayLauncherCallbacks(void);
/* Deterministic integration-test path for exercising the deployed online
 * lobby and ICE signaling without automating ImGui. The lobby connection is
 * intentionally left open after success because it relays ICE signals. */
int SmwNetplayLauncherAutoLaunch(const char *role, const char *player_name,
                                 const char *lobby_name,
                                 unsigned timeout_ms,
                                 RecompLauncherCNetplayLaunch *out);
/* Reset a completed match back to the existing waiting room without dropping
 * the lobby connection or LAN registry seat. */
void SmwNetplayLauncherPrepareRematch(void);
/* After a match: leave the room (keep the lobby-server connection) so the launcher opens on the Netplay room list. */
void SmwNetplayLauncherLeaveRoom(void);
/* Endpoint shown by recomp-ui when resuming a local/LAN room, or NULL for an
 * online lobby whose header should show the lobby-server URL. */
const char *SmwNetplayLauncherResumeEndpoint(void);
/* Surface a game-session failure when recomp-ui resumes the waiting room. */
void SmwNetplayLauncherSetRuntimeError(const char *error_code);
void SmwNetplayLauncherDisconnect(void);

#endif

void SmwNetplayLobbySetSavedName(const char *name);
int SmwNetplayLobbyNameForSlot(int slot, char *out, unsigned cap);
/* In-game chat transport (lobby relay or direct UDP side channel). */
int SmwNetplayLobbySlotForName(const char *name);
void SmwNetplayChatSetPeer(const char *hostport);
int SmwNetplayChatDebugState(void);   /* debug aid, see smw_netplay_lobby.c */
int SmwNetplayChatSend(const char *name, const char *text);
int SmwNetplayChatPoll(char *from, unsigned fcap, char *text, unsigned tcap, int *mine,
                       const char *local_name);
#endif /* SMW_NETPLAY_LOBBY_H */
