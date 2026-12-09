# THE ESCAPE - FINAL LIGHTING (v2): recover environment midtones + shadow detail WITHOUT brightening the portal.
# No geometry, no plants, no animation, fog untouched, TDScreen / portal material / portal energy untouched.
#
#   AMBIENT   ColdAmbient stays and becomes a broad cool moonlight (blue-grey) strong enough to read facades, concrete,
#             beams, vines, roads, hanging infrastructure - while the sun keeps the strong directional shadows.
#   FILL      one very soft, wide cool "MoonFill" DistantLight from above / camera side (big angle = soft shadows), so
#             surfaces separate by orientation instead of all being lit equally.
#   RIM       a cool rim from behind the shot separates the hanging towers from the haze (midground silhouettes read).
#   PORTAL    a restrained blue rect light at the portal opening (invisible to the camera, no glow sprite) softly reveals
#             nearby walls, road, structure and plants - the portal feels physically in the space.
#   MATERIALS dark concrete / facades a bit lighter so they are not RGB-black; vegetation lifted into deep forest /
#             blue-green with a slight cool sheen on leaves (never bright green); bioluminescence untouched.
#   WINDOWS   the brightest emissive surfaces capped so they read as lights, not clipped white (never raised).
#   GRADE     ACES tone mapping (highlights roll off - the bright upper sky / fog stays detailed), contrast 1.0,
#             a small exposure nudge only.
#
# Writes into upside_final_light_layer.usda (replaces the previous final-light pass).   final_light_off() / final_light_on()
# Live tuning while looking through UpsideCam (re-writes the layer, a few seconds):
#   light_tune(ambient=1.0, fill=1.0, rim=1.0, portal=1.0, arch=1.0, veg=1.0, exposure=1.0)     each value x this
# After reopening the scene: run upside_sun.py (if you use it), then final_light_grade().
#   exec(open(r"<scene folder>/upside_final_light.py").read())
import os, re, math
import numpy as np
import omni.usd, carb.settings
from pxr import Usd, UsdGeom, UsdLux, UsdShade, Sdf, Gf, Vt

# ------------------------------------------------------------------ knobs
AMBIENT = 3.0               # ColdAmbient intensity x this (of its current value without this layer)
AMBIENT_COLOR = (0.62, 0.70, 0.86)      # moonlight blue-grey
FILL = 220.0                # soft cool MoonFill DistantLight intensity
FILL_ANGLE = 25.0           # degrees: big = very soft shadows
RIM = 320.0                 # cool rim DistantLight intensity
PORTAL_FILL = 35.0          # blue rect light at the portal (restrained)
PORTAL_COLOR = (0.42, 0.50, 1.0)
ARCH = 1.35                 # dark architecture albedo x this
VEG = 1.6                   # vegetation albedo x this (capped so it stays dark green)
VEG_MAX = 0.085             # no vegetation colour channel above this (linear)
EMIS_CAP = 14.0             # big emissive surfaces (windows, panels) capped here
EMIS_CAP_SMALL = 30.0       # small highlights (signals, beacons, LEDs, nav lights)
EXPOSURE = 1.08             # small nudge only
CONTRAST = 1.0
SAT = 0.55
TONEMAP_OP = 6              # ACES
HERO_RIM = 140.0

stage = omni.usd.get_context().get_stage()
root = stage.GetRootLayer()
def _locate():
    for c in ("/World", "/World/Afterworld", "/World/AfterWorld"):
        if stage.GetPrimAtPath(c + "/HangingCity/Towers"): return c
    for p in stage.Traverse():
        if p.GetName() == "HangingCity" and stage.GetPrimAtPath(str(p.GetPath()) + "/Towers"): return str(p.GetParent().GetPath())
    return "/World"
BASE = _locate()
BASE_PRIM = stage.GetPrimAtPath(BASE)
BINV = np.linalg.inv(np.array(UsdGeom.Xformable(BASE_PRIM).ComputeLocalToWorldTransform(Usd.TimeCode.Default()), dtype=float))
def _named(name):
    for top in (BASE_PRIM, stage.GetPrimAtPath("/World"), stage.GetPseudoRoot()):
        if not top: continue
        for p in Usd.PrimRange(top):
            if p.GetName() == name and "/Worlds/" not in str(p.GetPath()): return str(p.GetPath())
    return BASE + "/" + name
