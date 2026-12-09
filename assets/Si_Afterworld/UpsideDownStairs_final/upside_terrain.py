# THE ESCAPE - terrain around the upside-down city: low hills at the city's edge, then ranges of ridged mountains
# all around, hanging DOWN from the overhead ground (world rule). Cliffs (steep faces) and scree slopes get different rock.
# The old mesa "mountains" from upside_mega.py are hidden (the new terrain replaces them). Own layer, ~1 min.
#   exec(open(r"<scene folder>/upside_terrain.py").read())
#   terrain_off() / terrain_on()
import math
import numpy as np
import omni.usd, carb.settings
from pxr import Usd, UsdGeom, UsdShade, Sdf, Gf, Vt

import os as _os, omni.usd as _ou; F = _os.path.dirname(_ou.get_context().get_stage().GetRootLayer().realPath).replace("\\", "/") + "/"   # the folder of the opened scene
stage = omni.usd.get_context().get_stage()
root = stage.GetRootLayer()
LP = F + "Terrain_layer.usda"
layer = Sdf.Layer.FindOrOpen(LP) or Sdf.Layer.CreateNew(LP)
layer.Clear()
subs = [s_ for s_ in root.subLayerPaths if not s_.endswith("Terrain_layer.usda")]
subs.insert(0, "./Terrain_layer.usda")
root.subLayerPaths[:] = subs
stage.SetEditTarget(Usd.EditTarget(layer))
def _fog(end, dens):
    s_ = carb.settings.get_settings(); s_.set_float("/rtx/fog/fogEndDist", end); s_.set_float("/rtx/fog/fogDistanceDensity", dens); s_.set_float_array("/rtx/fog/fogColor", [0.08, 0.081, 0.083])
def terrain_off(): stage.MuteLayer(layer.identifier); _fog(1800.0, 0.45); print("Terrain: off")
def terrain_on(): stage.UnmuteLayer(layer.identifier); _fog(4500.0, 0.35); print("Terrain: on")

CEIL = 236.0
TR = "/World/Terrain"
UsdGeom.Xform.Define(stage, TR); UsdGeom.Scope.Define(stage, TR + "/Looks")
# the content of the world (city, plaza, ring, bridge, dam ...) stays clear: hills start at its edge, mountains further out
BX0, BX1, BZ0, BZ1 = -900.0, 940.0, -420.0, 420.0
X0, X1, Z0, Z1, CELL = -3600.0, 4200.0, -3700.0, 3700.0, 25.0

# ----------------------------------------------------------------------- height field
rng = np.random.default_rng(1129)
xs = np.arange(X0, X1 + CELL, CELL); zs = np.arange(Z0, Z1 + CELL, CELL)
X, Z = np.meshgrid(xs, zs, indexing="ij")
def vnoise(scale, seed, WX=None, WZ=None):
    """smooth value noise, each layer on a rotated grid (no axis-aligned ridges)"""
    r = np.random.default_rng(seed); ang = r.uniform(0, math.pi)
    XX = X if WX is None else X + WX; ZZ = Z if WZ is None else Z + WZ
    u = (XX * math.cos(ang) - ZZ * math.sin(ang)) / scale; v = (XX * math.sin(ang) + ZZ * math.cos(ang)) / scale
    u = u - u.min(); v = v - v.min()
    g = r.random((int(u.max()) + 3, int(v.max()) + 3))
    iu, iv = u.astype(int), v.astype(int); tu, tv = u - iu, v - iv
    tu, tv = tu * tu * (3 - 2 * tu), tv * tv * (3 - 2 * tv)
    a = g[iu, iv] * (1 - tu) + g[iu + 1, iv] * tu; b = g[iu, iv + 1] * (1 - tu) + g[iu + 1, iv + 1] * tu
    return a * (1 - tv) + b * tv
WARPX = WARPZ = None
def ridged(base, octaves, seed):
    s, amp, tot = 0.0, 1.0, 0.0
    for o in range(octaves):
        n = 1.0 - np.abs(vnoise(base / 2 ** o, seed + o, WARPX, WARPZ) * 2 - 1)
        s = s + (n ** 2) * amp; tot += amp; amp *= 0.5
    return s / tot
def fbm(base, octaves, seed):
    s, amp, tot = 0.0, 1.0, 0.0
    for o in range(octaves):
        s = s + vnoise(base / 2 ** o, seed + o) * amp; tot += amp; amp *= 0.5
    return s / tot
