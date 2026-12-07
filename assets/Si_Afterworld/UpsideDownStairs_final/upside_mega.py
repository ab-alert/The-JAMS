# THE ESCAPE - the big landmarks of the reference film, at real scale and close enough to read through the fog
# (everything hangs from the overhead ground - the world's rule):
#   1) giant broken megastructure fragments (layered floor plates, fins, jagged torn ends), leaning, 260-520 m long
#   2) a giant broken ring (r = 260 m) beyond the end of the plaza, half sunk into the ground
#   3) mountains: layered mesas with overhangs and waterfalls all around the basin, a darker ridge behind them
#   4) a long truss bridge on piers across the north side, two spans collapsed and dangling
#   5) the dam on the south side, closer and with buttresses
# Run from upside_atmosphere.py (needs its names: stage, Geo, _rot, _place, _mat, A, CEIL, CX, CZ, PX, PZ, M_* ...).
import math, random
from pxr import UsdGeom, Gf, Sdf

RM = random.Random(1128)
UsdGeom.Xform.Define(stage, A + "/Mega")
M_MINT = _mat("M_MegaInterior", color=(0.03, 0.031, 0.033), roughness=0.4)
M_MCON = _mat("M_MegaConcrete", "./textures/concrete_albedo.png", "./textures/concrete_rough.png", "./textures/concrete_normal.png", tint=0.9)

# the old, too-far / too-small versions of the ring, canyon and dam are hidden (this layer only)
for p in ("/BrokenRing", "/Canyon", "/Dam"):
    pr = stage.GetPrimAtPath(A + p)
    if pr: UsdGeom.Imageable(pr).MakeInvisible()

# ======================================================================= 1) megastructure fragments
def mega(name, W, D, H, seed):
    r = random.Random(seed); g, gi, gm = Geo(), Geo(), Geo()
    fl = r.uniform(5.0, 7.0)
    brk = H * r.uniform(0.72, 0.88)                       # where the torn end starts
    gi.box((0, brk / 2, 0), (W * 0.44, brk / 2, D * 0.44), tile=20.0)            # dark gutted interior
    n = int(H / fl)
    for k in range(1, n):                                 # floor plates: the horizontal striation
        y = k * fl
        if y > brk:                                       # torn end: plates get ragged and shorter
            f = 1 - (y - brk) / (H - brk)
            if r.random() > 0.35 + 0.6 * f: continue
            w_, d_ = W / 2 * r.uniform(0.3, 1.0) * (0.4 + 0.6 * f), D / 2 * r.uniform(0.3, 1.0) * (0.4 + 0.6 * f)
            g.box((r.uniform(-W, W) * 0.15, y, r.uniform(-D, D) * 0.15), (w_, 0.55, d_), R=_rot(r.uniform(-6, 6), r.uniform(-8, 8), r.uniform(-6, 6)), tile=8.0)
            continue
        if r.random() < 0.04: continue
        lip = r.uniform(0.6, 1.6)
        g.box((0, y, 0), (W / 2 + lip, 0.55, D / 2 + lip), tile=8.0)
    for side in range(4):                                 # vertical fins on every face, snapped at different heights
        L = W if side in (0, 2) else D
        nb = max(3, int(L / r.uniform(5.5, 8.0)))
        sg = 1 if side in (0, 1) else -1
        for b in range(nb + 1):
            u = -L / 2 + b * L / nb
            h_ = brk + r.uniform(-0.15, 0.12) * H
            if r.random() < 0.15: h_ *= r.uniform(0.4, 0.9)
            c = (u, h_ / 2, sg * (D / 2 + 0.6)) if side in (0, 2) else (sg * (W / 2 + 0.6), h_ / 2, u)
            hs = (0.7, h_ / 2, 1.2) if side in (0, 2) else (1.2, h_ / 2, 0.7)
            g.box(c, hs, tile=6.0)
    for side in range(4):                                 # solid facade panels over ~60% of each face (the film's monoliths read solid)
        L = W if side in (0, 2) else D
        sg = 1 if side in (0, 1) else -1
        u = -L / 2
        while u < L / 2:
            pw = min(r.uniform(6, 22), L / 2 - u)
            if r.random() < 0.62:
                y0 = r.uniform(0, 0.15) * brk; y1 = brk * r.uniform(0.6, 1.0)
                c = (u + pw / 2, (y0 + y1) / 2, sg * (D / 2 + 1.0)) if side in (0, 2) else (sg * (W / 2 + 1.0), (y0 + y1) / 2, u + pw / 2)
                hs = (pw / 2, (y1 - y0) / 2, 0.6) if side in (0, 2) else (0.6, (y1 - y0) / 2, pw / 2)
                g.box(c, hs, tile=12.0)
            u += pw
    for k in range(r.randint(10, 18)):                    # jagged spikes at the torn end
        sw = r.uniform(1.2, 5.0); sh = r.uniform(10, 60)
        g.box((r.uniform(-W, W) * 0.45, brk + sh / 2 - r.uniform(0, 8), r.uniform(-D, D) * 0.45), (sw, sh / 2, sw * r.uniform(0.4, 1.3)),
              R=_rot(r.uniform(-12, 12), r.uniform(0, 90), r.uniform(-12, 12)), tile=6.0)
    for k in range(r.randint(25, 45)):                    # rebar bundles out of the break
        l2 = r.uniform(3, 14)
        gm.box((r.uniform(-W, W) * 0.45, brk + r.uniform(0, H - brk) * 0.7 + l2 / 2, r.uniform(-D, D) * 0.45), (0.12, l2 / 2, 0.12),
               R=_rot(r.uniform(-25, 25), 0, r.uniform(-25, 25)), tile=1.0)
    for k in range(r.randint(3, 7)):                      # whole wall panels peeling off and hanging at an angle
        side = r.choice((-1, 1)); y = r.uniform(0.25, 0.85) * brk; L_ = r.uniform(15, 50)
        g.box((side * (W / 2 + 3), y, r.uniform(-D, D) * 0.3), (1.0, L_ / 2, r.uniform(4, 12)), R=_rot(0, 0, side * r.uniform(10, 35)), tile=6.0)
    for k in range(r.randint(2, 5)):                      # a few gaping holes torn through the side (dark)
        y = r.uniform(0.2, 0.8) * brk
        gi.box((r.choice((-1, 1)) * (W / 2 + 0.8), y, r.uniform(-D, D) * 0.3), (0.3, r.uniform(6, 20), r.uniform(5, 15)), tile=10.0)
    xf = UsdGeom.Xform.Define(stage, A + "/Mega/" + name)
    g.write(A + "/Mega/" + name + "/Shell", M_MCON); gi.write(A + "/Mega/" + name + "/Interior", M_MINT); gm.write(A + "/Mega/" + name + "/Rebar", M_REBAR)
    return xf.GetPrim()

