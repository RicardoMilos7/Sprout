// Temporal reconstruction at any size: drawn small and jittered, shown large.
// Two passes a frame: fs_record decides for each pixel how much of the last
// picture still holds, fs_resolve mixes that with the samples of this frame.
// Color is linear radiance with premultiplied coverage in alpha.
struct Params {
    size:vec4f,    // drawn width and height, shown width and height
    frame:vec4f,   // xy: jitter in drawn pixels, z: start over, w: exposure
    tune:vec4f,    // x: frames remembered, y: box width, z: depth tolerance, w: thin-line memory
    lens:vec4f,    // 1/distance = x + y*depth; z: orthographic; w: frames a thin line is kept
    back:mat4x4f,  // this frame's stable NDC to last frame's clip, over this frame's w
    grain:vec4f,   // x: how fast a sample counts less with its distance, y: frames remembered of what moves
}
@group(0) @binding(0) var color:texture_2d<f32>;
@group(0) @binding(1) var flow:texture_2d<f32>;
@group(0) @binding(2) var depth:texture_depth_2d;
@group(0) @binding(3) var history:texture_2d<f32>;
@group(0) @binding(4) var record:texture_2d<f32>;
@group(0) @binding(5) var<uniform> cfg:Params;
const STEP:f32=1.0/32767.0;

@vertex fn vs(@builtin(vertex_index) i:u32)->@builtin(position) vec4f {
    let p=array<vec2f,3>(vec2f(-1,-1),vec2f(3,-1),vec2f(-1,3));
    return vec4f(p[i],0,1);
}
fn span(d:f32)->f32 {
    if cfg.lens.z>0.5 {return 1.0+20.0*d;}
    return 1.0/max(cfg.lens.x+cfg.lens.y*d,1e-7);
}
fn drawn_at(p:vec2i)->vec2i {return clamp(p,vec2i(0),vec2i(cfg.size.xy)-vec2i(1));}

struct Motion {
    before:vec2f,  // where this surface was shown last frame, 0..1
    near:f32,      // distance of the nearest surface around here
    expected:f32,  // and what it was last frame
    still:bool,    // only the camera moved it, if anything
}
// The nearest of nine surfaces leads: the soft rim of an object moves with it.
fn motion_at(out_px:vec2f)->Motion {
    let uv=out_px/cfg.size.zw;
    let base=vec2i(floor(uv*cfg.size.xy+cfg.frame.xy));
    var best=1.0;var lead=drawn_at(base);
    for(var y=-1;y<=1;y++){for(var x=-1;x<=1;x++){
        let at=drawn_at(base+vec2i(x,y));let d=textureLoad(depth,at,0);
        if d<best {best=d;lead=at;}
    }}
    let stable=(vec2f(lead)+0.5-cfg.frame.xy)/cfg.size.xy;
    let then=cfg.back*vec4f(stable.x*2.0-1.0,1.0-stable.y*2.0,best,1.0);
    var m:Motion;
    m.near=span(best);m.expected=m.near;m.still=true;
    var shift=vec2f(8.0);
    if then.w>1e-6 {
        shift=stable-(then.xy/then.w*vec2f(0.5,-0.5)+0.5);
        if cfg.lens.z>0.5 {m.expected=span(clamp(then.z,0.0,1.0));} else {m.expected=m.near*then.w;}
    }
    // The stored motion is rounded to 1/32767 of the picture. Where it agrees
    // with the camera alone, the camera's own value is exact.
    let codes=vec4u(round(255.0*textureLoad(flow,lead,0)));
    let pair=vec2u(codes.x+256u*codes.y,codes.z+256u*codes.w);
    if all(pair!=vec2u(0u)) {
        let own=(vec2f(pair)-32768.0)*STEP;
        if any(abs(own-shift)>vec2f(1.5*STEP)) {shift=own;m.still=false;m.expected=m.near;}
    }
    m.before=uv-shift;
    return m;
}
// Samples count by their distance in shown pixels. Without history the kernel
// widens to drawn pixels, so the first frame is soft instead of blocky.
fn weight_of(out_px:vec2f,at:vec2i,remembered:f32)->f32 {
    let ratio=cfg.size.zw/cfg.size.xy;
    let center=(vec2f(at)+0.5-cfg.frame.xy)*ratio;
    let d=(center-out_px)/mix(ratio,vec2f(1.0),clamp(remembered*0.5,0.0,1.0));
    return exp(-cfg.grain.x*dot(d,d));
}
fn peak(v:vec3f)->f32 {return max(v.r,max(v.g,v.b));}
// Work happens on x/(1+max): a hot pixel must not outvote its neighbours.
fn to_work(v:vec4f)->vec4f {
    let x=max(v.rgb,vec3f(0.0))*cfg.frame.w;let c=x/(1.0+peak(x));
    return vec4f(dot(c,vec3f(0.25,0.5,0.25)),(c.r-c.b)*0.5,dot(c,vec3f(-0.25,0.5,-0.25)),v.a);
}
fn from_work(v:vec4f)->vec4f {
    let c=max(vec3f(v.x+v.y-v.z,v.x+v.z,v.x-v.y-v.z),vec3f(0.0));
    return vec4f(min(c/((1.0-min(peak(c),0.9999))*cfg.frame.w),vec3f(65504.0)),clamp(v.a,0.0,1.0));
}

