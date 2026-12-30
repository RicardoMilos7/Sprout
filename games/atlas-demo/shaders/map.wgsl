// A map: a texture says which land each place belongs to, and a buffer what
// colour a land has. Another owner is a change of a few numbers.
struct Values {
    sea: vec4f, // = #1c4a63ff
    border: vec4f, // = #1b1a22ff
    // Of a place of the texture.
    border_width: f32, // = 0.35
    wave_speed: f32, // = 0.6
}
var<uniform> values: Values;
var owners: texture_2d<u32>;
var<storage> land_colors: array<vec4f>;

fn land_at(place: vec2f) -> u32 {
    let size = vec2i(textureDimensions(owners));
    return textureLoad(owners, clamp(vec2i(floor(place)), vec2i(0), size - 1), 0).r;
}

fn paint(at: Surface) -> Paint {
    var out = painted(at);
    let place = at.uv * vec2f(textureDimensions(owners));
    let land = land_at(place);
    let w = values.border_width;
    let edge = land_at(place + vec2f(w, 0.0)) != land || land_at(place - vec2f(w, 0.0)) != land
        || land_at(place + vec2f(0.0, w)) != land || land_at(place - vec2f(0.0, w)) != land;
    if edge {
        out.color = values.border;
    } else if land == 0u {
        let wave = sin(at.uv.x * 60.0 + at.time * values.wave_speed * 6.0) * sin(at.uv.y * 45.0 - at.time * values.wave_speed * 4.0);
        out.color = values.sea * (1.0 + 0.12 * wave);
        out.roughness = 0.25;
    } else {
        out.color = land_colors[land];
        out.roughness = 0.85;
    }
    out.color.a = 1.0;
    return out;
}
