# THE ESCAPE - Movie Capture shows the traffic frozen: on this renderer the animated GPU instancers (time-sampled
# PointInstancer positions) do not update during capture, while ordinary animated objects (camera, debris) do.
# This "bakes" every moving vehicle instancer into ordinary animated objects (one Xform per vehicle, referencing the
# same car / flyer model, with the same keyframes), and hides the original instancer. Stairs/portal/cameras untouched.
# Walking pedestrians (pose-swapping instancers) are left as they are.
#   exec(open(r"<scene folder>/bake_traffic.py").read())        bake_off() -> back to the instancers
import os
import omni.usd
from pxr import Usd, UsdGeom, Sdf, Gf

MAX_TOTAL = 4000                                   # safety cap on the number of baked vehicles
stage = omni.usd.get_context().get_stage()
root = stage.GetRootLayer()
F = os.path.dirname(root.realPath).replace("\\", "/") + "/"
LP = F + "BakeTraffic_layer.usda"
layer = Sdf.Layer.FindOrOpen(LP) or Sdf.Layer.CreateNew(LP)
layer.Clear()
subs = [s_ for s_ in root.subLayerPaths if not s_.endswith("BakeTraffic_layer.usda")]
subs.insert(0, "./BakeTraffic_layer.usda")
root.subLayerPaths[:] = subs
def bake_off(): stage.MuteLayer(layer.identifier); print("Baked traffic: off (instancers back)")
def bake_on(): stage.UnmuteLayer(layer.identifier); print("Baked traffic: on")

# find moving vehicle instancers (positions keyed over time, model index NOT keyed = not walking people)
todo = []
for prim in stage.Traverse():
    if not prim.IsA(UsdGeom.PointInstancer): continue
    pi = UsdGeom.PointInstancer(prim)
    if pi.GetPositionsAttr().GetNumTimeSamples() < 2: continue
    if pi.GetProtoIndicesAttr().GetNumTimeSamples() > 1: continue
    if UsdGeom.Imageable(prim).ComputeVisibility() == UsdGeom.Tokens.invisible: continue
    todo.append(pi)

stage.SetEditTarget(Usd.EditTarget(layer))
total = 0
for pi in todo:
    prim = pi.GetPrim()
    protos = pi.GetPrototypesRel().GetTargets()
    idx = list(pi.GetProtoIndicesAttr().Get() or [])
    if not idx or not protos: continue
    ids = pi.GetIdsAttr().Get()
    ids = list(ids) if ids else list(range(len(idx)))
    hidden = set(pi.GetInvisibleIdsAttr().Get() or [])
    keep = [i for i in range(len(idx)) if ids[i] not in hidden]
    if total + len(keep) > MAX_TOTAL:
        print("  skipped (cap reached):", prim.GetPath(), len(keep)); continue
    times = pi.GetPositionsAttr().GetTimeSamples()
    P = {t: pi.GetPositionsAttr().Get(t) for t in times}
    oa = pi.GetOrientationsAttr()
    O = {t: oa.Get(t) for t in times} if oa.HasAuthoredValue() else None
    sa = pi.GetScalesAttr()
    S = sa.Get() if sa.HasAuthoredValue() else None
    base = str(prim.GetPath()) + "_Baked"
    UsdGeom.Xform.Define(stage, base)
    for n, i in enumerate(keep):
        x = UsdGeom.Xform.Define(stage, "%s/V%04d" % (base, n))
        x.GetPrim().GetReferences().AddInternalReference(protos[idx[i]])
        x.CreateVisibilityAttr().Set(UsdGeom.Tokens.inherited)          # model copies may be authored hidden
        tr = x.AddTranslateOp(UsdGeom.XformOp.PrecisionFloat, "bake")
        orr = x.AddOrientOp(UsdGeom.XformOp.PrecisionFloat, "bake") if O else None
        if S is not None and i < len(S): x.AddScaleOp(UsdGeom.XformOp.PrecisionFloat, "bake").Set(Gf.Vec3f(S[i]))
        for t in times:
            if i < len(P[t]): tr.Set(Gf.Vec3f(P[t][i]), t)
            if orr is not None and i < len(O[t]):
                q = O[t][i]; orr.Set(Gf.Quatf(float(q.GetReal()), Gf.Vec3f(q.GetImaginary())), t)
        # the referenced model may carry its own transform: put it under the bake ops
        ops = x.GetOrderedXformOps()
        x.SetXformOpOrder([o for o in ops if "bake" in o.GetOpName()] + [o for o in ops if "bake" not in o.GetOpName()])
    UsdGeom.Imageable(prim).MakeInvisible()
    total += len(keep)
    print("  baked %4d  %s" % (len(keep), prim.GetPath()))
layer.Save()
stage.SetEditTarget(Usd.EditTarget(root))
print("Baked %d moving vehicles from %d instancers - capture again. bake_off() to undo." % (total, len(todo)))
