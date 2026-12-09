# THE ESCAPE - giant broad-leaf tropical plants growing on the upside-down city.
#   4 species, built procedurally: BANANA (long torn blades), MONSTERA (split + holed hearts), ALOCASIA / elephant ear
#   (big cupped arrow leaves on long stalks), PALM / FERN fronds. Several leaves per plant on curved stalks.
#   Placement follows the world rule (everything hangs from the ground above, nothing stands up):
#     * clumps hanging from the bottoms of the hanging towers
#     * clumps sprouting from tower walls, growing out and "down" (towards us)
#     * clumps hanging from the overhead ground around the tower roots
#   Stairs and the UpsideCam path are kept clear. Own layer (Tropical_layer.usda): tropical_off() undoes it.
#   exec(open(r"<scene folder>/upside_tropical.py").read())
import os, math, random
import numpy as np
import omni.usd
from pxr import Usd, UsdGeom, UsdShade, Sdf, Gf, Vt

N_PLANTS = 260          # number of plant clumps
SIZE = (9.0, 28.0)      # clump size range (m)
SHARE = (0.35, 0.45, 0.20)   # tower bottoms / tower walls / ground around the towers

stage = omni.usd.get_context().get_stage()
root = stage.GetRootLayer()
F = os.path.dirname(root.realPath).replace("\\", "/") + "/"
LP = F + "Tropical_layer.usda"
layer = Sdf.Layer.FindOrOpen(LP) or Sdf.Layer.CreateNew(LP)
layer.Clear()
subs = [s_ for s_ in root.subLayerPaths if not s_.endswith("Tropical_layer.usda")]
subs.insert(0, "./Tropical_layer.usda")
root.subLayerPaths[:] = subs
def tropical_off(): stage.MuteLayer(layer.identifier); print("Tropical plants: off")
def tropical_on(): stage.UnmuteLayer(layer.identifier); print("Tropical plants: on")
R = random.Random(777)
T0 = Usd.TimeCode.Default()

# ---------------------------------------------------------------- tower boxes (world space)
boxes = []
for path in ("/World/HangingCity/Towers", "/World/HangingCity/TowersDark"):
    tp = stage.GetPrimAtPath(path)
    if not tp: continue
    P = np.array(UsdGeom.Mesh(tp).GetPointsAttr().Get(), dtype=float)
    ix = np.array(UsdGeom.Mesh(tp).GetFaceVertexIndicesAttr().Get(), dtype=np.int64)
    Mt = np.array(UsdGeom.Xformable(tp).ComputeLocalToWorldTransform(T0))
    W = (np.c_[P, np.ones(len(P))] @ Mt)[:, :3]
    for b0 in range(0, len(ix) - 23, 24):
        v = W[ix[b0:b0 + 24]]
        boxes.append([v[:, 0].min(), v[:, 0].max(), v[:, 1].min(), v[:, 1].max(), v[:, 2].min(), v[:, 2].max()])
if not boxes: raise RuntimeError("Tropical: /World/HangingCity/Towers not found")
B = np.array(boxes)
B = B[(B[:, 3] - B[:, 2] > 15) & (B[:, 1] - B[:, 0] > 6)]
print("Tropical: %d towers to grow on" % len(B))

cam = None
try:
    cx = UsdGeom.Xformable(stage.GetPrimAtPath("/World/UpsideCam"))
    t0, t1 = stage.GetStartTimeCode(), stage.GetEndTimeCode()
    cam = np.array([list(cx.ComputeLocalToWorldTransform(Usd.TimeCode(f)).ExtractTranslation()) for f in np.arange(t0, max(t1, t0 + 1) + 1, 3)])
except Exception as e: print("Tropical: camera path not read", e)
def blocked(p, size):
    if -45 - size < p[0] < 255 + size and -50 - size < p[2] < 50 + size and p[1] < 245 + size: return True
    if cam is not None and np.min(np.linalg.norm(cam - p, axis=1)) < size + 25: return True
    return False