STAIR_KEEP = (-140, 330, -160, 160)
def _ok(x, z):
    if _inside(x, z, CITY_BOX, 70) or _inside(x, z, STAIR_KEEP): return False
    if -820 < x < -200 and -320 < z < 320: return False   # keep the middle of the plaza open (as in the film)
    if math.hypot(x - (PX - 1000), z - PZ) < 380: return False   # the giant ring's place
    return True
placed = []; k = 0; tries = 0
while k < 20 and tries < 2000:
    tries += 1
    a = RM.uniform(0, 2 * math.pi); d = RM.uniform(380, 1250)
    x, z = PX + math.cos(a) * d, PZ + math.sin(a) * d
    if not _ok(x, z) or any(math.hypot(x - q[0], z - q[1]) < 160 for q in placed): continue
    W, D, H = RM.uniform(45, 85), RM.uniform(30, 55), RM.uniform(260, 520)
    lean = RM.uniform(22, 55)
    prim = mega("Fragment%02d" % k, W, D, H, 300 + k)
    # built standing; turned upside down, sunk ~30 m into the overhead ground, leaning
    lx, lz = math.cos(RM.uniform(0, 6.28)) * lean, math.sin(RM.uniform(0, 6.28)) * lean
    yaw_ = RM.uniform(0, 360)
    _place(prim, (x, CEIL + 30, z), (180 + lx, yaw_, lz))
    Mr = Gf.Matrix4d().SetRotate(Gf.Rotation(Gf.Vec3d(1, 0, 0), 180 + lx)) * Gf.Matrix4d().SetRotate(Gf.Rotation(Gf.Vec3d(0, 1, 0), yaw_)) \
        * Gf.Matrix4d().SetRotate(Gf.Rotation(Gf.Vec3d(0, 0, 1), lz))
    ax_ = Mr.GetRow(1)
    globals().setdefault("OBST", []).append(((x, CEIL + 30, z), (ax_[0], ax_[1], ax_[2]), H, max(W, D) * 0.75 + 30))
    placed.append((x, z)); k += 1

