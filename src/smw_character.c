/* smw_character.c - character (Mario/Luigi) and free palette colors, 1 player.
 *
 * character.ini (in %APPDATA%\SMW EXCOOP USERDATA\):
 *   Character = Mario | Luigi
 *   MarioColor6 .. MarioColor15 = RRGGBB (hex) or None   (color 1..15 of CGRAM $80-$8F; 1-5 gloves/shoes/outline, 6-15 body)
 *   LuigiColor6 .. LuigiColor15 = RRGGBB or None
 *   CalibrationMode = 0 | 1   (paints the slots in distinct colors to identify parts)
 * "None"/missing keeps the game's own color. No ROM data is stored here. */
#include "smw_character.h"
#include "smw_userdata.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>

/* Custom palettes are switched off for now (only 2 players, no confusion possible).
 * Set to 1 to bring the launcher-driven palette system back. */
#ifndef SMW_PALETTE_CUSTOM
#define SMW_PALETTE_CUSTOM 1
#endif

#define SLOT_FIRST 1
#define SLOT_COUNT 15

static int g_calib;
static int32_t g_col[2][SLOT_COUNT];     /* -1 = none, else 0xRRGGBB (exact) */
static int32_t g_fire[2][SLOT_COUNT];    /* Fire Flower palette (FireColorN / Player2FireColorN), -1 = game color */
static int32_t g_remote[8][SLOT_COUNT];  /* colors received from the other netplay players */
static int g_net_active, g_net_local;
/* Yoshi colour: mine (launcher, palette_extra.ini YoshiColor = 4|6|8|10) and the other players' (netplay sync). */
static int g_yoshi_own = 0, g_yoshi_remote[8];
int SmwCharacter_GetOwnYoshi(void) { return g_yoshi_own; }
void SmwCharacter_SetRemoteYoshi(int slot, int v) { g_yoshi_remote[slot & 7] = (v == 4 || v == 6 || v == 8 || v == 10) ? v : 0; }
/* 0 = no preference known for this player (the caller uses its default colour). */
int SmwCharacter_YoshiColorFor(int player) {
  if (g_net_active) return player == g_net_local ? g_yoshi_own : g_yoshi_remote[player & 7];
  return player == 0 ? g_yoshi_own : 0;
}
static int g_remote_init;
static void RemoteInit(void) { if (g_remote_init) return; g_remote_init = 1; for (int a = 0; a < 8; a++) for (int i = 0; i < SLOT_COUNT; i++) g_remote[a][i] = -1; }

/* Netplay: your own colors are the "Player 1 / netplay" set, whichever seat you sit in; the other
 * player keeps the game's colors (until palette sync exists). Local 2 Controller: P1 and P2 sets. */
/* Palette sync: own colors out, the other players' colors in. */
void SmwCharacter_GetOwnColors(int32_t out[15]) { for (int i = 0; i < SLOT_COUNT; i++) out[i] = g_col[0][i]; }
void SmwCharacter_SetRemoteColors(int slot, const int32_t in[15]) {
  RemoteInit();
  for (int i = 0; i < SLOT_COUNT; i++) g_remote[slot & 7][i] = in[i];
}
void SmwCharacter_SetNetContext(int active, int local_slot) { g_net_active = active; g_net_local = local_slot; }
static const int32_t *ColorsFor(int player) {
  if (g_net_active) { RemoteInit(); return player == g_net_local ? g_col[0] : g_remote[player & 7]; }
  return g_col[player & 1];
}
/* Name-tag / chat colour of a player: the body colour of its palette when customised, else red/green/... */
void SmwCharacter_TagColor(int player, unsigned char rgb[3]) {
  static const unsigned char def[8][3] = {{235,70,70},{70,205,90},{80,150,255},{255,215,70},{200,90,230},{60,210,210},{255,150,60},{230,230,230}};
  int p = player < 0 ? 0 : player > 7 ? 7 : player;
  rgb[0] = def[p][0]; rgb[1] = def[p][1]; rgb[2] = def[p][2];
  const int32_t *c = ColorsFor(player);
  /* The most colourful body slot (6..15) is the clothing colour. */
  int best = -1; unsigned bestScore = 0;
  for (int i = 6 - SLOT_FIRST; i < SLOT_COUNT; i++) {
    if (c[i] < 0) continue;
    unsigned r = ((unsigned)c[i] >> 16) & 255, g = ((unsigned)c[i] >> 8) & 255, b = (unsigned)c[i] & 255;
    unsigned mx = r > g ? (r > b ? r : b) : (g > b ? g : b), mn = r < g ? (r < b ? r : b) : (g < b ? g : b);
    unsigned score = (mx - mn) * 2 + mx / 4;
    if (best < 0 || score > bestScore) { best = i; bestScore = score; }
  }
  if (best >= 0) {
    unsigned r = ((unsigned)c[best] >> 16) & 255, g = ((unsigned)c[best] >> 8) & 255, b = (unsigned)c[best] & 255;
    unsigned mx = r > g ? (r > b ? r : b) : (g > b ? g : b);
    if (mx < 170 && mx > 0) { r = r * 170 / mx; g = g * 170 / mx; b = b * 170 / mx; } /* keep it readable */
    rgb[0] = (unsigned char)r; rgb[1] = (unsigned char)g; rgb[2] = (unsigned char)b;
  }
}

