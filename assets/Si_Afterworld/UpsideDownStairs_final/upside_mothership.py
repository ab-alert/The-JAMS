# THE ESCAPE - the second reference film: a colossal dark mothership in the Upside Down.
# World rule: the ground is overhead, so "below" the ship is the hanging city above it.
#   * mothership ~1.1 km long, hovering beneath the hanging city: greebled machinery side facing the city, deck towers
#     and antennas on the far side, rim bands, red/white running lights
#   * hundreds of cables: long ones rising from the ship into the hanging towers, U-loops sagging "down" (= up, towards
#     the overhead ground), loose ends dangling in the air, cable bundles
#   * fighter craft circling the ship, missiles fired from the city with long smoke trails
#   * cloud decks: around the ship's rim, a cloud sea beyond it, mist clinging to the bottom of the city
#   * darker, colder, high-contrast grade like the film
# Self-contained, own layer (Mothership_layer.usda next to the scene). Press Play for the fighters and missiles.
#   exec(open(r"<scene folder>/upside_mothership.py").read())
#   ship_off() / ship_on()
import math, random, os
import omni.usd, omni.kit.commands, carb.settings
from pxr import Usd, UsdGeom, UsdShade, Sdf, Gf, Vt

stage = omni.usd.get_context().get_stage()
root = stage.GetRootLayer()
F = os.path.dirname(root.realPath).replace("\\", "/") + "/"
LP = F + "Mothership_layer.usda"
layer = Sdf.Layer.FindOrOpen(LP) or Sdf.Layer.CreateNew(LP)
layer.Clear()
subs = [s_ for s_ in root.subLayerPaths if not s_.endswith("Mothership_layer.usda")]
subs.insert(0, "./Mothership_layer.usda")
root.subLayerPaths[:] = subs
stage.SetEditTarget(Usd.EditTarget(layer))

def _grade(on=True):
    s = carb.settings.get_settings()
    if not on: return
    s.set_bool("/rtx/fog/enabled", True)
    s.set_float_array("/rtx/fog/fogColor", [0.06, 0.061, 0.064]); s.set_float("/rtx/fog/fogStartDist", 60.0)
    s.set_float("/rtx/fog/fogEndDist", 3200.0); s.set_float("/rtx/fog/fogDistanceDensity", 0.4)
    s.set_bool("/rtx/raytracing/fractionalCutoutOpacity", True); s.set_bool("/rtx/post/histogram/enabled", False)
    s.set_bool("/rtx/post/colorcorr/enabled", True)
    s.set_float_array("/rtx/post/colorcorr/saturation", [0.12, 0.12, 0.12])     # almost black & white, like the film
    s.set_float_array("/rtx/post/colorcorr/contrast", [1.22, 1.22, 1.22])
    s.set_float_array("/rtx/post/colorcorr/gain", [0.9, 0.91, 0.93])
    s.set_bool("/rtx/post/tvNoise/enabled", True); s.set_bool("/rtx/post/tvNoise/enableFilmGrain", True)
    s.set_float("/rtx/post/tvNoise/filmGrainAmount", 0.04); s.set_bool("/rtx/post/tvNoise/enableVignetting", True)
    s.set_float("/rtx/post/tvNoise/vignettingStrength", 0.6)
def ship_off(): stage.MuteLayer(layer.identifier); print("Mothership: off")
def ship_on(): stage.UnmuteLayer(layer.identifier); _grade(); print("Mothership: on")

CEIL, FPS, FRAMES = 236.0, 24, 1440
R = random.Random(1130)
S = "/World/Mothership"
UsdGeom.Xform.Define(stage, S); UsdGeom.Scope.Define(stage, S + "/Looks")

# ----------------------------------------------------------------------- materials
def mat(name, color, rough=0.5, metal=0.0, emis=None):
    mp = S + "/Looks/" + name
    m = UsdShade.Material.Define(stage, mp)
    p = UsdShade.Shader.Define(stage, mp + "/pbr"); p.CreateIdAttr("UsdPreviewSurface")
    p.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color))
    p.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(rough); p.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(metal)
    if emis: p.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*emis))
    p.CreateOutput("surface", Sdf.ValueTypeNames.Token)
    m.CreateSurfaceOutput().ConnectToSource(p.ConnectableAPI(), "surface")
    return m
