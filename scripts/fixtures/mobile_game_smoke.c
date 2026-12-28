/* POSIX/Windows host test for the exact shared Android/iOS game ABI, not a
 * simulator. A surface can be discarded/recreated without replacing its game. */
#include "sprout_game.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
int main(void) {
    const uint32_t w=sprout_game_mobile_width(), h=sprout_game_mobile_height();
    assert(sprout_game_mobile_abi()==1 && w==320 && h==180);
    const size_t count=(size_t)w*h;
    uint32_t *a=calloc(count,sizeof(*a)),*b=calloc(count,sizeof(*b));assert(a&&b);
    uintptr_t game=sprout_game_mobile_open();assert(game);
    assert(!sprout_game_mobile_frame(0,0,a,count));assert(!sprout_game_mobile_frame(game,0,NULL,count));
    assert(!sprout_game_mobile_frame(game,10000,a,count-1));assert(a[count-1]==0);
    assert(sprout_game_mobile_frame(game,0,a,count)==1);
    assert(a[90*w+160]==0xffffe6a7 && a[74*w+13]==0xff91dea9 && a[3]==0xff101820);
    assert(sprout_game_mobile_touch(game,0,9,13,1));assert(sprout_game_mobile_touch(game,0,6,309,172));
    assert(sprout_game_mobile_frame(game,10000,a,count));
    assert(a[71*w+13]==0xff91dea9 && a[108*w+305]==0xff91dea9);
    assert(sprout_game_mobile_active(game,0));assert(!sprout_game_mobile_touch(game,0,5,160,40));
    assert(sprout_game_mobile_frame(game,250000,b,count)&&memcmp(a,b,count*sizeof(*a))==0);
    assert(sprout_game_mobile_active(game,1));assert(sprout_game_mobile_frame(game,10000,b,count));
    assert(memcmp(a,b,count*sizeof(*a))==0);
    assert(sprout_game_mobile_touch(game,0,1,160,40)&&sprout_game_mobile_touch(game,2,1,160,40));
    assert(sprout_game_mobile_frame(game,80000,b,count)&&memcmp(a,b,count*sizeof(*a))!=0);
    sprout_game_mobile_close(game);
    game=sprout_game_mobile_open();assert(game&&sprout_game_mobile_frame(game,0,b,count));
    assert(b[90*w+160]==0xffffe6a7 && b[74*w+13]==0xff91dea9);
    sprout_game_mobile_close(game);sprout_game_mobile_close(0);free(b);free(a);
    puts("Pong mobile ABI: 57600 real pixels, 2 simultaneous touches, short buffer unmoved, pause/recreate, short tap to serve, relaunch verified.");
}
