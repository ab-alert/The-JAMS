# THE ESCAPE - /CinematicWorld (an earlier city: Tower_xx made of Cube bodies / windows, plus anything else in it)
# stands across the start of the stairs and blocks UpsideCam in frames 0-400 (brown slab + black/white walls).
# This hides ONLY the pieces of CinematicWorld that touch the stairs or the UpsideCam path; the rest of that city stays.
# Stairs, portal and UpsideCam are not touched. Non-destructive: everything goes into CineFix_layer.usda.
#   exec(open(r"<scene folder>/fix_cinematic.py").read())
#   cinefix_off()   -> undo          cine_all_off() -> hide the whole CinematicWorld (if something still blocks)
import os
import numpy as np
import omni.usd
from pxr import Usd, UsdGeom, Sdf, Gf

R = 20.0          # metres kept clear around the camera path (raise to 30-40 if an edge still blocks the view)
PAD = 2.0         # metres kept clear around the stairs
BIG = 300.0       # a piece larger than this is not hidden whole - its children are tested instead

stage = omni.usd.get_context().get_stage()
root = stage.GetRootLayer()
F = os.path.dirname(root.realPath).replace("\\", "/") + "/"
LP = F + "CineFix_layer.usda"
layer = Sdf.Layer.FindOrOpen(LP) or Sdf.Layer.CreateNew(LP)
layer.Clear()
subs = [s_ for s_ in root.subLayerPaths if not s_.endswith("CineFix_layer.usda")]
subs.insert(0, "./CineFix_layer.usda")
root.subLayerPaths[:] = subs

def cinefix_off(): stage.MuteLayer(layer.identifier); print("CinematicWorld fix: off")
def cinefix_on(): stage.UnmuteLayer(layer.identifier); print("CinematicWorld fix: on")
def cine_all_off():
    stage.SetEditTarget(Usd.EditTarget(layer))
    UsdGeom.Imageable(stage.GetPrimAtPath("/CinematicWorld")).MakeInvisible()
    layer.Save(); stage.SetEditTarget(Usd.EditTarget(root)); print("Whole /CinematicWorld hidden (cinefix_off() to undo)")

# ---- camera path ---------------------------------------------------------------------------------------------
cam = stage.GetPrimAtPath("/World/UpsideCam")
t0, t1 = stage.GetStartTimeCode(), stage.GetEndTimeCode()
if t1 <= t0: t0, t1 = 0, 1440
cx = UsdGeom.Xformable(cam)
campts = np.array([list(cx.ComputeLocalToWorldTransform(Usd.TimeCode(f)).ExtractTranslation())
                   for f in np.arange(t0, t1 + 1, 2.0)])

# ---- stairs points (all meshes of the stairs, world space) ---------------------------------------------------
sp = []
st = stage.GetPrimAtPath("/World/AntiGravityStairs")
for p in Usd.PrimRange(st):
    if not p.IsA(UsdGeom.Mesh): continue
    pts = UsdGeom.Mesh(p).GetPointsAttr().Get()
    if not pts: continue
    M = UsdGeom.Xformable(p).ComputeLocalToWorldTransform(Usd.TimeCode.Default())
    a = np.array(pts, dtype=float)
    if len(a) > 4000: a = a[:: len(a) // 4000]
    a = np.c_[a, np.ones(len(a))] @ np.array(M)
    sp.append(a[:, :3])
stairpts = np.vstack(sp) if sp else np.zeros((0, 3))
print("camera samples %d, stairs points %d" % (len(campts), len(stairpts)))

# ---- test pieces of CinematicWorld -----------------------------------------------------------------------------
times = [Usd.TimeCode(f) for f in (t0, (t0 + t1) * 0.25, (t0 + t1) * 0.5, (t0 + t1) * 0.75, t1)]
caches = [UsdGeom.BBoxCache(t, [UsdGeom.Tokens.default_, UsdGeom.Tokens.render], True) for t in times]

def box(prim):
    lo, hi = None, None
    for c in caches:
        r = c.ComputeWorldBound(prim).ComputeAlignedRange()
        if r.IsEmpty(): continue
        a, b = np.array(r.GetMin()), np.array(r.GetMax())
        lo = a if lo is None else np.minimum(lo, a); hi = b if hi is None else np.maximum(hi, b)
    return lo, hi

def hits(lo, hi):
    if np.any(np.all((campts >= lo - R) & (campts <= hi + R), axis=1)): return "camera"
    if len(stairpts) and np.any(np.all((stairpts >= lo - PAD) & (stairpts <= hi + PAD), axis=1)): return "stairs"
    return None

hidden = []
def visit(prim):
    lo, hi = box(prim)
    if lo is None: return
    why = hits(lo, hi)
    if not why: return
    kids = [k for k in prim.GetChildren() if k.IsA(UsdGeom.Imageable)]
    if np.max(hi - lo) > BIG and kids:
        for k in kids: visit(k)
        return
    UsdGeom.Imageable(prim).MakeInvisible()
    hidden.append((str(prim.GetPath()), why, hi - lo))

cw = stage.GetPrimAtPath("/CinematicWorld")
stage.SetEditTarget(Usd.EditTarget(layer))
if cw:
    for k in cw.GetChildren(): visit(k)
else:
    print("No /CinematicWorld on this stage")
layer.Save()
stage.SetEditTarget(Usd.EditTarget(root))
print("CinematicWorld pieces hidden: %d" % len(hidden))
for p, why, s in hidden: print("  %-7s %5.0f x %5.0f x %5.0f  %s" % (why, s[0], s[1], s[2], p))
print("cinefix_off() undo | cine_all_off() hide the whole CinematicWorld")
