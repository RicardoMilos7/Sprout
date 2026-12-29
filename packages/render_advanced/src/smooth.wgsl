// Anti-aliasing of one finished picture, without any history.
// It reads either display-encoded RGBA8 or linear RGBA16F radiance, whose
// edges are found and mixed after x/(1+max), as the eye will see them.
struct Params {
    exposure:f32,   // of radiance, or 0 for a display-encoded picture
    threshold:f32,  // contrast that makes an edge
    reach:f32,      // pixels followed along an edge, each way
    softness:f32,   // FXAA: how far single pixels are smoothed, 0..1
}
@group(0) @binding(0) var picture:texture_2d<f32>;
@group(0) @binding(1) var marks:texture_2d<f32>;
@group(0) @binding(2) var<uniform> cfg:Params;

@vertex fn vs(@builtin(vertex_index) i:u32)->@builtin(position) vec4f {
    let p=array<vec2f,3>(vec2f(-1,-1),vec2f(3,-1),vec2f(-1,3));
    return vec4f(p[i],0,1);
}
fn peak(v:vec3f)->f32 {return max(v.r,max(v.g,v.b));}
fn seen(at:vec2i)->vec4f {
    let v=textureLoad(picture,clamp(at,vec2i(0),vec2i(textureDimensions(picture))-vec2i(1)),0);
    if cfg.exposure<=0.0 {return v;}
    let x=max(v.rgb,vec3f(0.0))*cfg.exposure;
    // Close to display encoding, so one threshold serves both kinds.
    return vec4f(sqrt(x/(1.0+peak(x))),v.a);
}
fn unseen(v:vec4f)->vec4f {
    if cfg.exposure<=0.0 {return v;}
    let c=v.rgb*v.rgb;
    return vec4f(min(c/((1.0-min(peak(c),0.9999))*cfg.exposure),vec3f(65504.0)),v.a);
}
fn mixed(a:vec4f,b:vec4f,t:f32)->vec4f {
    // Light adds up, display codes do not.
    let c=mix(a.rgb*a.rgb,b.rgb*b.rgb,t);
    return vec4f(sqrt(max(c,vec3f(0.0))),mix(a.a,b.a,t));
}
fn luma(v:vec4f)->f32 {return dot(v.rgb,vec3f(0.299,0.587,0.114))+v.a*0.25;}
fn luma_at(at:vec2i)->f32 {return luma(seen(at));}

// FXAA after Lottes' quality variant: find the direction of the edge, walk to
// both of its ends, and take the picture a little to the side.
fn between(p:vec2f)->vec4f {
    let q=p-0.5;let b=vec2i(floor(q));let f=q-floor(q);
    return mixed(mixed(seen(b),seen(b+vec2i(1,0)),f.x),mixed(seen(b+vec2i(0,1)),seen(b+vec2i(1,1)),f.x),f.y);
}
@fragment fn fs_fxaa(@builtin(position) p:vec4f)->@location(0) vec4f {
    let at=vec2i(p.xy);let own=seen(at);
    let m=luma(own);let n=luma_at(at+vec2i(0,-1));let s=luma_at(at+vec2i(0,1));
    let w=luma_at(at+vec2i(-1,0));let e=luma_at(at+vec2i(1,0));
    let high=max(m,max(max(n,s),max(w,e)));let low=min(m,min(min(n,s),min(w,e)));
    let range=high-low;
    if range<max(cfg.threshold*0.5,high*cfg.threshold) {return textureLoad(picture,at,0);}
    let nw=luma_at(at+vec2i(-1,-1));let ne=luma_at(at+vec2i(1,-1));
    let sw=luma_at(at+vec2i(-1,1));let se=luma_at(at+vec2i(1,1));
    let level=abs(nw+sw-2.0*w)+2.0*abs(n+s-2.0*m)+abs(ne+se-2.0*e);
    let upright=abs(nw+ne-2.0*n)+2.0*abs(w+e-2.0*m)+abs(sw+se-2.0*s);
    let flat=level>=upright;
    let before=select(w,n,flat);let after=select(e,s,flat);
    let rise_a=abs(before-m);let rise_b=abs(after-m);
    let toward=select(1.0,-1.0,rise_a>=rise_b);
    let rise=max(rise_a,rise_b)*0.25;
    let middle=0.5*(m+select(after,before,rise_a>=rise_b));
    let side=select(vec2i(i32(toward),0),vec2i(0,i32(toward)),flat);
    let along=select(vec2i(0,1),vec2i(1,0),flat);
    var ends=vec2f(cfg.reach);var gaps=vec2f(0.0);
    for(var k=0;k<2;k++){
        let dir=along*(k*2-1);
        for(var i=1;i<=i32(cfg.reach);i++){
            let q=at+dir*i;
            let gap=0.5*(luma_at(q)+luma_at(q+side))-middle;
            gaps[k]=gap;
            if abs(gap)>=rise {ends[k]=f32(i);break;}
        }
    }
    let nearest=min(ends.x,ends.y);
    let gap=select(gaps.y,gaps.x,ends.x<ends.y);
    var shift=0.0;
    if (gap<0.0)!=(m<middle) {shift=0.5-nearest/(ends.x+ends.y);}
    let around=(2.0*(n+s+w+e)+nw+ne+sw+se)/12.0;
    let single=smoothstep(0.0,1.0,clamp(abs(around-m)/range,0.0,1.0));
    shift=max(shift,single*single*cfg.softness);
    return unseen(between(p.xy+vec2f(side)*shift));
}

