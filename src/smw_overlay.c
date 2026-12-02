/* Tiny text overlay drawn by the host over the game picture (no ROM/game memory is touched). */
#include "smw_overlay.h"
#if defined(__has_include)
#  if __has_include(<SDL3/SDL.h>)
#    include <SDL3/SDL.h>
#  else
#    include <SDL.h>
#  endif
#else
#  include <SDL.h>
#endif
#include <string.h>
#include <stdlib.h>
#include "smw_userdata.h"
#include <ctype.h>

#define LINES 6
#if SDL_MAJOR_VERSION >= 3
typedef SDL_FRect OvRect;
#define OVR(x,y,w,h) ((OvRect){(float)(x),(float)(y),(float)(w),(float)(h)})
#else
typedef SDL_Rect OvRect;
#define OVR(x,y,w,h) ((OvRect){(x),(y),(w),(h)})
#endif
typedef struct { char text[96]; Uint32 until; } Line;
static Line g_lines[LINES];
static int g_started;

/* 5x7 font, one row per byte (bit4 = leftmost column). Chars: 0-9, A-Z, space . : ! ? - / ( ) > */
static const struct { char c; unsigned char r[8]; } F[] = {
{'0',{14,17,19,21,25,17,14}},{'1',{4,12,4,4,4,4,14}},{'2',{14,17,1,2,4,8,31}},{'3',{30,1,1,14,1,1,30}},
{'4',{2,6,10,18,31,2,2}},{'5',{31,16,30,1,1,17,14}},{'6',{6,8,16,30,17,17,14}},{'7',{31,1,2,4,8,8,8}},
{'8',{14,17,17,14,17,17,14}},{'9',{14,17,17,15,1,2,12}},
{'A',{14,17,17,31,17,17,17}},{'B',{30,17,17,30,17,17,30}},{'C',{14,17,16,16,16,17,14}},{'D',{30,17,17,17,17,17,30}},
{'E',{31,16,16,30,16,16,31}},{'F',{31,16,16,30,16,16,16}},{'G',{14,17,16,23,17,17,15}},{'H',{17,17,17,31,17,17,17}},
{'I',{14,4,4,4,4,4,14}},{'J',{7,2,2,2,2,18,12}},{'K',{17,18,20,24,20,18,17}},{'L',{16,16,16,16,16,16,31}},
{'M',{17,27,21,21,17,17,17}},{'N',{17,25,21,19,17,17,17}},{'O',{14,17,17,17,17,17,14}},{'P',{30,17,17,30,16,16,16}},
{'Q',{14,17,17,17,21,18,13}},{'R',{30,17,17,30,20,18,17}},{'S',{15,16,16,14,1,1,30}},{'T',{31,4,4,4,4,4,4}},
{'U',{17,17,17,17,17,17,14}},{'V',{17,17,17,17,17,10,4}},{'W',{17,17,17,21,21,27,17}},{'X',{17,17,10,4,10,17,17}},
{'Y',{17,17,10,4,4,4,4}},{'Z',{31,1,2,4,8,16,31}},
{'a',{0,0,14,1,15,17,15}},{'b',{16,16,30,17,17,17,30}},{'c',{0,0,14,16,16,17,14}},{'d',{1,1,15,17,17,17,15}},{'e',{0,0,14,17,31,16,14}},{'f',{6,9,8,28,8,8,8}},{'g',{0,0,15,17,17,15,1,14}},{'h',{16,16,30,17,17,17,17}},{'i',{4,0,12,4,4,4,14}},{'j',{2,0,6,2,2,2,2,12}},{'k',{16,16,18,20,24,20,18}},{'l',{12,4,4,4,4,4,14}},{'m',{0,0,26,21,21,21,21}},{'n',{0,0,30,17,17,17,17}},{'o',{0,0,14,17,17,17,14}},{'p',{0,0,30,17,17,17,30,16}},{'q',{0,0,15,17,17,17,15,1}},{'r',{0,0,22,25,16,16,16}},{'s',{0,0,15,16,14,1,30}},{'t',{8,8,30,8,8,9,6}},{'u',{0,0,17,17,17,19,13}},{'v',{0,0,17,17,17,10,4}},{'w',{0,0,17,17,21,21,10}},{'x',{0,0,17,10,4,10,17}},{'y',{0,0,17,17,17,15,1,14}},{'z',{0,0,31,2,4,8,31}},
{'.',{0,0,0,0,0,12,12}},{':',{0,12,12,0,12,12,0}},{'!',{4,4,4,4,4,0,4}},{'?',{14,17,1,2,4,0,4}},
{'-',{0,0,0,31,0,0,0}},{',',{0,0,0,0,12,4,8}},{'\'',{4,4,8,0,0,0,0}},{'+',{0,4,4,31,4,4,0}},{'=',{0,0,31,0,31,0,0}},{'_',{0,0,0,0,0,0,31}},{'"',{10,10,0,0,0,0,0}},{'*',{0,21,14,31,14,21,0}},{'#',{10,31,10,10,31,10,0}},{'@',{14,17,23,21,23,16,14}},{'%',{25,25,2,4,8,19,19}},{';',{0,12,12,0,12,4,8}},{'[',{14,8,8,8,8,8,14}},{']',{14,2,2,2,2,2,14}},{'<',{2,4,8,16,8,4,2}},{'/',{1,1,2,4,8,16,16}},{'(',{2,4,8,8,8,4,2}},{')',{8,4,2,2,2,4,8}},{'>',{16,8,4,2,4,8,16}},
};

