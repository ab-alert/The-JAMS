# THE ESCAPE - traffic on the avenue the UpsideCam flies along (the street overhead, x 262..878, ceiling y 236).
#   * a light flow of cars in 4 lanes (2 each way) that stop at the red lights of the 5 crossings and pull away on green
#   * cars parked along both kerbs: some pull out of their space and drive off, others arrive, slow down and park
# Everything is an ordinary animated object (not a GPU instancer), so it moves in the viewport AND in Movie Capture.
# Kept clear of the stairs (no car west of x=262). The old frozen avenue cars are hidden (set KEEP_OLD = True to keep).
#   exec(open(r"<scene folder>/upside_lanes.py").read())        lanes_off() / lanes_on()
import os, math, random
import omni.usd
from pxr import Usd, UsdGeom, Sdf, Gf

N_EVERY = 14.0          # seconds between new cars per lane (bigger = less traffic)
N_PARKED = 18           # parked cars along the kerbs
N_LEAVE = 6             # of those, how many pull out and drive away during the 60 s
N_ARRIVE = 5            # cars that come along and park
KEEP_OLD = False

stage = omni.usd.get_context().get_stage()
root = stage.GetRootLayer()
F = os.path.dirname(root.realPath).replace("\\", "/") + "/"
LP = F + "Lanes_layer.usda"
layer = Sdf.Layer.FindOrOpen(LP) or Sdf.Layer.CreateNew(LP)
layer.Clear()
subs = [s_ for s_ in root.subLayerPaths if not s_.endswith("Lanes_layer.usda")]
subs.insert(0, "./Lanes_layer.usda")
root.subLayerPaths[:] = subs
def lanes_off(): stage.MuteLayer(layer.identifier); print("Lanes: off")
def lanes_on(): stage.UnmuteLayer(layer.identifier); print("Lanes: on")

CEIL, Y = 236.0, 236.0 - 0.6
FPS, FRAMES, STEP = 24, 1440, 2
X0, X1 = 262.0, 878.0
CROSS = [380.0, 520.0, 640.0, 760.0]            # (230 is west of the stairs-safe start)
CYCLE, GREEN, AMBER = 40.0, 14.0, 3.0
def phase(t):
    c = t % CYCLE
    return "green" if c < GREEN else ("amber" if c < GREEN + AMBER else "red")
LANES = [(+1, 2.5), (+1, 7.5), (-1, -2.5), (-1, -7.5)]          # (direction along x, z). eastbound = z > 0
KERB = 16.0
R = random.Random(1130)

# car models: the ones the avenue instancer uses
protos = []
old = stage.GetPrimAtPath("/World/Street/Cars")
if old: protos = [str(p) for p in UsdGeom.PointInstancer(old).GetPrototypesRel().GetTargets()]
if not protos:
    base = "/World/Atmosphere/Traffic/Vehicles/Protos/"
    protos = [base + "%s_%s" % (c, p) for c in ("sedan", "wedge", "cab", "pod") for p in ("graphite", "silver", "pearl", "black")
              if stage.GetPrimAtPath(base + "%s_%s" % (c, p))]
if not protos: raise RuntimeError("Lanes: car models not found (run upside_atmosphere.py / upside_street.py first)")

def frame(pos, tg):
    """hanging car: forward = tg, wheels towards the street overhead"""
    tg = Gf.Vec3d(tg[0], 0, tg[2]).GetNormalized(); up = Gf.Vec3d(0, -1, 0)
    r = Gf.Cross(tg, up).GetNormalized(); up = Gf.Cross(r, tg)
    return Gf.Matrix4d(tg[0], tg[1], tg[2], 0, up[0], up[1], up[2], 0, r[0], r[1], r[2], 0, pos[0], pos[1], pos[2], 1)

# ------------------------------------------------------------------ the cars
cars = []          # dict: state lane/park/out/in/gone, x, z, v, dir, lane, proto, track {frame: (pos, tg) or None}
def new_car(**k):
    c = dict(v=0.0, track={}, proto=R.choice(protos)); c.update(k); cars.append(c); return c

