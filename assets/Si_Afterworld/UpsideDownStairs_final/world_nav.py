# THE ESCAPE - find the worlds and switch the portals on.
#   exec(open(r"<scene folder>/world_nav.py").read())
# then, in the Script Editor:
#   go("RealSeattle")     fly the viewport to the real Seattle (switch the viewport to Perspective first)
#   go("BrokenSeattle")   ... to the broken Seattle
#   go("Upside")          back to the stairs / portals
#   portals()             what each portal does + is everything in place for Play
import os, math
import omni.usd, omni.kit.app
from pxr import Usd, UsdGeom, Gf, Sdf
try:
    from omni.kit.viewport.utility import get_active_viewport
except Exception:
    get_active_viewport = None

stage = omni.usd.get_context().get_stage()
F = os.path.dirname(stage.GetRootLayer().realPath).replace("\\", "/") + "/"
T = Usd.TimeCode.Default()

def _bbox(path):
    r = UsdGeom.BBoxCache(T, ["default", "render"]).ComputeWorldBound(stage.GetPrimAtPath(path)).ComputeAlignedRange()
    return None if r.IsEmpty() else r

def _view_cam():
    if get_active_viewport is None: return None
    vp = get_active_viewport()
    return stage.GetPrimAtPath(vp.camera_path) if vp else None

def _look(cam, eye, target):
    m = Gf.Matrix4d().SetLookAt(Gf.Vec3d(*eye), Gf.Vec3d(*target), Gf.Vec3d(0, 1, 0)).GetInverse()
    x = UsdGeom.Xformable(cam)
    with Usd.EditContext(stage, stage.GetSessionLayer()):        # not saved into the file
        x.ClearXformOpOrder(); x.AddTransformOp(UsdGeom.XformOp.PrecisionDouble).Set(m)

def _show(name):
    """make the chosen world visible (the portal system hides worlds you are not in)"""
    ws = stage.GetPrimAtPath("/World/Worlds")
    if not ws: return
    with Usd.EditContext(stage, stage.GetSessionLayer()):
        for c in ws.GetChildren():
            img = UsdGeom.Imageable(c)
            img.MakeVisible() if (name is None or c.GetName() == name) else img.MakeInvisible()

def go(name, zoom=0.35):
    cam = _view_cam()
    if cam is None or "OmniverseKit_Persp" not in str(cam.GetPath()):
        print("go: switch the viewport camera to 'Perspective' first (top-left of the viewport), then run again"); return
    if name == "Upside":
        _show(None)
        p = stage.GetPrimAtPath("/World/Portals/Portal_1_UpsideDown_to_RealWorld") or stage.GetPrimAtPath("/World/TDScreen")
        c = UsdGeom.Xformable(p).ComputeLocalToWorldTransform(T).ExtractTranslation()
        _look(cam, (c[0] - 60, c[1] + 15, c[2] + 60), c); print("go: at the portals in the Upside"); return
    _show(name)
    r = _bbox("/World/Worlds/%s/Content" % name)
    if r is None:
        print("go: %s is empty - run import_seattle.py first" % name); return
    c, s = r.GetMidpoint(), r.GetSize()
    d = max(s[0], s[2]) * 0.9 * zoom + 40
    _look(cam, (c[0] + d * 0.6, c[1] + max(s[1], 50) * 0.8 + d * 0.35, c[2] + d * 0.6), c)
    print("go: %s  centre %s  size %.0f x %.0f x %.0f m" % (name, tuple(round(v) for v in c), s[0], s[1], s[2]))

def fog(on=True):
    """fog on / off for looking around (upside_sun.py keeps setting its density, this only switches it)"""
    import carb.settings
    carb.settings.get_settings().set_bool("/rtx/fog/enabled", bool(on)); print("fog", "on" if on else "off")

def portals():
    ok = True
    for p in (stage.GetPrimAtPath("/World/Portals").GetChildren() if stage.GetPrimAtPath("/World/Portals") else []):
        dest = p.GetAttribute("portal:destWorld"); arr = p.GetAttribute("portal:arrivePortal"); scr = p.GetAttribute("omni:scripting:scripts")
        files = [a.path for a in (scr.Get() or [])] if scr else []
        exists = all(os.path.exists(f) for f in files) if files else False
        print("  %-40s -> %-14s arrive at %-40s script %s" % (p.GetName(), (dest.Get() if dest else "") or "Upside",
              (arr.Get() if arr else "") or "-", "OK" if exists else "MISSING " + str(files)))
        ok = ok and exists
    try:
        on = omni.kit.app.get_app().get_extension_manager().is_extension_enabled("omni.kit.scripting")
    except Exception:
        on = None
    if not on:
        try:
            omni.kit.app.get_app().get_extension_manager().set_extension_enabled_immediate("omni.kit.scripting", True); on = True
        except Exception: pass
    print("  Python Scripting extension:", "on" if on else "OFF (Window > Extensions > omni.kit.scripting)")
    print("Portals ready - press Play, then fly through Portal_1 (right mouse + W)." if ok and on else
          "Portals: fix the items above (run setup_worlds.py again if a script is MISSING).")

portals()
print("world_nav: go('RealSeattle')  go('RealSeattle', 0.15) = closer   go('BrokenSeattle')  go('Upside')  fog(False)  portals()")
