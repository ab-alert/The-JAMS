# THE ESCAPE - the mothership cables become giant bioluminescent vines hanging from the upside-down city.
#   * the round "disc" (mothership hull) is removed by default: the vines now HANG from the towers of the overhead city
#     (world rule: everything hangs from the ground above). Their lower ends are free, tapered tips with glowing seed pods.
#   * mostly greens (7 greens, dark -> light, cool -> warm) with a few warm amber / lime accents; few real lights
#   * 2-3 twisted strands per vine, dark wood with a moss-gold sheen
#   * glowing veins spiralling along every vine, emerald near the city fading to lime at the tips
#   * iridescent leaves (4 shapes) + some glowing leaves, pale-green and amber luminous flowers, lime pods, amber berries, curly tendrils
#   * drifting glowing spores around the vines (animated, also in Movie Capture)
# Every vine keeps its old cable path, so nothing new crosses the stairs or the camera. Own layer (Vines_layer.usda).
#   exec(open(r"<scene folder>/upside_vines.py").read())
#   vines_off() -> cables + disc back      disc_on() / disc_off() -> show / hide the mothership disc only
import os, math, random
import numpy as np
import omni.usd, carb.settings
from pxr import Usd, UsdGeom, UsdShade, UsdLux, Sdf, Gf, Vt

SRC = "/World/Mothership/Cables"
DISC_OFF = True         # hide the mothership disc (hull, machinery, its lights)
LEAF_EVERY = 6.0        # metres between leaf clusters (smaller = leafier)
LEAF_SIZE = 1.0
FLOWER_EVERY = 40.0     # metres between flowers
TENDRILS = 1800
SPORE_GROUPS = 60
GLOW = 0.45             # brightness of everything that glows (veins, flowers, pods, spores)
LIT_FRACTION = 0.025    # share of vines that really emit light (lights the leaves / towers around them)
MAX_LIGHTS = 12         # cap on real lights (performance)
LIGHT_POWER = 25000.0   # intensity of each plant light (too bright -> 10000, too dark -> 60000)
SAT = 0.7               # grade saturation (mothership look was 0.12 = almost B&W)
DISC_PARTS = ("Hull", "Machinery", "Panels", "Pipes", "RedLights", "WhiteLights", "Engines")

stage = omni.usd.get_context().get_stage()
root = stage.GetRootLayer()
F = os.path.dirname(root.realPath).replace("\\", "/") + "/"
LP = F + "Vines_layer.usda"
layer = Sdf.Layer.FindOrOpen(LP) or Sdf.Layer.CreateNew(LP)
layer.Clear()
subs = [s_ for s_ in root.subLayerPaths if not s_.endswith("Vines_layer.usda")]
subs.insert(0, "./Vines_layer.usda")
root.subLayerPaths[:] = subs
R = random.Random(1201)

src = stage.GetPrimAtPath(SRC)
if not src: raise RuntimeError("Vines: %s not found - run upside_mothership.py first" % SRC)
parent = str(src.GetParent().GetPath())
def _disc(vis):
    stage.SetEditTarget(Usd.EditTarget(layer))
    for n in DISC_PARTS:
        p = stage.GetPrimAtPath(parent + "/" + n)
        if p: (UsdGeom.Imageable(p).MakeVisible if vis else UsdGeom.Imageable(p).MakeInvisible)()
    layer.Save(); stage.SetEditTarget(Usd.EditTarget(root))
def disc_on(): _disc(True); print("Mothership disc: on")
def disc_off(): _disc(False); print("Mothership disc: off")
def vines_off(): stage.MuteLayer(layer.identifier); print("Vines: off (cables + disc back)")
def vines_on(): stage.UnmuteLayer(layer.identifier); print("Vines: on")

mesh = UsdGeom.Mesh(src)
P = np.array(mesh.GetPointsAttr().Get(), dtype=np.float64)
I = np.array(mesh.GetFaceVertexIndicesAttr().Get(), dtype=np.int64).reshape(-1, 4)
M = np.array(UsdGeom.Xformable(src).ComputeLocalToWorldTransform(Usd.TimeCode.Default()))

# ---------------------------------------------------------------- recover the cable centre lines (start = at the ship)
nseg = len(I) // 6
Q = P[I[:nseg * 6]].reshape(nseg, 6, 4, 3)
c0 = Q[:, :, 0, :].mean(1); c1 = Q[:, :, 1, :].mean(1)
rad = np.linalg.norm(Q[:, 0, 0, :] - c0, axis=1)
chains, cur = [], None
for j in range(nseg):
    if cur is None or np.linalg.norm(c0[j] - cur["p"][-1]) > 1e-3:
        cur = dict(p=[c0[j]], r=[rad[j]]); chains.append(cur)
    cur["p"].append(c1[j]); cur["r"].append(rad[j])
chains = [dict(p=np.array(c["p"]), r=np.array(c["r"])) for c in chains if len(c["p"]) > 2]

# which ends sit on the ship (hull box) / in the city (tower bottoms)?
hull = stage.GetPrimAtPath(parent + "/Hull")
if hull:
    hb = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ["default", "render"]).ComputeLocalBound(hull).ComputeAlignedRange()
    H_LO, H_HI = np.array(hb.GetMin()) - 6, np.array(hb.GetMax()) + 6
else:
    H_LO, H_HI = np.array([-1e9, -170.0, -1e9]), np.array([1e9, 20.0, 1e9])
