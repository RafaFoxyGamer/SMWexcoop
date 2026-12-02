#pragma once
/* In-game text chat (netplay). No SDL include: main.c includes this before the SDL compat layer. */
#ifdef __cplusplus
extern "C" {
#endif
/* Called once per frame: enables chat while a netplay match runs, polls the network. */
void SmwChat_Tick(int netplay_active, const char *peer_hostport, const char *local_name, int local_slot);
/* Keyboard event. Returns 1 when the chat consumed it (the game must not see it). */
int SmwChat_HandleKey(int keycode, int keymod, int pressed);
int SmwChat_IsOpen(void);
/* 1 after the player typed /quitgame. */
int SmwChat_QuitRequested(void);
/* Draw the chat (bottom-left) over the game picture rectangle. */
void SmwChat_Draw(void *renderer, int x, int y, int w, int h);
#ifdef __cplusplus
}
#endif
