# THE ESCAPE - PORTAL V2 (visual redesign only) for the EXISTING TouchDesigner project.
# Run in the TD Textport (Alt+T) of the open project:
#     exec(open(r'C:/path/to/portal_v2_build.py').read())
#
# Builds ONE new component /project1/PORTAL_V2 next to the existing portal. Nothing existing is renamed, rebuilt or
# rewired: portal_out, portal_small, portal_sender (td_frame_sender.py) and the Composer TCP bridge stay as they are.
# Re-running only rebuilds PORTAL_V2.
#
# Layers (inside PORTAL_V2):
#   PORTAL_RING        heavy, dark, segmented, damaged mechanical/stone ring + a few tiny amber lights. Never fades.
#   PORTAL_VORTEX      deep blue / indigo / violet liquid vortex: 3 vortex layers at different scales and speeds
#                      (A slow large rotation, B medium irregular spiral through a Displace TOP, C small fast distortion)
#                      + D thin bending filaments + small pulsing white-blue core with warped rings,
#                      smeared inward by a Feedback TOP + Transform TOP loop (fluid, dimensional, not a flat spin).
#   DESTINATION_WORLD  placeholder other world (procedural dusk desert with spires) - or any image / video file
#                      set in the DESTINATION_FILE parameter. NOT connected to Composer.
#   PORTAL_EDGE        flickering blue-violet rim at the inner edge of the ring, thickness breathing, rare small arcs.
#   PORTAL_FINAL       final composite, 640 x 640 (+ PORTAL_FINAL_169 = 640 x 360 letterboxed copy for the bridge).
#
# Controls (PORTAL_V2 parameters, page "Portal"):
#   PORTAL_SPEED VORTEX_STRENGTH DISTORTION CORE_BRIGHTNESS EDGE_BRIGHTNESS RING_BRIGHTNESS PORTAL_OPEN CROSSING
#   CROSSING 0 -> 1: the vortex opens from the centre (ragged noise boundary, energy stretched outward and breaking
#   apart), the destination appears distorted, then clear; blue-violet energy stays on the inner rim. Ring unchanged.
#
# Later, to feed the existing bridge with the new portal (NOT done now):  portal_use_v2()     back: portal_use_old()

# ---SHADERS---
COMMON = r'''
const float PI = 3.14159265;
const float R_IN = 0.765;           // inner edge of the ring (membrane radius), in -1..1 frame units
const float R_OUT = 0.975;          // outer edge of the ring
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float vnoise(vec2 p) {
    vec2 i = floor(p), f = fract(p); vec2 u = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x), u.y);
}
float fbm(vec2 p) {
    float s = 0.0, a = 0.5;
    for (int i = 0; i < 5; i++) { s += a * vnoise(p); p = p * 2.03 + vec2(17.1, 9.2); a *= 0.5; }
    return s;
}
'''

# A / B / C vortex layers (same shader, different settings).  uT = time, strength, distortion, open
# uL = scale, rotation speed, inward flow speed, brightness     uM = twist, arm count, seed, band sharpness
VORTEX = r'''
uniform vec4 uT; uniform vec4 uL; uniform vec4 uM;
out vec4 fragColor;
void main() {
    vec2 p = vUV.st * 2.0 - 1.0; float r = length(p); float a = atan(p.y, p.x);
    float rr = r / R_IN;
    if (rr > 1.03) { fragColor = TDOutputSwizzle(vec4(0.0)); return; }
    float t = uT.x;
    float z = log(rr + 0.035);                                  // depth: the centre is far away
    float aa = a + uM.x * 0.32 / (rr + 0.12) + t * uL.y;        // spins faster toward the centre (gravitational)
    vec2 cs = vec2(cos(aa), sin(aa));
    float warp = (texture(sTD2DInputs[0], vUV.st).r - 0.5) * uT.z;              // Noise TOP warp
    float n1 = fbm(cs * uL.x * 1.4 + vec2(z * 1.6 - t * uL.z * 0.6, uM.z));
    float bands = sin((z - t * uL.z) * 9.0 * uL.x + n1 * 3.2 * uT.z + warp * 4.0 + sin(aa * uM.y) * 0.7 * uT.y);
    float arms = sin(aa * uM.y + z * 4.0 * uT.y + n1 * 2.6 + warp * 3.0);
    float v = pow(0.5 + 0.5 * bands, uM.w) * (0.5 + 0.5 * (0.5 + 0.5 * arms));
    float depth = 1.0 - smoothstep(0.0, 1.0, rr);               // brighter toward the centre
    v *= 0.45 + 0.8 * depth;
    vec3 deep = vec3(0.03, 0.03, 0.13), indigo = vec3(0.13, 0.10, 0.40), violet = vec3(0.36, 0.32, 0.82), lav = vec3(0.74, 0.72, 0.98);
    vec3 col = mix(deep, indigo, smoothstep(0.0, 0.45, v));
    col = mix(col, violet, smoothstep(0.35, 0.8, v * (0.55 + 0.7 * depth)));
    col = mix(col, lav, smoothstep(0.7, 1.15, v * (0.45 + 1.0 * depth)));
    col += vec3(0.55, 0.52, 1.0) * pow(1.0 - abs(bands), 14.0) * (0.15 + 0.5 * depth) * uT.y;   // thin warped ring lines
    float m = 1.0 - smoothstep(0.99, 1.03, rr);
    fragColor = TDOutputSwizzle(vec4(col * uL.w * m, m));
}
'''

