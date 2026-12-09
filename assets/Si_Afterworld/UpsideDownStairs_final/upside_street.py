# THE ESCAPE - life on the upside-down avenue (world rule: the ground is overhead, everything on it hangs upside down)
#   * 5 signalised crossings: zebra stripes + stop lines, traffic-light poles hanging down from the street, signal heads
#     for both directions, pedestrian signals - all cycling (40 s: green 14 s, amber 3 s, red 23 s)
#   * hover cars that obey the lights: they brake for red/amber, queue up, and pull away on green
#   * pedestrians walking upside down on the sidewalks, and crowds crossing the zebra when the cars have red
# Self-contained, its own layer (Street_layer.usda) - no 4-minute rebuild needed. Press Play to see it move.
#   exec(open(r"<scene folder>/upside_street.py").read())
#   street_off() / street_on()
import math, random, os
import omni.usd
from pxr import Usd, UsdGeom, UsdShade, Sdf, Gf, Vt

import os as _os, omni.usd as _ou; F = _os.path.dirname(_ou.get_context().get_stage().GetRootLayer().realPath).replace("\\", "/") + "/"   # the folder of the opened scene
stage = omni.usd.get_context().get_stage()
root = stage.GetRootLayer()
LP = F + "Street_layer.usda"
layer = Sdf.Layer.FindOrOpen(LP) or Sdf.Layer.CreateNew(LP)
layer.Clear()
rel = "./Street_layer.usda"
subs = list(root.subLayerPaths)
for s_ in list(subs):
    if s_.endswith("Street_layer.usda"): subs.remove(s_)
subs.insert(0, rel)                                        # strongest sublayer
root.subLayerPaths[:] = subs
stage.SetEditTarget(Usd.EditTarget(layer))
def street_off(): stage.MuteLayer(layer.identifier); print("Street: off")
def street_on(): stage.UnmuteLayer(layer.identifier); print("Street: on")

CEIL = 236.0
S = "/World/Street"
UsdGeom.Xform.Define(stage, S)
FPS, FRAMES, STEP = 24, 1440, 2
CYCLE, GREEN, AMBER = 40.0, 14.0, 3.0                      # car signal: green 0-14, amber 14-17, red 17-40 (wide avenue: long walk phase)
CROSS = [230.0, 380.0, 520.0, 640.0, 760.0]                # crossings along the avenue (x), clear of the towers
R = random.Random(1129)
def car_phase(t):
    c = t % CYCLE
    return "green" if c < GREEN else ("amber" if c < GREEN + AMBER else "red")

# ----------------------------------------------------------------------- helpers
class Geo:
    def __init__(s): s.P, s.C, s.I = [], [], []
    def quad(s, pts):
        b = len(s.P); s.P += pts; s.C.append(4); s.I += [b, b + 1, b + 2, b + 3]
    def box(s, c, h, R_=None):
        R_ = R_ or ((1, 0, 0), (0, 1, 0), (0, 0, 1))
        def w(x, y, z):
            return Gf.Vec3f(c[0] + x * R_[0][0] + y * R_[1][0] + z * R_[2][0], c[1] + x * R_[0][1] + y * R_[1][1] + z * R_[2][1],
                            c[2] + x * R_[0][2] + y * R_[1][2] + z * R_[2][2])
        hx, hy, hz = h
        for a, b, c_, d in (((hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz), (hx, -hy, hz)), ((-hx, -hy, hz), (-hx, hy, hz), (-hx, hy, -hz), (-hx, -hy, -hz)),
                            ((-hx, hy, -hz), (-hx, hy, hz), (hx, hy, hz), (hx, hy, -hz)), ((-hx, -hy, hz), (-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz)),
                            ((-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)), ((hx, -hy, -hz), (-hx, -hy, -hz), (-hx, hy, -hz), (hx, hy, -hz))):
            s.quad([w(*a), w(*b), w(*c_), w(*d)])
    def write(s, path, mat):
        m = UsdGeom.Mesh.Define(stage, path)
        m.CreatePointsAttr(Vt.Vec3fArray(s.P)); m.CreateFaceVertexCountsAttr(s.C); m.CreateFaceVertexIndicesAttr(s.I)
        m.CreateSubdivisionSchemeAttr("none"); m.CreateDoubleSidedAttr(True)
        UsdShade.MaterialBindingAPI.Apply(m.GetPrim()).Bind(mat)
        return m
