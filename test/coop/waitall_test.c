#include "mods/coop/coop_session.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
static size_t acts(const CoopSession *s,CoopActionKind k){size_t n=0;for(size_t i=0;i<s->action_count;++i)n+=s->actions[i].kind==k;return n;}
static void frame(CoopSession *s){assert(coop_session_begin_frame(s,true));}
static void ev(CoopSession *s,CoopEventKind k,uint32_t p,uint32_t f){assert(coop_session_event(s,(CoopEvent){k,p,3,10,f,0}));}
int main(void){
    CoopSession s={0};assert(coop_session_init(&s,3,60));s.wait_all=true;
    /* 1: first finisher does not clear */
    frame(&s);ev(&s,COOP_EVENT_EXIT,0,0);assert(coop_session_resolve(&s));
    assert(s.outcome==COOP_CONTINUE && s.players[0].finished && acts(&s,COOP_ACTION_FINISH)==1 && s.has_exit);
    /* 2: second finishes, third still playing */
    frame(&s);ev(&s,COOP_EVENT_EXIT,1,0);assert(coop_session_resolve(&s));assert(s.outcome==COOP_CONTINUE);
    /* 3: third in bubble -> still waits */
    s.players[2].life=COOP_DEATH_BUBBLE;
    frame(&s);assert(coop_session_resolve(&s));assert(s.outcome==COOP_CONTINUE);
    /* 4: recovered and finishes -> clear once */
    s.players[2].life=COOP_PLAYING;
    frame(&s);ev(&s,COOP_EVENT_EXIT,2,0);assert(coop_session_resolve(&s));
    assert(s.outcome==COOP_CLEAR && acts(&s,COOP_ACTION_EXIT)==1 && (s.actions[s.action_count-1].value>>8)==10);
    /* 5: save/load roundtrip keeps the flags */
    coop_session_clear_finish(&s);s.outcome=COOP_CONTINUE;
    frame(&s);ev(&s,COOP_EVENT_EXIT,0,0);assert(coop_session_resolve(&s));
    size_t n=coop_session_save_size(&s);void *buf=malloc(n);assert(coop_session_save(&s,buf,n));
    CoopSession t={0};assert(coop_session_load(&t,buf,n));
    assert(t.wait_all && t.has_exit && t.players[0].finished && !t.players[1].finished);
    /* 6: global event clears immediately */
    frame(&s);ev(&s,COOP_EVENT_EXIT,1,COOP_EVENT_GLOBAL);assert(coop_session_resolve(&s));assert(s.outcome==COOP_CLEAR);
    /* 7: disabled mode keeps the classic behaviour */
    CoopSession c={0};assert(coop_session_init(&c,2,60));frame(&c);ev(&c,COOP_EVENT_EXIT,0,0);
    assert(coop_session_resolve(&c)&&c.outcome==COOP_CLEAR);
    /* 8: finisher dies -> unfinished again */
    CoopSession d={0};assert(coop_session_init(&d,2,60));d.wait_all=true;
    frame(&d);ev(&d,COOP_EVENT_EXIT,0,0);assert(coop_session_resolve(&d));
    frame(&d);ev(&d,COOP_EVENT_DEATH,0,0);assert(coop_session_resolve(&d));assert(!d.players[0].finished);
    puts("waitall ok");return 0;}
