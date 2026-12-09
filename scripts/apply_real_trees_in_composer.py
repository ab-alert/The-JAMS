# Run in USD Composer: Window > Script Editor > paste > Run.
# Replaces the simple placeholder trees of the sunset Seattle with real trees from the
# NVIDIA asset library (the same files as Content browser > NVIDIA Assets > Vegetation > Trees).
#  - 506 trees, one PointInstancer, 6 species -> each species file is loaded once and instanced
#  - each library tree is auto-normalised (Y-up/Z-up, cm/m, base on the ground, 1 m tall);
#    the instancer then scales every tree to its own height (7-22 m)
#  - only your layer (seattle_city_jiayue.usda) is edited; run again any time, it is idempotent
#  - needs internet (assets stream from NVIDIA's content server). If a species can't load,
#    its placeholder tree stays.
import os
import omni.usd
from pxr import Usd, UsdGeom, Sdf, Gf

LAYER = r"C:\DSC553\The-JAMS\layers\seattle_city_jiayue.usda"
CITY = "../assets/Jiayue_Seattle_Day/seattle_sunset.usdc"
LIB = "https://omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/Vegetation/Trees/"
PROTOS = "/World/RuinedSeattle/Trees/Instancer/Protos"

# placeholder species in the city file -> library file to use (swap names freely, e.g. "Red_Maple": "Sugar_Maple",
# "Japanese_Cherry": "Japanese_Cherry", "Red_Oak": "Scarlet_Oak_fall" for autumn)
SWAP = {
    "Red_Maple": "Red_Maple",            # street trees
    "Sycamore": "Sycamore",              # street trees (London plane look)
    "Red_Oak": "Red_Oak",                # street trees
    "Douglas_Fir": "Douglas_Fir",        # Queen Anne hill / parks (Seattle's signature evergreen)
    "Red_Cedar": "Red_Cedar",            # Queen Anne hill
    "Japanese_Cherry": "Japanese_Cherry" # Seattle Center
}


def normaliser(url):
    """matrix that puts the asset's base at 0, centred, Z-up, 1 unit (= 1 m in the city) tall"""
    st = Usd.Stage.Open(url, Usd.Stage.LoadAll)
    if not st:
        raise RuntimeError("cannot open")
    root = st.GetDefaultPrim() or next(iter(st.GetPseudoRoot().GetChildren()))
    rng = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ["default", "render"]).ComputeWorldBound(root).ComputeAlignedRange()
    lo, hi = rng.GetMin(), rng.GetMax()
    yup = UsdGeom.GetStageUpAxis(st) == UsdGeom.Tokens.y
    if yup:
        H = hi[1] - lo[1]
        m = Gf.Matrix4d().SetTranslate(Gf.Vec3d(-(lo[0] + hi[0]) / 2, -lo[1], -(lo[2] + hi[2]) / 2))
        m = m * Gf.Matrix4d().SetRotate(Gf.Rotation(Gf.Vec3d(1, 0, 0), 90))
    else:
        H = hi[2] - lo[2]
        m = Gf.Matrix4d().SetTranslate(Gf.Vec3d(-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))
    m = m * Gf.Matrix4d().SetScale(1.0 / H)
    return m, root.GetPath(), H, UsdGeom.GetStageMetersPerUnit(st), yup


layer = Sdf.Layer.FindOrOpen(LAYER)
city = layer.GetPrimAtPath("/World/RuinedSeattle")
city.referenceList.explicitItems = [Sdf.Reference(CITY)]

done = []
for proto, lib in SWAP.items():
    url = LIB + lib + ".usd"
    try:
        m, root_path, H, mpu, yup = normaliser(url)
    except Exception as e:
        print(f"[trees] {lib}: could not load ({e}); keeping placeholder")
        continue
    pp = Sdf.Path(f"{PROTOS}/{proto}")
    Sdf.CreatePrimInLayer(layer, pp)
    fb = Sdf.CreatePrimInLayer(layer, pp.AppendChild("Fallback"))
    fb.active = False
    old = layer.GetPrimAtPath(pp.AppendChild("Library"))
    if old:
        del layer.GetPrimAtPath(pp).nameChildren["Library"]
    spec = Sdf.PrimSpec(layer.GetPrimAtPath(pp), "Library", Sdf.SpecifierDef, "Xform")
    spec.referenceList.explicitItems = [Sdf.Reference(url, root_path)]
    a = Sdf.AttributeSpec(spec, "xformOp:transform", Sdf.ValueTypeNames.Matrix4d)
    a.default = m
    o = Sdf.AttributeSpec(spec, "xformOpOrder", Sdf.ValueTypeNames.TokenArray, variability=Sdf.VariabilityUniform)
    o.default = ["xformOp:transform"]
    done.append(lib)
    print(f"[trees] {proto} -> {lib}  (height {H:.1f} units, {'Y' if yup else 'Z'}-up, mpu {mpu})")

layer.Save()
ctx = omni.usd.get_context()
if os.path.normcase(os.path.abspath(ctx.get_stage_url() or "")) != os.path.normcase(LAYER):
    ctx.open_stage(LAYER)
else:
    ctx.get_stage().Reload()
print(f"[trees] done: {len(done)}/{len(SWAP)} species replaced with library trees.")