def smoke_mat(name, tint, emis):
    mp = S + "/Looks/" + name
    omni.kit.commands.execute("CreateMdlMaterialPrim", mtl_url="OmniPBR.mdl", mtl_name="OmniPBR", mtl_path=mp)
    sh = UsdShade.Shader(stage.GetPrimAtPath(mp + "/Shader"))
    def i(n, t, v): sh.CreateInput(n, t).Set(v)
    tex = "./textures/atmo_puff.png"
    i("diffuse_texture", Sdf.ValueTypeNames.Asset, Sdf.AssetPath(tex)); i("diffuse_tint", Sdf.ValueTypeNames.Color3f, Gf.Vec3f(tint, tint, tint))
    i("reflection_roughness_constant", Sdf.ValueTypeNames.Float, 1.0)
    i("enable_opacity", Sdf.ValueTypeNames.Bool, True); i("enable_opacity_texture", Sdf.ValueTypeNames.Bool, True)
    i("opacity_texture", Sdf.ValueTypeNames.Asset, Sdf.AssetPath(tex)); i("opacity_mode", Sdf.ValueTypeNames.Int, 0)
    i("opacity_threshold", Sdf.ValueTypeNames.Float, 0.0)
    i("enable_emission", Sdf.ValueTypeNames.Bool, True); i("emissive_color", Sdf.ValueTypeNames.Color3f, Gf.Vec3f(1, 1, 1))
    i("emissive_intensity", Sdf.ValueTypeNames.Float, emis)
    return UsdShade.Material(stage.GetPrimAtPath(mp))
M_HULL = mat("Hull", (0.035, 0.036, 0.04), 0.45, 0.75)
M_MACH = mat("Machinery", (0.06, 0.06, 0.065), 0.55, 0.6)
M_PANEL = mat("Panels", (0.11, 0.11, 0.115), 0.6, 0.4)
M_PIPE = mat("Pipes", (0.025, 0.025, 0.027), 0.35, 0.8)
M_CABLE = mat("Cables", (0.015, 0.015, 0.016), 0.55, 0.1)
M_RED = mat("RedLights", (0.4, 0, 0), 0.3, 0, (90, 3, 3))
M_WHITE = mat("WhiteLights", (1, 1, 1), 0.3, 0, (60, 62, 66))
M_ENGINE = mat("EngineGlow", (0.8, 0.9, 1.0), 0.3, 0, (30, 40, 55))
M_FLAME = mat("MissileFlame", (1, 0.8, 0.5), 0.3, 0, (300, 220, 140))
M_SMOKE = smoke_mat("Smoke", 0.55, 6.0)
M_CLOUD = smoke_mat("CloudDeck", 0.6, 9.0)

