#include "world3d.h"
#include <math.h>
#include <stdio.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr,"line %d: %s\n",__LINE__,#x); return 1; } } while (0)
_Static_assert(sizeof(sp3_character_desc)==40, "character descriptor ABI");
_Static_assert(sizeof(sp3_character_state)==72, "character state ABI");
static sp2_handle box(sp3_world *w,sp3_vec p,sp3_vec ext,float angle,uint32_t sensor) {
    sp3_body_desc d={0};d.position=p;d.half_extents=ext;d.rotation.z=sinf(angle*.5f);d.rotation.w=cosf(angle*.5f);
    d.shape=SP3_BOX;d.motion=SP2_STATIC;d.friction=.5f;d.sensor=sensor;
    sp2_handle h={0};if (sp3_spawn(w,&d,&h)!=SP2_OK) h.world=0;return h;
}
static int drive(sp3_world *world,sp2_handle h,sp3_vec velocity,float jump,unsigned ticks,sp3_character_state *state) {
    for (unsigned i=0;i<ticks;++i) {
        sp2_step_report report={0};
        if (sp3_character_move(world,&h,&velocity,i==0?jump:0,state)!=SP2_OK || state->overflow
            || sp3_step(world,1,&report)!=SP2_OK || report.overflow || report.update_errors) return 0;
    }
    return 1;
}
static int slope_case(float angle,int walkable) {
    sp3_world *w=NULL;const sp3_config cfg={16,0,512,{0,-9.81f,0}};
    CHECK(sp3_create(&cfg,&w)==SP2_OK);
    CHECK(box(w,(sp3_vec){0,-.5f,0},(sp3_vec){10,.5f,4},0,0).world);
    const float h=3*sinf(angle)-.15f*cosf(angle);
    CHECK(box(w,(sp3_vec){3,h,0},(sp3_vec){3,.15f,3},angle,0).world);
    const sp3_character_desc d={{-1,.02f,0},.3f,.5f,.7853982f,0,.4f,70,100};
    sp2_handle p;sp3_character_state state={0};
    CHECK(sp3_character_create(w,&d,&p)==SP2_OK);
    CHECK(drive(w,p,(sp3_vec){2,0,0},0,150,&state));
    printf("slope %.2f feet %.3f %.3f ground %u\n",angle,state.feet.x,state.feet.y,state.ground_state);
    if (walkable) CHECK(state.feet.x>2.5f && state.feet.y>.7f && state.ground_state==SP3_ON_GROUND);
    else CHECK(state.feet.x<1.6f && state.feet.y<.3f);
    sp3_destroy(w);return 0;
}
int main(void) {
    sp3_world *w=NULL,*other=NULL;
    sp3_config cfg={64,0,2048,{0,-9.81f,0}};
    CHECK(sp3_create(&cfg,&w)==SP2_OK && sp3_create(&cfg,&other)==SP2_OK);
    sp2_handle floor=box(w,(sp3_vec){0,-.5f,0},(sp3_vec){10,.5f,8},0,0);
    sp2_handle stair=box(w,(sp3_vec){2,.125f,0},(sp3_vec){.75f,.125f,2},0,0);
    sp2_handle wall=box(w,(sp3_vec){5,1.5f,0},(sp3_vec){.15f,1.5f,3},0,0);
    sp2_handle sensor=box(w,(sp3_vec){.75f,1,0},(sp3_vec){.1f,1,2},0,1);
    CHECK(floor.world && stair.world && wall.world && sensor.world);
    sp3_character_desc d={{0,.05f,0},.3f,.5f,.7853982f,.4f,.4f,70,100};
    sp2_handle player,foreign;
    CHECK(sp3_character_create(w,&d,&player)==SP2_OK && sp3_character_create(other,&d,&foreign)==SP2_OK);
    sp3_character_state state={0};
    CHECK(sp3_character_state_read(w,&foreign,&state)==SP2_STALE);
    sp3_character_desc invalid=d; invalid.radius=-1;
    CHECK(sp3_character_create(w,&invalid,&foreign)==SP2_ARGUMENT);
    CHECK(drive(w,player,(sp3_vec){0,0,0},0,10,&state));
    CHECK(state.ground_state==SP3_ON_GROUND && state.ground_body.slot==floor.slot && fabsf(state.feet.y)<.06f);
    CHECK(drive(w,player,(sp3_vec){2,0,0},0,65,&state));
    printf("stair feet %.3f %.3f ground %u\n",state.feet.x,state.feet.y,state.ground_state);
    CHECK(state.feet.x>1.8f && state.feet.x<2.6f && state.feet.y>.18f && state.feet.y<.35f && state.ground_state==SP3_ON_GROUND);
    CHECK(drive(w,player,(sp3_vec){2,0,0},0,180,&state));
    CHECK(state.feet.x>4.0f && state.feet.x<4.7f && state.feet.y<.1f);
    CHECK(drive(w,player,(sp3_vec){0,0,0},5,8,&state));
    CHECK(state.feet.y>.35f && state.ground_state!=SP3_ON_GROUND);
    CHECK(drive(w,player,(sp3_vec){0,0,0},0,80,&state));
    CHECK(state.ground_state==SP3_ON_GROUND && state.feet.y<.08f);
    const sp3_vec reset={-2,.01f,3};
    CHECK(sp3_character_teleport(w,&player,&reset)==SP2_OK);
    CHECK(sp3_character_state_read(w,&player,&state)==SP2_OK && fabsf(state.feet.x+2)<.01f && fabsf(state.feet.z-3)<.01f);
    CHECK(state.velocity.y==0);
    CHECK(sp3_character_remove(w,&player)==SP2_OK && sp3_character_remove(w,&player)==SP2_STALE);
    CHECK(sp3_character_state_read(w,&player,&state)==SP2_STALE);
    sp2_handle replacement;
    CHECK(sp3_character_create(w,&d,&replacement)==SP2_OK && (replacement.slot!=player.slot || replacement.generation!=player.generation));
    // Removing supporting ground before the next character Move cannot grant a stale jump.
    CHECK(drive(w,replacement,(sp3_vec){0,0,0},0,10,&state) && state.ground_state==SP3_ON_GROUND);
    CHECK(sp3_remove(w,&floor)==SP2_OK);
    CHECK(drive(w,replacement,(sp3_vec){0,0,0},5,1,&state));
    CHECK(state.velocity.y<=0 && state.ground_state!=SP3_ON_GROUND);
    sp3_destroy(w);sp3_destroy(other);
    CHECK(slope_case(.35f,1)==0);CHECK(slope_case(1.05f,0)==0);
    return 0;
}
