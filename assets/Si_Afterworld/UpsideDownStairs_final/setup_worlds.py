# THE ESCAPE - reset the portal destinations to the two Seattle worlds and delete the placeholder worlds.
#
#   before:  Upside --Portal_1--> "Seattle" (FoldingCity placeholder) --Portal_2--> "Jurassic" --Portal_3--> Upside
#   after:   Upside --Portal_1--> RealSeattle (Cesium, clipped) --Portal_2--> BrokenSeattle --Portal_3--> Upside
#
# What it does
#   1. backs up the main file (UpsideDownStairs_v3_beforeWorlds.usda)
#   2. deletes the placeholder worlds under /World/Worlds (Jurassic, the old Seattle, Aquarium) from every layer
#   3. creates  /World/Worlds/RealSeattle   and  /World/Worlds/BrokenSeattle   (Xforms, far apart so they never overlap)
#      each with  Content  (put the world in here)  and  Spawn  (where you step out of the portal - move it freely)
#   4. optional: moves the Cesium tileset(s) of this stage into RealSeattle/Content
#   5. re-points the three portals: 1 -> RealSeattle, 2 -> BrokenSeattle, 3 -> back to portal 1;
#      portal 2 is placed in RealSeattle and portal 3 in BrokenSeattle, 40 m in front of each Spawn
#   6. fixes the portal behaviour script so it works from THIS computer's folder (it pointed at D:/DSC553/...)
#   exec(open(r"<scene folder>/setup_worlds.py").read())          then Ctrl+S
import os, shutil
import omni.usd, omni.kit.commands
from pxr import Usd, UsdGeom, Sdf, Gf

REMOVE = ("Jurassic", "Seattle", "Aquarium")          # placeholder worlds to delete from /World/Worlds
NEW = {"RealSeattle": (0.0, 0.0, 20000.0),            # where each world sits (m) - far from the Upside and each other
       "BrokenSeattle": (0.0, 0.0, 40000.0)}
BROKEN_FILE = ""                                      # e.g. r"C:\...\Seattle_broken.usd" to reference it in; "" = add later
MOVE_CESIUM = True                                    # move this stage's Cesium tileset(s) into RealSeattle/Content
P1 = "/World/Portals/Portal_1_UpsideDown_to_RealWorld"
P2 = "/World/Portals/Portal_2_RealWorld_to_Nature"
P3 = "/World/Portals/Portal_3_Nature_to_UpsideDown"

stage = omni.usd.get_context().get_stage()
root = stage.GetRootLayer()
F = os.path.dirname(root.realPath).replace("\\", "/") + "/"
T = Usd.TimeCode.Default()

# 1) backup
bak = os.path.splitext(root.realPath)[0] + "_beforeWorlds.usda"
if not os.path.exists(bak): root.Export(bak)
print("Worlds: backup ->", bak)

# 2) delete the placeholder worlds (every layer that defines them)
for name in REMOVE:
    path = Sdf.Path("/World/Worlds/" + name)
    for lay in stage.GetLayerStack(includeSessionLayers=True):
        if lay.GetPrimAtPath(path):
            parent = lay.GetPrimAtPath(path.GetParentPath())
            del parent.nameChildren[name]
            if not lay.anonymous: lay.Save()
            print("Worlds: deleted", path, "from", os.path.basename(lay.realPath or lay.identifier))

# 3) the two Seattle worlds
stage.SetEditTarget(Usd.EditTarget(root))
UsdGeom.Xform.Define(stage, "/World/Worlds")
for name, off in NEW.items():
    w = UsdGeom.Xform.Define(stage, "/World/Worlds/" + name)
    w.ClearXformOpOrder(); w.AddTranslateOp(UsdGeom.XformOp.PrecisionDouble).Set(Gf.Vec3d(*off))
    UsdGeom.Xform.Define(stage, "/World/Worlds/%s/Content" % name)
    sp = UsdGeom.Xform.Define(stage, "/World/Worlds/%s/Spawn" % name)
    if not sp.GetOrderedXformOps(): sp.AddTranslateOp(UsdGeom.XformOp.PrecisionDouble).Set(Gf.Vec3d(0, 2.0, 0))
    print("Worlds: ready  /World/Worlds/%s  (Content + Spawn) at %s" % (name, off))