class Geo:
    def __init__(s): s.P, s.C, s.I = [], [], []
    def quad(s, pts):
        b = len(s.P); s.P += [Gf.Vec3f(*p) for p in pts]; s.C.append(4); s.I += [b, b + 1, b + 2, b + 3]
    def box(s, c, h, yaw=0.0):
        x, y, z = c; a, b, d = h; cy, sy = math.cos(yaw), math.sin(yaw)
        def w(px, py, pz): return (x + px * cy - pz * sy, y + py, z + px * sy + pz * cy)
        for q in (((a, -b, -d), (a, b, -d), (a, b, d), (a, -b, d)), ((-a, -b, d), (-a, b, d), (-a, b, -d), (-a, -b, -d)),
                  ((-a, b, -d), (-a, b, d), (a, b, d), (a, b, -d)), ((-a, -b, d), (-a, -b, -d), (a, -b, -d), (a, -b, d)),
                  ((-a, -b, d), (a, -b, d), (a, b, d), (-a, b, d)), ((a, -b, -d), (-a, -b, -d), (-a, b, -d), (a, b, -d))):
            s.quad([w(*v) for v in q])
    def tube(s, pts, r, sides=6):
        rings = []
        for i, p in enumerate(pts):
            t = (Gf.Vec3d(*pts[min(i + 1, len(pts) - 1)]) - Gf.Vec3d(*pts[max(i - 1, 0)])).GetNormalized()
            a = Gf.Vec3d(0, 0, 1) if abs(t[2]) < 0.9 else Gf.Vec3d(1, 0, 0)
            u = Gf.Cross(t, a).GetNormalized(); v = Gf.Cross(t, u)
            rings.append([tuple(Gf.Vec3d(*p) + (u * math.cos(2 * math.pi * k / sides) + v * math.sin(2 * math.pi * k / sides)) * r) for k in range(sides)])
        for i in range(len(rings) - 1):
            for k in range(sides):
                k2 = (k + 1) % sides
                s.quad([rings[i][k], rings[i + 1][k], rings[i + 1][k2], rings[i][k2]])
    def write(s, path, m):
        if not s.C: return None
        me = UsdGeom.Mesh.Define(stage, path)
        me.CreatePointsAttr(Vt.Vec3fArray(s.P)); me.CreateFaceVertexCountsAttr(s.C); me.CreateFaceVertexIndicesAttr(s.I)
        me.CreateSubdivisionSchemeAttr("none"); me.CreateDoubleSidedAttr(True)
        UsdShade.MaterialBindingAPI.Apply(me.GetPrim()).Bind(m)
        return me

# ----------------------------------------------------------------------- where the hanging city is
T0 = Usd.TimeCode.Default()
tower_bottoms = []
wp = stage.GetPrimAtPath("/World")
world_inv = UsdGeom.Xformable(wp).ComputeLocalToWorldTransform(T0).GetInverse() if wp else Gf.Matrix4d(1)
for path in ("/World/HangingCity/Towers", "/World/HangingCity/TowersDark"):
    p = stage.GetPrimAtPath(path)
    if not p: continue
    pts = UsdGeom.Mesh(p).GetPointsAttr().Get(); idx = UsdGeom.Mesh(p).GetFaceVertexIndicesAttr().Get()
    M = UsdGeom.Xformable(p).ComputeLocalToWorldTransform(T0) * world_inv
    W_ = [M.Transform(Gf.Vec3d(*q)) for q in pts]
    for b in range(0, len(idx), 24):
        vs = [W_[i] for i in idx[b:b + 24]]
        tower_bottoms.append(((min(v[0] for v in vs) + max(v[0] for v in vs)) / 2, min(v[1] for v in vs), (min(v[2] for v in vs) + max(v[2] for v in vs)) / 2))
CX, CZ = 330.0, 0.0
if tower_bottoms:
    CX = sum(t[0] for t in tower_bottoms) / len(tower_bottoms); CZ = sum(t[2] for t in tower_bottoms) / len(tower_bottoms)

# ----------------------------------------------------------------------- 1) the hull (a lens: machinery face towards the city, deck away from it)
SY = -75.0                    # centre height: under the city (its lowest towers end around y = 90), below the stairs
A, B = 560.0, 340.0           # half length (x) / half width (z)
def top_y(r): return SY + 12 + 34 * max(0.0, 1 - r ** 4) ** 0.5        # face towards the city (+Y)
def bot_y(r): return SY - 12 - 48 * max(0.0, 1 - r ** 3) ** 0.5        # face towards the void (-Y)
def ell(r, th):
    x = A * r * math.cos(th) * (1 - 0.18 * max(0.0, math.cos(th)) * r); z = B * r * math.sin(th)   # tapered bow
    return CX + x, CZ + z
hull = Geo(); NR, NT = 26, 120
for face in ("top", "bot"):
    for i in range(NR):
        r0, r1 = i / NR, (i + 1) / NR
        for j in range(NT):
            t0, t1 = 2 * math.pi * j / NT, 2 * math.pi * (j + 1) / NT
            f = top_y if face == "top" else bot_y
            q = []
            for (rr, tt) in ((r0, t0), (r1, t0), (r1, t1), (r0, t1)):
                x, z = ell(rr, tt); q.append((x, f(rr), z))
            hull.quad(q if face == "top" else q[::-1])