def on_ship(p): return bool(np.all(p >= H_LO) and np.all(p <= H_HI))
# tower bottoms of the hanging city (same source the mothership used to aim its long cables), in the cables' space
tb = []
boxes = []                                                                # tower boxes: xmin xmax ymin ymax zmin zmax
Minv = np.linalg.inv(M)
for path in ("/World/HangingCity/Towers", "/World/HangingCity/TowersDark"):
    tp = stage.GetPrimAtPath(path)
    if not tp: continue
    pts = np.array(UsdGeom.Mesh(tp).GetPointsAttr().Get(), dtype=np.float64)
    ix = np.array(UsdGeom.Mesh(tp).GetFaceVertexIndicesAttr().Get(), dtype=np.int64)
    Mt = np.array(UsdGeom.Xformable(tp).ComputeLocalToWorldTransform(Usd.TimeCode.Default()))
    W_ = (np.c_[pts, np.ones(len(pts))] @ Mt @ Minv)[:, :3]
    for b0 in range(0, len(ix) - 23, 24):
        vs = W_[ix[b0:b0 + 24]]
        tb.append([(vs[:, 0].min() + vs[:, 0].max()) / 2, vs[:, 1].min(), (vs[:, 2].min() + vs[:, 2].max()) / 2])
        boxes.append([vs[:, 0].min(), vs[:, 0].max(), vs[:, 1].min(), vs[:, 1].max(), vs[:, 2].min(), vs[:, 2].max()])
tb = np.array(tb) if tb else None
def in_city(p):
    if tb is None: return p[1] > H_HI[1] + 120                       # fallback: far above the ship
    return bool(np.min(np.linalg.norm(tb - p, axis=1)) < 14.0)
kind = {"long": 0, "loop": 0, "loose": 0}
for c in chains:
    a, b = on_ship(c["p"][0]), on_ship(c["p"][-1])
    c["kind"] = "loop" if (a and b) else ("long" if in_city(c["p"][-1]) else "loose")
    kind[c["kind"]] += 1
print("Vines: %d cables (long %d, loops %d, loose ends %d)" % (len(chains), kind["long"], kind["loop"], kind["loose"]))

# ---------------------------------------------------------------- helpers
def resample(p, r, k=3):
    op, orr = [p[0]], [r[0]]
    for i in range(len(p) - 1):
        for s in range(1, k + 1):
            t = s / k; op.append(p[i] * (1 - t) + p[i + 1] * t); orr.append(r[i] * (1 - t) + r[i + 1] * t)
    return np.array(op), np.array(orr)

def frames(p):
    t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9
    u = np.zeros_like(p); a = np.array([0.0, 0.0, 1.0]) if abs(t[0][2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    u[0] = np.cross(t[0], a); u[0] /= np.linalg.norm(u[0])
    for i in range(1, len(p)):
        v = u[i - 1] - t[i] * np.dot(u[i - 1], t[i]); n = np.linalg.norm(v)
        u[i] = v / n if n > 1e-6 else u[i - 1]
    return t, u, np.cross(t, u)

class Tubes:
    def __init__(s): s.P, s.C, s.I, s.K = [], [], [], []; s.n = 0
    def add(s, pts, radii, sides, col=None):
        t, u, v = frames(pts)
        ang = np.linspace(0, 2 * np.pi, sides, endpoint=False)
        ring = pts[:, None, :] + radii[:, None, None] * (u[:, None, :] * np.cos(ang)[None, :, None] + v[:, None, :] * np.sin(ang)[None, :, None])
        b = s.n; L = len(pts)
        s.P.append(ring.reshape(-1, 3)); s.n += L * sides
        if col is not None: s.K.append(np.repeat(col, sides, axis=0))
        i = np.arange(L - 1)[:, None]; k = np.arange(sides)[None, :]; k2 = (k + 1) % sides
        s.I.append(np.stack([b + i * sides + k, b + (i + 1) * sides + k, b + (i + 1) * sides + k2, b + i * sides + k2], -1).reshape(-1))
        s.C.append(np.full((L - 1) * sides, 4))
    def write(s, path, mat):
        if not s.P: return None
        m = UsdGeom.Mesh.Define(stage, path)
        m.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(np.ascontiguousarray(np.concatenate(s.P), dtype=np.float32)))
        m.CreateFaceVertexCountsAttr(Vt.IntArray.FromNumpy(np.concatenate(s.C).astype(np.int32)))
        m.CreateFaceVertexIndicesAttr(Vt.IntArray.FromNumpy(np.concatenate(s.I).astype(np.int32)))
        m.CreateSubdivisionSchemeAttr("none"); m.CreateDoubleSidedAttr(True)
        if s.K:
            pv = UsdGeom.PrimvarsAPI(m).CreatePrimvar("glowColor", Sdf.ValueTypeNames.Color3fArray, UsdGeom.Tokens.vertex)
            pv.Set(Vt.Vec3fArray.FromNumpy(np.ascontiguousarray(np.concatenate(s.K), dtype=np.float32)))
        UsdShade.MaterialBindingAPI.Apply(m.GetPrim()).Bind(mat)
        return m

def in_stairs(p):
    w = np.array([p[0], p[1], p[2], 1.0]) @ M
    return -45 < w[0] < 255 and -50 < w[2] < 50 and w[1] < 245

def basis_quat(X, T):
    X = X / (np.linalg.norm(X) + 1e-9)
    Y = np.cross(X, T); n = np.linalg.norm(Y)
    if n < 1e-3: Y = np.cross(X, [0.0, 1.0, 0.0]); n = np.linalg.norm(Y) + 1e-9
    Y = Y / n
    if R.random() < 0.5: Y = -Y
    Z = np.cross(X, Y)
    q = Gf.Matrix4d(*map(float, X), 0, *map(float, Y), 0, *map(float, Z), 0, 0, 0, 0, 1).ExtractRotationQuat()
    return Gf.Quath(q.GetReal(), Gf.Vec3h(q.GetImaginary()))

# ---------------------------------------------------------------- materials
stage.SetEditTarget(Usd.EditTarget(layer))
V = parent + "/Vines"
UsdGeom.Xform.Define(stage, V); UsdGeom.Scope.Define(stage, V + "/Looks")
def mat(name, color, rough, spec=None, coat=0.0, emis=None, metal=0.0, glow_primvar=False, opacity=None):
    mp = V + "/Looks/" + name
    m = UsdShade.Material.Define(stage, mp)
    p = UsdShade.Shader.Define(stage, mp + "/pbr"); p.CreateIdAttr("UsdPreviewSurface")
    def inp(n, t, v): p.CreateInput(n, t).Set(v)
    inp("diffuseColor", Sdf.ValueTypeNames.Color3f, Gf.Vec3f(*color)); inp("roughness", Sdf.ValueTypeNames.Float, rough)
    inp("metallic", Sdf.ValueTypeNames.Float, metal)
    if spec:
        inp("useSpecularWorkflow", Sdf.ValueTypeNames.Int, 1); inp("specularColor", Sdf.ValueTypeNames.Color3f, Gf.Vec3f(*spec))
    if coat:
        inp("clearcoat", Sdf.ValueTypeNames.Float, coat); inp("clearcoatRoughness", Sdf.ValueTypeNames.Float, 0.08)
    if opacity is not None: inp("opacity", Sdf.ValueTypeNames.Float, opacity)
    if emis: inp("emissiveColor", Sdf.ValueTypeNames.Color3f, Gf.Vec3f(*[c * GLOW for c in emis]))
    if glow_primvar:
        r_ = UsdShade.Shader.Define(stage, mp + "/glow"); r_.CreateIdAttr("UsdPrimvarReader_float3")
        r_.CreateInput("varname", Sdf.ValueTypeNames.Token).Set("glowColor")
        r_.CreateInput("fallback", Sdf.ValueTypeNames.Float3).Set(Gf.Vec3f(0.5, 2.0, 2.0))
        p.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).ConnectToSource(r_.ConnectableAPI(), "result", UsdShade.AttributeType.Output)
        r_.CreateOutput("result", Sdf.ValueTypeNames.Float3)
    p.CreateOutput("surface", Sdf.ValueTypeNames.Token)
    m.CreateSurfaceOutput().ConnectToSource(p.ConnectableAPI(), "surface")
    return m