_N = {n: _named(n) for n in ("UpsideCam", "AntiGravityStairs", "Portals", "TDScreen", "ColdAmbient", "Rim")}
def _upside_folder():
    rd = os.path.dirname(root.realPath)
    cands = [rd]
    try:
        for spec in stage.GetPrimAtPath(BASE + "/HangingCity").GetPrimStack():
            if spec.layer.realPath: cands.append(os.path.dirname(spec.layer.realPath))
    except Exception: pass
    cands.append(os.path.join(rd, "assets", "Si_Afterworld", "UpsideDownStairs_final"))
    for need in (("textures", "upside_atmosphere.py"), ("textures",)):
        for d in cands:
            if all(os.path.exists(os.path.join(d, n)) for n in need): return d
    return rd
def _rel_to_root(path):
    try:
        r = os.path.relpath(path, os.path.dirname(root.realPath)).replace("\\", "/")
        return r if r.startswith("..") else "./" + r
    except ValueError:
        return path
F = _upside_folder().replace("\\", "/") + "/"
LNAME = "upside_final_light_layer.usda"
LP = F + LNAME
layer = Sdf.Layer.FindOrOpen(LP) or Sdf.Layer.CreateNew(LP)
layer.Clear()                                # everything below reads the scene WITHOUT this layer's old values
subs = [s_ for s_ in root.subLayerPaths if not s_.endswith(LNAME)]
subs.insert(0, _rel_to_root(LP))
root.subLayerPaths[:] = subs
T = Usd.TimeCode.Default()
S = carb.settings.get_settings()
_g = globals()

PROTECT = ("AntiGravityStairs", "UpsideCam", "TDScreen", "Portals", "PortalSystem", "RealSeattle", "BrokenSeattle")
def protected(path):
    s = str(path)
    return s.startswith("/OmniverseKit") or any(p in PROTECT or p.startswith("Portal") for p in s.split("/"))
def walk(prim):
    it = iter(Usd.PrimRange(prim, Usd.TraverseInstanceProxies(Usd.PrimAllPrimsPredicate)))
    for p in it:
        if protected(p.GetPath()): it.PruneChildren(); continue
        yield p
SCAN = stage.GetPseudoRoot() if BASE == "/World" else BASE_PRIM

# ------------------------------------------------------------------ what is in the scene (original values)
SMALL = re.compile(r"(Lit(Red|Amber|Green|Walk)|Led|Beacon|Hazard|Nav|Strobe|Signal|Lens|Heart|Pod|Berry|Spore|Bio|Glow)", re.I)
VEGN = re.compile(r"(leaf|leaves|moss|vine|bark|stem|tendril|monstera|banana|alocasia|palm|stalk|beard|root|plant|fern|foliage|tropical)", re.I)
ARCHN = re.compile(r"(Facade|Stone|Ceiling|Concrete|Painted|Oxidised|Steel|Beam|Tower|Building|Wall|Road|Asphalt|Metal|Slab|Pipe)", re.I)
emis, veg, arch_c, arch_t, arch_o = [], [], [], [], []
def _scan(p):
    mname = p.GetParent().GetName()
    if re.search(r"(TD|Portal|Screen|Hero)", mname): return          # portal + hero handled separately / untouched
    sh = UsdShade.Shader(p); sid = sh.GetIdAttr().Get() if sh.GetIdAttr() else None
    if sid == "UsdPreviewSurface":
        e_ = sh.GetInput("emissiveColor")
        lit = bool(e_) and not e_.HasConnectedSource() and e_.Get() is not None and max(e_.Get()) > 0.5
        if lit: emis.append((e_, Gf.Vec3f(e_.Get()), bool(SMALL.search(mname)), "c"))
        d_ = sh.GetInput("diffuseColor")
        if d_ and not d_.HasConnectedSource() and d_.Get() is not None and not lit:
            if VEGN.search(mname): veg.append((sh, Gf.Vec3f(d_.Get())))
            elif ARCHN.search(mname) and max(d_.Get()) < 0.35: arch_c.append((d_, Gf.Vec3f(d_.Get())))
    elif sid == "UsdUVTexture":
        s_ = sh.GetInput("scale")
        if p.GetName() in ("emis", "emissive"):
            if s_ and s_.Get() is not None: emis.append((s_, s_.Get(), False, "tex"))
        elif p.GetName() in ("albedo", "diffuse", "color") and ARCHN.search(mname):
            arch_t.append((sh, s_.Get() if s_ and s_.Get() is not None else Gf.Vec4f(1, 1, 1, 1)))
    elif not sid:                            # OmniPBR (MDL)
        i_ = sh.GetInput("emissive_intensity")
        if i_ and i_.Get() is not None and float(i_.Get()) > 0 and not i_.HasConnectedSource():
            emis.append((i_, float(i_.Get()), bool(SMALL.search(mname)), "omni"))
        if ARCHN.search(mname):
            dt = sh.GetInput("diffuse_tint")
            arch_o.append((sh, Gf.Vec3f(dt.Get()) if dt and dt.Get() is not None else Gf.Vec3f(1, 1, 1)))