for j in range(NT):                                                          # rim wall
    t0, t1 = 2 * math.pi * j / NT, 2 * math.pi * (j + 1) / NT
    x0, z0 = ell(1, t0); x1, z1 = ell(1, t1)
    hull.quad([(x0, bot_y(1), z0), (x1, bot_y(1), z1), (x1, top_y(1), z1), (x0, top_y(1), z0)])
hull.write(S + "/Hull", M_HULL)

def _clear_of_stairs(x, z): return not (-40 < x < 250 and -45 < z < 45)
# greebles: machinery blocks, plates, pipe runs on the city-facing side; towers and masts on the deck side
mach, panels, pipes, reds, whites, eng = Geo(), Geo(), Geo(), Geo(), Geo(), Geo()
anchors = []                                                                 # points where cables leave the ship
for k in range(2600):
    r = math.sqrt(R.random()) * 0.97; th = R.uniform(0, 2 * math.pi)
    x, z = ell(r, th); y = top_y(r); yaw = R.choice((0.0, math.pi / 2)) + R.uniform(-0.05, 0.05)
    kind = R.random()
    if kind < 0.45:
        w, d, h = R.uniform(4, 30), R.uniform(4, 22), R.uniform(2, 14)
        mach.box((x, y + h / 2 - 1, z), (w / 2, h / 2, d / 2), yaw)
    elif kind < 0.75:
        w, d, h = R.uniform(15, 60), R.uniform(10, 40), R.uniform(0.8, 2.5)
        panels.box((x, y + h / 2, z), (w / 2, h / 2, d / 2), yaw)
    else:
        L = R.uniform(30, 160); rr_ = R.uniform(0.8, 3.5)
        pipes.box((x, y + rr_, z), (L / 2, rr_, rr_), yaw)
    if R.random() < 0.15 and _clear_of_stairs(x, z): anchors.append((x, y + 2, z))
for k in range(70):                                                          # deck: towers, masts, domes
    r = math.sqrt(R.random()) * 0.85; th = R.uniform(0, 2 * math.pi)
    x, z = ell(r, th); y = bot_y(r)
    h = R.uniform(8, 70) * (1.6 if r < 0.3 else 1.0)
    mach.box((x, y - h / 2 + 2, z), (R.uniform(3, 14), h / 2, R.uniform(3, 14)))
    if R.random() < 0.4: pipes.box((x, y - h - R.uniform(10, 40), z), (0.4, R.uniform(10, 40), 0.4))
    if R.random() < 0.5: reds.box((x, y - h, z), (0.8, 0.8, 0.8))
for band in range(3):                                                        # rim bands + running lights
    yb = SY - 8 + band * 8
    for j in range(NT):
        t0 = 2 * math.pi * (j + 0.5) / NT
        x, z = ell(1.0 + 0.004 * band, t0)
        panels.box((x, yb, z), (A * math.pi / NT * 1.1, 1.6, 2.2), t0 + math.pi / 2)
        if band == 1 and j % 4 == 0: (reds if j % 8 == 0 else whites).box((x, yb + 3, z), (0.9, 0.9, 0.9))
for k in range(12):                                                          # engine bays at the stern
    th = math.pi + (k - 5.5) * 0.06; x, z = ell(0.99, th)
    eng.box((x - 4, SY, z), (3, 9, 9))
mach.write(S + "/Machinery", M_MACH); panels.write(S + "/Panels", M_PANEL); pipes.write(S + "/Pipes", M_PIPE)
reds.write(S + "/RedLights", M_RED); whites.write(S + "/WhiteLights", M_WHITE); eng.write(S + "/Engines", M_ENGINE)

# ----------------------------------------------------------------------- 2) cables
cab = Geo()
def bez(p0, p1, p2, p3, n=26):
    out = []
    for i in range(n + 1):
        t = i / n; a, b, c, d = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3
        out.append(tuple(a * p0[k] + b * p1[k] + c * p2[k] + d * p3[k] for k in range(3)))
    return out