static uint16_t Rgb24ToSnes(unsigned rgb) {
  unsigned r = (rgb >> 16) & 255, g = (rgb >> 8) & 255, b = rgb & 255;
  return (uint16_t)(((b >> 3) << 10) | ((g >> 3) << 5) | (r >> 3));
}

/* The game's own Mario colors, captured from CGRAM while Mario is on screen. Colors a palette leaves
 * "None" are taken from here for BOTH players (so Player 2 does not inherit Luigi's green by accident). */
static uint16_t g_base[SLOT_COUNT];
static int g_base_ok;
static void CaptureBase(const uint16_t *cgram, const uint8_t *ram) {
  if (!cgram || !ram || (ram[0xdb3] & 1) || ram[0x19] == 3 || ram[0x1490] != 0) return;
  for (int i = 0; i < SLOT_COUNT; i++) g_base[i] = cgram[0x80 + SLOT_FIRST + i];
  g_base_ok = 1;
}
static int HasCustom(const int32_t *c) { for (int i = 0; i < SLOT_COUNT; i++) if (c[i] >= 0) return 1; return 0; }
/* Writes one player's palette into cgram80 (pointer to CGRAM entry 0x80+SLOT_FIRST). */
static void WriteColors(uint16_t *dst, const int32_t *c) {
  int custom = HasCustom(c);
  for (int i = 0; i < SLOT_COUNT; i++) {
    if (c[i] >= 0) dst[i] = Rgb24ToSnes((unsigned)c[i]);
    else if (custom && g_base_ok) dst[i] = g_base[i];
  }
}

static int PathIni(char *out, size_t cap) { return SmwUserData_Path("character.ini", out, cap); }

static void ParseLine(char *line) {
  char *eq = strchr(line, '=');
  if (!eq) return;
  *eq = 0;
  char *k = line, *v = eq + 1;
  while (isspace((unsigned char)*k)) k++;
  char *e = k + strlen(k);
  while (e > k && isspace((unsigned char)e[-1])) *--e = 0;
  while (isspace((unsigned char)*v)) v++;
  e = v + strlen(v);
  while (e > v && isspace((unsigned char)e[-1])) *--e = 0;
  if (!_stricmp(k, "Character")) return;   /* legacy key, ignored: only the palette is selectable */
  if (!_stricmp(k, "CalibrationMode")) { g_calib = atoi(v) != 0; return; }
  if (!_stricmp(k, "YoshiColor")) { int yv = atoi(v); g_yoshi_own = (yv == 4 || yv == 6 || yv == 8 || yv == 10) ? yv : 0; return; }
  for (int c = 0; c < 2; c++) {
    const char *fp = c ? "Player2FireColor" : "FireColor";
    size_t fn = strlen(fp);
    if (!_strnicmp(k, fp, fn)) {
      int fi = atoi(k + fn) - SLOT_FIRST;
      if (fi < 0 || fi >= SLOT_COUNT) return;
      if (*v == '#') v++;
      char *fe; unsigned long fx = strtoul(v, &fe, 16);
      g_fire[c][fi] = (*fe || strlen(v) != 6) ? -1 : (int32_t)(fx & 0xFFFFFFu);
      return;
    }
  }
  for (int c = 0; c < 2; c++) {
    const char *pre = c ? "Player2Color" : "MarioColor";
    size_t n = strlen(pre);
    if (_strnicmp(k, pre, n)) continue;
    int idx = atoi(k + n) - SLOT_FIRST;
    if (idx < 0 || idx >= SLOT_COUNT) return;
    if (!_stricmp(v, "None") || !*v) { g_col[c][idx] = -1; return; }
    if (*v == '#') v++;
    char *end; unsigned long x = strtoul(v, &end, 16);
    g_col[c][idx] = (*end || strlen(v) != 6) ? -1 : (int32_t)(x & 0xFFFFFFu);
    return;
  }
}

