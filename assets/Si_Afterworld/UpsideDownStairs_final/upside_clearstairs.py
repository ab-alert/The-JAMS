# THE ESCAPE - keep the main stairs and the UpsideCam flight clean.
# Anything that, during Play, passes through the main stairs or close to UpsideCam along its path is taken out:
#   * moving things (cars, flying cars, VTOLs, fighters, missiles, pedestrians): instances whose path ever enters the
#     stairs, or comes near the camera at the same moment, are switched off (the rest of the traffic keeps running)
#   * see-through clouds / mist / smoke sprites: the sprites on the stairs or along the camera path are cut out,
#     the big mist sheet under the city gets a hole where the stairs and the camera pass (no more white-out)
# Own layer (ClearStairs_layer.usda, strongest). Run it LAST (after the other upside_*.py scripts).
#   exec(open(r"<scene folder>/upside_clearstairs.py").read())        clearstairs_off() / clearstairs_on()
import math, os
import omni.usd
from pxr import Usd, UsdGeom, UsdShade, Sdf, Gf, Vt

stage = omni.usd.get_context().get_stage()
root = stage.GetRootLayer()
F = os.path.dirname(root.realPath).replace("\\", "/") + "/"
LP = F + "ClearStairs_layer.usda"
layer = Sdf.Layer.FindOrOpen(LP) or Sdf.Layer.CreateNew(LP)
layer.Clear()
subs = [s_ for s_ in root.subLayerPaths if not s_.endswith("ClearStairs_layer.usda")]
subs.insert(0, "./ClearStairs_layer.usda")
root.subLayerPaths[:] = subs
def clearstairs_off(): stage.MuteLayer(layer.identifier); print("Clear stairs: off")
def clearstairs_on(): stage.UnmuteLayer(layer.identifier); print("Clear stairs: on")

STAIRS = ["/World/AntiGravityStairs/Steps", "/World/AntiGravityStairs/StepFrost", "/World/AntiGravityStairs/Ice",
          "/World/AntiGravityStairs/StepFrost_trimmed", "/World/AntiGravityStairs/Ice_trimmed"]
CAM = "/World/UpsideCam"
VOX = 8.0                 # voxel size for the stairs volume
PAD = 2                   # + 2 voxels (16 m) of clearance around every step
CAM_R = 35.0              # nothing moving may come closer than this to the camera at the same moment
CAM_SPRITE_R = 60.0       # cloud / smoke sprites: keep this far from the camera path (any time)
D = Usd.TimeCode.Default()
world_inv = UsdGeom.Xformable(stage.GetPrimAtPath("/World")).ComputeLocalToWorldTransform(D).GetInverse()
def to_world_local(prim, t=D):                                  # transform into /World's own space (where we author)
    return UsdGeom.Xformable(prim).ComputeLocalToWorldTransform(t) * world_inv

