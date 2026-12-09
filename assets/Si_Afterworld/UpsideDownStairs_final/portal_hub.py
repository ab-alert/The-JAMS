# THE ESCAPE - multi-world portal hub for USD Composer
# A row of portals stands in the Upside Down world; each one leads to a different USD world file.
# Each destination world gets a return portal. Fly through with the viewport camera (right mouse + W).
#
# Run in Developer > Script Editor AFTER composer_frame_receiver.py (it makes /World/TDScreen, the portal template):
#   exec(open("D:/DSC553/UpsideDownStairs_final/portal_hub.py").read())
# Shortcuts:  hub_goto("Seattle")   jump straight to a world      hub_home()   back to the first portal
#
# Add / remove worlds by editing WORLDS. Any USD file works (made in Composer, Unreal, Blender, Cesium...).
import os
import omni.usd, omni.kit.app
from pxr import Usd, UsdGeom, Gf, Sdf
try:
    from omni.kit.viewport.utility import get_active_viewport
except Exception:
    get_active_viewport = None

BASE = "D:/DSC553"
WORLDS = [
    # name        USD file                                              spawn (x, y, z) in metres inside that world, or None = automatic
    ("Jurassic",  BASE + "/UpsideDownStairs_final/World_Jurassic.usda", (-6, 26, 0)),   # inside its golden ring
    ("Seattle",   BASE + "/FoldingCity/demo/World_Seattle.usda",        (420, 26, 0)),  # inside its street portal ring
#   ("Aquarium",  BASE + "/aquarium_package/1105.usda",                 None),   # removed from the project
]
TEMPLATE = "/World/TDScreen"     # the live TouchDesigner portal; extra portals copy it
GAP = 5000.0                     # metres between worlds, so they never overlap
EYE = 2.0                        # automatic spawn height above the lowest point of a world

stage = omni.usd.get_context().get_stage()
tpl = stage.GetPrimAtPath(TEMPLATE)
if not tpl:
    raise RuntimeError("run composer_frame_receiver.py first (no %s)" % TEMPLATE)

# clear any world offset left by a previous run before measuring anything
with Usd.EditContext(stage, stage.GetSessionLayer()):
    UsdGeom.Xformable(stage.GetPrimAtPath("/World")).MakeMatrixXform().Set(Gf.Matrix4d(1))
    _ws = stage.GetPrimAtPath("/World/Worlds")
    if _ws:
        for _c in _ws.GetChildren(): UsdGeom.Imageable(_c).MakeVisible()   # so they can be measured

# switch off the single-world version if it ran before
try:
    _portal_jump_sub.unsubscribe()
except Exception:
    pass
for old in ("/World/OtherWorld", "/World/TDScreenExit"):
    if stage.GetPrimAtPath(old): stage.GetPrimAtPath(old).SetActive(False)

stage_mpu = UsdGeom.GetStageMetersPerUnit(stage) or 1.0
stage_up = UsdGeom.GetStageUpAxis(stage)
T = Usd.TimeCode.Default()
def world_xf(prim): return UsdGeom.Xformable(prim).ComputeLocalToWorldTransform(T)
def set_world_xf(prim, M):
    parent = world_xf(prim.GetParent()) if prim.GetParent() and prim.GetParent().GetPath() != Sdf.Path("/") else Gf.Matrix4d(1)
    UsdGeom.Xformable(prim).MakeMatrixXform().Set(M * parent.GetInverse())

pts = UsdGeom.Mesh(tpl).GetPointsAttr().Get()
HALF_W = max(abs(p[0]) for p in pts); HALF_H = max(abs(p[1]) for p in pts)
M0 = world_xf(tpl)
P0 = M0.ExtractTranslation()
right = Gf.Vec3d(M0[0][0], M0[0][1], M0[0][2])            # portal's local X axis (includes its scale)
step = right * (2 * HALF_W * 1.3)                          # side-by-side spacing

UsdGeom.Xform.Define(stage, "/World/Worlds"); UsdGeom.Xform.Define(stage, "/World/Portals")
bbox = UsdGeom.BBoxCache(T, [UsdGeom.Tokens.default_, UsdGeom.Tokens.render], useExtentsHint=True)
HUB = {}       # name -> dict(entry, exit, delta, spawn)
pairs = []     # (portal prim path, camera shift when crossing it)

