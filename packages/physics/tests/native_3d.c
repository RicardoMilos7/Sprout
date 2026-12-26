#include "world3d.h"
#include <math.h>
#include <stdio.h>
#include <string.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "line %d: %s\n", __LINE__, #x); return 1; } } while (0)
_Static_assert(sizeof(sp3_body_desc) == 104, "3D descriptor stride");
_Static_assert(sizeof(sp3_body_state) == 60, "3D state stride");
_Static_assert(sizeof(sp3_contact) == 72, "3D copied event stride");
_Static_assert(sizeof(sp3_hit) == 48, "3D hit stride");

static sp3_body_desc body(sp3_vec p,sp3_vec size,uint32_t shape,uint32_t motion) {
    sp3_body_desc d = {0};
    d.position=p; d.half_extents=size; d.rotation.w=1.0f;
    d.shape=shape; d.motion=motion; d.mass=1.0f; d.friction=0.5f;
    d.gravity_scale=1; d.allow_sleep=1;
    return d;
}
int main(void) {
    sp2_world *plane = NULL;
    const sp2_config plane_cfg={8,0,64,0,-9.81f};
    CHECK(sp2_create(&plane_cfg,&plane)==SP2_OK);
    sp3_world *w=NULL,*other=NULL;
    const sp3_config cfg={64,16,2048,{0,-9.81f,0}};
    CHECK(sp3_create(&cfg,&w)==SP2_OK && sp3_create(&cfg,&other)==SP2_OK);
    const sp3_body_desc floor=body((sp3_vec){0,-.5f,0},(sp3_vec){8,.5f,8},SP3_BOX,SP2_STATIC);
    const sp3_body_desc drop=body((sp3_vec){0,4,3},(sp3_vec){.4f,.4f,.4f},SP3_SPHERE,SP2_DYNAMIC);
    sp2_handle ground,ball,foreign;
    CHECK(sp3_spawn(w,&floor,&ground)==SP2_OK && sp3_spawn(w,&drop,&ball)==SP2_OK && sp3_spawn(other,&drop,&foreign)==SP2_OK);
    CHECK(ball.world != foreign.world);
    sp2_body_desc plane_desc={0};
    plane_desc.half_x=plane_desc.half_y=.5f;plane_desc.density=1;plane_desc.gravity_scale=1;
    sp2_handle flat;
    CHECK(sp2_spawn(plane,&plane_desc,&flat)==SP2_OK);
    CHECK(sp3_remove(w,&flat)==SP2_STALE && sp3_remove(w,&foreign)==SP2_STALE);
    sp3_body_desc invalid=drop; invalid.rotation.w=0;
    sp2_handle unchanged=ball;
    CHECK(sp3_spawn(w,&invalid,&unchanged)==SP2_ARGUMENT && memcmp(&unchanged,&ball,sizeof(ball))==0);
    sp2_step_report report={0};
    int began=0;
    for (unsigned i=0;i<20;++i) {
        CHECK(sp3_step(w,16,&report)==SP2_OK && !report.overflow && !report.update_errors);
        sp3_contact events[2048]; uint32_t count=0;
        CHECK(sp3_contacts(w,0,events,2048,&count)==SP2_OK && count==report.contacts);
        for (uint32_t j=0;j<count;++j) if (events[j].phase==SP2_BEGIN && !events[j].sensor) began=1;
    }
    CHECK(began);
    sp3_body_state state={0};
    CHECK(sp3_states(w,&ball,&state,1)==SP2_OK);
    CHECK(fabsf(state.position.y-.4f)<.06f && fabsf(state.position.z-3)<.03f && !state.active);
    // Full-buffer transaction: the second, foreign handle must not change even the first output.
    sp2_handle batch[]={ball,foreign};sp3_body_state untouched[2];unsigned char before[sizeof(untouched)];
    memset(untouched,0x6a,sizeof(untouched));memcpy(before,untouched,sizeof(before));
    CHECK(sp3_states(w,batch,untouched,2)==SP2_STALE && memcmp(before,untouched,sizeof(before))==0);
    // Ray down an independent Z lane, exclude the foreground body.
    const sp3_vec origin={0,6,3},delta={0,-10,0}; sp3_hit hit={0};uint32_t found=0;
    CHECK(sp3_cast(w,&origin,&delta,0,0,NULL,&hit,&found)==SP2_OK && found && hit.body.slot==ball.slot && hit.normal.y>.9f);
    CHECK(sp3_cast(w,&origin,&delta,.25f,0,&ball,&hit,&found)==SP2_OK && found && hit.body.slot==ground.slot);
    // Angular impulse changes the orientation on unrestricted axes.
    sp3_body_desc free_box=body((sp3_vec){0,10,0},(sp3_vec){.5f,.5f,.5f},SP3_BOX,SP2_DYNAMIC);
    free_box.mass=2;free_box.gravity_scale=0;free_box.allow_sleep=0;
    sp2_handle spin;
    CHECK(sp3_spawn(w,&free_box,&spin)==SP2_OK);
    const sp3_vec push={0,0,4},point={0,10.5f,0};
    CHECK(sp3_impulse(w,&spin,&push,&point)==SP2_OK);
    CHECK(sp3_states(w,&spin,&state,1)==SP2_OK && fabsf(state.linear_velocity.z-2)<.01f && fabsf(state.angular_velocity.x)>1);
    CHECK(sp3_step(w,12,&report)==SP2_OK && !report.update_errors && !report.overflow);
    CHECK(sp3_states(w,&spin,&state,1)==SP2_OK && state.position.z>.2f && fabsf(state.rotation.x)>.05f);
    // Real fixed constraint and automatic joint retirement on body removal.
    sp3_joint_desc joint={0};joint.a=ground;joint.b=spin;joint.kind=SP3_FIXED;
    sp2_handle link;
    CHECK(sp3_joint_create(w,&joint,&link)==SP2_OK);
    CHECK(sp3_remove(w,&spin)==SP2_OK && sp3_joint_remove(w,&link)==SP2_STALE);
    CHECK(sp3_states(w,&spin,&state,1)==SP2_STALE);
    sp3_destroy(w);
    // Global type/allocator registry remains alive for the other dimension and world.
    CHECK(sp2_step(plane,1,&report)==SP2_OK && sp3_step(other,1,&report)==SP2_OK);
    sp2_destroy(plane);sp3_destroy(other);
    return 0;
}