def _rot(ax, ay, az):
    ax, ay, az = map(math.radians, (ax, ay, az))
    cx, sx, cy, sy, cz, sz = math.cos(ax), math.sin(ax), math.cos(ay), math.sin(ay), math.cos(az), math.sin(az)
    Rx = ((1, 0, 0), (0, cx, sx), (0, -sx, cx)); Ry = ((cy, 0, -sy), (0, 1, 0), (sy, 0, cy)); Rz = ((cz, sz, 0), (-sz, cz, 0), (0, 0, 1))
    def mul(A, B): return tuple(tuple(sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)) for i in range(3))
    return mul(mul(Rz, Rx), Ry)
UsdGeom.Scope.Define(stage, S + "/Looks")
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
M_POLE = mat("Pole", (0.05, 0.05, 0.055), 0.45, 0.7)
M_HOUSING = mat("Housing", (0.02, 0.02, 0.02), 0.6)
M_PAINT = mat("RoadPaint", (0.55, 0.55, 0.53), 0.8)
M_LENS = mat("LensOff", (0.03, 0.03, 0.03), 0.2)
M_RED = mat("LitRed", (0.5, 0, 0), 0.3, 0, (90, 4, 3))
M_AMB = mat("LitAmber", (0.5, 0.3, 0), 0.3, 0, (90, 55, 5))
M_GRN = mat("LitGreen", (0, 0.5, 0.2), 0.3, 0, (5, 80, 40))
M_WALK = mat("LitWalk", (0.8, 0.8, 0.8), 0.3, 0, (70, 72, 75))
CLOTH = [mat("Coat%d" % i, c, 0.85) for i, c in enumerate(((0.02, 0.02, 0.022), (0.08, 0.08, 0.085), (0.2, 0.2, 0.19), (0.04, 0.035, 0.03)))]
M_SKIN = mat("Skin", (0.35, 0.3, 0.27), 0.6)

def lamp_vis(prim, on_fn):
    """visibility animated over the timeline: on_fn(t) -> bool"""
    a = UsdGeom.Imageable(prim).CreateVisibilityAttr()
    last = None
    for f in range(0, FRAMES + 1, 12):                       # every 0.5 s
        v = on_fn(f / FPS)
        if v != last: a.Set("inherited" if v else "invisible", f); last = v

# ----------------------------------------------------------------------- 1) crossings: zebra, stop lines, signals
UsdGeom.Xform.Define(stage, S + "/Crossings")
paint = Geo(); poles = Geo(); house = Geo(); lens = Geo()
lit = {k: Geo() for k in ("E_red", "E_amb", "E_grn", "W_red", "W_amb", "W_grn", "P_red", "P_walk")}
Y = CEIL - 0.03                                              # just under the street surface (facing down at us)
for xc in CROSS:
    for k in range(20):                                      # zebra stripes across the road
        z = -19 + k * 2.0
        paint.quad([Gf.Vec3f(xc - 2, Y, z), Gf.Vec3f(xc + 2, Y, z), Gf.Vec3f(xc + 2, Y, z + 0.9), Gf.Vec3f(xc - 2, Y, z + 0.9)])
    for sx, z0, z1 in ((-1, 0.3, 19.5), (1, -19.5, -0.3)):   # stop lines (eastbound lanes z>0, westbound z<0)
        x = xc + sx * 5.0
        paint.quad([Gf.Vec3f(x - 0.25, Y, z0), Gf.Vec3f(x + 0.25, Y, z0), Gf.Vec3f(x + 0.25, Y, z1), Gf.Vec3f(x - 0.25, Y, z1)])
    for (px, pz, d) in ((xc - 4.5, 21.0, "E"), (xc + 4.5, -21.0, "W")):
        sg = 1 if d == "E" else -1
        poles.box((px, CEIL - 3.5, pz), (0.12, 3.5, 0.12))                       # pole hanging down from the sidewalk
        poles.box((px, CEIL - 6.8, pz - sg * 5.0), (0.08, 0.08, 5.0))            # mast arm over the road
        poles.box((px, CEIL - 0.15, pz), (0.3, 0.15, 0.3))                       # base plate on the (overhead) sidewalk
        hx = px - sg * 0.32                                                       # signal head faces the oncoming cars
        for hz in (pz - sg * 4.0, pz - sg * 9.0, pz):
            house.box((px, CEIL - 6.0, hz), (0.25, 0.75, 0.22))                  # housing (hung lens order flips: red is lowest)
            for i, key in enumerate(("red", "amb", "grn")):
                yy = CEIL - 6.0 - 0.45 + i * 0.45                                 # upside down: red nearest the ground = lowest here
                lens.box((hx, yy, hz), (0.03, 0.15, 0.15))
                lit[d + "_" + key].box((hx - sg * 0.02, yy, hz), (0.03, 0.15, 0.15))
            house.box((hx, CEIL - 6.0, hz), (0.02, 0.8, 0.26))
    for pz in (21.3, -21.3):
        px_ = xc + 2.8                                                            # beside the zebra, not in it
        house.box((px_, CEIL - 2.6, pz), (0.2, 0.3, 0.2))
        lit["P_red"].box((px_, CEIL - 2.75, pz - 0.21 * (1 if pz > 0 else -1)), (0.12, 0.12, 0.01))
        lit["P_walk"].box((px_, CEIL - 2.45, pz - 0.21 * (1 if pz > 0 else -1)), (0.12, 0.12, 0.01))
        poles.box((px_, CEIL - 1.2, pz + (0.2 if pz > 0 else -0.2)), (0.06, 1.2, 0.06))
