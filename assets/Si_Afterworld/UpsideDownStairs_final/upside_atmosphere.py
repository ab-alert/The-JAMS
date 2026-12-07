# THE ESCAPE - Upside Down world "grey storm" look (mood of the reference film: overcast, heavy fog, clouds,
# huge leaning broken towers, a broken ring in the distance, one white tower) - all following the world's rule:
# the ground is OVERHEAD. Towers hang down from the cloud ceiling, broken ends pointing down; the sky is below.
# Run in USD Composer > Developer > Script Editor:
#   exec(open(r"<scene folder>/upside_atmosphere.py").read())
# Everything is written into its own layer file  Atmosphere_layer.usda  (the group scene file is not rewritten):
#   atmo_off()  hides it all again,  atmo_on()  brings it back.  The portals and the upside-down city are not touched.
import math, random
import carb.settings
import omni.usd
from pxr import Usd, UsdGeom, UsdShade, UsdLux, Sdf, Gf, Vt

import os as _os, omni.usd as _ou; F = _os.path.dirname(_ou.get_context().get_stage().GetRootLayer().realPath).replace("\\", "/") + "/"   # the folder of the opened scene
LAYER = F + "Atmosphere_layer.usda"
stage = omni.usd.get_context().get_stage()
root = stage.GetRootLayer()

# ---------------------------------------------------------------- layer
layer = Sdf.Layer.FindOrOpen(LAYER) or Sdf.Layer.CreateNew(LAYER)
if not any(p.replace("\\", "/").lower().endswith("atmosphere_layer.usda") for p in root.subLayerPaths):
    root.subLayerPaths.insert(0, LAYER)
try:
    stage.UnmuteLayer(layer.identifier)
except Exception:
    pass
layer.Clear()                                         # rebuild from scratch every run
stage.SetEditTarget(Usd.EditTarget(layer))

def atmo_off():
    stage.MuteLayer(layer.identifier); _settings(False); _restore(); print("Atmosphere: off (original look back)")
def atmo_on():
    stage.UnmuteLayer(layer.identifier); _settings(True)
    for path, attr, value in LOOK_CHANGES: _set(path, attr, value)
    print("Atmosphere: on")

# ---------------------------------------------------------------- render settings (fog, grade, grain)
def _settings(on=True):
    s = carb.settings.get_settings()
    s.set_bool("/rtx/fog/enabled", on)
    s.set_float_array("/rtx/fog/fogColor", [0.08, 0.081, 0.083])        # light grey haze: far things fade to pale, as in the film
    s.set_float("/rtx/fog/fogColorIntensity", 1.0)
    s.set_float("/rtx/fog/fogStartDist", 30.0)
    s.set_float("/rtx/fog/fogEndDist", 1800.0)
    s.set_float("/rtx/fog/fogDistanceDensity", 0.45)
    s.set_bool("/rtx/raytracing/fractionalCutoutOpacity", True)       # soft cloud edges
    s.set_bool("/rtx/post/histogram/enabled", False)
    s.set_bool("/rtx/post/colorcorr/enabled", on)
    s.set_float_array("/rtx/post/colorcorr/saturation", [0.3, 0.3, 0.3])   # near-monochrome, portal keeps a little colour
    s.set_float_array("/rtx/post/colorcorr/contrast", [1.1, 1.1, 1.1])
    s.set_float_array("/rtx/post/colorcorr/gain", [0.93, 0.93, 0.94])
    s.set_float_array("/rtx/post/colorcorr/gamma", [1.0, 1.0, 1.0])
    s.set_bool("/rtx/post/tvNoise/enabled", on)
    s.set_bool("/rtx/post/tvNoise/enableFilmGrain", True)
    s.set_float("/rtx/post/tvNoise/filmGrainAmount", 0.035)
    s.set_bool("/rtx/post/tvNoise/enableVignetting", True)
    s.set_float("/rtx/post/tvNoise/vignettingStrength", 0.55)
    s.set_bool("/rtx/post/tvNoise/enableScanlines", False)
    for k in ("/persistent/app/viewport/grid/enabled", "/app/viewport/grid/enabled",
              "/persistent/app/viewport/Viewport/Viewport0/guide/grid/visible"):   # hide the editor grid (not part of the scene)
        try: s.set_bool(k, not on)
        except Exception: pass
    s.set_bool("/rtx/post/tvNoise/enableWaveDistortion", False)
    s.set_bool("/rtx/post/tvNoise/enableGhostFlickering", False)
    s.set_bool("/rtx/post/tvNoise/enableRandomSplotches", False)
    s.set_bool("/rtx/post/tvNoise/enableVerticalLines", False)
    s.set_bool("/rtx/post/tvNoise/enableScrollBug", False)
    s.set_bool("/rtx/post/tvNoise/enableVibrance", False)
_settings(True)

# ---------------------------------------------------------------- changes to EXISTING prims (lights, a few materials)
# A sublayer is weaker than the scene file itself, so these go into the scene's root layer. The original values are kept
# in atmo_originals.json the first time, and atmo_off() puts them back.
import json, os
ORIG = F + "atmo_originals.json"
_orig = json.load(open(ORIG)) if os.path.exists(ORIG) else {}
def _val(v):
    if isinstance(v, Sdf.AssetPath): return "@" + v.path
    return list(v) if hasattr(v, "__len__") and not isinstance(v, str) else v
def _set(path, attr, value):
    p = stage.GetPrimAtPath(path)
    a = p.GetAttribute(attr) if p else None
    if not a: return
    key = path + "." + attr
    if key not in _orig: _orig[key] = _val(a.Get())
    with Usd.EditContext(stage, root):
        a.Set(value)
