# THE ESCAPE - the imported Seattle worlds brought their own lights, cameras and render settings with them.
# A DomeLight / DistantLight lights the WHOLE stage wherever it sits, so they were changing the Upside's lighting.
# This switches OFF (deactivates) every light, camera and render-settings prim INSIDE the imported worlds:
#   /World/Worlds/RealSeattle/Content/...   and   /World/Worlds/BrokenSeattle/Content/...
# The Seattle files themselves are not touched (deactivation is an override in the main file, undo = clean_undo()).
#   exec(open(r"<scene folder>/clean_imports.py").read())        then Ctrl+S
import omni.usd
from pxr import Usd, UsdGeom, UsdLux, Sdf

ROOTS = ("/World/Worlds/RealSeattle/Content", "/World/Worlds/BrokenSeattle/Content")
KILL_TYPES = ("Camera", "RenderSettings", "RenderProduct", "RenderVar")

stage = omni.usd.get_context().get_stage()
stage.SetEditTarget(Usd.EditTarget(stage.GetRootLayer()))
off = []
for r in ROOTS:
    rp = stage.GetPrimAtPath(r)
    if not rp: continue
    it = iter(Usd.PrimRange(rp))
    for p in it:
        t = p.GetTypeName()
        if p.HasAPI(UsdLux.LightAPI) or "Light" in t or t in KILL_TYPES or p.GetName() in ("Render", "OmniverseKit_Persp", "OmniverseKit_Front", "OmniverseKit_Top", "OmniverseKit_Right"):
            p.SetActive(False); off.append(str(p.GetPath())); it.PruneChildren()
stage.GetRootLayer().Save()
print("Clean: switched off %d lights / cameras / render settings inside the imported Seattle worlds" % len(off))
for o in off: print("   ", o)

def clean_undo():
    for o in off:
        p = stage.GetPrimAtPath(o)
        if p: p.ClearActive()
    print("Clean: undone (%d prims back)" % len(off))

# lights sitting at the top of the stage, for you to check (not touched)
top = [c for c in stage.GetPrimAtPath("/World").GetChildren() if c.HasAPI(UsdLux.LightAPI) or "Light" in c.GetTypeName()]
print("Lights directly under /World (not changed - switch off any you don't recognise):", ", ".join(c.GetName() for c in top))