paint.write(S + "/Crossings/Markings", M_PAINT); poles.write(S + "/Crossings/Poles", M_POLE)
house.write(S + "/Crossings/Housings", M_HOUSING); lens.write(S + "/Crossings/Lenses", M_LENS)
LITM = {"red": M_RED, "amb": M_AMB, "grn": M_GRN}
for key, g in lit.items():
    m = g.write(S + "/Crossings/" + key, M_WALK if key == "P_walk" else (M_RED if key == "P_red" else LITM[key.split("_")[1]]))
    if key.endswith("_grn"): lamp_vis(m.GetPrim(), lambda t: car_phase(t) == "green")
    elif key.endswith("_amb"): lamp_vis(m.GetPrim(), lambda t: car_phase(t) == "amber")
    elif key.endswith("_red") and not key.startswith("P"): lamp_vis(m.GetPrim(), lambda t: car_phase(t) == "red")
    elif key == "P_walk": lamp_vis(m.GetPrim(), lambda t: GREEN + AMBER + 1 <= t % CYCLE < CYCLE - 3)
    else: lamp_vis(m.GetPrim(), lambda t: not (GREEN + AMBER + 1 <= t % CYCLE < CYCLE - 3))

# ----------------------------------------------------------------------- 2) cars that stop at red (simple car-following model)
def stadium(xa, xb, r):
    L1 = xb - xa; Lc = math.pi * r; T = 2 * L1 + 2 * Lc
    def P(s):
        s %= T
        if s < L1: return Gf.Vec3d(xa + s, CEIL - 0.6, r)
        s -= L1
        if s < Lc: a = s / r; return Gf.Vec3d(xb + math.sin(a) * r, CEIL - 0.6, math.cos(a) * r)
        s -= Lc
        if s < L1: return Gf.Vec3d(xb - s, CEIL - 0.6, -r)
        s -= L1; a = s / r; return Gf.Vec3d(xa - math.sin(a) * r, CEIL - 0.6, -math.cos(a) * r)
    stops = [xc - 5.5 - xa for xc in CROSS] + [L1 + Lc + (xb - (xc + 5.5)) for xc in CROSS]
    return P, T, sorted(stops)
loops = [stadium(185, 865, 2.5), stadium(175, 875, 7.5)]
CARS = ["sedan", "wedge", "cab", "pod"]; PAINTS = ["graphite", "silver", "pearl", "black"]
proto_base = "/World/Atmosphere/Traffic/Vehicles/Protos/"
car_protos = [proto_base + "%s_%s" % (c, p) for c in CARS for p in PAINTS if stage.GetPrimAtPath(proto_base + "%s_%s" % (c, p))]
if not car_protos:
    print("Street: vehicle models not found (run upside_atmosphere.py once) - cars skipped")
cars = []                                                    # [loop, s, v, proto]
for li, (P, T, stops) in enumerate(loops):
    n = 24 if li == 0 else 28
    s = 0.0
    for i in range(n):
        cars.append([li, s, 10.0, R.randrange(len(car_protos)) if car_protos else 0]); s += T / n * R.uniform(0.7, 1.3)
