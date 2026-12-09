# THE ESCAPE - traffic for the Upside Down: futuristic hover cars driving upside down on the hanging avenue,
# flying cars in two sky lanes around the hanging city, VTOL transports and cargo haulers cruising between the
# megastructures. Everything is animated on the timeline (0-1440, 60 s, loops) - press Play.
# All vehicles are GPU instances of a few procedural models (lofted bodies, canopies, light strips, glowing fans).
# Run from upside_atmosphere.py (needs: stage, A, CEIL, CX, CZ, PX, PZ, OBST, _bind ...).
import math, random
from pxr import Usd, UsdGeom, UsdShade, Sdf, Gf, Vt

RT = random.Random(2077)
TR = A + "/Traffic"
UsdGeom.Xform.Define(stage, TR)
FRAMES, STEP = 1440, 2                    # timeline length (24 fps -> 60 s), sample every 2 frames
try:                                      # make sure the timeline is long enough and loops
    import omni.timeline
    _tl = omni.timeline.get_timeline_interface(); _tl.set_end_time(FRAMES / 24.0); _tl.set_looping(True)
except Exception as e:
    print("Traffic: timeline not set ->", e)

# ----------------------------------------------------------------------- materials
def _mm(name, color, rough=0.35, metal=0.0, emis=None):
    mp = LOOK + "/" + name
    m = UsdShade.Material.Define(stage, mp)
    p = UsdShade.Shader.Define(stage, mp + "/pbr"); p.CreateIdAttr("UsdPreviewSurface")
    p.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color))
    p.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(rough)
    p.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(metal)
    if emis: p.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*emis))
    p.CreateOutput("surface", Sdf.ValueTypeNames.Token)
    m.CreateSurfaceOutput().ConnectToSource(p.ConnectableAPI(), "surface")
    return m
PAINTS = {"graphite": _mm("M_PaintGraphite", (0.06, 0.062, 0.066), 0.28, 0.85),
          "silver": _mm("M_PaintSilver", (0.55, 0.56, 0.58), 0.25, 0.95),
          "pearl": _mm("M_PaintPearl", (0.72, 0.72, 0.70), 0.32, 0.3),
          "black": _mm("M_PaintBlack", (0.015, 0.015, 0.017), 0.18, 0.6)}
M_GLASS = _mm("M_VehGlass", (0.01, 0.012, 0.015), 0.05, 0.9)
M_TRIM = _mm("M_VehTrim", (0.03, 0.03, 0.03), 0.5, 0.4)
M_HEAD = _mm("M_HeadLight", (1, 1, 1), 0.3, 0.0, (60.0, 62.0, 66.0))
M_TAIL = _mm("M_TailLight", (0.3, 0.0, 0.0), 0.3, 0.0, (55.0, 2.0, 1.5))
M_GLOW = _mm("M_FanGlow", (0.4, 0.9, 1.0), 0.3, 0.0, (10.0, 30.0, 36.0))
M_NAVR = _mm("M_NavRed", (0.3, 0, 0), 0.3, 0.0, (80.0, 2.0, 2.0))
M_NAVW = _mm("M_NavWhite", (1, 1, 1), 0.3, 0.0, (120.0, 120.0, 125.0))

# ----------------------------------------------------------------------- geometry helpers (forward +X, up +Y, right +Z)
def loft(g, secs, n=16, ex=3.2):
    """secs: [(x, halfwidth, y_bottom, y_top)] -> smooth superellipse body"""
    rings = []
    for x, w, y0, y1 in secs:
        cy, hh = (y0 + y1) / 2, (y1 - y0) / 2
        ring = []
        for i in range(n):
            a = 2 * math.pi * i / n
            c, s_ = math.cos(a), math.sin(a)
            ring.append(Gf.Vec3f(x, cy + hh * math.copysign(abs(s_) ** (2 / ex), s_), w * math.copysign(abs(c) ** (2 / ex), c)))
        rings.append(ring)
    for k in range(len(rings) - 1):
        for i in range(n):
            j = (i + 1) % n
            g.quad([rings[k][i], rings[k + 1][i], rings[k + 1][j], rings[k][j]],
                   [Gf.Vec2f(k, i / n), Gf.Vec2f(k + 1, i / n), Gf.Vec2f(k + 1, (i + 1) / n), Gf.Vec2f(k, (i + 1) / n)])
    for rg, x in ((rings[0], secs[0][0]), (rings[-1], secs[-1][0])):        # end caps
        c = Gf.Vec3f(x, sum(p[1] for p in rg) / n, 0)
        for i in range(n):
            g.quad([c, c, rg[i], rg[(i + 1) % n]], [Gf.Vec2f(0, 0)] * 4)