static void Save(void) {
  char p[512];
  if (!PathIni(p, sizeof(p))) return;
  FILE *f = fopen(p, "wb");
  if (!f) return;
  fprintf(f, "; SMW EXCOOP - personagem e cores (1 jogador)\r\n; Cores em RRGGBB (hex) ou None.\r\n");
  fprintf(f, "Character = Mario\r\nCalibrationMode = %d\r\n", g_calib);
  for (int c = 0; c < 2; c++)
    for (int i = 0; i < SLOT_COUNT; i++) {
      if (g_col[c][i] < 0) fprintf(f, "%sColor%d = None\r\n", c ? "Player2" : "Mario", SLOT_FIRST + i);
      else fprintf(f, "%sColor%d = %06X\r\n", c ? "Player2" : "Mario", SLOT_FIRST + i, (unsigned)g_col[c][i]);
    }
  for (int c = 0; c < 2; c++)
    for (int i = 0; i < SLOT_COUNT; i++) {
      if (g_fire[c][i] < 0) fprintf(f, "%sFireColor%d = None\r\n", c ? "Player2" : "", SLOT_FIRST + i);
      else fprintf(f, "%sFireColor%d = %06X\r\n", c ? "Player2" : "", SLOT_FIRST + i, (unsigned)g_fire[c][i]);
    }
  fclose(f);
}

static void WriteFire(uint16_t *dst, const int32_t *c) {
  for (int i = 0; i < SLOT_COUNT; i++) if (c[i] >= 0 && i != 5 && i != 13 && i != 6 && i != 14) dst[i] = Rgb24ToSnes((unsigned)c[i]);   /* no skin/extras in fire */
}
static int HasFire(int player) { for (int i = 0; i < SLOT_COUNT; i++) if (g_fire[player & 1][i] >= 0) return 1; return 0; }

static char g_pname[2][32];
/* player.ini (written by the launcher): PlayerName = Player 1 / netplay, Player2Name = Player 2 (local). */
static void LoadNames(void) {
  g_pname[0][0] = g_pname[1][0] = 0;
  char p[512];
  if (!SmwUserData_Path("player.ini", p, sizeof(p))) return;
  FILE *f = fopen(p, "rb");
  if (!f) return;
  char line[256];
  while (fgets(line, sizeof(line), f)) {
    int which = !_strnicmp(line, "Player2Name", 11) ? 1 : !_strnicmp(line, "PlayerName", 10) ? 0 : -1;
    char *eq = strchr(line, '=');
    if (which < 0 || !eq) continue;
    char *v = eq + 1;
    while (*v == ' ' || *v == '\t') v++;
    char *e = v + strlen(v);
    while (e > v && (e[-1] == ' ' || e[-1] == '\t' || e[-1] == '\r' || e[-1] == '\n')) *--e = 0;
    snprintf(g_pname[which], sizeof(g_pname[which]), "%s", v);
  }
  fclose(f);
}
void SmwCharacter_LocalName(int player, char *out, size_t cap) {
  int i = player == 1 ? 1 : 0;
  if (g_pname[i][0]) snprintf(out, cap, "%s", g_pname[i]);
  else snprintf(out, cap, "P%d", player + 1);
}