LOOK_CHANGES = [
    ("/World/Moonlight", "inputs:intensity", 160.0), ("/World/Moonlight", "inputs:angle", 35.0),
    ("/World/Moonlight", "inputs:color", Gf.Vec3f(0.9, 0.9, 0.9)),
    ("/World/ColdAmbient", "inputs:intensity", 60.0), ("/World/ColdAmbient", "inputs:color", Gf.Vec3f(0.75, 0.75, 0.75)),
    ("/World/BacklightThroughFog", "inputs:intensity", 25000.0), ("/World/BacklightThroughFog", "inputs:color", Gf.Vec3f(0.9, 0.9, 0.9)),
    ("/World/ColdKey", "inputs:intensity", 50000.0), ("/World/ColdKey", "inputs:color", Gf.Vec3f(0.85, 0.85, 0.85)),
    ("/World/Rim", "inputs:intensity", 25000.0), ("/World/Rim", "inputs:color", Gf.Vec3f(0.85, 0.85, 0.85)),
    ("/World/Looks/M_Facade/emis", "inputs:scale", Gf.Vec4f(0.12, 0.12, 0.13, 1)),         # a dead city: almost no lit windows
    # weathered, soot-streaked, broken versions of the city's textures
    ("/World/Looks/M_Facade/albedo", "inputs:file", Sdf.AssetPath("./textures/atmo_facade_ruin.png")),
    ("/World/Looks/M_FacadeDead/albedo", "inputs:file", Sdf.AssetPath("./textures/atmo_facade_ruin.png")),
    ("/World/Looks/M_Stone/albedo", "inputs:file", Sdf.AssetPath("./textures/atmo_concrete_ruin.png")),
    ("/World/Looks/M_StoneDark/albedo", "inputs:file", Sdf.AssetPath("./textures/atmo_concrete_ruin.png")),
    ("/World/Looks/M_Ceiling/albedo", "inputs:file", Sdf.AssetPath("./textures/atmo_concrete_ruin.png")),
    ("/World/Looks/M_Asphalt/albedo", "inputs:file", Sdf.AssetPath("./textures/atmo_asphalt_ruin.png")),
    ("/World/Looks/M_AsphaltBroken/albedo", "inputs:file", Sdf.AssetPath("./textures/atmo_asphalt_ruin.png")),
    ("/World/Looks/M_Sidewalk/albedo", "inputs:file", Sdf.AssetPath("./textures/atmo_sidewalk_ruin.png")),
    ("/World/Looks/M_LampHead/pbr", "inputs:emissiveColor", Gf.Vec3f(2.6, 2.6, 2.7)),
    ("/World/Looks/M_EmberWarm/pbr", "inputs:emissiveColor", Gf.Vec3f(2.4, 2.4, 2.6)),
]
for m in ("M_CarRed", "M_CarBlue", "M_PaintYellow", "M_Leaf", "M_Bark"):
    p = stage.GetPrimAtPath("/World/Looks/%s/pbr" % m)
    key = "/World/Looks/%s/pbr.inputs:diffuseColor" % m
    if p and p.GetAttribute("inputs:diffuseColor"):
        c = _orig.get(key) or list(p.GetAttribute("inputs:diffuseColor").Get()); g = (c[0] + c[1] + c[2]) / 3
        LOOK_CHANGES.append(("/World/Looks/%s/pbr" % m, "inputs:diffuseColor", Gf.Vec3f(g, g, g * 1.03)))
for path, attr, value in LOOK_CHANGES:
    _set(path, attr, value)
json.dump(_orig, open(ORIG, "w"), indent=1)
def _restore():
    for key, v in _orig.items():
        path, attr = key.split(".", 1)
        p = stage.GetPrimAtPath(path)
        if p and p.GetAttribute(attr) and v is not None:
            a = p.GetAttribute(attr); t = type(a.Get())
            with Usd.EditContext(stage, root):
                if isinstance(v, str) and v.startswith("@"): a.Set(Sdf.AssetPath(v[1:]))
                else: a.Set(t(*v) if isinstance(v, list) else v)

# the other worlds' sky lights (cyan sea, blue night) light everything while those worlds are shown: show only this one
with Usd.EditContext(stage, stage.GetSessionLayer()):
    for w in ("Jurassic", "Seattle"):
        p = stage.GetPrimAtPath("/World/Worlds/" + w)
        if p: UsdGeom.Imageable(p).MakeInvisible()

# ---------------------------------------------------------------- new materials (UsdPreviewSurface)
LOOK = "/World/Atmosphere/Looks"
def _tex(mpath, name, file, cs, out, uv, scale=None, bias=None):
    t = UsdShade.Shader.Define(stage, mpath + "/" + name)
    t.CreateIdAttr("UsdUVTexture")
    t.CreateInput("file", Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath(file))
    t.CreateInput("sourceColorSpace", Sdf.ValueTypeNames.Token).Set(cs)
    t.CreateInput("wrapS", Sdf.ValueTypeNames.Token).Set("repeat")
    t.CreateInput("wrapT", Sdf.ValueTypeNames.Token).Set("repeat")
    t.CreateInput("st", Sdf.ValueTypeNames.Float2).ConnectToSource(uv.ConnectableAPI(), "result")
    if scale: t.CreateInput("scale", Sdf.ValueTypeNames.Float4).Set(Gf.Vec4f(*scale))
    if bias: t.CreateInput("bias", Sdf.ValueTypeNames.Float4).Set(Gf.Vec4f(*bias))
    for o in out:
        t.CreateOutput(o, Sdf.ValueTypeNames.Float3 if o == "rgb" else Sdf.ValueTypeNames.Float)
    return t
def _mat(name, albedo=None, rough=None, normal=None, color=(0.5, 0.5, 0.5), roughness=0.85,
         tint=1.0, opacity_tex=None, emissive=None, emis_from_albedo=0.0, srgb=False):
    mpath = LOOK + "/" + name
    m = UsdShade.Material.Define(stage, mpath)
    pbr = UsdShade.Shader.Define(stage, mpath + "/pbr"); pbr.CreateIdAttr("UsdPreviewSurface")
    uv = UsdShade.Shader.Define(stage, mpath + "/uv"); uv.CreateIdAttr("UsdPrimvarReader_float2")
    uv.CreateInput("varname", Sdf.ValueTypeNames.String).Set("st"); uv.CreateOutput("result", Sdf.ValueTypeNames.Float2)
    if albedo:
        a = _tex(mpath, "albedo", albedo, "sRGB" if srgb else "raw", ["rgb", "a"], uv, scale=(tint, tint, tint * 1.02, 1))
        pbr.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).ConnectToSource(a.ConnectableAPI(), "rgb")
        if opacity_tex:
            pbr.CreateInput("opacity", Sdf.ValueTypeNames.Float).ConnectToSource(a.ConnectableAPI(), "a")
            pbr.CreateInput("opacityThreshold", Sdf.ValueTypeNames.Float).Set(0.01)
        if emis_from_albedo:
            e = _tex(mpath, "emis", albedo, "sRGB", ["rgb"], uv, scale=(emis_from_albedo, emis_from_albedo, emis_from_albedo * 1.03, 1))
            pbr.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).ConnectToSource(e.ConnectableAPI(), "rgb")
    else:
        pbr.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color))
    if rough:
        r = _tex(mpath, "rough", rough, "raw", ["r"], uv)
        pbr.CreateInput("roughness", Sdf.ValueTypeNames.Float).ConnectToSource(r.ConnectableAPI(), "r")
    else:
        pbr.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(roughness)
    if normal:
        n = _tex(mpath, "nrm", normal, "raw", ["rgb"], uv, scale=(2, 2, 2, 1), bias=(-1, -1, -1, 0))
        pbr.CreateInput("normal", Sdf.ValueTypeNames.Normal3f).ConnectToSource(n.ConnectableAPI(), "rgb")
    if emissive:
        pbr.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*emissive))
    pbr.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(0.0)
    pbr.CreateOutput("surface", Sdf.ValueTypeNames.Token)
    m.CreateSurfaceOutput().ConnectToSource(pbr.ConnectableAPI(), "surface")
    return m