# ---------------------------------------------------------------- materials
stage.SetEditTarget(Usd.EditTarget(layer))
TR = "/World/Tropical"
UsdGeom.Xform.Define(stage, TR); UsdGeom.Scope.Define(stage, TR + "/Looks")
def mat(name, color, rough, spec, coat):
    mp = TR + "/Looks/" + name
    m = UsdShade.Material.Define(stage, mp)
    p = UsdShade.Shader.Define(stage, mp + "/pbr"); p.CreateIdAttr("UsdPreviewSurface")
    def i(n, t, v): p.CreateInput(n, t).Set(v)
    i("diffuseColor", Sdf.ValueTypeNames.Color3f, Gf.Vec3f(*color)); i("roughness", Sdf.ValueTypeNames.Float, rough)
    i("useSpecularWorkflow", Sdf.ValueTypeNames.Int, 1); i("specularColor", Sdf.ValueTypeNames.Color3f, Gf.Vec3f(*spec))
    i("clearcoat", Sdf.ValueTypeNames.Float, coat); i("clearcoatRoughness", Sdf.ValueTypeNames.Float, 0.25)
    p.CreateOutput("surface", Sdf.ValueTypeNames.Token)
    m.CreateSurfaceOutput().ConnectToSource(p.ConnectableAPI(), "surface")
    return m
M = {
    "monstera": mat("Monstera", (0.006, 0.035, 0.012), 0.35, (0.05, 0.08, 0.05), 0.35),     # deep glossy green
    "banana": mat("Banana", (0.035, 0.075, 0.015), 0.5, (0.04, 0.06, 0.03), 0.1),          # lighter yellow-green
    "alocasia": mat("Alocasia", (0.004, 0.025, 0.018), 0.3, (0.06, 0.09, 0.07), 0.45),     # near-black emerald
    "palm": mat("Palm", (0.02, 0.05, 0.012), 0.55, (0.03, 0.05, 0.02), 0.05),
    "dry": mat("DryEdge", (0.06, 0.04, 0.015), 0.7, (0.03, 0.03, 0.02), 0.0),               # torn / dried banana leaves
    "stalk": mat("Stalk", (0.03, 0.045, 0.015), 0.6, (0.03, 0.04, 0.02), 0.1),
}

# ---------------------------------------------------------------- leaf geometry (blade along +X, face +Y, length 1)
def blade(out, width_fn, nx=22, nz=10, curl=-0.25, cup=0.15, splits=(), holes=(), xf=None, inner=0.2, slant=0.1, gap=0.45):
    """quads of a leaf blade. splits = where the margin is torn / split: the cut runs from the edge in towards the
    midrib (stopping at |z| = inner), slanting towards the tip like real banana tears / monstera splits"""
    pts = {}
    gw = max(gap, 0.5 + 0.5 * slant * 2.0 / nz * nx) / nx               # wide enough that a slanted cut stays continuous
    def P(i, j):
        if (i, j) not in pts:
            x = i / nx; hw = width_fn(x); z = (j / nz * 2 - 1) * hw
            y = curl * x * x + cup * (abs(z) / max(hw, 1e-3)) ** 2 * hw
            pts[(i, j)] = xf((x, y, z)) if xf else (x, y, z)
        return pts[(i, j)]
    for i in range(nx):
        x = (i + 0.5) / nx
        for j in range(nz):
            zc = abs((j + 0.5) / nz * 2 - 1)
            if zc > inner and any(abs(x - (s + slant * zc)) < gw for s in splits): continue      # tear / split
            if any(abs(x - hx) < 1.3 / nx and abs(zc - hz) < 1.6 / nz for hx, hz in holes): continue   # hole
            out.append((P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)))

