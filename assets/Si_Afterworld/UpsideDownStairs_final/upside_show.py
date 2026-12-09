# THE ESCAPE - make the traffic, aircraft and people readable:
#   * brings the vehicles back if lite mode hid them, makes head/tail lights, fan glows and nav lights much brighter
#   * adds show cameras (viewport camera menu -> Cameras):
#       Cam_Crossing      close look at a crossing: lights, queues, people crossing (upside down)
#       Cam_Avenue        down the length of the avenue just under the cars
#       Cam_FollowCar     rides behind a car through the lights
#       Cam_FollowFlyer   follows a flying car in a sky lane under the hanging city
#       Cam_FollowVTOL    chases a VTOL / cargo hauler between the megastructures
# Own layer (Show_layer.usda), quick to run.   exec(open(r"<scene folder>/upside_show.py").read())
import math
import omni.usd
from pxr import Usd, UsdGeom, UsdShade, Sdf, Gf, Vt

import os as _os, omni.usd as _ou; F = _os.path.dirname(_ou.get_context().get_stage().GetRootLayer().realPath).replace("\\", "/") + "/"   # the folder of the opened scene
stage = omni.usd.get_context().get_stage()
root = stage.GetRootLayer()
LP = F + "Show_layer.usda"
layer = Sdf.Layer.FindOrOpen(LP) or Sdf.Layer.CreateNew(LP)
layer.Clear()
subs = [s_ for s_ in root.subLayerPaths if not s_.endswith("Show_layer.usda")]
subs.insert(0, "./Show_layer.usda")
root.subLayerPaths[:] = subs
CEIL, FRAMES, STEP = 236.0, 1440, 2

# 1) vehicles visible again (lite mode hides them in the session layer)
with Usd.EditContext(stage, stage.GetSessionLayer()):
    for p in ("/World/Atmosphere/Traffic", "/World/Street"):
        pr = stage.GetPrimAtPath(p)
        if pr: UsdGeom.Imageable(pr).MakeVisible()

stage.SetEditTarget(Usd.EditTarget(layer))
# 2) brighter lights on every vehicle
for path, val in (("/World/Atmosphere/Looks/M_HeadLight/pbr", (260.0, 265.0, 280.0)), ("/World/Atmosphere/Looks/M_TailLight/pbr", (240.0, 8.0, 6.0)),
                  ("/World/Atmosphere/Looks/M_FanGlow/pbr", (40.0, 120.0, 140.0)), ("/World/Atmosphere/Looks/M_NavRed/pbr", (300.0, 8.0, 8.0)),
                  ("/World/Atmosphere/Looks/M_NavWhite/pbr", (400.0, 400.0, 420.0))):
    sh = stage.GetPrimAtPath(path)
    if sh: UsdShade.Shader(sh).CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*val))
# the pedestrians get lighter clothes so they read against the dark street
for i, c in enumerate(((0.35, 0.35, 0.36), (0.55, 0.55, 0.53), (0.2, 0.2, 0.21), (0.7, 0.68, 0.64))):
    sh = stage.GetPrimAtPath("/World/Street/Looks/Coat%d/pbr" % i)
    if sh: UsdShade.Shader(sh).CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*c))

# 3) cameras
UsdGeom.Xform.Define(stage, "/World/ShowCams")
def cam(name, focal=18.0):
    c = UsdGeom.Camera.Define(stage, "/World/ShowCams/" + name)
    c.CreateFocalLengthAttr(focal); c.CreateHorizontalApertureAttr(36.0); c.CreateVerticalApertureAttr(20.25)
    c.CreateClippingRangeAttr(Gf.Vec2f(0.1, 100000.0))
    return c
def look(c, eye, tgt, t=None, up=(0, 1, 0)):
    M = Gf.Matrix4d().SetLookAt(Gf.Vec3d(*eye), Gf.Vec3d(*tgt), Gf.Vec3d(*up)).GetInverse()
    op = c.GetPrim().GetAttribute("xformOp:transform")
    if not op: op = UsdGeom.Xformable(c).AddTransformOp()
    else: op = UsdGeom.XformOp(op)
    op.Set(M) if t is None else op.Set(M, t)
look(cam("Cam_Crossing", 16.0), (492, 226, -8), (524, 235.5, 14))
look(cam("Cam_Avenue", 24.0), (280, 229, 4), (620, 235, 0))

def track(inst_path, pick):
    """positions + forward vectors of one instance over the timeline"""
    pi = UsdGeom.PointInstancer(stage.GetPrimAtPath(inst_path))
    if not pi: return None
    ids = pi.GetProtoIndicesAttr().Get(0) or pi.GetProtoIndicesAttr().Get()
    protos = [str(p) for p in pi.GetPrototypesRel().GetTargets()]
    pos0 = pi.GetPositionsAttr().Get(0)
    i = pick(ids, protos, pos0)
    if i is None: return None
    out = []
    for f in range(0, FRAMES + 1, STEP):
        p = pi.GetPositionsAttr().Get(f)[i]; q = pi.GetOrientationsAttr().Get(f)[i]
        rot = Gf.Rotation(Gf.Quatd(float(q.GetReal()), Gf.Vec3d(*[float(v) for v in q.GetImaginary()])))
        fw = rot.TransformDir(Gf.Vec3d(1, 0, 0)); up = rot.TransformDir(Gf.Vec3d(0, 1, 0))
        out.append((f, Gf.Vec3d(p[0], p[1], p[2]), fw, up))
    return out
def follow(name, tr, back, below, ahead, focal=24.0):
    if not tr: print("Show: no vehicle found for", name); return
    c = cam(name, focal)
    for f, p, fw, up in tr:
        eye = p - fw * back + Gf.Vec3d(0, -below, 0)
        look(c, eye, p + fw * ahead, f)

def first_with(word, ymin=-1e9, ymax=1e9):
    def pick(ids, protos, pos0):
        for i, k in enumerate(ids):
            if word in protos[k].split("/")[-1] and ymin < pos0[i][1] < ymax: return i
        return None
    return pick
follow("Cam_FollowCar", track("/World/Street/Cars", lambda ids, pr, p0: 3 if ids and len(ids) > 3 else None), 14, 4, 25, 22.0)
follow("Cam_FollowFlyer", track("/World/Atmosphere/Traffic/Vehicles", first_with("sky_", 0, 100)), 22, 4, 30, 24.0)
follow("Cam_FollowVTOL", track("/World/Atmosphere/Traffic/Vehicles", first_with("hauler") ) or
       track("/World/Atmosphere/Traffic/Vehicles", first_with("vtol")), 75, 18, 40, 28.0)
layer.Save()
stage.SetEditTarget(Usd.EditTarget(root))
print("Show: lights boosted, cameras in /World/ShowCams (viewport camera menu). Press Play with a Follow camera.")
