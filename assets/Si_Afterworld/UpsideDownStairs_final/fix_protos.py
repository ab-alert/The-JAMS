# THE ESCAPE - the "structures at the foot of the stairs" are the MODEL COPIES (prototypes) that the GPU instancers use:
# buildings, storeys, cars, people, aircraft. This renderer also draws those copies themselves at the world origin -
# which is exactly where the stairs begin. This moves only the copies' container far away; the real instances in the
# city do not move (an instancer ignores transforms between itself and its prototypes).
#   exec(open(r"<scene folder>/fix_protos.py").read())          protos_back() undoes it
import os
import omni.usd
from pxr import Usd, UsdGeom, Sdf, Gf

stage = omni.usd.get_context().get_stage()
root = stage.GetRootLayer()
F = os.path.dirname(root.realPath).replace("\\", "/") + "/"
LP = F + "ProtoFix_layer.usda"
layer = Sdf.Layer.FindOrOpen(LP) or Sdf.Layer.CreateNew(LP)
layer.Clear()
subs = [s_ for s_ in root.subLayerPaths if not s_.endswith("ProtoFix_layer.usda")]
subs.insert(0, "./ProtoFix_layer.usda")
root.subLayerPaths[:] = subs
def protos_back(): stage.MuteLayer(layer.identifier); print("Prototype copies back at the origin")

stage.SetEditTarget(Usd.EditTarget(layer))
moved = []
for prim in stage.Traverse():
    if not prim.IsA(UsdGeom.PointInstancer): continue
    ip = prim.GetPath()
    holders = set()
    for t in UsdGeom.PointInstancer(prim).GetPrototypesRel().GetTargets():
        par = t.GetParentPath()
        if par != ip and par.HasPrefix(ip): holders.add(par)          # the "Protos" container under the instancer
    for h in holders:
        hp = stage.GetPrimAtPath(h)
        if hp.GetTypeName() != "Xform": hp.SetTypeName("Xform")       # Scope -> Xform so it can be moved (this layer only)
        x = UsdGeom.Xformable(hp)
        x.ClearXformOpOrder()
        x.AddTranslateOp(UsdGeom.XformOp.PrecisionDouble).Set(Gf.Vec3d(0, -200000.0, 0))
        moved.append(str(h))
layer.Save()
stage.SetEditTarget(Usd.EditTarget(root))
print("Prototype copies moved away from the stairs: %d containers" % len(moved))
for m in moved: print("  " + m)
print("If the city buildings / cars / people disappeared too, run protos_back() and tell Claude.")