def tube(out, pts, r0, r1, sides=5):
    pts = [np.array(p, dtype=float) for p in pts]; rings = []
    for k, p in enumerate(pts):
        t = pts[min(k + 1, len(pts) - 1)] - pts[max(k - 1, 0)]; t /= np.linalg.norm(t) + 1e-9
        a = np.array([1.0, 0, 0]) if abs(t[0]) < 0.9 else np.array([0, 0, 1.0])
        u = np.cross(t, a); u /= np.linalg.norm(u); v = np.cross(t, u)
        r = r0 + (r1 - r0) * k / max(len(pts) - 1, 1)
        rings.append([tuple(p + (u * math.cos(2 * math.pi * s / sides) + v * math.sin(2 * math.pi * s / sides)) * r) for s in range(sides)])
    for k in range(len(rings) - 1):
        for s in range(sides):
            s2 = (s + 1) % sides; out.append((rings[k][s], rings[k + 1][s], rings[k + 1][s2], rings[k][s2]))

def frame(origin, X, Yhint, scale):
    X = np.array(X, float); X /= np.linalg.norm(X)
    Z = np.cross(X, Yhint); Z /= np.linalg.norm(Z) + 1e-9; Y = np.cross(Z, X)
    o = np.array(origin, float)
    return lambda q: tuple(o + (X * q[0] + Y * q[1] + Z * q[2]) * scale)

# species: (width fn, curl, cup, splits fn, holes fn, leaf length, stalk length, n leaves, material)
def w_banana(x): return 0.17 * min(1.0, math.sin(math.pi * min(x * 1.05, 1.0)) ** 0.35)
def w_monstera(x): return 0.48 * math.sin(math.pi * min(x * 1.02, 1.0)) ** 0.6 * (1.0 + 0.25 * (1 - x))
def w_alocasia(x): return 0.44 * (1 - x) ** 0.8 * (0.75 + 0.25 * math.cos(min(x, 0.25) / 0.25 * math.pi)) if x > 0.02 else 0.3
def w_palm(x): return 0.36 * math.sin(math.pi * x) ** 0.5
SPECIES = {
    "banana":   dict(w=w_banana, curl=-0.35, cup=0.08, nl=(6, 9), L=(1.0, 1.4), stalk=(0.35, 0.6), elev=(25, 60), nx=40, nz=10,
                     inner=0.1, slant=0.05, gap=0.5,
                     splits=lambda: sorted(R.uniform(0.15, 0.95) for _ in range(R.randint(3, 9))), holes=lambda: []),
    "monstera": dict(w=w_monstera, curl=-0.2, cup=0.12, nl=(6, 10), L=(0.6, 0.85), stalk=(0.5, 0.8), elev=(35, 75), nx=36, nz=16,
                     inner=0.5, slant=0.06, gap=0.6,
                     splits=lambda: [0.1 + k * 0.12 for k in range(7)], holes=lambda: [(0.2 + k * 0.12 + R.uniform(-0.02, 0.02), 0.3) for k in range(6)]),
    "alocasia": dict(w=w_alocasia, curl=-0.1, cup=0.3, nl=(4, 6), L=(0.7, 1.0), stalk=(0.7, 1.1), elev=(30, 60), nx=24, nz=12,
                     inner=1.0, slant=0.0, gap=0.5,
                     splits=lambda: [], holes=lambda: []),
    "palm":     dict(w=w_palm, curl=-0.45, cup=0.0, nl=(7, 11), L=(1.1, 1.5), stalk=(0.15, 0.3), elev=(20, 70), nx=72, nz=12,
                     inner=0.0, slant=0.0, gap=0.5, frond=True,
                     splits=lambda: [], holes=lambda: []),
}