V0, AMAX, BCOMF, S0, TH = 15.0, 2.5, 3.0, 3.0, 1.2           # desired speed, accel, comfortable braking, min gap, headway
def sim_step(t, dt):
    ph = car_phase(t)
    for li, (P, T, stops) in enumerate(loops):
        group = sorted([c for c in cars if c[0] == li], key=lambda c: c[1] % T)
        for i, c in enumerate(group):
            s = c[1] % T; v = c[2]
            lead = group[(i + 1) % len(group)]
            gap = (lead[1] % T - s) % T - 5.0; dv = v - lead[2]
            if len(group) == 1: gap, dv = 1e9, 0
            if ph != "green":                                # stop line ahead?
                for st in stops:
                    d = (st - s) % T
                    if 0 < d < 60 and (ph == "red" or d > v * v / (2 * BCOMF)):
                        if d < gap: gap, dv = d, v
                        break
            sstar = S0 + max(0.0, v * TH + v * dv / (2 * math.sqrt(AMAX * BCOMF)))
            a = AMAX * (1 - (v / V0) ** 4 - (sstar / max(gap, 0.1)) ** 2)
            c[2] = max(0.0, v + max(a, -9.0) * dt)
        for c in group: c[1] = (c[1] + c[2] * dt) % T

# ----------------------------------------------------------------------- 3) pedestrians (upside down), walk cycle by switching pose models
UsdGeom.Xform.Define(stage, S + "/People")
PI = UsdGeom.PointInstancer.Define(stage, S + "/People/Crowd"); UsdGeom.Scope.Define(stage, S + "/People/Crowd/Protos")
NPOSE = 6
def person(path, pose, cloth, idle=False):
    """standing on y=0, facing +X, 1.75 m. pose 0..5 = walk cycle"""
    body, skin = Geo(), Geo()
    ph = 2 * math.pi * pose / NPOSE
    sw = 0 if idle else math.sin(ph) * 28
    body.box((0, 1.25, 0), (0.13, 0.3, 0.22))                                   # torso / coat
    body.box((0, 0.92, 0), (0.15, 0.12, 0.2))                                   # coat hem
    skin.box((0.01, 1.66, 0), (0.1, 0.11, 0.09))                                # head
    body.box((-0.01, 1.72, 0), (0.11, 0.05, 0.1))                               # hair / hood
    for side, sg in ((0.11, 1), (-0.11, -1)):                                   # legs swing about the hip
        a = sw * sg
        Rl = _rot(0, 0, a); hx = math.sin(math.radians(a)) * 0.42
        body.box((hx, 0.45 + (1 - math.cos(math.radians(a))) * 0.05, side), (0.07, 0.43, 0.07), Rl)
        body.box((hx * 2 + 0.06, 0.04, side), (0.13, 0.04, 0.06))               # shoe
        aa = -a * 0.8; Ra = _rot(0, 0, aa)                                       # arms swing opposite
        body.box((-math.sin(math.radians(aa)) * -0.28, 1.25, side * 2.0), (0.05, 0.28, 0.05), Ra)
    UsdGeom.Xform.Define(stage, path)
    body.write(path + "/body", cloth); skin.write(path + "/skin", M_SKIN)
protos = []
for ci, cl in enumerate(CLOTH):
    for p in range(NPOSE): person(S + "/People/Crowd/Protos/P%d_%d" % (ci, p), p, cl); protos.append((ci, p))
    person(S + "/People/Crowd/Protos/P%d_idle" % ci, 0, cl, idle=True); protos.append((ci, "idle"))
PI.CreatePrototypesRel().SetTargets([Sdf.Path(S + "/People/Crowd/Protos/P%d_%s" % (c, p)) for c, p in protos])
def pidx(ci, pose): return protos.index((ci, pose))
FREE_N = [(150, 284), (305, 343), (364, 410), (439, 589), (610, 693), (712, 786)]   # sidewalk stretches clear of towers (z<0 side)
peds = []
# walkers: back and forth along a free sidewalk stretch
for i in range(46):
    side = R.choice((1, -1))
    a_, b_ = (160, 870) if side > 0 else R.choice(FREE_N)
    if b_ - a_ < 20: continue
    peds.append(dict(kind="walk", z=side * R.uniform(22.0, 24.5), a=a_ + 2, b=b_ - 2, s=R.uniform(0, 2 * (b_ - a_)), v=R.uniform(1.1, 1.6), cl=R.randrange(4), ph=R.randrange(NPOSE)))
# crossers: wait at a crossing, cross on the walk signal, wait on the other side, cross back
for xc in CROSS:
    for i in range(R.randint(4, 7)):
        peds.append(dict(kind="cross", x=xc + R.uniform(-1.6, 1.6), start=R.choice((1, -1)), v=R.uniform(2.3, 2.7),
                         delay=R.uniform(0, 1.0), cl=R.randrange(4), off=R.uniform(-0.8, 0.8), ph=R.randrange(NPOSE)))