/* palette_extra.ini (written by the launcher): FireColorN / Player2FireColorN. */
static void LoadExtra(void) {
  char p[512];
  if (!SmwUserData_Path("palette_extra.ini", p, sizeof(p))) return;
  FILE *f = fopen(p, "rb");
  if (!f) return;
  char line[256];
  while (fgets(line, sizeof(line), f)) { if (line[0] != ';') ParseLine(line); }
  fclose(f);
}

void SmwCharacter_Load(void) {
  LoadNames();
  g_calib = 0;
  for (int c = 0; c < 2; c++) for (int i = 0; i < SLOT_COUNT; i++) { g_col[c][i] = -1; g_fire[c][i] = -1; }
  if (!SMW_PALETTE_CUSTOM) return;   /* game colors only; character.ini is not read or written */
  char p[512];
  if (!PathIni(p, sizeof(p))) return;
  FILE *f = fopen(p, "rb");
  if (!f) { Save(); LoadExtra(); return; }   /* first run: write a template */
  char line[256];
  while (fgets(line, sizeof(line), f)) { if (line[0] != ';') ParseLine(line); }
  fclose(f);
  LoadExtra();
}

static int NeedPatch(const uint8_t *ram) {
  if (g_calib) return 1;
  if (ram[0x1490] != 0) return 0;   /* Star keeps the game's colors */
  if (ram[0x19] == 3) return HasFire(ram[0xdb3] & 1);
  const int32_t *c = ColorsFor(ram[0xdb3] & 1);
  for (int i = 0; i < SLOT_COUNT; i++) if (c[i] >= 0) return 1;
  return 0;
}

int SmwCharacter_PatchLine(uint16_t *cgram, const uint8_t *ram, uint16_t saved[SLOT_COUNT]) {
  CaptureBase(cgram, ram);
  if (!cgram || !ram || !NeedPatch(ram)) return 0;
  for (int i = 0; i < SLOT_COUNT; i++) saved[i] = cgram[0x80 + SLOT_FIRST + i];
  if (g_calib) {
    static const uint16_t t[SLOT_COUNT] = {0x7FFF, 0x001F, 0x03E0, 0x7C00, 0x03FF, 0x7C1F, 0x7FE0, 0x4210, 0x2D6B, 0x0010, 0x5294, 0x1CE7, 0x7E10, 0x0210, 0x3E0F};
    for (int i = 0; i < SLOT_COUNT; i++) cgram[0x80 + SLOT_FIRST + i] = t[i];
    return 1;
  }
  if (ram[0x19] == 3) { WriteFire(&cgram[0x80 + SLOT_FIRST], g_fire[ram[0xdb3] & 1]); return 1; }
  const int32_t *c = ColorsFor(ram[0xdb3] & 1);
  WriteColors(&cgram[0x80 + SLOT_FIRST], c);
  return 1;
}

/* Native co-op draws each extra player into private pictures with their own copy of the
 * palette: override that copy. player 0 = Player 1 colors, 1 = Player 2 colors. */
void SmwCharacter_ApplyPlayer(int player, uint16_t *palette256, const uint8_t *ram) {
  if (!palette256 || !ram || player < 0 || player > 1) return;
  if (ram[0x1490] != 0) return;   /* Star keeps the game's colors */
  if (ram[0x19] == 3) { WriteFire(&palette256[0x80 + SLOT_FIRST], g_fire[player & 1]); return; }
  const int32_t *c = ColorsFor(player);
  WriteColors(&palette256[0x80 + SLOT_FIRST], c);
}

void SmwCharacter_UnpatchLine(uint16_t *cgram, const uint16_t saved[SLOT_COUNT]) {
  for (int i = 0; i < SLOT_COUNT; i++) cgram[0x80 + SLOT_FIRST + i] = saved[i];
}

/* ---- original-color reference (palette_ref.ini), read by the launcher ---- */
static int32_t g_ref[2][SLOT_COUNT];
static int32_t g_fireref[SLOT_COUNT];   /* Fire Flower original colors (FireRefN) */
static int g_ref_loaded;

static unsigned SnesToRgb24(uint16_t v) {
  unsigned r = (v & 31) * 255 / 31, g = ((v >> 5) & 31) * 255 / 31, b = ((v >> 10) & 31) * 255 / 31;
  return (r << 16) | (g << 8) | b;
}