def ring(g, c, r, w, t, axis="y", n=14):
    """a ducted-fan ring made of boxes; axis = direction of thrust"""
    for i in range(n):
        a = 2 * math.pi * i / n
        if axis == "y": p = (c[0] + math.cos(a) * r, c[1], c[2] + math.sin(a) * r); R = _rot(0, -math.degrees(a), 0)
        else: p = (c[0], c[1] + math.cos(a) * r, c[2] + math.sin(a) * r); R = _rot(math.degrees(a), 0, 0)
        hs = (t / 2, w / 2, r * math.pi / n + 0.05) if axis == "y" else (w / 2, t / 2, r * math.pi / n + 0.05)
        g.box(p, hs, R=R, tile=1.0)

class V:
    def __init__(s): s.g = {k: Geo() for k in ("paint", "glass", "trim", "head", "tail", "glow", "navr", "navw")}
MATV = {"glass": M_GLASS, "trim": M_TRIM, "head": M_HEAD, "tail": M_TAIL, "glow": M_GLOW, "navr": M_NAVR, "navw": M_NAVW}

def car(kind):
    v = V(); L = {"sedan": 4.9, "wedge": 4.6, "cab": 5.2, "pod": 3.3}[kind]; h = L / 2
    if kind == "sedan":
        body = [(-h, .62, .38, .74), (-h + .25, .84, .32, .92), (-1.0, .94, .30, 1.02), (.3, .95, .30, 1.06), (1.4, .93, .31, .96), (h - .3, .80, .34, .72), (h, .52, .42, .60)]
        can = [(-1.05, .74, .95, 1.0), (-.6, .82, .96, 1.36), (.55, .82, .96, 1.36), (1.2, .74, .95, 1.0)]
    elif kind == "wedge":
        body = [(-h, .70, .34, .84), (-h + .3, .92, .28, .90), (-.6, .98, .26, .92), (.6, .96, .26, .80), (1.6, .90, .27, .62), (h, .55, .30, .42)]
        can = [(-1.2, .66, .82, .86), (-.7, .72, .84, 1.16), (.4, .70, .78, 1.08), (1.2, .6, .66, .7)]
    elif kind == "cab":
        body = [(-h, .86, .36, 1.72), (-h + .2, .98, .32, 1.86), (1.2, 1.0, .32, 1.86), (2.1, .96, .34, 1.30), (h, .70, .40, .92)]
        can = [(.9, .9, 1.3, 1.82), (1.7, .92, 1.0, 1.6), (2.35, .8, .9, 1.1)]
    else:
        body = [(-h, .66, .40, 1.2), (-h + .3, .86, .32, 1.45), (.5, .88, .32, 1.48), (h - .25, .74, .38, 1.0), (h, .5, .5, .8)]
        can = [(-.4, .8, 1.1, 1.52), (.6, .82, 1.0, 1.46), (1.35, .7, .7, 1.05)]
    loft(v.g["paint"], body); loft(v.g["glass"], can, n=12)
    v.g["head"].box((h - 0.02, body[-1][2] + 0.2, 0), (0.04, 0.03, body[-1][1] * 0.95))                  # light bar front
    v.g["tail"].box((-h + 0.02, body[0][3] - 0.12, 0), (0.04, 0.035, body[0][1] * 1.02))                 # light bar rear
    for sx in (-1, 1):                                                                                  # hover pads underneath
        for sz in (-1, 1):
            v.g["glow"].box((sx * L * 0.3, 0.27, sz * 0.62), (0.32, 0.02, 0.2))
            v.g["trim"].box((sx * L * 0.3, 0.31, sz * 0.62), (0.38, 0.04, 0.26))
    v.g["trim"].box((0, 0.33, 0), (L * 0.42, 0.03, 0.9))                                                 # dark under-tray
    return v

def skycar():
    v = car("sedan")
    for sz in (-1, 1):
        for sx in (-1.6, 1.6):
            ring(v.g["trim"], (sx, 0.6, sz * 1.55), 0.55, 0.32, 0.1)
            ring(v.g["glow"], (sx, 0.6, sz * 1.55), 0.47, 0.06, 0.04, n=12)
            v.g["trim"].box((sx, 0.6, sz * 1.1), (0.08, 0.05, 0.3))
    return v