UsdGeom.Scope.Define(stage, "/World/Atmosphere"); UsdGeom.Scope.Define(stage, LOOK)
import omni.kit.commands
def _pbr(name, tex, tint=0.6, emis=0.0, opacity=True, rough=1.0):
    """OmniPBR: the only material here whose texture alpha renders as soft see-through (clouds, mist, smoke, water)"""
    mp = LOOK + "/" + name
    omni.kit.commands.execute("CreateMdlMaterialPrim", mtl_url="OmniPBR.mdl", mtl_name="OmniPBR", mtl_path=mp)
    sh = UsdShade.Shader(stage.GetPrimAtPath(mp + "/Shader"))
    def i(n, t, v): sh.CreateInput(n, t).Set(v)
    i("diffuse_texture", Sdf.ValueTypeNames.Asset, Sdf.AssetPath(tex))
    i("diffuse_tint", Sdf.ValueTypeNames.Color3f, Gf.Vec3f(tint, tint, tint))
    i("reflection_roughness_constant", Sdf.ValueTypeNames.Float, rough)
    if opacity:
        i("enable_opacity", Sdf.ValueTypeNames.Bool, True); i("enable_opacity_texture", Sdf.ValueTypeNames.Bool, True)
        i("opacity_texture", Sdf.ValueTypeNames.Asset, Sdf.AssetPath(tex)); i("opacity_mode", Sdf.ValueTypeNames.Int, 0)
        i("opacity_threshold", Sdf.ValueTypeNames.Float, 0.0)
    if emis:
        i("enable_emission", Sdf.ValueTypeNames.Bool, True); i("emissive_color", Sdf.ValueTypeNames.Color3f, Gf.Vec3f(1, 1, 1))
        i("emissive_intensity", Sdf.ValueTypeNames.Float, emis)
    return UsdShade.Material(stage.GetPrimAtPath(mp))

M_RUIN = _mat("M_Ruin", "./textures/concrete_albedo.png", "./textures/concrete_rough.png", "./textures/concrete_normal.png", tint=1.05)
M_RUIN_DARK = _mat("M_RuinDark", "./textures/facade_albedo.png", "./textures/facade_rough.png", "./textures/facade_normal.png", tint=0.75)
M_CLOUD = _pbr("M_Cloud", "./textures/atmo_clouds.png", tint=0.6, emis=35.0)
M_MIST = _pbr("M_Mist", "./textures/atmo_mist.png", tint=0.6, emis=35.0)
M_WHITE = _mat("M_WhiteTower", color=(0.78, 0.78, 0.76), roughness=0.75)

def _bind(prim, mat):
    UsdShade.MaterialBindingAPI.Apply(prim).Bind(mat)

# ---------------------------------------------------------------- mesh helpers
class Geo:
    def __init__(s): s.P, s.UV, s.C, s.I = [], [], [], []
    def quad(s, pts, uvs):
        b = len(s.P); s.P += pts; s.UV += uvs; s.C.append(4); s.I += [b, b + 1, b + 2, b + 3]
    def box(s, c, h, R=None, tile=4.0):
        """box centre c, half sizes h, optional 3x3 rotation (rows), uv in metres/tile"""
        R = R or ((1, 0, 0), (0, 1, 0), (0, 0, 1))
        def w(x, y, z):
            return Gf.Vec3f(c[0] + x * R[0][0] + y * R[1][0] + z * R[2][0],
                            c[1] + x * R[0][1] + y * R[1][1] + z * R[2][1],
                            c[2] + x * R[0][2] + y * R[1][2] + z * R[2][2])
        hx, hy, hz = h
        F_ = [((hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz), (hx, -hy, hz), 2 * hz, 2 * hy),
              ((-hx, -hy, hz), (-hx, hy, hz), (-hx, hy, -hz), (-hx, -hy, -hz), 2 * hz, 2 * hy),
              ((-hx, hy, -hz), (-hx, hy, hz), (hx, hy, hz), (hx, hy, -hz), 2 * hx, 2 * hz),
              ((-hx, -hy, hz), (-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz), 2 * hx, 2 * hz),
              ((-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz), 2 * hx, 2 * hy),
              ((hx, -hy, -hz), (-hx, -hy, -hz), (-hx, hy, -hz), (hx, hy, -hz), 2 * hx, 2 * hy)]
        for a, b, c_, d, U, V in F_:
            u, v = U / tile, V / tile
            s.quad([w(*a), w(*b), w(*c_), w(*d)], [Gf.Vec2f(0, 0), Gf.Vec2f(0, v), Gf.Vec2f(u, v), Gf.Vec2f(u, 0)][::1])
    def write(s, path, mat):
        m = UsdGeom.Mesh.Define(stage, path)
        m.CreatePointsAttr(Vt.Vec3fArray(s.P)); m.CreateFaceVertexCountsAttr(s.C); m.CreateFaceVertexIndicesAttr(s.I)
        m.CreateSubdivisionSchemeAttr("none"); m.CreateDoubleSidedAttr(True)
        pv = UsdGeom.PrimvarsAPI(m).CreatePrimvar("st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.vertex)
        pv.Set(Vt.Vec2fArray(s.UV))
        _bind(m.GetPrim(), mat)
        return m
def _rot(ax, ay, az):
    ax, ay, az = map(math.radians, (ax, ay, az))
    cx, sx, cy, sy, cz, sz = math.cos(ax), math.sin(ax), math.cos(ay), math.sin(ay), math.cos(az), math.sin(az)
    # rows = rotated x, y, z axes (R = Rx * Ry * Rz applied to row vectors)
    Rx = ((1, 0, 0), (0, cx, sx), (0, -sx, cx)); Ry = ((cy, 0, -sy), (0, 1, 0), (sy, 0, cy)); Rz = ((cz, sz, 0), (-sz, cz, 0), (0, 0, 1))
    def mul(A, B): return tuple(tuple(sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)) for i in range(3))
    return mul(mul(Rz, Rx), Ry)
def _place(prim, t, r=(0, 0, 0)):
    x = UsdGeom.Xformable(prim)
    x.AddTranslateOp().Set(Gf.Vec3d(*t)); x.AddRotateXYZOp().Set(Gf.Vec3f(*r))
def _plane(path, mat, y, cx, cz, size, tile, uoff=(0, 0)):
    g = Geo(); h = size / 2
    u, v = size / tile, size / tile
    g.quad([Gf.Vec3f(cx - h, y, cz - h), Gf.Vec3f(cx - h, y, cz + h), Gf.Vec3f(cx + h, y, cz + h), Gf.Vec3f(cx + h, y, cz - h)],
           [Gf.Vec2f(uoff[0], uoff[1]), Gf.Vec2f(uoff[0], uoff[1] + v), Gf.Vec2f(uoff[0] + u, uoff[1] + v), Gf.Vec2f(uoff[0] + u, uoff[1])])
    m = g.write(path, mat)
    m.GetPrim().CreateAttribute("primvars:doNotCastShadows", Sdf.ValueTypeNames.Bool).Set(True)
    return m

rnd = random.Random(553)
A = "/World/Atmosphere"