def clump(sp, seed):
    """one plant: base at origin, grows along +Y. returns {material: quads}"""
    rnd = random.Random(seed); S = SPECIES[sp]; out = {sp: [], "stalk": [], "dry": []}
    n = rnd.randint(*S["nl"])
    for k in range(n):
        az = 2 * math.pi * k / n + rnd.uniform(-0.3, 0.3)
        el = math.radians(rnd.uniform(*S["elev"]))                         # angle away from the growth axis
        L = rnd.uniform(*S["L"]); sl = rnd.uniform(*S["stalk"])
        d = np.array([math.sin(el) * math.cos(az), math.cos(el), math.sin(el) * math.sin(az)])
        horiz = np.array([math.cos(az), 0.0, math.sin(az)])
        stalk = [d * sl * f + np.array([0, -0.08 * sl * f * f, 0]) for f in np.linspace(0, 1, 6)]
        tube(out["stalk"], stalk, 0.025 * L + 0.01, 0.012 * L + 0.006)
        tip = stalk[-1]
        X = d * 0.35 + horiz * 0.9; X[1] -= 0.25                           # blade arches outward and droops
        m_ = "dry" if sp == "banana" and rnd.random() < 0.15 else sp
        if S.get("frond"):                                                  # palm / fern frond: rachis + leaflets
            xf = frame(tip, X, np.array([0, 1.0, 0]), L)
            rach = [xf((x, S["curl"] * x * x, 0.0)) for x in np.linspace(0, 1, 8)]
            tube(out["stalk"], rach, 0.012 * L + 0.006, 0.004 * L + 0.002, 4)
            for q in range(26):
                x0 = 0.06 + q * 0.035; ln = 0.42 * math.sin(math.pi * min(1.0, x0 * 1.02)) ** 0.6 + 0.05
                for sd in (-1, 1):
                    base = np.array(xf((x0, S["curl"] * x0 * x0, 0.0)))
                    ang = math.radians(50)
                    lx = np.array(xf((x0 + math.cos(ang) * 0.2, S["curl"] * x0 * x0 - 0.03, sd * math.sin(ang) * 0.2))) - base
                    blade(out[m_], lambda x: 0.07 * math.sin(math.pi * x) ** 0.7, nx=6, nz=2, curl=-0.3, cup=0.0,
                          xf=frame(base, lx, np.array([0, 1.0, 0]), L * ln))
            continue
        blade(out[m_], S["w"], nx=S["nx"], nz=S["nz"], curl=S["curl"], cup=S["cup"], splits=S["splits"](), holes=S["holes"](),
              inner=S["inner"], slant=S["slant"], gap=S["gap"], xf=frame(tip, X, np.array([0, 1.0, 0]), L))
    return out

# ---------------------------------------------------------------- prototypes
inst_path = TR + "/Plants"
PI = UsdGeom.PointInstancer.Define(stage, inst_path)
pro = UsdGeom.Xform.Define(stage, inst_path + "/Protos")
pro.AddTranslateOp(UsdGeom.XformOp.PrecisionDouble).Set(Gf.Vec3d(0, -200000, 0))     # model copies away from the stairs
protos = []
for sp in SPECIES:
    for v in range(3):                                                      # 3 variants per species
        name = "%s_%d" % (sp.capitalize(), v); pp = inst_path + "/Protos/" + name
        UsdGeom.Xform.Define(stage, pp)
        for mk, quads in clump(sp, hash((sp, v)) & 0xffff).items():
            if not quads: continue
            pts, idx = [], []
            for q in quads:
                b = len(pts); pts += [Gf.Vec3f(*map(float, c)) for c in q]; idx += [b, b + 1, b + 2, b + 3]
            me = UsdGeom.Mesh.Define(stage, pp + "/" + mk)
            me.CreatePointsAttr(Vt.Vec3fArray(pts)); me.CreateFaceVertexCountsAttr([4] * len(quads)); me.CreateFaceVertexIndicesAttr(idx)
            me.CreateSubdivisionSchemeAttr("none"); me.CreateDoubleSidedAttr(True)
            UsdShade.MaterialBindingAPI.Apply(me.GetPrim()).Bind(M[mk])
        protos.append((sp, pp))
PI.CreatePrototypesRel().SetTargets([Sdf.Path(p) for _, p in protos])