def vtol():
    v = V()
    loft(v.g["paint"], [(-11, .5, 1.4, 2.6), (-9, 1.1, .9, 3.0), (-3, 1.9, .5, 3.4), (3, 2.0, .5, 3.5), (7, 1.7, .7, 3.0), (10, 1.0, 1.1, 2.3), (11.2, .4, 1.6, 2.0)])
    loft(v.g["glass"], [(6.0, 1.3, 2.4, 2.6), (7.4, 1.4, 2.2, 3.3), (9.2, 1.0, 1.6, 2.7), (10.3, .6, 1.6, 1.9)], n=12)
    v.g["paint"].box((-1, 1.8, 0), (2.4, 0.18, 6.2))                                                    # stub wings
    for sx in (-5.5, 3.0):
        for sz in (-1, 1):
            c = (sx, 1.9, sz * 6.8)
            ring(v.g["trim"], c, 2.3, 0.9, 0.25, n=18); ring(v.g["glow"], c, 2.05, 0.15, 0.08, n=16)
            v.g["trim"].box(c, (0.08, 0.1, 2.1)); v.g["trim"].box(c, (2.1, 0.1, 0.08))
    v.g["paint"].box((-10.2, 3.8, 0), (0.9, 1.2, 0.12), R=_rot(0, 0, -20))                              # tail fin
    for sz in (-1, 1): v.g["paint"].box((-10.4, 2.6, sz * 1.6), (0.8, 0.1, 1.2), R=_rot(sz * 15, 0, 0))
    v.g["navr"].box((-1, 1.8, -6.25), (0.15, 0.15, 0.1)); v.g["glow"].box((-1, 1.8, 6.25), (0.15, 0.15, 0.1))
    v.g["navw"].box((-10.5, 5.0, 0), (0.12, 0.12, 0.12)); v.g["head"].box((10.9, 1.5, 0), (0.05, 0.08, 0.6))
    v.g["tail"].box((-11.05, 2.0, 0), (0.05, 0.06, 0.4))
    for k in range(6): v.g["glass"].box((-6 + k * 2, 2.6, 1.95), (0.5, 0.25, 0.05))                       # cabin windows
    return v

def hauler():
    v = V()
    loft(v.g["paint"], [(-20, .9, 4.5, 6.4), (-17, 1.8, 4.0, 7.0), (12, 1.8, 4.0, 7.2), (17, 1.5, 4.4, 6.8), (19.5, .8, 5.0, 6.2)])
    loft(v.g["glass"], [(15.5, 1.2, 6.4, 6.8), (17.0, 1.3, 6.0, 7.4), (18.8, 0.8, 5.3, 6.5)], n=12)
    for k in range(5):                                                                                  # containers slung underneath
        v.g["paint" if k % 2 else "trim"].box((-14 + k * 6.2, 2.0, 0), (2.9, 1.9, 2.4), tile=2.0)
        v.g["trim"].box((-14 + k * 6.2, 4.1, 0), (0.15, 0.3, 2.0))
    for sx in (-15, 9):
        for sz in (-1, 1):
            c = (sx, 6.5, sz * 6.0)
            ring(v.g["trim"], c, 3.4, 1.3, 0.35, n=20); ring(v.g["glow"], c, 3.0, 0.2, 0.1, n=18)
            v.g["trim"].box((sx, 6.5, sz * 3.0), (0.4, 0.3, 1.6))
    v.g["navw"].box((-20.2, 6.8, 0), (0.2, 0.2, 0.2)); v.g["navr"].box((-15, 6.5, -9.5), (0.2, 0.2, 0.2))
    v.g["glow"].box((-15, 6.5, 9.5), (0.2, 0.2, 0.2)); v.g["head"].box((19.6, 5.4, 0), (0.06, 0.1, 0.6))
    v.g["tail"].box((-20.05, 5.4, 0), (0.06, 0.1, 0.8))
    return v

# ----------------------------------------------------------------------- instancer with prototypes
INS = TR + "/Vehicles"
vi = UsdGeom.PointInstancer.Define(stage, INS); UsdGeom.Scope.Define(stage, INS + "/Protos")
PROTO = {}
def proto(name, v, paint):
    path = INS + "/Protos/" + name
    UsdGeom.Xform.Define(stage, path)
    for k, g in v.g.items():
        if not g.C: continue
        g.write(path + "/" + k, PAINTS[paint] if k == "paint" else MATV[k])
    PROTO[name] = len(PROTO)