CEIL = 236.0                                             # the upside-down ground (street level of the hanging city)
PX, PZ = -90.0, 0.0                                      # centre of the area around the stairs and the portal
# ---------------------------------------------------------------- 2) clouds: a cloud "ground" overhead (just above the city's street,
#      so the city covers it where it stands) and mist under the city. Below: nothing but fog (the open sky).
UsdGeom.Xform.Define(stage, A + "/Clouds")
_plane(A + "/Clouds/CeilingClouds", M_CLOUD, CEIL + 2.0, 0.0, 0.0, 5200.0, 560, (0, 0))
_plane(A + "/Clouds/UnderCity", M_MIST, 196.0, 480.0, 0.0, 2200.0, 420, (0.4, 0.4))

# ---------------------------------------------------------------- 3) huge leaning broken towers hanging down out of the cloud ceiling
UsdGeom.Xform.Define(stage, A + "/Ruins")
def ruin(name, pos, W, D, H, tilt, yaw, dark):
    g = Geo()
    floors = int(H / 4.2)
    core_h = H * rnd.uniform(0.78, 0.92)
    g.box((0, core_h / 2, 0), (W * 0.42, core_h / 2, D * 0.42), tile=6.0)                      # inner core
    for k in range(floors):                                                                    # exposed floor slabs
        yk = k * 4.2 + 2.0
        if yk > core_h + rnd.uniform(-8, 6) or rnd.random() < 0.12: continue
        g.box((rnd.uniform(-0.3, 0.3), yk, rnd.uniform(-0.3, 0.3)), (W / 2 * rnd.uniform(0.92, 1.0), 0.28, D / 2 * rnd.uniform(0.92, 1.0)), tile=6.0)
    for sx in (-1, 1):                                                                         # corner columns, broken at different heights
        for sz in (-1, 1):
            ch = core_h * rnd.uniform(0.85, 1.18)
            g.box((sx * W * 0.46, ch / 2, sz * D * 0.46), (0.9, ch / 2, 0.9), tile=4.0)
    for k in range(rnd.randint(6, 11)):                                                        # jagged spikes at the broken top
        sw = rnd.uniform(0.8, 3.2); sh = rnd.uniform(4, 26)
        g.box((rnd.uniform(-W * 0.45, W * 0.45), core_h + sh / 2 - 2, rnd.uniform(-D * 0.45, D * 0.45)), (sw, sh / 2, sw * rnd.uniform(0.4, 1.2)),
              R=_rot(rnd.uniform(-14, 14), rnd.uniform(0, 90), rnd.uniform(-14, 14)), tile=4.0)
    for k in range(rnd.randint(2, 5)):                                                         # torn-off chunks hanging from the side
        g.box((rnd.choice((-1, 1)) * W * 0.55, rnd.uniform(H * 0.3, core_h), rnd.uniform(-D * 0.4, D * 0.4)),
              (rnd.uniform(1, 3), rnd.uniform(3, 9), rnd.uniform(2, 6)), R=_rot(rnd.uniform(-30, 30), 0, rnd.uniform(-35, 35)), tile=4.0)
    m = g.write(A + "/Ruins/" + name, M_RUIN_DARK if dark else M_RUIN)
    _place(m.GetPrim(), pos, (180 + tilt[0], yaw, tilt[1]))          # built standing, then turned upside down: hangs from the ceiling
CITY = (160, 900, -260, 260)                                   # x0, x1, z0, z1 of the hanging city: keep its space clear
n = 0
REALISM = True                                                 # detailed instanced buildings replace the box ruins/blocks (upside_realism.py)
for i in range(0 if REALISM else 70):
    if n >= 26: break
    ang = rnd.uniform(0, 2 * math.pi); dist = rnd.uniform(470, 1350)
    x, z = PX + math.cos(ang) * dist, PZ + math.sin(ang) * dist
    H = rnd.uniform(90, 230)
    if CITY[0] - 120 < x < CITY[1] + 120 and CITY[2] - 160 < z < CITY[3] + 160:
        continue
    lean = rnd.uniform(14, 38)
    ruin("Ruin%02d" % n, (x, CEIL + rnd.uniform(25, 60), z), rnd.uniform(14, 30), rnd.uniform(12, 26), H,
         (rnd.choice((-1, 1)) * lean * rnd.uniform(0.3, 1.0), rnd.choice((-1, 1)) * lean * rnd.uniform(0.3, 1.0)),
         rnd.uniform(0, 360), rnd.random() < 0.35)
    n += 1

# ---------------------------------------------------------------- 4) a broken ring far away (an old, dead portal)
UsdGeom.Xform.Define(stage, A + "/BrokenRing")
g = Geo(); R0, seg = 78.0, 40
gaps = {4, 5, 13, 21, 22, 23, 31}
for k in range(seg):
    if k in gaps: continue
    a = 2 * math.pi * k / seg
    g.box((math.cos(a) * R0, math.sin(a) * R0, 0), (6.5, 4.0 + rnd.uniform(-0.6, 0.8), 5.0 + rnd.uniform(-0.8, 0.8)),
          R=_rot(rnd.uniform(-4, 4), rnd.uniform(-4, 4), math.degrees(a) + 90), tile=6.0)
    if rnd.random() < 0.35:
        g.box((math.cos(a) * (R0 + 8), math.sin(a) * (R0 + 8), rnd.uniform(-3, 3)), (rnd.uniform(1, 3), rnd.uniform(4, 10), 1.2),
              R=_rot(0, 0, math.degrees(a) + rnd.uniform(-40, 40)), tile=4.0)
m = g.write(A + "/BrokenRing/Ring", M_RUIN_DARK)
_place(m.GetPrim(), (PX - 1150, CEIL - 40, PZ + 260), (186, 74, -9))      # half sunk into the cloud ceiling

# ---------------------------------------------------------------- 5) one white tower hanging alone in the fog
UsdGeom.Xform.Define(stage, A + "/WhiteTower")
cyl = UsdGeom.Cylinder.Define(stage, A + "/WhiteTower/Shaft")
cyl.CreateRadiusAttr(9.0); cyl.CreateHeightAttr(250.0); cyl.CreateAxisAttr("Y")
_place(cyl.GetPrim(), (PX - 620, CEIL + 40 - 125, PZ - 760)); _bind(cyl.GetPrim(), M_WHITE)
g = Geo()
g.box((0, 0, 0), (14, 4, 14), tile=4.0)                                     # the cap
for k in range(5):
    g.box((rnd.uniform(-9, 9), rnd.uniform(-30, 30), 9.5), (rnd.uniform(1, 2.5), rnd.uniform(4, 14), 0.6), tile=4.0)   # dark panel cuts
m = g.write(A + "/WhiteTower/Cap", M_WHITE)
_place(m.GetPrim(), (PX - 620, CEIL + 40 - 252, PZ - 760), (180, 18, 3))          # its head points down
g = Geo()
for k in range(26):                                                         # rubble at its foot
    g.box((rnd.uniform(-40, 40), rnd.uniform(-2, 3), rnd.uniform(-40, 40)), (rnd.uniform(1, 6), rnd.uniform(0.5, 2.5), rnd.uniform(1, 8)),
          R=_rot(rnd.uniform(-25, 25), rnd.uniform(0, 180), rnd.uniform(-25, 25)), tile=4.0)