N_ROOTS = 9             # colossal limbs that grow THROUGH the towers (city + plant grown together)
ROOT_R = (4.5, 9.0)     # their radius (m)
N_GIANT = 7             # extra giant vines that hang down, hook round and wind back up around themselves
GIANT_R = (3.0, 6.0)    # their thickness (radius, m)
VEIN_SHARE = 0.25       # share of vines with a glowing vein (the rest are plain dark wood)
# bark tones (dark -> less dark): each vine gets one, so neighbouring vines differ
BARKC = [("Char", (0.008, 0.009, 0.006), 3.0), ("DarkWood", (0.018, 0.014, 0.008), 3.0), ("BlackMoss", (0.010, 0.018, 0.008), 3.0),
         ("Moss", (0.022, 0.035, 0.012), 1.5), ("OldWood", (0.035, 0.03, 0.02), 1.0)]
M_BARKS = [mat("Bark" + n, c, 0.7, spec=(0.03, 0.035, 0.02), coat=0.15) for n, c, _ in BARKC]
BARK_W = [w for _, _, w in BARKC]
M_TEND = mat("Tendril", (0.02, 0.04, 0.012), 0.6, spec=(0.03, 0.05, 0.02), coat=0.1)
M_VEIN = mat("Veins", (0.05, 0.05, 0.05), 0.4, glow_primvar=True)
# leaf greens: dark -> light, cool -> warm (weights = how often each appears)
LEAFC = [("Forest", (0.006, 0.022, 0.006), 7.0), ("Moss", (0.020, 0.038, 0.008), 5.0), ("Emerald", (0.006, 0.06, 0.022), 3.0),
         ("Jade", (0.03, 0.09, 0.05), 1.2), ("Olive", (0.045, 0.05, 0.012), 2.0), ("Teal", (0.005, 0.045, 0.038), 1.2),
         ("Lime", (0.08, 0.14, 0.015), 0.6)]
M_LEAVES = [mat("Leaf" + n, c, 0.55, spec=tuple(min(0.12, x * 0.9 + 0.01) for x in c), coat=0.15) for n, c, _ in LEAFC]
LEAF_W = [w for _, _, w in LEAFC]
M_LEAFG = mat("LeafGlow", (0.06, 0.18, 0.04), 0.4, emis=(0.18, 0.6, 0.08))
M_PETAL = mat("PetalPale", (0.45, 0.5, 0.2), 0.35, coat=1.0, emis=(0.8, 1.0, 0.25))           # pale yellow-green
M_PETAL2 = mat("PetalAmber", (0.5, 0.3, 0.05), 0.35, coat=1.0, emis=(1.5, 0.75, 0.1))         # warm accent
M_HEART = mat("FlowerHeart", (1.0, 0.8, 0.3), 0.3, emis=(3.0, 2.3, 0.5))
M_POD = mat("Pod", (0.2, 0.45, 0.08), 0.15, coat=1.0, emis=(0.7, 2.2, 0.35))
M_BERRY = mat("Berry", (0.5, 0.25, 0.03), 0.2, coat=1.0, emis=(2.2, 0.9, 0.12))
M_SPORE = mat("Spore", (0.8, 0.95, 0.6), 0.5, emis=(1.7, 2.6, 0.8))
CY, MG = np.array([0.15, 2.0, 0.7]) * GLOW, np.array([1.5, 1.9, 0.2]) * GLOW      # emerald at the city end -> lime at the tips

