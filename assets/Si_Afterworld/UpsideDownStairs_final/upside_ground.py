# THE ESCAPE - real city streets on the upside-down ground (everything hangs from the overhead ground):
#   asphalt roads with lanes, worn paint, tyre tracks and gutters; kerbs; paved sidewalks; manholes and drain grates;
#   rain puddles (glossy, they mirror the lights); zebra crossings at the junctions; street lamps, bollards and bins.
# Covers the cross streets of the city (the main avenue already has its own). Own layer, quick to run.
#   exec(open(r"<scene folder>/upside_ground.py").read())
#   ground_off() / ground_on()
import math, random
import omni.usd
from pxr import Usd, UsdGeom, UsdShade, Sdf, Gf, Vt

import os as _os, omni.usd as _ou; F = _os.path.dirname(_ou.get_context().get_stage().GetRootLayer().realPath).replace("\\", "/") + "/"   # the folder of the opened scene
stage = omni.usd.get_context().get_stage()
root = stage.GetRootLayer()
LP = F + "Ground_layer.usda"
layer = Sdf.Layer.FindOrOpen(LP) or Sdf.Layer.CreateNew(LP)
layer.Clear()
subs = [s_ for s_ in root.subLayerPaths if not s_.endswith("Ground_layer.usda")]
subs.insert(0, "./Ground_layer.usda")
root.subLayerPaths[:] = subs
stage.SetEditTarget(Usd.EditTarget(layer))
def ground_off(): stage.MuteLayer(layer.identifier); print("Streets: off")
def ground_on(): stage.UnmuteLayer(layer.identifier); print("Streets: on")

CEIL = 236.0
G = "/World/CityStreets"
UsdGeom.Xform.Define(stage, G); UsdGeom.Scope.Define(stage, G + "/Looks")
R = random.Random(2468)
T0 = Usd.TimeCode.Default()
XSTREETS = [(-356.5, 15.5), (-304.0, 14.0), (-254.5, 12.5), (-207.0, 11.0), (-156.0, 12.0), (-103.5, 13.5),
            (143.0, 9.0), (192.5, 12.5), (240.5, 14.5), (292.0, 11.0), (343.0, 13.0)]
X0, X1 = -238.0, 898.0
ZSTREETS = [(-204.5, 5.5), (-136.0, 4.5), (-2.0, 8.0), (66.5, 6.5)]              # streets running along Z (x centre, half width)
Z0, Z1 = -398.0, 398.0
AVENUE = 26.0                                                                    # |z| < 26 is the main avenue: leave it

def mat(name, tex=None, color=(0.5, 0.5, 0.5), rough=0.8, metal=0.0, emis=None):
    mp = G + "/Looks/" + name
    m = UsdShade.Material.Define(stage, mp)
    p = UsdShade.Shader.Define(stage, mp + "/pbr"); p.CreateIdAttr("UsdPreviewSurface")
    p.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(rough); p.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(metal)
    if tex:
        st = UsdShade.Shader.Define(stage, mp + "/st"); st.CreateIdAttr("UsdPrimvarReader_float2")
        st.CreateInput("varname", Sdf.ValueTypeNames.Token).Set("st")
        t = UsdShade.Shader.Define(stage, mp + "/tex"); t.CreateIdAttr("UsdUVTexture")
        t.CreateInput("file", Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath(tex))
        t.CreateInput("st", Sdf.ValueTypeNames.Float2).ConnectToSource(st.ConnectableAPI(), "result")
        t.CreateInput("wrapS", Sdf.ValueTypeNames.Token).Set("repeat"); t.CreateInput("wrapT", Sdf.ValueTypeNames.Token).Set("repeat")
        t.CreateInput("sourceColorSpace", Sdf.ValueTypeNames.Token).Set("sRGB")
        t.CreateOutput("rgb", Sdf.ValueTypeNames.Float3)
        p.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).ConnectToSource(t.ConnectableAPI(), "rgb")
    else:
        p.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color))
    if emis: p.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*emis))
    p.CreateOutput("surface", Sdf.ValueTypeNames.Token)
    m.CreateSurfaceOutput().ConnectToSource(p.ConnectableAPI(), "surface")
    return m