# D: thin bright filaments bending around the vortex (ridged noise in the flow space)
FILAMENTS = r'''
uniform vec4 uT; uniform vec4 uL;
out vec4 fragColor;
void main() {
    vec2 p = vUV.st * 2.0 - 1.0; float r = length(p); float a = atan(p.y, p.x); float rr = r / R_IN;
    if (rr > 1.0) { fragColor = TDOutputSwizzle(vec4(0.0)); return; }
    float t = uT.x; float z = log(rr + 0.035);
    float aa = a + 0.42 * uT.y / (rr + 0.1) + t * 0.16;
    vec2 q = vec2(cos(aa), sin(aa)) * 2.0 + vec2(z * 3.6 - t * 0.45, 3.0);
    float f = fbm(q + (fbm(q * 1.7 + t * 0.06) - 0.5) * 1.6 * uT.z);
    float ridge = 1.0 - abs(f * 2.0 - 1.0);
    float line = pow(ridge, 44.0);
    float gate = smoothstep(0.45, 0.75, fbm(q * 0.55 - vec2(t * 0.08, 0.0) + 11.0));
    float v = line * gate * (0.6 + 0.9 * (1.0 - smoothstep(0.15, 1.0, rr)));
    vec3 col = mix(vec3(0.42, 0.46, 1.0), vec3(0.88, 0.93, 1.0), line) * v * uL.w;
    fragColor = TDOutputSwizzle(vec4(col, 1.0));
}
'''

VCORE = r'''
uniform vec4 uT; uniform vec4 uC;
out vec4 fragColor;
void main() {
    vec2 p = vUV.st * 2.0 - 1.0; float r = length(p); float a = atan(p.y, p.x); float rr = r / R_IN;
    vec3 col = texture(sTD2DInputs[0], vUV.st).rgb;          // A + displaced B + C + filaments (Add TOPs)
    float t = uT.x;
    float pulse = 1.0 + 0.06 * sin(t * 1.6) + 0.03 * sin(t * 4.1);
    float cr = rr / pulse;
    vec2 cs = vec2(cos(a), sin(a));
    float rings = 0.0;
    for (int i = 1; i < 6; i++) {
        float fi = float(i);
        float rad = 0.045 * fi + (fbm(cs * 2.5 + vec2(t * 0.25, fi * 3.0)) - 0.5) * 0.035 * uT.z * fi * 0.5;
        rings += exp(-pow((cr - rad) / (0.006 + 0.002 * fi), 2.0)) * (1.15 - fi * 0.17);
    }
    float core = exp(-cr * cr / (0.022 * 0.022));
    float halo = exp(-cr * cr / (0.09 * 0.09));
    col += (vec3(0.78, 0.74, 1.0) * rings * 0.55 + vec3(0.55, 0.5, 1.0) * halo * 0.35 + vec3(0.93, 0.96, 1.0) * core * 1.7) * uC.x;
    float m = 1.0 - smoothstep(0.99, 1.03, rr);
    fragColor = TDOutputSwizzle(vec4(col * uT.w * m, m));
}
'''