# ======================================================================= 2) giant broken ring
g = Geo(); gm = Geo()
R0, seg = 300.0, 80
gap_c = [RM.randint(0, seg - 1) for _ in range(3)]
for s_ in range(seg):
    if any(min(abs(s_ - c), seg - abs(s_ - c)) <= RM.randint(1, 3) for c in gap_c): continue
    a = 2 * math.pi * s_ / seg
    th = 18 + RM.uniform(-1.5, 2)
    g.box((math.cos(a) * R0, math.sin(a) * R0, 0), (R0 * math.pi / seg + 0.5, th, 24 + RM.uniform(-1.5, 1.5)), R=_rot(0, 0, math.degrees(a) + 90), tile=10.0)
    for q in range(2):                                     # ribs / panel seams
        g.box((math.cos(a) * (R0 + th + 1.2), math.sin(a) * (R0 + th + 1.2), RM.uniform(-14, 14)), (R0 * math.pi / seg * 0.45, 1.4, 1.2), R=_rot(0, 0, math.degrees(a) + 90), tile=4.0)
    if RM.random() < 0.3:                                  # shards and rebar at broken / damaged spots
        g.box((math.cos(a) * (R0 + RM.uniform(-25, 25)), math.sin(a) * (R0 + RM.uniform(-25, 25)), RM.uniform(-20, 20)), (RM.uniform(2, 8), RM.uniform(6, 20), RM.uniform(1, 4)),
              R=_rot(RM.uniform(-40, 40), RM.uniform(-40, 40), math.degrees(a) + RM.uniform(-60, 60)), tile=6.0)
        for q in range(6):
            gm.box((math.cos(a) * R0, math.sin(a) * R0, RM.uniform(-15, 15)), (0.2, RM.uniform(3, 10), 0.2), R=_rot(RM.uniform(-30, 30), 0, math.degrees(a) + RM.uniform(-30, 30)), tile=1.0)
UsdGeom.Xform.Define(stage, A + "/Mega/GiantRing")
globals().setdefault("OBST", []).append(((PX - 1000, CEIL + 80, PZ + 40), (0, -1, 0), 400, 340))
m = g.write(A + "/Mega/GiantRing/Ring", M_MCON); gm.write(A + "/Mega/GiantRing/Rebar", M_REBAR)
UsdGeom.Xformable(stage.GetPrimAtPath(A + "/Mega/GiantRing")).AddTranslateOp().Set(Gf.Vec3d(PX - 1000, CEIL + 80, PZ + 40))
UsdGeom.Xformable(stage.GetPrimAtPath(A + "/Mega/GiantRing")).AddRotateXYZOp().Set(Gf.Vec3f(4, 84, -7))   # faces the stairs, a bit tilted

# ======================================================================= 3) mountains: layered mesas hanging around the basin
def mesa(g, gw, x, z, rad, layers, seed, ytop):
    r = random.Random(seed); npt = 30
    base = [rad * r.uniform(0.7, 1.2) * (0.72 if r.random() < 0.18 else 1.0) for _ in range(npt)]      # gullies cut in
    y = ytop; ox = oz = 0.0; sc = 1.0
    for L in range(layers):
        hh = r.uniform(22, 48)
        sc *= r.uniform(0.82, 1.02); ox += r.uniform(-12, 12); oz += r.uniform(-12, 12)
        pts = []
        for i in range(npt):
            a = 2 * math.pi * i / npt
            rr = base[i] * sc * r.uniform(0.88, 1.1)
            pts.append((x + ox + math.cos(a) * rr, z + oz + math.sin(a) * rr))
        y0, y1 = y - hh, y
        per = 0.0
        for i in range(npt):                                  # cliff faces
            p, q = pts[i], pts[(i + 1) % npt]
            sl = math.hypot(q[0] - p[0], q[1] - p[1])
            g.quad([Gf.Vec3f(p[0], y0, p[1]), Gf.Vec3f(q[0], y0, q[1]), Gf.Vec3f(q[0], y1, q[1]), Gf.Vec3f(p[0], y1, p[1])],
                   [Gf.Vec2f(per / 90, y0 / 90), Gf.Vec2f((per + sl) / 90, y0 / 90), Gf.Vec2f((per + sl) / 90, y1 / 90), Gf.Vec2f(per / 90, y1 / 90)])
            per += sl
        c = (sum(p[0] for p in pts) / npt, sum(p[1] for p in pts) / npt)
        for i in range(npt):                                  # the ledge (underside of this stratum, facing down at us)
            p, q = pts[i], pts[(i + 1) % npt]
            g.quad([Gf.Vec3f(c[0], y0, c[1]), Gf.Vec3f(c[0], y0, c[1]), Gf.Vec3f(q[0], y0, q[1]), Gf.Vec3f(p[0], y0, p[1])],
                   [Gf.Vec2f(c[0] / 90, c[1] / 90), Gf.Vec2f(c[0] / 90, c[1] / 90), Gf.Vec2f(q[0] / 90, q[1] / 90), Gf.Vec2f(p[0] / 90, p[1] / 90)])
        y = y0 + r.uniform(-1, 3)
    if r.random() < 0.35 and gw is not None:                 # a waterfall streaming off a cliff (towards the overhead ground)
        i = r.randrange(npt); p = pts[i]; ww = r.uniform(10, 30)
        a = 2 * math.pi * i / npt; tx, tz = -math.sin(a) * ww / 2, math.cos(a) * ww / 2
        px_, pz_ = p[0] + math.cos(a) * 2, p[1] + math.sin(a) * 2
        gw.quad([Gf.Vec3f(px_ - tx, y, pz_ - tz), Gf.Vec3f(px_ + tx, y, pz_ + tz), Gf.Vec3f(px_ + tx, ytop, pz_ + tz), Gf.Vec3f(px_ - tx, ytop, pz_ - tz)],
                [Gf.Vec2f(0, 0), Gf.Vec2f(1, 0), Gf.Vec2f(1, 1), Gf.Vec2f(0, 1)])
