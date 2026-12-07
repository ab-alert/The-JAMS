import math
from pxr import Gf
def set_cam(p, a):
    cam = cam_prim()
    if not cam: return
    # camera looks down -Z, so its Y rotation is the look direction + 180 degrees
    deg = math.degrees(a) + 180.0
    t = cam.GetAttribute("xformOp:translate")
    if t and t.Get() is not None:
        # p is where the camera should be in the current world frame (portal_hub moves /World, not the camera)
        _strong_set(t, Gf.Vec3d(p))
        for nm in ("xformOp:rotateYXZ", "xformOp:rotateXYZ", "xformOp:rotateZYX"):
            r = cam.GetAttribute(nm)
            if r and r.Get() is not None:
                _strong_set(r, Gf.Vec3d(0, deg, 0) if nm != "xformOp:rotateZYX" else Gf.Vec3d(0, deg, 0)); break
        return
    m = cam.GetAttribute("xformOp:transform")
    if m and m.Get() is not None:
        R = Gf.Matrix4d().SetRotate(Gf.Rotation(Gf.Vec3d(0, 1, 0), deg)); R.SetTranslateOnly(Gf.Vec3d(p)); _strong_set(m, R)
