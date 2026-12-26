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
static int mesh_case(void) {
    sp3_world *w=NULL;const sp3_config cfg={32,0,2048,{0,-9.81f,0}};
    CHECK(sp3_create(&cfg,&w)==SP2_OK);
    const sp3_mesh_desc d={{0,0,0},{0,0,0,1},.5f,0,0};
    sp3_vec vertices[]={{-5,0,-5},{-5,0,5},{5,0,5},{5,0,-5}};
    sp3_triangle triangles[]={{0,1,2},{0,2,3}};
    sp2_handle mesh={0};
    CHECK(sp3_spawn_mesh(w,&d,vertices,4,triangles,2,&mesh)==SP2_OK);
    sp2_handle untouched=mesh;sp3_triangle invalid={0,1,4};
    CHECK(sp3_spawn_mesh(w,&d,vertices,4,&invalid,1,&untouched)==SP2_ARGUMENT && memcmp(&untouched,&mesh,sizeof(mesh))==0);
    invalid.c=1;
    CHECK(sp3_spawn_mesh(w,&d,vertices,4,&invalid,1,&untouched)==SP2_ARGUMENT);
    // Native geometry must own its copies, not reference these caller arrays.
    for (unsigned i=0;i<4;++i) vertices[i].y=100;
    const sp3_vec origin={0,3,0},delta={0,-6,0};sp3_hit hit={0};uint32_t found=0;
    CHECK(sp3_cast(w,&origin,&delta,0,0,NULL,&hit,&found)==SP2_OK && found && hit.body.slot==mesh.slot);
    CHECK(fabsf(hit.point.y)<.001f && hit.normal.y>.9f);
    const sp3_vec lo={-6,-1,-6},hi={6,1,6};uint32_t needed=0;
    CHECK(sp3_debug_triangles(w,&mesh,1,&lo,&hi,NULL,0,&needed)==SP2_OK && needed==2);
    sp3_debug_triangle debug[2];memset(debug,0x6a,sizeof(debug));unsigned char debug_before[sizeof(debug)];memcpy(debug_before,debug,sizeof(debug));
    CHECK(sp3_debug_triangles(w,&mesh,1,&lo,&hi,debug,1,&needed)==SP2_LIMIT && needed==2 && memcmp(debug_before,debug,sizeof(debug))==0);
    CHECK(sp3_debug_triangles(w,&mesh,1,&lo,&hi,debug,2,&needed)==SP2_OK && needed==2);
    for (unsigned i=0;i<2;++i) CHECK(fabsf(debug[i].a.y)<.001f && fabsf(debug[i].b.y)<.001f && fabsf(debug[i].c.y)<.001f && debug[i].body.slot==mesh.slot);

    const sp3_body_desc dball=body((sp3_vec){-2,3,2},(sp3_vec){.4f,.4f,.4f},SP3_SPHERE,SP2_DYNAMIC);
    sp2_handle ball;CHECK(sp3_spawn(w,&dball,&ball)==SP2_OK);
    const sp3_character_desc dc={{-2,.01f,-2},.3f,.5f,.7853982f,.4f,.4f,70,100};
    sp2_handle actor;CHECK(sp3_character_create(w,&dc,&actor)==SP2_OK);
    const sp3_vec wish={1,0,1};sp3_character_state state={0};sp2_step_report report={0};
    for (unsigned i=0;i<240;++i) {
        CHECK(sp3_character_move(w,&actor,&wish,0,&state)==SP2_OK && !state.overflow);
        CHECK(sp3_step(w,1,&report)==SP2_OK && !report.overflow && !report.update_errors);
    }
    CHECK(state.feet.x>1.8f && state.feet.z>1.8f && fabsf(state.feet.y)<.05f && state.ground_state==SP3_ON_GROUND);
    sp3_body_state settled;CHECK(sp3_states(w,&ball,&settled,1)==SP2_OK && fabsf(settled.position.y-.4f)<.06f);
    CHECK(sp3_remove(w,&mesh)==SP2_OK && sp3_states(w,&mesh,&settled,1)==SP2_STALE);
    CHECK(sp3_character_move(w,&actor,&wish,5,&state)==SP2_OK && state.velocity.y<=0);
    CHECK(sp3_step(w,1,&report)==SP2_OK && !report.update_errors);
    sp3_destroy(w);return 0;
}
static int batch_case3(void) {
    sp3_world *w=NULL;const sp3_config cfg={4,0,64,{0,0,0}};
    CHECK(sp3_create(&cfg,&w)==SP2_OK);
    sp3_body_desc descs[]={body((sp3_vec){1,2,3},(sp3_vec){.2f,.2f,.2f},SP3_BOX,SP2_DYNAMIC),
        body((sp3_vec){4,5,6},(sp3_vec){.2f,.2f,.2f},SP3_SPHERE,SP2_STATIC),
        body((sp3_vec){7,8,9},(sp3_vec){.2f,.3f,.2f},SP3_CAPSULE,SP2_KINEMATIC),
        body((sp3_vec){10,11,12},(sp3_vec){.2f,.2f,.2f},SP3_SPHERE,SP2_DYNAMIC)};
    sp2_handle out[4],original;memset(out,0x55,sizeof(out));unsigned char before[sizeof(out)];memcpy(before,out,sizeof(out));
    descs[3].rotation.w=0;
    CHECK(sp3_spawn_batch(w,descs,4,out)==SP2_ARGUMENT && memcmp(before,out,sizeof(out))==0);
    descs[3].rotation.w=1;
    CHECK(sp3_spawn(w,&descs[0],&original)==SP2_OK);
    CHECK(sp3_spawn_batch(w,descs,4,out)==SP2_LIMIT && memcmp(before,out,sizeof(out))==0);
    CHECK(sp3_spawn_batch(w,descs+1,3,out)==SP2_OK);
    sp3_body_state states[3];CHECK(sp3_states(w,out,states,3)==SP2_OK);
    for (unsigned j=0;j<3;++j) CHECK(states[j].position.x==descs[j+1].position.x && states[j].position.y==descs[j+1].position.y && states[j].position.z==descs[j+1].position.z);
    CHECK(!states[0].active && states[1].active && states[2].active);
    CHECK(sp3_remove(w,&out[0])==SP2_OK);
    CHECK(sp3_spawn_batch(w,descs,1,out+3)==SP2_LIMIT);
    sp2_step_report report={0};CHECK(sp3_step(w,1,&report)==SP2_OK && !report.update_errors);
    CHECK(sp3_spawn_batch(w,descs,1,out+3)==SP2_OK);
    CHECK(sp3_states(w,out,states,3)==SP2_STALE);
    CHECK(sp3_spawn_batch(w,NULL,0,NULL)==SP2_OK);
    sp3_destroy(w);return 0;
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
    CHECK(mesh_case()==0);CHECK(batch_case3()==0);
    return 0;
}
