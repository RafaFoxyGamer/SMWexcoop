#pragma once
/* No SDL include here on purpose: main.c includes this before the SDL compat layer. */
#ifdef __cplusplus
extern "C" {
#endif
/* Queue a short text line shown on top of the game picture for `ms` milliseconds. */
void SmwOverlay_Push(const char *text, unsigned ms);
/* Draw the queued lines. `renderer` is the SDL_Renderer*; x,y,w,h is the game picture rectangle. */
void SmwOverlay_Draw(void *renderer, int x, int y, int w, int h);
/* One short label centered at pixel (cx,y) with its own colour (name tags). */
void SmwOverlay_Label(void *renderer, int cx, int y, const char *text, int scale,
                      unsigned char r, unsigned char g, unsigned char b);
unsigned SmwOverlay_Now(void); /* milliseconds */
void SmwOverlay_Rect(void *renderer, int x, int y, int w, int h,
                     unsigned char r, unsigned char g, unsigned char b, unsigned char a);
void SmwOverlay_Text(void *renderer, int x, int y, const char *text, int scale,
                     unsigned char r, unsigned char g, unsigned char b, unsigned char a);
#ifdef __cplusplus
}
#endif