# ---------------------------------------------------------------- vines
strands, veins, tend = [Tubes() for _ in BARKC], Tubes(), Tubes()
inst = {"leaf": ([], [], [], []), "deco": ([], [], [], [])}          # pos, rot, scale, proto index
def put(kind_, idx, pos, rot, sc):
    a = inst[kind_]; a[0].append(Gf.Vec3f(*map(float, pos))); a[1].append(rot); a[2].append(Gf.Vec3f(sc, sc, sc)); a[3].append(idx)
spots = []
lights = []
used = 0

# ---------------------------------------------------------------- giant vines: down from a tower, hook, wind back up
def giant_path(top, D, rG):
    n, m = 70, 60
    ph, ph2 = R.uniform(0, 6.28), R.uniform(0, 6.28)
    coil, turns = R.uniform(5, 12), R.uniform(1.0, 2.2)
    desc = np.array([[top[0] + coil * f_ * math.cos(2 * math.pi * turns * f_ + ph), top[1] - D * f_,
                      top[2] + coil * f_ * math.sin(2 * math.pi * turns * f_ + ph)] for f_ in np.linspace(0, 1, n)])
    # a little dip past the bottom so the hook is round, not a kink
    dvec = desc[-1] - desc[-2]; dvec /= np.linalg.norm(dvec) + 1e-9
    side = np.cross(dvec, [0.0, 0.0, 1.0]); side /= np.linalg.norm(side) + 1e-9
    hook = np.array([desc[-1] + dvec * 9 * math.sin(math.pi * a) + side * 9 * (1 - math.cos(math.pi * a)) for a in np.linspace(0.1, 1.0, 8)])
    t_, u_, v_ = frames(desc)
    Rh, up, wind = rG * 1.9, R.uniform(0.55, 0.85), R.uniform(2.0, 3.5)
    ret = []
    for g in np.linspace(0, 1, m):
        idx = int((1 - g * up) * (n - 1))
        a = 2 * math.pi * wind * g + ph2
        hel = desc[idx] + (u_[idx] * math.cos(a) + v_[idx] * math.sin(a)) * Rh
        w = min(1.0, g / 0.25); w = w * w * (3 - 2 * w)                    # leave the hook smoothly, then wrap tight
        ret.append(hook[-1] * (1 - w) + hel * w)
    ret = np.array(ret)
    rd = rG * (1 - 0.3 * np.linspace(0, 1, n))
    rh = np.full(len(hook), rG * 0.72)
    rt = rG * (0.72 * (1 - np.linspace(0, 1, m)) + 0.06)
    pts = np.concatenate([ret[::-1], hook[::-1], desc[::-1]])                # tip -> wound part -> hook -> city
    rad_ = np.concatenate([rt[::-1], rh[::-1], rd[::-1]])
    return pts, rad_
giants = []
tops = [q for q in (tb if tb is not None else [c["p"][-1] for c in chains if c["kind"] == "long"])]
R.shuffle(tops)
for top in tops:
    if len(giants) >= N_GIANT: break
    top = np.array(top, dtype=float)
    if any(np.linalg.norm(top[[0, 2]] - g_["top"][[0, 2]]) < 60 for g_ in giants): continue     # spread them out
    pts, rad_ = giant_path(top, R.uniform(90, 170), R.uniform(*GIANT_R))
    if any(in_stairs(q) for q in pts[::3]): continue
    giants.append(dict(p=pts, r=rad_, kind="long", giant=True, top=top))
print("Vines: %d giant hooked vines" % len(giants))

# ---------------------------------------------------------------- colossal roots threaded through the towers
cam_local = None
try:                                                                         # keep clear of the UpsideCam flight path
    cx_ = UsdGeom.Xformable(stage.GetPrimAtPath("/World/UpsideCam"))
    t0_, t1_ = stage.GetStartTimeCode(), stage.GetEndTimeCode()
    cw = np.array([list(cx_.ComputeLocalToWorldTransform(Usd.TimeCode(fr)).ExtractTranslation()) for fr in np.arange(t0_, max(t1_, t0_ + 1) + 1, 4)])
    cam_local = (np.c_[cw, np.ones(len(cw))] @ Minv)[:, :3]
except Exception as e:
    print("Vines: camera path not read (", e, ")")
def blocked(pts, rads):
    for q, rq in zip(pts[::2], rads[::2]):
        w = np.array([q[0], q[1], q[2], 1.0]) @ M
        if -45 - rq < w[0] < 255 + rq and -50 - rq < w[2] < 50 + rq and w[1] < 245 + rq: return True
        if cam_local is not None and np.min(np.linalg.norm(cam_local - q, axis=1)) < rq + 25: return True
    return False