MEMCOMMON = r'''
float memEdge(vec2 cs, float t, float c, vec2 uv) {
    float n = fbm(cs * 2.6 + vec2(t * 0.12, c * 2.5));
    float n2 = fbm(uv * 7.0 + vec2(t * 0.08, 3.0));
    return pow(c, 0.8) * 1.08 + (n - 0.5) * 0.42 * (1.0 - 0.55 * c) + (n2 - 0.5) * 0.2 * (1.0 - c);
}
float memOpen(float rr, float edge, float c) { return (1.0 - smoothstep(edge - 0.2, edge + 0.03, rr)) * smoothstep(0.0, 0.1, c); }
'''

# membrane, vortex part: CROSSING opens the vortex from the centre; energy stretched outward, breaking apart, left on the rim
MEMV = r'''
uniform vec4 uT; uniform vec4 uX;
out vec4 fragColor;
void main() {
    vec2 p = vUV.st * 2.0 - 1.0; float r = length(p); float a = atan(p.y, p.x); float rr = r / R_IN;
    if (rr > 1.02) { fragColor = TDOutputSwizzle(vec4(0.0)); return; }
    float c = clamp(uX.x, 0.0, 1.0); float t = uT.x; vec2 cs = vec2(cos(a), sin(a));
    float edge = memEdge(cs, t, c, vUV.st); float m = memOpen(rr, edge, c);
    float resid = smoothstep(0.80, 1.0, rr) * mix(0.0, 0.85, smoothstep(0.3, 1.0, c));
    vec2 vp = p * (1.0 - c * 0.6 * (1.0 - rr) * 0.8);
    vec4 vx = texture(sTD2DInputs[0], vp * 0.5 + 0.5);
    float n2 = fbm(vUV.st * 7.0 + vec2(t * 0.08, 3.0));
    float breakup = smoothstep(0.35, 0.65, n2 + (1.0 - rr) * c * 0.8);
    vec3 col = vx.rgb * (1.0 - m) * (1.0 - breakup * c * 0.6) + vx.rgb * resid * m * 1.3;
    float fringe = exp(-pow((rr - edge) / 0.045, 2.0)) * smoothstep(0.02, 0.2, c) * (1.0 - smoothstep(0.85, 1.0, c));
    fringe *= smoothstep(0.3, 0.7, fbm(cs * 9.0 + vec2(t * 0.6, rr * 6.0)));
    col += vec3(0.42, 0.36, 1.0) * fringe * 0.9 * uT.w;
    float alpha = 1.0 - smoothstep(0.995, 1.015, rr);
    fragColor = TDOutputSwizzle(vec4(col * alpha, alpha));
}
'''

# membrane, destination part: the other world seen through the opening (swirled while opening, clear at the end)
MEMD = r'''
uniform vec4 uT; uniform vec4 uX;
out vec4 fragColor;
void main() {
    vec2 p = vUV.st * 2.0 - 1.0; float r = length(p); float a = atan(p.y, p.x); float rr = r / R_IN;
    if (rr > 1.02) { fragColor = TDOutputSwizzle(vec4(0.0)); return; }
    float c = clamp(uX.x, 0.0, 1.0); float t = uT.x; vec2 cs = vec2(cos(a), sin(a));
    float m = memOpen(rr, memEdge(cs, t, c, vUV.st), c);
    float dist = (1.0 - c) * (1.0 - c) * 0.3 + 0.025 * smoothstep(0.75, 1.0, rr);
    float ang = dist * 2.2 * (1.0 - rr);
    vec2 dp = vec2(cos(ang) * p.x - sin(ang) * p.y, sin(ang) * p.x + cos(ang) * p.y);
    dp += (vec2(fbm(p * 3.0 + t * 0.2), fbm(p * 3.0 + 7.0 - t * 0.2)) - 0.5) * dist * 0.5;
    vec3 ds = texture(sTD2DInputs[0], dp / R_IN * 0.5 + 0.5).rgb;
    float alpha = 1.0 - smoothstep(0.995, 1.015, rr);
    fragColor = TDOutputSwizzle(vec4(ds * m * alpha, 0.0));
}
'''


