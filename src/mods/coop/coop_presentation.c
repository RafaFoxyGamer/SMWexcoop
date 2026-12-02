#include "coop_presentation.h"
#include "coop_simulation.h"
#include "coop_runtime.h"
#include "common_rtl.h"
#include "snes/ppu.h"
#include "smw_renderer.h"
#include <stdlib.h>
#include <string.h>

static unsigned read16(const uint8_t *p,unsigned a) {return p[a]|(p[a+1]<<8);}
#include "smw_character.h"
#include "smw_netplay_lobby.h"
/* Luigi look (visual only): percent of the original body size. Feet stay on the ground. */
#define LUIGI_HEIGHT_PCT 112
#define LUIGI_WIDTH_PCT 93
static uint16_t picture[0x8000],palette[256];
static int cap_look;     /* look id of the body being captured: 1 Luigi sheet, 2 Toad sheet, 0 = the game's own */
void SmwCoopSetCaptureLook(int look) {cap_look=look;}
static unsigned source_word(unsigned address) {
    const uint8_t *lg=cap_look?SmwCharacter_LookGfx(cap_look):NULL;
    if(lg && address>=0x2000 && address+1<0x2000+23808)return lg[address-0x2000]|(lg[address-0x2000+1]<<8);
    return read16(g_ram,address&0xffff);
}
static int cap_yo_from,cap_yo_to;
void SmwCoopSetCaptureYoshi(int from,int to) {cap_yo_from=from;cap_yo_to=to;}
static bool yoshi_color_ok(int c){return c==4||c==6||c==8||c==10;}
static int cap_player=-1;  /* 0/1 = player whose body is being captured, -1 = no color override */
void SmwCoopSetCapturePlayer(int player) {cap_player=player;}

