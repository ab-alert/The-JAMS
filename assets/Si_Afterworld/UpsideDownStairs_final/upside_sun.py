# THE ESCAPE - a REAL sun for the current world, driving temperature and humidity.
#
# DATASET   Solar position for Seattle (47.6062 N, 122.3321 W) on DATE, computed with the NOAA solar-position algorithm
#           (the same equations as the NOAA Solar Calculator), hour by hour. Clear-sky sunlight from the air mass
#           (Meinel model). Air temperature from a heat-balance model calibrated to Seattle's typical (approx. NOAA
#           1991-2020 normal) daily low/high for the month; relative humidity from the dew point with the Magnus formula.
#           Written to  <scene folder>/data/sun_seattle_<DATE>.csv  (this is the dataset file for the submission).
# INPUT     sun elevation, sun azimuth, sunlight (W/m2), air temperature (C), relative humidity (%)
# RULE      timeline 0..1440 = START_HOUR .. START_HOUR+HOURS
#             sun direction  <- azimuth / elevation   (the world is upside down, so the sky - and the sun - is BELOW)
#             sun brightness <- sunlight;  sun colour <- elevation (2000 K at the horizon -> 6500 K high up)
#             temperature    -> colour balance: cold = blue-grey, warm = amber
#             humidity       -> fog: humid air = denser, paler fog and washed-out colour; dry air = clear and crisp
# BEHAVIOR  the world goes from night through sunrise to midday and back: light swings round the city, warms, the
#           morning mist burns off as the air dries, and returns in the evening.
#
#   exec(open(r"<scene folder>/upside_sun.py").read())       sun_off() -> back to the old light and grade
# The sun is saved in the scene (Sun_layer.usda). The fog / colour part runs live while Composer is open (also during
# Movie Capture); after re-opening the scene, run this script again.
import os, math, csv, datetime
import omni.usd, omni.kit.app, omni.timeline, carb.settings
from pxr import Usd, UsdGeom, UsdLux, Sdf, Gf

DATE = datetime.date(2026, 11, 30)
LAT, LON, TZ = 47.6062, -122.3321, -8          # Seattle, PST
START_HOUR = 7.0                               # frame 0 = 07:00 (just before sunrise ~07:40)
HOURS = 10.0                                   # the timeline 0..1440 covers this many hours (10 h = whole winter daylight, no night frames)
FRAMES, FPS = 1440, 24
FLIP_SKY = True                                # upside-down world: the sun shines from below
SUN_POWER = 1000.0                             # DistantLight intensity at full sun
HIDE_OLD_SUN = True                            # the scene's old fixed "SunsetSun"
NIGHT_LIGHT = 150.0                            # neutral key light before sunrise (without it the scene's blue sky light takes over)
# colour response - kept SUBTLE: these multiply the whole frame
COOL, WARM = [0.96, 0.98, 1.02], [1.01, 1.0, 0.98]
EXPOSURE = 1.0                                  # overall brightness multiplier (live: type EXPOSURE = 0.8 and scrub)
SUN_K_LOW, SUN_K_HIGH = 4300.0, 6500.0             # sun colour (K) at the horizon / at the day's highest point
FOG_ON = False                                  # this scene's fog washes the frame out white - off by default
FOG_AMOUNT = 0.3                                # if FOG_ON: thickness multiplier (1.0 = old, too much)
SUN_EV = 0.0                                    # sun brightness in stops (live: type SUN_EV = -1 and scrub)
FOG_MAX = 0.08                                  # brightness of the thickest fog (was white-ish)   # colour balance at the coldest / warmest moment of the day
SAT_WET, SAT_DRY = 0.22, 0.45                   # saturation in humid (misty) air / dry air
# Seattle-Tacoma, by month, approx. climate normals: (mean daily low C, mean daily high C, typical dew point C) - check against NOAA before citing
NORMALS = {1: (2.6, 8.4, 1.5), 2: (2.5, 9.7, 1.4), 3: (4.0, 12.3, 2.3), 4: (5.9, 15.4, 3.7), 5: (9.0, 19.3, 6.6),
           6: (11.8, 22.0, 9.4), 7: (14.1, 25.9, 11.0), 8: (14.2, 25.9, 11.5), 9: (11.6, 22.5, 10.1),
           10: (7.9, 16.3, 7.3), 11: (4.2, 10.9, 3.9), 12: (2.4, 7.9, 1.9)}

