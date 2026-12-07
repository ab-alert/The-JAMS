// Glass portal for a TouchDesigner GLSL TOP - driven by images + a settings table.
// 3 inputs (images/videos you can swap). Output has ALPHA: transparent outside the portal.
//   0 real_world    - the city around the portal
//   1 other_world   - the world seen through the portal
//   2 portal_shape  - white dome on black: the portal outline AND the glass thickness
// Rim colours come from uRim (three colour phases), glass ripples are made by noise.
uniform float uTime;
uniform float uOpen;      // 0 = closed, 1 = open
uniform vec4  uParams;    // x wobble, y refraction, z rim colour strength, w size
uniform vec4  uLook;      // x rim width, y reflection, z highlight, w glass detail
uniform vec2  uCenter;    // portal centre in UV
uniform vec4  uShow;      // x: 0 = glass only (see-through), 1 = show other_world inside
uniform vec4  uRim;       // xyz = colour phases of the rim (0, 0.33, 0.67 = rainbow), w = ripple scale
out vec4 fragColor;

float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float vnoise(vec2 p){
    vec2 i = floor(p), f = fract(p); f = f*f*(3.0 - 2.0*f);
    return mix(mix(hash(i), hash(i + vec2(1,0)), f.x), mix(hash(i + vec2(0,1)), hash(i + vec2(1,1)), f.x), f.y);
}
float fbm(vec2 p){ float s = 0.0, a = 0.5; for (int i = 0; i < 4; i++){ s += a*vnoise(p); p *= 2.03; a *= 0.5; } return s; }
float shapeAt(vec2 q){
    vec2 b = step(vec2(0.0), q) * step(q, vec2(1.0));
    return texture(sTD2DInputs[2], q).r * b.x * b.y;
}

void main(){
    vec2 res = uTDOutputInfo.res.zw;
    float asp = res.x / res.y;
    vec2 uv = vUV.st;
    vec2 toUV = vec2(1.0/asp, 1.0);
    float t = uTime;
    vec2 p = (uv - uCenter) * vec2(asp, 1.0);
    float a = atan(p.y, p.x);
    float S = max(uParams.w * uOpen, 1e-4);

    // liquid, breathing outline: stretch the lookup into the shape image in and out
    float wob = uParams.x*(0.05*sin(3.0*a + t*1.1) + 0.035*sin(5.0*a - t*1.7)
                          + 0.09*(fbm(vec2(cos(a), sin(a))*1.6 + t*0.25) - 0.5));
    vec2 q = p / (2.0*S*(1.0 + wob)) + 0.5;            // 0..1 across the shape image
    float m = shapeAt(q);                                // glass thickness, 0 at the edge
    float e = 1.5 / 512.0;
    vec2 g = vec2(shapeAt(q + vec2(e, 0)) - shapeAt(q - vec2(e, 0)),
                  shapeAt(q + vec2(0, e)) - shapeAt(q - vec2(0, e))) / (2.0*e);
    vec2 rq = q*6.0*max(uRim.w, 0.01) + vec2(t*0.05, -t*0.04);
    vec3 det = vec3(fbm(rq + vec2(0.05, 0.0)) - fbm(rq - vec2(0.05, 0.0)),
                    fbm(rq + vec2(0.0, 0.05)) - fbm(rq - vec2(0.0, 0.05)), 0.0) * 6.0;
    vec3 n = normalize(vec3(-g*0.12 + det.xy*uLook.w*0.25, 1.0));

    float inside = smoothstep(0.0, 0.04, m);
    // a slightly bigger copy of the shape gives the glow / bend just outside the edge
    float halo = shapeAt((q - 0.5)*0.9 + 0.5) * (1.0 - inside);
    vec2 dir = p / max(length(p), 1e-4);

    // the other world through thick glass: refraction + chromatic aberration
    float lens = uParams.y * (1.0 - m);
    vec2 base = uv + n.xy*toUV*lens*0.10;
    vec2 ca = n.xy*toUV*0.02*uParams.y;
    vec3 inner = vec3(texture(sTD2DInputs[1], base + ca).r,
                      texture(sTD2DInputs[1], base).g,
                      texture(sTD2DInputs[1], base - ca).b);

    // the real world bends around the rim, with a soft contact shadow
    vec3 outer = texture(sTD2DInputs[0], uv - dir*toUV*halo*0.03*uOpen).rgb;
    outer *= 1.0 - 0.35*halo*uOpen;

    // glass surface: fresnel reflection, rim colours from the strip image, highlights
    float fres = pow(1.0 - m, 5.0);
    vec3 refl = texture(sTD2DInputs[0], uv + n.xy*toUV*0.18).rgb;
    float film = (1.0 - m)*1.5 + fbm(p*4.0 + t*0.15)*1.2 + a*0.159 + t*0.05;
    vec3 irid = 0.5 + 0.5*cos(6.2831*(uRim.xyz + film));
    float band = smoothstep(1.0 - 0.6*uLook.x, 1.0, 1.0 - m);
    float rim = band*inside + 0.5*fres*inside + 0.7*halo;
    float spec  = pow(max(dot(reflect(-normalize(vec3(-0.45, 0.55, 0.7)), n), vec3(0,0,1)), 0.0), 80.0) * inside;
    float spec2 = pow(max(dot(reflect(-normalize(vec3(0.5, -0.3, 0.8)), n), vec3(0,0,1)), 0.0), 30.0) * 0.35 * inside;

    // --- transparent output: nothing outside the portal ---
    vec3 film3 = irid * rim * uParams.z * 0.7;
    vec3 hi = vec3(spec + spec2) * uLook.z;
    // glass only: rim colours, highlights, a faint reflection
    vec3 gCol = film3 + hi + refl*fres*inside*uLook.y*0.6;
    float gA = clamp(max(max(film3.r, max(film3.g, film3.b)), spec + spec2) * 1.2 + fres*inside*0.35*uLook.y + 0.06*inside, 0.0, 1.0);
    gA = max(gA, 0.7*halo*uParams.z);
    // full: the other world inside the glass
    vec3 fCol = inner*(1.0 - 0.3*fres) + refl*fres*uLook.y + film3 + hi;
    float fA = clamp(inside + 0.7*halo*uParams.z, 0.0, 1.0);
    float show = clamp(uShow.x, 0.0, 1.0);
    vec3 col = mix(gCol, fCol, show);
    float alpha = mix(gA, fA, show);
    fragColor = TDOutputSwizzle(vec4(col * alpha, alpha));   // premultiplied, outside = 0
}
