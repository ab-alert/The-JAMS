# THE ESCAPE - portals that work without the Behavior-Script extension.
# Watches the viewport camera every frame; when it flies through a portal (front -> back, inside the ring) it is
# teleported to that portal's destination Spawn and only that world is shown.
#   exec(open(r"<scene folder>/portal_live.py").read())
#   portal_off()  stop watching        back()  return to the portals in the Upside
# Works with the viewport on "Perspective" (fly: right mouse + WASD). Play is not needed.
import math
import omni.usd, omni.kit.app
from pxr import Usd, UsdGeom, Gf
try:
    from omni.kit.viewport.utility import get_active_viewport
except Exception:
    get_active_viewport = None

stage = omni.usd.get_context().get_stage()
T = Usd.TimeCode.Default()
P1 = "/World/Portals/Portal_1_UpsideDown_to_RealWorld"

def _cam():
    path = "/OmniverseKit_Persp"
    try:
        if get_active_viewport: path = str(get_active_viewport().camera_path)
    except Exception: pass
    return stage.GetPrimAtPath(path)

def _wx(p): return UsdGeom.Xformable(p).ComputeLocalToWorldTransform(T)

def _portals():
    out = []
    root = stage.GetPrimAtPath("/World/Portals")
    for p in (root.GetChildren() if root else []):
        r = UsdGeom.BBoxCache(T, ["default", "render"]).ComputeUntransformedBound(p).ComputeAlignedRange()
        if r.IsEmpty(): continue
        sz, c = r.GetSize(), r.GetMidpoint()
        n = min(range(3), key=lambda i: sz[i])                         # thinnest axis = the portal's normal
        rad = 0.5 * max(sz[i] for i in range(3) if i != n)
        dest = p.GetAttribute("portal:destWorld"); arr = p.GetAttribute("portal:arrivePortal")
        out.append(dict(prim=p, n=n, c=c, rad=rad, dest=(dest.Get() if dest else "") or "",
                        arrive=(arr.Get() if arr else "") or ""))
    return out

def _show_only(name):
    ws = stage.GetPrimAtPath("/World/Worlds")
    if not ws: return
    with Usd.EditContext(stage, stage.GetSessionLayer()):
        for c in ws.GetChildren():
            img = UsdGeom.Imageable(c)
            img.MakeVisible() if (name is None or c.GetName() == name) else img.MakeInvisible()

def _move_cam(target, look_dir=None):
    cam = _cam()
    if not cam: return
    M = Gf.Matrix4d(_wx(cam))
    if look_dir is not None:
        M = Gf.Matrix4d().SetLookAt(target, target + look_dir, Gf.Vec3d(0, 1, 0)).GetInverse()
    else:
        M.SetTranslateOnly(target)
    parent = _wx(cam.GetParent()) if cam.GetParent() and cam.GetParent().IsA(UsdGeom.Xformable) else Gf.Matrix4d(1)
    local = M * parent.GetInverse()
    with Usd.EditContext(stage, stage.GetSessionLayer()):
        x = UsdGeom.Xformable(cam)
        tr = cam.GetAttribute("xformOp:translate")
        if look_dir is None and tr and tr.IsValid():
            tr.Set(type(tr.Get())(*local.ExtractTranslation()))         # keep the viewport's own ops (navigation keeps working)
        else:
            x.ClearXformOpOrder(); x.AddTransformOp(UsdGeom.XformOp.PrecisionDouble).Set(local)

def _go(pt):
    tgt = stage.GetPrimAtPath(pt["arrive"]) if pt["arrive"] else None
    if tgt is None and not pt["dest"]: tgt = stage.GetPrimAtPath(P1)
    if tgt is None:
        print("Portal: no destination for", pt["prim"].GetName()); return
    Mt = _wx(tgt)
    pos = Mt.ExtractTranslation()
    fwd = -Gf.Vec3d(Mt[2][0], Mt[2][1], Mt[2][2]).GetNormalized()
    if not pt["dest"]: pos = pos + Gf.Vec3d(Mt[2][0], Mt[2][1], Mt[2][2]).GetNormalized() * 30      # back to the Upside: in front of portal 1
    _move_cam(pos + Gf.Vec3d(0, 2, 0), fwd)
    _show_only(pt["dest"] or None)
    print("Portal:", pt["prim"].GetName(), "->", pt["dest"] or "Upside")

# trigger = the camera enters the portal's own box (world space), so it works whatever way the portal faces.
# The visible TD screen counts as Portal_1 too (that is the ring you actually see).
def _boxes():
    bc = UsdGeom.BBoxCache(T, ["default", "render"])
    out = []
    items = list(_portals())
    tds = stage.GetPrimAtPath("/World/TDScreen")
    if tds:
        p1 = [pt for pt in items if str(pt["prim"].GetPath()) == P1]
        if p1: items.append(dict(p1[0], prim=tds, alias=True))
    for pt in items:
        r = bc.ComputeWorldBound(pt["prim"]).ComputeAlignedRange()
        if r.IsEmpty(): continue
        lo, hi = r.GetMin(), r.GetMax()
        pad = [max(1.5, 0.0) for _ in range(3)]
        out.append((pt, Gf.Vec3d(*[lo[i] - pad[i] for i in range(3)]), Gf.Vec3d(*[hi[i] + pad[i] for i in range(3)])))
    return out
_state = {"cool": 0, "boxes": _boxes()}
def _tick(e):
    if _state["cool"] > 0: _state["cool"] -= 1; return
    cam = _cam()
    if not cam: return
    c = _wx(cam).ExtractTranslation()
    for pt, lo, hi in _state["boxes"]:
        if all(lo[i] <= c[i] <= hi[i] for i in range(3)):
            _state["cool"] = 60
            _go(pt); return
def where():
    """how far the camera is from each portal (m) - fly until one reads 0"""
    c = _wx(_cam()).ExtractTranslation()
    for pt, lo, hi in _state["boxes"]:
        d = Gf.Vec3d(*[max(lo[i] - c[i], 0, c[i] - hi[i]) for i in range(3)]).GetLength()
        print("  %-40s %6.1f m away   box %s .. %s" % (pt["prim"].GetName(), d, tuple(round(v) for v in lo), tuple(round(v) for v in hi)))
try: _PORTAL_SUB.unsubscribe()
except Exception: pass
_PORTAL_SUB = omni.kit.app.get_app().get_update_event_stream().create_subscription_to_pop(_tick, name="portal_live")
def portal_off():
    _PORTAL_SUB.unsubscribe(); print("Portal: off")
def back():
    p = stage.GetPrimAtPath(P1); Mt = _wx(p); n = Gf.Vec3d(Mt[2][0], Mt[2][1], Mt[2][2]).GetNormalized()
    _move_cam(Mt.ExtractTranslation() + n * 40 + Gf.Vec3d(0, 2, 0), -n); _show_only(None)
    _state["cool"] = 60; print("Portal: back in the Upside, in front of Portal_1")

for pt, lo, hi in _state["boxes"]:
    print("  %-40s -> %s" % (pt["prim"].GetName(), pt["dest"] or "Upside"))
where()
print("Portal live v2: fly into a portal (Perspective camera).  where()  back()  portal_off()")