void SmwOverlay_Push(const char *text, unsigned ms) {
  if (!text) return;
  Uint32 now = (Uint32)SDL_GetTicks();
  int slot = 0;
  for (int i = 0; i < LINES; i++)
    if ((Sint32)(g_lines[i].until - now) <= 0) { slot = i; goto found; }
  memmove(&g_lines[0], &g_lines[1], sizeof(Line) * (LINES - 1));
  slot = LINES - 1;
found:
  strncpy(g_lines[slot].text, text, sizeof(g_lines[slot].text) - 1);
  g_lines[slot].text[sizeof(g_lines[slot].text) - 1] = 0;
  g_lines[slot].until = now + ms;
}

static void DrawChar(SDL_Renderer *r, char c, int x, int y, int s) {
  for (size_t k = 0; k < sizeof(F) / sizeof(F[0]); k++) {
    if (F[k].c != c) continue;
    for (int row = 0; row < 8; row++)
      for (int col = 0; col < 5; col++)
        if (F[k].r[row] & (16 >> col)) {
          OvRect p = OVR(x + col * s, y + row * s, s, s);
          SDL_RenderFillRect(r, &p);
        }
    return;
  }
}

void SmwOverlay_Draw(void *renderer, int dx, int dy, int dw, int dh) {
  SDL_Renderer *r = (SDL_Renderer *)renderer;
  if (!r || dw <= 0 || dh <= 0) return;
  (void)g_started;
  Uint32 now = (Uint32)SDL_GetTicks();
  int s = dh / 200; if (s < 2) s = 2;
  int y = dy + s * 4, x0 = dx + s * 4;
  SDL_BlendMode old = SDL_BLENDMODE_NONE; SDL_GetRenderDrawBlendMode(r, &old);
  Uint8 oR = 0, oG = 0, oB = 0, oA = 255; SDL_GetRenderDrawColor(r, &oR, &oG, &oB, &oA);
  SDL_SetRenderDrawBlendMode(r, SDL_BLENDMODE_BLEND);
  for (int i = 0; i < LINES; i++) {
    if ((Sint32)(g_lines[i].until - now) <= 0 || !g_lines[i].text[0]) continue;
    int n = (int)strlen(g_lines[i].text), w = n * 6 * s;
    OvRect bg = OVR(x0 - s * 2, y - s * 2, w + s * 3, 7 * s + s * 4);
    SDL_SetRenderDrawColor(r, 0, 0, 0, 170);
    SDL_RenderFillRect(r, &bg);
    SDL_SetRenderDrawColor(r, 255, 255, 255, 255);
    for (int k = 0; k < n; k++) DrawChar(r, g_lines[i].text[k], x0 + k * 6 * s, y, s);
    y += 7 * s + s * 5;
  }
  SDL_SetRenderDrawColor(r, oR, oG, oB, oA);
  SDL_SetRenderDrawBlendMode(r, old);
}

