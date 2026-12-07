# THE ESCAPE - close the hollow between the overhead ground and the hanging towers.
# Some towers stop short of the ground above them (a band of empty air between ground and tower tops).
# For every tower this finds the ground surface directly above it and adds a "connector" block with the tower's own
# footprint and material from the tower top up into the ground, so every building really hangs from the ground.
# Works for the box towers (HangingCity meshes) and for the instanced buildings. Stairs / camera path are left clear.
# Own layer (GapFix_layer.usda):  gapfix_off() undoes it.
#   exec(open(r"<scene folder>/fix_gap.py").read())
import os, math
import numpy as np
import omni.usd
from pxr import Usd, UsdGeom, UsdShade, Sdf, Gf, Vt

CELL = 10.0            # ground sampling grid (m)
MIN_GAP, MAX_GAP = 0.5, 400.0
SLAB = True            # also lay a continuous ground slab at the level where the city meets the ground
SINK = 3.0             # how far the connector goes into the ground
SKIP_NAMES = ("Cloud", "Puff", "Mist", "Smoke", "Fog", "Sky", "Vine", "Leaves", "Spore", "Hull", "Mothership", "Water")

stage = omni.usd.get_context().get_stage()
root = stage.GetRootLayer()
F = os.path.dirname(root.realPath).replace("\\", "/") + "/"
LP = F + "GapFix_layer.usda"
layer = Sdf.Layer.FindOrOpen(LP) or Sdf.Layer.CreateNew(LP)
layer.Clear()
subs = [s_ for s_ in root.subLayerPaths if not s_.endswith("GapFix_layer.usda")]
subs.insert(0, "./GapFix_layer.usda")
root.subLayerPaths[:] = subs
def gapfix_off(): stage.MuteLayer(layer.identifier); print("Gap fix: off")
def gapfix_on(): stage.UnmuteLayer(layer.identifier); print("Gap fix: on")

T0 = Usd.TimeCode.Default()
bc = UsdGeom.BBoxCache(T0, [UsdGeom.Tokens.default_, UsdGeom.Tokens.render], True)
def wmat(prim): return np.array(UsdGeom.Xformable(prim).ComputeLocalToWorldTransform(T0))
def visible(prim): return UsdGeom.Imageable(prim).ComputeVisibility(T0) != UsdGeom.Tokens.invisible