def portal_copy(path, M):
    p = stage.GetPrimAtPath(path) or stage.DefinePrim(path, "Xform")
    p.SetActive(True)
    p.GetReferences().ClearReferences(); p.GetReferences().AddInternalReference(TEMPLATE)
    set_world_xf(p, M); return p

for i, (name, path, spawn) in enumerate(WORLDS):
    if not os.path.exists(path):
        print("Hub: missing file, skipped ->", path); continue
    # outer Xform = placement / units, inner prim = the referenced file (keeps the file's own transforms intact)
    w = stage.GetPrimAtPath("/World/Worlds/" + name) or stage.DefinePrim("/World/Worlds/" + name, "Xform")
    content = stage.GetPrimAtPath(w.GetPath().AppendChild("content")) or stage.DefinePrim(w.GetPath().AppendChild("content"), "Xform")
    content.GetReferences().ClearReferences(); content.GetReferences().AddReference(path)
    # units and up axis of that file (read from the file header only - fast)
    try:
        lay = Sdf.Layer.FindOrOpen(path); root = lay.pseudoRoot
        mpu = root.GetInfo("metersPerUnit") if root.HasInfo("metersPerUnit") else 0.01
        up = root.GetInfo("upAxis") if root.HasInfo("upAxis") else "Y"
    except Exception:
        mpu, up = 1.0, stage_up
    s = mpu / stage_mpu
    Mw = Gf.Matrix4d().SetScale(s)
    if up != stage_up: Mw = Mw * Gf.Matrix4d().SetRotate(Gf.Rotation(Gf.Vec3d(1, 0, 0), -90.0 if up == "Z" else 90.0))
    Mw = Mw * Gf.Matrix4d().SetTranslate(Gf.Vec3d(GAP * (i + 1), 0, 0))
    UsdGeom.Xformable(w).MakeMatrixXform().Set(Mw)          # safe to re-run
    # where you arrive
    r = bbox.ComputeWorldBound(w).ComputeAlignedRange()
    h = 100.0 if r.IsEmpty() else r.GetSize()[1]
    if spawn is None:
        if r.IsEmpty():
            target = Gf.Vec3d(GAP * (i + 1), EYE, 0)
        else:
            c = r.GetMidpoint(); lo = r.GetMin()
            target = Gf.Vec3d(c[0], lo[1] + max(min(EYE, 0.4 * h), 0.3 * h), c[2])
    else:
        target = Gf.Vec3d(GAP * (i + 1), 0, 0) + Gf.Vec3d(*spawn)
    # return portal: shrink it in small worlds (e.g. a room) so it fits
    portal_h = 2 * HALF_H * Gf.Vec3d(M0[1][0], M0[1][1], M0[1][2]).GetLength()
    fit = min(1.0, 0.6 * h / portal_h) if portal_h > 0 else 1.0
    # entry portal (the first world uses the TD portal itself), and a return portal at the spawn
    if i == 0:
        entry_path, entry_pos = TEMPLATE, P0
    else:
        Me = Gf.Matrix4d(M0); entry_pos = P0 + step * i; Me.SetTranslateOnly(entry_pos)
        entry_path = "/World/Portals/To_" + name; portal_copy(entry_path, Me)
    Mx = Gf.Matrix4d().SetScale(fit) * M0; Mx.SetTranslateOnly(target)
    exit_path = "/World/Portals/Back_from_" + name; portal_copy(exit_path, Mx)
    delta = target - entry_pos
    pairs += [(entry_path, delta, name), (exit_path, -delta, None)]
    HUB[name] = {"entry": entry_path, "exit": exit_path, "delta": delta, "spawn": target, "entry_pos": entry_pos}
    print("Hub: %-9s  portal %-26s -> arrive at (%.0f, %.0f, %.0f)  units x%g%s" % (
        name, entry_path, target[0], target[1], target[2], s, ("  (Z-up rotated)" if up != stage_up else "") + ("  return portal x%.2f" % fit if fit < 1 else "")))