m = g.write(A + "/WhiteTower/Rubble", M_WHITE)
_place(m.GetPrim(), (PX - 620, CEIL + 4, PZ - 760), (180, 0, 0))                     # rubble lying on the (overhead) ground

# ---------------------------------------------------------------- 6) damage on the hanging city itself: rubble clinging to the
#      upside-down street and to the broken tower ends, rebar sticking out, cables hanging, scorched cracks under the street
import numpy as np
T0 = Usd.TimeCode.Default()
WORLD_INV = UsdGeom.Xformable(stage.GetPrimAtPath("/World")).ComputeLocalToWorldTransform(T0).GetInverse()
def _faces(path):
    p = stage.GetPrimAtPath(path)
    if not p: return None
    m = UsdGeom.Mesh(p)
    pts = np.array(m.GetPointsAttr().Get(), float)
    cnt = np.array(m.GetFaceVertexCountsAttr().Get()); idx = np.array(m.GetFaceVertexIndicesAttr().Get())
    M = np.array(UsdGeom.Xformable(p).ComputeLocalToWorldTransform(T0) * WORLD_INV)
    P = pts @ M[:3, :3] + M[3, :3]
    st = np.concatenate([[0], np.cumsum(cnt)[:-1]])[cnt == 4]
    a, b, d = P[idx[st]], P[idx[st + 1]], P[idx[st + 3]]
    n = np.cross(b - a, d - a); ar = np.linalg.norm(n, axis=1); ok = ar > 1e-6
    n[ok] /= ar[ok, None]
    return a, b - a, d - a, n, ar
def _sample(paths, count, keep, seed):
    A_, U_, V_, N_, W_ = [], [], [], [], []
    for path in paths:
        f = _faces(path)
        if f is None: continue
        a, u, v, n, ar = f; k = keep(a, n)
        A_.append(a[k]); U_.append(u[k]); V_.append(v[k]); N_.append(n[k]); W_.append(ar[k])
    if not A_ or sum(len(x) for x in A_) == 0: return np.zeros((0, 3)), np.zeros((0, 3))
    a, u, v, n, w = (np.concatenate(x) for x in (A_, U_, V_, N_, W_))
    r = np.random.default_rng(seed); f = r.choice(len(w), count, p=w / w.sum())
    s, t = r.random(count), r.random(count)
    return a[f] + u[f] * s[:, None] + v[f] * t[:, None], n[f]