# ----------------------------------------------------------------------- 1) the stairs volume (voxels) and the camera path
vox = set()
for path in STAIRS:
    p = stage.GetPrimAtPath(path)
    if not p or not p.IsA(UsdGeom.Mesh): continue
    M = to_world_local(p)
    for q in UsdGeom.Mesh(p).GetPointsAttr().Get(D) or []:
        w = M.Transform(Gf.Vec3d(*q)); vox.add((int(w[0] // VOX), int(w[1] // VOX), int(w[2] // VOX)))
hit = set()
for (i, j, k) in vox:
    for a in range(-PAD, PAD + 1):
        for b in range(-PAD, PAD + 1):
            for c in range(-PAD, PAD + 1): hit.add((i + a, j + b, k + c))
def in_stairs(x, y, z): return (int(x // VOX), int(y // VOX), int(z // VOX)) in hit

cam_t, cam_p = [], []
cp = stage.GetPrimAtPath(CAM)
if cp:
    ts = set()
    for op in UsdGeom.Xformable(cp).GetOrderedXformOps(): ts.update(op.GetAttr().GetTimeSamples())
    for t in sorted(ts) or [0.0]:
        w = to_world_local(cp, Usd.TimeCode(t)).ExtractTranslation(); cam_t.append(t); cam_p.append((w[0], w[1], w[2]))
def cam_at(t):
    if not cam_t: return None
    if t <= cam_t[0]: return cam_p[0]
    if t >= cam_t[-1]: return cam_p[-1]
    lo, hi = 0, len(cam_t) - 1
    while hi - lo > 1:
        m = (lo + hi) // 2
        if cam_t[m] <= t: lo = m
        else: hi = m
    f = (t - cam_t[lo]) / max(1e-6, cam_t[hi] - cam_t[lo]); a, b = cam_p[lo], cam_p[hi]
    return tuple(a[k] + (b[k] - a[k]) * f for k in range(3))
CV = 20.0
cam_cells = set()                                               # camera path, any time (for static sprites)
rr = int(math.ceil(CAM_SPRITE_R / CV))
for (x, y, z) in cam_p:
    i, j, k = int(x // CV), int(y // CV), int(z // CV)
    for a in range(-rr, rr + 1):
        for b in range(-rr, rr + 1):
            for c in range(-rr, rr + 1): cam_cells.add((i + a, j + b, k + c))
def near_cam_path(x, y, z): return (int(x // CV), int(y // CV), int(z // CV)) in cam_cells

# ----------------------------------------------------------------------- 2) moving things: switch off the offenders
stage.SetEditTarget(Usd.EditTarget(layer))
report = []
for prim in stage.Traverse():
    if not prim.IsA(UsdGeom.PointInstancer): continue
    pi = UsdGeom.PointInstancer(prim); pa = pi.GetPositionsAttr()
    times = pa.GetTimeSamples()
    if not times: continue                                        # static instancers (buildings) are left alone
    M = to_world_local(prim)
    bad = set(pi.GetInvisibleIdsAttr().Get() or [])
    n0 = len(bad)
    for t in times:
        pts = pa.Get(t); c = cam_at(t)
        for i, q in enumerate(pts):
            if i in bad: continue
            w = M.Transform(Gf.Vec3d(*q))
            if in_stairs(w[0], w[1], w[2]) or (c and (w[0] - c[0]) ** 2 + (w[1] - c[1]) ** 2 + (w[2] - c[2]) ** 2 < CAM_R ** 2):
                bad.add(i)
    if len(bad) > n0:
        pi.CreateInvisibleIdsAttr().Set(Vt.Int64Array(sorted(bad)))
        report.append("%s: %d of %d" % (prim.GetName(), len(bad) - n0, len(pts)))

# ----------------------------------------------------------------------- 3) see-through sprites (clouds, mist, smoke): cut them out
SPRITE_WORDS = ("Puff", "Cloud", "Mist", "Smoke")
def is_sprite(prim):
    m = UsdShade.MaterialBindingAPI(prim).ComputeBoundMaterial()[0]
    return bool(m) and any(w in m.GetPrim().GetName() for w in SPRITE_WORDS)
cut = []
for prim in list(stage.Traverse()):
    if not prim.IsA(UsdGeom.Mesh) or not is_sprite(prim): continue
    mesh = UsdGeom.Mesh(prim); P = mesh.GetPointsAttr().Get(D); C = mesh.GetFaceVertexCountsAttr().Get(D); I = mesh.GetFaceVertexIndicesAttr().Get(D)
    if not P or not C: continue
    M = to_world_local(prim); Minv = M.GetInverse()
    st = UsdGeom.PrimvarsAPI(prim).GetPrimvar("st"); stv = st.Get(D) if st else None; sti = st.GetInterpolation() if st else None
    if len(C) <= 4:                                               # one huge sheet: re-tile it so a hole can be cut
        W_ = [M.Transform(Gf.Vec3d(*q)) for q in P]
        x0, x1 = min(w[0] for w in W_), max(w[0] for w in W_); z0, z1 = min(w[2] for w in W_), max(w[2] for w in W_); y = W_[0][1]
        if x1 - x0 < 200: continue
        uv0 = stv[0] if stv else Gf.Vec2f(0, 0); uv2 = stv[2] if stv and len(stv) > 2 else Gf.Vec2f(1, 1)
        su = (uv2[0] - uv0[0]) / max(1e-6, (x1 - x0)); sv = (uv2[1] - uv0[1]) / max(1e-6, (z1 - z0))
        cell = 40.0; NP, NC, NI, NU = [], [], [], []
        nx_, nz_ = int((x1 - x0) / cell), int((z1 - z0) / cell); removed = 0
        for a in range(nx_):
            for b in range(nz_):
                xa, xb, za, zb = x0 + a * cell, x0 + (a + 1) * cell, z0 + b * cell, z0 + (b + 1) * cell
                cx, cz = (xa + xb) / 2, (za + zb) / 2
                if in_stairs(cx, y, cz) or near_cam_path(cx, y, cz) or any(in_stairs(xx, y, zz) for xx in (xa, xb) for zz in (za, zb)):
                    removed += 1; continue
                base = len(NP)
                for (xx, zz) in ((xa, za), (xa, zb), (xb, zb), (xb, za)):
                    NP.append(Gf.Vec3f(*Minv.Transform(Gf.Vec3d(xx, y, zz)))); NU.append(Gf.Vec2f(uv0[0] + (xx - x0) * su, uv0[1] + (zz - z0) * sv))
                NC.append(4); NI += [base, base + 1, base + 2, base + 3]
        if removed == 0: continue
        mesh.CreatePointsAttr().Set(Vt.Vec3fArray(NP)); mesh.CreateFaceVertexCountsAttr().Set(Vt.IntArray(NC)); mesh.CreateFaceVertexIndicesAttr().Set(Vt.IntArray(NI))
        UsdGeom.PrimvarsAPI(prim).CreatePrimvar("st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.faceVarying).Set(Vt.Vec2fArray(NU))
        cut.append("%s: hole of %d tiles" % (prim.GetName(), removed)); continue
    keep, off, fv_keep, used = [], 0, [], set()
    for f_i, c in enumerate(C):
        ids = I[off:off + c]
        cen = Gf.Vec3d(0, 0, 0)
        for v in ids: cen += Gf.Vec3d(*P[v])
        w = M.Transform(cen / c)
        if not (in_stairs(w[0], w[1], w[2]) or near_cam_path(w[0], w[1], w[2])):
            keep.append(list(ids)); fv_keep.append((off, c)); used.update(ids)
        off += c
    if len(keep) == len(C): continue
    used = sorted(used); remap = {v: k for k, v in enumerate(used)}
    mesh.CreatePointsAttr().Set(Vt.Vec3fArray([P[v] for v in used]))
    mesh.CreateFaceVertexCountsAttr().Set(Vt.IntArray([len(f) for f in keep]))
    mesh.CreateFaceVertexIndicesAttr().Set(Vt.IntArray([remap[v] for f in keep for v in f]))
    if stv is not None:
        if sti == UsdGeom.Tokens.faceVarying: st.Set(Vt.Vec2fArray([stv[o + k] for (o, c) in fv_keep for k in range(c)]))
        elif sti == UsdGeom.Tokens.vertex: st.Set(Vt.Vec2fArray([stv[v] for v in used]))
    cut.append("%s: %d of %d sprites" % (prim.GetName(), len(C) - len(keep), len(C)))

# ----------------------------------------------------------------------- 4) other cameras: their viewport icons fly through the stairs
#      (a camera that is switched invisible can still be looked through; only its icon disappears)
cams_hidden = []
for prim in stage.Traverse():
    if prim.IsA(UsdGeom.Camera) and prim.GetPath() != Sdf.Path(CAM) and not str(prim.GetPath()).startswith("/OmniverseKit"):
        UsdGeom.Imageable(prim).MakeInvisible(); cams_hidden.append(prim.GetName())

# ----------------------------------------------------------------------- 5) floating chunks / debris / any other animated object near the stairs or the camera
KEEP = ("AntiGravityStairs", "Portal", "TDScreen", "UpsideCam", "HangingCity", "Worlds")
cam_world = []
if cp:
    for t in cam_t: cam_world.append((t, UsdGeom.Xformable(cp).ComputeLocalToWorldTransform(Usd.TimeCode(t)).ExtractTranslation()))
def cam_world_at(t):
    if not cam_world: return None
    best = min(cam_world, key=lambda c: abs(c[0] - t)); return best[1]
Mw = UsdGeom.Xformable(stage.GetPrimAtPath("/World")).ComputeLocalToWorldTransform(D)
def stairs_world_hit(rng):
    # test the 8 corners + centre of a world-space box against the stairs voxels (which live in /World space)
    lo, hi = rng.GetMin(), rng.GetMax(); inv = Mw.GetInverse()
    for x in (lo[0], (lo[0] + hi[0]) / 2, hi[0]):
        for y in (lo[1], (lo[1] + hi[1]) / 2, hi[1]):
            for z in (lo[2], (lo[2] + hi[2]) / 2, hi[2]):
                w = inv.Transform(Gf.Vec3d(x, y, z))
                if in_stairs(w[0], w[1], w[2]): return True
    return False
def dist_box(rng, p):
    lo, hi = rng.GetMin(), rng.GetMax()
    d = [max(lo[k] - p[k], 0.0, p[k] - hi[k]) for k in range(3)]
    return math.sqrt(sum(v * v for v in d))
groups = []
for name in ("FloatingChunks", "DebrisFallingUp"):
    g_ = stage.GetPrimAtPath("/World/" + name)
    if g_: groups += list(g_.GetChildren())
for prim in stage.Traverse():                                     # anything else that moves on its own
    if not prim.IsA(UsdGeom.Xformable) or prim.IsA(UsdGeom.Camera) or prim.IsA(UsdGeom.PointInstancer): continue
    if any(k in str(prim.GetPath()) for k in KEEP): continue
    ops = UsdGeom.Xformable(prim).GetOrderedXformOps()
    if any(op.GetAttr().GetNumTimeSamples() > 1 for op in ops) and prim not in groups: groups.append(prim)
hidden_objs = []
for prim in groups:
    if any(k in str(prim.GetPath()) for k in KEEP): continue
    ts = set()
    q = prim
    while q and q.GetPath() != Sdf.Path("/"):
        if q.IsA(UsdGeom.Xformable):
            for op in UsdGeom.Xformable(q).GetOrderedXformOps(): ts.update(op.GetAttr().GetTimeSamples())
        q = q.GetParent()
    ts = sorted(ts) or [cam_t[0] if cam_t else 0.0]
    if len(ts) > 120: ts = ts[::max(1, len(ts) // 120)]
    bad = False
    for t in ts:
        rng = UsdGeom.BBoxCache(Usd.TimeCode(t), [UsdGeom.Tokens.default_, UsdGeom.Tokens.render], True).ComputeWorldBound(prim).ComputeAlignedRange()
        if rng.IsEmpty(): continue
        c = cam_world_at(t)
        if stairs_world_hit(rng) or (c is not None and dist_box(rng, c) < CAM_R):
            bad = True; break
        if len(ts) == 1 and cam_world:                            # static: test against the whole camera path
            if any(dist_box(rng, cw) < 20.0 for _, cw in cam_world): bad = True; break
    if bad:
        UsdGeom.Imageable(prim).MakeInvisible(); hidden_objs.append(prim.GetName())

layer.Save()
stage.SetEditTarget(Usd.EditTarget(root))
print("Clear stairs: camera samples %d, stairs voxels %d" % (len(cam_p), len(vox)))
print("  moving things switched off -> " + ("; ".join(report) if report else "none"))
print("  sprites cut -> " + ("; ".join(cut) if cut else "none"))
print("  other cameras hidden (icons only) -> %s" % ", ".join(cams_hidden))
print("  floating / animated objects hidden -> %d: %s" % (len(hidden_objs), ", ".join(hidden_objs[:30])))
print("  clearstairs_off() to undo")