# ---------------------------------------------------------------- 1) towers: (xmin,xmax,ymin,ymax,zmin,zmax, material, group)
towers = []
for prim in stage.Traverse():
    ps = str(prim.GetPath())
    if "/Protos/" in ps or not visible(prim): continue
    if prim.IsA(UsdGeom.Mesh) and "/HangingCity/" in ps:
        m = UsdGeom.Mesh(prim); cnt = m.GetFaceVertexCountsAttr().Get(); idx = m.GetFaceVertexIndicesAttr().Get()
        if not cnt or len(idx) % 24 or any(c != 4 for c in cnt[:60]): continue
        P = np.array(m.GetPointsAttr().Get(), dtype=float); W = (np.c_[P, np.ones(len(P))] @ wmat(prim))[:, :3]
        ix = np.array(idx).reshape(-1, 24)
        mat = UsdShade.MaterialBindingAPI(prim).ComputeBoundMaterial()[0]
        for row in ix:
            v = W[row]; towers.append((v[:, 0].min(), v[:, 0].max(), v[:, 1].min(), v[:, 1].max(), v[:, 2].min(), v[:, 2].max(), mat, ps))
    elif prim.IsA(UsdGeom.PointInstancer) and "Building" in ps:
        pi = UsdGeom.PointInstancer(prim)
        protos = pi.GetPrototypesRel().GetTargets()
        xf = pi.ComputeInstanceTransformsAtTime(T0, T0)
        pidx = pi.GetProtoIndicesAttr().Get()
        hidden = set(pi.GetInvisibleIdsAttr().Get() or [])
        Mi = wmat(prim)
        pbox, pmat = [], []
        for t in protos:
            pp = stage.GetPrimAtPath(t)
            r = bc.ComputeUntransformedBound(pp).ComputeAlignedRange()
            lx = np.array(UsdGeom.Xformable(pp).GetLocalTransformation(T0))
            pbox.append((np.array(r.GetMin()), np.array(r.GetMax()), lx))
            mm = None
            for d in Usd.PrimRange(pp):
                if d.IsA(UsdGeom.Mesh):
                    mm = UsdShade.MaterialBindingAPI(d).ComputeBoundMaterial()[0]
                    if mm: break
            pmat.append(mm)
        for i, X in enumerate(xf or []):
            if i in hidden: continue
            lo, hi, lx = pbox[pidx[i]]
            c8 = np.array([[x, y, z, 1.0] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
            w = (c8 @ lx @ np.array(X) @ Mi)[:, :3]
            towers.append((w[:, 0].min(), w[:, 0].max(), w[:, 1].min(), w[:, 1].max(), w[:, 2].min(), w[:, 2].max(), pmat[pidx[i]], ps))
print("Gap fix: %d buildings" % len(towers))
if not towers: raise RuntimeError("no buildings found")
tops = np.array([t[3] for t in towers])
vals, cnts = np.unique(np.round(tops), return_counts=True)
SLAB_Y = float(vals[np.argmax(cnts)]) + 0.3                                   # most towers end here = the city ground
print("Gap fix: city ground level %.1f (where %d of %d buildings end)" % (SLAB_Y, int(cnts.max()), len(tops)))
ground_mat = [None, 0.0]

# ---------------------------------------------------------------- 2) the overhead ground: big flat meshes above the towers
grid = {}
def add_y(x, z, y):
    k = (int(math.floor(x / CELL)), int(math.floor(z / CELL))); grid.setdefault(k, []).append(y)
nground = 0
lowest = np.percentile(tops, 20) - 50
for prim in stage.Traverse():
    ps = str(prim.GetPath())
    if not prim.IsA(UsdGeom.Mesh) or "/Protos/" in ps or any(n in ps for n in SKIP_NAMES) or not visible(prim): continue
    r = bc.ComputeWorldBound(prim).ComputeAlignedRange()
    if r.IsEmpty(): continue
    lo, hi = np.array(r.GetMin()), np.array(r.GetMax()); sz = hi - lo
    if sz[0] < 150 or sz[2] < 150 or sz[1] > 0.35 * min(sz[0], sz[2]) or hi[1] < lowest: continue
    m = UsdGeom.Mesh(prim)
    P = np.array(m.GetPointsAttr().Get(), dtype=float); W = (np.c_[P, np.ones(len(P))] @ wmat(prim))[:, :3]
    cnt = np.array(m.GetFaceVertexCountsAttr().Get()); idx = np.array(m.GetFaceVertexIndicesAttr().Get())
    nground += 1
    if sz[0] * sz[2] > ground_mat[1]:
        ground_mat[:] = [UsdShade.MaterialBindingAPI(prim).ComputeBoundMaterial()[0], sz[0] * sz[2]]
    if len(cnt) > 30000:                                            # dense: use the vertices
        for v in W: add_y(v[0], v[2], v[1])
        continue
    o = 0
    for c in cnt:                                                   # coarse: rasterise every triangle into the grid
        f = W[idx[o:o + c]]; o += c
        for k in range(1, c - 1):
            a, b, d = f[0], f[k], f[k + 1]
            x0, x1 = min(a[0], b[0], d[0]), max(a[0], b[0], d[0]); z0, z1 = min(a[2], b[2], d[2]), max(a[2], b[2], d[2])
            den = (b[2] - d[2]) * (a[0] - d[0]) + (d[0] - b[0]) * (a[2] - d[2])
            if abs(den) < 1e-9: continue
            for gx in range(int(math.floor(x0 / CELL)), int(math.floor(x1 / CELL)) + 1):
                for gz in range(int(math.floor(z0 / CELL)), int(math.floor(z1 / CELL)) + 1):
                    x, z = (gx + 0.5) * CELL, (gz + 0.5) * CELL
                    l1 = ((b[2] - d[2]) * (x - d[0]) + (d[0] - b[0]) * (z - d[2])) / den
                    l2 = ((d[2] - a[2]) * (x - d[0]) + (a[0] - d[0]) * (z - d[2])) / den
                    l3 = 1 - l1 - l2
                    if min(l1, l2, l3) < -0.02: continue
                    grid.setdefault((gx, gz), []).append(l1 * a[1] + l2 * b[1] + l3 * d[1])
print("Gap fix: %d ground surfaces sampled into %d cells" % (nground, len(grid)))

def ground_above(t):
    ys = []
    for gx in range(int(math.floor(t[0] / CELL)), int(math.floor(t[1] / CELL)) + 1):
        for gz in range(int(math.floor(t[4] / CELL)), int(math.floor(t[5] / CELL)) + 1):
            ys += [y for y in grid.get((gx, gz), []) if y > t[3] - 0.5]
    if SLAB and SLAB_Y > t[3] - 0.5: ys.append(SLAB_Y)
    return min(ys) if ys else None

# keep-out: stairs + camera path
cam = None
try:
    cx = UsdGeom.Xformable(stage.GetPrimAtPath("/World/UpsideCam"))
    t0, t1 = stage.GetStartTimeCode(), stage.GetEndTimeCode()
    cam = np.array([list(cx.ComputeLocalToWorldTransform(Usd.TimeCode(f)).ExtractTranslation()) for f in np.arange(t0, max(t1, t0 + 1) + 1, 2)])
except Exception: pass
def clear(b):
    if b[0] < 255 and b[1] > -45 and b[4] < 50 and b[5] > -50 and b[2] < 245: return False
    if cam is not None and np.any(np.all((cam >= [b[0] - 5, b[2] - 5, b[4] - 5]) & (cam <= [b[1] + 5, b[3] + 5, b[5] + 5]), axis=1)): return False
    return True

# ---------------------------------------------------------------- 3) connector blocks, one mesh per material
stage.SetEditTarget(Usd.EditTarget(layer))
G = "/World/GapFix"
UsdGeom.Xform.Define(stage, G)
if SLAB:                                                                     # the continuous city ground
    lo = np.array([min(t[0] for t in towers), min(t[4] for t in towers)]) - 150
    hi = np.array([max(t[1] for t in towers), max(t[5] for t in towers)]) + 150
    sl = UsdGeom.Mesh.Define(stage, G + "/CityGround")
    sl.CreatePointsAttr(Vt.Vec3fArray([Gf.Vec3f(float(lo[0]), SLAB_Y, float(lo[1])), Gf.Vec3f(float(hi[0]), SLAB_Y, float(lo[1])),
                                       Gf.Vec3f(float(hi[0]), SLAB_Y, float(hi[1])), Gf.Vec3f(float(lo[0]), SLAB_Y, float(hi[1]))]))
    sl.CreateFaceVertexCountsAttr([4]); sl.CreateFaceVertexIndicesAttr([0, 1, 2, 3]); sl.CreateDoubleSidedAttr(True)
    n_ = max(1.0, (hi[0] - lo[0]) / 40.0)
    UsdGeom.PrimvarsAPI(sl).CreatePrimvar("st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.vertex).Set(
        Vt.Vec2fArray([Gf.Vec2f(0, 0), Gf.Vec2f(n_, 0), Gf.Vec2f(n_, n_), Gf.Vec2f(0, n_)]))
    gm = ground_mat[0]
    if not gm:
        gm = UsdShade.Material.Define(stage, G + "/GroundMat")
        sh = UsdShade.Shader.Define(stage, G + "/GroundMat/pbr"); sh.CreateIdAttr("UsdPreviewSurface")
        sh.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(0.06, 0.06, 0.065))
        sh.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(0.85)
        sh.CreateOutput("surface", Sdf.ValueTypeNames.Token); gm.CreateSurfaceOutput().ConnectToSource(sh.ConnectableAPI(), "surface")
    UsdShade.MaterialBindingAPI.Apply(sl.GetPrim()).Bind(gm)
groups, gaps = {}, []
for t in towers:
    gy = ground_above(t)
    if gy is None: continue
    gap = gy - t[3]
    if not (MIN_GAP < gap < MAX_GAP): continue
    inset = 0.15
    b = (t[0] + inset, t[1] - inset, t[3] - 0.5, gy + SINK, t[4] + inset, t[5] - inset)
    if not clear(b): continue
    key = str(t[6].GetPath()) if t[6] else "none"
    groups.setdefault(key, (t[6], []))[1].append(b); gaps.append(gap)
n = 0
for key, (mat, bl) in groups.items():
    P, C, I = [], [], []
    for (x0, x1, y0, y1, z0, z1) in bl:
        b0 = len(P)
        P += [Gf.Vec3f(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
        for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
            I += [b0 + i for i in q]; C.append(4)
    m = UsdGeom.Mesh.Define(stage, "%s/Connect%02d" % (G, n)); n += 1
    m.CreatePointsAttr(Vt.Vec3fArray(P)); m.CreateFaceVertexCountsAttr(C); m.CreateFaceVertexIndicesAttr(I)
    m.CreateSubdivisionSchemeAttr("none"); m.CreateDoubleSidedAttr(True)
    if mat: UsdShade.MaterialBindingAPI.Apply(m.GetPrim()).Bind(mat)
layer.Save()
stage.SetEditTarget(Usd.EditTarget(root))
if gaps:
    print("Gap fix v2: %d towers connected to the ground (gap median %.0f m, max %.0f m). gapfix_off() to undo."
          % (len(gaps), float(np.median(gaps)), float(np.max(gaps))))
else:
    print("Gap fix: no gaps found under a ground surface. Send Claude a screenshot with the floating tower selected.")