for p in walk(SCAN):
    if not p.IsValid() or p.GetTypeName() != "Shader": continue
    try: _scan(p)
    except Exception as e: print("   skipped", p.GetPath(), "-", str(e).splitlines()[0][:80])
amb = stage.GetPrimAtPath(_N["ColdAmbient"])
AMB0 = float(amb.GetAttribute("inputs:intensity").Get() or 60.0) if amb and amb.GetAttribute("inputs:intensity") else None
cp = stage.GetPrimAtPath(_N["UpsideCam"])
def cam_mean():
    if not cp: return np.array([1.0, 0, 0]), np.zeros(3)
    ts = set()
    for op in UsdGeom.Xformable(cp).GetOrderedXformOps(): ts.update(op.GetAttr().GetTimeSamples())
    c0, c1 = (min(ts), max(ts)) if ts else (0.0, 1440.0)
    fw, pos = np.zeros(3), np.zeros(3)
    for f in np.linspace(c0, c1, 24):
        M_ = np.array(UsdGeom.Xformable(cp).ComputeLocalToWorldTransform(Usd.TimeCode(float(f))), dtype=float) @ BINV
        fw += -M_[2, :3] / (np.linalg.norm(M_[2, :3]) + 1e-9); pos += M_[3, :3]
    return fw / (np.linalg.norm(fw) + 1e-9), pos / 24
CAM_FW, CAM_POS = cam_mean()
def portal_frame():
    """centre, outward normal (toward the camera side) and size of the visible portal (TDScreen, else Portal_1)"""
    for q in (_N["TDScreen"], _N["Portals"]):
        pr = stage.GetPrimAtPath(q)
        if not pr: continue
        r = UsdGeom.BBoxCache(T, ["default", "render"], True).ComputeWorldBound(pr).ComputeAlignedRange()
        if r.IsEmpty(): continue
        lo, hi = np.array(r.GetMin(), dtype=float), np.array(r.GetMax(), dtype=float)
        C = np.array([[x, y, z, 1.0] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]) @ BINV
        lo, hi = C[:, :3].min(0), C[:, :3].max(0); sz = hi - lo; c = (lo + hi) / 2
        ax = int(np.argmin(sz)); n = np.zeros(3); n[ax] = 1.0
        if np.dot(CAM_POS - c, n) < 0: n = -n
        return c, n, float(max(sz[(ax + 1) % 3], sz[(ax + 2) % 3])), q
    return None

def frame_from_z(z):
    z = np.asarray(z, float); z /= np.linalg.norm(z) + 1e-9
    x = np.cross([0, 1.0, 0], z)
    if np.linalg.norm(x) < 1e-3: x = np.cross([1.0, 0, 0], z)
    x /= np.linalg.norm(x); return x, np.cross(z, x), z
def m4(X, Y, Z, p=(0, 0, 0)): return Gf.Matrix4d(*[float(v) for v in (*X, 0, *Y, 0, *Z, 0, *p, 1)])
def scaled(v, k, cap=None):
    out = [float(c) * k for c in v]
    if cap is not None: out = [min(cap, c) for c in out]
    return type(v)(*out)
PF = portal_frame()