def sstep(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
dx = np.maximum(np.maximum(BX0 - X, X - BX1), 0); dz = np.maximum(np.maximum(BZ0 - Z, Z - BZ1), 0)
d = np.sqrt(dx ** 2 + dz ** 2)                                                   # distance from the world's content
WARPX = (fbm(1400, 3, 60) - 0.5) * 900; WARPZ = (fbm(1400, 3, 61) - 0.5) * 900     # bend the ranges
d = d + (fbm(700, 3, 62) - 0.5) * 500 * sstep(0, 400, d)                              # irregular edge of the basin
d = np.maximum(d, 0)
hills = 28.0 * sstep(120, 520, d) * (0.35 + 0.65 * fbm(420, 4, 10))
mount = sstep(700, 1400, d) * (180 + 620 * ridged(1500, 5, 20) ** 1.3) * (0.75 + 0.5 * fbm(2600, 2, 30))
peaks = sstep(2200, 3000, d) * 350 * ridged(900, 3, 40)
H = hills + mount + peaks
H += 6.0 * (fbm(90, 3, 50) - 0.5) * sstep(100, 400, d)                          # small-scale roughness
Y = CEIL + 1.5 - H                                                               # hanging down; inside the world it hides behind the ground

# ----------------------------------------------------------------------- mesh: cliffs (steep) and scree (gentle) as two meshes
nx, nz = len(xs), len(zs)
P = np.stack([X, Y, Z], -1).reshape(-1, 3)
cliff_f, scree_f = [], []
for i in range(nx - 1):
    for j in range(nz - 1):
        a, b, c, e = i * nz + j, (i + 1) * nz + j, (i + 1) * nz + j + 1, i * nz + j + 1
        hmax = max(H[i, j], H[i + 1, j], H[i + 1, j + 1], H[i, j + 1])
        if hmax < 0.5: continue                                                   # flat inside the world: skip
        slope = (max(Y.flat[[a, b, c, e]]) - min(Y.flat[[a, b, c, e]])) / CELL
        (cliff_f if slope > 0.9 else scree_f).append((a, b, c, e))
def mesh(path, faces, mat, uvmode):
    if not faces: return
    used = sorted(set(v for f in faces for v in f)); remap = {v: k for k, v in enumerate(used)}
    pts = P[used]
    m = UsdGeom.Mesh.Define(stage, path)
    m.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(pts.astype(np.float32)))
    m.CreateFaceVertexCountsAttr(Vt.IntArray([4] * len(faces)))
    m.CreateFaceVertexIndicesAttr(Vt.IntArray([remap[v] for f in faces for v in f]))
    m.CreateSubdivisionSchemeAttr("none"); m.CreateDoubleSidedAttr(True)
    if uvmode == "cliff": uv = np.stack([(pts[:, 0] + pts[:, 2]) / 90.0, pts[:, 1] / 60.0], -1)
    else: uv = np.stack([pts[:, 0] / 70.0, pts[:, 2] / 70.0], -1)
    pv = UsdGeom.PrimvarsAPI(m).CreatePrimvar("st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.vertex)
    pv.Set(Vt.Vec2fArray.FromNumpy(uv.astype(np.float32)))
    UsdShade.MaterialBindingAPI.Apply(m.GetPrim()).Bind(mat)
def mat(name, tex, tint, rough=0.92):
    mp = TR + "/Looks/" + name
    mm = UsdShade.Material.Define(stage, mp)
    p = UsdShade.Shader.Define(stage, mp + "/pbr"); p.CreateIdAttr("UsdPreviewSurface")
    p.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(rough)
    st = UsdShade.Shader.Define(stage, mp + "/st"); st.CreateIdAttr("UsdPrimvarReader_float2"); st.CreateInput("varname", Sdf.ValueTypeNames.Token).Set("st")
    t = UsdShade.Shader.Define(stage, mp + "/tex"); t.CreateIdAttr("UsdUVTexture")
    t.CreateInput("file", Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath(tex))
    t.CreateInput("st", Sdf.ValueTypeNames.Float2).ConnectToSource(st.ConnectableAPI(), "result")
    t.CreateInput("wrapS", Sdf.ValueTypeNames.Token).Set("repeat"); t.CreateInput("wrapT", Sdf.ValueTypeNames.Token).Set("repeat")
    t.CreateInput("scale", Sdf.ValueTypeNames.Float4).Set(Gf.Vec4f(tint, tint, tint, 1))
    t.CreateOutput("rgb", Sdf.ValueTypeNames.Float3)
    p.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).ConnectToSource(t.ConnectableAPI(), "rgb")
    p.CreateOutput("surface", Sdf.ValueTypeNames.Token)
    mm.CreateSurfaceOutput().ConnectToSource(p.ConnectableAPI(), "surface")
    return mm
M_CLIFF = mat("Cliff", "./textures/atmo_rock.png", 0.45)
M_SCREE = mat("Scree", "./textures/atmo_ground_broken.png", 0.42)
mesh(TR + "/Cliffs", cliff_f, M_CLIFF, "cliff")
mesh(TR + "/Slopes", scree_f, M_SCREE, "scree")

# the old mesa mountains are replaced; a little less haze so the ranges read through it
pr = stage.GetPrimAtPath("/World/Atmosphere/Mega/Mountains")
if pr: UsdGeom.Imageable(pr).MakeInvisible()
_fog(4500.0, 0.35)                                                               # thinner haze so the ranges read
layer.Save()
stage.SetEditTarget(Usd.EditTarget(root))
print("Terrain: %d cliff + %d slope faces, highest peak hangs %.0f m - terrain_off()/terrain_on()" % (len(cliff_f), len(scree_f), H.max()))