# edge energy on the inner circumference: breathing thickness, flicker, rare tiny arcs
EDGE = r'''
uniform vec4 uT; uniform vec4 uE;
out vec4 fragColor;
void main() {
    vec2 p = vUV.st * 2.0 - 1.0; float r = length(p); float a = atan(p.y, p.x); float rr = r / R_IN;
    float t = uT.x; vec2 cs = vec2(cos(a), sin(a));
    float d = rr - 1.0;
    float w = 0.010 + 0.016 * fbm(cs * 4.0 + vec2(t * 0.35, 1.0));
    float glow = exp(-pow(min(d, 0.0) / w, 2.0)) * (1.0 - smoothstep(0.0, 0.012, d));
    float flick = 0.78 + 0.22 * sin(t * 11.0 + fbm(cs * 7.0 + t) * 6.0);
    float seg = floor(t * 2.2);
    float sector = floor((a + PI) / (2.0 * PI) * 9.0);
    float on = step(0.9, hash(vec2(seg, sector)));
    float arc = on * pow(1.0 - abs(fbm(cs * 22.0 + vec2(seg * 3.1, t * 5.0)) * 2.0 - 1.0), 34.0) * exp(-pow((d + 0.02) / 0.035, 2.0));
    vec3 col = vec3(0.34, 0.28, 1.0) * glow * flick + vec3(0.82, 0.86, 1.0) * arc * 2.2;
    col *= uE.x * uT.w;
    fragColor = TDOutputSwizzle(vec4(col, max(col.r, max(col.g, col.b))));
}
'''

# the heavy ring: two layered bands of armour segments, grooves, chips, damaged outer edge, protrusions, bevel lighting,
# blue spill from the membrane on the inner bevel, a few tiny amber lights
RING = r'''
uniform vec4 uT; uniform vec4 uR;
out vec4 fragColor;
float rin(vec2 cs) { return R_IN + (fbm(cs * 6.0) - 0.5) * 0.012; }
float rout(vec2 cs, float a) {
    float chip = 0.045 * smoothstep(0.56, 0.8, fbm(cs * 3.2 + 4.0));
    float bump = 0.022 * step(0.72, hash(vec2(floor((a + PI) / (2.0 * PI) * 44.0), 3.0)));
    return R_OUT - 0.012 - chip + bump;
}
float H(float r, float a) {
    vec2 cs = vec2(cos(a), sin(a));
    float ri = rin(cs), ro = rout(cs, a);
    if (r < ri || r > ro) return 0.0;
    float u = (r - ri) / (ro - ri);
    float s1 = (a + PI) / (2.0 * PI) * 34.0, s2 = (a + PI) / (2.0 * PI) * 20.0 + 0.37;
    float id1 = floor(s1), id2 = floor(s2), f1 = fract(s1), f2 = fract(s2);
    float g1 = smoothstep(0.0, 0.07, f1) * smoothstep(1.0, 0.93, f1);
    float g2 = smoothstep(0.0, 0.05, f2) * smoothstep(1.0, 0.95, f2);
    float inner = u < 0.40 ? (0.45 + 0.25 * hash(vec2(id1, 1.0))) * g1 : 0.0;
    float outer = u > 0.36 ? (0.75 + 0.4 * hash(vec2(id2, 2.0))) * g2 : 0.0;
    float h = max(inner, outer);
    h *= smoothstep(0.0, 0.06, u) * smoothstep(1.0, 0.92, u);
    h += (fbm(cs * 14.0 + vec2(r * 55.0, id2)) - 0.5) * 0.16;
    h -= 0.3 * smoothstep(0.6, 0.78, fbm(cs * 5.0 + vec2(id2 * 0.7, r * 18.0)));
    return max(h, 0.03);
}
void main() {
    vec2 p = vUV.st * 2.0 - 1.0; float r = length(p); float a = atan(p.y, p.x);
    vec2 cs = vec2(cos(a), sin(a)); float t = uT.x;
    float ri = rin(cs), ro = rout(cs, a);
    float aa = 0.004;
    float mask = smoothstep(ri - aa, ri + aa, r) * (1.0 - smoothstep(ro - aa, ro + aa, r));
    if (mask <= 0.0) { fragColor = TDOutputSwizzle(vec4(0.0)); return; }
    float e = 0.003;
    float h = H(r, a);
    float dr = (H(r + e, a) - H(r - e, a)) / (2.0 * e);
    float dt = (H(r, a + e / max(r, 0.1)) - H(r, a - e / max(r, 0.1))) / (2.0 * e);
    vec2 g = dr * cs + dt * vec2(-cs.y, cs.x);
    vec3 n = normalize(vec3(-g * 0.022, 1.0));
    vec3 L = normalize(vec3(-0.45, 0.65, 0.75));
    float dif = max(dot(n, L), 0.0);
    float spec = pow(max(dot(reflect(-L, n), vec3(0.0, 0.0, 1.0)), 0.0), 28.0);
    float seg = hash(vec2(floor((a + PI) / (2.0 * PI) * 20.0 + 0.37), 5.0));
    vec3 base = mix(vec3(0.055, 0.055, 0.06), vec3(0.14, 0.138, 0.145), seg) * (0.6 + 0.6 * h);
    base = mix(base, vec3(0.11, 0.105, 0.10), 0.25 * fbm(cs * 30.0 + r * 80.0));
    vec3 col = base * (0.25 + 1.1 * dif) + vec3(0.42, 0.42, 0.45) * spec * 0.22 * h;
    col *= 0.55 + 0.45 * smoothstep(0.0, 0.25, h);                         // grooves fall into shadow
    col += vec3(0.20, 0.16, 0.11) * pow(max(dot(n, normalize(vec3(-0.2, 0.9, 0.4))), 0.0), 10.0) * 0.18 * h;   // warm world light on the top edges
    float spill = exp(-(r - ri) / 0.018) * uT.w;
    col += vec3(0.16, 0.13, 0.55) * spill * 0.55;
    vec3 amber = vec3(0.0);
    for (int k = 0; k < 9; k++) {
        float fk = float(k);
        float ang = hash(vec2(fk, 7.0)) * 2.0 * PI - PI;
        float rad = mix(ri, ro, 0.25 + 0.6 * hash(vec2(fk, 8.0)));
        vec2 lp = vec2(cos(ang), sin(ang)) * rad;
        float d = length(p - lp);
        float fl = 0.55 + 0.45 * sin(t * (0.6 + hash(vec2(fk, 9.0)) * 1.4) + fk * 1.7);
        fl *= step(0.12, fract(t * 0.13 + hash(vec2(fk, 10.0))));         // now and then a light drops out
        amber += vec3(1.0, 0.52, 0.14) * (exp(-d * d / (0.0045 * 0.0045)) * 2.2 + exp(-d * d / (0.018 * 0.018)) * 0.12) * fl;
    }
    float outline = exp(-pow((r - ro) / 0.006, 2.0)) + exp(-pow((r - ri) / 0.005, 2.0));     // lit silhouette edges
    col += vec3(0.16, 0.16, 0.17) * outline * 0.6;
    col = col * uR.x + amber * uR.y;
    fragColor = TDOutputSwizzle(vec4(col * mask, mask));
}
'''