// SMAA's method in three passes: edges, how much each pixel takes from across
// its edge, and the mix. The covered area is worked out here where the
// original reads it from a table; the patterns are the orthogonal ones.
fn contrast(a:vec4f,b:vec4f)->f32 {
    let d=abs(a-b);return max(max(d.r,d.g),max(d.b,d.a));
}
@fragment fn fs_edges(@builtin(position) p:vec4f)->@location(0) vec4f {
    let at=vec2i(p.xy);let c=seen(at);
    let left=seen(at+vec2i(-1,0));let top=seen(at+vec2i(0,-1));
    let d=vec2f(contrast(c,left),contrast(c,top));
    var edge=step(vec2f(cfg.threshold),d);
    if edge.x+edge.y==0.0 {return vec4f(0.0);}
    // An edge next to one twice as strong is part of its gradient.
    let right=contrast(c,seen(at+vec2i(1,0)));let bottom=contrast(c,seen(at+vec2i(0,1)));
    let beyond=vec2f(contrast(left,seen(at+vec2i(-2,0))),contrast(top,seen(at+vec2i(0,-2))));
    let most=max(max(max(d.x,right),max(d.y,bottom)),max(beyond.x,beyond.y));
    edge*=step(vec2f(0.5*most),d);
    return vec4f(edge,0.0,1.0);
}
fn mark(at:vec2i)->vec2f {
    let size=vec2i(textureDimensions(marks));
    if any(at<vec2i(0)) || any(at>=size) {return vec2f(0.0);}
    return textureLoad(marks,at,0).rg;
}
// Area under the line that falls from half a pixel at an end of the edge to
// nothing at its middle, within the pixel that starts `start` pixels away.
fn wedge(start:f32,half:f32)->f32 {
    let a=clamp(start,0.0,half);let b=clamp(start+1.0,0.0,half);
    return 0.5*((b-a)-(b*b-a*a)/(2.0*half));
}
// What the pixel takes from across the edge (x), and gives to it (y). `flat`
// is the edge above the pixel, else the one to its left.
fn shares(at:vec2i,flat:bool)->vec2f {
    let along=select(vec2i(0,1),vec2i(1,0),flat);
    let across=select(vec2i(-1,0),vec2i(0,-1),flat);
    let own=select(0u,1u,flat);let other=1u-own;
    let far=i32(cfg.reach);
    // To the near end: the crossing edge is on this side of the pixel.
    var q=at;var near=0.0;var here=vec2f(0.0);
    for(var i=0;i<=far;i++){
        here=vec2f(mark(q)[other],mark(q+across)[other]);
        near=f32(i);
        if here.x+here.y>0.0 || i==far {break;}
        if mark(q-along)[own]==0.0 {break;}
        q-=along;
    }
    q=at;var ahead=0.0;var there=vec2f(0.0);
    for(var i=0;i<=far;i++){
        q+=along;
        there=vec2f(mark(q)[other],mark(q+across)[other]);
        ahead=f32(i);
        if there.x+there.y>0.0 || mark(q)[own]==0.0 {break;}
    }
    let half=(near+ahead+1.0)*0.5;
    var out=vec2f(0.0);
    let a=wedge(near,half);let b=wedge(ahead,half);
    if here.x!=here.y {out+=here*a;}
    if there.x!=there.y {out+=there*b;}
    return out;
}
@fragment fn fs_shares(@builtin(position) p:vec4f)->@location(0) vec4f {
    let at=vec2i(p.xy);let e=mark(at);
    var out=vec4f(0.0);
    if e.y>0.0 {out=vec4f(shares(at,true),out.zw);}
    if e.x>0.0 {out=vec4f(out.xy,shares(at,false));}
    return out;
}
@fragment fn fs_mix(@builtin(position) p:vec4f)->@location(0) vec4f {
    let at=vec2i(p.xy);let last=vec2i(textureDimensions(picture))-vec2i(1);
    let own=textureLoad(marks,at,0);
    var below=0.0;var right=0.0;
    if at.y<last.y {below=textureLoad(marks,at+vec2i(0,1),0).y;}
    if at.x<last.x {right=textureLoad(marks,at+vec2i(1,0),0).w;}
    // up, down, left, right
    let take=vec4f(own.x,below,own.z,right);
    let v=take.x+take.y;let h=take.z+take.w;
    if v+h<1e-4 {return textureLoad(picture,at,0);}
    var step=vec2i(0,1);var pair=take.xy;
    if max(take.z,take.w)>max(take.x,take.y) {step=vec2i(1,0);pair=take.zw;}
    let c=seen(at);let first=seen(at-step);let second=seen(at+step);
    let light=c.rgb*c.rgb*(1.0-pair.x-pair.y)+first.rgb*first.rgb*pair.x+second.rgb*second.rgb*pair.y;
    let a=c.a*(1.0-pair.x-pair.y)+first.a*pair.x+second.a*pair.y;
    return unseen(vec4f(sqrt(max(light,vec3f(0.0))),a));
}
