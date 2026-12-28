// Included after both concrete Jolt worlds are defined. Keep the actual
// CharacterVirtual movement, filtering and handle lifecycle identical in 2D/3D.
static_assert(sizeof(sp3_character_desc)==40 && sizeof(sp3_character_state)==72);
namespace sprout_jolt_detail {
bool valid_character(const sp3_character_desc &d) {
    return valid_vec(d.feet,100000) && between(d.radius,.05f,10) && between(d.half_cylinder,0,20)
        && between(d.max_slope_radians,0,pi*.499f) && between(d.step_up,0,5) && between(d.stick_down,0,5)
        && between(d.mass,.001f,100000) && between(d.max_strength,0,1000000);
}
template<class World> void refresh_character(World *world,JPH::CharacterVirtual &character) {
    const uint64_t pair=character.GetUserData();
    const Query3DFilter filter(false,JPH::BodyID(),uint32_t(pair>>32),uint32_t(pair));
    character.RefreshContacts(world->system.GetDefaultBroadPhaseLayerFilter(moving_layer),
        world->system.GetDefaultLayerFilter(moving_layer),filter,{},world->scratch);
    world->scratch.retain_peak();
}
template<class World> sp3_character_state read_character(World *world, const CharacterSlot &slot) {
    const auto &character=*slot.character;
    sp3_character_state out{};
    // GetGroundBodyID may be stale after remove; the native handle resolver
    // validates the current world/body sequence and never revives a retired ID.
    out.ground_body=world->handle(character.GetGroundBodyID());
    out.feet=plain3(character.GetPosition());
    out.velocity=plain3(character.GetLinearVelocity());
    out.effective_velocity=plain3(slot.effective_velocity);
    out.ground_normal=plain3(character.GetGroundNormal());
    if constexpr (World::planar) out.ground_normal.z=0;
    switch (character.GetGroundState()) {
        case JPH::CharacterVirtual::EGroundState::OnGround: out.ground_state=SP3_ON_GROUND; break;
        case JPH::CharacterVirtual::EGroundState::OnSteepGround: out.ground_state=SP3_STEEP; break;
        case JPH::CharacterVirtual::EGroundState::NotSupported: out.ground_state=SP3_UNSUPPORTED; break;
        case JPH::CharacterVirtual::EGroundState::InAir: out.ground_state=SP3_IN_AIR; break;
    }
    out.overflow=uint32_t(character.GetMaxHitsExceeded());
    return out;
}
}
namespace sprout_jolt_detail {
template<class World> int32_t character_create(World *world,const sp3_character_desc *desc,sp2_handle *out) {
    if (!world || !desc || !out || world->parallel_workers || !valid_character(*desc)) return SP2_ARGUMENT;
    if constexpr (World::planar) if (desc->feet.z != 0) return SP2_ARGUMENT;
    if (world->characters.empty()) {
        try {
            const auto count=std::min<size_t>(world->bodies.size(),256U);
            world->character_collisions.mCharacters.reserve(count);
            world->characters.resize(count);
        } catch (...) { return SP2_NATIVE; }
    }
    size_t i=0;
    while (i<world->characters.size() && (world->characters[i].character || world->characters[i].generation==UINT32_MAX)) ++i;
    if (i==world->characters.size() || world->next_character_id==JPH::CharacterID::cInvalidCharacterID) return SP2_LIMIT;
    const auto &d=*desc;
    try {
        JPH::CharacterVirtualSettings settings;
        // Identity is deterministic within one world and never recycled.
        settings.mID=JPH::CharacterID(world->next_character_id);
        if (d.half_cylinder>0) settings.mShape=new JPH::CapsuleShape(d.half_cylinder,d.radius);
        else settings.mShape=new JPH::SphereShape(d.radius);
        settings.mShapeOffset=JPH::Vec3(0,d.radius+d.half_cylinder,0);
        settings.mSupportingVolume=JPH::Plane(JPH::Vec3::sAxisY(),-d.radius);
        settings.mMaxSlopeAngle=d.max_slope_radians;
        settings.mMass=d.mass;settings.mMaxStrength=d.max_strength;
        // The pad must remain small relative to the smallest supported
        // character so the collision skin never consumes its radius.
        settings.mCharacterPadding=std::min(.02f,d.radius*.1f);
        JPH::Ref<JPH::CharacterVirtual> character=new JPH::CharacterVirtual(&settings,position3(d.feet),JPH::Quat::sIdentity(),(UINT64_C(1)<<32)|UINT32_MAX,&world->system);
        character->SetListener(&world->character_layers);
        character->SetCharacterVsCharacterCollision(&world->character_collisions);
        refresh_character(world,*character);
        world->character_collisions.Add(character);
        auto &slot=world->characters[i];
        slot.character=character;slot.step_up=d.step_up;slot.stick_down=d.stick_down;slot.effective_velocity=JPH::Vec3::sZero();
        ++slot.generation;++world->next_character_id;
        *out={world->registration.id,uint32_t(i),slot.generation};
        return SP2_OK;
    } catch (...) { return SP2_NATIVE; }
}
template<class World> int32_t character_remove(World *world,const sp2_handle *handle) {
    if (!world || !handle || world->parallel_workers) return SP2_ARGUMENT;
    auto *slot=world->character(*handle);if (!slot) return SP2_STALE;
    world->character_collisions.Remove(slot->character);slot->character=nullptr;
    return SP2_OK;
}
template<class World> int32_t character_state_read(World *world,const sp2_handle *handle,sp3_character_state *out) {
    if (!world || !handle || !out || world->parallel_workers) return SP2_ARGUMENT;
    auto *slot=world->character(*handle);if (!slot) return SP2_STALE;
    *out=read_character(world,*slot);
    return SP2_OK;
}
template<class World> int32_t character_move(World *world,const sp2_handle *handle,const sp3_vec *desired,float jump,float dt,sp3_character_state *out) {
    if (!world || !handle || !desired || !out || world->parallel_workers || !valid_vec(*desired,1000)
        || desired->y!=0 || (World::planar && desired->z != 0) || !between(dt,0.000001f,1.0f) || !between(jump,0,1000)) return SP2_ARGUMENT;
    auto *slot=world->character(*handle);if (!slot) return SP2_STALE;
    auto &character=*slot->character;
    // The coordinator refreshes contact support before using a possible old
    // ground body. A platform removed this tick cannot grant a stale jump.
    refresh_character(world,character);
    // Do not move or jump on a support query Jolt itself marked truncated.
    if (character.GetMaxHitsExceeded()) {
        slot->effective_velocity=JPH::Vec3::sZero();
        *out=read_character(world,*slot);return SP2_OK;
    }
    character.UpdateGroundVelocity();
    const auto old=character.GetPosition();
    const auto ground=character.GetGroundVelocity();
    const float vy=character.GetLinearVelocity().GetY();
    const auto gravity=world->system.GetGravity();
    auto velocity=JPH::Vec3(0,vy,0);
    const bool grounded=character.GetGroundState()==JPH::CharacterVirtual::EGroundState::OnGround && vy-ground.GetY()<.1f;
    if (grounded) velocity=ground+JPH::Vec3(0,jump,0);
    velocity+=gravity*dt+vector3(*desired);
    character.SetLinearVelocity(velocity);
    JPH::CharacterVirtual::ExtendedUpdateSettings update;
    update.mStickToFloorStepDown=JPH::Vec3(0,-slot->stick_down,0);
    update.mWalkStairsStepUp=JPH::Vec3(0,slot->step_up,0);
    const uint64_t pair=character.GetUserData();
    const Query3DFilter filter(false,JPH::BodyID(),uint32_t(pair>>32),uint32_t(pair));
    character.ExtendedUpdate(dt,gravity,update,world->system.GetDefaultBroadPhaseLayerFilter(moving_layer),
        world->system.GetDefaultLayerFilter(moving_layer),filter,{},world->scratch);
    world->scratch.retain_peak();
    if constexpr (World::planar) {
        // Geometry remains Jolt collision geometry. Constrain any numerical
        // off-plane component rather than exposing accumulated depth drift.
        auto p=character.GetPosition(); auto v=character.GetLinearVelocity();
        if (p.GetZ()!=0) { p.SetZ(0); character.SetPosition(p); }
        if (v.GetZ()!=0) { v.SetZ(0); character.SetLinearVelocity(v); }
    }
    slot->effective_velocity=JPH::Vec3(character.GetPosition()-old)/dt;
    *out=read_character(world,*slot);
    return SP2_OK;
}
template<class World> int32_t character_teleport(World *world,const sp2_handle *handle,const sp3_vec *feet) {
    if (!world || !handle || !feet || world->parallel_workers || !valid_vec(*feet,100000) || (World::planar && feet->z!=0)) return SP2_ARGUMENT;
    auto *slot=world->character(*handle);if (!slot) return SP2_STALE;
    slot->character->SetPosition(position3(*feet));slot->character->SetLinearVelocity(JPH::Vec3::sZero());
    slot->effective_velocity=JPH::Vec3::sZero();refresh_character(world,*slot->character);
    return SP2_OK;
}

template<class World> int32_t character_set_velocity(World *world,const sp2_handle *handle,const sp3_vec *velocity) {
    if (!world || !handle || !velocity || world->parallel_workers || !valid_vec(*velocity,1000) || (World::planar && velocity->z!=0)) return SP2_ARGUMENT;
    auto *slot=world->character(*handle);if (!slot) return SP2_STALE;
    slot->character->SetLinearVelocity(vector3(*velocity));
    return SP2_OK;
}
template<class World> int32_t character_set_filter(World *world,const sp2_handle *handle,uint32_t layers,uint32_t mask) {
    if (!world || !handle || world->parallel_workers) return SP2_ARGUMENT;
    auto *slot=world->character(*handle);if (!slot) return SP2_STALE;
    const uint64_t bits=(uint64_t(layers)<<32)|mask;
    if (slot->character->GetUserData()!=bits) {
        slot->character->SetUserData(bits);
        refresh_character(world,*slot->character);
    }
    return SP2_OK;
}
} // namespace sprout_jolt_detail
int32_t sp2_character_create(sp2_world *w,const sp3_character_desc *desc,sp2_handle *out) { return character_create(w,desc,out); }
int32_t sp2_character_remove(sp2_world *w,const sp2_handle *id) { return character_remove(w,id); }
int32_t sp2_character_state_read(sp2_world *w,const sp2_handle *id,sp3_character_state *out) { return character_state_read(w,id,out); }
int32_t sp2_character_teleport(sp2_world *w,const sp2_handle *id,const sp3_vec *feet) { return character_teleport(w,id,feet); }
int32_t sp2_character_set_velocity(sp2_world *w,const sp2_handle *id,const sp3_vec *velocity) { return character_set_velocity(w,id,velocity); }
int32_t sp2_character_set_filter(sp2_world *w,const sp2_handle *id,uint32_t layers,uint32_t mask) { return character_set_filter(w,id,layers,mask); }
int32_t sp2_character_move(sp2_world *w,const sp2_handle *id,const sp3_vec *wish,float jump,sp3_character_state *out) { return character_move(w,id,wish,jump,tick_seconds,out); }
int32_t sp2_character_move_seconds(sp2_world *w,const sp2_handle *id,const sp3_vec *wish,float jump,float dt,sp3_character_state *out) { return character_move(w,id,wish,jump,dt,out); }
int32_t sp3_character_create(sp3_world *w,const sp3_character_desc *desc,sp2_handle *out) { return character_create(w,desc,out); }
int32_t sp3_character_remove(sp3_world *w,const sp2_handle *id) { return character_remove(w,id); }
int32_t sp3_character_state_read(sp3_world *w,const sp2_handle *id,sp3_character_state *out) { return character_state_read(w,id,out); }
int32_t sp3_character_teleport(sp3_world *w,const sp2_handle *id,const sp3_vec *feet) { return character_teleport(w,id,feet); }
int32_t sp3_character_set_velocity(sp3_world *w,const sp2_handle *id,const sp3_vec *velocity) { return character_set_velocity(w,id,velocity); }
int32_t sp3_character_set_filter(sp3_world *w,const sp2_handle *id,uint32_t layers,uint32_t mask) { return character_set_filter(w,id,layers,mask); }
int32_t sp3_character_move(sp3_world *w,const sp2_handle *id,const sp3_vec *wish,float jump,sp3_character_state *out) { return character_move(w,id,wish,jump,tick_seconds,out); }
int32_t sp3_character_move_seconds(sp3_world *w,const sp2_handle *id,const sp3_vec *wish,float jump,float dt,sp3_character_state *out) { return character_move(w,id,wish,jump,dt,out); }