# placeholder other world: dusk desert with jagged spires (replace with any file via DESTINATION_FILE)
DEST = r'''
uniform vec4 uT;
out vec4 fragColor;
void main() {
    vec2 uv = vUV.st; float t = uT.x;
    vec3 sky = mix(vec3(0.62, 0.52, 0.43), vec3(0.30, 0.36, 0.50), smoothstep(0.42, 1.0, uv.y));
    float hz = 0.44;
    vec3 col = sky;
    for (int layer = 0; layer < 2; layer++) {
        float fl = float(layer);
        float sp = 0.0;
        for (int i = 0; i < 8; i++) {
            float fi = float(i) + fl * 11.0;
            float cx = hash(vec2(fi, 1.0)), w = 0.035 + 0.05 * hash(vec2(fi, 2.0)), hg = (0.06 + 0.22 * hash(vec2(fi, 3.0))) * (1.0 - fl * 0.45);
            float lean = (hash(vec2(fi, 4.0)) - 0.5) * 0.8;
            float x = (uv.x - cx - lean * (uv.y - hz)) / w;
            sp = max(sp, hg * pow(max(0.0, 1.0 - abs(x)), 1.6));
        }
        float inside = step(uv.y, hz + sp) * step(hz - 0.02, uv.y);
        vec3 rock = mix(vec3(0.20, 0.18, 0.18), vec3(0.42, 0.40, 0.42), fl);
        col = mix(col, rock, inside * (1.0 - fl * 0.35));
    }
    float g = smoothstep(hz, hz - 0.02, uv.y);
    vec3 ground = mix(vec3(0.45, 0.38, 0.31), vec3(0.28, 0.23, 0.19), smoothstep(hz, 0.0, uv.y));
    ground *= 0.85 + 0.25 * fbm(vec2(uv.x * 9.0, uv.y * 30.0));
    col = mix(col, ground, g);
    float haze = exp(-abs(uv.y - hz) * 9.0) * 0.35;
    col = mix(col, vec3(0.62, 0.55, 0.48), haze);
    col += (fbm(uv * 6.0 + vec2(t * 0.03, 0.0)) - 0.5) * 0.04;
    fragColor = TDOutputSwizzle(vec4(col, 1.0));
}
'''



