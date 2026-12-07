# THE ESCAPE - glass towers and living windows for the upside-down city (world rule: towers hang down from the overhead ground)
#   * ~18% of the tall tower sections become glass curtain-wall skyscrapers: reflective glass panels in a mullion grid,
#     floor bands, some panels broken out (dark rooms behind), LED crown on the hanging tip, red aviation beacons blinking
#   * windows light up behind the facades of the other towers, in different kinds:
#       offices  - cool white, whole floors lit, floors switching off over time
#       homes    - warm, scattered rooms, some with a flickering blue TV glow
#       towers   - lit floor bands behind the glass
# Self-contained, its own layer (Lights_layer.usda) - no rebuild of the whole scene. Press Play to see the changes over time.
#   exec(open(r"<scene folder>/upside_lights.py").read())
#   lights_off() / lights_on()
import math, random
import omni.usd
from pxr import Usd, UsdGeom, UsdShade, Sdf, Gf, Vt

import os as _os, omni.usd as _ou; F = _os.path.dirname(_ou.get_context().get_stage().GetRootLayer().realPath).replace("\\", "/") + "/"   # the folder of the opened scene
stage = omni.usd.get_context().get_stage()
root = stage.GetRootLayer()
LP = F + "Lights_layer.usda"
layer = Sdf.Layer.FindOrOpen(LP) or Sdf.Layer.CreateNew(LP)
layer.Clear()
subs = [s_ for s_ in root.subLayerPaths if not s_.endswith("Lights_layer.usda")]
subs.insert(0, "./Lights_layer.usda")
root.subLayerPaths[:] = subs
stage.SetEditTarget(Usd.EditTarget(layer))
def lights_off(): stage.MuteLayer(layer.identifier); print("City lights: off")
def lights_on(): stage.UnmuteLayer(layer.identifier); print("City lights: on")

CEIL, FH, FPS, FRAMES = 236.0, 3.3, 24, 1440
L = "/World/CityLights"
UsdGeom.Xform.Define(stage, L); UsdGeom.Scope.Define(stage, L + "/Looks")
R = random.Random(4242)
T0 = Usd.TimeCode.Default()

def mat(name, color, rough=0.5, metal=0.0, emis=None):
    mp = L + "/Looks/" + name
    m = UsdShade.Material.Define(stage, mp)
    p = UsdShade.Shader.Define(stage, mp + "/pbr"); p.CreateIdAttr("UsdPreviewSurface")
    p.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color))
    p.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(rough); p.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(metal)
    if emis: p.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*emis))
    p.CreateOutput("surface", Sdf.ValueTypeNames.Token)
    m.CreateSurfaceOutput().ConnectToSource(p.ConnectableAPI(), "surface")
    return m
M_GLASS = mat("CurtainGlass", (0.05, 0.06, 0.07), 0.04, 0.95)                  # dark mirror glass: reflects the haze
M_GLASS2 = mat("CurtainGlassLight", (0.25, 0.27, 0.29), 0.08, 0.9)              # paler, greener glass for variety
M_FRAME = mat("CurtainFrame", (0.12, 0.12, 0.125), 0.35, 0.8)
M_CORE = mat("DarkRooms", (0.01, 0.01, 0.012), 0.9)
M_OFFICE = mat("LitOffice", (0.9, 0.95, 1.0), 0.6, 0, (9.0, 10.0, 11.5))          # cool fluorescent
M_OFFICE2 = mat("LitOfficeDim", (0.8, 0.85, 0.9), 0.6, 0, (4.0, 4.4, 5.0))
M_HOME = mat("LitHome", (1.0, 0.8, 0.55), 0.6, 0, (10.0, 6.8, 3.6))               # warm lamps
M_HOME2 = mat("LitHomeDim", (1.0, 0.8, 0.6), 0.6, 0, (4.5, 3.2, 1.9))
M_TV = mat("TvGlow", (0.5, 0.6, 1.0), 0.6, 0, (3.0, 4.5, 9.0))
M_CROWN = mat("CrownLED", (1, 1, 1), 0.3, 0, (40.0, 42.0, 46.0))
M_BEACON = mat("AviationRed", (0.5, 0, 0), 0.3, 0, (120.0, 4.0, 3.0))

