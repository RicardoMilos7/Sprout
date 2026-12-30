// Rings that run over a surface and give off light.
struct Values {
    ring_color: vec3f, // = 1 0.55 0.15
    rings: f32, // = 5
    speed: f32, // = 1
}
var<uniform> values: Values;

fn paint(at: Surface) -> Paint {
    var out = painted(at);
    let far = length(at.uv - 0.5);
    let ring = smoothstep(0.75, 1.0, sin((far * values.rings - at.time * values.speed) * 6.2831853) * 0.5 + 0.5);
    out.color = vec4f(mix(at.color.rgb, values.ring_color, ring), 1.0);
    out.glow = values.ring_color * ring * 1.5;
    return out;
}
