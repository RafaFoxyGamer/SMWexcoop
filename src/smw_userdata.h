/*
 * smw_userdata.h - SMW_EXCOOP player-data location.
 *
 * Everything the player can change (SRAM, save states, config.ini,
 * keybinds.ini, rom.cfg, mod state) lives in
 *     %APPDATA%\SMW EXCOOP USERDATA\
 * Static resources (assets/, DLLs, the preloaded mod catalog) stay beside the
 * executable. No administrator rights are needed: Roaming AppData is always
 * writable by the current user.
 *
 * All returned paths use '/' separators, have no trailing separator and are
 * absolute, so they are valid for fopen(), RtlSetSaveRoot() and keybinds_init()
 * regardless of the current working directory.
 */
#pragma once

#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Release (no console) and debug builds keep separate data, so testing never touches a player's saves/config. */
#ifdef SMW_NO_CONSOLE
#define SMW_USERDATA_DIRNAME "SMW EXCOOP USERDATA"
#else
#define SMW_USERDATA_DIRNAME "SMW EXCOOP USERDATA (DEBUG)"
#endif

/* Longest save root the engine can hold (char s_save_root[96] in
 * common_rtl.c, including the terminator). */
#define SMW_SAVE_ROOT_MAX 95

/* Resolve and create the user-data tree (saves/, mods/). Returns 1 when
 * %APPDATA% (Roaming) is in use, 0 when a fallback location had to be used
 * (see SmwUserData_Notice), -1 when no writable location exists at all.
 * Safe to call more than once. */
int SmwUserData_Init(void);

const char *SmwUserData_Dir(void);       /* ".../SMW EXCOOP USERDATA" */
const char *SmwUserData_SavesDir(void);  /* ".../SMW EXCOOP USERDATA/saves" */
const char *SmwUserData_ModsDir(void);   /* ".../SMW EXCOOP USERDATA/mods" */

/* "<userdata>/<leaf>". Returns 1 on success. */
int SmwUserData_Path(const char *leaf, char *out, size_t cap);

/* Non-NULL (a Portuguese sentence) when a fallback location is in use. */
const char *SmwUserData_Notice(void);

/* SMW_config.ini ([section] key = value). Get returns 1 when the key exists. */
int SmwUserData_CfgGet(const char *section, const char *key, char *out, size_t cap);
int SmwUserData_CfgSet(const char *section, const char *key, const char *value);

/* This player's unique netplay id (SMW_config.ini [netplay] Netplay_ID, 16 hex digits).
 * Generated on first use and kept. Returns 1 on success; out needs >= 20 bytes. */
int SmwUserData_NetplayId(char *out, size_t cap);

/* One-time copy of data from older layouts that kept everything beside the
 * executable (saves/, config.ini, keybinds.ini, rom.cfg, mods state).
 * Copy-if-absent only: existing destination files are never overwritten and
 * the originals are never deleted or moved. exe_dir needs a trailing
 * separator. */
void SmwUserData_MigrateLegacy(const char *exe_dir);

/* Mirror the preloaded mod catalog (<exe>/mods/preloaded/packages) into
 * <userdata>/mods/packages so the mod runtime's single root holds both the
 * packages and the player's state.toml. Packages that offer multiplayer are
 * skipped (this port is single-player only). */
void SmwUserData_SyncPreloadedMods(const char *exe_dir);

/* rom.cfg: one line, the absolute path of the player's own ROM. The ROM is
 * never copied anywhere. */
int SmwUserData_ReadRomCfg(char *out, size_t cap);
int SmwUserData_WriteRomCfg(const char *rom_path);

#ifdef __cplusplus
}
#endif