stage = omni.usd.get_context().get_stage()
root = stage.GetRootLayer()
F = os.path.dirname(root.realPath).replace("\\", "/") + "/"

# ---------------------------------------------------------------- 1) the data
def solar(dt_local):
    """NOAA solar position: (elevation deg incl. refraction, azimuth deg from north, clockwise)"""
    ut = dt_local - datetime.timedelta(hours=TZ)
    jd = ut.toordinal() + 1721424.5 + (ut.hour + ut.minute / 60 + ut.second / 3600) / 24
    T = (jd - 2451545.0) / 36525
    L0 = (280.46646 + T * (36000.76983 + T * 0.0003032)) % 360
    M = 357.52911 + T * (35999.05029 - 0.0001537 * T)
    e = 0.016708634 - T * (0.000042037 + 0.0000001267 * T)
    C = math.sin(math.radians(M)) * (1.914602 - T * (0.004817 + 0.000014 * T)) + math.sin(math.radians(2 * M)) * (0.019993 - 0.000101 * T) + math.sin(math.radians(3 * M)) * 0.000289
    lam = L0 + C - 0.00569 - 0.00478 * math.sin(math.radians(125.04 - 1934.136 * T))
    eps0 = 23 + (26 + (21.448 - T * (46.815 + T * (0.00059 - T * 0.001813))) / 60) / 60
    eps = eps0 + 0.00256 * math.cos(math.radians(125.04 - 1934.136 * T))
    dec = math.degrees(math.asin(math.sin(math.radians(eps)) * math.sin(math.radians(lam))))
    y = math.tan(math.radians(eps / 2)) ** 2
    eot = 4 * math.degrees(y * math.sin(2 * math.radians(L0)) - 2 * e * math.sin(math.radians(M)) + 4 * e * y * math.sin(math.radians(M)) * math.cos(2 * math.radians(L0))
                           - 0.5 * y * y * math.sin(4 * math.radians(L0)) - 1.25 * e * e * math.sin(2 * math.radians(M)))
    mins = dt_local.hour * 60 + dt_local.minute + dt_local.second / 60
    tst = (mins + eot + 4 * LON - 60 * TZ) % 1440
    ha = tst / 4 - 180 if tst / 4 >= 0 else tst / 4 + 180
    la, d = math.radians(LAT), math.radians(dec)
    cz = max(-1, min(1, math.sin(la) * math.sin(d) + math.cos(la) * math.cos(d) * math.cos(math.radians(ha))))
    zen = math.degrees(math.acos(cz)); el = 90 - zen
    if el > 85: ref = 0
    elif el > 5: ref = 58.1 / math.tan(math.radians(el)) - 0.07 / math.tan(math.radians(el)) ** 3 + 0.000086 / math.tan(math.radians(el)) ** 5
    elif el > -0.575: ref = 1735 + el * (-518.2 + el * (103.4 + el * (-12.79 + el * 0.711)))
    else: ref = -20.772 / math.tan(math.radians(el))
    el += ref / 3600
    az = math.degrees(math.acos(max(-1, min(1, (math.sin(la) * cz - math.sin(d)) / (math.cos(la) * math.sin(math.radians(zen)) + 1e-12)))))
    az = (az + 180) % 360 if ha > 0 else (540 - az) % 360
    return el, az

def sunlight(el):
    if el <= 0: return 0.0
    am = 1 / (math.sin(math.radians(el)) + 0.50572 * (el + 6.07995) ** -1.6364)        # Kasten-Young air mass
    dni = 1361 * 0.7 ** (am ** 0.678)                                                   # Meinel clear-sky beam
    return dni * math.sin(math.radians(el)) + 0.1 * dni                                  # + diffuse sky