class Geo:
    def __init__(s): s.P, s.C, s.I = [], [], []
    def quad(s, pts):
        b = len(s.P); s.P += [Gf.Vec3f(*p) for p in pts]; s.C.append(4); s.I += [b, b + 1, b + 2, b + 3]
    def box(s, c, h):
        x, y, z = c; a, b, d = h
        for q in (((x + a, y - b, z - d), (x + a, y + b, z - d), (x + a, y + b, z + d), (x + a, y - b, z + d)),
                  ((x - a, y - b, z + d), (x - a, y + b, z + d), (x - a, y + b, z - d), (x - a, y - b, z - d)),
                  ((x - a, y + b, z - d), (x - a, y + b, z + d), (x + a, y + b, z + d), (x + a, y + b, z - d)),
                  ((x - a, y - b, z + d), (x - a, y - b, z - d), (x + a, y - b, z - d), (x + a, y - b, z + d)),
                  ((x - a, y - b, z + d), (x + a, y - b, z + d), (x + a, y + b, z + d), (x - a, y + b, z + d)),
                  ((x + a, y - b, z - d), (x - a, y - b, z - d), (x - a, y + b, z - d), (x + a, y + b, z - d))):
            s.quad(q)
    def write(s, path, m):
        if not s.C: return None
        me = UsdGeom.Mesh.Define(stage, path)
        me.CreatePointsAttr(Vt.Vec3fArray(s.P)); me.CreateFaceVertexCountsAttr(s.C); me.CreateFaceVertexIndicesAttr(s.I)
        me.CreateSubdivisionSchemeAttr("none"); me.CreateDoubleSidedAttr(True)
        UsdShade.MaterialBindingAPI.Apply(me.GetPrim()).Bind(m)
        me.GetPrim().CreateAttribute("primvars:doNotCastShadows", Sdf.ValueTypeNames.Bool).Set(True)
        return me
def schedule(prim, fn, step=12):
    a = UsdGeom.Imageable(prim).CreateVisibilityAttr(); last = None
    for f in range(0, FRAMES + 1, step):
        v = fn(f / FPS)
        if v != last: a.Set("inherited" if v else "invisible", f); last = v

# ----------------------------------------------------------------------- the tower sections (same boxes the realism pass rebuilt)
world_inv = UsdGeom.Xformable(stage.GetPrimAtPath("/World")).ComputeLocalToWorldTransform(T0).GetInverse()
secs = []
for path, kind in (("/World/HangingCity/Towers", "light"), ("/World/HangingCity/TowersDark", "dark")):
    p = stage.GetPrimAtPath(path)
    if not p: continue
    pts = UsdGeom.Mesh(p).GetPointsAttr().Get(); idx = UsdGeom.Mesh(p).GetFaceVertexIndicesAttr().Get()
    M = UsdGeom.Xformable(p).ComputeLocalToWorldTransform(T0) * world_inv
    W_ = [M.Transform(Gf.Vec3d(*q)) for q in pts]
    for b in range(0, len(idx), 24):
        vs = [W_[i] for i in idx[b:b + 24]]
        lo = [min(v[k] for v in vs) for k in range(3)]; hi = [max(v[k] for v in vs) for k in range(3)]
        secs.append((lo, hi, kind))
tops = [(s_[0], s_[1]) for s_ in secs]
def has_below(lo, hi):
    return any(abs(t[1][1] - lo[1]) < 0.3 and t[0][0] < hi[0] and t[1][0] > lo[0] and t[0][2] < hi[2] and t[1][2] > lo[2] for t in tops)
