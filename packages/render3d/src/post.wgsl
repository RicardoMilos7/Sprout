// HDR post chain, appended to STAGE_A_WGSL so both presentation paths share
// one set of tone curves and one sRGB encoder. Everything before fs_post is
// linear Rec.709; only fs_post writes display-encoded values.
struct PostParams {
    view:vec4f,  // x: exposure, y: tone curve, z: bloom weight, w: reserved
    clear:vec4f, // straight display-encoded background
    bloom:vec4f, // x: threshold, y: knee
};
@group(0) @binding(0) var post_src:texture_2d<f32>;
@group(0) @binding(1) var post_samp:sampler;
@group(0) @binding(2) var<uniform> post:PostParams;
@group(0) @binding(3) var post_glow:texture_2d<f32>;
struct PostVertex { @builtin(position) pos:vec4f, @location(0) uv:vec2f };
@vertex fn vs_post(@builtin(vertex_index) i:u32)->PostVertex {
    let p=array<vec2f,3>(vec2f(-1,-1),vec2f(3,-1),vec2f(-1,3))[i];
    return PostVertex(vec4f(p,0.0,1.0),p*vec2f(0.5,-0.5)+vec2f(0.5));
}
fn post_tap(uv:vec2f)->vec3f { return textureSampleLevel(post_src,post_samp,uv,0.0).rgb; }

// Exposed radiance above the threshold, with a quadratic knee. Weighting each
// tap by its own brightness stops one hot pixel from flickering a whole tile.
@fragment fn fs_bloom_first(v:PostVertex)->@location(0) vec4f {
    let px=1.0/vec2f(textureDimensions(post_src));
    var sum=vec3f(0.0);var total=0.0;
    for(var i=0u;i<4u;i++){
        let corner=vec2f(select(-1.0,1.0,(i&1u)==1u),select(-1.0,1.0,i>1u));
        let c=clamp(post_tap(v.uv+corner*px)*post.view.x,vec3f(0.0),vec3f(MAX_RADIANCE));
        let peak=max(c.r,max(c.g,c.b));
        let k=post.bloom.y;
        var soft=clamp(peak-post.bloom.x+k,0.0,2.0*k);
        soft=soft*soft/(4.0*k+1e-4);
        let kept=c*(max(soft,peak-post.bloom.x)/max(peak,1e-4));
        let w=1.0/(1.0+peak);
        sum+=kept*w;total+=w;
    }
    return vec4f(sum/total,1.0);
}
@fragment fn fs_bloom_down(v:PostVertex)->@location(0) vec4f {
    let px=1.0/vec2f(textureDimensions(post_src));
    let c=post_tap(v.uv+vec2f(-px.x,-px.y))+post_tap(v.uv+vec2f(px.x,-px.y))
        +post_tap(v.uv+vec2f(-px.x,px.y))+post_tap(v.uv+px);
    return vec4f(c*0.25,1.0);
}
// 3x3 tent, added onto the next finer level by the blend state.
@fragment fn fs_bloom_up(v:PostVertex)->@location(0) vec4f {
    let px=1.0/vec2f(textureDimensions(post_src));
    var c=vec3f(0.0);
    for(var y=-1;y<=1;y++){for(var x=-1;x<=1;x++){
        c+=post_tap(v.uv+vec2f(f32(x),f32(y))*px)*f32((2-abs(x))*(2-abs(y)));
    }}
    return vec4f(c/16.0,0.0);
}
fn post_curve(c:vec3f)->vec3f { return tone_curve(clamp(c,vec3f(0.0),vec3f(MAX_RADIANCE)),u32(max(post.view.y,0.0))); }
fn post_decode(c:vec3f)->vec3f { return select(pow((c+0.055)/1.055,vec3f(2.4)),c/12.92,c<=vec3f(0.04045)); }
// The scene is premultiplied linear radiance over nothing: its alpha says how
// much of the background colour, which is already display encoded, still shows.
@fragment fn fs_post(v:PostVertex)->@location(0) vec4f {
    let s=textureLoad(post_src,vec2i(v.pos.xy),0);
    let a=clamp(s.a,0.0,1.0);
    var light=vec3f(0.0);
    if a>0.0 {light=max(s.rgb,vec3f(0.0))/a*post.view.x;}
    var glow=vec3f(0.0);
    if post.view.z>0.0 {glow=textureSampleLevel(post_glow,post_samp,v.uv,0.0).rgb*post.view.z;}
    let front=encode_display_color(post_curve(light+glow));
    // Without glow the background keeps its exact bytes.
    var back=post.clear.rgb;
    if any(glow>vec3f(0.0)) {back=encode_display_color(post_decode(back)+post_curve(glow));}
    let under=post.clear.a*(1.0-a);
    return vec4f(front*a+back*under,a+under);
}