# parked cars: spots along both kerbs, away from the crossings
spots = []
for side in (+1, -1):
    x = X0 + 25
    while x < X1 - 20:
        if all(abs(x - xc) > 16 for xc in CROSS): spots.append((side, x))
        x += 9.0
R.shuffle(spots)
parked = spots[:N_PARKED]; free = spots[N_PARKED:]
leave_times = sorted(R.uniform(3, 52) for _ in range(N_LEAVE))
for i, (side, x) in enumerate(parked):
    d = 1 if side > 0 else -1                      # kerb z>0 -> drives east
    new_car(state="park", x=x, z=side * KERB, dir=d, lane=(d, side * 7.5),
            leave=(leave_times[i] if i < N_LEAVE else None))
arrivals = []
for i in range(N_ARRIVE):
    side, x = free[i]
    arrivals.append(dict(t=R.uniform(-30, 18), side=side, x=x))

# ------------------------------------------------------------------ simulation
V0, AMAX, BCOMF, S0, TH = 13.0, 2.2, 3.0, 3.0, 1.3
DUR_OUT, DIST_OUT, DIST_IN = 5.0, 15.0, 20.0
nxt = {ln: R.uniform(0, N_EVERY) for ln in LANES}
dt = 1.0 / FPS
def lane_cars(ln): return sorted([c for c in cars if c["state"] == "lane" and c["lane"] == ln], key=lambda c: c["x"] * ln[0])
def clear_near(ln, x, back, ahead):
    for c in cars:
        if c["state"] in ("lane", "out", "in") and c["lane"] == ln:
            s = (c["x"] - x) * ln[0]
            if -back < s < ahead: return False
    return True
arr_i = 0
arrivals.sort(key=lambda a: a["t"])
for f in range(-25 * FPS, FRAMES + 1):
    t = f * dt
    # spawns
    for ln in LANES:
        if t >= nxt[ln]:
            xs = X0 if ln[0] > 0 else X1
            if clear_near(ln, xs, 5, 20):
                new_car(state="lane", x=xs, z=ln[1], dir=ln[0], lane=ln, v=9.0); nxt[ln] = t + N_EVERY * R.uniform(0.6, 1.4)
    while arr_i < len(arrivals) and t >= arrivals[arr_i]["t"]:      # a car that will park: comes in the kerb-side lane
        a = arrivals[arr_i]; arr_i += 1
        d = 1 if a["side"] > 0 else -1; ln = (d, a["side"] * 7.5)
        xs = X0 if d > 0 else X1
        new_car(state="lane", x=xs, z=ln[1], dir=d, lane=ln, v=9.0, target=a)
    ph = phase(t)
    # lane cars: car-following + lights
    for ln in LANES:
        group = lane_cars(ln)
        for i, c in enumerate(group):
            v = c["v"]; gap, dv = 1e9, 0.0
            if i + 1 < len(group):
                ld = group[i + 1]; gap = (ld["x"] - c["x"]) * ln[0] - 5.0; dv = v - ld["v"]
            for o in cars:                                               # a car pulling out / in ahead in this lane
                if o["state"] in ("out", "in") and o["lane"] == ln:
                    s = (o["x"] - c["x"]) * ln[0] - 5.0
                    if 0 < s < gap: gap, dv = s, v - o["v"]
            if ph != "green":
                for xc in CROSS:
                    st = xc - 5.5 * ln[0]
                    dd = (st - c["x"]) * ln[0]
                    if 0 < dd < 60 and (ph == "red" or dd > v * v / (2 * BCOMF)):
                        if dd < gap: gap, dv = dd, v
                        break
            sstar = S0 + max(0.0, v * TH + v * dv / (2 * math.sqrt(AMAX * BCOMF)))
            a_ = AMAX * (1 - (v / V0) ** 4 - (sstar / max(gap, 0.1)) ** 2)
            c["v"] = max(0.0, v + max(a_, -9.0) * dt)
        for c in group:
            c["x"] += c["v"] * dt * ln[0]
            if (c["x"] - (X1 if ln[0] > 0 else X0)) * ln[0] > 0: c["state"] = "gone"
            tg_ = c.get("target")
            if tg_ and c["state"] == "lane" and 0 < (tg_["x"] - c["x"]) * ln[0] <= DIST_IN:        # start parking
                c.update(state="in", u=0.0, x0=c["x"], z0=c["z"], v0=max(c["v"], 3.0), dist=(tg_["x"] - c["x"]) * ln[0],
                         z1=tg_["side"] * KERB)
    # parking manoeuvres
    for c in cars:
        if c["state"] == "park" and c.get("leave") is not None and t >= c["leave"] and clear_near(c["lane"], c["x"], 30, 12):
            c.update(state="out", u=0.0, x0=c["x"], z0=c["z"], z1=c["lane"][1]); c["leave"] = None
        if c["state"] == "out":
            c["u"] = min(1.0, c["u"] + dt / DUR_OUT); u = c["u"]
            c["x"] = c["x0"] + c["dir"] * DIST_OUT * u * u
            c["z"] = c["z0"] + (c["z1"] - c["z0"]) * (3 * u * u - 2 * u ** 3)
            c["v"] = 2 * DIST_OUT * u / DUR_OUT
            if u >= 1.0: c.update(state="lane", z=c["z1"])
        elif c["state"] == "in":
            D = 2 * c["dist"] / c["v0"]
            c["u"] = min(1.0, c["u"] + dt / D); u = c["u"]
            c["x"] = c["x0"] + c["dir"] * c["dist"] * (1 - (1 - u) ** 2)
            c["z"] = c["z0"] + (c["z1"] - c["z0"]) * (3 * u * u - 2 * u ** 3)
            c["v"] = c["v0"] * (1 - u)
            if u >= 1.0: c.update(state="park", z=c["z1"], v=0.0)
    # record
    if f >= 0 and f % STEP == 0:
        for c in cars:
            if c["state"] == "gone": c["track"][f] = None; continue
            prev = c.get("last")
            pos = Gf.Vec3d(c["x"], Y, c["z"])
            if prev is not None and (pos - prev).GetLength() > 0.05: tg = pos - prev
            else: tg = c.get("tg", Gf.Vec3d(c["dir"], 0, 0))
            c["tg"] = tg; c["last"] = pos
            c["track"][f] = (pos, tg)
    elif f % STEP == 0:
        for c in cars: c["last"] = Gf.Vec3d(c["x"], Y, c["z"])

