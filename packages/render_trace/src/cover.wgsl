// Coverage of the standard material at a candidate triangle intersection.
// Texture color is sRGB, alpha is linear. Coordinates follow the same wrap
// and nearest/bilinear rules as raster material maps at level zero.
struct Coat { base:vec4f, glow:vec3f, metallic:f32, roughness:f32, texel:u32, size:vec2u, rules:vec4u, uv_matrix:vec4f, uv_extra:vec4f }
@group(0) @binding(4) var<storage,read> coats:array<Coat>;
@group(0) @binding(6) var<storage,read> texels:array<u32>;
fn wrap_ray(i:i32,n:i32,mode:u32)->i32 {
    if mode==1u{return ((i%n)+n)%n;}
    if mode==2u {let m=2*n;let p=((i%m)+m)%m;return select(p,m-p-1,p>=n);}
    return clamp(i,0,n-1);
}
fn ray_texel(c:Coat,x:i32,y:i32)->vec4f {
    let n=vec2i(c.size);
    let at=vec2u(u32(wrap_ray(x,n.x,c.rules.z&3u)),u32(wrap_ray(y,n.y,(c.rules.z>>2u)&3u)));
    let t=unpack4x8unorm(texels[c.texel+at.y*c.size.x+at.x]);
    return vec4f(select(pow((t.rgb+0.055)/1.055,vec3f(2.4)),t.rgb/12.92,t.rgb<=vec3f(0.04045)),t.a);
}
fn ray_picture(c:Coat,uv:vec2f)->vec4f {
    if c.size.x==0u || c.size.y==0u{return vec4f(1);}
    let mapped=vec2f(dot(c.uv_matrix.xy,uv),dot(c.uv_matrix.zw,uv))+c.uv_extra.xy;
    if c.rules.w==0u {
        let i=vec2i(floor(mapped*vec2f(c.size)));
        return ray_texel(c,i.x,i.y);
    }
    let p=mapped*vec2f(c.size)-0.5;
    let i=vec2i(floor(p));let f=fract(p);
    return mix(mix(ray_texel(c,i.x,i.y),ray_texel(c,i.x+1,i.y),f.x),
               mix(ray_texel(c,i.x,i.y+1),ray_texel(c,i.x+1,i.y+1),f.x),f.y);
}
fn triangle_uv(t:Tri,at:vec2f)->vec2f {
    return unpack2x16float(t.uv.x)*(1.0-at.x-at.y)+unpack2x16float(t.uv.y)*at.x+unpack2x16float(t.uv.z)*at.y;
}
// A stable independent hash per place and original triangle. Sampling alpha
// this way does not depend on the order in which either traversal visits its
// candidates or consume random numbers for rejected triangles.
fn blend_chance(place:u32,number:u32,chance_seed:u32)->f32 {
    var h=chance_seed^(places[place].number*0x9e3779b9u)^(number*0x85ebca6bu);
    h=(h^(h>>16u))*0x7feb352du;
    h=(h^(h>>15u))*0x846ca68bu;
    h=h^(h>>16u);
    return f32(h>>8u)*(1.0/16777216.0);
}
fn covered(place:u32,index:u32,at:vec2f,blend:bool,chance_seed:u32)->bool {
    let c=coats[places[place].paint];
    if c.rules.x==0u{return true;}
    if c.rules.x==2u && !blend{return false;}
    let t=tris[index];
    let alpha=clamp(c.base.a*dot(t.alpha,vec3f(1.0-at.x-at.y,at.x,at.y))*ray_picture(c,triangle_uv(t,at)).a,0.0,1.0);
    if c.rules.x==2u{return blend_chance(place,t.number,chance_seed)<alpha;}
    return alpha>=bitcast<f32>(c.rules.y);
}