def _clear_of_stairs(x, z): return not (-40 < x < 250 and -45 < z < 45)        # the stairs run from (0,0,0) up to (198,218,0)
targets = [t for t in tower_bottoms if ((t[0] - CX) / A) ** 2 + ((t[2] - CZ) / B) ** 2 < 1.1 and _clear_of_stairs(t[0], t[2])] or \
          [(CX + R.uniform(-A, A) * 0.8, 110.0, CZ + R.uniform(-B, B) * 0.8) for _ in range(80)]
n_long = n_loop = n_free = 0
for k in range(170):                                                         # long cables into the hanging towers
    t = R.choice(targets); a = min(anchors, key=lambda p: (p[0] - t[0]) ** 2 + (p[2] - t[2]) ** 2 + R.uniform(0, 4e4)) if anchors else (t[0], top_y(0.5), t[2])
    for b_ in range(R.choice((1, 1, 2, 3, 5))):                              # sometimes a bundle
        off = (R.uniform(-2.5, 2.5), 0, R.uniform(-2.5, 2.5))
        p0 = (a[0] + off[0], a[1], a[2] + off[2]); p3 = (t[0] + off[0] * 0.4 + R.uniform(-3, 3), t[1] + 2, t[2] + off[2] * 0.4 + R.uniform(-3, 3))
        h = p3[1] - p0[1]; sw = R.uniform(10, 45)
        p1 = (p0[0] + R.uniform(-sw, sw), p0[1] + h * 0.35, p0[2] + R.uniform(-sw, sw)); p2 = (p3[0] + R.uniform(-sw, sw), p3[1] - h * 0.3, p3[2] + R.uniform(-sw, sw))
        cab.tube(bez(p0, p1, p2, p3), R.uniform(0.5, 2.2)); n_long += 1
for k in range(150):                                                         # U-loops: sag "down" = towards the city
    if len(anchors) < 2: break
    a = R.choice(anchors); b = min(anchors, key=lambda p: abs(math.hypot(p[0] - a[0], p[2] - a[2]) - R.uniform(25, 90)))
    sag = R.uniform(25, 140)
    p1 = (a[0], a[1] + sag * 1.3, a[2]); p2 = (b[0], b[1] + sag * 1.3, b[2])
    cab.tube(bez(a, p1, p2, b, 30), R.uniform(0.4, 1.8)); n_loop += 1
for k in range(160):                                                         # loose ends dangling in the air
    if not anchors: break
    a = R.choice(anchors); L = R.uniform(30, 160); c = R.uniform(-1, 1)
    p3 = (a[0] + R.uniform(-15, 15), a[1] + L, a[2] + R.uniform(-15, 15))
    p1 = (a[0] + c * 10, a[1] + L * 0.4, a[2]); p2 = (p3[0] - c * 12, p3[1] - L * 0.3, p3[2] + c * 8)
    cab.tube(bez(a, p1, p2, p3, 20), R.uniform(0.3, 1.4)); n_free += 1
cab.write(S + "/Cables", M_CABLE)

# ----------------------------------------------------------------------- 3) cloud decks (sprites, see-through)
clouds = Geo()
def puff(x, y, z, w, h):
    for k in range(3):
        a = math.radians(k * 60 + R.uniform(-10, 10)); tx, tz = math.cos(a) * w / 2, math.sin(a) * w / 2
        clouds.quad([(x - tx, y - h / 2, z - tz), (x + tx, y - h / 2, z + tz), (x + tx, y + h / 2, z + tz), (x - tx, y + h / 2, z - tz)])
for k in range(420):                                                         # around the ship's rim
    th = R.uniform(0, 2 * math.pi); r = R.uniform(0.85, 1.6); x1, z1 = ell(1.0, th)
    x, z = CX + (x1 - CX) * r, CZ + (z1 - CZ) * r
    w = R.uniform(60, 180); puff(x, SY + R.uniform(-30, 25), z, w, w * R.uniform(0.3, 0.55))
