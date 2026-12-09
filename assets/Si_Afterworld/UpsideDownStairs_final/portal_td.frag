// Glass-bubble portal for TouchDesigner GLSL TOP.
// Input 0 = the real world (city), input 1 = the world behind the portal.
uniform float uTime;
uniform float uOpen;      // 0 = closed, 1 = fully open
uniform vec4  uParams;    // x wobble, y refraction, z iridescence, w size
uniform vec2  uCenter;    // portal centre in UV (0.5, 0.5 = middle)
out vec4 fragColor;

float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float vnoise(vec2 p){
    vec2 i = floor(p), f = fract(p); f = f*f*(3.0 - 2.0*f);
    return mix(mix(hash(i), hash(i + vec2(1,0)), f.x), mix(hash(i + vec2(0,1)), hash(i + vec2(1,1)), f.x), f.y);
}
float fbm(vec2 p){ float s = 0.0, a = 0.5; for (int i = 0; i < 4; i++){ s += a*vnoise(p); p *= 2.03; a *= 0.5; } return s; }

void main(){
    vec2 res = uTDOutputInfo.res.zw;
    float asp = res.x / res.y;
    vec2 uv = vUV.st;
    vec2 p = uv - uCenter; p.x *= asp;
    float r = length(p), a = atan(p.y, p.x), t = uTime, wob = uParams.x;

    // liquid, breathing outline
    float R = uParams.w * uOpen * (1.0 + wob*(0.05*sin(3.0*a + t*1.1) + 0.035*sin(5.0*a - t*1.7)
                                   + 0.09*(fbm(vec2(cos(a), sin(a))*1.6 + t*0.25) - 0.5)));
    float d = r - R;
    float aa = 1.5 / res.y;
    float inside = 1.0 - smoothstep(-aa, aa, d);
    float Rs = max(R, 1e-4);
    float nr = clamp(r / Rs, 0.0, 1.0);
    float h = sqrt(max(1.0 - nr*nr, 0.0));
    vec3 n = normalize(vec3(p / Rs, h + 1e-3));
    vec2 dir = p / max(r, 1e-4);
    vec2 toUV = vec2(1.0/asp, 1.0);

    // the other world, seen through a thick glass lens (barrel + chromatic aberration + slow ripple)
    float lens = uParams.y * (1.0 - h);
    vec2 rip = vec2(fbm(uv*3.0 + t*0.2), fbm(uv*3.0 - t*0.2)) - 0.5;
    vec2 base = uv - dir*toUV*lens*0.12 + rip*0.015*wob;
    float ca = 0.018 * uParams.y * (1.0 - h);
    vec3 inner = vec3(texture(sTD2DInputs[1], base + dir*toUV*ca).r,
                      texture(sTD2DInputs[1], base).g,
                      texture(sTD2DInputs[1], base - dir*toUV*ca).b);

    // the real world bends around the rim, with a soft contact shadow
    float bend = exp(-max(d, 0.0)*30.0) * uOpen;
    vec3 outer = texture(sTD2DInputs[0], uv - dir*toUV*bend*0.035).rgb;
    outer *= 1.0 - 0.3*exp(-abs(d)*22.0)*uOpen;

    // glass surface: fresnel reflection of the city, thin-film rainbow, specular highlights
    float fres = pow(1.0 - h, 3.0);
    vec3 refl = texture(sTD2DInputs[0], uv + n.xy*toUV*0.18).rgb;
    float film = d*18.0 + fbm(p*4.0 + t*0.15)*1.5 + a*0.15 + t*0.08;
    vec3 irid = 0.5 + 0.5*cos(6.2831*(vec3(0.0, 0.33, 0.67) + film));
    float rim = exp(-abs(d)*110.0) + 0.6*fres*inside;
    float spec  = pow(max(dot(reflect(-normalize(vec3(-0.45, 0.55, 0.7)), n), vec3(0,0,1)), 0.0), 80.0) * inside;
    float spec2 = pow(max(dot(reflect(-normalize(vec3(0.5, -0.3, 0.8)), n), vec3(0,0,1)), 0.0), 30.0) * 0.35 * inside;

    vec3 glass = inner*(0.92 - 0.25*fres) + refl*fres*0.55;
    vec3 col = mix(outer, glass, inside);
    col += irid * rim * uParams.z * 0.6;
    col += vec3(spec + spec2);
    fragColor = TDOutputSwizzle(vec4(col, 1.0));
}