static void RefLoad(void) {
  for (int c = 0; c < 2; c++) for (int i = 0; i < SLOT_COUNT; i++) g_ref[c][i] = -1;
  for (int i = 0; i < SLOT_COUNT; i++) g_fireref[i] = -1;
  g_ref_loaded = 1;
  char p[512];
  if (!SmwUserData_Path("palette_ref.ini", p, sizeof(p))) return;
  FILE *f = fopen(p, "rb");
  if (!f) return;
  char line[128];
  while (fgets(line, sizeof(line), f)) {
    if (!_strnicmp(line, "FireRef", 7)) {
      int fi = atoi(line + 7) - SLOT_FIRST;
      char *feq = strchr(line, '=');
      if (feq && fi >= 0 && fi < SLOT_COUNT) { char *fe; unsigned long fx = strtoul(feq + 1, &fe, 16); if (fe != feq + 1) g_fireref[fi] = (int32_t)(fx & 0xFFFFFFu); }
      continue;
    }
    for (int c = 0; c < 2; c++) {
      const char *pre = c ? "LuigiRef" : "MarioRef";
      size_t n = strlen(pre);
      if (_strnicmp(line, pre, n)) continue;
      int idx = atoi(line + n) - SLOT_FIRST;
      char *eq = strchr(line, '=');
      if (!eq || idx < 0 || idx >= SLOT_COUNT) break;
      char *end; unsigned long x = strtoul(eq + 1, &end, 16);
      if (end != eq + 1) g_ref[c][idx] = (int32_t)(x & 0xFFFFFFu);
      break;
    }
  }
  fclose(f);
}

static void RefSave(void) {
  char p[512];
  if (!SmwUserData_Path("palette_ref.ini", p, sizeof(p))) return;
  FILE *f = fopen(p, "wb");
  if (!f) return;
  fprintf(f, "; Cores originais observadas no jogo (geradas automaticamente, nao edite).\r\n");
  for (int c = 0; c < 2; c++)
    for (int i = 0; i < SLOT_COUNT; i++) {
      if (g_ref[c][i] < 0) fprintf(f, "%sRef%d = None\r\n", c ? "Luigi" : "Mario", SLOT_FIRST + i);
      else fprintf(f, "%sRef%d = %06X\r\n", c ? "Luigi" : "Mario", SLOT_FIRST + i, (unsigned)g_ref[c][i]);
    }
  for (int i = 0; i < SLOT_COUNT; i++) {
    if (g_fireref[i] < 0) fprintf(f, "FireRef%d = None\r\n", SLOT_FIRST + i);
    else fprintf(f, "FireRef%d = %06X\r\n", SLOT_FIRST + i, (unsigned)g_fireref[i]);
  }
  fclose(f);
}

void SmwCharacter_ObserveFrame(const uint16_t *cgram, const uint8_t *ram) {
  static unsigned tick;
  if (!SMW_PALETTE_CUSTOM) return;
  if (!cgram || !ram) return;
  /* Only in a normal level with the plain palette (not Fire, not Star) and
   * only with the calibration colors off. */
  if (g_calib || ram[0x100] != 0x14 || ram[0x1490] != 0) return;
  if (++tick % 30) return;
  if (!g_ref_loaded) RefLoad();
  int c = 0, changed = 0;
  if (ram[0x19] == 3) {   /* Fire Flower: only the game's own colors (no custom fire palette active) */
    if (HasFire(ram[0xdb3] & 1)) return;
    for (int i = 0; i < SLOT_COUNT; i++) {
      int32_t v = (int32_t)SnesToRgb24(cgram[0x80 + SLOT_FIRST + i]);
      if (g_fireref[i] != v) { g_fireref[i] = v; changed = 1; }
    }
    if (changed) RefSave();
    return;
  }
  for (int i = 0; i < SLOT_COUNT; i++) {
    int32_t v = (int32_t)SnesToRgb24(cgram[0x80 + SLOT_FIRST + i]);
    if (g_ref[c][i] != v) { g_ref[c][i] = v; changed = 1; }
  }
  if (changed) RefSave();
}