UsdGeom.Xform.Define(stage, A + "/Mega/Mountains")
g = Geo(); gw = Geo(); gf = Geo()
for k in range(40):
    a = 2 * math.pi * k / 40 + RM.uniform(-0.05, 0.05)
    R_ = RM.uniform(1250, 1500)
    x, z = CX + math.cos(a) * R_, CZ + math.sin(a) * R_
    if x < CX - 900 and abs(z - PZ) < 700: continue          # leave the ring's window open
    mesa(g, gw, x, z, RM.uniform(110, 210), RM.randint(5, 9), 700 + k, CEIL + 25)
for k in range(30):                                          # far ridge: big dark silhouettes
    a = 2 * math.pi * k / 30 + RM.uniform(-0.05, 0.05)
    R_ = RM.uniform(1850, 2150)
    mesa(gf, None, CX + math.cos(a) * R_, CZ + math.sin(a) * R_, RM.uniform(220, 360), RM.randint(5, 8), 900 + k, CEIL + 25)
g.write(A + "/Mega/Mountains/Cliffs", M_ROCK); gf.write(A + "/Mega/Mountains/FarRidge", M_ROCK)
if gw.C: gw.write(A + "/Mega/Mountains/Waterfalls", M_FALL)

# ======================================================================= 4) the bridge (north side), deck hanging under its piers
UsdGeom.Xform.Define(stage, A + "/Mega/Bridge")
g = Geo(); gs = Geo()
BZ, BX0, BX1, DY = CZ + 950, -950.0, 1550.0, CEIL - 140
span = 200.0
nsp = int((BX1 - BX0) / span)
broken = {nsp // 2 - 1, nsp // 2 + 1}
for i in range(nsp + 1):                                      # piers: from the overhead ground down to the deck, tapered
    x = BX0 + i * span
    for s_ in range(4):
        hh = (CEIL + 20 - DY) / 4; y = DY + (s_ + 0.5) * hh
        w = 9 + s_ * 1.6
        g.box((x, y, BZ), (w, hh / 2, w * 1.4), tile=10.0)
    g.box((x, DY - 3, BZ), (14, 3, 20), tile=8.0)                # pier cap
for i in range(nsp):
    x0 = BX0 + i * span
    if i in broken:                                              # collapsed span: two halves hanging from the piers
        for side, xa in ((1, x0), (-1, x0 + span)):
            L = span * RM.uniform(0.25, 0.45); ang = RM.uniform(35, 70)
            cx_ = xa + side * L / 2 * math.cos(math.radians(ang)); cy_ = DY - 6 - L / 2 * math.sin(math.radians(ang))
            g.box((cx_, cy_, BZ), (L / 2, 3, 12), R=_rot(0, 0, -side * ang), tile=8.0)
            for q in range(10):
                gs.box((xa + side * RM.uniform(2, L * 0.6), DY - 6 - RM.uniform(5, 40), BZ + RM.uniform(-12, 12)), (0.15, RM.uniform(4, 20), 0.15),
                       R=_rot(RM.uniform(-30, 30), 0, RM.uniform(-30, 30)), tile=1.0)
        continue
    g.box((x0 + span / 2, DY - 9, BZ), (span / 2, 3, 13), tile=8.0)            # deck
    for sz in (-1, 1):                                                         # truss girders along both edges
        gs.box((x0 + span / 2, DY - 12, BZ + sz * 12.5), (span / 2, 0.8, 0.8), tile=2.0)
        gs.box((x0 + span / 2, DY - 30, BZ + sz * 12.5), (span / 2, 0.8, 0.8), tile=2.0)
        nd = int(span / 12)
        for q in range(nd):
            xq = x0 + (q + 0.5) * span / nd
            gs.box((xq, DY - 21, BZ + sz * 12.5), (0.5, 10.5, 0.5), R=_rot(0, 0, 32 if q % 2 else -32), tile=2.0)
            gs.box((xq, DY - 21, BZ + sz * 12.5), (0.45, 9, 0.45), tile=2.0)
    for q in range(int(span / 25)):                                              # lamp posts hanging off the deck
        gs.box((x0 + q * 25 + 5, DY - 4, BZ + 13), (0.15, 3.5, 0.15), tile=1.0)
g.write(A + "/Mega/Bridge/Structure", M_MCON); gs.write(A + "/Mega/Bridge/Steel", M_DARK)

# ======================================================================= 5) the dam (south side), closer, with buttresses
UsdGeom.Xform.Define(stage, A + "/Mega/Dam")
g = Geo(); gp = Geo(); gw = Geo()
DZ2 = CZ - 1150; DW = 1300.0; DH = 130.0
g.box((CX, CEIL + 10 - DH / 2, DZ2), (DW / 2, DH / 2, 22), tile=12.0)
for k in range(-int(DW / 2 / 45), int(DW / 2 / 45) + 1):                         # buttress ribs on the basin side
    x = CX + k * 45
    g.box((x, CEIL + 10 - DH / 2, DZ2 + 30), (4, DH / 2, 10), R=_rot(-12, 0, 0), tile=8.0)
for k in range(5):                                                               # spillways: dark gates + rising water
    x = CX + (k - 2) * 160
    g.box((x, CEIL - DH + 30, DZ2 + 23), (18, 12, 1.5), tile=4.0)
    gw.quad([Gf.Vec3f(x - 16, CEIL - DH + 20, DZ2 + 26), Gf.Vec3f(x + 16, CEIL - DH + 20, DZ2 + 26), Gf.Vec3f(x + 16, CEIL + 10, DZ2 + 40), Gf.Vec3f(x - 16, CEIL + 10, DZ2 + 40)],
            [Gf.Vec2f(0, 0), Gf.Vec2f(1, 0), Gf.Vec2f(1, 1), Gf.Vec2f(0, 1)])
for k in range(-6, 7):                                                           # pylons hanging from the dam crest
    x = CX + k * 100; L = 60
    gp.box((x, CEIL - DH - L / 2 + 10, DZ2), (1.3, L / 2, 1.3), tile=2.0)
    for arm in (0.55, 0.85):
        gp.box((x, CEIL - DH + 10 - L * arm, DZ2), (10 * (1.2 - arm * 0.5), 0.4, 0.4), tile=2.0)
g.write(A + "/Mega/Dam/Wall", M_MCON); gp.write(A + "/Mega/Dam/Pylons", M_DARK)
if gw.C: gw.write(A + "/Mega/Dam/Spill", M_FALL)

# ======================================================================= 6) cloud pooling around the bases of the fragments and the ring
gc = Geo()
def _puff(x, y, z, w, h):
    for k in range(3):
        a_ = math.radians(k * 60 + RM.uniform(-10, 10)); tx, tz = math.cos(a_) * w / 2, math.sin(a_) * w / 2
        gc.quad([Gf.Vec3f(x - tx, y - h / 2, z - tz), Gf.Vec3f(x + tx, y - h / 2, z + tz), Gf.Vec3f(x + tx, y + h / 2, z + tz), Gf.Vec3f(x - tx, y + h / 2, z - tz)],
                [Gf.Vec2f(0, 0), Gf.Vec2f(1, 0), Gf.Vec2f(1, 1), Gf.Vec2f(0, 1)])
for (x, z) in placed + [(PX - 1000 + RM.uniform(-150, 150), PZ + RM.uniform(-250, 250)) for _ in range(6)]:
    for q in range(RM.randint(7, 12)):
        a_ = RM.uniform(0, 6.28); d_ = RM.uniform(20, 140); w = RM.uniform(60, 160)
        _puff(x + math.cos(a_) * d_, CEIL - RM.uniform(10, 45), z + math.sin(a_) * d_, w, w * RM.uniform(0.3, 0.5))
m = gc.write(A + "/Mega/BaseClouds", M_PUFF)
m.GetPrim().CreateAttribute("primvars:doNotCastShadows", Sdf.ValueTypeNames.Bool).Set(True)

print("Mega: %d megastructure fragments, giant ring, mountains, bridge, dam" % len(placed))