for kind in ("sedan", "wedge", "cab", "pod"):
    for paint in PAINTS: proto("%s_%s" % (kind, paint), car(kind), paint)
for paint in ("graphite", "silver", "pearl"): proto("sky_%s" % paint, skycar(), paint)
proto("vtol_pearl", vtol(), "pearl"); proto("vtol_graphite", vtol(), "graphite"); proto("hauler", hauler(), "graphite")
vi.CreatePrototypesRel().SetTargets([Sdf.Path(INS + "/Protos/" + n) for n in sorted(PROTO, key=PROTO.get)])

# ----------------------------------------------------------------------- paths (closed loops, one lap = 60 s or 30 s)
def stadium(xa, xb, z0, r, y):
    """horizontal loop on the street underside: +z lane eastbound, -z lane westbound, U-turns at the ends"""
    L1 = xb - xa; Lc = math.pi * r; T = 2 * L1 + 2 * Lc
    def P(s):
        s %= T
        if s < L1: return Gf.Vec3d(xa + s, y, z0 + r)
        s -= L1
        if s < Lc: a = s / r; return Gf.Vec3d(xb + math.sin(a) * r, y, z0 + math.cos(a) * r)
        s -= Lc
        if s < L1: return Gf.Vec3d(xb - s, y, z0 - r)
        s -= L1; a = s / r; return Gf.Vec3d(xa - math.sin(a) * r, y, z0 - math.cos(a) * r)
    return P, T
def ellipse(cx, cz, rx, rz, y, amp=0.0, waves=2, ph=0.0, rot=0.0, cw=1):
    n = 720; pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x, z = rx * math.cos(t), rz * math.sin(t) * cw
        c, s_ = math.cos(rot), math.sin(rot)
        pts.append(Gf.Vec3d(cx + x * c - z * s_, y + amp * math.sin(waves * t + ph), cz + x * s_ + z * c))
    cum = [0.0]
    for i in range(n): cum.append(cum[-1] + (pts[(i + 1) % n] - pts[i]).GetLength())
    T = cum[-1]
    def P(s):
        s %= T; lo, hi = 0, n
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if cum[mid] <= s: lo = mid
            else: hi = mid
        f = (s - cum[lo]) / max(1e-6, cum[lo + 1] - cum[lo])
        return pts[lo] + (pts[(lo + 1) % n] - pts[lo]) * f
    return P, T

def _clear(P, T, margin=0.0):
    """path keeps away from the megastructures, tall ruins, the white tower and the stairs"""
    obs = list(globals().get("OBST", [])) + [((PX - 520, CEIL, PZ - 700), (0, -1, 0), 200, 45)]
    for k in range(240):
        p = P(T * k / 240)
        sv = Gf.Vec3d(198, 218, 0); w_ = Gf.Vec3d(p[0], p[1], p[2])                     # the stairs (0,0,0)->(198,218,0)
        tt = max(0.0, min(1.0, (w_ * sv) / (sv * sv)))
        if (w_ - sv * tt).GetLength() < 45 + margin: return False
        for lo, hi in globals().get("CITY_TOWERS", []):                                  # hanging city towers
            if p[1] > lo[1] - 12 - margin and lo[0] - 14 - margin < p[0] < hi[0] + 14 + margin and lo[2] - 14 - margin < p[2] < hi[2] + 14 + margin:
                return False
        for (b, ax, H, rad) in obs:
            v = Gf.Vec3d(p[0] - b[0], p[1] - b[1], p[2] - b[2]); a = Gf.Vec3d(*ax)
            t = max(0.0, min(H, v * a)); d = (v - a * t).GetLength()
            if d < rad + margin: return False
    return True

idx, tracks = [], []           # tracks: (P, T, s0, period_frames, mode)
def add(name, P, T, s0, period, mode):
    idx.append(PROTO[name]); tracks.append((P, T, s0, period, mode))