def bend(cx, cz, y):                                          # same sag as the rebuilt towers (upside_realism.py)
    dvx = math.sin(cx * 0.013 + cz * 0.007) * 3.2; dvz = math.cos(cz * 0.011 - cx * 0.005) * 3.2
    dep = max(0.0, (CEIL - y) / 100.0) ** 2
    return dvx * dep, dvz * dep
WB, DB = (11.0, 15.0, 19.0, 23.0), (10.0, 14.0, 18.0, 22.0)

# ----------------------------------------------------------------------- 1) glass skyscrapers
glass_secs = [s_ for s_ in secs if s_[1][1] - s_[0][1] > 40 and R.random() < 0.18]
UsdGeom.Xform.Define(stage, L + "/GlassTowers")
gg = [Geo(), Geo()]; gf = Geo(); gc = Geo(); gl = Geo(); crown = Geo(); beacons = []
for (lo, hi, kind) in glass_secs:
    W, D, H = hi[0] - lo[0], hi[2] - lo[2], hi[1] - lo[1]
    cx, cz = (lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2
    n = max(1, int(round(H / FH))); fh = H / n
    bottom_end = not has_below(lo, hi)
    n_glass = n - (2 if bottom_end else 0)                    # keep the torn tip as it is
    gi = R.randrange(2); bay = R.choice((1.5, 1.8, 2.4))
    office = R.random() < 0.7
    for k in range(n_glass):
        y1 = hi[1] - k * fh; y0 = y1 - fh
        ox, oz = bend(cx, cz, (y0 + y1) / 2)
        x0, x1, z0, z1 = lo[0] + ox, hi[0] + ox, lo[2] + oz, hi[2] + oz
        gc.box((cx + ox, (y0 + y1) / 2, cz + oz), (W / 2 - 0.4, fh / 2, D / 2 - 0.4))          # dark rooms
        gf.box((cx + ox, y1 - 0.15, cz + oz), (W / 2 + 0.12, 0.15, D / 2 + 0.12))              # floor band (spandrel)
        lit_floor = R.random() < (0.45 if office else 0.25)
        for side in range(4):
            Ls = W if side in (0, 2) else D
            nb = max(2, int(Ls / bay)); bw = Ls / nb
            for b in range(nb):
                u0, u1 = -Ls / 2 + b * bw + 0.04, -Ls / 2 + (b + 1) * bw - 0.04
                ya, yb = y0 + 0.05, y1 - 0.32
                if side == 0:   q = [(cx + ox + u0, ya, z1 + 0.1), (cx + ox + u1, ya, z1 + 0.1), (cx + ox + u1, yb, z1 + 0.1), (cx + ox + u0, yb, z1 + 0.1)]
                elif side == 2: q = [(cx + ox + u0, ya, z0 - 0.1), (cx + ox + u1, ya, z0 - 0.1), (cx + ox + u1, yb, z0 - 0.1), (cx + ox + u0, yb, z0 - 0.1)]
                elif side == 1: q = [(x1 + 0.1, ya, cz + oz + u0), (x1 + 0.1, ya, cz + oz + u1), (x1 + 0.1, yb, cz + oz + u1), (x1 + 0.1, yb, cz + oz + u0)]
                else:           q = [(x0 - 0.1, ya, cz + oz + u0), (x0 - 0.1, ya, cz + oz + u1), (x0 - 0.1, yb, cz + oz + u1), (x0 - 0.1, yb, cz + oz + u0)]
                r_ = R.random()
                if r_ < 0.06: continue                                        # broken pane: dark room shows
                if lit_floor and r_ < 0.9: gl.quad(q)                         # lit office floor behind the glass
                else: gg[gi].quad(q)
        for side in range(4):                                                 # corner mullions (frame)
            for (mx, mz) in ((x0 - 0.1, z0 - 0.1), (x1 + 0.1, z0 - 0.1), (x1 + 0.1, z1 + 0.1), (x0 - 0.1, z1 + 0.1)):
                gf.box((mx, (y0 + y1) / 2, mz), (0.18, fh / 2, 0.18))
    if bottom_end:                                                            # LED crown at the hanging tip + beacons
        y = hi[1] - n_glass * fh; ox, oz = bend(cx, cz, y)
        crown.box((cx + ox, y + 0.3, cz + oz + D / 2 + 0.2), (W / 2, 0.08, 0.05)); crown.box((cx + ox, y + 0.3, cz + oz - D / 2 - 0.2), (W / 2, 0.08, 0.05))
        crown.box((cx + ox + W / 2 + 0.2, y + 0.3, cz + oz), (0.05, 0.08, D / 2)); crown.box((cx + ox - W / 2 - 0.2, y + 0.3, cz + oz), (0.05, 0.08, D / 2))
        if H > 70: beacons.append((cx + ox + W / 2, y - 0.5, cz + oz + D / 2)); beacons.append((cx + ox - W / 2, y - 0.5, cz + oz - D / 2))
gg[0].write(L + "/GlassTowers/Glass", M_GLASS); gg[1].write(L + "/GlassTowers/GlassPale", M_GLASS2)
gf.write(L + "/GlassTowers/Frames", M_FRAME); gc.write(L + "/GlassTowers/Rooms", M_CORE)
me = gl.write(L + "/GlassTowers/LitFloors", M_OFFICE)
crown.write(L + "/GlassTowers/Crowns", M_CROWN)
gb = Geo()
for (x, y, z) in beacons: gb.box((x, y, z), (0.35, 0.35, 0.35))
mb = gb.write(L + "/GlassTowers/Beacons", M_BEACON)
if mb: schedule(mb.GetPrim(), lambda t: (t % 1.5) < 0.4, step=3)              # aviation blink

# hide the rebuilt concrete storeys inside the glass sections
CI = stage.GetPrimAtPath("/World/Atmosphere/Real/Buildings_City")
hidden = 0
if CI:
    pos = UsdGeom.PointInstancer(CI).GetPositionsAttr().Get()
    old = UsdGeom.PointInstancer(CI).GetInvisibleIdsAttr().Get() or []
    hide = set(old)
    for (lo, hi, kind) in glass_secs:
        n = max(1, int(round((hi[1] - lo[1]) / FH))); fh = (hi[1] - lo[1]) / n
        bottom_end = not has_below(lo, hi)
        ymin = lo[1] + (2 * fh if bottom_end else 0) - 0.1
        for i, p in enumerate(pos):
            if ymin < p[1] <= hi[1] + 0.1 and lo[0] - 4 < p[0] < hi[0] + 4 and lo[2] - 4 < p[2] < hi[2] + 4:
                hide.add(i)
    UsdGeom.PointInstancer(CI).CreateInvisibleIdsAttr().Set(Vt.Int64Array(sorted(hide))); hidden = len(hide)

# ----------------------------------------------------------------------- 2) lit windows behind the other facades
UsdGeom.Xform.Define(stage, L + "/Windows")
NG = 10                                                                       # schedule groups -> lights change over time
off_g = [Geo() for _ in range(NG)]; off_d = Geo(); home_g = [Geo() for _ in range(NG)]; home_d = Geo(); tv = [Geo() for _ in range(4)]
glass_ids = set(id(s_) for s_ in glass_secs)
nwin = 0
for s_ in secs:
    if id(s_) in glass_ids: continue
    lo, hi, kind = s_
    W, D, H = hi[0] - lo[0], hi[2] - lo[2], hi[1] - lo[1]
    if W < 1 or D < 1: continue
    cx, cz = (lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2
    wb = min(WB, key=lambda v: abs(v - W)); db = min(DB, key=lambda v: abs(v - D))
    insx, insz = W / 2 - 0.66 * W / wb, D / 2 - 0.66 * D / db                   # just in front of the dark rooms
    n = max(1, int(round(H / FH))); fh = H / n
    skip_tail = 0 if has_below(lo, hi) else 4                               # torn storeys at the tip: no rooms
    office = (kind == "light" and R.random() < 0.55)
    dens = R.uniform(0.08, 0.35)
    for k in range(max(0, n - skip_tail)):
        y1 = hi[1] - k * fh
        ya, yb = y1 - 3.0 * fh / FH, y1 - 1.25 * fh / FH                      # window band of this storey (hanging: its floor slab is up)
        ox, oz = bend(cx, cz, (ya + yb) / 2)
        if office:
            if R.random() > dens * 1.6: continue                                # whole office floors lit
            grp = R.randrange(NG); tgt = off_g[grp] if R.random() < 0.8 else off_d
            for side in range(4):
                if side in (0, 2):
                    zz = cz + oz + (insz if side == 0 else -insz)
                    tgt.quad([(cx + ox - insx, ya, zz), (cx + ox + insx, ya, zz), (cx + ox + insx, yb, zz), (cx + ox - insx, yb, zz)])
                else:
                    xx = cx + ox + (insx if side == 1 else -insx)
                    tgt.quad([(xx, ya, cz + oz - insz), (xx, ya, cz + oz + insz), (xx, yb, cz + oz + insz), (xx, yb, cz + oz - insz)])
                nwin += 1
        else:
            for side in range(4):
                Ls = 2 * (insx if side in (0, 2) else insz); u = -Ls / 2
                while u < Ls / 2 - 1:
                    w = min(R.uniform(2.5, 6.0), Ls / 2 - u)
                    if R.random() < dens:
                        r_ = R.random()
                        tgt = tv[R.randrange(4)] if r_ < 0.08 else (home_d if r_ < 0.35 else home_g[R.randrange(NG)])
                        if side in (0, 2):
                            zz = cz + oz + (insz if side == 0 else -insz)
                            tgt.quad([(cx + ox + u, ya, zz), (cx + ox + u + w, ya, zz), (cx + ox + u + w, yb, zz), (cx + ox + u, yb, zz)])
                        else:
                            xx = cx + ox + (insx if side == 1 else -insx)
                            tgt.quad([(xx, ya, cz + oz + u), (xx, ya, cz + oz + u + w), (xx, yb, cz + oz + u + w), (xx, yb, cz + oz + u)])
                        nwin += 1
                    u += w
# schedules: each group switches off / on once or twice in the minute; TVs flicker
for g_i, g in enumerate(off_g):
    m_ = g.write(L + "/Windows/Office%02d" % g_i, M_OFFICE)
    if m_:
        t_off = R.uniform(5, 55); dur = R.uniform(6, 25)
        schedule(m_.GetPrim(), lambda t, a=t_off, d=dur: not (a <= t < a + d) if g_i % 3 else True)
off_d.write(L + "/Windows/OfficeDim", M_OFFICE2)
for g_i, g in enumerate(home_g):
    m_ = g.write(L + "/Windows/Home%02d" % g_i, M_HOME)
    if m_:
        t_on = R.uniform(0, 40); dur = R.uniform(15, 45)
        schedule(m_.GetPrim(), lambda t, a=t_on, d=dur: (t < a) or (t >= a + d) if g_i % 2 else (a <= t < a + d))
home_d.write(L + "/Windows/HomeDim", M_HOME2)
for i, g in enumerate(tv):
    m_ = g.write(L + "/Windows/TV%d" % i, M_TV)
    if m_:
        seq = random.Random(i)
        pat = [seq.random() < 0.7 for _ in range(FRAMES // 4 + 2)]
        schedule(m_.GetPrim(), lambda t, p=pat: p[int(t * FPS) // 4], step=4)

layer.Save()
stage.SetEditTarget(Usd.EditTarget(root))
print("City lights: %d glass skyscraper sections (%d concrete storeys hidden), %d lit window strips, %d beacons - press Play. lights_off()/lights_on()"
      % (len(glass_secs), hidden, nwin, len(beacons)))