# ------------------------------------------------------------------ write
stage.SetEditTarget(Usd.EditTarget(layer))
B = "/World/AvenueLanes"
UsdGeom.Xform.Define(stage, B)
n = 0
for c in cars:
    tr = c["track"]
    if not any(v is not None for v in tr.values()): continue
    x = UsdGeom.Xform.Define(stage, "%s/Car%03d" % (B, n)); n += 1
    x.GetPrim().GetReferences().AddInternalReference(Sdf.Path(c["proto"]))
    op = x.AddTransformOp(UsdGeom.XformOp.PrecisionDouble, "lane")
    ops = x.GetOrderedXformOps()
    x.SetXformOpOrder([op] + [o for o in ops if o.GetOpName() != op.GetOpName()])
    vis = x.CreateVisibilityAttr(); last_v = None
    fs = sorted(tr)
    if fs[0] > 0: vis.Set(UsdGeom.Tokens.invisible, 0); last_v = False         # not on the road yet
    for f in fs:
        v = tr[f]
        on = v is not None
        if on != last_v: vis.Set(UsdGeom.Tokens.inherited if on else UsdGeom.Tokens.invisible, f); last_v = on
        if on: op.Set(frame(*v), f)
if not KEEP_OLD:
    for p in ("/World/Street/Cars", "/World/Street/Cars_Baked"):
        if stage.GetPrimAtPath(p): UsdGeom.Imageable(stage.GetPrimAtPath(p)).MakeInvisible()
layer.Save()
stage.SetEditTarget(Usd.EditTarget(root))
print("Lanes: %d cars on the avenue (%d parked, %d pull out, %d arrive and park) - scrub / Play. lanes_off() to undo."
      % (n, N_PARKED, N_LEAVE, N_ARRIVE))