for k in range(260):                                                         # cloud sea beyond the ship (towards the void)
    x, z = CX + R.uniform(-1800, 1800), CZ + R.uniform(-1500, 1500)
    w = R.uniform(180, 380); puff(x, SY - R.uniform(130, 230), z, w, w * R.uniform(0.25, 0.45))
for k in range(360):                                                         # mist clinging to the hanging city's lower edge
    if tower_bottoms: t = R.choice(tower_bottoms); x, y, z = t[0] + R.uniform(-40, 40), t[1] + R.uniform(-15, 25), t[2] + R.uniform(-40, 40)
    else: x, y, z = CX + R.uniform(-600, 600), R.uniform(90, 140), CZ + R.uniform(-400, 400)
    w = R.uniform(50, 140); puff(x, y, z, w, w * R.uniform(0.3, 0.5))
m_ = clouds.write(S + "/CloudDecks", M_CLOUD)
if m_: m_.GetPrim().CreateAttribute("primvars:doNotCastShadows", Sdf.ValueTypeNames.Bool).Set(True)

# ----------------------------------------------------------------------- 4) missiles with smoke trails (fired from the city)
smoke = Geo(); trails = []
for k in range(7):
    cand = [t for t in tower_bottoms if _clear_of_stairs(t[0], t[2])]
    if cand: t = R.choice(cand); p0 = (t[0], t[1] - 4, t[2])                    # fired from the tip of a hanging tower
    else: p0 = (CX + R.uniform(-500, 500), 100.0, CZ + R.uniform(-350, 350))
    th = R.uniform(0, 2 * math.pi); hx, hz = ell(R.uniform(0.6, 1.0), th)
    p3 = (hx + R.uniform(-80, 80), top_y(0.8) + R.uniform(10, 60), hz + R.uniform(-80, 80))
    p1 = (p0[0] + R.uniform(-120, 120), p0[1] - 60, p0[2] + R.uniform(-120, 120)); p2 = (p3[0] + R.uniform(-150, 150), p3[1] + 120, p3[2] + R.uniform(-150, 150))
    path = bez(p0, p1, p2, p3, 70); trails.append(path)
    for i, p in enumerate(path[:-6]):
        w = 4 + 26 * (1 - i / len(path)) + R.uniform(-2, 2)                   # older smoke (near the launch) has spread wider
        x, y, z = p; a = R.uniform(0, math.pi)
        for kk in range(2):
            aa = a + kk * math.pi / 2; tx, tz = math.cos(aa) * w / 2, math.sin(aa) * w / 2
            smoke.quad([(x - tx, y - w / 2, z - tz), (x + tx, y - w / 2, z + tz), (x + tx, y + w / 2, z + tz), (x - tx, y + w / 2, z - tz)])
sm = smoke.write(S + "/SmokeTrails", M_SMOKE)
if sm: sm.GetPrim().CreateAttribute("primvars:doNotCastShadows", Sdf.ValueTypeNames.Bool).Set(True)

# ----------------------------------------------------------------------- 5) fighters and missiles (animated)
UsdGeom.Scope.Define(stage, S + "/Craft")
FI = UsdGeom.PointInstancer.Define(stage, S + "/Craft/Instancer"); UsdGeom.Scope.Define(stage, S + "/Craft/Instancer/Protos")
def proto_fighter(path):
    body, glow = Geo(), Geo()
    body.box((0, 0, 0), (6, 0.9, 1.1))                                       # fuselage (forward +X)
    body.box((5.5, 0.4, 0), (2.2, 0.6, 0.8))                                 # canopy / nose block
    for sz in (-1, 1):                                                       # swept delta wings
        body.quad([(3.5, 0, sz * 1.0), (-4.5, 0, sz * 1.0), (-6.5, -0.1, sz * 7.5), (-3.5, -0.1, sz * 7.5)])
        body.quad([(3.5, 0.2, sz * 1.0), (-4.5, 0.2, sz * 1.0), (-6.5, 0.1, sz * 7.5), (-3.5, 0.1, sz * 7.5)])
        body.box((-5.5, 1.4, sz * 1.6), (1.4, 1.2, 0.12))                     # twin tail fins
        glow.box((-6.2, 0, sz * 0.6), (0.2, 0.45, 0.45))                     # engines
    UsdGeom.Xform.Define(stage, path); body.write(path + "/body", M_MACH); glow.write(path + "/engines", M_ENGINE)