def catmull(cp, per=10):
    cp = [cp[0]] + list(cp) + [cp[-1]]; out = []
    for i in range(1, len(cp) - 2):
        p0, p1, p2, p3 = (np.array(cp[j], dtype=float) for j in (i - 1, i, i + 1, i + 2))
        for k in range(per):
            t = k / per
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(np.array(cp[-2], dtype=float))
    return np.array(out)
B_ = np.array(boxes) if boxes else None
roots = []
if B_ is not None and len(B_) > 3:
    ctr = np.c_[(B_[:, 0] + B_[:, 1]) / 2, (B_[:, 2] + B_[:, 3]) / 2, (B_[:, 4] + B_[:, 5]) / 2]
    big = [i for i in range(len(B_)) if (B_[i, 3] - B_[i, 2]) > 40 and (B_[i, 1] - B_[i, 0]) > 10]
    R.shuffle(big)
    def near(i, excl):
        d = np.linalg.norm(ctr[:, [0, 2]] - ctr[i, [0, 2]], axis=1)
        cand = [j for j in big if 40 < d[j] < 170 and j not in excl]
        return min(cand, key=lambda j: d[j] + R.uniform(0, 40)) if cand else None
    for a in big:
        if sum(1 for r_ in roots if r_.get("root")) >= N_ROOTS: break
        b = near(a, {a}); c_ = near(b, {a, b}) if b is not None else None
        if c_ is None: continue
        rG = R.uniform(*ROOT_R)
        A, Bb, Cc = B_[a], B_[b], B_[c_]
        ha, hb, hc = A[3] - A[2], Bb[3] - Bb[2], Cc[3] - Cc[2]
        cp = [ctr[a] * [1, 0, 1] + [0, A[3] + 12, 0],                                       # out of the overhead ground...
              ctr[a] * [1, 0, 1] + [0, A[2] + ha * R.uniform(0.45, 0.7), 0]]                # ...straight down inside tower A
        # wrap 1.25 turns around tower B, sliding down it
        rx, rz = (Bb[1] - Bb[0]) / 2 + rG * 0.9, (Bb[5] - Bb[4]) / 2 + rG * 0.9
        a0 = math.atan2(ctr[a][2] - ctr[b][2], ctr[a][0] - ctr[b][0]); y0 = Bb[2] + hb * 0.75
        for k in range(7):
            ang = a0 + k / 6 * 2.5 * math.pi * R.choice((1, 1))
            cp.append([ctr[b][0] + rx * math.cos(ang), y0 - hb * 0.35 * k / 6, ctr[b][2] + rz * math.sin(ang)])
        # pierce straight through tower C and droop out of the far side
        dirc = (ctr[c_] - np.array(cp[-1])) * [1, 0, 1]; dirc /= np.linalg.norm(dirc) + 1e-9
        yc = Cc[2] + hc * R.uniform(0.3, 0.6)
        cp += [ctr[c_] * [1, 0, 1] - dirc * ((Cc[1] - Cc[0]) / 2 + 15) + [0, yc, 0], ctr[c_] * [1, 0, 1] + [0, yc, 0],
               ctr[c_] * [1, 0, 1] + dirc * ((Cc[1] - Cc[0]) / 2 + 20) + [0, yc - 10, 0],
               ctr[c_] * [1, 0, 1] + dirc * ((Cc[1] - Cc[0]) / 2 + 40) + [0, yc - R.uniform(40, 80), 0]]
        pts = catmull(cp, 9)
        f_ = np.linspace(0, 1, len(pts))
        rad_ = rG * (1.0 - 0.75 * f_ ** 1.5) + 0.3
        if blocked(pts, rad_): continue
        roots.append(dict(p=pts[::-1].copy(), r=rad_[::-1].copy(), kind="long", giant=True, root=True))     # tip first
        # side branches: from the limb into the nearest tower bottom, or hanging free
        for _ in range(R.randint(3, 5)):
            i = R.randint(int(len(pts) * 0.15), int(len(pts) * 0.75)); p0 = pts[i]
            d = np.linalg.norm(np.array(tb) - p0, axis=1); d[d < 15] = 1e9; j = int(np.argmin(d))
            rb = rad_[i] * R.uniform(0.25, 0.4)
            if d[j] < 140 and R.random() < 0.6:
                end = np.array(tb[j]) + [R.uniform(-3, 3), R.uniform(5, 25), R.uniform(-3, 3)]         # into a tower from below
            else:
                end = p0 + [R.uniform(-40, 40), -R.uniform(40, 90), R.uniform(-40, 40)]               # hanging down
            mid = (p0 + end) / 2 + [R.uniform(-15, 15), -R.uniform(10, 30), R.uniform(-15, 15)]
            bp = catmull([p0, mid, end], 10)
            br = rb * (1 - 0.8 * np.linspace(0, 1, len(bp))) + 0.15
            if blocked(bp, br): continue
            roots.append(dict(p=bp[::-1].copy(), r=br[::-1].copy(), kind="long", giant=True))