// A sample that differs from its surroundings on all four corners belongs to
// something thinner than two pixels. Its neighbours cannot vouch for it in the
// next frame, when the jitter may miss it.
fn is_thin(at:vec2i)->bool {
    let mid=to_work(textureLoad(color,at,0));
    var alike:array<bool,9>;
    var low=1e9;var high=-1e9;
    for(var i=0;i<9;i++){
        if i==4 {alike[4]=true;continue;}
        let v=to_work(textureLoad(color,drawn_at(at+vec2i(i%3-1,i/3-1)),0));
        let gap=max(abs(v.x-mid.x),max(max(abs(v.y-mid.y),abs(v.z-mid.z)),abs(v.w-mid.w)*0.5));
        alike[i]=gap<0.02+0.1*max(v.x,mid.x);
        if !alike[i] {low=min(low,v.x+v.w);high=max(high,v.x+v.w);}
    }
    let own=mid.x+mid.w;
    if own>=low && own<=high {return false;}
    return !((alike[0]&&alike[1]&&alike[3])||(alike[1]&&alike[2]&&alike[5])
        ||(alike[3]&&alike[6]&&alike[7])||(alike[5]&&alike[7]&&alike[8]));
}

// x: nearest distance, y: frames remembered, z: life of a thin line (negative
// on a moving object), w: weight of this frame's samples.
@fragment fn fs_record(@builtin(position) p:vec4f)->@location(0) vec4f {
    let m=motion_at(p.xy);
    let hit=drawn_at(vec2i(floor(p.xy/cfg.size.zw*cfg.size.xy+cfg.frame.xy)));
    var kept=0.0;var life=0.0;
    let shown=vec2i(cfg.size.zw);
    let was=vec2i(floor(m.before*cfg.size.zw));
    if cfg.frame.z<0.5 && all(was>=vec2i(0)) && all(was<shown) {
        let old=textureLoad(record,was,0);
        // Reading between pixels blurs a little each time, so what moves on the
        // screen is remembered for less long.
        let moved=length(m.before*cfg.size.zw-p.xy);
        kept=min(old.y+old.w,mix(cfg.tune.x,min(cfg.grain.y,cfg.tune.x),smoothstep(0.02,0.2,moved)));
        life=max(abs(old.z)-1.0/cfg.lens.w,0.0);
        var low=1e30;var high=0.0;
        for(var y=-1;y<=1;y++){for(var x=-1;x<=1;x++){
            let d=textureLoad(record,clamp(was+vec2i(x,y),vec2i(0),shown-vec2i(1)),0).x;
            low=min(low,d);high=max(high,d);
        }}
        let slack=cfg.tune.z*select(3.0,1.0,m.still);
        // Something in front has gone: what is here now was hidden.
        let bared=high<m.expected*(1.0-slack);
        // Something in front has come.
        let covered=low>m.expected*(1.0+slack);
        // A line that stands still and was missed by this frame's samples has
        // not gone.
        if covered || (bared && !(m.still && old.z>0.0 && life>0.0)) {kept=0.0;life=0.0;}
        if life==0.0 && kept==0.0 {life=0.0;}
    }
    if cfg.tune.w>0.0 && is_thin(hit) {life=1.0;}
    var sum=0.0;
    for(var y=-1;y<=1;y++){for(var x=-1;x<=1;x++){sum+=weight_of(p.xy,hit+vec2i(x,y),kept);}}
    return vec4f(m.near,kept,select(-life,life,m.still),sum);
}

