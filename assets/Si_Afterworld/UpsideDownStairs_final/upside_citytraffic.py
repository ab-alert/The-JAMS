# THE ESCAPE - traffic and people on ALL the cross streets of the upside-down city (not only the main avenue),
# so streams of head/tail lights read from far away. Cars drive upside down under the overhead streets,
# pedestrians walk upside down on the sidewalks (only where no tower stands).
# Needs upside_atmosphere.py (car models) and upside_street.py (people models) to have run. Own layer, quick.
#   exec(open(r"<scene folder>/upside_citytraffic.py").read())
#   citytraffic_off() / citytraffic_on()
import math, random
import omni.usd
from pxr import Usd, UsdGeom, Sdf, Gf, Vt

import os as _os, omni.usd as _ou; F = _os.path.dirname(_ou.get_context().get_stage().GetRootLayer().realPath).replace("\\", "/") + "/"   # the folder of the opened scene
stage = omni.usd.get_context().get_stage()
root = stage.GetRootLayer()
LP = F + "CityTraffic_layer.usda"
layer = Sdf.Layer.FindOrOpen(LP) or Sdf.Layer.CreateNew(LP)
layer.Clear()
subs = [s_ for s_ in root.subLayerPaths if not s_.endswith("CityTraffic_layer.usda")]
subs.insert(0, "./CityTraffic_layer.usda")
root.subLayerPaths[:] = subs
stage.SetEditTarget(Usd.EditTarget(layer))
def citytraffic_off(): stage.MuteLayer(layer.identifier); print("City traffic: off")
def citytraffic_on(): stage.UnmuteLayer(layer.identifier); print("City traffic: on")

CEIL, FPS, FRAMES, STEP = 236.0, 24, 1440, 4
R = random.Random(777)
T0 = Usd.TimeCode.Default()
# streets running along X between the tower blocks: (centre z, half width)
STREETS = [(-356.5, 15.5), (-304.0, 14.0), (-254.5, 12.5), (-207.0, 11.0), (-156.0, 12.0), (-103.5, 13.5),
           (143.0, 9.0), (192.5, 12.5), (240.5, 14.5), (292.0, 11.0), (343.0, 13.0)]
X0, X1 = -225.0, 885.0

# tower footprints at the overhead ground (to keep people out of buildings)
world_inv = UsdGeom.Xformable(stage.GetPrimAtPath("/World")).ComputeLocalToWorldTransform(T0).GetInverse()
foot = []
for path in ("/World/HangingCity/Towers", "/World/HangingCity/TowersDark"):
    p = stage.GetPrimAtPath(path)
    if not p: continue
    pts = UsdGeom.Mesh(p).GetPointsAttr().Get(); idx = UsdGeom.Mesh(p).GetFaceVertexIndicesAttr().Get()
    M = UsdGeom.Xformable(p).ComputeLocalToWorldTransform(T0) * world_inv
    W_ = [M.Transform(Gf.Vec3d(*q)) for q in pts]
    for b in range(0, len(idx), 24):
        vs = [W_[i] for i in idx[b:b + 24]]
        if max(v[1] for v in vs) > CEIL - 0.2:
            foot.append((min(v[0] for v in vs), max(v[0] for v in vs), min(v[2] for v in vs), max(v[2] for v in vs)))
def free(x, z, pad=1.0):
    return not any(a - pad < x < b + pad and c - pad < z < d + pad for a, b, c, d in foot)

# ----------------------------------------------------------------------- cars
base = "/World/Atmosphere/Traffic/Vehicles/Protos/"
cars_p = [base + "%s_%s" % (k, c) for k in ("sedan", "wedge", "cab", "pod") for c in ("graphite", "silver", "pearl", "black")]
cars_p = [p for p in cars_p if stage.GetPrimAtPath(p)]
UsdGeom.Xform.Define(stage, "/World/CityTraffic")
def stadium(zc, r):
    L1 = X1 - X0; Lc = math.pi * r; T = 2 * L1 + 2 * Lc
    def P(s):
        s %= T
        if s < L1: return Gf.Vec3d(X0 + s, CEIL - 0.6, zc + r)
        s -= L1
        if s < Lc: a = s / r; return Gf.Vec3d(X1 + math.sin(a) * r, CEIL - 0.6, zc + math.cos(a) * r)
        s -= Lc
        if s < L1: return Gf.Vec3d(X1 - s, CEIL - 0.6, zc - r)
        s -= L1; a = s / r; return Gf.Vec3d(X0 - math.sin(a) * r, CEIL - 0.6, zc - math.cos(a) * r)
    return P, T
tracks = []
for zc, hw in STREETS:
    for r in (2.6, min(7.0, hw - 2.0)):
        P, T = stadium(zc, r)
        n = int(T / R.uniform(28, 45)); spd = R.uniform(11, 17)
        laps = max(1, round(spd * FRAMES / FPS / T))                      # whole laps per minute -> seamless loop
        for i in range(n):
            tracks.append((P, T, T * i / n + R.uniform(-4, 4), laps))