# ------------------------------------------------------------------ write the layer
def apply(mult):
    stage.SetEditTarget(Usd.EditTarget(layer))
    for i_, v0, small, kind in emis:         # cap the brightest emissives (never raise anything)
        cap = EMIS_CAP_SMALL if small else EMIS_CAP
        if kind == "c":
            m = max(v0); k = min(1.0, cap / m) if m > 0 else 1.0
            if k < 1.0: i_.Set(Gf.Vec3f(v0[0] * k, v0[1] * k, v0[2] * k))
        elif kind == "tex":
            i_.Set(type(v0)(*[float(c) * 0.8 for c in v0[:3]], *([v0[3]] if len(v0) > 3 else [])))
        else:
            i_.Set(float(v0) * 0.8)
    ka = ARCH * mult["arch"]
    for d_, v0 in arch_c: d_.Set(scaled(v0, ka, 0.4))
    for sh, v0 in arch_t: sh.CreateInput("scale", Sdf.ValueTypeNames.Float4).Set(Gf.Vec4f(v0[0] * ka, v0[1] * ka, v0[2] * ka, v0[3] if len(v0) > 3 else 1))
    for sh, v0 in arch_o: sh.CreateInput("diffuse_tint", Sdf.ValueTypeNames.Color3f).Set(scaled(v0, ka))
    kv = VEG * mult["veg"]
    for sh, v0 in veg:                       # deep forest / blue-green, never bright; a slight cool sheen on leaves
        lum = (v0[0] + v0[1] + v0[2]) / 3
        c = Gf.Vec3f(v0[0] * 0.85 + lum * 0.05, v0[1], v0[2] * 0.9 + lum * 0.25)
        sh.GetInput("diffuseColor").Set(scaled(c, kv, VEG_MAX))
        if re.search(r"leaf|leaves|monstera|banana|alocasia|palm", sh.GetPrim().GetParent().GetName(), re.I):
            sh.CreateInput("clearcoat", Sdf.ValueTypeNames.Float).Set(0.18)
            sh.CreateInput("clearcoatRoughness", Sdf.ValueTypeNames.Float).Set(0.35)
    if amb and AMB0 is not None:
        amb.GetAttribute("inputs:intensity").Set(AMB0 * AMBIENT * mult["ambient"])
        ca = amb.GetAttribute("inputs:color")
        if ca: ca.Set(Gf.Vec3f(*AMBIENT_COLOR))
    FL = BASE + "/FinalLight"
    UsdGeom.Xform.Define(stage, FL)
    def dlight(name, travel, intensity, angle, color):
        L = UsdLux.DistantLight.Define(stage, FL + "/" + name)
        X, Y, Z = frame_from_z(-np.asarray(travel, float))          # a distant light shines along its -Z
        x = UsdGeom.Xformable(L.GetPrim()); x.ClearXformOpOrder(); x.AddTransformOp(UsdGeom.XformOp.PrecisionDouble).Set(m4(X, Y, Z))
        L.CreateIntensityAttr(float(intensity)); L.CreateAngleAttr(float(angle)); L.CreateColorAttr(Gf.Vec3f(*color))
        return L
    # soft moon fill: from above and from the camera side, slightly to one side (not a flat front light)
    side = np.cross(CAM_FW, [0, 1.0, 0]); side /= np.linalg.norm(side) + 1e-9
    dlight("MoonFill", CAM_FW * 0.55 - np.array([0, 0.75, 0]) + side * 0.35, FILL * mult["fill"], FILL_ANGLE, (0.66, 0.74, 0.90))
    # rim: from behind the shot toward the camera, grazing -> edges of the hanging towers light up against the haze
    dlight("CoolRim", -CAM_FW * 0.85 + np.array([0, 0.45, 0]), RIM * mult["rim"], 4.0, (0.72, 0.82, 1.0))
    if PF:
        c, n, size, src = PF
        R_ = UsdLux.RectLight.Define(stage, FL + "/PortalSpill")
        X, Y, Z = frame_from_z(-n)                                  # a rect light shines along its -Z -> Z = -n
        x = UsdGeom.Xformable(R_.GetPrim()); x.ClearXformOpOrder()
        x.AddTransformOp(UsdGeom.XformOp.PrecisionDouble).Set(m4(X, Y, Z, c + n * size * 0.05))
        R_.CreateWidthAttr(size * 0.7); R_.CreateHeightAttr(size * 0.7)
        R_.CreateIntensityAttr(PORTAL_FILL * mult["portal"]); R_.CreateColorAttr(Gf.Vec3f(*PORTAL_COLOR))
        R_.GetPrim().CreateAttribute("visibleInPrimaryRay", Sdf.ValueTypeNames.Bool).Set(False)
    for path, vals in (("/Motion/Looks/HeroSilverGraphite/pbr", {"roughness": 0.22}), ("/FinalRepair/Looks/HeroGraphiteSilver/pbr", {"roughness": 0.22})):
        sp = stage.GetPrimAtPath(BASE + path)
        if sp:
            for n_, v_ in vals.items():
                inp = UsdShade.Shader(sp).GetInput(n_)
                if inp: inp.Set(v_)
    for hr_path in ("/Motion/HeroAircraft/SoftRim", "/FinalRepair/HeroAircraft/SoftRim"):
        hr = stage.GetPrimAtPath(BASE + hr_path)
        if hr: hr.GetAttribute("inputs:intensity").Set(HERO_RIM)
    stage.SetEditTarget(Usd.EditTarget(root))
    layer.customLayerData = dict(layer.customLayerData or {}, finalLight=dict(mult))
    layer.Save()

