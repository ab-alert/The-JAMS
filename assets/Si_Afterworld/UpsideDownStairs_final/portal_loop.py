# THE ESCAPE - three worlds in a row, joined by three real portals you can find in the Stage:
#   /World/Portals/Portal_1_UpsideDown_to_RealWorld   (in the Upside Down, where the TD portal stands)
#   /World/Portals/Portal_2_RealWorld_to_Nature        (in the real-world city, down the street from the golden ring)
#   /World/Portals/Portal_3_Nature_to_UpsideDown       (in the nature world, ahead of its golden ring)
# Go through 1 -> you step out of the city's golden ring; through 2 -> out of the nature world's golden ring;
# through 3 -> back out of portal 1 in the Upside Down. All portals show the live TouchDesigner image.
#
# Run in USD Composer > Developer > Script Editor:
#   exec(open("D:/DSC553/UpsideDownStairs_final/portal_loop.py").read())
# Then fly through by hand (right mouse + W), or press Alt+G to walk through the next portal automatically.
# loop_reset() = back to the start in front of portal 1.   The portals are normal prims: select, move (W), rotate (E), scale (R).
import math, time
import numpy as np
import omni.usd, omni.kit.app, omni.kit.commands, carb.input, omni.appwindow
from pxr import Usd, UsdGeom, UsdShade, Gf, Sdf

F = "D:/DSC553/UpsideDownStairs_final/"
stage = omni.usd.get_context().get_stage()
P1 = "/World/Portals/Portal_1_UpsideDown_to_RealWorld"
P2 = "/World/Portals/Portal_2_RealWorld_to_Nature"
P3 = "/World/Portals/Portal_3_Nature_to_UpsideDown"
REAL, NATURE = "Seattle", "Jurassic"                      # the world files already loaded under /World/Worlds

# ---- 0) switch off every older portal system ----
for _n in ("_portal_hub_sub", "_doors_sub", "_loop_sub", "_loop_walk_sub"):
    try: globals()[_n].unsubscribe()
    except Exception: pass
try: _go["sub"].unsubscribe()
except Exception: pass
try: _go_inp.unsubscribe_to_keyboard_events(_go_kb, _go_key)
except Exception: pass
try: _loop_inp.unsubscribe_to_keyboard_events(_loop_kb, _loop_key)
except Exception: pass

# ---- 1) TDScreen (the live TD picture) must sit directly under /World ----
if not stage.GetPrimAtPath("/World/TDScreen"):
    for p in stage.Traverse():
        if p.GetName() == "TDScreen":
            omni.kit.commands.execute("MovePrim", path_from=str(p.GetPath()), path_to="/World/TDScreen"); break

# ---- 2) load the worlds (portal_hub sets up /World/Worlds/...), then drop its old portals ----
exec(open(F + "portal_hub.py").read(), globals())
try: _portal_hub_sub.unsubscribe()
except Exception: pass
for p in ("To_Seattle", "Back_from_Jurassic", "Back_from_Seattle", "Jurassic_to_Seattle", "To_Aquarium", "Back_from_Aquarium"):
    if stage.GetPrimAtPath("/World/Portals/" + p): stage.RemovePrim("/World/Portals/" + p)
show_only(None)

# ---- helpers ----
def _frame(x, y, z, t):
    return Gf.Matrix4d(x[0], x[1], x[2], 0, y[0], y[1], y[2], 0, z[0], z[1], z[2], 0, t[0], t[1], t[2], 1)
def _ortho(M):
    """rotation + position of a matrix, scale removed"""
    z = Gf.Vec3d(M[2][0], M[2][1], M[2][2]).GetNormalized()
    x = Gf.Vec3d(M[0][0], M[0][1], M[0][2]).GetNormalized()
    y = Gf.Cross(z, x).GetNormalized(); x = Gf.Cross(y, z).GetNormalized()
    return _frame(x, y, z, M.ExtractTranslation())
def _ring(path, into):
    """frame of a golden ring: centre, facing so that its -Z points `into` the world; plus its radius"""
    pr = stage.GetPrimAtPath(path)
    pts = UsdGeom.Mesh(pr).GetPointsAttr().Get()
    M = world_xf(pr)
    P = np.unique(np.round(np.array([list(M.Transform(Gf.Vec3d(q))) for q in pts]), 4), axis=0)
    c = (P.min(0) + P.max(0)) / 2
    w, v = np.linalg.eigh(np.cov((P - c).T)); n = v[:, 0] / np.linalg.norm(v[:, 0])
    d = P - c; r = float(np.max(np.linalg.norm(d - np.outer(d @ n, n), axis=1)))
    z = Gf.Vec3d(*map(float, n))
    if Gf.Dot(z, into) > 0: z = -z                        # walking along -Z goes into the world
    x = Gf.Cross(Gf.Vec3d(0, 1, 0), z).GetNormalized(); y = Gf.Cross(z, x).GetNormalized()
    return _frame(x, y, z, Gf.Vec3d(*map(float, c))), r
