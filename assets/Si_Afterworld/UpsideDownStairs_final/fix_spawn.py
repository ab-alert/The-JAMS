# THE ESCAPE - put each world's Spawn (where you come out of the portal) right in its city.
# 1st choice: the Seattle file's own street-level camera (WalkerEyes / Street / Working ...), same place + view.
# Otherwise: the centre of the city, 2 m above its lowest buildings, looking across it.
#   exec(open(r"<scene folder>/fix_spawn.py").read())        then Ctrl+S, and re-run portal_live.py
import omni.usd
from pxr import Usd, UsdGeom, Gf

PREFER = ("WalkerEyes", "Street", "Working", "Walker", "Street", "ChasmLow", "Aerial", "CollapseOverview")
stage = omni.usd.get_context().get_stage()
stage.SetEditTarget(Usd.EditTarget(stage.GetRootLayer()))
T = Usd.TimeCode.Default()

def set_spawn(world, M):
    sp = stage.GetPrimAtPath("/World/Worlds/%s/Spawn" % world)
    parent = UsdGeom.Xformable(sp.GetParent()).ComputeLocalToWorldTransform(T)
    x = UsdGeom.Xformable(sp); x.ClearXformOpOrder()
    x.AddTransformOp(UsdGeom.XformOp.PrecisionDouble).Set(M * parent.GetInverse())

for world in ("RealSeattle", "BrokenSeattle"):
    content = stage.GetPrimAtPath("/World/Worlds/%s/Content" % world)
    if not content: continue
    cams = {}
    for p in Usd.PrimRange(content, Usd.PrimAllPrimsPredicate):
        if p.GetTypeName() == "Camera":
            try:
                with Usd.EditContext(stage, stage.GetSessionLayer()): p.SetActive(True)       # read it, then put it back
                cams[p.GetName()] = UsdGeom.Xformable(p).ComputeLocalToWorldTransform(T)
            finally:
                with Usd.EditContext(stage, stage.GetSessionLayer()): p.ClearActive()
    pick = next((n for n in PREFER if n in cams), next(iter(cams), None))
    if pick:
        M = cams[pick]
        R = Gf.Matrix4d(M); R.Orthonormalize()
        set_spawn(world, R)
        print("Spawn %s <- camera %s at %s" % (world, pick, tuple(round(v) for v in M.ExtractTranslation())))
        continue
    r = UsdGeom.BBoxCache(T, ["default", "render"]).ComputeWorldBound(content).ComputeAlignedRange()
    if r.IsEmpty(): print("Spawn %s: world is empty" % world); continue
    c, lo, hi = r.GetMidpoint(), r.GetMin(), r.GetMax()
    eye = Gf.Vec3d(c[0], lo[1] + 2.0, hi[2] - (hi[2] - lo[2]) * 0.15)
    M = Gf.Matrix4d().SetLookAt(eye, Gf.Vec3d(c[0], lo[1] + 2.0, c[2]), Gf.Vec3d(0, 1, 0)).GetInverse()
    set_spawn(world, M)
    print("Spawn %s <- city box (no camera found) at %s" % (world, tuple(round(v) for v in eye)))
stage.GetRootLayer().Save()
print("Spawns placed. Re-run portal_live.py, then fly through a portal.")