static void capture_pieces(CoopVisualPiece *pieces,uint32_t *size,unsigned capacity,
                           bool primary,int origin_x,int origin_y) {
    /* Reproduce MarioGFXDMA's source selection into private picture memory.
     * The guest NMI still uploads the primary once; it is never replayed. */
    memcpy(picture,g_ppu->vram,sizeof(picture));
    memcpy(palette,g_ppu->cgram,sizeof(palette));
    unsigned count=g_ram[0xd84];
    if(count>10 || (count&1))Die("Invalid native co-op player graphics count");
    unsigned pal=read16(g_ram,0xd82);
    if(count) {
        if(pal<0x8000 || pal>0xffec)Die("Invalid native co-op player palette");
        for(unsigned i=0;i<10;++i)palette[0x86+i]=(uint16_t)read16(g_rom,(pal&0x7fff)+i*2);
    }
    if(cap_player>=0)SmwCharacter_ApplyPlayer(cap_player,palette,g_ram);
    if(yoshi_color_ok(cap_yo_from) && yoshi_color_ok(cap_yo_to) && cap_yo_from!=cap_yo_to)   /* Yoshi recolour: this capture only */
        memcpy(&palette[0x80+(cap_yo_from>>1)*16+1],&palette[0x80+(cap_yo_to>>1)*16+1],15*sizeof(uint16_t));
    for(unsigned row=0;row<2;++row)for(unsigned tile=0;tile<count;tile+=2) {
        unsigned source=read16(g_ram,0xd85+row*10+tile);
        for(unsigned j=0;j<32;++j)
            picture[0x6000+row*0x100+tile*16+j]=(uint16_t)source_word((source+j*2)&0xffff);
    }
    unsigned source=read16(g_ram,0xd99);
    for(unsigned j=0;j<16;++j)picture[0x67f0+j]=(uint16_t)source_word((source+j*2)&0xffff);
    memset(pieces,0,capacity*sizeof(*pieces));*size=0;
    for(unsigned slot=0;slot<128;++slot) {
        if(primary) {
            unsigned fence=g_ram[0x13f9];
            /* Mode 7 Morton/Roy/Ludwig rooms deliberately use selector 3
             * (GM12PrepareLevel), drawing at $03E0 and disabling ordinary
             * body contact. The ROM reads E2B9's first byte as this offset. */
            if(fence>3)Die("Invalid native co-op player draw selector");
            unsigned first=(0x100+g_rom[0xe2b6-0x8000+fence])/4;
            if(slot<first || slot>=first+7)continue;
        }
        unsigned pos=read16(g_ram,0x200+slot*4),attr=read16(g_ram,0x202+slot*4);
        if((pos>>8)==0xf0)continue;
        if(*size==capacity)Die("Native co-op draw exceeded audited piece count");
        CoopVisualPiece *v=&pieces[(*size)++];
        v->x=origin_x+(int8_t)((pos&255)-(origin_x&255));
        v->y=origin_y+(int8_t)((pos>>8)-(origin_y&255));
        v->width=v->height=(g_ram[0x420+slot]&2)?16:8;
        v->priority=(attr>>12)&3;v->math=(attr&0x800)!=0;v->slot=slot;
        unsigned base=(g_ppu->obsel&7)*8192;
        if(attr&256)base+=(((g_ppu->obsel>>3)&3)+1)*4096;
        for(unsigned y=0;y<v->height;++y)for(unsigned x=0;x<v->width;++x) {
            unsigned row=(attr&0x8000)?v->height-1-y:y;
            unsigned col=(attr&0x4000)?v->width-1-x:x;
            unsigned tile=(((((attr&255)>>4)+row/8)&15)<<4)|(((attr&15)+col/8)&15);
            unsigned address=(base+tile*16+(row&7))&0x7fff,shift=7-(col&7);
            uint32_t bits=((uint32_t)picture[address]|((uint32_t)picture[(address+8)&0x7fff]<<16))>>shift;
            unsigned pixel=(bits&1)|((bits>>7)&2)|((bits>>14)&4)|((bits>>21)&8);
            if(pixel)v->pixels[y*16+x]=0x8000|palette[128+((attr>>9)&7)*16+pixel];
        }
    }
}
static void capture_visual(CoopVisual *visual,bool primary) {
    capture_pieces(visual->pieces,&visual->count,COOP_BODY_PIECES,primary,
        (int16_t)(read16(g_ram,0x94)-read16(g_ram,0x1a)),
        (int16_t)(read16(g_ram,0x96)-read16(g_ram,0x1c)));
}
void SmwCoopCaptureVisual(CoopVisual *visual) {capture_visual(visual,false);cap_player=-1;cap_look=0;}
void SmwCoopCaptureMount(CoopMountVisual *visual,int x,int y) {
    capture_pieces(visual->pieces,&visual->count,COOP_MOUNT_PIECES,false,
        x-(int)read16(g_ram,0x1a),y-(int)read16(g_ram,0x1c));
}
void SmwCoopCaptureFireball(CoopFireball *f,int x,int y) {
    capture_pieces(&f->pending,&f->pending_count,1,false,
        (int16_t)(x-(int)read16(g_ram,0x1a)),(int16_t)(y-(int)read16(g_ram,0x1c)));
}
void SmwCoopPresentationLatch(void) {
    CoopMachine *m=SmwCoopMachine();if(!m)return;
    /* Fade modes are shared with the overworld. Its border Mario and some
     * Mode 7 bosses both use selector 3; retain the latched scene kind. */
    bool level=SmwRendererIsLevelScene();
    if(level && m->room_initialized) {
        CoopActor *primary=coop_machine_actor(m,m->session.primary);
        CoopPlayer *p=coop_player(&m->session,m->session.primary);
        primary->pending.count=0;
        if(p->life==COOP_PLAYING || p->life==COOP_DYING) {cap_player=p->character==1?1:0;cap_look=SmwCharacter_LuigiLook((int)p->id);capture_visual(&primary->pending,true);cap_player=-1;cap_look=0;}
    }
    for(size_t i=0;i<m->actor_count;++i) {
        if(!level)m->actors[i].pending.count=0;
        m->actors[i].visible=m->actors[i].pending;
        for(unsigned j=0;j<COOP_FIREBALL_SLOTS;++j) {
            CoopFireball *f=&m->actors[i].fireballs[j];
            if(!level)f->pending_count=0;
            f->visible_count=f->pending_count;f->visible=f->pending;
        }
    }
    for(size_t i=0;i<m->entity_count;++i) {
        if(!level)m->entities[i].pending.count=0;
        m->entities[i].visible=m->entities[i].pending;
    }
}