def _world_dir(name, v):
    """a direction written in a world file's own axes -> stage axes"""
    M = world_xf(stage.GetPrimAtPath("/World/Worlds/" + name))
    return M.TransformDir(Gf.Vec3d(*v)).GetNormalized()

tds = stage.GetPrimAtPath("/World/TDScreen")
mat = UsdShade.Material(stage.GetPrimAtPath("/World/Looks/TDScreenMat"))
def _make_portal(path, M):
    """a real mesh (same shape + live TD material as TDScreen), placed with world matrix M"""
    if stage.GetPrimAtPath(path): stage.RemovePrim(path)
    m = UsdGeom.Mesh.Define(stage, path)
    for a in tds.GetAttributes():
        nm = a.GetName()
        if nm.startswith("xformOp") or nm in ("visibility", "purpose") or a.Get() is None: continue
        b = m.GetPrim().CreateAttribute(nm, a.GetTypeName())
        b.Set(a.Get())
        for k in ("interpolation",):
            if a.HasMetadata(k): b.SetMetadata(k, a.GetMetadata(k))
    set_world_xf(m.GetPrim(), M)
    if mat: UsdShade.MaterialBindingAPI.Apply(m.GetPrim()).Bind(mat)
    return m.GetPrim()

# ---- 3) the three portals ----
UsdGeom.Xform.Define(stage, "/World/Portals")
M_td = world_xf(tds)
_make_portal(P1, M_td)                                    # portal 1 = exactly where the TD portal stands
with Usd.EditContext(stage, stage.GetSessionLayer()):
    UsdGeom.Imageable(tds).MakeInvisible()                # TDScreen keeps feeding the picture, portal 1 shows it

F_real, r_real = _ring("/World/Worlds/%s/content/Seattle/PortalSkin" % REAL, _world_dir(REAL, (-1, 0, 0)))      # city centre lies along -X
F_nat, r_nat = _ring("/World/Worlds/%s/content/JurassicDeep/PortalSkinBehind" % NATURE, _world_dir(NATURE, (1, 0, 0)))  # ruins lie along +X
def _ahead(F, r, dist):
    k = r / HALF_H
    z = Gf.Vec3d(F[2][0], F[2][1], F[2][2])
    S = Gf.Matrix4d().SetScale(Gf.Vec3d(k, k, k))
    G = Gf.Matrix4d(F); G.SetTranslateOnly(F.ExtractTranslation() - z * dist)
    return S * G
_make_portal(P2, _ahead(F_real, r_real, 6.8 * r_real))   # down the street, in sight when you step out of the ring
_make_portal(P3, _ahead(F_nat, r_nat, 3.5 * r_nat))       # among the ruins, ahead of the ring

# where each portal leads: (world shown afterwards, frame you step out of)
def _dest(path):
    if path == P1: return REAL, F_real
    if path == P2: return NATURE, F_nat
    return None, _ortho(world_xf(stage.GetPrimAtPath(P1)) * _O["m"].GetInverse())
WORLD_OF = {P1: None, P2: REAL, P3: NATURE}

# ---- 4) moving between worlds: the whole /World is re-placed so the destination ring sits where the portal was ----
_O = {"m": Gf.Matrix4d(1), "cur": None}
def _set_O(m):
    _O["m"] = Gf.Matrix4d(m)
    with Usd.EditContext(stage, stage.GetSessionLayer()):
        UsdGeom.Xformable(stage.GetPrimAtPath("/World")).MakeMatrixXform().Set(_O["m"])
def _cross(path):
    dest, Fd = _dest(path)
    Fp = _ortho(world_xf(stage.GetPrimAtPath(path)) * _O["m"].GetInverse())
    _set_O(Fd.GetInverse() * Fp * _O["m"])
    show_only(dest); _O["cur"] = dest
    _L["side"] = {}; _L["prev"] = {}; _L["cool"] = 8
    print("Portal: through", path.split("/")[-1], "->", dest and {REAL: "Real World", NATURE: "Nature"}[dest] or "Upside Down")