giants = [g_ for g_ in giants if not blocked(g_["p"], g_["r"])]                  # hooked giants: also off the camera path
print("Vines: %d colossal roots / branches through the towers" % len(roots))
giants += roots
for c in chains + giants:
    if DISC_OFF and c["kind"] in ("loop", "loose"): continue                # nothing left to hang from
    p, r = resample(c["p"], c["r"])
    if DISC_OFF and not c.get("giant"):                                     # free lower end: cut at a random height + taper
        cut = int(len(p) * R.uniform(0.08, 0.5)); p, r = p[cut:], r[cut:]
    if len(p) < 4: continue
    used += 1
    t, u, v = frames(p)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]); Ltot = s[-1]
    f = s / max(Ltot, 1e-6)                                                  # 0 = lower tip, 1 = city end
    taper = np.ones_like(f) if c.get("giant") else (np.clip(0.2 + f / 0.3 * 0.8, 0.2, 1.0) if DISC_OFF else np.ones_like(f))
    girth = 1.0 if c.get("giant") else math.exp(R.gauss(0.0, 0.55))                                     # some vines thin as rope, some trunk-thick
    knots = 1.0 + 0.25 * np.sin(s * R.uniform(0.05, 0.12) + R.uniform(0, 6)) + 0.12 * np.sin(s * 0.53 + R.uniform(0, 6))
    rr = np.maximum(r, 0.25) * taper * girth * knots
    tone = R.choices(range(len(BARKC)), BARK_W)[0]
    has_vein = R.random() < VEIN_SHARE
    vein_k = R.uniform(0.25, 0.7)
    ns = 4 if c.get("giant") else (3 if rr.mean() > 0.9 else 2)
    pitch = np.maximum(10.0 * np.maximum(r, 0.25), 6.0)
    lit = len(lights) < MAX_LIGHTS and R.random() < LIT_FRACTION and not any(in_stairs(q) for q in p[::4])
    boost = (3.0 if lit else 1.0) * vein_k
    if lit: has_vein = True
    if lit:                                                                  # real lights along a glowing vine
        for fl, colr in ((0.12, (1.0, 0.85, 0.45)), (0.5, (0.75, 1.0, 0.35)), (0.88, (0.45, 1.0, 0.55))):
            i = min(int(fl * (len(p) - 1)), len(p) - 1)
            if len(lights) < MAX_LIGHTS: lights.append((p[i] + u[i] * (rr[i] + 1.5), colr))
    for k in range(ns):
        th = 2 * np.pi * s / pitch + k * 2 * np.pi / ns
        wob = 0.12 * rr * np.sin(s * 0.37 + k * 1.7)
        off = (u * np.cos(th)[:, None] + v * np.sin(th)[:, None]) * (rr * 0.5 + wob)[:, None]
        strands[tone].add(p + off, rr * {2: 0.55, 3: 0.47, 4: 0.42}[ns] * (0.85 + 0.15 * np.sin(s * 0.21 + k)), 6)
        # glowing vein running in the groove between strands
        th2 = th + np.pi / ns
        offv = (u * np.cos(th2)[:, None] + v * np.sin(th2)[:, None]) * (rr * 0.62)[:, None]
        col = boost * (MG[None, :] * (1 - f[:, None]) + CY[None, :] * f[:, None]) * (0.6 + 0.4 * np.sin(s * 0.9 + k)[:, None] ** 2)
        if has_vein: veins.add(p + offv, np.full(len(p), 0.04) + rr * 0.04, 4, col)
    # leaves, flowers, pods along the vine
    d = R.uniform(0, LEAF_EVERY); nextf = R.uniform(0, FLOWER_EVERY); fe = FLOWER_EVERY * (0.35 if lit else 1.0)
    while d < Ltot:
        i = min(int(np.searchsorted(s, d)), len(p) - 1)
        for _ in range(R.choice((1, 2, 2, 3))):
            a = R.uniform(0, 2 * math.pi); out = u[i] * math.cos(a) + v[i] * math.sin(a)
            base = p[i] + out * rr[i] * 0.85
            if in_stairs(base): continue
            X = out * 0.8 + t[i] * R.uniform(-0.6, 0.6) + np.array([0, R.uniform(-0.3, 0.5), 0])
            sc = float(LEAF_SIZE * (1.6 + min(rr[i], 2.5) * 1.6) * R.uniform(0.6, 1.4))
            li = len(LEAFC) * 4 if R.random() < 0.03 else R.choices(range(len(LEAFC)), LEAF_W)[0] * 4 + R.randrange(4)
            put("leaf", li, base, basis_quat(X, t[i]), sc)
        if d >= nextf:                                                       # a flower (petals face outward / down)
            a = R.uniform(0, 2 * math.pi); out = u[i] * math.cos(a) + v[i] * math.sin(a)
            base = p[i] + out * rr[i] * 0.9
            if not in_stairs(base):
                X = out * 0.6 + np.array([0, -0.8, 0])
                put("deco", 3 if R.random() < 0.3 else 0, base, basis_quat(X, t[i]), float(R.uniform(1.6, 3.2) * (0.8 + rr[i] * 0.3)))
            if R.random() < 0.5 and not in_stairs(base):                     # berries next to it
                put("deco", 2, p[i] + out * rr[i], basis_quat(np.array([0, -1.0, 0]) + out * 0.3, t[i]), float(R.uniform(1.0, 1.8)))
            nextf += fe * R.uniform(0.5, 1.5)
        if R.random() < 0.12: spots.append((p[i], t[i], u[i] * math.cos(d) + v[i] * math.sin(d), rr[i]))
        d += LEAF_EVERY * R.uniform(0.5, 1.5)
    if DISC_OFF and not in_stairs(p[0]):                                     # glowing seed pods hanging under the free tip
        for q_ in range(R.randint(3, 6)):
            off = np.array([R.uniform(-1.5, 1.5), -R.uniform(0.5, 4.0), R.uniform(-1.5, 1.5)])
            put("deco", 1, p[0] + off, basis_quat(np.array([0, -1.0, 0]) + off * 0.15, t[0]), float(R.uniform(1.2, 2.6)))