void SmwOverlay_Label(void *renderer, int cx, int y, const char *text, int scale,
                      unsigned char cr, unsigned char cg, unsigned char cb) {
  SDL_Renderer *r = (SDL_Renderer *)renderer;
  if (!r || !text || !text[0]) return;
  int s = scale < 1 ? 1 : scale;
  int n = (int)strlen(text), w = n * 6 * s, x0 = cx - w / 2;
  SDL_BlendMode old = SDL_BLENDMODE_NONE; SDL_GetRenderDrawBlendMode(r, &old);
  Uint8 oR = 0, oG = 0, oB = 0, oA = 255; SDL_GetRenderDrawColor(r, &oR, &oG, &oB, &oA);
  SDL_SetRenderDrawBlendMode(r, SDL_BLENDMODE_BLEND);
  OvRect bg = OVR(x0 - s, y - s, w + s, 7 * s + 2 * s);
  static int s_bg = -1;   /* SMW_config.ini [coop] NameTagBackground (default 1) */
  if (s_bg < 0) { char v[8]; s_bg = 1; if (SmwUserData_CfgGet("coop", "NameTagBackground", v, sizeof v)) s_bg = atoi(v) != 0; }
  if (s_bg) {
    SDL_SetRenderDrawColor(r, 0, 0, 0, 150);
    SDL_RenderFillRect(r, &bg);
  }
  SDL_SetRenderDrawColor(r, cr, cg, cb, 255);
  for (int k = 0; k < n; k++) DrawChar(r, text[k], x0 + k * 6 * s, y, s);
  SDL_SetRenderDrawColor(r, oR, oG, oB, oA);
  SDL_SetRenderDrawBlendMode(r, old);
}

unsigned SmwOverlay_Now(void) { return (unsigned)SDL_GetTicks(); }

void SmwOverlay_Rect(void *renderer, int x, int y, int w, int h,
                     unsigned char cr, unsigned char cg, unsigned char cb, unsigned char ca) {
  SDL_Renderer *r = (SDL_Renderer *)renderer;
  if (!r || w <= 0 || h <= 0) return;
  SDL_BlendMode old = SDL_BLENDMODE_NONE; SDL_GetRenderDrawBlendMode(r, &old);
  Uint8 oR = 0, oG = 0, oB = 0, oA = 255; SDL_GetRenderDrawColor(r, &oR, &oG, &oB, &oA);
  SDL_SetRenderDrawBlendMode(r, SDL_BLENDMODE_BLEND);
  SDL_SetRenderDrawColor(r, cr, cg, cb, ca);
  OvRect b = OVR(x, y, w, h);
  SDL_RenderFillRect(r, &b);
  SDL_SetRenderDrawColor(r, oR, oG, oB, oA);
  SDL_SetRenderDrawBlendMode(r, old);
}

void SmwOverlay_Text(void *renderer, int x, int y, const char *text, int scale,
                     unsigned char cr, unsigned char cg, unsigned char cb, unsigned char ca) {
  SDL_Renderer *r = (SDL_Renderer *)renderer;
  if (!r || !text) return;
  SDL_BlendMode old = SDL_BLENDMODE_NONE; SDL_GetRenderDrawBlendMode(r, &old);
  Uint8 oR = 0, oG = 0, oB = 0, oA = 255; SDL_GetRenderDrawColor(r, &oR, &oG, &oB, &oA);
  SDL_SetRenderDrawBlendMode(r, SDL_BLENDMODE_BLEND);
  SDL_SetRenderDrawColor(r, cr, cg, cb, ca);
  for (int k = 0; text[k]; k++) DrawChar(r, text[k], x + k * 6 * scale, y, scale);
  SDL_SetRenderDrawColor(r, oR, oG, oB, oA);
  SDL_SetRenderDrawBlendMode(r, old);
}