M_R4 = mat("Road4", "./textures/atmo_road4.png", rough=0.86)
M_R2 = mat("Road2", "./textures/atmo_road2.png", rough=0.86)
M_WALK = mat("Pavers", "./textures/atmo_pavers.png", rough=0.8)
M_KERB = mat("Kerb", "./textures/concrete_albedo.png", rough=0.75)
M_IRON = mat("CastIron", color=(0.03, 0.03, 0.03), rough=0.45, metal=0.8)
M_PUDDLE = mat("Puddle", color=(0.015, 0.016, 0.018), rough=0.03, metal=0.0)
M_PAINT = mat("ZebraPaint", color=(0.5, 0.5, 0.48), rough=0.7)
M_POLE = mat("LampPole", color=(0.05, 0.05, 0.055), rough=0.4, metal=0.8)
M_LAMP = mat("LampGlow", color=(1, 0.9, 0.7), rough=0.4, emis=(40.0, 34.0, 24.0))

class Geo:
    def __init__(s): s.P, s.C, s.I, s.UV = [], [], [], []
    def quad(s, pts, uv=None):
        b = len(s.P); s.P += [Gf.Vec3f(*p) for p in pts]; s.C.append(4); s.I += [b, b + 1, b + 2, b + 3]
        s.UV += [Gf.Vec2f(*u) for u in (uv or ((0, 0), (1, 0), (1, 1), (0, 1)))]
    def poly(s, c, pts):
        for i in range(len(pts)):
            q = pts[(i + 1) % len(pts)]
            s.quad([c, c, q, pts[i]], [(0.5, 0.5), (0.5, 0.5), (0.5 + (q[0] - c[0]) * 0.2, 0.5 + (q[2] - c[2]) * 0.2), (0.5 + (pts[i][0] - c[0]) * 0.2, 0.5 + (pts[i][2] - c[2]) * 0.2)])
    def box(s, c, h, tile=1.0):
        x, y, z = c; a, b, d = h
        for q in (((x + a, y - b, z - d), (x + a, y + b, z - d), (x + a, y + b, z + d), (x + a, y - b, z + d)),
                  ((x - a, y - b, z + d), (x - a, y + b, z + d), (x - a, y + b, z - d), (x - a, y - b, z - d)),
                  ((x - a, y + b, z - d), (x - a, y + b, z + d), (x + a, y + b, z + d), (x + a, y + b, z - d)),
                  ((x - a, y - b, z + d), (x - a, y - b, z - d), (x + a, y - b, z - d), (x + a, y - b, z + d)),
                  ((x - a, y - b, z + d), (x + a, y - b, z + d), (x + a, y + b, z + d), (x - a, y + b, z + d)),
                  ((x + a, y - b, z - d), (x - a, y - b, z - d), (x - a, y + b, z - d), (x + a, y + b, z - d))):
            L1 = math.dist(q[0], q[1]) / tile; L2 = math.dist(q[1], q[2]) / tile
            s.quad(q, ((0, 0), (L1, 0), (L1, L2), (0, L2)))
    def write(s, path, m):
        if not s.C: return None
        me = UsdGeom.Mesh.Define(stage, path)
        me.CreatePointsAttr(Vt.Vec3fArray(s.P)); me.CreateFaceVertexCountsAttr(s.C); me.CreateFaceVertexIndicesAttr(s.I)
        me.CreateSubdivisionSchemeAttr("none"); me.CreateDoubleSidedAttr(True)
        pv = UsdGeom.PrimvarsAPI(me).CreatePrimvar("st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.faceVarying)
        pv.Set(Vt.Vec2fArray(s.UV))
        UsdShade.MaterialBindingAPI.Apply(me.GetPrim()).Bind(m)
        return me

# tower footprints (street furniture must not stand inside a building)
world_inv = UsdGeom.Xformable(stage.GetPrimAtPath("/World")).ComputeLocalToWorldTransform(T0).GetInverse()
foot = []
for path in ("/World/HangingCity/Towers", "/World/HangingCity/TowersDark"):
    p = stage.GetPrimAtPath(path)
    if not p: continue
    pts = UsdGeom.Mesh(p).GetPointsAttr().Get(); idx = UsdGeom.Mesh(p).GetFaceVertexIndicesAttr().Get()
    M = UsdGeom.Xformable(p).ComputeLocalToWorldTransform(T0) * world_inv
    W_ = [M.Transform(Gf.Vec3d(*q)) for q in pts]
    for b in range(0, len(idx), 24):
        vs = [W_[i] for i in idx[b:b + 24]]
        if max(v[1] for v in vs) > CEIL - 0.2:
            foot.append((min(v[0] for v in vs), max(v[0] for v in vs), min(v[2] for v in vs), max(v[2] for v in vs)))
def free(x, z, pad=0.4): return not any(a - pad < x < b + pad and c - pad < z < d + pad for a, b, c, d in foot)

road4, road2, walk, kerb, iron, puddle, zebra, poles, lamps = Geo(), Geo(), Geo(), Geo(), Geo(), Geo(), Geo(), Geo(), Geo()
YR, YW = CEIL - 0.03, CEIL - 0.19                     # road surface / raised sidewalk (raised = towards us, upside down)
def P(axis, a, o, y):                                   # along-street coordinate a, across offset o -> world point
    return (a, y, o) if axis == "x" else (o, y, a)

def street(axis, c, hw, a0, a1, yr):
    sw = max(1.5, min(3.5, hw * 0.22)); rw = hw - sw
    L = a1 - a0
    rg = road4 if 2 * rw >= 12 else road2
    rg.quad([P(axis, a0, c - rw, yr), P(axis, a1, c - rw, yr), P(axis, a1, c + rw, yr), P(axis, a0, c + rw, yr)],
            ((a0 / 24.0, 0), (a1 / 24.0, 0), (a1 / 24.0, 1), (a0 / 24.0, 1)))
    for sg in (-1, 1):
        o = c + sg * (rw + 0.15)                                                   # kerb
        ce = P(axis, (a0 + a1) / 2, o, (yr + YW) / 2)
        kerb.box(ce, (L / 2, (yr - YW) / 2, 0.15) if axis == "x" else (0.15, (yr - YW) / 2, L / 2), tile=2.0)
        o0, o1 = c + sg * (rw + 0.3), c + sg * hw                                  # sidewalk
        walk.quad([P(axis, a0, o0, YW), P(axis, a1, o0, YW), P(axis, a1, o1, YW), P(axis, a0, o1, YW)],
                  [((pp[0] / 1.8), (pp[2] / 1.8)) for pp in (P(axis, a0, o0, 0), P(axis, a1, o0, 0), P(axis, a1, o1, 0), P(axis, a0, o1, 0))])
    a = a0 + R.uniform(5, 30)
    while a < a1 - 5:                                                              # manholes, grates, puddles
        o = c + R.uniform(-rw + 1.5, rw - 1.5); x, y, z = P(axis, a, o, yr - 0.01)
        iron.poly((x, y, z), [(x + math.cos(t) * 0.35, y, z + math.sin(t) * 0.35) for t in [k * math.pi / 6 for k in range(12)]])
        gx, gy, gz = P(axis, a + R.uniform(-8, 8), c + R.choice((-1, 1)) * (rw - 0.35), yr - 0.01)
        iron.quad([(gx - 0.45, gy, gz - 0.3), (gx + 0.45, gy, gz - 0.3), (gx + 0.45, gy, gz + 0.3), (gx - 0.45, gy, gz + 0.3)])
        if R.random() < 0.7:
            px, py, pz = P(axis, a + R.uniform(-15, 15), c + R.uniform(-rw + 1, rw - 1), yr - 0.012)
            rr = R.uniform(0.8, 3.2)
            puddle.poly((px, py, pz), [(px + math.cos(t) * rr * R.uniform(0.6, 1.3) * 1.6, py, pz + math.sin(t) * rr * R.uniform(0.6, 1.3)) for t in [k * math.pi / 7 for k in range(14)]])
        a += R.uniform(25, 55)
    a = a0 + 8; side = 1                                                           # street lamps (hanging), bollards, bins
    while a < a1 - 8:
        o = c + side * (rw + 0.7); x, _, z = P(axis, a, o, 0)
        if free(x, z):
            poles.box(P(axis, a, o, CEIL - 3.4), (0.09, 3.2, 0.09))
            ax_ = P(axis, a, o - side * 0.9, CEIL - 6.55)
            poles.box(ax_, (0.05, 0.05, 0.9) if axis == "x" else (0.9, 0.05, 0.05))
            lamps.box(P(axis, a, o - side * 1.7, CEIL - 6.45), (0.35, 0.06, 0.18) if axis == "x" else (0.18, 0.06, 0.35))
        for k in range(R.randint(0, 3)):
            ob = c + side * (rw + R.uniform(0.6, sw - 0.3)); bx, _, bz = P(axis, a + R.uniform(3, 20), ob, 0)
            if free(bx, bz):
                if R.random() < 0.6: poles.box((bx, CEIL - 0.19 - 0.45, bz), (0.08, 0.45, 0.08))            # bollard
                else: iron.box((bx, CEIL - 0.19 - 0.5, bz), (0.3, 0.5, 0.3))                               # bin
        side = -side; a += R.uniform(26, 36)
    return rw

# X streets, cut where the Z streets cross them (junction = plain road, with zebras on each side)
for zc, hw in XSTREETS:
    cuts = sorted([(xc - zhw, xc + zhw) for xc, zhw in ZSTREETS])
    a = X0
    for c0, c1 in cuts + [(X1, X1)]:
        if c0 - a > 10: street("x", zc, hw, a, c0, YR)
        a = max(a, c1)
    rw = hw - max(1.5, min(3.5, hw * 0.22))
    for xc, zhw in ZSTREETS:                                                      # junction box + zebras
        road4.quad([(xc - zhw, YR, zc - rw), (xc + zhw, YR, zc - rw), (xc + zhw, YR, zc + rw), (xc - zhw, YR, zc + rw)],
                   ((0.0, 0.1), (0.0, 0.1), (0.0, 0.1), (0.0, 0.1)))
        for sg in (-1, 1):
            xz = xc + sg * (zhw + 2.2)
            k = -rw + 0.5
            while k < rw - 0.5:
                zebra.quad([(xz - 1.5, YR - 0.005, zc + k), (xz + 1.5, YR - 0.005, zc + k), (xz + 1.5, YR - 0.005, zc + k + 0.5), (xz - 1.5, YR - 0.005, zc + k + 0.5)])
                k += 1.0
# Z streets, cut at the X streets and the avenue
for xc, hw in ZSTREETS:
    cuts = sorted([(zc - zhw, zc + zhw) for zc, zhw in XSTREETS] + [(-AVENUE, AVENUE)])
    a = Z0
    for c0, c1 in cuts + [(Z1, Z1)]:
        if c0 - a > 10: street("z", xc, hw, a, c0, YR)
        a = max(a, c1)
road4.write(G + "/Roads4", M_R4); road2.write(G + "/Roads2", M_R2); walk.write(G + "/Sidewalks", M_WALK)
kerb.write(G + "/Kerbs", M_KERB); iron.write(G + "/IronworkBins", M_IRON); puddle.write(G + "/Puddles", M_PUDDLE)
zebra.write(G + "/Zebras", M_PAINT); poles.write(G + "/LampPolesBollards", M_POLE); lamps.write(G + "/LampHeads", M_LAMP)
layer.Save()
stage.SetEditTarget(Usd.EditTarget(root))
print("Streets: %d road + %d sidewalk pieces, %d lamps, %d puddles - ground_off()/ground_on()" %
      (len(road4.C) + len(road2.C), len(walk.C), len(lamps.C) // 6, len(puddle.C) // 14))