def cam_prim():
    path = "/OmniverseKit_Persp"
    try:
        if get_active_viewport: path = str(get_active_viewport().camera_path)
    except Exception:
        pass
    return stage.GetPrimAtPath(path)

def _strong_set(attr, value):
    # the viewport camera lives in the session layer - write where its strongest opinion is, or nothing changes
    stack = attr.GetPropertyStack(Usd.TimeCode.Default())
    layer = stack[0].layer if stack else stage.GetEditTarget().GetLayer()
    with Usd.EditContext(stage, layer):
        attr.Set(value)

def move_cam(cam, delta):
    t = cam.GetAttribute("xformOp:translate")
    if t and t.Get() is not None:
        _strong_set(t, t.Get() + Gf.Vec3d(delta)); return True
    m = cam.GetAttribute("xformOp:transform")
    if m and m.Get() is not None:
        M = Gf.Matrix4d(m.Get()); M.SetTranslateOnly(M.ExtractTranslation() + Gf.Vec3d(delta)); _strong_set(m, M); return True
    print("Hub: cannot move camera", cam.GetPath()); return False

# The viewport's fly-camera keeps overwriting its own position while you navigate, so instead of moving
# the camera we move the WORLD: /World gets an offset in the session layer (never saved into your file).
OFF = {"v": Gf.Vec3d(0, 0, 0)}
def _set_offset(v):
    OFF["v"] = Gf.Vec3d(v)
    with Usd.EditContext(stage, stage.GetSessionLayer()):
        UsdGeom.Xformable(stage.GetPrimAtPath("/World")).MakeMatrixXform().Set(Gf.Matrix4d().SetTranslate(OFF["v"]))
    _st["side"] = {}; _st["cool"] = 10

def _cam_pos():
    cam = cam_prim()
    return world_xf(cam).ExtractTranslation() if cam else Gf.Vec3d(0, 0, 0)

def show_only(name):
    """Draw only the world you are in (None = home). Hidden worlds cost no render time."""
    with Usd.EditContext(stage, stage.GetSessionLayer()):
        for n in HUB:
            img = UsdGeom.Imageable(stage.GetPrimAtPath("/World/Worlds/" + n))
            img.MakeVisible() if n == name else img.MakeInvisible()

def hub_goto(name):
    """Put yourself at the arrival point of a world (no flying needed)."""
    show_only(name); _set_offset(_cam_pos() - HUB[name]["spawn"]); print("Hub: now in", name)
def hub_home():
    """Back in front of the first portal."""
    fwd = Gf.Vec3d(M0[2][0], M0[2][1], M0[2][2]).GetNormalized()
    show_only(None); _set_offset(_cam_pos() - (P0 + fwd * (4 * HALF_W))); print("Hub: back at the portals")
def hub_reset():
    """Remove the offset completely (scene back exactly as saved)."""
    _set_offset(Gf.Vec3d(0, 0, 0)); print("Hub: reset")

_st = {"side": {}, "cool": 0}
def _tick(e):
    if _st["cool"] > 0:
        _st["cool"] -= 1; return
    cam = cam_prim()
    if not cam: return
    pos = world_xf(cam).ExtractTranslation()
    for path, delta, dest in pairs:
        pr = stage.GetPrimAtPath(path)
        if not pr or not pr.IsActive(): continue
        local = world_xf(pr).GetInverse().Transform(pos)
        side = 1 if local[2] > 0 else -1
        prev = _st["side"].get(path, side); _st["side"][path] = side
        if side != prev and abs(local[0]) <= HALF_W and abs(local[1]) <= HALF_H:
            _set_offset(OFF["v"] - delta); show_only(dest)
            print("Hub: through", path, "->", dest or "Upside Down"); _st["cool"] = 20
            return

try:
    _portal_hub_sub.unsubscribe()
except Exception:
    pass
_set_offset(Gf.Vec3d(0, 0, 0)); show_only(None)
_portal_hub_sub = omni.kit.app.get_app().get_update_event_stream().create_subscription_to_pop(_tick, name="portal_hub")
print("Hub ready: %d worlds. Fly through a portal, or type hub_goto('%s')" % (len(HUB), next(iter(HUB), "")))
