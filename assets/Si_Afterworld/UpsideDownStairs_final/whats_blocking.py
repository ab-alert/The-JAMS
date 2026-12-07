# Which objects are in front of / around UpsideCam right now?  Set the timeline to a blocked frame (e.g. 329), then run:
#   exec(open(r"<scene folder>/whats_blocking.py").read())
# It prints the objects the camera is inside of, or that fill the first 40 m in front of it (smallest first).
import omni.usd, omni.timeline
from pxr import Usd, UsdGeom, Gf

stage = omni.usd.get_context().get_stage()
tl = omni.timeline.get_timeline_interface()
t = Usd.TimeCode(tl.get_current_time() * stage.GetTimeCodesPerSecond())
cam = stage.GetPrimAtPath("/World/UpsideCam")
M = UsdGeom.Xformable(cam).ComputeLocalToWorldTransform(t)
eye = M.ExtractTranslation()
fwd = M.TransformDir(Gf.Vec3d(0, 0, -1)).GetNormalized()
probe = [eye + fwd * d for d in (0.0, 2, 5, 10, 20, 40)]
cache = UsdGeom.BBoxCache(t, [UsdGeom.Tokens.default_, UsdGeom.Tokens.render], True)
hits = []
for prim in stage.Traverse():
    if not prim.IsA(UsdGeom.Boundable) or prim.IsA(UsdGeom.PointInstancer): continue            # meshes, shapes AND lights
    if not UsdGeom.Imageable(prim).ComputeVisibility(t) == UsdGeom.Tokens.inherited: continue
    rng = cache.ComputeWorldBound(prim).ComputeAlignedRange()
    if rng.IsEmpty(): continue
    lo, hi = rng.GetMin(), rng.GetMax()
    for d, p in zip((0, 2, 5, 10, 20, 40), probe):
        if all(lo[k] - 0.5 <= p[k] <= hi[k] + 0.5 for k in range(3)):
            size = (hi - lo); vol = max(size[0], 0.1) * max(size[1], 0.1) * max(size[2], 0.1)
            hits.append((d, vol, str(prim.GetPath()), size)); break
hits = [h for h in hits if "/Protos/" not in h[2]]                       # model copies (moved away by fix_protos)
hits.sort(key=lambda h: (h[0], h[1]))
print("frame %.0f  camera at (%.1f, %.1f, %.1f)" % (t.GetValue(), eye[0], eye[1], eye[2]))
for d, vol, path, size in hits[:25]:
    print("  %3.0f m ahead | size %5.0f x %5.0f x %5.0f | %s" % (d, size[0], size[1], size[2], path))
if not hits: print("  nothing - the white is fog / light, not an object")
print("top-level prims:", ", ".join(p.GetName() for p in stage.GetPseudoRoot().GetChildren()))
print("lights near the camera:")
for prim in stage.Traverse():
    if "Light" in prim.GetTypeName():
        p = UsdGeom.Xformable(prim).ComputeLocalToWorldTransform(t).ExtractTranslation()
        if (p - eye).GetLength() < 300: print("  %-28s %-12s %.0f m away" % (prim.GetName(), prim.GetTypeName(), (p - eye).GetLength()))
