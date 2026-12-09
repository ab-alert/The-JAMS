# THE ESCAPE - pull the giant megastructure fragments (the huge leaning broken blocks) in to the edge of the city.
# Each fragment slides straight towards the city centre until it is MARGIN metres from the nearest tower, so it
# stands right at the city's edge without cutting into buildings. Stairs and the UpsideCam path stay clear.
# Own layer (MegaMove_layer.usda): megamove_off() puts them back.
#   exec(open(r"<scene folder>/fix_mega_edge.py").read())
import os, math
import numpy as np
import omni.usd
from pxr import Usd, UsdGeom, Sdf, Gf

MARGIN = 20.0           # metres left between a fragment and the nearest tower
STEP = 8.0
ONLY = None             # e.g. ["Fragment03", "Fragment07"] to move only these; None = all fragments
MEGA = "/World/Atmosphere/Mega"

stage = omni.usd.get_context().get_stage()
root = stage.GetRootLayer()
F = os.path.dirname(root.realPath).replace("\\", "/") + "/"
LP = F + "MegaMove_layer.usda"
layer = Sdf.Layer.FindOrOpen(LP) or Sdf.Layer.CreateNew(LP)
layer.Clear()
subs = [s_ for s_ in root.subLayerPaths if not s_.endswith("MegaMove_layer.usda")]
subs.insert(0, "./MegaMove_layer.usda")
root.subLayerPaths[:] = subs
def megamove_off(): stage.MuteLayer(layer.identifier); print("Megastructures: back in place")
def megamove_on(): stage.UnmuteLayer(layer.identifier); print("Megastructures: at the city edge")
T0 = Usd.TimeCode.Default()

# towers (world boxes)
boxes = []
for path in ("/World/HangingCity/Towers", "/World/HangingCity/TowersDark"):
    tp = stage.GetPrimAtPath(path)
    if not tp: continue
    P = np.array(UsdGeom.Mesh(tp).GetPointsAttr().Get(), dtype=float)
    ix = np.array(UsdGeom.Mesh(tp).GetFaceVertexIndicesAttr().Get(), dtype=np.int64)
    W = (np.c_[P, np.ones(len(P))] @ np.array(UsdGeom.Xformable(tp).ComputeLocalToWorldTransform(T0)))[:, :3]
    for b0 in range(0, len(ix) - 23, 24):
        v = W[ix[b0:b0 + 24]]
        boxes.append([v[:, 0].min(), v[:, 0].max(), v[:, 1].min(), v[:, 1].max(), v[:, 2].min(), v[:, 2].max()])
if not boxes: raise RuntimeError("no towers found under /World/HangingCity")
B = np.array(boxes)
centre = np.array([(B[:, 0].min() + B[:, 1].max()) / 2, (B[:, 4].min() + B[:, 5].max()) / 2])
LO = B[:, [0, 2, 4]] - MARGIN; HI = B[:, [1, 3, 5]] + MARGIN

cam = None
try:
    cx = UsdGeom.Xformable(stage.GetPrimAtPath("/World/UpsideCam"))
    t0, t1 = stage.GetStartTimeCode(), stage.GetEndTimeCode()
    cam = np.array([list(cx.ComputeLocalToWorldTransform(Usd.TimeCode(f)).ExtractTranslation()) for f in np.arange(t0, max(t1, t0 + 1) + 1, 3)])
except Exception: pass

def shell_points(prim):
    pts = []
    for d in Usd.PrimRange(prim):
        if not d.IsA(UsdGeom.Mesh): continue
        P = np.array(UsdGeom.Mesh(d).GetPointsAttr().Get() or [], dtype=float)
        if not len(P): continue
        if len(P) > 3000: P = P[:: len(P) // 3000]
        pts.append((np.c_[P, np.ones(len(P))] @ np.array(UsdGeom.Xformable(d).ComputeLocalToWorldTransform(T0)))[:, :3])
    return np.vstack(pts) if pts else None

def hits(Q):
    if np.any(np.all((Q[:, None, :] >= LO[None]) & (Q[:, None, :] <= HI[None]), axis=2)): return True
    if np.any((Q[:, 0] > -60) & (Q[:, 0] < 270) & (np.abs(Q[:, 2]) < 70) & (Q[:, 1] < 250)): return True   # stairs
    if cam is not None:
        d = np.min(np.linalg.norm(Q[::7, None, :] - cam[None, ::2, :], axis=2))
        if d < 40: return True
    return False

stage.SetEditTarget(Usd.EditTarget(layer))
mega = stage.GetPrimAtPath(MEGA)
moved = []
for prim in (mega.GetChildren() if mega else []):
    name = prim.GetName()
    if not name.startswith("Fragment") or (ONLY and name not in ONLY): continue
    Q = shell_points(prim)
    if Q is None: continue
    Qs = Q[:: max(1, len(Q) // 600)]
    c = Qs[:, [0, 2]].mean(0); d = centre - c; dist = np.linalg.norm(d)
    if dist < 1: continue
    d /= dist
    if hits(Qs):
        print("  %s already touches the city - left as is" % name); continue
    best = 0.0; s = STEP
    while s < dist:
        off = np.array([d[0] * s, 0.0, d[1] * s])
        if hits(Qs + off): break
        best = s; s += STEP
    if best <= 0: continue
    x = UsdGeom.Xformable(prim)
    op = x.AddTranslateOp(UsdGeom.XformOp.PrecisionDouble, "toCity")            # outermost: a pure world shift
    x.SetXformOpOrder([op] + [o for o in x.GetOrderedXformOps() if o.GetOpName() != op.GetOpName()])
    op.Set(Gf.Vec3d(float(d[0] * best), 0.0, float(d[1] * best)))
    moved.append((name, best))
layer.Save()
stage.SetEditTarget(Usd.EditTarget(root))
for n, b in moved: print("  %-12s moved %4.0f m towards the city" % (n, b))
print("Megastructures: %d moved to the city edge (margin %.0f m). megamove_off() to undo." % (len(moved), MARGIN))
