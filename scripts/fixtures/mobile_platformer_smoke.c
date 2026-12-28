/* A C host drives the real game ABI using only touches and frame time. Never
 * inject player state or bypass the actual Jolt course and sensors. */
#include "sprout_game.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
int main(void) {
    const uint32_t w=sprout_game_mobile_width(), h=sprout_game_mobile_height();
    assert(sprout_game_mobile_abi()==1 && w==384 && h==224);
    const size_t n=(size_t)w*h;
    uint32_t *a=calloc(n,sizeof(*a)), *b=calloc(n,sizeof(*b)); assert(a && b);
    uintptr_t g=sprout_game_mobile_open(); assert(g);
    assert(!sprout_game_mobile_frame(g,16667,a,n-1));
    for(int i=0;i<20;i++) assert(sprout_game_mobile_frame(g,16667,a,n));
    assert(a[(h-1)*w]==0xff24343a);
    assert(sprout_game_mobile_touch(g,0,81,180,205));
    for(int i=0;i<34;i++) assert(sprout_game_mobile_frame(g,16667,a,n));
    int spans[]={85,66,66};
    for(size_t j=0;j<3;j++){
        assert(sprout_game_mobile_touch(g,0,19,350,205));
        assert(sprout_game_mobile_touch(g,2,19,350,205));
        for(int i=0;i<spans[j];i++)assert(sprout_game_mobile_frame(g,16667,a,n));
    }
    assert(a[(h-1)*w]==0xffe7c86d); /* golden victory bar, not a synthetic position */
    assert(sprout_game_mobile_active(g,0));
    assert(!sprout_game_mobile_touch(g,0,3,180,205));
    assert(sprout_game_mobile_frame(g,250000,b,n) && memcmp(a,b,n*sizeof(*a))==0);
    assert(sprout_game_mobile_active(g,1));
    assert(sprout_game_mobile_touch(g,0,4,340,205));
    assert(sprout_game_mobile_frame(g,16667,b,n) && b[(h-1)*w]==0xff24343a);
    sprout_game_mobile_close(g);
    g=sprout_game_mobile_open();assert(g && sprout_game_mobile_frame(g,0,b,n));
    sprout_game_mobile_close(g);free(a);free(b);
    puts("Pea Steps native mobile ABI: 271 real Jolt ticks, touch-controlled victory, 86016 pixels, suspend/recreate/restart.");
}
