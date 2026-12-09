# THE ESCAPE - realism pass for the Upside Down (run from upside_atmosphere.py, inside its atmosphere layer).
#  1) the overhead "ground" becomes broken, uneven concrete/asphalt plates (no tile grid)
#  2) every generated building is a real building: floor slabs with edges, columns, spandrels, recessed dark windows,
#     balconies, AC units, roof clutter, collapsed corners, hanging slabs, rebar  (GPU-instanced, so it stays fast)
#  3) the existing hanging city towers get ledges, pilasters, balconies and AC units on their walls
# Needs the names defined in upside_atmosphere.py (stage, Geo, _mat, _rot, _bind, A, CEIL, CX, CZ, _free, ...).
import math, random, zlib
from pxr import Usd, UsdGeom, UsdShade, Sdf, Gf, Vt

RZ = random.Random(1129)
CITY_TOWERS = []                                            # (lo, hi) of every hanging city tower section
OBST = []                                                   # (base, axis, length, radius) of tall things
UsdGeom.Xform.Define(stage, A + "/Real")
M_CON = _mat("M_RealConcrete", "./textures/concrete_albedo.png", "./textures/concrete_rough.png", "./textures/concrete_normal.png", tint=0.95)
M_PAN = _mat("M_RealPanel", "./textures/atmo_concrete_ruin.png", tint=1.6, roughness=0.9, srgb=True)
M_INT = _mat("M_RealInterior", color=(0.022, 0.023, 0.025), roughness=0.32)               # dark glass / deep rooms
M_MET = _mat("M_RealMetal", color=(0.07, 0.068, 0.065), roughness=0.6)
M_GND = _mat("M_RealGround", "./textures/atmo_ground_broken.png", roughness=0.92, tint=0.95, srgb=True)
MATS = {"c": M_CON, "p": M_PAN, "i": M_INT, "m": M_MET}


# ======================================================================= 1) broken overhead ground
def ground(x0, x1, z0, z1, cell=24.0, tile=90.0):
    g = Geo()
    nx, nz = int((x1 - x0) / cell), int((z1 - z0) / cell)
    P = [[(x0 + i * (x1 - x0) / nx + (RZ.uniform(-0.32, 0.32) * cell if 0 < i < nx else 0),
           z0 + j * (z1 - z0) / nz + (RZ.uniform(-0.32, 0.32) * cell if 0 < j < nz else 0)) for j in range(nz + 1)] for i in range(nx + 1)]
    def plate(c4):
        n_ = len(c4)
        cx = sum(p[0] for p in c4) / n_; cz = sum(p[1] for p in c4) / n_
        gap = RZ.uniform(0.15, 0.9)
        c4 = [(cx + (p[0] - cx) * (1 - gap / cell * 2), cz + (p[1] - cz) * (1 - gap / cell * 2)) for p in c4]
        broken = RZ.random() < 0.08
        drop = RZ.uniform(0, 0.7) + (RZ.uniform(1, 5) if broken else 0)
        s = 0.25 if broken else 0.035
        sa, sb = RZ.uniform(-s, s), RZ.uniform(-s, s)
        th = RZ.uniform(0.4, 0.9)
        uo, vo, rot = RZ.random(), RZ.random(), RZ.choice((0, 1, 2, 3))
        def uv(x, z):
            u, v = (x - cx) / tile, (z - cz) / tile
            for _ in range(rot): u, v = -v, u
            return Gf.Vec2f(u + uo, v + vo)
        if n_ == 3: c4 = c4 + [c4[2]]
        bot = [Gf.Vec3f(p[0], CEIL - drop + sa * (p[0] - cx) + sb * (p[1] - cz), p[1]) for p in c4]
        top = [Gf.Vec3f(p[0], b[1] + th, p[1]) for p, b in zip(c4, bot)]
        g.quad(bot, [uv(p[0], p[1]) for p in c4])                                 # the face we look up at
        g.quad(top[::-1], [uv(p[0], p[1]) for p in c4[::-1]])
        for k in range(4):                                                         # broken edges
            a, b = k, (k + 1) % 4
            L = math.hypot(c4[b][0] - c4[a][0], c4[b][1] - c4[a][1]) / tile
            if L < 1e-6: continue
            g.quad([bot[a], top[a], top[b], bot[b]], [Gf.Vec2f(0, 0), Gf.Vec2f(0, th / tile), Gf.Vec2f(L, th / tile), Gf.Vec2f(L, 0)])
    for i in range(nx):
        for j in range(nz):
            if RZ.random() < 0.04: continue                                         # missing plate: a hole
            c4 = [P[i][j], P[i][j + 1], P[i + 1][j + 1], P[i + 1][j]]
            rv = RZ.random()
            if rv < 0.3:                                                             # cracked in two along a diagonal
                d = RZ.choice((0, 1)); plate([c4[d], c4[d + 1], c4[(d + 2) % 4]]); plate([c4[(d + 2) % 4], c4[(d + 3) % 4], c4[d]])
            elif rv < 0.45:                                                          # cracked across the middle
                m1 = ((c4[0][0] + c4[1][0]) / 2 + RZ.uniform(-3, 3), (c4[0][1] + c4[1][1]) / 2 + RZ.uniform(-3, 3))
                m2 = ((c4[2][0] + c4[3][0]) / 2 + RZ.uniform(-3, 3), (c4[2][1] + c4[3][1]) / 2 + RZ.uniform(-3, 3))
                plate([c4[0], m1, m2, c4[3]]); plate([m1, c4[1], c4[2], m2])
            else:
                plate(c4)
    return g