RING_FRAC = 0.85     # size of the round TD portal inside its 16:9 picture (1.0 = touches top and bottom)
_L = {"side": {}, "prev": {}, "cool": 0}
def _loop_tick(e):
    if _L["cool"] > 0:
        _L["cool"] -= 1; return
    cam = cam_prim()
    if not cam: return
    pos = world_xf(cam).ExtractTranslation()
    for path in (P1, P2, P3):
        pr = stage.GetPrimAtPath(path)
        if not pr or not pr.IsActive(): continue
        loc = world_xf(pr).GetInverse().Transform(pos)
        prev = _L["prev"].get(path); _L["prev"][path] = loc
        if prev is None or not (prev[2] > 0 and loc[2] <= 0): continue          # only front -> back counts
        t = prev[2] / (prev[2] - loc[2]); hit = prev + (loc - prev) * t          # where the camera met the plane
        if math.hypot(hit[0], hit[1]) <= HALF_H * RING_FRAC:              # only inside the visible portal circle
            _cross(path); return
_loop_sub = omni.kit.app.get_app().get_update_event_stream().create_subscription_to_pop(_loop_tick, name="portal_loop")

# ---- 5) Alt+G: walk up to the next portal and straight through it ----
exec(open(F + "autopilot_camera.py").read(), globals())
NEXT = {None: P1, REAL: P2, NATURE: P3}
def walk_through(path=None):
    path = path or NEXT[_O["cur"]]
    M = world_xf(stage.GetPrimAtPath(path))
    L = max(HALF_W, HALF_H)
    cam = world_xf(cam_prim()); start = cam.ExtractTranslation()
    front = M.Transform(Gf.Vec3d(0, 0, 1.3 * L)); end = M.Transform(Gf.Vec3d(0, 0, -2.6 * L))
    d = end - front; a1 = math.atan2(d[0], d[2])
    f0 = -Gf.Vec3d(cam[2][0], cam[2][1], cam[2][2]); a0 = math.atan2(f0[0], f0[2])
    da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
    size = (M.Transform(Gf.Vec3d(0, L, 0)) - M.Transform(Gf.Vec3d(0, 0, 0))).GetLength()
    T1 = min(max((front - start).GetLength() / (size * 1.5), 1.5), 6.0); T2 = 2.6
    t0 = time.time()
    def tick(e):
        t = time.time() - t0
        if t <= T1:
            u = t / T1
            set_cam(start + (front - start) * (u * u * (2 - u)), a0 + da * min(1.0, (u * 1.4) ** 2 * (3 - 2 * min(1.0, u * 1.4))))
        elif t <= T1 + T2:
            set_cam(front + (end - front) * ((t - T1) / T2), a1)
        else:
            set_cam(end, a1)
            try: _loop_walk_sub.unsubscribe()
            except Exception: pass
    global _loop_walk_sub
    try: _loop_walk_sub.unsubscribe()
    except Exception: pass
    _loop_walk_sub = omni.kit.app.get_app().get_update_event_stream().create_subscription_to_pop(tick, name="portal_loop_walk")
    print("Portal: walking through", path.split("/")[-1])

_loop_inp = carb.input.acquire_input_interface()
_loop_kb = omni.appwindow.get_default_app_window().get_keyboard()
def _loop_on_key(e, *a):
    if e.type == carb.input.KeyboardEventType.KEY_PRESS and e.input == carb.input.KeyboardInput.G \
            and (e.modifiers & carb.input.KEYBOARD_MODIFIER_FLAG_ALT):
        walk_through()
    return True
_loop_key = _loop_inp.subscribe_to_keyboard_events(_loop_kb, _loop_on_key)

# ---- 6) clicking a portal in the Stage shows the world it stands in (so F frames it) ----
def _on_sel(e):
    if e.type != int(omni.usd.StageEventType.SELECTION_CHANGED): return
    for s in omni.usd.get_context().get_selection().get_selected_prim_paths():
        for p in (P1, P2, P3):
            if s == p or s.startswith(p + "/"):
                with Usd.EditContext(stage, stage.GetSessionLayer()):
                    for n in HUB:
                        img = UsdGeom.Imageable(stage.GetPrimAtPath("/World/Worlds/" + n))
                        img.MakeVisible() if n == WORLD_OF[p] or n == _O["cur"] else img.MakeInvisible()
                return
_doors_sub = omni.usd.get_context().get_stage_event_stream().create_subscription_to_pop(_on_sel, name="portal_loop_sel")

def loop_reset():
    """back to the start: Upside Down, in front of portal 1"""
    _set_O(Gf.Matrix4d(1)); show_only(None); _O["cur"] = None; _L["prev"] = {}
    M = world_xf(stage.GetPrimAtPath(P1)); L = max(HALF_W, HALF_H)
    p = M.Transform(Gf.Vec3d(0, 0, 5 * L)); d = M.Transform(Gf.Vec3d(0, 0, 0)) - p
    set_cam(p, math.atan2(d[0], d[2]))
loop_reset()
print("Portals ready: 1 Upside Down -> Real World, 2 Real World -> Nature, 3 Nature -> Upside Down.  Alt+G = walk through the next one,  loop_reset() = start again")