/* ---- excoop.ini: "Remade Multiplayer" (simultaneous co-op), default ON ----------- */
int SmwSettings_RemadeMultiplayer(void) {
  char p[512];
  int on = 1;
  if (!SmwUserData_Path("excoop.ini", p, sizeof(p))) return on;
  FILE *f = fopen(p, "rb");
  if (!f) return on;
  char line[128];
  while (fgets(line, sizeof(line), f)) {
    if (_strnicmp(line, "RemadeMultiplayer", 17)) continue;
    char *eq = strchr(line, '=');
    if (eq) on = atoi(eq + 1) != 0;
  }
  fclose(f);
  return on;
}

/* ---- character look: Mario (original) or Luigi (provisional: a little taller and thinner) ----------
 * look.ini (written by the launcher):  Player1Look = 0|1,  Player2Look = 0|1   (1 = Luigi). Visual only. */
static int g_look_loaded, g_look[2], g_remote_look[8];
static int LookClamp(int v) { return v < 0 || v > 2 ? 0 : v; }   /* v148 beta: Mario, Luigi, Toad only */   /* 0 Mario, 1 Luigi, 2 Toad, 3 Wario, 4 Waluigi, 5 Yoshi */
static void LookLoad(void) {
  g_look_loaded = 1; g_look[0] = g_look[1] = 0;
  char p[512];
  if (!SmwUserData_Path("look.ini", p, sizeof(p))) return;
  FILE *f = fopen(p, "rb");
  if (!f) return;
  char line[128];
  while (fgets(line, sizeof(line), f)) {
    char *eq = strchr(line, '=');
    if (!eq) continue;
    if (!_strnicmp(line, "Player1Look", 11)) g_look[0] = LookClamp(atoi(eq + 1));
    else if (!_strnicmp(line, "Player2Look", 11)) g_look[1] = LookClamp(atoi(eq + 1));
  }
  fclose(f);
}
/* 1 when the player with this id is drawn with the Luigi look. Netplay: only the local player's own choice. */
int SmwCharacter_LuigiLook(int player) {
  if (!g_look_loaded) LookLoad();
  if (g_net_active) { if (player == g_net_local) return g_look[0]; }
  else return (player == 0 || player == 1) ? g_look[player] : 0;
  return g_net_active ? g_remote_look[player & 7] : 0;   /* the other players' look arrives with their colors */
}
int SmwCharacter_GetOwnLook(void) { if (!g_look_loaded) LookLoad(); return g_look[0]; }
void SmwCharacter_SetRemoteLook(int slot, int v) { g_remote_look[slot & 7] = LookClamp(v); }

/* ---- Luigi sprite sheet: assets/Luigi.bin (next to the game) or <userdata>/Luigi.bin -------------------
 * Same layout as the game's decompressed player graphics (GFX32, 744 4bpp tiles = 23808 bytes). */
#define LUIGI_GFX_SIZE 23808
/* look 1 = assets/Luigi.bin, look 2 = assets/Toad.bin (or the same name in the userdata folder). */
const uint8_t *SmwCharacter_LookGfx(int look) {
  static uint8_t buf[6][LUIGI_GFX_SIZE];
  static int tried[6], ok[6];
  if (look < 1 || look > 2) return NULL;   /* v150: Mario, Luigi, Toad only */
  if (tried[look]) return ok[look] ? buf[look] : NULL;
  tried[look] = 1;
  static const char *const names[3] = {"", "Luigi.bin", "Toad.bin"};
  const char *name = names[look];
  char rel[64], p[600];
  snprintf(rel, sizeof(rel), "assets/%s", name);
  for (int i = 0; i < 2 && !ok[look]; i++) {
    const char *path = rel;
    if (i == 1) { if (!SmwUserData_Path(name, p, sizeof(p))) break; path = p; }
    FILE *f = fopen(path, "rb");
    if (!f) continue;
    ok[look] = fread(buf[look], 1, LUIGI_GFX_SIZE, f) == LUIGI_GFX_SIZE && fgetc(f) == EOF;
    fclose(f);
  }
  return ok[look] ? buf[look] : NULL;
}
const uint8_t *SmwCharacter_LuigiGfx(void) { return SmwCharacter_LookGfx(1); }