enum { DECOR_WIDTH=32, DECOR_HEIGHT=40, DRAW_PIXELS=DECOR_WIDTH*DECOR_HEIGHT };
static void number(uint16_t *pixels,unsigned stride,int x,int y,unsigned n,uint16_t color) {
    static const uint16_t digits[]={0x7b6f,0x2492,0x73e7,0x73cf,0x5bc9,0x79cf,0x79ef,0x7249,0x7bef,0x7bcf};
    if(n>9) {number(pixels,stride,x-4,y,n/10,color);n%=10;}
    unsigned bits=digits[n];
    for(unsigned row=0;row<5;++row)for(unsigned col=0;col<3;++col)
        if(x+(int)col>=0 && x+col<stride && ((bits>>(14-row*3-col))&1))
            pixels[(y+row)*stride+x+col]=color;
}
/* 5x5 glyphs (rows top to bottom, 5 bits each): A-Z then 0-9. */
static const uint8_t kGlyph[36][5]={
 {14,17,31,17,17},{30,17,30,17,30},{15,16,16,16,15},{30,17,17,17,30},{31,16,30,16,31},{31,16,30,16,16},
 {15,16,19,17,15},{17,17,31,17,17},{31,4,4,4,31},{7,2,2,18,12},{17,18,28,18,17},{16,16,16,16,31},
 {17,27,21,17,17},{17,25,21,19,17},{14,17,17,17,14},{30,17,30,16,16},{14,17,21,18,13},{30,17,30,18,17},
 {15,16,14,1,30},{31,4,4,4,4},{17,17,17,17,14},{17,17,17,10,4},{17,17,21,27,17},{17,10,4,10,17},
 {17,10,4,4,4},{31,2,4,8,31},
 {14,19,21,25,14},{4,12,4,4,14},{14,17,6,8,31},{30,1,14,1,30},{18,18,31,2,2},{31,16,30,1,30},
 {14,16,30,17,14},{31,1,2,4,4},{14,17,14,17,14},{14,17,15,1,14}};
