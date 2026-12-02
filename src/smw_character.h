/* smw_character.h - SMW_EXCOOP single-player palette (colors) selection; never changes the character or the player slot.
 * Settings live in <userdata>/character.ini (see smw_character.c). */
#pragma once
#include <stdint.h>
#include <stddef.h>
#ifdef __cplusplus
extern "C" {

#endif
void SmwCharacter_Load(void);                    /* (re)read character.ini */
/* Palette override, applied to the PPU's CGRAM copy around each scanline so it
 * works in every video mode (native 4:3 and the adaptive/widescreen renderer).
 * PatchLine returns 1 when it changed the slots (their previous values are in
 * `saved`); call UnpatchLine after the line is drawn so the game's own palette
 * is never altered. ObserveFrame (once per frame, before the lines) records the
 * character's ORIGINAL colors to palette_ref.ini so the launcher can show them. */
void SmwCharacter_ObserveFrame(const uint16_t *cgram256, const uint8_t *ram);
int  SmwCharacter_PatchLine(uint16_t *cgram256, const uint8_t *ram, uint16_t saved[15]);
void SmwCharacter_UnpatchLine(uint16_t *cgram256, const uint16_t saved[15]);
void SmwCharacter_SetNetContext(int active, int local_slot);
void SmwCharacter_LocalName(int player, char *out, size_t cap); /* Local 2 Controller tag name */
void SmwCharacter_GetOwnColors(int32_t out[15]);
void SmwCharacter_SetRemoteColors(int slot, const int32_t in[15]);
void SmwCharacter_TagColor(int player, unsigned char rgb[3]);
int  SmwSettings_RemadeMultiplayer(void);   /* excoop.ini: 1 = simultaneous co-op, 0 = standard SMW */
void SmwCharacter_ApplyPlayer(int player, uint16_t *palette256, const uint8_t *ram);
int  SmwCharacter_LuigiLook(int player);   /* look id: 0 Mario, 1 Luigi, 2 Toad */
const uint8_t *SmwCharacter_LookGfx(int look);   /* look 1 Luigi / 2 Toad sheet (23808 bytes) or NULL */
const uint8_t *SmwCharacter_LuigiGfx(void);   /* assets/Luigi.bin (23808 bytes) or NULL */
int  SmwCharacter_GetOwnLook(void);
int  SmwCharacter_GetOwnYoshi(void);
void SmwCharacter_SetRemoteYoshi(int slot, int v);
int  SmwCharacter_YoshiColorFor(int player);
void SmwCharacter_SetRemoteLook(int slot, int v);
#ifdef __cplusplus
}
#endif
