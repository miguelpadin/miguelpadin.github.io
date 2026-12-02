export const vertexShader = `#version 300 es
out vec2 v_uv;
void main() {
  vec2 position = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
  v_uv = position;
  gl_Position = vec4(position * 2.0 - 1.0, 0.0, 1.0);
}`;

export const fragmentShader = `#version 300 es
precision highp float;
uniform sampler2D u_ink;
uniform vec2 u_size;
uniform vec2 u_pointer;
uniform vec2 u_velocity;
uniform float u_time;
uniform float u_enter;
uniform float u_energy;
uniform float u_scroll;
in vec2 v_uv;
out vec4 outColor;

float hash(float n) { return fract(sin(n * 127.1) * 43758.5453); }

vec4 ink(vec2 position) {
  vec2 uv = position / u_size;
  if (any(lessThan(uv, vec2(0.0))) || any(greaterThan(uv, vec2(1.0)))) return vec4(0.0);
  return texture(u_ink, uv);
}

vec4 litInk(vec2 source, vec2 radial, float influence) {
  vec4 pigment = ink(source);
  if (influence < 0.001) return pigment;
  vec2 bevel = vec2(ink(source - vec2(2.0, 0.0)).a - ink(source + vec2(2.0, 0.0)).a,
                   ink(source - vec2(0.0, 2.0)).a - ink(source + vec2(0.0, 2.0)).a);
  vec3 normal = normalize(vec3(radial * 0.6 + bevel * 0.5, 1.0));
  vec3 halfway = normalize(vec3(-0.4, -0.5, 1.8));
  float specular = pow(max(dot(normal, halfway), 0.0), 24.0) * influence;
  vec2 dispersion = normalize(radial + vec2(0.0001)) * influence * 3.0;
  float forward = ink(source + dispersion).a;
  float backward = ink(source - dispersion).a;
  float rim = abs(forward - backward) * influence;
  vec3 foil = mix(vec3(0.04, 0.40, 0.48), vec3(0.99, 0.48, 0.21), step(0.0, radial.x));
  float shade = 1.0 - 0.22 * influence * max(0.0, dot(normal.xy, vec2(0.5, 0.8)));
  vec3 color = mix(pigment.rgb * shade, vec3(0.70, 0.93, 1.0), specular * 0.9);
  color = mix(color, foil, rim * 0.85);
  float alpha = max(pigment.a, max(forward, backward) * influence * 0.7);
  return vec4(color, alpha);
}

void main() {
  vec2 position = vec2(v_uv.x, 1.0 - v_uv.y) * u_size;
  float band = floor(position.y / 7.0);
  float seed = hash(band);
  float entrance = smoothstep(seed * 0.16, 1.0, u_enter);
  float exit = smoothstep(0.0, 0.8, u_scroll);
  vec2 source = position;
  source.x += (1.0 - entrance) * (seed - 0.5) * 180.0;
  source.x += exit * sin(band * 1.7) * (25.0 + seed * 65.0);

  vec2 distance = position - u_pointer;
  float radius = min(150.0, u_size.x * 0.25);
  float influence = exp(-dot(distance, distance) / (radius * radius)) * u_energy;
  vec2 wave = vec2(sin(distance.y * 0.035 - u_time * 7.0),
                   sin(distance.x * 0.025 + u_time * 5.0));
  source += influence * (wave * 19.0 + u_velocity * 0.4);

  vec4 pigment = litInk(source, distance / radius, influence);
  float line = smoothstep(0.35, 0.65, fract(position.y / 7.0));
  float strokes = mix(0.18 + line * 0.82, 1.0, entrance);
  strokes *= mix(1.0, line, smoothstep(0.0, 0.45, u_scroll));
  float alpha = pigment.a * strokes * (1.0 - smoothstep(0.45, 0.95, u_scroll));
  // Straight alpha keeps fine edges clean against the site's light background.
  outColor = vec4(pigment.rgb, alpha);
}`;
