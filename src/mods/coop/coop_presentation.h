#ifndef SMW_COOP_PRESENTATION_H
#define SMW_COOP_PRESENTATION_H
#include "coop_machine.h"
void SmwCoopCaptureVisual(CoopVisual *visual);
void SmwCoopCaptureMount(CoopMountVisual *visual,int x,int y);
void SmwCoopCaptureFireball(CoopFireball *fireball,int x,int y);
void SmwCoopPresentationLatch(void);
void SmwCoopSetCapturePlayer(int player);
/* Visual-only Yoshi colour: draw a Yoshi of colour `from` ($13C7 value 4/6/8/10) with the palette of `to` (0 = off). */
void SmwCoopSetCaptureYoshi(int from,int to);
void SmwCoopSetCaptureLook(int look);
void SmwCoopPresentationPrepare(void);
void SmwCoopEffectSpawn(int world_x,int world_y);   /* head-stomp burst at a world position */
#endif