R.shuffle(spots)
for (p0, t0, out, r0) in spots[:TENDRILS]:
    L = R.uniform(4, 14) * (0.6 + r0 * 0.4); n = 16
    side = np.cross(out, t0); side /= np.linalg.norm(side) + 1e-9
    pts = []
    for j in range(n):
        fj = j / (n - 1); turn = fj * R.uniform(1.2, 2.4) * 2 * math.pi; cr = L * 0.25 * (1 - fj * 0.8)
        pts.append(p0 + out * (r0 * 0.8 + L * fj * 0.7) + (side * math.cos(turn) + t0 * math.sin(turn)) * cr * fj)
    pts = np.array(pts)
    if in_stairs(pts[-1]) or in_stairs(pts[0]): continue
    tend.add(pts, np.linspace(0.18 + r0 * 0.05, 0.03, n), 4)

for k_, (n_, _, _) in enumerate(BARKC): strands[k_].write(V + "/Stems_" + n_, M_BARKS[k_])
veins.write(V + "/Veins", M_VEIN); tend.write(V + "/Tendrils", M_TEND)

# ---------------------------------------------------------------- models for leaves / flowers / pods (blade along +X)
def grid_leaf(pts, cnt, idx, length, width, curl, yaw=0.0, lift=0.0):
    cy_, sy_ = math.cos(yaw), math.sin(yaw); nx, nz = 9, 4; b = len(pts)
    for i in range(nx + 1):
        x = i / nx; hw = width * (math.sin(math.pi * min(x * 1.08, 1.0)) ** 0.75)
        for j in range(nz + 1):
            z = (j / nz * 2 - 1) * hw; y = curl * x * x + 0.25 * abs(z) + lift * x
            X, Z = x * length, z * length
            pts.append((X * cy_ - Z * sy_, y * length, X * sy_ + Z * cy_))
    for i in range(nx):
        for j in range(nz):
            a0 = b + i * (nz + 1) + j; idx += [a0, a0 + nz + 1, a0 + nz + 2, a0 + 1]; cnt.append(4)
def blob(pts, cnt, idx, c, rx, ry, rz, nu=10, nv=7):
    b = len(pts)
    for j in range(nv + 1):
        ph = math.pi * j / nv
        for i in range(nu):
            th = 2 * math.pi * i / nu
            pts.append((c[0] + rx * math.sin(ph) * math.cos(th), c[1] + ry * math.cos(ph), c[2] + rz * math.sin(ph) * math.sin(th)))
    for j in range(nv):
        for i in range(nu):
            i2 = (i + 1) % nu; a0 = b + j * nu
            idx += [a0 + i, a0 + nu + i, a0 + nu + i2, a0 + i2]; cnt.append(4)
def mk(path, parts):
    UsdGeom.Xform.Define(stage, path)
    for k, (fn, matl) in enumerate(parts):
        pts, cnt, idx = [], [], []; fn(pts, cnt, idx)
        m = UsdGeom.Mesh.Define(stage, "%s/m%d" % (path, k))
        m.CreatePointsAttr(Vt.Vec3fArray([Gf.Vec3f(*map(float, q)) for q in pts])); m.CreateFaceVertexCountsAttr(cnt); m.CreateFaceVertexIndicesAttr(idx)
        m.CreateSubdivisionSchemeAttr("none"); m.CreateDoubleSidedAttr(True)
        UsdShade.MaterialBindingAPI.Apply(m.GetPrim()).Bind(matl)

def instancer(path, protos, data):
    pi_ = UsdGeom.PointInstancer.Define(stage, path)
    pr = UsdGeom.Xform.Define(stage, path + "/Protos")
    pr.AddTranslateOp(UsdGeom.XformOp.PrecisionDouble).Set(Gf.Vec3d(0, -200000, 0))   # model copies away from the stairs
    for name, parts in protos: mk(path + "/Protos/" + name, parts)
    pi_.CreatePrototypesRel().SetTargets([Sdf.Path(path + "/Protos/" + n) for n, _ in protos])
    pi_.CreatePositionsAttr(Vt.Vec3fArray(data[0])); pi_.CreateOrientationsAttr(Vt.QuathArray(data[1]))
    pi_.CreateScalesAttr(Vt.Vec3fArray(data[2])); pi_.CreateProtoIndicesAttr(Vt.IntArray(data[3]))

SHAPES = [("Long", lambda P_, C_, I_: grid_leaf(P_, C_, I_, 1.0, 0.22, -0.25)),
          ("Broad", lambda P_, C_, I_: grid_leaf(P_, C_, I_, 0.8, 0.42, -0.15)),
          ("Trio", lambda P_, C_, I_: [grid_leaf(P_, C_, I_, 0.7, 0.2, -0.2, y) for y in (-0.7, 0, 0.7)]),
          ("Small", lambda P_, C_, I_: grid_leaf(P_, C_, I_, 0.45, 0.3, -0.1))]