# 1) cars on the hanging avenue (upside down, 0.6 m under the street), two lane pairs
CARS = [n for n in PROTO if n.split("_")[0] in ("sedan", "wedge", "cab", "pod")]
for (xa, xb, r, nveh) in ((185, 865, 2.5, 22), (175, 875, 7.5, 26)):
    P, T = stadium(xa, xb, 0.0, r, CEIL - 0.6)
    s = 0.0; slots = []
    while len(slots) < nveh and s < T:
        slots.append(s); s += max(14.0, T / nveh * RT.uniform(0.5, 1.5))
    for s0 in slots: add(RT.choice(CARS), P, T, s0, FRAMES, "road")
# 2) sky lanes around the hanging city: streams of flying cars, opposite directions, different heights
lanes = 0
# sky lanes: search for loops that stay clear of everything (under the hanging city and around it)
for (ylo, yhi, cw, n) in ((25, 80, 1, 16), (25, 80, -1, 16), (100, 190, 1, 14)):
    ok = False
    for tr_ in range(300):
        P, T = ellipse(CX + RT.uniform(-250, 150), CZ + RT.uniform(-200, 200), RT.uniform(250, 650), RT.uniform(200, 480),
                       RT.uniform(ylo, yhi), amp=5, waves=3, ph=RT.uniform(0, 6), rot=RT.uniform(0, math.pi), cw=cw)
        if _clear(P, T): ok = True; break
    if not ok: print("Traffic: no clear sky lane found between y=%d and %d" % (ylo, yhi)); continue
    lanes += 1
    for i in range(n): add("sky_" + RT.choice(("graphite", "silver", "pearl")), P, T, T * i / n + RT.uniform(-8, 8), FRAMES, "air")
# 3) VTOL transports and cargo haulers cruising between the megastructures (try random loops, keep the clear ones)
big = 0; tries = 0
while big < 9 and tries < 3000:
    tries += 1
    rx, rz = RT.uniform(350, 900), RT.uniform(300, 750)
    cx, cz = CX + RT.uniform(-500, 300), CZ + RT.uniform(-250, 250)
    P, T = ellipse(cx, cz, rx, rz, RT.uniform(15, 185), amp=RT.uniform(10, 40), waves=RT.choice((1, 2)), ph=RT.uniform(0, 6),
                   rot=RT.uniform(0, math.pi), cw=RT.choice((1, -1)))
    if not _clear(P, T, 5.0): continue
    name = "hauler" if big % 3 == 2 else RT.choice(("vtol_pearl", "vtol_graphite"))
    add(name, P, T, RT.uniform(0, T), FRAMES, "air"); big += 1

# ----------------------------------------------------------------------- bake the animation (positions + orientations)
pos_a, ori_a = vi.CreatePositionsAttr(), vi.CreateOrientationsAttr()
vi.CreateProtoIndicesAttr(Vt.IntArray(idx))
def frame_of(P, T, s):
    p = P(s); q = P(s + 1.5); t = q - P(s - 1.5)
    t = t.GetNormalized() if t.GetLength() > 1e-6 else Gf.Vec3d(1, 0, 0)
    return p, t
for f in range(0, FRAMES + 1, STEP):
    pv, ov = [], []
    for (P, T, s0, per, mode) in tracks:
        s = s0 + T * (f % per) / per
        p, t = frame_of(P, T, s)
        if mode == "road":
            up = Gf.Vec3d(0, -1, 0)                                              # upside down on the overhead street
        else:                                                                    # bank into the turns like an aircraft
            a = (P(s + 6) - p * 2 + P(s - 6)) * (1.0 / 36.0) * (T / (per / 24.0)) ** 2
            up = Gf.Vec3d(0, 9.8, 0) + a * 0.6
            up = (up - t * (up * t)).GetNormalized()
        r_ = Gf.Cross(t, up).GetNormalized(); up = Gf.Cross(r_, t)
        M = Gf.Matrix4d(t[0], t[1], t[2], 0, up[0], up[1], up[2], 0, r_[0], r_[1], r_[2], 0, 0, 0, 0, 1)
        q = M.ExtractRotationQuat()
        pv.append(Gf.Vec3f(p[0], p[1], p[2])); ov.append(Gf.Quath(q.GetReal(), Gf.Vec3h(q.GetImaginary())))
    pos_a.Set(Vt.Vec3fArray(pv), f); ori_a.Set(Vt.QuathArray(ov), f)
print("Traffic: %d vehicles (%d on the avenue, %d sky lanes, %d big aircraft) - press Play" %
      (len(idx), sum(1 for t in tracks if t[4] == "road"), lanes, big))