def final_light_grade(exposure_mult=1.0):
    """runtime part (not stored in USD): ACES, contrast, saturation, tiny exposure nudge. Fog untouched."""
    S.set_int("/rtx/post/tonemap/op", int(TONEMAP_OP))
    S.set_bool("/rtx/post/histogram/enabled", False)
    S.set_bool("/rtx/post/colorcorr/enabled", True)
    S.set_float_array("/rtx/post/colorcorr/contrast", [CONTRAST] * 3)
    S.set_float_array("/rtx/post/colorcorr/gamma", [1.0] * 3)
    ex = EXPOSURE * exposure_mult
    if "_SUN_SUB" in _g:                    # upside_sun.py owns gain / saturation every frame: steer its knobs
        _g["EXPOSURE"] = ex; _g["SAT_DRY"] = SAT; _g["SAT_WET"] = SAT * 0.8
        try: _g["_apply"](round(_g["tl"].get_current_time() * _g["FPS"]))
        except Exception: pass
    else:
        S.set_float_array("/rtx/post/colorcorr/gain", [0.97 * ex, 0.99 * ex, 1.03 * ex])
        S.set_float_array("/rtx/post/colorcorr/saturation", [SAT] * 3)
_MULT = dict(ambient=1.0, fill=1.0, rim=1.0, portal=1.0, arch=1.0, veg=1.0, exposure=1.0)
def light_tune(**kw):
    """adjust live: light_tune(ambient=1.3) / (fill=0.7) / (rim=1.5) / (portal=0.5) / (arch=1.2) / (veg=1.2) / (exposure=1.1)"""
    for k, v in kw.items():
        if k in _MULT: _MULT[k] = float(v)
        else: print("unknown:", k, "- use", ", ".join(_MULT))
    apply(_MULT); final_light_grade(_MULT["exposure"])
    print("light_tune:", ", ".join("%s %.2f" % kv for kv in _MULT.items()))
def final_light_off():
    stage.MuteLayer(layer.identifier)
    S.set_float_array("/rtx/post/colorcorr/contrast", [1.12] * 3)
    print("Final light: off (re-run upside_sun.py for its own grade)")
def final_light_on(): stage.UnmuteLayer(layer.identifier); final_light_grade(_MULT["exposure"]); print("Final light: on")

apply(_MULT); final_light_grade()
print("Final light v2 -> %s" % LP)
print("   ColdAmbient %s -> %.0f, moonlight colour %s" % (AMB0, (AMB0 or 0) * AMBIENT, AMBIENT_COLOR))
print("   MoonFill %.0f (soft, %.0f deg), CoolRim %.0f%s" % (FILL, FILL_ANGLE, RIM,
      ", PortalSpill %.0f at %s (%.0f wide, invisible to camera)" % (PORTAL_FILL, PF[3].split('/')[-1], PF[2]) if PF else ", no portal found for the spill light"))
print("   %d emissives checked (capped at %.0f / %.0f, never raised), %d architecture + %d textured facades x%.2f, %d vegetation x%.2f (max %.3f)"
      % (len(emis), EMIS_CAP, EMIS_CAP_SMALL, len(arch_c) + len(arch_o), len(arch_t), ARCH, len(veg), VEG, VEG_MAX))
print("   ACES tone mapping, contrast %.2f, exposure %.2f, saturation %.2f - fog, portal and TDScreen untouched" % (CONTRAST, EXPOSURE, SAT))
print("   look through UpsideCam, then e.g. light_tune(ambient=1.3) or light_tune(fill=0.7, rim=1.4) | final_light_off() | Ctrl+S")