CITY_PRIMS = ["/World/HangingCity/" + n for n in ("InvertedGround", "Sidewalks", "TornGround")]
TOWER_PRIMS = ["/World/HangingCity/" + n for n in ("Towers", "TowersDark", "BrokenEnds")]
flat = lambda a, n: np.abs(n[:, 1]) > 0.9
under = lambda a, n: (np.abs(n[:, 1]) > 0.9) & (a[:, 1] < CEIL - 15)      # the hanging, broken ends of the towers
side = lambda a, n: np.abs(n[:, 1]) < 0.2
UsdGeom.Xform.Define(stage, A + "/Damage")
M_REBAR = UsdShade.Material(stage.GetPrimAtPath("/World/Looks/M_Rebar"))
M_DECAL = _pbr("M_Scorch", "./textures/atmo_decal_cracks.png", tint=1.0)
rr = random.Random(77)
# --- every tower's hanging end is torn open: exposed floor slabs, snapped columns, jagged spikes, rebar
def _tower_ends():
    ends = []
    for path in TOWER_PRIMS[:2]:
        f = _faces(path)
        if f is None: continue
        a, u, v, n, ar = f
        k = (np.abs(n[:, 1]) > 0.9) & (a[:, 1] < CEIL - 15)
        A0, A1 = a[k], a[k] + u[k] + v[k]
        lo, hi = np.minimum(A0, A1), np.maximum(A0, A1)
        ys = np.round(A0[:, 1], 1)
        for y in np.unique(ys):
            idx = np.where(ys == y)[0]
            cells = {}
            for i in idx:
                cells.setdefault((int((lo[i, 0] + hi[i, 0]) / 2 // 10), int((lo[i, 2] + hi[i, 2]) / 2 // 10)), []).append(i)
            seen = set()
            for key in cells:                                       # connected groups of 10 m cells = one tower end
                if key in seen: continue
                stack, grp = [key], []
                seen.add(key)
                while stack:
                    c = stack.pop(); grp += cells[c]
                    for dx in (-1, 0, 1):
                        for dz in (-1, 0, 1):
                            nb = (c[0] + dx, c[1] + dz)
                            if nb in cells and nb not in seen: seen.add(nb); stack.append(nb)
                g_ = np.array(grp)
                ends.append((lo[g_, 0].min(), hi[g_, 0].max(), lo[g_, 2].min(), hi[g_, 2].max(), float(y)))
    return ends
ENDS = _tower_ends()
gs, gr = Geo(), Geo()
for (x0, x1, z0, z1, y) in ENDS:
    W, D = x1 - x0, z1 - z0
    if W < 2 or D < 2: continue
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    floors = rr.randint(2, 6)
    for k in range(1, floors + 1):                                  # floors hanging below the break, each more torn
        frac = rr.uniform(0.35, 0.95) * (1 - 0.1 * k)
        if frac <= 0.15: break
        sx = W * (frac if rr.random() < 0.5 else 1.0); sz = D * (frac if sx == W else 1.0)
        ox = (W - sx) / 2 * rr.choice((-1, 1)); oz = (D - sz) / 2 * rr.choice((-1, 1))
        gs.box((cx + ox, y - k * 4.2, cz + oz), (sx / 2, 0.22, sz / 2), R=_rot(rr.uniform(-4, 4), 0, rr.uniform(-4, 4)), tile=4.0)
    nx, nz = max(2, int(W / 7) + 1), max(2, int(D / 7) + 1)
    for i in range(nx):                                              # snapped columns of different lengths
        for j in range(nz):
            if 0 < i < nx - 1 and 0 < j < nz - 1: continue
            if rr.random() < 0.3: continue
            L = rr.uniform(1.5, floors * 4.2 + 5)
            px, pz = x0 + W * i / (nx - 1), z0 + D * j / (nz - 1)
            gs.box((px, y - L / 2, pz), (0.45, L / 2, 0.45), R=_rot(rr.uniform(-3, 3), 0, rr.uniform(-3, 3)), tile=2.0)
            for r_ in range(rr.randint(1, 3)):                       # rebar out of the snapped end
                l2 = rr.uniform(1.0, 3.5)
                gr.box((px + rr.uniform(-0.3, 0.3), y - L - l2 / 2 + 0.3, pz + rr.uniform(-0.3, 0.3)), (0.05, l2 / 2, 0.05),
                       R=_rot(rr.uniform(-25, 25), rr.uniform(0, 180), rr.uniform(-25, 25)), tile=1.0)
    for k in range(rr.randint(3, 8)):                                # jagged broken wall spikes
        L = rr.uniform(3, 16); w = rr.uniform(0.6, 2.4)
        px = rr.uniform(x0, x1); pz = rr.choice((z0, z1)) if rr.random() < 0.5 else rr.uniform(z0, z1)
        if rr.random() < 0.5: px = rr.choice((x0, x1))
        gs.box((px, y - L / 2 + 0.5, pz), (w, L / 2, w * rr.uniform(0.3, 1.0)), R=_rot(rr.uniform(-12, 12), rr.uniform(0, 90), rr.uniform(-12, 12)), tile=3.0)
gs.write(A + "/Damage/BrokenEnds", M_RUIN)
gr.write(A + "/Damage/EndRebar", M_REBAR)
# --- big rubble clinging to the street underside and to the tower ends
g = Geo()
pts, _ = _sample(CITY_PRIMS, 380, flat, 1)
for p in pts:
    sz = rr.uniform(0.5, 2.2) * (1 if rr.random() < 0.85 else 1.8)
    g.box((p[0], p[1] - sz * 0.35, p[2]), (sz * rr.uniform(0.6, 1.4), sz * rr.uniform(0.3, 0.8), sz * rr.uniform(0.6, 1.4)),
          R=_rot(rr.uniform(-30, 30), rr.uniform(0, 180), rr.uniform(-30, 30)), tile=3.0)
pts, _ = _sample(TOWER_PRIMS, 300, side, 3)                                 # torn cladding jutting from the walls
for p in pts:
    sz = rr.uniform(0.6, 2.0)
    g.box(tuple(p), (sz * rr.uniform(0.5, 1.5), sz * rr.uniform(0.2, 0.6), sz * rr.uniform(0.5, 1.5)),
          R=_rot(rr.uniform(-50, 50), rr.uniform(0, 180), rr.uniform(-50, 50)), tile=3.0)
g.write(A + "/Damage/Rubble", M_RUIN)
# --- cables and torn pipes hanging down
g = Geo()
pts, _ = _sample(CITY_PRIMS + TOWER_PRIMS, 220, lambda a, n: flat(a, n), 6)
for p in pts:
    L = rr.uniform(15, 80); t = rr.uniform(0.12, 0.35)
    g.box((p[0] + rr.uniform(-1, 1), p[1] - L / 2, p[2] + rr.uniform(-1, 1)), (t, L / 2, t),
          R=_rot(rr.uniform(-5, 5), rr.uniform(0, 180), rr.uniform(-5, 5)), tile=1.0)
g.write(A + "/Damage/Cables", M_REBAR)
# scorched, cracked patches on the underside of the street (it faces down, towards us)
g = Geo()
pts, _ = _sample(CITY_PRIMS, 220, flat, 7)
for p in pts:
    w = rr.uniform(8, 30); ang = rr.uniform(0, math.pi); c_, s_ = math.cos(ang) * w / 2, math.sin(ang) * w / 2
    y = p[1] - 0.05
    g.quad([Gf.Vec3f(p[0] - c_ + s_, y, p[2] - s_ - c_), Gf.Vec3f(p[0] + c_ + s_, y, p[2] + s_ - c_),
            Gf.Vec3f(p[0] + c_ - s_, y, p[2] + s_ + c_), Gf.Vec3f(p[0] - c_ - s_, y, p[2] - s_ + c_)],
           [Gf.Vec2f(0, 0), Gf.Vec2f(1, 0), Gf.Vec2f(1, 1), Gf.Vec2f(0, 1)])
m = g.write(A + "/Damage/ScorchedCracks", M_DECAL)
m.GetPrim().CreateAttribute("primvars:doNotCastShadows", Sdf.ValueTypeNames.Bool).Set(True)


# ---------------------------------------------------------------- the open sky is BELOW: soft overcast light coming up from it,
#      so the undersides we look at are lit like the film's overcast ground (not black)
_sk = UsdLux.DistantLight.Define(stage, A + "/SkyBelow")
_sk.CreateIntensityAttr(120.0); _sk.CreateAngleAttr(30.0); _sk.CreateColorAttr(Gf.Vec3f(0.9, 0.9, 0.9))
_sk.GetPrim().CreateAttribute("xformOp:rotateXYZ", Sdf.ValueTypeNames.Float3).Set(Gf.Vec3f(70, 25, 0))
_sk.GetPrim().CreateAttribute("xformOpOrder", Sdf.ValueTypeNames.TokenArray, False, Sdf.VariabilityUniform).Set(Vt.TokenArray(["xformOp:rotateXYZ"]))
# the floating chunks keep their stone, but lose the bright frost caps (they read as white boxes in the haze)
_fc = stage.GetPrimAtPath("/World/FloatingChunks")
if _fc:
    for _ch in _fc.GetChildren():
        if _ch.GetChild("Frost"): UsdGeom.Imageable(_ch.GetChild("Frost")).MakeInvisible()

# ================================================================ 7) the rest of the reference film, turned upside down
# (the film's ground is our ceiling: everything below grows DOWN from it)
M_ROCK = _mat("M_Rock", "./textures/atmo_rock.png", roughness=0.95, tint=1.0, srgb=True)
M_PUFF = _pbr("M_Puff", "./textures/atmo_puff.png", tint=0.5, emis=16.0)
M_FALL = _pbr("M_Waterfall", "./textures/atmo_waterfall.png", tint=0.8, emis=25.0, rough=0.3)
M_DARK = _mat("M_Silhouette", color=(0.05, 0.05, 0.055), roughness=0.8)
M_RED = _mat("M_RedLight", color=(0.2, 0.0, 0.0), roughness=0.5, emissive=(40.0, 1.0, 0.6))
r7 = random.Random(2026)
CX, CZ = 300.0, 0.0                                       # middle of the whole upside-down basin
CITY_BOX = (100, 940, -300, 300)                          # the existing hanging city (x0, x1, z0, z1)
PLAZA_BOX = (-900, -120, -420, 420)                       # the overhead concrete plaza
STAIR_BOX = (-80, 280, -90, 90)                           # keep clear above the stairs
def _inside(x, z, b, pad=0): return b[0] - pad < x < b[1] + pad and b[2] - pad < z < b[3] + pad
def _free(x, z, pad=0): return not (_inside(x, z, CITY_BOX, pad) or _inside(x, z, PLAZA_BOX, pad) or _inside(x, z, STAIR_BOX, pad))

# 7a) the overhead plaza: a vast concrete slab with seams (we see its underside), debris lying on it
UsdGeom.Xform.Define(stage, A + "/Plaza")
g = Geo(); px0, px1, pz0, pz1 = PLAZA_BOX
g.box(((px0 + px1) / 2, CEIL + 1.5, (pz0 + pz1) / 2), ((px1 - px0) / 2, 1.5, (pz1 - pz0) / 2), tile=40.0)
None if REALISM else g.write(A + "/Plaza/Slab", _mat("M_PlazaOverhead", "./textures/atmo_plaza.png", roughness=0.9, tint=0.8, srgb=True))
g = Geo()
for k in range(260):                                       # shards and broken slabs lying on the (overhead) plaza
    x, z = r7.uniform(px0 + 20, px1 - 20), r7.uniform(pz0 + 20, pz1 - 20)
    big = r7.random() < 0.12
    L = r7.uniform(4, 14) * (3 if big else 1); w = r7.uniform(0.5, 3) * (2 if big else 1)
    g.box((x, CEIL - w * 0.4, z), (L / 2, w / 2, r7.uniform(0.6, 3) * (2 if big else 1)), R=_rot(r7.uniform(-10, 10), r7.uniform(0, 180), r7.uniform(-10, 10)), tile=3.0)
g.write(A + "/Plaza/Debris", M_RUIN_DARK)

# 7b) brutalist low-rise blocks covering the overhead ground all around (hanging down 6-30 m), some broken open
UsdGeom.Xform.Define(stage, A + "/Blocks")
g = Geo(); gd = Geo()
for i in range(-26, 27):
    for j in range(-26, 27):
        x, z = CX + i * 52 + r7.uniform(-8, 8), CZ + j * 52 + r7.uniform(-8, 8)
        d = math.hypot(x - CX, z - CZ)
        if d < 380 or d > 1450 or not _free(x, z, 30) or r7.random() < 0.18: continue
        for b in range(r7.randint(1, 3)):                 # 1-3 masses per block: L-shapes, courtyards, setbacks
            w, dp = r7.uniform(14, 44), r7.uniform(14, 44); h = r7.uniform(6, 30) * (1.6 if r7.random() < 0.1 else 1)
            ox, oz = r7.uniform(-10, 10), r7.uniform(-10, 10)
            facade = r7.random() < 0.6                     # most blocks show rows of dark windows, the rest bare concrete
            (gd if facade else g).box((x + ox, CEIL - h / 2, z + oz), (w / 2, h / 2, dp / 2), R=_rot(0, r7.choice((0, 90)) + r7.uniform(-2, 2), 0), tile=26.0 if facade else 8.0)
            if r7.random() < 0.35:                         # roof structures (pointing down)
                g.box((x + ox + r7.uniform(-w / 4, w / 4), CEIL - h - 1.5, z + oz + r7.uniform(-dp / 4, dp / 4)), (r7.uniform(2, 6), 1.5, r7.uniform(2, 6)), tile=4.0)
            if r7.random() < 0.25:                         # broken corner: a chunk sticking out
                g.box((x + ox + w / 2, CEIL - h * 0.7, z + oz - dp / 2), (r7.uniform(2, 6), r7.uniform(2, 6), r7.uniform(2, 6)),
                      R=_rot(r7.uniform(-30, 30), r7.uniform(0, 90), r7.uniform(-30, 30)), tile=4.0)
if not REALISM:
    g.write(A + "/Blocks/Concrete", M_RUIN)
    gd.write(A + "/Blocks/Dark", M_RUIN_DARK)

# 7c) the canyon: layered rock walls hanging down around the basin rim, with waterfalls
UsdGeom.Xform.Define(stage, A + "/Canyon")
g = Geo(); gw = Geo()
for k in range(46):
    a = 2 * math.pi * k / 46 + r7.uniform(-0.04, 0.04)
    R0 = r7.uniform(1550, 1800)
    x, z = CX + math.cos(a) * R0, CZ + math.sin(a) * R0
    W, Dp = r7.uniform(160, 260), r7.uniform(140, 260); H = r7.uniform(90, 190)
    yaw = -math.degrees(a)
    steps = r7.randint(3, 6)
    for s_ in range(steps):                                   # terraces: each lower strata step a bit narrower
        f = 1 - s_ * r7.uniform(0.08, 0.16)
        hh = H / steps
        g.box((x - math.cos(a) * s_ * r7.uniform(4, 14), CEIL + 20 - (s_ + 0.5) * hh, z - math.sin(a) * s_ * r7.uniform(4, 14)),
              (W * f / 2, hh / 2, Dp * f / 2), R=_rot(r7.uniform(-2, 2), yaw + r7.uniform(-6, 6), r7.uniform(-2, 2)), tile=64.0)
    if r7.random() < 0.3:                                     # a waterfall pouring off the rock face (towards the ceiling: gravity is up)
        fx, fz = x - math.cos(a) * (Dp / 2 + 1), z - math.sin(a) * (Dp / 2 + 1)
        ww = r7.uniform(8, 25); hh = H * r7.uniform(0.6, 0.95)
        tx, tz = -math.sin(a) * ww / 2, math.cos(a) * ww / 2
        yb = CEIL + 20 - H * 0.98
        gw.quad([Gf.Vec3f(fx - tx, yb, fz - tz), Gf.Vec3f(fx + tx, yb, fz + tz), Gf.Vec3f(fx + tx, yb + hh, fz + tz), Gf.Vec3f(fx - tx, yb + hh, fz - tz)],
                [Gf.Vec2f(0, 0), Gf.Vec2f(1, 0), Gf.Vec2f(1, 1), Gf.Vec2f(0, 1)])
g.write(A + "/Canyon/Walls", M_ROCK)
if gw.C: gw.write(A + "/Canyon/Waterfalls", M_FALL)

# 7d) the long dam wall on the far side, with power pylons hanging from it
UsdGeom.Xform.Define(stage, A + "/Dam")
g = Geo(); gp = Geo()
DZ = CZ - 1900
g.box((CX, CEIL - 25, DZ), (1500, 45, 30), tile=16.0)
for k in range(-9, 10):
    x = CX + k * 160
    L = 55
    gp.box((x, CEIL - 70 - L / 2, DZ + 20), (1.2, L / 2, 1.2), tile=2.0)                      # mast
    for c in (-1, 1):
        gp.box((x + c * 2.2, CEIL - 70 - L / 2, DZ + 20), (0.4, L / 2, 0.4), R=_rot(0, 0, c * 2.5), tile=2.0)
    for arm in (0.55, 0.8):                                                                        # cross arms
        gp.box((x, CEIL - 70 - L * arm, DZ + 20), (9 * (1.2 - arm * 0.5), 0.35, 0.35), tile=2.0)
for k in range(-8, 9):                                     # sagging wires between pylons
    x = CX + k * 160 + 80
    gp.box((x, CEIL - 70 - 55 * 0.8 + 3, DZ + 20), (80, 0.06, 0.06), tile=2.0)
g.write(A + "/Dam/Wall", M_RUIN_DARK)
gp.write(A + "/Dam/Pylons", M_DARK)

# 7e) the white tower redone: shaft with dark panels, domed head with a ring, rubble, smoke (smoke sinks: gravity is up)
WT = (PX - 520, PZ - 700)
UsdGeom.Xform.Define(stage, A + "/WhiteTower2")
for old in ("Shaft", "Cap", "Rubble"):
    if stage.GetPrimAtPath(A + "/WhiteTower/" + old): UsdGeom.Imageable(stage.GetPrimAtPath(A + "/WhiteTower/" + old)).MakeInvisible()
shaft = UsdGeom.Cylinder.Define(stage, A + "/WhiteTower2/Shaft")
shaft.CreateRadiusAttr(7.5); shaft.CreateHeightAttr(170.0); shaft.CreateAxisAttr("Y")
_place(shaft.GetPrim(), (WT[0], CEIL - 85, WT[1])); _bind(shaft.GetPrim(), M_WHITE)
head = UsdGeom.Sphere.Define(stage, A + "/WhiteTower2/Head")
head.CreateRadiusAttr(1.0); _place(head.GetPrim(), (WT[0], CEIL - 172, WT[1])); _bind(head.GetPrim(), M_WHITE)
UsdGeom.Xformable(head.GetPrim()).AddScaleOp().Set(Gf.Vec3f(13, 7, 13))
g = Geo()
g.box((WT[0], CEIL - 168, WT[1]), (14.5, 1.2, 14.5), R=_rot(0, 45, 0), tile=4.0)                 # ring under the dome
for k in range(7):                                                                                # dark vertical panels
    a = r7.uniform(0, 2 * math.pi); L = r7.uniform(20, 60); y = CEIL - r7.uniform(30, 150)
    g.box((WT[0] + math.cos(a) * 7.4, y, WT[1] + math.sin(a) * 7.4), (0.5, L / 2, r7.uniform(0.8, 2.0)), R=_rot(0, -math.degrees(a), 0), tile=4.0)
g.write(A + "/WhiteTower2/Panels", M_DARK)
g = Geo()
for k in range(70):                                                                               # wreckage lying around its foot
    a = r7.uniform(0, 2 * math.pi); d = r7.uniform(9, 45)
    L = r7.uniform(3, 16)
    g.box((WT[0] + math.cos(a) * d, CEIL - r7.uniform(0.5, 3), WT[1] + math.sin(a) * d), (L / 2, r7.uniform(0.4, 2), r7.uniform(1, 4)),
          R=_rot(r7.uniform(-25, 25), r7.uniform(0, 180), r7.uniform(-25, 25)), tile=3.0)
g.write(A + "/WhiteTower2/Wreckage", M_WHITE)

# 7f) cloud banks: crossed sprite clusters around the ruins, under the overhead ground and drifting from the tower head
UsdGeom.Xform.Define(stage, A + "/CloudBanks")
g = Geo()
def puff(x, y, z, w, h):
    for k in range(3):
        a = math.radians(k * 60 + r7.uniform(-10, 10)); tx, tz = math.cos(a) * w / 2, math.sin(a) * w / 2
        g.quad([Gf.Vec3f(x - tx, y - h / 2, z - tz), Gf.Vec3f(x + tx, y - h / 2, z + tz), Gf.Vec3f(x + tx, y + h / 2, z + tz), Gf.Vec3f(x - tx, y + h / 2, z - tz)],
               [Gf.Vec2f(0, 0), Gf.Vec2f(1, 0), Gf.Vec2f(1, 1), Gf.Vec2f(0, 1)])
n7 = 0
while n7 < 150:
    a = r7.uniform(0, 2 * math.pi); d = r7.uniform(300, 1600)
    x, z = CX + math.cos(a) * d, CZ + math.sin(a) * d
    if not _free(x, z, 10): continue
    w = r7.uniform(60, 180)
    puff(x, CEIL - r7.uniform(8, 60), z, w, w * r7.uniform(0.35, 0.55)); n7 += 1
for k in range(14):                                         # smoke from the tower head, sinking and spreading
    t = k / 13.0
    puff(WT[0] + r7.uniform(-6, 6) + t * 40, CEIL - 175 - t * 60, WT[1] + r7.uniform(-6, 6) + t * 25, 20 + t * 70, 14 + t * 30)
m = g.write(A + "/CloudBanks/Puffs", M_PUFF)
m.GetPrim().CreateAttribute("primvars:doNotCastShadows", Sdf.ValueTypeNames.Bool).Set(True)

# 7g) a whale-like creature gliding through the fog far away
UsdGeom.Xform.Define(stage, A + "/Whale")
def _ell(name, c, sc, mat):
    e = UsdGeom.Sphere.Define(stage, A + "/Whale/" + name); e.CreateRadiusAttr(1.0)
    _place(e.GetPrim(), c); UsdGeom.Xformable(e.GetPrim()).AddScaleOp().Set(Gf.Vec3f(*sc)); _bind(e.GetPrim(), mat)
WX, WY, WZ = PX - 700, 130.0, PZ + 1100
_ell("Body", (WX, WY, WZ), (38, 8, 9), M_DARK)
_ell("Head", (WX - 26, WY + 1, WZ), (14, 7, 8), M_DARK)
_ell("Tail", (WX + 34, WY + 1.5, WZ), (16, 3.5, 4), M_DARK)
g = Geo()
g.box((WX + 50, WY + 2, WZ), (3, 0.6, 12), R=_rot(0, 0, 8), tile=4.0)                               # flukes
g.box((WX - 8, WY - 5, WZ + 10), (6, 0.5, 9), R=_rot(25, 20, 0), tile=4.0)                         # pectoral fins
g.box((WX - 8, WY - 5, WZ - 10), (6, 0.5, 9), R=_rot(-25, -20, 0), tile=4.0)
g.write(A + "/Whale/Fins", M_DARK)

# 7h) one small blinking red light somewhere in the ruins (as in the film) - blinks on Play
red = UsdGeom.Sphere.Define(stage, A + "/RedBeacon")
red.CreateRadiusAttr(1.2); _place(red.GetPrim(), (CX + 260, CEIL - 32, CZ + 640)); _bind(red.GetPrim(), M_RED)
lt = UsdLux.SphereLight.Define(stage, A + "/RedBeacon/Glow")
lt.CreateRadiusAttr(1.0); lt.CreateColorAttr(Gf.Vec3f(1, 0.08, 0.05))
ia = lt.CreateIntensityAttr()
for f in range(0, 1441, 12):
    ia.Set(60000.0 if (f // 12) % 4 == 0 else 0.0, f)

if REALISM:
    exec(open(F + "upside_realism.py").read(), globals())
exec(open(F + "upside_mega.py").read(), globals())          # giant fragments, giant ring, mountains, bridge, dam
exec(open(F + "upside_traffic.py").read(), globals())       # hover cars, flying cars, VTOLs (press Play)

# ---------------------------------------------------------------- diagnostics for look-dev (read back from the folder)
try:
    _s = carb.settings.get_settings()
    _lines = ["fog " + str(_s.get("/rtx/fog/fogColor")) + " end " + str(_s.get("/rtx/fog/fogEndDist")),
              "sat " + str(_s.get("/rtx/post/colorcorr/saturation")) + " histogram " + str(_s.get("/rtx/post/histogram/enabled"))]
    for p in stage.Traverse():
        if "Light" in p.GetTypeName():
            _lines.append("%s | %s | %s | %s" % (p.GetPath(), p.GetAttribute("inputs:color").Get(), p.GetAttribute("inputs:intensity").Get(), UsdGeom.Imageable(p).ComputeVisibility()))
    open(F + "_diag.txt", "w").write("\n".join(_lines))
except Exception as e:
    print("diag skipped", e)

layer.Save()
stage.SetEditTarget(Usd.EditTarget(root))
print("Atmosphere ready: %d hanging ruins, clouds, broken ring, white tower.  atmo_off() / atmo_on() to compare." % n)
