# THE ESCAPE - remove the ice (thick frost blocks on the treads + icicles underneath) from the LAST few steps of the stairs.
# The stairs themselves are not touched. Non-destructive: the original ice meshes are hidden in this layer and trimmed
# copies (without the top steps' ice) are added next to them.  stairfix_off() brings the original ice back.
#   exec(open(r"<scene folder>/upside_stairfix.py").read())
import omni.usd
from pxr import Usd, UsdGeom, UsdShade, Sdf, Vt

import os as _os, omni.usd as _ou; F = _os.path.dirname(_ou.get_context().get_stage().GetRootLayer().realPath).replace("\\", "/") + "/"   # the folder of the opened scene
TOP_Y = 185.0                       # ice on steps above this height (the last ~6 steps before the city) is removed
stage = omni.usd.get_context().get_stage()
root = stage.GetRootLayer()
LP = F + "StairFix_layer.usda"
layer = Sdf.Layer.FindOrOpen(LP) or Sdf.Layer.CreateNew(LP)
layer.Clear()
subs = [s_ for s_ in root.subLayerPaths if not s_.endswith("StairFix_layer.usda")]
subs.insert(0, "./StairFix_layer.usda")
root.subLayerPaths[:] = subs
def stairfix_off(): stage.MuteLayer(layer.identifier); print("Stair fix: off (original ice back)")
def stairfix_on(): stage.UnmuteLayer(layer.identifier); print("Stair fix: on")

T = Usd.TimeCode.Default()
stage.SetEditTarget(Usd.EditTarget(layer))
removed = {}
for name in ("StepFrost", "Ice"):
    src = stage.GetPrimAtPath("/World/AntiGravityStairs/" + name)
    if not src: continue
    m = UsdGeom.Mesh(src)
    P = m.GetPointsAttr().Get(T); C = list(m.GetFaceVertexCountsAttr().Get(T)); I = list(m.GetFaceVertexIndicesAttr().Get(T))
    # faces -> connected pieces (shared vertices); drop the pieces sitting high on the stairs
    par = list(range(len(P)))
    def f(a):
        while par[a] != a: par[a] = par[par[a]]; a = par[a]
        return a
    off = 0; faces = []
    for c in C:
        fv = I[off:off + c]; off += c; faces.append(fv)
        for v in fv[1:]: par[f(v)] = f(fv[0])
    sumy, cnt = {}, {}
    for i, p in enumerate(P):
        r = f(i); sumy[r] = sumy.get(r, 0.0) + p[1]; cnt[r] = cnt.get(r, 0) + 1
    drop = {r for r in sumy if sumy[r] / cnt[r] > TOP_Y}
    keep_f = [fv for fv in faces if f(fv[0]) not in drop]
    used = sorted({v for fv in keep_f for v in fv}); remap = {v: k for k, v in enumerate(used)}
    dst = UsdGeom.Mesh.Define(stage, "/World/AntiGravityStairs/%s_trimmed" % name)
    dst.CreatePointsAttr(Vt.Vec3fArray([P[v] for v in used]))
    dst.CreateFaceVertexCountsAttr(Vt.IntArray([len(fv) for fv in keep_f]))
    dst.CreateFaceVertexIndicesAttr(Vt.IntArray([remap[v] for fv in keep_f for v in fv]))
    for a in ("subdivisionScheme", "doubleSided", "orientation"):                  # keep the look of the original
        at = src.GetAttribute(a)
        if at and at.HasAuthoredValue(): dst.GetPrim().CreateAttribute(a, at.GetTypeName()).Set(at.Get())
    for pv in UsdGeom.PrimvarsAPI(src).GetPrimvars():                             # UVs / normals, per-vertex or per-face-vertex
        interp = pv.GetInterpolation(); val = pv.Get(T)
        if val is None: continue
        if interp == UsdGeom.Tokens.vertex: new = [val[v] for v in used]
        elif interp == UsdGeom.Tokens.faceVarying:
            new, o = [], 0
            for fv in faces:
                if f(fv[0]) not in drop: new += list(val[o:o + len(fv)])
                o += len(fv)
        else: continue
        UsdGeom.PrimvarsAPI(dst).CreatePrimvar(pv.GetPrimvarName(), pv.GetTypeName(), interp).Set(new)
    mat = UsdShade.MaterialBindingAPI(src).ComputeBoundMaterial()[0]
    if mat: UsdShade.MaterialBindingAPI.Apply(dst.GetPrim()).Bind(mat)
    UsdGeom.Imageable(src).MakeInvisible()
    removed[name] = len(faces) - len(keep_f)
layer.Save()
stage.SetEditTarget(Usd.EditTarget(root))
print("Stair fix: ice removed from the last steps (faces removed: %s). stairfix_off() to undo." % removed)
