# Make the three portals work on their own: builds them (portal_loop.py), stores what each portal does on the
# portal prim, and attaches portal_behavior.py as a Python Scripting component. Afterwards: Ctrl+S, then just press Play.
#   exec(open("D:/DSC553/UpsideDownStairs_final/portal_make_functional.py").read())
import omni.kit.app, omni.kit.commands, omni.usd
from pxr import Usd, UsdGeom, Gf, Sdf

F = "D:/DSC553/UpsideDownStairs_final/"
exec(open(F + "portal_loop.py").read(), globals())          # builds Portal_1/2/3, rings as frames

# the script-editor version stops - from now on the portals run themselves while playing
for _n in ("_loop_sub", "_loop_walk_sub"):
    try: globals()[_n].unsubscribe()
    except Exception: pass
_set_O(Gf.Matrix4d(1)); show_only(None)

stage = omni.usd.get_context().get_stage()
# keep the look in the saved file (not only in this session): TD screen hidden behind portal 1, ring skins hidden
for p in [str(tds.GetPath())] + [RING_PRIMS[w][1] for w in RING_PRIMS]:
    pr = stage.GetPrimAtPath(p)
    if pr: UsdGeom.Imageable(pr).MakeInvisible()

# what each portal does, stored on the prim (visible in the Property panel)
def _attrs(path, dest, frame=None, portal=None, start=False):
    pr = stage.GetPrimAtPath(path)
    pr.CreateAttribute("portal:destWorld", Sdf.ValueTypeNames.String).Set(dest or "")
    if frame is not None: pr.CreateAttribute("portal:arriveFrame", Sdf.ValueTypeNames.Matrix4d).Set(Gf.Matrix4d(frame))
    pr.CreateAttribute("portal:arrivePortal", Sdf.ValueTypeNames.String).Set(portal or "")
    pr.CreateAttribute("portal:circle", Sdf.ValueTypeNames.Float).Set(float(RING_FRAC))
    pr.CreateAttribute("portal:isStart", Sdf.ValueTypeNames.Bool).Set(bool(start))
_attrs(P1, REAL, frame=F_real, start=True)
_attrs(P2, NATURE, frame=F_nat)
_attrs(P3, None, portal=P1)

# attach the behaviour script
try:
    omni.kit.app.get_app().get_extension_manager().set_extension_enabled_immediate("omni.kit.scripting", True)
except Exception as e:
    print("Portal: could not enable omni.kit.scripting ->", e)
for p in (P1, P2, P3):
    pr = stage.GetPrimAtPath(p)
    try:
        omni.kit.commands.execute("ApplyScriptingAPICommand", paths=[Sdf.Path(p)])
    except Exception:
        pass
    if "OmniScriptingAPI" not in pr.GetAppliedSchemas():
        pr.AddAppliedSchema("OmniScriptingAPI")
    pr.CreateAttribute("omni:scripting:scripts", Sdf.ValueTypeNames.AssetArray).Set(
        Sdf.AssetPathArray([Sdf.AssetPath(F + "portal_behavior.py")]))
    print("Portal: behaviour attached to", p)
print("Portals are now functional: press Ctrl+S to save, then press Play and fly through Portal_1 (right mouse + W).")