def proto_missile(path):
    body, fl = Geo(), Geo()
    body.box((0, 0, 0), (2.5, 0.35, 0.35)); fl.box((-3.2, 0, 0), (0.8, 0.5, 0.5))
    UsdGeom.Xform.Define(stage, path); body.write(path + "/body", M_PANEL); fl.write(path + "/flame", M_FLAME)
proto_fighter(S + "/Craft/Instancer/Protos/Fighter"); proto_missile(S + "/Craft/Instancer/Protos/Missile")
FI.CreatePrototypesRel().SetTargets([Sdf.Path(S + "/Craft/Instancer/Protos/Fighter"), Sdf.Path(S + "/Craft/Instancer/Protos/Missile")])
tracks = []                                                                  # (kind, P(t) -> point)
for k in range(14):                                                          # fighters circle beneath the ship (towards the void)
    rx, rz = R.uniform(650, 1000), R.uniform(450, 800); y0 = R.uniform(-260, -150); laps = R.choice((1, 2)); ph = R.uniform(0, 2 * math.pi)
    cw = R.choice((1, -1)); amp = R.uniform(10, 40)
    def P(t, rx=rx, rz=rz, y0=y0, laps=laps, ph=ph, cw=cw, amp=amp):
        a = ph + cw * 2 * math.pi * laps * t / (FRAMES / FPS)
        return Gf.Vec3d(CX + rx * math.cos(a), y0 + amp * math.sin(3 * a), CZ + rz * math.sin(a))
    tracks.append((0, P))
for k, path in enumerate(trails):                                            # a missile flies each trail every few seconds
    period = R.uniform(4.5, 7.0); off = R.uniform(0, period)
    def P(t, path=path, period=period, off=off):
        u = ((t + off) % period) / period * (len(path) - 1); i = min(int(u), len(path) - 2); f = u - i
        a, b = Gf.Vec3d(*path[i]), Gf.Vec3d(*path[i + 1]); return a + (b - a) * f
    tracks.append((1, P))
FI.CreateProtoIndicesAttr(Vt.IntArray([k for k, _ in tracks]))
pa, oa = FI.CreatePositionsAttr(), FI.CreateOrientationsAttr()
for f in range(0, FRAMES + 1, 2):
    t = f / FPS; pv, ov = [], []
    for kind, P in tracks:
        p = P(t); d = P(t + 0.05) - P(t - 0.05)
        fw = d.GetNormalized() if d.GetLength() > 1e-6 else Gf.Vec3d(1, 0, 0)
        if kind == 1 and d.GetLength() > 50: fw = (P(t) - P(t - 0.02)).GetNormalized() if (P(t) - P(t - 0.02)).GetLength() > 1e-6 else fw
        up = Gf.Vec3d(0, 1, 0); rr = Gf.Cross(fw, up)
        if rr.GetLength() < 1e-6: rr = Gf.Vec3d(0, 0, 1)
        rr = rr.GetNormalized(); up = Gf.Cross(rr, fw)
        q = Gf.Matrix4d(fw[0], fw[1], fw[2], 0, up[0], up[1], up[2], 0, rr[0], rr[1], rr[2], 0, 0, 0, 0, 1).ExtractRotationQuat()
        pv.append(Gf.Vec3f(p[0], p[1], p[2])); ov.append(Gf.Quath(q.GetReal(), Gf.Vec3h(q.GetImaginary())))
    pa.Set(Vt.Vec3fArray(pv), f); oa.Set(Vt.QuathArray(ov), f)

_grade()
layer.Save()
stage.SetEditTarget(Usd.EditTarget(root))
print("Mothership: hull + %d anchors, %d long cables, %d loops, %d loose ends, %d smoke trails, %d fighters - ship_off()/ship_on()"
      % (len(anchors), n_long, n_loop, n_free, len(trails), 14))