if BROKEN_FILE:
    c = stage.GetPrimAtPath("/World/Worlds/BrokenSeattle/Content")
    c.GetReferences().ClearReferences(); c.GetReferences().AddReference(BROKEN_FILE.replace("\\", "/"))
    print("Worlds: BrokenSeattle references", BROKEN_FILE)

# 4) Cesium tileset(s) -> RealSeattle/Content
if MOVE_CESIUM:
    tiles = [p for p in stage.Traverse() if "Tileset" in p.GetTypeName() and not str(p.GetPath()).startswith("/World/Worlds/RealSeattle")]
    for p in tiles:
        dst = "/World/Worlds/RealSeattle/Content/" + p.GetName()
        omni.kit.commands.execute("MovePrim", path_from=str(p.GetPath()), path_to=dst)
        print("Worlds: moved Cesium tileset", p.GetPath(), "->", dst)
    if not tiles: print("Worlds: no Cesium tileset found - drag your clipped Seattle tileset onto /World/Worlds/RealSeattle/Content")

# 5) portals
def wx(p): return UsdGeom.Xformable(p).ComputeLocalToWorldTransform(T)
def place_in_front(portal_path, spawn_path, ahead=40.0):
    pr, sp = stage.GetPrimAtPath(portal_path), stage.GetPrimAtPath(spawn_path)
    if not pr or not sp: return
    S = wx(sp); fwd = -Gf.Vec3d(S[2][0], S[2][1], S[2][2]).GetNormalized()
    target = S.ExtractTranslation() + fwd * ahead
    parentM = wx(pr.GetParent())
    M = wx(pr); M.SetTranslateOnly(target)
    local = M * parentM.GetInverse()
    x = UsdGeom.Xformable(pr); x.ClearXformOpOrder(); x.AddTransformOp(UsdGeom.XformOp.PrecisionDouble).Set(local)
def set_dest(path, dest, arrive):
    pr = stage.GetPrimAtPath(path)
    if not pr: print("Worlds: portal not found", path); return
    pr.CreateAttribute("portal:destWorld", Sdf.ValueTypeNames.String).Set(dest)
    pr.CreateAttribute("portal:arrivePortal", Sdf.ValueTypeNames.String).Set(arrive)
    pr.CreateAttribute("omni:scripting:scripts", Sdf.ValueTypeNames.AssetArray).Set(Sdf.AssetPathArray([Sdf.AssetPath(F + "portal_behavior.py")]))
set_dest(P1, "RealSeattle", "/World/Worlds/RealSeattle/Spawn")
set_dest(P2, "BrokenSeattle", "/World/Worlds/BrokenSeattle/Spawn")
set_dest(P3, "", P1)
place_in_front(P2, "/World/Worlds/RealSeattle/Spawn")
place_in_front(P3, "/World/Worlds/BrokenSeattle/Spawn")
print("Worlds: portal 1 -> RealSeattle, portal 2 (now in RealSeattle) -> BrokenSeattle, portal 3 (now in BrokenSeattle) -> Upside")

# 6) behaviour script: folder of THIS scene instead of D:/DSC553/...
bp = F + "portal_behavior.py"
if os.path.exists(bp):
    src = open(bp, encoding="utf-8").read()
    if 'FOLDER = "D:/DSC553/UpsideDownStairs_final/"' in src:
        shutil.copyfile(bp, bp + ".bak")
        src = src.replace('FOLDER = "D:/DSC553/UpsideDownStairs_final/"',
                          'import os as _os\ndef _folder():\n    return _os.path.dirname(omni.usd.get_context().get_stage().GetRootLayer().realPath).replace("\\\\", "/") + "/"')
        src = src.replace('open(FOLDER + "composer_frame_receiver.py")', 'open(_folder() + "composer_frame_receiver.py")')
        open(bp, "w", encoding="utf-8").write(src)
        print("Worlds: portal_behavior.py now uses this computer's folder (backup .bak)")

root.Save()
print("Worlds: done. Next: put the clipped Cesium Seattle in RealSeattle/Content and the broken Seattle in "
      "BrokenSeattle/Content, move each Spawn to where you want to step out, Ctrl+S, then Play.")