# simple noise used for previews outside TD (TD itself uses real Noise TOPs)
NOISEPREVIEW = r'''
uniform vec4 uT; uniform vec4 uN;
out vec4 fragColor;
void main() { float v = fbm(vUV.st * uN.x + vec2(uN.y, uT.x * uN.z)); fragColor = TDOutputSwizzle(vec4(v, fbm(vUV.st * uN.x + 5.0 + uT.x * uN.z), v, 1.0)); }
'''
LAYERS = {"A": (0.6, 0.05, 0.07, 0.85, 0.55, 3.0, 1.0, 1.6), "B": (1.0, 0.11, 0.14, 0.38, 1.0, 5.0, 7.0, 2.6),
          "C": (1.9, 0.22, 0.28, 0.14, 1.45, 9.0, 13.0, 4.0)}
# ---END SHADERS---

if __name__ != "__portal_preview__":
    RES = 640
    P = op('/project1')
    NAME = 'PORTAL_V2'
    if P.op(NAME): P.op(NAME).destroy()
    src = P.op('portal_out')
    C = P.create(baseCOMP, NAME)
    C.nodeX, C.nodeY = ((src.nodeX if src else 0) - 400, (src.nodeY if src else 0) + 300)
    C.color = (0.25, 0.22, 0.6)
    pg = C.appendCustomPage('Portal')
    def fpar(name, label, val, lo, hi):
        p_ = pg.appendFloat(name, label=label)[0]
        p_.default = val; p_.val = val; p_.normMin = lo; p_.normMax = hi
    fpar('Portalspeed', 'PORTAL_SPEED', 1.0, 0.0, 3.0)
    fpar('Vortexstrength', 'VORTEX_STRENGTH', 1.0, 0.0, 2.0)
    fpar('Distortion', 'DISTORTION', 1.0, 0.0, 2.0)
    fpar('Corebrightness', 'CORE_BRIGHTNESS', 1.0, 0.0, 3.0)
    fpar('Edgebrightness', 'EDGE_BRIGHTNESS', 1.0, 0.0, 3.0)
    fpar('Ringbrightness', 'RING_BRIGHTNESS', 1.0, 0.0, 3.0)
    fpar('Portalopen', 'PORTAL_OPEN', 1.0, 0.0, 1.0)
    fpar('Crossing', 'CROSSING', 0.0, 0.0, 1.0)
    fpar('Amberlights', 'AMBER_LIGHTS', 1.0, 0.0, 3.0)
    pg.appendFile('Destfile', label='DESTINATION_FILE')
    warn = []
    def setp(o, name, val=None, expr=None):
        try:
            par = getattr(o.par, name)
            if expr is not None: par.expr = expr
            else: par.val = val
            return True
        except Exception as e:
            warn.append('%s.%s: %s' % (o.name, name, e)); return False
    def place(o, x, y): o.nodeX, o.nodeY = x * 180, -y * 140; return o
    def blocks(o, seqname, n):
        if n <= 0: return
        try:
            sq = getattr(o.seq, seqname)
            if sq.numBlocks < n: sq.numBlocks = n
        except Exception as e:
            warn.append('%s: could not add %s blocks (%s)' % (o.name, seqname, e))
    def res(o, w=RES, h=RES):
        setp(o, 'outputresolution', 'custom'); setp(o, 'resolutionw', w); setp(o, 'resolutionh', h)
    # clock: integrates PORTAL_SPEED so changing the speed never jumps
    k_in = place(C.create(constantCHOP, 'speed_in'), 0, -2); setp(k_in, 'name0', 'speed'); setp(k_in, 'value0', expr="parent().par.Portalspeed")
    clock = place(C.create(speedCHOP, 'clock'), 1, -2); clock.inputConnectors[0].connect(k_in)
    TIME = "op('clock')[0]"
    UT = ("uT", (TIME, "parent().par.Vortexstrength", "parent().par.Distortion", "parent().par.Portalopen"))
    glsls = []
    def glsl(name, code, inp, uniforms, x, y, extra=''):
        """every GLSL TOP here has at most ONE wired input (works in every TD build)"""
        d = place(C.create(textDAT, name + '_pixel'), x, y + 0.5); d.text = COMMON + extra + code; d.viewer = False
        g = place(C.create(glslTOP, name), x, y)
        setp(g, 'pixeldat', d.name); res(g); setp(g, 'format', 'rgba16float')
        blocks(g, 'vec', len(uniforms))
        if inp is not None: g.inputConnectors[0].connect(inp)
        for k, (un, vals) in enumerate(uniforms):
            setp(g, 'vec%dname' % k, un)
            for comp, v in zip('xyzw', vals):
                if isinstance(v, str): setp(g, 'vec%dvalue%s' % (k, comp), expr=v)
                else: setp(g, 'vec%dvalue%s' % (k, comp), float(v))
        glsls.append(g); return g
    def two(kind, name, a_, b_, x, y):    # fixed two-input TOPs (Add, Over): both connectors always exist
        o = place(C.create(kind, name), x, y)
        o.inputConnectors[0].connect(a_); o.inputConnectors[1].connect(b_)
        return o
    def noise(name, period, speed, x, y, seed):
        n = place(C.create(noiseTOP, name), x, y); res(n, 320, 320)
        setp(n, 'format', 'rgba16float')               # 8-bit noise made contour lines in the warp
        setp(n, 'period', period); setp(n, 'harmon', 3); setp(n, 'mono', True); setp(n, 'seed', seed)
        setp(n, 'tz', expr="%s * %f" % (TIME, speed))
        return n
    nA = noise('noise_A', 1.6, 0.05, 0, 0, 1)
    nB = noise('noise_B', 0.7, 0.11, 0, 2, 2)
    layer = {}
    for i, key in enumerate("ABC"):
        sc, rs, fs, br, tw, arms, seed, sh = LAYERS[key]
        layer[key] = glsl('vortex_' + key, VORTEX, nA, [UT, ("uL", (sc, rs, fs, br)), ("uM", (tw, arms, seed, sh))], 1, i * 1.6)
    disp = place(C.create(displaceTOP, 'vortex_B_displace'), 2, 1.6)
    disp.inputConnectors[0].connect(layer['B']); disp.inputConnectors[1].connect(nB)
    ok = setp(disp, 'displaceweightx', expr="0.025 * parent().par.Distortion") and setp(disp, 'displaceweighty', expr="0.025 * parent().par.Distortion")
    if not ok: disp.bypass = True; warn.append('Displace TOP bypassed (weight parameter names differ in this TD version)')
    fil = glsl('filaments_D', FILAMENTS, nA, [UT, ("uL", (0, 0, 0, 1.0))], 1, 4.8)
    s1 = two(addTOP, 'layers_AB', layer['A'], disp, 2, 0.8)
    s2 = two(addTOP, 'layers_ABC', s1, layer['C'], 3, 1.6)
    s3 = two(addTOP, 'layers_ABCD', s2, fil, 3, 3.2)
    vcore = glsl('vortex_core', VCORE, s3, [UT, ("uC", ("parent().par.Corebrightness", 0, 0, 0))], 4, 3.2)
    # feedback: the past frame, rotated and pulled toward the centre, fading -> fluid inward streaming
    fb = place(C.create(feedbackTOP, 'flow_feedback'), 4, 5); fb.inputConnectors[0].connect(vcore)
    fxf = place(C.create(transformTOP, 'flow_inward'), 5, 5); fxf.inputConnectors[0].connect(fb)
    setp(fxf, 'rotate', expr="0.2 * parent().par.Portalspeed"); setp(fxf, 'sx', 0.995); setp(fxf, 'sy', 0.995)
    fdec = place(C.create(levelTOP, 'flow_decay'), 6, 5); fdec.inputConnectors[0].connect(fxf)
    setp(fdec, 'brightness1', 0.3); setp(fdec, 'opacity', 0.3)
    flow = two(addTOP, 'flow_add', vcore, fdec, 5, 3.2)
    lv = place(C.create(levelTOP, 'vortex_level'), 6, 3.2); lv.inputConnectors[0].connect(flow)
    vortex = place(C.create(nullTOP, 'PORTAL_VORTEX'), 7, 3.2); vortex.inputConnectors[0].connect(lv)
    setp(fb, 'top', vortex.name)
    # destination world: placeholder or a file
    dgl = glsl('dest_placeholder', DEST, None, [UT], 1, 7)
    dfile = place(C.create(moviefileinTOP, 'dest_file'), 1, 8.4); setp(dfile, 'file', expr="parent().par.Destfile")
    dsel = place(C.create(selectTOP, 'dest_select'), 2, 7.6)
    setp(dsel, 'top', expr="'dest_file' if parent().par.Destfile.eval() else 'dest_placeholder'")
    dest = place(C.create(nullTOP, 'DESTINATION_WORLD'), 3, 7.6); dest.inputConnectors[0].connect(dsel)
    UX = ("uX", ("parent().par.Crossing", 0, 0, 0))
    memv = glsl('membrane_vortex', MEMV, vortex, [UT, UX], 8, 3.2, MEMCOMMON)
    memd = glsl('membrane_destination', MEMD, dest, [UT, UX], 8, 7.6, MEMCOMMON)
    mem = two(addTOP, 'membrane', memv, memd, 9, 5)
    edg = glsl('edge_energy', EDGE, None, [UT, ("uE", ("parent().par.Edgebrightness", 0, 0, 0))], 8, 9.2)
    edge = place(C.create(nullTOP, 'PORTAL_EDGE'), 9, 9.2); edge.inputConnectors[0].connect(edg)
    rg = glsl('ring', RING, None, [UT, ("uR", ("parent().par.Ringbrightness", "parent().par.Amberlights", 0, 0))], 8, 10.8)
    ring = place(C.create(nullTOP, 'PORTAL_RING'), 9, 10.8); ring.inputConnectors[0].connect(rg)
    me_ = two(addTOP, 'membrane_edge', mem, edge, 10, 7)
    fin = two(overTOP, 'ring_over', ring, me_, 11, 8)        # the ring sits on top of the energy
    grade = place(C.create(levelTOP, 'final_grade'), 12, 8); grade.inputConnectors[0].connect(fin)
    out = place(C.create(nullTOP, 'PORTAL_FINAL'), 13, 8); out.inputConnectors[0].connect(grade)
    fit = place(C.create(fitTOP, 'PORTAL_FINAL_169'), 14, 8); fit.inputConnectors[0].connect(out)
    res(fit, 640, 360); setp(fit, 'fit', 'fitbest')
    out.viewer = True; out.display = True
    # check the shaders compiled
    errs = 0
    info = C.create(infoDAT, 'compile_check'); info.nodeX, info.nodeY = 0, 400
    for g in glsls:
        try:
            g.cook(force=True); info.par.op = g.path; info.cook(force=True)
            if 'ERROR' in info.text:
                errs += 1; print('PORTAL_V2: GLSL error in', g.name, '->', [l for l in info.text.splitlines() if 'ERROR' in l][:3])
        except Exception as ex: print('PORTAL_V2: could not check', g.name, ex)
    info.destroy()
    for w_ in warn: print('PORTAL_V2 note:', w_)
    def portal_use_v2():
        """feed the existing bridge output (portal_out) with the new portal - only when you are ready"""
        o = op('/project1/portal_out')
        if o is None: print('no /project1/portal_out'); return
        sel = P.op('portal_v2_select') or P.create(selectTOP, 'portal_v2_select')
        sel.par.top = C.path + '/PORTAL_FINAL_169'; sel.nodeX, sel.nodeY = o.nodeX - 200, o.nodeY + 120
        C.store('old_inputs', [i.path for i in o.inputs])
        if len(o.inputConnectors):
            o.inputConnectors[0].disconnect(); o.inputConnectors[0].connect(sel)
        print('portal_out now shows PORTAL_V2 (portal_use_old() to go back)')
    def portal_use_old():
        o = op('/project1/portal_out'); old = C.fetch('old_inputs', [])
        if o is None or not old: print('nothing to restore'); return
        o.inputConnectors[0].disconnect(); o.inputConnectors[0].connect(op(old[0])); print('portal_out back to', old[0])
    try: out.openViewer()
    except Exception: pass
    print('PORTAL_V2 built: %s/PORTAL_FINAL (%d x %d), %d shader errors. Controls on %s (page Portal). '
          'The existing portal_out / TCP bridge is untouched.' % (C.path, RES, RES, errs, C.path))