# ---------------------------------------------------------------- placement
def quat_growth(g, yaw):
    """rotation taking +Y to direction g, with a random spin about g"""
    g = np.array(g, float); g /= np.linalg.norm(g)
    a = np.array([1.0, 0, 0]) if abs(g[0]) < 0.9 else np.array([0, 0, 1.0])
    X = np.cross(a, g); X /= np.linalg.norm(X); Z = np.cross(X, g)
    X, Z = X * math.cos(yaw) + Z * math.sin(yaw), -X * math.sin(yaw) + Z * math.cos(yaw)
    q = Gf.Matrix4d(*map(float, X), 0, *map(float, g), 0, *map(float, Z), 0, 0, 0, 0, 1).ExtractRotationQuat()
    return Gf.Quath(q.GetReal(), Gf.Vec3h(q.GetImaginary()))
pos, rot, scl, pid = [], [], [], []
sp_index = {}
for k, (sp, _) in enumerate(protos): sp_index.setdefault(sp, []).append(k)
weights = {"banana": 3, "monstera": 4, "alocasia": 2, "palm": 2}
tries = 0
while len(pos) < N_PLANTS and tries < N_PLANTS * 30:
    tries += 1
    b = B[R.randrange(len(B))]; size = R.uniform(*SIZE)
    where = R.choices(range(3), SHARE)[0]
    if where == 0:                                                          # hanging under the tower bottom
        p = np.array([R.uniform(b[0], b[1]), b[2] + size * 0.05, R.uniform(b[4], b[5])]); g = np.array([R.uniform(-0.3, 0.3), -1.0, R.uniform(-0.3, 0.3)])
    elif where == 1:                                                        # out of a wall, growing out and down
        side = R.randrange(4); y = R.uniform(b[2] + 5, b[3] - 5)
        if side == 0: p, n = np.array([b[0], y, R.uniform(b[4], b[5])]), np.array([-1.0, 0, 0])
        elif side == 1: p, n = np.array([b[1], y, R.uniform(b[4], b[5])]), np.array([1.0, 0, 0])
        elif side == 2: p, n = np.array([R.uniform(b[0], b[1]), y, b[4]]), np.array([0, 0, -1.0])
        else: p, n = np.array([R.uniform(b[0], b[1]), y, b[5]]), np.array([0, 0, 1.0])
        g = n * R.uniform(0.6, 1.0) + np.array([0, -R.uniform(0.4, 0.9), 0])
    else:                                                                   # from the overhead ground next to the tower
        ang = R.uniform(0, 2 * math.pi); rad = max(b[1] - b[0], b[5] - b[4]) / 2 + R.uniform(3, 18)
        p = np.array([(b[0] + b[1]) / 2 + rad * math.cos(ang), b[3], (b[4] + b[5]) / 2 + rad * math.sin(ang)])
        g = np.array([R.uniform(-0.25, 0.25), -1.0, R.uniform(-0.25, 0.25)])
    if blocked(p, size): continue
    sp = R.choices(list(weights), list(weights.values()))[0]
    pos.append(Gf.Vec3f(*map(float, p))); rot.append(quat_growth(g, R.uniform(0, 2 * math.pi)))
    scl.append(Gf.Vec3f(size, size, size)); pid.append(R.choice(sp_index[sp]))
PI.CreatePositionsAttr(Vt.Vec3fArray(pos)); PI.CreateOrientationsAttr(Vt.QuathArray(rot))
PI.CreateScalesAttr(Vt.Vec3fArray(scl)); PI.CreateProtoIndicesAttr(Vt.IntArray(pid))
layer.Save()
stage.SetEditTarget(Usd.EditTarget(root))
cnt = {sp: sum(1 for i in pid if protos[i][0] == sp) for sp in SPECIES}
print("Tropical: %d plants (%s). tropical_off() to undo." % (len(pos), ", ".join("%s %d" % kv for kv in cnt.items())))