def ped_state(p, t):
    """-> (x, z, heading_deg, walking)"""
    if p["kind"] == "walk":
        L = p["b"] - p["a"]; s = (p["s"] + p["v"] * t) % (2 * L)
        if s < L: return p["a"] + s, p["z"], 0.0, True
        return p["b"] - (s - L), p["z"], 180.0, True
    c = t % CYCLE; n = int(t // CYCLE)
    walk0 = GREEN + AMBER + 1 + p["delay"]
    zs = p["start"] * (22.5 + p["off"]) * (1 if n % 2 == 0 else -1)            # which kerb at the start of this cycle
    ze = -zs
    if c < walk0: return p["x"], zs, (270.0 if ze > zs else 90.0), False
    d = (c - walk0) * p["v"]; L = abs(ze - zs)
    if d >= L: return p["x"], ze, (270.0 if ze > zs else 90.0), False
    return p["x"], zs + (ze - zs) * d / L, (270.0 if ze > zs else 90.0), True
def q_person(yaw):
    M = Gf.Matrix4d().SetRotate(Gf.Rotation(Gf.Vec3d(1, 0, 0), 180)) * Gf.Matrix4d().SetRotate(Gf.Rotation(Gf.Vec3d(0, 1, 0), yaw))
    q = M.ExtractRotationQuat(); return Gf.Quath(q.GetReal(), Gf.Vec3h(q.GetImaginary()))
QY = {}
# ----------------------------------------------------------------------- 4) bake both over the timeline
if car_protos:
    CI = UsdGeom.PointInstancer.Define(stage, S + "/Cars")
    CI.CreatePrototypesRel().SetTargets([Sdf.Path(p) for p in car_protos])
    CI.CreateProtoIndicesAttr(Vt.IntArray([c[3] for c in cars]))
    cpos, cori = CI.CreatePositionsAttr(), CI.CreateOrientationsAttr()
ppos, pori, pidxa = PI.CreatePositionsAttr(), PI.CreateOrientationsAttr(), PI.CreateProtoIndicesAttr()
dt = 1.0 / FPS
for f in range(-30 * FPS, 0): sim_step(f * dt, dt)            # 30 s warm-up so queues exist at frame 0
for f in range(0, FRAMES + 1):
    t = f * dt
    if f % STEP == 0:
        if car_protos:
            pv, ov = [], []
            for c in cars:
                P, T, stops = loops[c[0]]
                p = P(c[1]); tg = (P(c[1] + 1.0) - P(c[1] - 1.0)).GetNormalized()
                up = Gf.Vec3d(0, -1, 0); r_ = Gf.Cross(tg, up).GetNormalized(); up = Gf.Cross(r_, tg)
                M = Gf.Matrix4d(tg[0], tg[1], tg[2], 0, up[0], up[1], up[2], 0, r_[0], r_[1], r_[2], 0, 0, 0, 0, 1)
                q = M.ExtractRotationQuat()
                pv.append(Gf.Vec3f(p[0], p[1], p[2])); ov.append(Gf.Quath(q.GetReal(), Gf.Vec3h(q.GetImaginary())))
            cpos.Set(Vt.Vec3fArray(pv), f); cori.Set(Vt.QuathArray(ov), f)
        pv, ov, iv = [], [], []
        for p in peds:
            x, z, yaw, walking = ped_state(p, t)
            yaw = round(yaw)
            if yaw not in QY: QY[yaw] = q_person(yaw)
            pv.append(Gf.Vec3f(x, CEIL, z)); ov.append(QY[yaw])
            iv.append(pidx(p["cl"], int(t * 6.0 * p.get("v", 1.4) / 1.4 + p["ph"]) % NPOSE) if walking else pidx(p["cl"], "idle"))
        ppos.Set(Vt.Vec3fArray(pv), f); pori.Set(Vt.QuathArray(ov), f); pidxa.Set(Vt.IntArray(iv), f)
    sim_step(t, dt)

# the old constant-speed avenue cars (from upside_traffic.py) would run the red lights: hide them
TI = stage.GetPrimAtPath("/World/Atmosphere/Traffic/Vehicles")
if TI and car_protos:
    pts = UsdGeom.PointInstancer(TI).GetPositionsAttr().Get(0)
    if pts:
        hide = [i for i, p in enumerate(pts) if abs(p[1] - (CEIL - 0.6)) < 0.3]
        UsdGeom.PointInstancer(TI).CreateInvisibleIdsAttr().Set(Vt.Int64Array(hide))
layer.Save()
stage.SetEditTarget(Usd.EditTarget(root))
print("Street: %d crossings with signals, %d cars obeying the lights, %d pedestrians - press Play. street_off()/street_on()" %
      (len(CROSS), len(cars) if car_protos else 0, len(peds)))