fn cubic(t:f32)->vec4f {
    let a=t*t;let b=a*t;
    return vec4f(-0.5*b+a-0.5*t,1.5*b-2.5*a+1.0,-1.5*b+2.0*a+0.5*t,0.5*b-0.5*a);
}
fn history_at(uv:vec2f)->vec4f {
    let p=uv*cfg.size.zw-0.5;
    // An unmoved pixel must come back exactly: rounding would blur it slowly.
    let snapped=select(p,round(p),abs(p-round(p))<vec2f(0.002));
    let base=vec2i(floor(snapped));let f=snapped-floor(snapped);
    let last=vec2i(cfg.size.zw)-vec2i(1);
    if all(f==vec2f(0.0)) {return to_work(textureLoad(history,clamp(base,vec2i(0),last),0));}
    let wx=cubic(f.x);let wy=cubic(f.y);
    var sum=vec4f(0.0);var low=vec4f(1e9);var high=vec4f(-1e9);
    for(var y=0;y<4;y++){for(var x=0;x<4;x++){
        let v=to_work(textureLoad(history,clamp(base+vec2i(x-1,y-1),vec2i(0),last),0));
        sum+=v*wx[x]*wy[y];
        if x>0 && x<3 && y>0 && y<3 {low=min(low,v);high=max(high,v);}
    }}
    let room=(high-low)*0.25;return clamp(sum,low-room,high+room);
}

@fragment fn fs_resolve(@builtin(position) p:vec4f)->@location(0) vec4f {
    let note=textureLoad(record,vec2i(p.xy),0);
    let hit=drawn_at(vec2i(floor(p.xy/cfg.size.zw*cfg.size.xy+cfg.frame.xy)));
    var now=vec4f(0.0);var total=0.0;var first=vec4f(0.0);var second=vec4f(0.0);
    for(var y=-1;y<=1;y++){for(var x=-1;x<=1;x++){
        let at=hit+vec2i(x,y);
        let v=to_work(textureLoad(color,drawn_at(at),0));
        let w=weight_of(p.xy,at,note.y);
        now+=v*w;total+=w;first+=v;second+=v*v;
    }}
    now/=max(total,1e-6);
    if note.y<=0.0 {return from_work(now);}
    let old=history_at(motion_at(p.xy).before);
    let mean=first/9.0;
    // Each channel on its own: along one line, a rounding error in a channel
    // without variance would pull the brightness in with it.
    let reach=sqrt(max(second/9.0-mean*mean,vec4f(0.0)))*cfg.tune.y+vec4f(0.002);
    let boxed=clamp(old,mean-reach,mean+reach);
    let trusted=mix(boxed,old,clamp(note.z*2.0,0.0,1.0)*cfg.tune.w);
    return from_work((trusted*note.y+now*total)/(note.y+total));
}