LEAF_PROTOS = [("%s_%s" % (sn, LEAFC[ci][0]), [(fn, M_LEAVES[ci])]) for ci in range(len(LEAFC)) for sn, fn in SHAPES]
LEAF_PROTOS.append(("Glow", [(lambda P_, C_, I_: grid_leaf(P_, C_, I_, 0.8, 0.3, -0.2), M_LEAFG)]))
instancer(V + "/Leaves", LEAF_PROTOS, inst["leaf"])
def petals(P_, C_, I_):
    for k in range(6):                                               # bell of 6 petals opening along +X
        a = k * math.pi / 3
        b = len(P_); grid_leaf(P_, C_, I_, 0.55, 0.28, 0.35, 0.0, 0.25)
        ca, sa = math.cos(a), math.sin(a)
        for n_ in range(b, len(P_)):                                 # tilt each petal out of the axis and spin it around X
            x, y, z = P_[n_]; y2, z2 = y + x * 0.55, z
            P_[n_] = (x, y2 * ca - z2 * sa, y2 * sa + z2 * ca)
instancer(V + "/Blooms", [
    ("Flower", [(petals, M_PETAL), (lambda P_, C_, I_: blob(P_, C_, I_, (0.08, 0, 0), 0.12, 0.1, 0.1), M_HEART)]),
    ("Pod", [(lambda P_, C_, I_: blob(P_, C_, I_, (0.35, 0, 0), 0.35, 0.16, 0.16), M_POD)]),
    ("Berries", [(lambda P_, C_, I_: [blob(P_, C_, I_, c_, 0.09, 0.09, 0.09, 8, 5) for c_ in ((0.1, 0, 0), (0.22, 0.08, 0.06), (0.2, -0.07, -0.05), (0.32, 0, 0.02))], M_BERRY)]),
    ("FlowerAmber", [(petals, M_PETAL2), (lambda P_, C_, I_: blob(P_, C_, I_, (0.08, 0, 0), 0.12, 0.1, 0.1), M_HEART)])],
    inst["deco"])

# ---------------------------------------------------------------- drifting spores (animated Xforms: work in Movie Capture)
FPS, FRAMES = 24, 1440
SP = V + "/Spores"; UsdGeom.Xform.Define(stage, SP)
seeds = [sp for sp in spots[TENDRILS:] + spots[:TENDRILS]]
R.shuffle(seeds); made = 0
for (p0, t0, out, r0) in seeds:
    if made >= SPORE_GROUPS: break
    c = p0 + out * R.uniform(4, 12)
    if in_stairs(c) or in_stairs(c + np.array([0, 40.0, 0])): continue
    pts, cnt, idx = [], [], []
    for k in range(70):
        q = np.array([R.gauss(0, 6), R.gauss(0, 5), R.gauss(0, 6)]); h = R.uniform(0.04, 0.12)
        for ax in ((h, 0, 0), (0, 0, h)):                             # two crossed tiny quads per speck
            b = len(pts)
            pts += [Gf.Vec3f(*map(float, q + np.array([-ax[0], -h, -ax[2]]))), Gf.Vec3f(*map(float, q + np.array([ax[0], -h, ax[2]]))),
                    Gf.Vec3f(*map(float, q + np.array([ax[0], h, ax[2]]))), Gf.Vec3f(*map(float, q + np.array([-ax[0], h, -ax[2]])))]
            idx += [b, b + 1, b + 2, b + 3]; cnt.append(4)
    g = UsdGeom.Xform.Define(stage, "%s/G%03d" % (SP, made)); made += 1
    m = UsdGeom.Mesh.Define(stage, g.GetPath().AppendChild("specks"))
    m.CreatePointsAttr(Vt.Vec3fArray(pts)); m.CreateFaceVertexCountsAttr(cnt); m.CreateFaceVertexIndicesAttr(idx)
    m.CreateDoubleSidedAttr(True); UsdShade.MaterialBindingAPI.Apply(m.GetPrim()).Bind(M_SPORE)
    op = g.AddTranslateOp(UsdGeom.XformOp.PrecisionDouble)
    ph, sw, rise = R.uniform(0, 6.28), R.uniform(2, 5), R.uniform(0.25, 0.6)
    for fr in range(0, FRAMES + 1, 6):
        tt = fr / FPS
        op.Set(Gf.Vec3d(float(c[0] + sw * math.sin(tt * 0.35 + ph)), float(c[1] - 8 + rise * tt),
                        float(c[2] + sw * math.cos(tt * 0.27 + ph))), fr)

UsdGeom.Xform.Define(stage, V + "/Lights")
for n_, (lp, colr) in enumerate(lights):                       # the plants that really glow
    L_ = UsdLux.SphereLight.Define(stage, "%s/Lights/Glow%02d" % (V, n_))
    L_.CreateIntensityAttr(LIGHT_POWER * GLOW); L_.CreateRadiusAttr(1.2); L_.CreateColorAttr(Gf.Vec3f(*colr))
    L_.AddTranslateOp(UsdGeom.XformOp.PrecisionDouble).Set(Gf.Vec3d(*map(float, lp)))
UsdGeom.Imageable(src).MakeInvisible()
if DISC_OFF:
    for n in DISC_PARTS:
        pp = stage.GetPrimAtPath(parent + "/" + n)
        if pp: UsdGeom.Imageable(pp).MakeInvisible()
layer.Save()
stage.SetEditTarget(Usd.EditTarget(root))
try: carb.settings.get_settings().set_float_array("/rtx/post/colorcorr/saturation", [SAT, SAT, SAT])
except Exception as e: print("grade not changed:", e)
print("Vines v6: %d vines (%d lights), %d leaves, %d flowers/pods/berries, %d tendrils, %d spore clouds. Disc %s. vines_off() to undo."
      % (used, len(lights), len(inst["leaf"][0]), len(inst["deco"][0]), min(TENDRILS, len(spots)), made, "hidden" if DISC_OFF else "shown"))
