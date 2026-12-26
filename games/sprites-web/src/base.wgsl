@vertex fn vs(@builtin(vertex_index) n:u32)->@builtin(position) vec4f {
  let p=array<vec2f,3>(vec2f(-1,-1),vec2f(3,-1),vec2f(-1,3));
  return vec4f(p[n],0.0,1.0);
}
@fragment fn fs()->@location(0) vec4f { return vec4f(16.0/255.0,32.0/255.0,48.0/255.0,1.0); }
