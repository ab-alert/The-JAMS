# THE ESCAPE - building windows / lit panels are over-exposed. Dims every self-lit material (windows, lit offices,
# neon, sprites) and the small city lights. Stairs, portal, TDScreen, PortalLight and SunsetSun are NOT touched.
# Non-destructive (Dim_layer.usda). Run again with another EMIS value to re-tune; dim_off() undoes it.
#   exec(open(r"<scene folder>/dim_lights.py").read())
import os
import omni.usd
from pxr import Usd, UsdShade, UsdLux, Sdf, Gf

EMIS = 0.25        # self-lit windows: 0.25 = a quarter as bright  (0.1 = darker, 0.5 = brighter)
LIGHTS = 0.5       # small lamps (sphere / rect / disk lights) in the city
SKIP = ("AntiGravityStairs", "Portal", "TDScreen", "PortalLight", "SunsetSun", "UpsideCam")

stage = omni.usd.get_context().get_stage()
root = stage.GetRootLayer()
F = os.path.dirname(root.realPath).replace("\\", "/") + "/"
LP = F + "Dim_layer.usda"
layer = Sdf.Layer.FindOrOpen(LP) or Sdf.Layer.CreateNew(LP)
layer.Clear()
subs = [s_ for s_ in root.subLayerPaths if not s_.endswith("Dim_layer.usda")]
subs.insert(0, "./Dim_layer.usda")
root.subLayerPaths[:] = subs
def dim_off(): stage.MuteLayer(layer.identifier); print("Dim: off")
def dim_on(): stage.UnmuteLayer(layer.identifier); print("Dim: on")

stage.SetEditTarget(Usd.EditTarget(layer))
ns = nl = 0
for prim in stage.Traverse():
    ps = str(prim.GetPath())
    if any(k in ps for k in SKIP): continue
    if prim.IsA(UsdShade.Shader):
        for name in ("inputs:emissiveColor", "inputs:emissive_color"):
            a = prim.GetAttribute(name)
            if not a or not a.HasAuthoredValue() or a.GetNumTimeSamples(): continue
            v = a.Get()
            if name == "inputs:emissiveColor" and v is not None and max(v) > 0:
                a.Set(Gf.Vec3f(v[0] * EMIS, v[1] * EMIS, v[2] * EMIS)); ns += 1
        a = prim.GetAttribute("inputs:emissive_intensity")
        if a and a.HasAuthoredValue() and not a.GetNumTimeSamples() and (a.Get() or 0) > 0:
            a.Set(a.Get() * EMIS); ns += 1
    elif prim.HasAPI(UsdLux.LightAPI) or "Light" in prim.GetTypeName():
        if prim.GetTypeName() in ("DistantLight", "DomeLight"): continue
        a = prim.GetAttribute("inputs:intensity") or prim.GetAttribute("intensity")
        if a and a.HasAuthoredValue() and not a.GetNumTimeSamples():
            a.Set(a.Get() * LIGHTS); nl += 1
layer.Save()
stage.SetEditTarget(Usd.EditTarget(root))
print("Dim: %d self-lit materials x%.2f, %d lamps x%.2f. dim_off() to undo; change EMIS/LIGHTS and run again." % (ns, EMIS, nl, LIGHTS))