if cars_p:
    CI = UsdGeom.PointInstancer.Define(stage, "/World/CityTraffic/Cars")
    CI.CreatePrototypesRel().SetTargets([Sdf.Path(p) for p in cars_p])
    CI.CreateProtoIndicesAttr(Vt.IntArray([R.randrange(len(cars_p)) for _ in tracks]))
    pa, oa = CI.CreatePositionsAttr(), CI.CreateOrientationsAttr()
    for f in range(0, FRAMES + 1, STEP):
        pv, ov = [], []
        for P, T, s0, laps in tracks:
            s = s0 + T * laps * f / FRAMES
            p = P(s); tg = (P(s + 1) - P(s - 1)).GetNormalized()
            up = Gf.Vec3d(0, -1, 0); rr = Gf.Cross(tg, up).GetNormalized(); up = Gf.Cross(rr, tg)
            q = Gf.Matrix4d(tg[0], tg[1], tg[2], 0, up[0], up[1], up[2], 0, rr[0], rr[1], rr[2], 0, 0, 0, 0, 1).ExtractRotationQuat()
            pv.append(Gf.Vec3f(p[0], p[1], p[2])); ov.append(Gf.Quath(q.GetReal(), Gf.Vec3h(q.GetImaginary())))
        pa.Set(Vt.Vec3fArray(pv), f); oa.Set(Vt.QuathArray(ov), f)
else:
    print("City traffic: car models not found (run upside_atmosphere.py once)")

# ----------------------------------------------------------------------- pedestrians on the sidewalks of these streets
pp = [p for p in [str(t) for t in (UsdGeom.PointInstancer(stage.GetPrimAtPath("/World/Street/People/Crowd")).GetPrototypesRel().GetTargets()
                                    if stage.GetPrimAtPath("/World/Street/People/Crowd") else [])]]
walk_idx = {}
for i, p in enumerate(pp):
    nm = p.split("/")[-1]; c, pose = nm[1:].split("_")
    walk_idx[(int(c), pose)] = i
peds = []
if pp:
    for zc, hw in STREETS:
        for side in (1, -1):
            z = zc + side * (hw - 1.3)
            xs = [x for x in range(int(X0), int(X1)) if free(x, z)]
            iv, s0, prev = [], None, None
            for x in xs:
                if s0 is None: s0 = x
                elif x != prev + 1: iv.append((s0, prev)); s0 = x
                prev = x
            if s0 is not None: iv.append((s0, prev))
            for a, b in iv:
                if b - a < 18: continue
                for k in range(max(1, int((b - a) / 45))):
                    L = b - a - 4
                    peds.append(dict(a=a + 2, L=L, z=z + R.uniform(-0.6, 0.6), s=R.uniform(0, 2 * L), v=R.uniform(1.1, 1.6), c=R.randrange(4), ph=R.randrange(6)))
    PI = UsdGeom.PointInstancer.Define(stage, "/World/CityTraffic/People")
    PI.CreatePrototypesRel().SetTargets([Sdf.Path(p) for p in pp])
    pa, oa, ia = PI.CreatePositionsAttr(), PI.CreateOrientationsAttr(), PI.CreateProtoIndicesAttr()
    def qy(yaw):
        M = Gf.Matrix4d().SetRotate(Gf.Rotation(Gf.Vec3d(1, 0, 0), 180)) * Gf.Matrix4d().SetRotate(Gf.Rotation(Gf.Vec3d(0, 1, 0), yaw))
        q = M.ExtractRotationQuat(); return Gf.Quath(q.GetReal(), Gf.Vec3h(q.GetImaginary()))
    Q0, Q180 = qy(0), qy(180)
    for f in range(0, FRAMES + 1, 2):
        t = f / FPS; pv, ov, iv_ = [], [], []
        for p in peds:
            s = (p["s"] + p["v"] * t) % (2 * p["L"])
            x, q = (p["a"] + s, Q0) if s < p["L"] else (p["a"] + 2 * p["L"] - s, Q180)
            pv.append(Gf.Vec3f(x, CEIL, p["z"])); ov.append(q)
            iv_.append(walk_idx.get((p["c"], str(int(t * 6 * p["v"] / 1.4 + p["ph"]) % 6)), 0))
        pa.Set(Vt.Vec3fArray(pv), f); oa.Set(Vt.QuathArray(ov), f); ia.Set(Vt.IntArray(iv_), f)
else:
    print("City traffic: people models not found (run upside_street.py once)")
layer.Save()
stage.SetEditTarget(Usd.EditTarget(root))
print("City traffic: %d cars on %d streets, %d pedestrians - press Play. citytraffic_off()/citytraffic_on()" % (len(tracks) if cars_p else 0, len(STREETS), len(peds)))
