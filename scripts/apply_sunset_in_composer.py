# Run in USD Composer: Window > Script Editor > paste > Run.
# Sunset Seattle, cinematic grade (v2: higher contrast).
#  - points your layer at the sunset city, disables the layer's default grey sky/sun
#  - light haze (not a wash-out), ACES tonemapping, contrast / saturation / warm-teal split grade,
#    vignette and bloom; values are saved into the layer so they come back next time
import os
import carb.settings
import omni.usd
from pxr import Sdf

LAYER = r"C:\DSC553\The-JAMS\layers\seattle_city_jiayue.usda"
CITY = "../assets/Jiayue_Seattle_Day/seattle_sunset.usdc"
CAMERA = "/World/RuinedSeattle/CameraRig/ShotCam"  # or .../SunsetStreetCam

# ---- look controls (tweak here) ---------------------------------------------
CONTRAST = 1.30      # 1.0 = neutral
SATURATION = 1.18
EXPOSURE_EV = -0.3   # negative = darker, richer sunset
VIGNETTE = 0.55

SETTINGS = {
    # atmosphere: thin haze, starts far so the city keeps its contrast
    "rtx:fog:enabled": True,
    "rtx:fog:fogColor": (0.55, 0.36, 0.30),
    "rtx:fog:fogColorIntensity": 0.8,
    "rtx:fog:fogStartDist": 60000.0,       # 600 m (stage units are cm)
    "rtx:fog:fogEndDist": 2000000.0,       # 20 km
    "rtx:fog:fogDensity": 0.35,
    # tonemapping: ACES filmic curve
    "rtx:post:tonemap:op": 6,
    "rtx:post:tonemap:enableSrgbToGamma": True,
    "rtx:post:tonemap:cameraShutter": 50.0,
    "rtx:post:tonemap:filmIso": 100.0 * (2 ** EXPOSURE_EV),
    # colour correction (contrast / saturation, warm highlights)
    "rtx:post:colorcorr:enabled": True,
    "rtx:post:colorcorr:contrast": (CONTRAST, CONTRAST, CONTRAST),
    "rtx:post:colorcorr:saturation": (SATURATION, SATURATION, SATURATION),
    "rtx:post:colorcorr:gain": (1.06, 1.0, 0.92),
    "rtx:post:colorcorr:offset": (-0.008, -0.004, 0.006),   # slightly teal shadows
    # colour grading: deeper blacks
    "rtx:post:colorgrad:enabled": True,
    "rtx:post:colorgrad:blackpoint": (0.02, 0.02, 0.02),
    "rtx:post:colorgrad:whitepoint": (1.0, 1.0, 1.0),
    # lens: vignette + soft bloom on the sun, lamps and reflections
    "rtx:post:tvNoise:enabled": True,
    "rtx:post:tvNoise:enableVignetting": True,
    "rtx:post:tvNoise:vignettingSize": 107.0,
    "rtx:post:tvNoise:vignettingStrength": VIGNETTE,
    "rtx:post:tvNoise:enableFilmGrain": True,
    "rtx:post:tvNoise:grainAmount": 0.015,
    "rtx:post:lensFlares:enabled": True,
    "rtx:post:lensFlares:flareScale": 0.12,
    # auto-exposure off so the grade is not flattened
    "rtx:post:histogram:enabled": False,
    # sharper reflections on wet roads and glass
    "rtx:reflections:maxRoughness": 0.6,
}

layer = Sdf.Layer.FindOrOpen(LAYER)
city = layer.GetPrimAtPath("/World/RuinedSeattle")
city.referenceList.explicitItems = [Sdf.Reference(CITY)]
for p in ("/Environment/Sky", "/Environment/DistantLight"):
    spec = layer.GetPrimAtPath(p)
    if spec:
        spec.active = False

data = dict(layer.customLayerData)
rs = dict(data.get("renderSettings", {}))
rs.update({k: (list(v) if isinstance(v, tuple) else v) for k, v in SETTINGS.items()})
data["renderSettings"] = rs
layer.customLayerData = data
layer.Save()

s = carb.settings.get_settings()
for k, v in SETTINGS.items():
    try:
        s.set("/" + k.replace(":", "/"), list(v) if isinstance(v, tuple) else v)
    except Exception as e:
        print("skip", k, e)

ctx = omni.usd.get_context()
if os.path.normcase(os.path.abspath(ctx.get_stage_url() or "")) != os.path.normcase(LAYER):
    ctx.open_stage(LAYER)
else:
    ctx.get_stage().Reload()
try:
    from omni.kit.viewport.utility import get_active_viewport
    get_active_viewport().camera_path = CAMERA
except Exception as e:
    print("Set the camera manually:", CAMERA, e)
print("Sunset Seattle (high contrast) ready. Tip: use RTX - Interactive (Path Tracing) for the final look.")