lo, hi, dew = NORMALS[DATE.month]
t0 = datetime.datetime(DATE.year, DATE.month, DATE.day) + datetime.timedelta(hours=START_HOUR)
# heat balance: dT/dt = (T_eq - T)/tau, T_eq = lo + k * sunlight; spun up over 3 days so the cycle repeats
NW = int(round(HOURS * 6))
steps = [(t0 + datetime.timedelta(minutes=10 * i)) for i in range(-3 * 144, NW + 1)]
peak = max(sunlight(solar(t0 + datetime.timedelta(minutes=10 * i))[0]) for i in range(144)) or 1.0
k = (hi - lo) * 1.6 / peak; tau = 3.0
T = lo; rows = []
for t in steps:
    el, az = solar(t); g = sunlight(el)
    T += (lo - 1.0 + k * g - T) * (10 / 60) / tau
    if t >= t0:
        a, b = 17.625, 243.04
        rh = 100 * math.exp(a * dew / (b + dew)) / math.exp(a * T / (b + T))
        rows.append((t, el, az, g, T, min(100.0, rh)))
os.makedirs(F + "data", exist_ok=True)
CSV = F + "data/sun_seattle_%s.csv" % DATE.isoformat()
with open(CSV, "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["local_time", "frame", "sun_elevation_deg", "sun_azimuth_deg", "sunlight_W_m2", "air_temp_C", "rel_humidity_pct"])
    for i, (t, el, az, g, T_, rh) in enumerate(rows):
        w.writerow([t.strftime("%Y-%m-%d %H:%M"), round(i * FRAMES / (len(rows) - 1), 1), round(el, 3), round(az, 3), round(g, 1), round(T_, 2), round(rh, 1)])

def at(frame):
    """interpolated data row at a timeline frame"""
    x = max(0.0, min(FRAMES, frame)) / FRAMES * (len(rows) - 1)
    i = min(int(x), len(rows) - 2); f = x - i
    r0, r1 = rows[i], rows[i + 1]
    az = r0[2] + ((r1[2] - r0[2] + 180) % 360 - 180) * f
    return tuple(r0[j] + (r1[j] - r0[j]) * f for j in (1,)) + (az,) + tuple(r0[j] + (r1[j] - r0[j]) * f for j in (3, 4, 5))

# ---------------------------------------------------------------- 2) the sun in the scene (saved)
LP = F + "Sun_layer.usda"
layer = Sdf.Layer.FindOrOpen(LP) or Sdf.Layer.CreateNew(LP)
layer.Clear()
subs = [s_ for s_ in root.subLayerPaths if not s_.endswith("Sun_layer.usda")]
subs.insert(0, "./Sun_layer.usda")
root.subLayerPaths[:] = subs
stage.SetEditTarget(Usd.EditTarget(layer))
UsdGeom.Xform.Define(stage, "/World/SunData")
sun = UsdLux.DistantLight.Define(stage, "/World/SunData/Sun")
sun.CreateAngleAttr(0.53)
sun.CreateEnableColorTemperatureAttr(True)
orient = sun.AddOrientOp(UsdGeom.XformOp.PrecisionFloat)
ia, ca = sun.CreateIntensityAttr(), sun.CreateColorTemperatureAttr()
def sun_quat(el, az):
    e, a = math.radians(el), math.radians(az)
    s = Gf.Vec3d(math.sin(a) * math.cos(e), math.sin(e) * (-1 if FLIP_SKY else 1), -math.cos(a) * math.cos(e))   # x=east, -z=north
    Z = s.GetNormalized(); X = Gf.Cross(Gf.Vec3d(0, 1, 0), Z)
    X = X.GetNormalized() if X.GetLength() > 1e-6 else Gf.Vec3d(1, 0, 0)
    Y = Gf.Cross(Z, X)
    q = Gf.Matrix4d(X[0], X[1], X[2], 0, Y[0], Y[1], Y[2], 0, Z[0], Z[1], Z[2], 0, 0, 0, 0, 1).ExtractRotationQuat()
    return Gf.Quatf(q.GetReal(), Gf.Vec3f(q.GetImaginary()))
for f in range(0, FRAMES + 1, 4):
    el, az, g, T_, rh = at(f)
    lit = max(el, 0.5)                                         # below the horizon: keep the angle of first light
    orient.Set(sun_quat(lit, az), f)
    ia.Set(NIGHT_LIGHT if el < 0 else SUN_POWER * (0.3 + 0.7 * g / peak), f)     # low winter sun still reads as daylight
    ca.Set(6500.0 if el < 0 else SUN_K_LOW + (SUN_K_HIGH - SUN_K_LOW) * min(1.0, max(0.0, el / 20.0)), f)
if HIDE_OLD_SUN:
    for p in stage.Traverse():
        if p.GetTypeName() == "DistantLight" and p.GetName() == "SunsetSun":
            UsdGeom.Imageable(p).MakeInvisible()
layer.Save()
stage.SetEditTarget(Usd.EditTarget(root))

# ---------------------------------------------------------------- 3) temperature + humidity -> colour and fog (live)
S = carb.settings.get_settings(); tl = omni.timeline.get_timeline_interface()
try: _SUN_SUB.unsubscribe()
except Exception: pass
def _lerp(a, b, t): return [x + (y - x) * t for x, y in zip(a, b)]
def _apply(frame):
    el, az, g, T_, rh = at(frame)
    try:
        with Usd.EditContext(stage, stage.GetSessionLayer()):   # live sun brightness, not saved: +1 = twice as bright
            sun.CreateExposureAttr().Set(float(SUN_EV))
    except Exception: pass
    warm = max(0.0, min(1.0, (T_ - lo) / max(hi - lo, 1.0)))            # 0 = coldest of the day, 1 = warmest
    wet = max(0.0, min(1.0, (rh - 55.0) / 45.0))                        # 0 = dry afternoon, 1 = saturated night/dawn
    S.set_float_array("/rtx/post/colorcorr/gain", [c * EXPOSURE for c in _lerp(COOL, WARM, warm)])
    S.set_float_array("/rtx/post/colorcorr/saturation", [SAT_WET + (SAT_DRY - SAT_WET) * (1 - wet)] * 3)
    S.set_float("/rtx/fog/fogDistanceDensity", (0.12 + 0.33 * wet) * FOG_AMOUNT)
    S.set_float("/rtx/fog/fogEndDist", 4500.0 - 2600.0 * wet)
    S.set_float_array("/rtx/fog/fogColor", _lerp([0.05, 0.05, 0.05], [FOG_MAX, FOG_MAX, FOG_MAX * 0.98], wet * max(0.3, min(1.0, g / 300))))
_last = [None]
def _tick(e):
    f = round(tl.get_current_time() * FPS)
    if f != _last[0]: _last[0] = f; _apply(f)
_SUN_SUB = omni.kit.app.get_app().get_update_event_stream().create_subscription_to_pop(_tick, name="upside_sun")
S.set_bool("/rtx/fog/enabled", FOG_ON); S.set_bool("/rtx/post/colorcorr/enabled", True)
# the same base look on every computer (these settings are not saved in the file)
S.set_bool("/rtx/post/histogram/enabled", False)                       # no auto-exposure pumping
S.set_float_array("/rtx/post/colorcorr/contrast", [1.12, 1.12, 1.12])
S.set_float("/rtx/fog/fogStartDist", 60.0)
S.set_bool("/rtx/raytracing/fractionalCutoutOpacity", True)
S.set_bool("/rtx/post/tvNoise/enabled", True); S.set_bool("/rtx/post/tvNoise/enableFilmGrain", True)
S.set_float("/rtx/post/tvNoise/filmGrainAmount", 0.03); S.set_bool("/rtx/post/tvNoise/enableVignetting", True)
S.set_float("/rtx/post/tvNoise/vignettingStrength", 0.5)
_apply(round(tl.get_current_time() * FPS))

def sun_off():
    try: _SUN_SUB.unsubscribe()
    except Exception: pass
    stage.MuteLayer(layer.identifier); print("Sun: off (old light back; run upside_mothership grade or restart to reset fog/colour)")

sr = [r for r in rows if r[1] > 0]
print("Sun: Seattle %s, frame 0 = %02d:%02d. Sunrise %s, sunset %s, max elevation %.1f deg, air %.1f-%.1f C, humidity %.0f-%.0f%%"
      % (DATE, int(START_HOUR), int(START_HOUR % 1 * 60), sr[0][0].strftime("%H:%M") if sr else "-", sr[-1][0].strftime("%H:%M") if sr else "-",
         max(r[1] for r in rows), min(r[4] for r in rows), max(r[4] for r in rows), min(r[5] for r in rows), max(r[5] for r in rows)))
print("Sun: dataset written to", CSV, "| sun_off() to undo")
