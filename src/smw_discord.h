#pragma once
/* Discord Rich Presence over the local Discord IPC pipe (Windows only, no SDK). No SDL include. */
#ifdef __cplusplus
extern "C" {
#endif
/* mode: 1 = local co-op, 2 = online/LAN match. Call once per frame while the game runs. */
void SmwDiscord_Tick(int mode, int players);
void SmwDiscord_Lobby(int seated, int max_slots);   /* launcher: waiting room is on screen */
void SmwDiscord_LauncherFrame(void);                /* launcher: once per frame */
#ifdef __cplusplus
}
#endif