/* The first letter or digit of the player's nick (name tag name), 'P' when there is none. */
static int initial_glyph(const CoopPlayer *p) {
    char name[64]="";
    if(!SmwNetplayLobbyNameForSlot((int)p->id,name,sizeof(name)) || !name[0])
        SmwCharacter_LocalName((int)p->id,name,sizeof(name));
    for(const unsigned char *c=(const unsigned char*)name;*c;++c) {
        if(*c>='a' && *c<='z')return *c-'a';
        if(*c>='A' && *c<='Z')return *c-'A';
        if(*c>='0' && *c<='9')return 26+(*c-'0');
    }
    return 'P'-'A';
}
static uint16_t tag_color15(const CoopPlayer *p) {
    unsigned char rgb[3];SmwCharacter_TagColor((int)p->id,rgb);
    return (uint16_t)(0x8000|(rgb[0]>>3)|((rgb[1]>>3)<<5)|((rgb[2]>>3)<<10));
}
static void draw_glyph(uint16_t *pixels,unsigned stride,int x,int y,int g,uint16_t color) {
    for(unsigned row=0;row<5;++row)for(unsigned col=0;col<5;++col)
        if(kGlyph[g][row]&(16>>col))pixels[(y+row)*stride+x+col]=color;
}
static void identity(uint16_t *pixels,unsigned stride,int y,const CoopPlayer *p) {
    int cx=(int)(stride/2)-2;   /* the nick's initial, centred in the bubble */
    for(int dy=-1;dy<6;++dy)for(int dx=-1;dx<6;++dx)   /* dark outline for readability */
        if(y+dy>=0 && cx+dx>=0)pixels[(y+dy)*stride+cx+dx]=0x8000;
    draw_glyph(pixels,stride,cx,y,initial_glyph(p),tag_color15(p));
}
static void hud_picture_w(uint16_t *pixels,unsigned source_x,unsigned width) {
    /* Decode the original BG3 tiles, including their transparency and palette.
     * Both reserve boxes and a relocated TIME use the unmodified native art. */
    for(unsigned y=0;y<40;++y)for(unsigned x=0;x<width && x<32;++x) {
        unsigned px=(source_x+x+g_ppu->hScroll[2])&1023,py=(y+1+g_ppu->vScroll[2])&1023;
        unsigned sc=g_ppu->bgXsc[2],tx=px>>3,ty=py>>3;
        unsigned address=(sc&0xfc)*256+(tx&31)+(ty&31)*32;
        if((sc&1) && (tx&32))address+=1024;
        if((sc&2) && (ty&32))address+=(sc&1)?2048:1024;
        unsigned tile=g_ppu->vram[address&0x7fff];
        unsigned col=px&7,row=py&7;
        if(tile&0x4000)col=7-col;if(tile&0x8000)row=7-row;
        unsigned base=((g_ppu->bgTileAdr>>8)&15)*4096;
        unsigned bits=g_ppu->vram[(base+(tile&1023)*8+row)&0x7fff]>>(7-col);
        unsigned pixel=(bits&1)|((bits>>7)&2);
        if(pixel)pixels[y*DECOR_WIDTH+x]=0x8000|g_ppu->cgram[((tile>>10)&7)*4+pixel];
    }
}
static void hud_picture(uint16_t *pixels,unsigned source_x) {hud_picture_w(pixels,source_x,32);}
static void reserve_picture(uint16_t *pixels,const CoopPlayer *p) {
    hud_picture(pixels,112);
    unsigned item=p->reserve;
    if(item>=1 && item<=4) {
        unsigned tile=g_rom[0x8dfa-0x8000+item-1];
        unsigned attr=g_rom[0x8e02-0x8000+item-1];
        if(item==3)attr=g_rom[0x8dfe - 0x8000+((g_ram[0x13]>>1)&3)];
        unsigned base=(g_ppu->obsel&7)*8192;
        if(attr&1)base+=(((g_ppu->obsel>>3)&3)+1)*4096;
        for(unsigned y=0;y<16;++y)for(unsigned x=0;x<16;++x) {
            unsigned t=(((((tile>>4)+y/8)&15)<<4)|(((tile&15)+x/8)&15));
            unsigned address=(base+t*16+(y&7))&0x7fff,shift=7-(x&7);
            uint32_t bits=((uint32_t)g_ppu->vram[address]|((uint32_t)g_ppu->vram[(address+8)&0x7fff]<<16))>>shift;
            unsigned pixel=(bits&1)|((bits>>7)&2)|((bits>>14)&4)|((bits>>21)&8);
            if(pixel)pixels[(y+15)*DECOR_WIDTH+x+8]=0x8000|g_ppu->cgram[128+((attr>>1)&7)*16+pixel];
        }
    }
    /* A corner badge over the blue border: the initial of the player's nick, in the player's colour. */
    for(unsigned y=8;y<15;++y)for(unsigned x=3;x<10;++x)
        pixels[y*DECOR_WIDTH+x]=0x8000;
    draw_glyph(pixels,DECOR_WIDTH,4,9,initial_glyph(p),tag_color15(p));
}
static void bubble_picture(uint16_t *pixels,const CoopPlayer *p) {
    for(int y=0;y<24;++y)for(int x=0;x<24;++x) {
        int dx=x*2-23,dy=y*2-23,d=dx*dx+dy*dy;
        if(d<23*23 && d>19*19)pixels[y*24+x]=d>21*21?0x8000:0xffa8;
    }
    for(int y=5;y<8;++y)for(int x=6;x<9;++x)pixels[y*24+x]=0xffff;
    identity(pixels,24,11,p);
}
static bool covered(const CoopMachine *m,const CoopActor *actor,const CoopVisualPiece *v,int x,int y) {
    for(size_t i=0;i<m->actor_count;++i) {
        const CoopActor *other=&m->actors[i];
        if(other==actor || !coop_player_precedes(&m->session,other->player,actor->player))continue;
        for(unsigned j=0;j<other->visible.count;++j) {
            const CoopVisualPiece *q=&other->visible.pieces[j];
            int dx=x-q->x,dy=y-q->y;
            if(q->priority==v->priority && dx>=0 && dy>=0 && dx<(int)q->width && dy<(int)q->height &&
               (q->pixels[dy*16+dx]&0x8000))return true;
        }
    }
    return false;
}
/* Short "contact star" bursts (player stomps). World position, ~14 frames each. */
typedef struct { int x,y,age; } CoopFx;
enum { FX_MAX=8, FX_LIFE=14 };
static CoopFx g_fx[FX_MAX];
void SmwCoopEffectSpawn(int x,int y) {
    int at=0;
    for(int i=0;i<FX_MAX;++i)if(g_fx[i].age<=0 || g_fx[i].age>=FX_LIFE){at=i;break;}
    g_fx[at]=(CoopFx){x,y,1};
}
static size_t fx_active(void) {size_t n=0;for(int i=0;i<FX_MAX;++i)n+=g_fx[i].age>0 && g_fx[i].age<FX_LIFE;return n;}
static void fx_picture(uint16_t *pixels,int age) {
    int r=2+age/2;if(r>7)r=7;
    uint16_t white=0xffff,yellow=0x83ff;
    for(int y=0;y<16;++y)for(int x=0;x<16;++x) {
        int dx=x-8,dy=y-8,ax=dx<0?-dx:dx,ay=dy<0?-dy:dy;
        bool spoke=(ax<=1 && ay<=r) || (ay<=1 && ax<=r) || (ax==ay && ax<=r*2/3+1);
        if(spoke)pixels[y*16+x]=(ax+ay)&1?yellow:white;
    }
}
void SmwCoopPresentationPrepare(void) {
    static PpuExtraObject *objects;
    static uint16_t *pixels;
    static size_t capacity;
    static uint32_t removed_bg[kPpuBufWidth*240],removed_obj[kPpuBufWidth*240];
    CoopMachine *m=SmwCoopMachine();size_t count=0;
    bool level=m && m->room_initialized && SmwRendererIsLevelScene();
    if(m)for(size_t i=0;i<m->actor_count;++i) {
        if(m->actors[i].player!=m->session.primary)count+=m->actors[i].visible.count;
        else count+=1; /* Luigi look of the primary */
        if(level)count+=3; /* reserve plus optional bubble/warning, plus the shell shown in a Yoshi's mouth */
        for(unsigned j=0;j<COOP_FIREBALL_SLOTS;++j)count+=m->actors[i].fireballs[j].visible_count;
    }
    if(level)count+=fx_active();
    if(level)count+=3; /* original TIME label and digits, plus the bonus-star counter (two pieces) */
    if(m)for(size_t i=0;i<m->entity_count;++i)count+=m->entities[i].visible.count;
    if(count>capacity) {
        if(count>SIZE_MAX/sizeof(*objects) || count>SIZE_MAX/(DRAW_PIXELS*sizeof(*pixels)))
            Die("Native co-op draw allocation overflow");
        PpuExtraObject *next=realloc(objects,count*sizeof(*objects));
        if(!next)Die("Unable to allocate native co-op draw list");
        objects=next;
        uint16_t *next_pixels=realloc(pixels,count*DRAW_PIXELS*sizeof(*pixels));
        if(!next_pixels)Die("Unable to allocate native co-op picture list");
        pixels=next_pixels;capacity=count;
    }
    size_t at=0;
    if(m)for(size_t i=0;i<m->actor_count;++i)for(unsigned j=0;j<COOP_FIREBALL_SLOTS;++j) {
        const CoopFireball *f=&m->actors[i].fireballs[j];if(!f->visible_count)continue;
        const CoopVisualPiece *v=&f->visible;
        objects[at++]=(PpuExtraObject){v->x,v->y,(uint16_t)v->width,(uint16_t)v->height,16,
            (uint8_t)v->priority,(uint8_t)v->math,(uint8_t)v->slot,f->id,v->pixels};
    }
    if(m)for(size_t i=0;i<m->entity_count;++i) {
        const CoopEntity *e=&m->entities[i];
        for(unsigned j=0;j<e->visible.count;++j) {
            const CoopVisualPiece *v=&e->visible.pieces[j];
            objects[at++]=(PpuExtraObject){v->x,v->y,(uint16_t)v->width,(uint16_t)v->height,16,
                (uint8_t)v->priority,(uint8_t)v->math,(uint8_t)v->slot,e->id,v->pixels};
        }
    }
    if(m)for(size_t i=0;i<m->actor_count;++i) {
        CoopActor *a=&m->actors[i];
        bool is_primary=a->player==m->session.primary;
        if(SmwCoopCarryHidden((unsigned)a->player,m)) {   /* inside the Yoshi's mouth: invisible */
            if(is_primary)   /* the primary body is the game's own OAM: push its sprites off screen */
                for(unsigned j=0;j<a->visible.count;++j) {
                    unsigned slot=a->visible.pieces[j].slot;
                    if(slot<128)g_ppu->oam[slot*2]=(uint16_t)((g_ppu->oam[slot*2]&0xff)|0xf000);
                }
            continue;
        }
        int look=a->visible.count?SmwCharacter_LuigiLook((int)a->player):0;
        bool luigi=look!=0;
        if(is_primary && !luigi)continue;
        if(luigi) {
            /* Provisional Luigi look: all body pieces become one picture, 5% thinner
             * (feet stay on the ground). Visual only: position and collision are the game's. */
            int minx=INT32_MAX,miny=INT32_MAX,maxx=INT32_MIN,maxy=INT32_MIN;
            for(unsigned j=0;j<a->visible.count;++j) {
                const CoopVisualPiece *v=&a->visible.pieces[j];
                if(v->x<minx)minx=v->x;if(v->y<miny)miny=v->y;
                if(v->x+(int)v->width>maxx)maxx=v->x+(int)v->width;
                if(v->y+(int)v->height>maxy)maxy=v->y+(int)v->height;
            }
            int W=maxx-minx,H=maxy-miny;
            const bool own_sprite=SmwCharacter_LookGfx(look)!=NULL;   /* a real Luigi sheet needs no stretching */
            int dw=own_sprite?W:(W*LUIGI_WIDTH_PCT+50)/100,dh=own_sprite?H:(H*LUIGI_HEIGHT_PCT+50)/100;
            if(dw<1)dw=1;if(dh<1)dh=1;
            if(W>0 && H>0 && W<=40 && H<=40 && dw<=32 && dh<=40) {
                static uint16_t src[40*40];
                memset(src,0,sizeof(src));
                for(unsigned j=0;j<a->visible.count;++j) {
                    const CoopVisualPiece *v=&a->visible.pieces[j];
                    for(unsigned y=0;y<v->height;++y)for(unsigned x=0;x<v->width;++x) {
                        uint16_t px=v->pixels[y*16+x];
                        if((px&0x8000) && !covered(m,a,v,v->x+(int)x,v->y+(int)y))
                            src[(v->y+(int)y-miny)*40+(v->x+(int)x-minx)]=px;
                    }
                }
                uint16_t *picture=pixels+at*DRAW_PIXELS;memset(picture,0,DRAW_PIXELS*sizeof(*picture));
                for(int y=0;y<dh;++y)for(int x=0;x<dw;++x)
                    picture[y*DECOR_WIDTH+x]=src[(y*H/dh)*40+(x*W/dw)];
                if(is_primary) /* the game's own sprites for this body are hidden: the scaled picture replaces them */
                    for(unsigned j=0;j<a->visible.count;++j) {
                        unsigned slot=a->visible.pieces[j].slot;
                        if(slot<128)g_ppu->oam[slot*2]=(uint16_t)((g_ppu->oam[slot*2]&0xff)|0xf000);
                    }
                const CoopVisualPiece *first=&a->visible.pieces[0];
                /* The thinner body loses width at the FRONT: the back edge stays where it was. */
                uint8_t facing=g_ram[0x76];
                if(!is_primary)coop_guest_peek(&a->guest,0x76,&facing);
                int body_x=facing?minx:maxx-dw;
                objects[at++]=(PpuExtraObject){body_x,maxy-dh,(uint16_t)dw,(uint16_t)dh,DECOR_WIDTH,
                    (uint8_t)first->priority,(uint8_t)first->math,(uint8_t)first->slot,a->player+1,picture};
                continue;
            }
        }
        if(is_primary)continue;
        for(unsigned j=0;j<a->visible.count;++j) {
            CoopVisualPiece *v=&a->visible.pieces[j];
            uint16_t *picture=pixels+at*DRAW_PIXELS;
            memcpy(picture,v->pixels,sizeof(v->pixels));
            for(unsigned y=0;y<v->height;++y)for(unsigned x=0;x<v->width;++x)
                if(covered(m,a,v,v->x+(int)x,v->y+(int)y))picture[y*16+x]=0;
            objects[at++]=(PpuExtraObject){v->x,v->y,(uint16_t)v->width,(uint16_t)v->height,16,
                (uint8_t)v->priority,(uint8_t)v->math,(uint8_t)v->slot,a->player+1,picture};
        }
    }
    if(level) {
        if(!PpuBindOverlaySurface(g_ppu,kPpuOverlaySource_Bg3,(uint8_t *)removed_bg,kPpuBufWidth*4) ||
           !PpuBindOverlaySurface(g_ppu,kPpuOverlaySource_Obj,(uint8_t *)removed_obj,kPpuBufWidth*4) ||
           !PpuSetOverlayCapture(g_ppu,kPpuOverlaySource_Bg3,8,0,168,40,kPpuOverlayFlag_RemoveFromGame) ||
           !PpuSetOverlayCapture(g_ppu,kPpuOverlaySource_Obj,112,0,32,40,kPpuOverlayFlag_RemoveFromGame) ||
           !PpuSetOverlayOamRange(g_ppu,(g_ram[0xd9b]&0x40)?0:56,1))
            Die("Native co-op reserve capture failed");
        int width=g_smw_video.enabled?g_smw_viewport.width:256;
        /* The rendered scene is the one latched before this simulation tick.
         * Screen-fixed HUD must use its projection, not the next live camera. */
        int native=SmwRendererNativeOffset();
        /* HUD layout. The MARIO x lives counter is gone (lives are infinite), so the reserve boxes take
         * the left of the bar: slots 0,1 at x=8,40; slot 2 in the old centre item box (x=112); the rest wrap
         * to a second row under the bar (x=8,40,72,... y=40). That holds 8 players. The bonus-star counter
         * keeps its native place, TIME and coins/score keep theirs. */
        int timer=width-112;
        uint16_t *timer_picture=pixels+at*DRAW_PIXELS;memset(timer_picture,0,DRAW_PIXELS*sizeof(*timer_picture));
        hud_picture(timer_picture,144);
        objects[at++]=(PpuExtraObject){timer-native,0,32,40,32,3,0,0,1,timer_picture};
        /* v146: reserve boxes in ONE tidy grid. All in a single row when it fits beside TIME, otherwise 4 per row
         * (8 players = 2 rows). The bonus-star counter follows the boxes (or goes under them on a narrow screen). */
        unsigned nbox=(unsigned)m->actor_count;if(nbox<1)nbox=1;
        int avail=timer-4;
        unsigned cols=((int)(8+nbox*32+8+40)<=avail)?nbox:4;if(cols>nbox)cols=nbox;if(cols<1)cols=1;
        unsigned rows=(nbox+cols-1)/cols;
        int star_x=8+(int)cols*32+8,star_y=0;
        if(star_x+40>avail){star_x=8;star_y=(int)rows*40;}
        for(unsigned piece=0;piece<2;++piece) {   /* bonus stars, redrawn: the capture above removed the whole strip */
            unsigned sx=72+piece*32,w=piece?8:32;
            uint16_t *bonus_picture=pixels+at*DRAW_PIXELS;memset(bonus_picture,0,DRAW_PIXELS*sizeof(*bonus_picture));
            hud_picture_w(bonus_picture,sx,w);
            objects[at++]=(PpuExtraObject){star_x+(int)(sx-72)-native,star_y,(uint16_t)w,40,32,3,0,0,1,bonus_picture};
        }
        for(size_t i=0;i<m->actor_count;++i) {
            CoopPlayer *p=coop_player(&m->session,m->actors[i].player);
            size_t rank=0;for(size_t j=0;j<m->actor_count;++j)
                rank+=coop_player_precedes(&m->session,m->actors[j].player,p->id);
            uint16_t *picture=pixels+at*DRAW_PIXELS;memset(picture,0,DRAW_PIXELS*sizeof(*picture));
            reserve_picture(picture,p);
            int bx,by;
            bx=8+(int)(rank%cols)*32;by=(int)(rank/cols)*40;
            objects[at++]=(PpuExtraObject){bx-native,by,
                32,40,32,3,0,0,p->id+1,picture};
            bool bubble=p->life==COOP_DEATH_BUBBLE || p->life==COOP_CATCHUP_BUBBLE;
            if(!bubble && !p->separation_ticks)continue;
            if(m->session.outcome!=COOP_CONTINUE)continue;
            CoopPlayerId anchor=coop_nearest_player(&m->session,p->x,p->y,false,false);
            CoopPlayer *survivor=coop_player(&m->session,anchor);
            if(!survivor)continue;
            picture=pixels+at*DRAW_PIXELS;memset(picture,0,DRAW_PIXELS*sizeof(*picture));
            bubble_picture(picture,p);
            int x=survivor->x-(int)read16(g_ram,0x1a)+20+(int)rank*26;
            int y=survivor->y-(int)read16(g_ram,0x1c)-56;
            if(!bubble)x=p->x<survivor->x?4-native:width-28-native;
            if(x<4-native)x=4-native;if(x>width-28-native)x=width-28-native;
            if(y<44)y=44;if(y>188)y=188;
            y+=(int)((m->session.frame/8)%4)-2;
            objects[at++]=(PpuExtraObject){x,y,24,24,24,3,0,0,p->id+1,picture};
        }
    }
    if(level)for(int i=0;i<FX_MAX;++i) {
        CoopFx *f=&g_fx[i];if(f->age<=0 || f->age>=FX_LIFE)continue;
        uint16_t *picture=pixels+at*DRAW_PIXELS;memset(picture,0,DRAW_PIXELS*sizeof(*picture));
        fx_picture(picture,f->age);
        objects[at++]=(PpuExtraObject){f->x-(int)read16(g_ram,0x1a)-8,f->y-(int)read16(g_ram,0x1c)-8,16,16,16,3,0,0,100+i,picture};
        ++f->age;
    }
    PpuSetExtraObjects(g_ppu,objects,at);
}