# ======================================================================= 2) procedural buildings (built standing, base at y=0)
FH = 3.3
class Parts:
    def __init__(s): s.g = {k: Geo() for k in MATS}
    def box(s, k, c, h, R=None, tile=3.0): s.g[k].box(c, h, R=R, tile=tile)

def building(seed, style, W, D, floors, damage):
    r = random.Random(seed); P = Parts()
    bay = {"block": r.uniform(3.0, 3.8), "office": r.uniform(1.5, 2.0), "brutal": r.uniform(4.0, 5.5), "tower": r.uniform(2.2, 3.0)}[style]
    H = floors * FH
    # damaged quadrant: floors >= kc are gone where x > xc and z > zc
    kc = floors + 1; xc = zc = 0.0
    if damage == "corner":
        kc = r.randint(max(1, floors // 3), max(1, floors - 1)); xc = r.uniform(-0.2, 0.25) * W; zc = r.uniform(-0.2, 0.25) * D
        sx_, sz_ = r.choice((-1, 1)), r.choice((-1, 1))
    else:
        sx_ = sz_ = 1
    def gone(x, z, k): return k >= kc and x * sx_ > xc and z * sz_ > zc
    top_k = [floors] * 1
    # interior (dark, set back 0.7 m: reads as deep window openings)
    def core(y0, y1, x0, x1, z0, z1):
        P.box("i", ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), ((x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2))
    iw, idp = W / 2 - 0.7, D / 2 - 0.7
    kc_ = min(kc, floors)
    core(0, kc_ * FH, -iw, iw, -idp, idp)
    if kc < floors:                                                       # L-shaped interior above the collapse
        xa = xc * sx_; za = zc * sz_
        x_lo, x_hi = (-iw, xa) if sx_ > 0 else (xa, iw)
        core(kc * FH, H, x_lo, x_hi, -idp, idp)
        x_lo2, x_hi2 = (xa, iw) if sx_ > 0 else (-iw, xa)
        z_lo, z_hi = (-idp, za) if sz_ > 0 else (za, idp)
        core(kc * FH, H, x_lo2, x_hi2, z_lo, z_hi)
    # floor slabs with a projecting edge (the strongest "real building" cue)
    lip = {"block": 0.25, "office": 0.45, "brutal": 0.6, "tower": 0.35}[style]
    for k in range(1, floors + 1):
        y = k * FH; t = 0.32
        if k > kc or (k == kc and kc <= floors):
            xa = xc * sx_; za = zc * sz_
            x_lo, x_hi = (-W / 2 - lip, xa) if sx_ > 0 else (xa, W / 2 + lip)
            P.box("c", ((x_lo + x_hi) / 2, y, 0), ((x_hi - x_lo) / 2, t / 2, D / 2 + lip))
            x_lo2, x_hi2 = (xa, W / 2 + lip) if sx_ > 0 else (-W / 2 - lip, xa)
            z_lo, z_hi = (-D / 2 - lip, za) if sz_ > 0 else (za, D / 2 + lip)
            P.box("c", ((x_lo2 + x_hi2) / 2, y, (z_lo + z_hi) / 2), ((x_hi2 - x_lo2) / 2, t / 2, (z_hi - z_lo) / 2))
        else:
            P.box("c", (0, y, 0), (W / 2 + lip, t / 2, D / 2 + lip))
    # facades: 4 sides, each split in bays
    bal_sides = set()
    if style == "block": bal_sides = {r.choice((0, 2))} | ({1} if r.random() < 0.3 else set())
    for side in range(4):
        L = W if side in (0, 2) else D
        nb = max(1, int(L / bay)); bw = L / nb
        sgn = 1 if side in (0, 1) else -1
        def at(u, out):                       # u along side (-L/2..L/2), out = distance outside the wall -> (x, z)
            if side in (0, 2): return u, sgn * (D / 2 + out)
            return sgn * (W / 2 + out), u
        def hb(hu, hy, ho): return (hu, hy, ho) if side in (0, 2) else (ho, hy, hu)
        # columns / fins over the full height (broken where the corner collapsed)
        fin = {"block": 0.15, "office": 0.35, "brutal": 1.1, "tower": 0.4}[style]
        fw = {"block": 0.25, "office": 0.2, "brutal": 0.45, "tower": 0.3}[style]
        for b in range(nb + 1):
            u = -L / 2 + b * bw
            x, z = at(u, fin / 2 - 0.05)
            hh = H
            if gone(x, z, floors):
                hh = kc * FH + r.uniform(-1.5, 2.5)
            if style == "block" and 0 < b < nb and r.random() < 0.5: continue
            P.box("c", (x, hh / 2, z), hb(fw / 2, hh / 2, fin / 2), tile=2.0)
        for k in range(floors):
            y0 = k * FH
            run = None
            for b in range(nb + 1):
                u = -L / 2 + (b + 0.5) * bw
                x, z = at(u, 0)
                ok = b < nb and not gone(x, z, k) and r.random() > 0.06
                if ok and run is None: run = b
                if not ok and run is not None:                                      # spandrel panel for bays run..b-1
                    u0, u1 = -L / 2 + run * bw, -L / 2 + b * bw
                    sh = {"block": 1.0, "office": 1.1, "brutal": 1.3, "tower": 0.9}[style]
                    x, z = at((u0 + u1) / 2, 0.02)
                    P.box("p", (x, y0 + 0.2 + sh / 2, z), hb((u1 - u0) / 2, sh / 2, 0.14), tile=3.0)
                    run = None
            # balconies, AC units, boarded windows
            for b in range(nb):
                u = -L / 2 + (b + 0.5) * bw
                x, z = at(u, 0)
                if gone(x, z, k) or k == 0: continue
                if side in bal_sides and r.random() < 0.75:
                    dp = r.uniform(1.1, 1.6)
                    if r.random() < 0.1:                                             # a balcony torn half off
                        bx, bz = at(u, dp / 2)
                        P.box("c", (bx, y0 + 0.1 - 0.6, bz), hb(bw / 2 - 0.15, 0.1, dp / 2), R=_rot(r.uniform(15, 35) * (1 if side in (0, 1) else -1), 0, 0) if side in (0, 2) else _rot(0, 0, r.uniform(15, 35)), tile=3.0)
                        continue
                    bx, bz = at(u, dp / 2); P.box("c", (bx, y0 + 0.1, bz), hb(bw / 2 - 0.1, 0.1, dp / 2), tile=3.0)
                    fx, fz = at(u, dp - 0.06)
                    if r.random() < 0.6: P.box("p", (fx, y0 + 0.6, fz), hb(bw / 2 - 0.1, 0.5, 0.06), tile=2.0)          # solid parapet
                    else:
                        P.box("m", (fx, y0 + 1.15, fz), hb(bw / 2 - 0.1, 0.03, 0.03))                                    # railing
                        for q in range(int(bw / 0.6)):
                            qx, qz = at(u - bw / 2 + 0.3 + q * 0.6, dp - 0.06)
                            P.box("m", (qx, y0 + 0.6, qz), hb(0.015, 0.5, 0.015))
                    if r.random() < 0.3:                                                                                # junk on the balcony
                        jx, jz = at(u + r.uniform(-bw / 3, bw / 3), dp / 2)
                        P.box("p", (jx, y0 + 0.5, jz), hb(r.uniform(0.2, 0.5), r.uniform(0.2, 0.4), r.uniform(0.2, 0.4)), tile=1.0)
                if style != "brutal" and r.random() < 0.55:                                                               # window frame: mullion + transom
                    wx, wz = at(u, -0.62)
                    P.box("m", (wx, y0 + 2.2, wz), hb(0.035, 0.95, 0.04))
                    P.box("m", (wx, y0 + 2.45, wz), hb(bw / 2 - 0.1, 0.035, 0.04))
                if r.random() < 0.08:                                                                                    # AC unit under a window
                    ax, az = at(u + r.uniform(-bw / 4, bw / 4), 0.3)
                    P.box("m", (ax, y0 + 0.8, az), hb(0.45, 0.32, 0.3))
                elif r.random() < 0.04:                                                                                  # boarded-up window
                    ax, az = at(u, -0.35)
                    P.box("p", (ax, y0 + 2.0, az), hb(bw / 2 - 0.2, 0.75, 0.04), tile=1.5)
        if r.random() < 0.5:                                                                                             # drain pipe
            x, z = at(r.uniform(-L / 2, L / 2), 0.2); P.box("m", (x, H / 2, z), hb(0.08, H / 2, 0.08))
    # roof (= the lowest point once hung upside down): parapet, stair house, water tank, antennas, AC
    roof_ok = lambda x, z: not gone(x, z, floors)
    for (cx_, cz_, hx, hz) in ((0, D / 2, W / 2, 0.15), (0, -D / 2, W / 2, 0.15), (W / 2, 0, 0.15, D / 2), (-W / 2, 0, 0.15, D / 2)):
        if roof_ok(cx_ * 0.9, cz_ * 0.9) or kc > floors: P.box("p", (cx_, H + 0.6, cz_), (hx, 0.6, hz), tile=2.0)
    for _ in range(r.randint(1, 4)):
        x, z = r.uniform(-W / 3, W / 3), r.uniform(-D / 3, D / 3)
        if not roof_ok(x, z): continue
        kind = r.random()
        if kind < 0.35: P.box("c", (x, H + 1.5, z), (r.uniform(1.5, 3), 1.5, r.uniform(1.5, 3)))
        elif kind < 0.6:
            for lx in (-0.8, 0.8):
                for lz in (-0.8, 0.8): P.box("m", (x + lx, H + 0.8, z + lz), (0.07, 0.8, 0.07))
            P.box("m", (x, H + 2.4, z), (1.1, 0.8, 1.1))
        elif kind < 0.8:
            for q in range(r.randint(1, 3)): P.box("m", (x + q * 0.6, H + r.uniform(2, 5), z), (0.04, r.uniform(2, 5), 0.04))
        else: P.box("m", (x, H + 0.5, z), (0.7, 0.5, 0.5))
    # the collapse: hanging slabs, snapped columns, rebar, rubble on the break
    if kc <= floors:
        ex, ez = xc * sx_, zc * sz_
        for k in range(kc, floors + 1):
            if r.random() < 0.55:
                y = k * FH; Ls = r.uniform(2, 6)
                ang = r.uniform(20, 70)
                if r.random() < 0.5:
                    c = (ex + sx_ * Ls / 2 * math.cos(math.radians(ang)), y - sx_ * 0 - Ls / 2 * math.sin(math.radians(ang)), r.uniform(-D / 2, D / 2) * 0.8)
                    P.box("c", c, (Ls / 2, 0.16, r.uniform(1.5, 4)), R=_rot(0, 0, -ang * sx_), tile=3.0)
                else:
                    c = (r.uniform(-W / 2, W / 2) * 0.8, y - Ls / 2 * math.sin(math.radians(ang)), ez + sz_ * Ls / 2 * math.cos(math.radians(ang)))
                    P.box("c", c, (r.uniform(1.5, 4), 0.16, Ls / 2), R=_rot(ang * sz_, 0, 0), tile=3.0)
            for q in range(r.randint(3, 9)):                                       # rebar out of the slab edges
                l2 = r.uniform(0.6, 2.2)
                if r.random() < 0.5: px, pz = ex + sx_ * l2 / 2, r.uniform(-D / 2, D / 2)
                else: px, pz = r.uniform(-W / 2, W / 2), ez + sz_ * l2 / 2
                if not (abs(px) <= W / 2 + 1 and abs(pz) <= D / 2 + 1): continue
                P.box("m", (px, k * FH + r.uniform(-0.2, 0.2), pz), (l2 / 2 if abs(px - ex) < l2 else 0.02, 0.02, l2 / 2 if abs(px - ex) >= l2 else 0.02),
                      R=_rot(r.uniform(-25, 25), r.uniform(-20, 20), r.uniform(-25, 25)))
        for q in range(r.randint(4, 10)):
            P.box("p", (ex + sx_ * r.uniform(0, W / 3), kc * FH + r.uniform(0.2, 1.5), ez + sz_ * r.uniform(0, D / 3)),
                  (r.uniform(0.4, 1.5), r.uniform(0.2, 0.7), r.uniform(0.4, 1.5)), R=_rot(r.uniform(-30, 30), r.uniform(0, 90), r.uniform(-30, 30)), tile=1.5)
    return P, H

def setback_tower(seed, W, D, floors):
    """tall ruin: 2-3 stacked sections, each narrower; the top section broken"""
    r = random.Random(seed); P = Parts(); y = 0.0
    secs = r.randint(2, 3); left = floors
    for s in range(secs):
        f = left if s == secs - 1 else int(left * r.uniform(0.45, 0.65)); left -= f
        part, h = building(seed * 7 + s, r.choice(("office", "tower", "brutal")), W, D, max(2, f), "corner" if s == secs - 1 else "none")
        for k, g in part.g.items():
            off = len(P.g[k].P)
            P.g[k].P += [Gf.Vec3f(p[0], p[1] + y, p[2]) for p in g.P]; P.g[k].UV += g.UV; P.g[k].C += g.C; P.g[k].I += [i + off for i in g.I]
        y += h; W *= r.uniform(0.7, 0.88); D *= r.uniform(0.7, 0.88)
    return P, y

# ----------------------------------------------------------------------- prototypes + one GPU instancer for all of them
INST = A + "/Real/Buildings"
inst = UsdGeom.PointInstancer.Define(stage, INST)
UsdGeom.Scope.Define(stage, INST + "/Protos")
protos, proto_info = [], []
def add_proto(name, P, W, D, H):
    UsdGeom.Xform.Define(stage, INST + "/Protos/" + name)
    for k, g in P.g.items():
        if g.C: g.write(INST + "/Protos/" + name + "/" + k, MATS[k])
    protos.append(INST + "/Protos/" + name); proto_info.append((W, D, H))
LOW = []
for s in range(24):
    st = ("block", "block", "office", "brutal")[s % 4]
    W, D = RZ.uniform(14, 42), RZ.uniform(12, 30)
    floors = RZ.randint(2, 9)
    P, H = building(500 + s, st, W, D, floors, "corner" if RZ.random() < 0.45 else "none")
    add_proto("Low%02d" % s, P, W, D, H); LOW.append(len(protos) - 1)
TALL = []
for s in range(8):
    W, D = RZ.uniform(16, 30), RZ.uniform(14, 26)
    P, H = setback_tower(900 + s, W, D, RZ.randint(28, 62))
    add_proto("Tall%02d" % s, P, W, D, H); TALL.append(len(protos) - 1)
inst.CreatePrototypesRel().SetTargets([Sdf.Path(p) for p in protos])

idx, pos, ori, scl = [], [], [], []
def place(pi, x, y, z, yaw, tilt=(0.0, 0.0), sc=(1, 1, 1)):
    M = Gf.Matrix4d().SetRotate(Gf.Rotation(Gf.Vec3d(1, 0, 0), 180)) \
        * Gf.Matrix4d().SetRotate(Gf.Rotation(Gf.Vec3d(1, 0, 0), tilt[0])) \
        * Gf.Matrix4d().SetRotate(Gf.Rotation(Gf.Vec3d(0, 0, 1), tilt[1])) \
        * Gf.Matrix4d().SetRotate(Gf.Rotation(Gf.Vec3d(0, 1, 0), yaw))           # row vectors: flip first, then tilt, then yaw
    q = M.ExtractRotationQuat()
    idx.append(pi); pos.append(Gf.Vec3f(x, y, z)); ori.append(Gf.Quath(q.GetReal(), Gf.Vec3h(q.GetImaginary()))); scl.append(Gf.Vec3f(*sc))
    if pi in TALL:                                            # remember tall ones as obstacles (for flight paths)
        ax_ = M.GetRow(1); W_, D_, H_ = proto_info[pi]
        OBST.append(((x, y, z), (ax_[0], ax_[1], ax_[2]), H_, max(W_, D_) * 0.75 + 25))
# low-rise city hanging from the ceiling all around (replaces the plain boxes)
for i in range(-26, 27):
    for j in range(-26, 27):
        x, z = CX + i * 52 + RZ.uniform(-8, 8), CZ + j * 52 + RZ.uniform(-8, 8)
        d = math.hypot(x - CX, z - CZ)
        if d < 380 or d > 1450 or not _free(x, z, 30) or RZ.random() < 0.18: continue
        for b in range(RZ.randint(1, 2)):
            s_ = RZ.uniform(0.9, 1.1)
            place(RZ.choice(LOW), x + RZ.uniform(-10, 10), CEIL - RZ.uniform(0, 0.6), z + RZ.uniform(-10, 10),
                  RZ.choice((0, 90, 180, 270)) + RZ.uniform(-3, 3), (RZ.uniform(-1.5, 1.5), RZ.uniform(-1.5, 1.5)), (s_, RZ.uniform(0.9, 1.15), s_))
# the big leaning broken towers (replaces the old box ruins)
n_t = 0
for i in range(80):
    if n_t >= 26: break
    ang = RZ.uniform(0, 2 * math.pi); dist = RZ.uniform(470, 1350)
    x, z = PX + math.cos(ang) * dist, PZ + math.sin(ang) * dist
    if 40 < x < 1020 and -420 < z < 420: continue
    lean = RZ.uniform(10, 34)
    place(RZ.choice(TALL), x, CEIL + RZ.uniform(10, 40), z, RZ.uniform(0, 360),
          (RZ.choice((-1, 1)) * lean * RZ.uniform(0.3, 1.0), RZ.choice((-1, 1)) * lean * RZ.uniform(0.3, 1.0)))
    n_t += 1
inst.CreateProtoIndicesAttr(Vt.IntArray(idx)); inst.CreatePositionsAttr(Vt.Vec3fArray(pos))
inst.CreateOrientationsAttr(Vt.QuathArray(ori)); inst.CreateScalesAttr(Vt.Vec3fArray(scl))

# ======================================================================= 3) dress the walls of the existing hanging city
def dress_city():
    P = Parts(); r = random.Random(42); boxes = 0
    for path in ("/World/HangingCity/Towers", "/World/HangingCity/TowersDark"):
        f = _faces(path)
        if f is None: continue
        a, u, v, n, ar = f
        for i in range(len(a)):
            if abs(n[i][1]) > 0.2 or ar[i] < 40: continue
            U, V = u[i], v[i]
            if abs(U[1]) > abs(V[1]): U, V = V, U                                   # U horizontal, V vertical
            Lh, Lv = float(np.linalg.norm(U)), float(np.linalg.norm(V))
            if Lh < 4 or Lv < 6: continue
            hu, vu, nn = U / Lh, V / Lv, n[i]
            o = a[i]
            if vu[1] < 0: o = o + V; vu = -vu
            R = (tuple(hu), tuple(vu), tuple(nn))
            def pt(s, t, out): p = o + U * s + vu * t + nn * out; return (float(p[0]), float(p[1]), float(p[2]))
            fh = 3.4 if r.random() < 0.5 else 3.0
            for k in range(1, int(Lv / fh)):                                          # floor ledges every storey
                if r.random() < 0.08: continue
                P.box("c", pt(0.5, k * fh, 0.22), (Lh / 2 + 0.2, 0.14, 0.22), R=R, tile=3.0); boxes += 1
            npil = int(Lh / r.uniform(5, 8))
            for q in range(1, npil):                                                   # pilasters
                P.box("c", pt(q / npil, Lv / 2, 0.15), (0.22, Lv / 2, 0.15), R=R, tile=2.0); boxes += 1
            for k in range(1, int(Lv / fh)):                                          # balconies and AC units
                for q in range(int(Lh / 4)):
                    rv = r.random()
                    s = (q + 0.5) / max(1, int(Lh / 4))
                    if rv < 0.07:
                        P.box("c", pt(s, k * fh, 0.7), (1.4, 0.1, 0.7), R=R, tile=2.0)
                        P.box("p", pt(s, k * fh + 0.5, 1.35), (1.4, 0.45, 0.05), R=R, tile=2.0); boxes += 2
                    elif rv < 0.12:
                        P.box("m", pt(s, k * fh - 1.2, 0.28), (0.45, 0.3, 0.28), R=R); boxes += 1
            if r.random() < 0.4:
                P.box("m", pt(r.random(), Lv / 2, 0.12), (0.07, Lv / 2, 0.07), R=R); boxes += 1
    UsdGeom.Xform.Define(stage, A + "/Real/CityDressing")
    for k, g in P.g.items():
        if g.C: g.write(A + "/Real/CityDressing/" + k, MATS[k])
    return boxes
n_dress = 0    # (wall dressing replaced by the full rebuild below)

# ======================================================================= 4) rebuild the hanging city towers as real buildings
# Every box of /World/HangingCity/Towers and /TowersDark (955 boxes = tower sections, stacked as setbacks) is replaced by
# real storeys at exactly the same size and place: slab edges, columns, spandrels, deep dark windows, frames, balconies,
# AC units; the last storeys of each tower are a torn-open concrete skeleton. Storeys are GPU instances of a few hundred
# storey prototypes, scaled to fit each box. The original box meshes are hidden (atmo_off() shows them again).
def storey(W, D, style, kind, seed):
    """one storey standing on y=0 (its floor slab) up to FH. kind: 'a'/'b'/'c' intact variants, 'x'/'y' torn open, 'cap' roof/terrace"""
    r = random.Random(seed); P = Parts()
    lip = {"office": 0.4, "brutal": 0.65, "resid": 0.25}[style]
    bay = {"office": 1.9, "brutal": 4.2, "resid": 3.3}[style]
    if kind == "cap":
        P.box("c", (0, 0, 0), (W / 2 + lip, 0.18, D / 2 + lip))
        for (cx_, cz_, hx, hz) in ((0, D / 2, W / 2, 0.14), (0, -D / 2, W / 2, 0.14), (W / 2, 0, 0.14, D / 2), (-W / 2, 0, 0.14, D / 2)):
            P.box("p", (cx_, 0.7, cz_), (hx, 0.55, hz), tile=2.0)
        for _ in range(r.randint(2, 5)):
            x, z = r.uniform(-W / 3, W / 3), r.uniform(-D / 3, D / 3); k = r.random()
            if k < 0.3: P.box("c", (x, 1.6, z), (r.uniform(1.2, 2.6), 1.45, r.uniform(1.2, 2.6)))
            elif k < 0.55:
                for lx in (-0.8, 0.8):
                    for lz in (-0.8, 0.8): P.box("m", (x + lx, 0.9, z + lz), (0.07, 0.75, 0.07))
                P.box("m", (x, 2.4, z), (1.1, 0.8, 1.1))
            elif k < 0.8: P.box("m", (x, 0.6, z), (r.uniform(0.6, 1.4), 0.45, r.uniform(0.4, 0.8)))
            else:
                for q in range(r.randint(1, 3)): P.box("m", (x + q * 0.5, 2.5, z), (0.04, 2.3, 0.04))
        return P
    torn = kind in ("x", "y")
    # floor slab (torn storeys: only part of it is left, the rest broken off with rebar)
    if torn:
        fx, fz = r.uniform(0.35, 0.8), r.uniform(0.35, 0.8)
        sx, sz = r.choice((-1, 1)), r.choice((-1, 1))
        w2, d2 = W * fx, D * fz
        P.box("c", (sx * (W - w2) / 2, 0, 0), (w2 / 2, 0.16, D / 2))
        P.box("c", (-sx * w2 / 2, 0, sz * (D - d2) / 2), ((W - w2) / 2, 0.16, d2 / 2))
        for q in range(r.randint(6, 16)):
            l2 = r.uniform(0.5, 2.0)
            if r.random() < 0.5: px, pz = sx * (W / 2 - w2) - sx * l2 / 2 * 0 , r.uniform(-D / 2, D / 2)
            else: px, pz = r.uniform(-W / 2, W / 2), sz * (D / 2 - d2)
            P.box("m", (px, r.uniform(-0.1, 0.1), pz), (l2 / 2, 0.02, 0.02), R=_rot(r.uniform(-30, 30), r.uniform(0, 180), r.uniform(-30, 30)))
        if r.random() < 0.6:                                                    # a slab piece hanging off the break
            L_ = r.uniform(2, 5); ang = r.uniform(25, 70)
            P.box("c", (sx * (W / 2 - w2) * 0.5, -L_ / 2 * math.sin(math.radians(ang)), r.uniform(-D / 3, D / 3)),
                  (L_ / 2, 0.15, r.uniform(1.2, 3)), R=_rot(0, 0, ang * (1 if r.random() < 0.5 else -1)), tile=3.0)
        for q in range(r.randint(3, 8)):                                         # rubble lying on the slab
            P.box("p", (r.uniform(-W / 3, W / 3), 0.4, r.uniform(-D / 3, D / 3)), (r.uniform(0.3, 1.2), r.uniform(0.15, 0.5), r.uniform(0.3, 1.2)),
                  R=_rot(r.uniform(-25, 25), r.uniform(0, 90), r.uniform(-25, 25)), tile=1.5)
    else:
        P.box("c", (0, 0, 0), (W / 2 + lip, 0.16, D / 2 + lip))
        P.box("i", (0, FH / 2, 0), (W / 2 - 0.7, FH / 2 - 0.1, D / 2 - 0.7))         # dark rooms behind glass
    fin = {"office": 0.35, "brutal": 1.0, "resid": 0.15}[style]
    fw = {"office": 0.2, "brutal": 0.45, "resid": 0.28}[style]
    bal_side = r.choice((0, 2)) if style == "resid" else -1
    for side in range(4):
        L = W if side in (0, 2) else D
        nb = max(2, int(L / bay)); bw = L / nb
        sgn = 1 if side in (0, 1) else -1
        def at(u, out):
            if side in (0, 2): return u, sgn * (D / 2 + out)
            return sgn * (W / 2 + out), u
        def hb(hu, hy, ho): return (hu, hy, ho) if side in (0, 2) else (ho, hy, hu)
        for b in range(nb + 1):                                                  # columns / fins
            if torn and r.random() < 0.45:
                if r.random() < 0.5:                                              # snapped column stub + rebar
                    x, z = at(-L / 2 + b * bw, fin / 2 - 0.05); h_ = r.uniform(0.4, 1.8)
                    P.box("c", (x, h_ / 2, z), hb(fw / 2, h_ / 2, fin / 2), tile=2.0)
                    P.box("m", (x, h_ + 0.5, z), (0.02, 0.5, 0.02), R=_rot(r.uniform(-20, 20), 0, r.uniform(-20, 20)))
                continue
            if style == "resid" and 0 < b < nb and r.random() < 0.5: continue
            x, z = at(-L / 2 + b * bw, fin / 2 - 0.05)
            P.box("c", (x, FH / 2, z), hb(fw / 2, FH / 2, fin / 2), tile=2.0)
        if torn: continue
        run = None                                                               # spandrel panels, some missing
        for b in range(nb + 1):
            ok = b < nb and r.random() > (0.05 if kind == "a" else 0.12)
            if ok and run is None: run = b
            if not ok and run is not None:
                u0, u1 = -L / 2 + run * bw, -L / 2 + b * bw
                sh = {"office": 1.05, "brutal": 1.3, "resid": 1.0}[style]
                x, z = at((u0 + u1) / 2, 0.02)
                P.box("p", (x, 0.2 + sh / 2, z), hb((u1 - u0) / 2, sh / 2, 0.13), tile=3.0)
                run = None
        for b in range(nb):
            u = -L / 2 + (b + 0.5) * bw
            if side == bal_side and r.random() < 0.75:                           # balcony
                dp = r.uniform(1.1, 1.5)
                bx, bz = at(u, dp / 2); P.box("c", (bx, 0.1, bz), hb(bw / 2 - 0.1, 0.1, dp / 2), tile=3.0)
                fx_, fz_ = at(u, dp - 0.06)
                if r.random() < 0.6: P.box("p", (fx_, 0.6, fz_), hb(bw / 2 - 0.1, 0.5, 0.06), tile=2.0)
                else:
                    P.box("m", (fx_, 1.12, fz_), hb(bw / 2 - 0.1, 0.03, 0.03))
                    for q in range(int(bw / 0.6)):
                        qx, qz = at(u - bw / 2 + 0.3 + q * 0.6, dp - 0.06); P.box("m", (qx, 0.6, qz), hb(0.015, 0.5, 0.015))
                continue
            if style != "brutal" and r.random() < 0.6:                            # window frame
                wx, wz = at(u, -0.62)
                P.box("m", (wx, 2.15, wz), hb(0.035, 0.9, 0.04)); P.box("m", (wx, 2.4, wz), hb(bw / 2 - 0.08, 0.035, 0.04))
            rv = r.random()
            if rv < 0.07:
                ax, az = at(u + r.uniform(-bw / 4, bw / 4), 0.3); P.box("m", (ax, 0.75, az), hb(0.45, 0.3, 0.28))
            elif rv < 0.1:
                ax, az = at(u, -0.4); P.box("p", (ax, 2.0, az), hb(bw / 2 - 0.15, 0.75, 0.04), tile=1.5)       # boarded up
    return P

def rebuild_city():
    T = Usd.TimeCode.Default()
    boxes = []
    for path, styles in (("/World/HangingCity/Towers", ("office", "office", "resid")), ("/World/HangingCity/TowersDark", ("brutal",))):
        p = stage.GetPrimAtPath(path)
        if not p: continue
        pts = np.array(UsdGeom.Mesh(p).GetPointsAttr().Get(), float)
        idx = np.array(UsdGeom.Mesh(p).GetFaceVertexIndicesAttr().Get())
        M = np.array(UsdGeom.Xformable(p).ComputeLocalToWorldTransform(T) * WORLD_INV)
        P_ = pts @ M[:3, :3] + M[3, :3]
        if len(idx) % 24: print("Realism: unexpected box layout in", path); continue
        B = P_[idx].reshape(-1, 24, 3)
        for lo, hi in zip(B.min(1), B.max(1)):
            boxes.append((lo, hi, styles))
            CITY_TOWERS.append((tuple(lo), tuple(hi)))
        UsdGeom.Imageable(p).MakeInvisible()                                    # hide the plain boxes (in this layer)
    if not boxes: return 0
    WB, DB = (11.0, 15.0, 19.0, 23.0), (10.0, 14.0, 18.0, 22.0)
    KINDS = ("a", "b", "c", "x", "y", "cap")
    base = INST + "_City"
    ci = UsdGeom.PointInstancer.Define(stage, base); UsdGeom.Scope.Define(stage, base + "/Protos")
    pmap, plist = {}, []
    def proto(wb, db, st, kd):
        key = (wb, db, st, kd)
        if key not in pmap:
            name = "S_%d_%d_%s_%s" % (wb, db, st, kd)
            part = storey(wb, db, st, kd, zlib.crc32(name.encode()))
            UsdGeom.Xform.Define(stage, base + "/Protos/" + name)
            for k, g in part.g.items():
                if g.C: g.write(base + "/Protos/" + name + "/" + k, MATS[k])
            pmap[key] = len(plist); plist.append(base + "/Protos/" + name)
        return pmap[key]
    r = random.Random(955)
    idx_, pos_, ori_, scl_ = [], [], [], []
    def q_of(yaw):
        M = Gf.Matrix4d().SetRotate(Gf.Rotation(Gf.Vec3d(1, 0, 0), 180)) * Gf.Matrix4d().SetRotate(Gf.Rotation(Gf.Vec3d(0, 1, 0), yaw))
        q = M.ExtractRotationQuat(); return Gf.Quath(q.GetReal(), Gf.Vec3h(q.GetImaginary()))
    Q0, Q1 = q_of(0), q_of(180)
    tops = [(hi[1], lo, hi) for lo, hi, _ in boxes]
    for lo, hi, styles in boxes:
        W, D, H = hi[0] - lo[0], hi[2] - lo[2], hi[1] - lo[1]
        if W < 1 or D < 1 or H < 1: continue
        cx, cz = (lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2
        wb = min(WB, key=lambda v: abs(v - W)); db = min(DB, key=lambda v: abs(v - D))
        st = r.choice(styles)
        n = max(1, int(round(H / FH))); fh = H / n
        # is another section hanging below this one? (then this end is a terrace, not a broken end)
        below = any(abs(t[0] - lo[1]) < 0.3 and t[1][0] < hi[0] and t[2][0] > lo[0] and t[1][2] < hi[2] and t[2][2] > lo[2] for t in tops)
        n_torn = 0 if below else min(n, r.choice((1, 2, 2, 3)))
        # towers sag and bend as they hang: offset grows with depth below the ceiling, smooth over the city
        dvx = math.sin(cx * 0.013 + cz * 0.007) * 3.2; dvz = math.cos(cz * 0.011 - cx * 0.005) * 3.2
        base_yaw = 180 if r.random() < 0.5 else 0
        for k in range(n):
            if k >= n - n_torn: kd = "x" if r.random() < 0.5 else "y"
            elif k > 1 and r.random() < 0.05: kd = "y"                             # a blown-out storey mid-tower
            else: kd = r.choice(("a", "a", "b", "c"))
            y = hi[1] - k * fh
            dep = max(0.0, (CEIL - y) / 100.0) ** 2
            px, pz = cx + dvx * dep + r.uniform(-0.12, 0.12), cz + dvz * dep + r.uniform(-0.12, 0.12)
            idx_.append(proto(wb, db, st, kd)); pos_.append(Gf.Vec3f(px, y, pz))
            ori_.append(q_of(base_yaw + r.uniform(-0.7, 0.7) * (1 + 2 * dep))); scl_.append(Gf.Vec3f(W / wb, fh / FH, D / db))
        if below:                                                                 # terrace / roof slab at the setback
            dep = max(0.0, (CEIL - lo[1]) / 100.0) ** 2
            idx_.append(proto(wb, db, st, "cap")); pos_.append(Gf.Vec3f(cx + dvx * dep, lo[1], cz + dvz * dep)); ori_.append(Q0); scl_.append(Gf.Vec3f(W / wb, 1, D / db))
    ci.CreatePrototypesRel().SetTargets([Sdf.Path(p) for p in plist])
    ci.CreateProtoIndicesAttr(Vt.IntArray(idx_)); ci.CreatePositionsAttr(Vt.Vec3fArray(pos_))
    ci.CreateOrientationsAttr(Vt.QuathArray(ori_)); ci.CreateScalesAttr(Vt.Vec3fArray(scl_))
    print("Realism: hanging city rebuilt - %d tower sections, %d storeys, %d storey prototypes" % (len(boxes), len(idx_), len(plist)))
    return len(idx_)
n_city = rebuild_city()

# ======================================================================= 5) second (broken) staircase: turned round, on the opposite side
# BrokenStair_* ran parallel to the main stairs 95 m away; it now climbs the other way, ~140 m away on the other side.
# (an opinion in this layer only: atmo_off() puts it back)
for _p in ("/World/AntiGravityStairs/BrokenStair_Steps", "/World/AntiGravityStairs/BrokenStair_Frost"):
    _pr = stage.GetPrimAtPath(_p)
    if _pr:
        UsdGeom.Xformable(_pr).MakeMatrixXform().Set(Gf.Matrix4d(-1, 0, 0, 0, 0, 1, 0, 0, 0, 0, -1, 0, 100, 0, -42, 1))

# ======================================================================= ground goes in last (needs PLAZA_BOX)
UsdGeom.Xform.Define(stage, A + "/Real/Ground")
gx0, gx1, gz0, gz1 = PLAZA_BOX
ground(gx0, gx1, gz0, gz1).write(A + "/Real/Ground/Plates", M_GND)
bk = Geo(); bk.box(((gx0 + gx1) / 2, CEIL + 3.5, (gz0 + gz1) / 2), ((gx1 - gx0) / 2, 0.5, (gz1 - gz0) / 2), tile=20.0)
bk.write(A + "/Real/Ground/Backing", M_INT)                                        # dark void seen through the holes
print("Realism: %d prototypes, %d building instances, %d city dressing pieces" % (len(protos), len(idx), n_dress))
