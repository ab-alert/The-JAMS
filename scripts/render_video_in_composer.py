# Run in USD Composer AFTER apply_sunset_in_composer.py and apply_real_trees_in_composer.py:
# Window > Script Editor > paste > Run.
# Renders the city flythrough (ShotCam, 10 s) to an MP4 with the Movie Capture extension,
# using the real library trees and the sunset grade that are already in your layer.
# Output: C:\DSC553\The-JAMS\renders\seattle_sunset\seattle_sunset.mp4
import os
import omni.kit.app
import omni.usd

OUT = r"C:\DSC553\The-JAMS\renders\seattle_sunset"
CAM_NAME = "ShotCam"            # or "SunsetStreetCam" for the low street shot
WIDTH, HEIGHT = 1920, 1080
PRESET = "PATH_TRACE"           # "PATH_TRACE" = best look (slow), "RAY_TRACE" = fast real-time
PT_SPP = 64                     # path-tracing samples per frame (32 = faster, 128 = cleaner)
START, END = 0, 600             # stage runs at 60 fps -> 600 frames = 10 s
EVERY_NTH, FPS = 2, 30          # render every 2nd frame -> 300 frames, 30 fps video

ext = omni.kit.app.get_app().get_extension_manager()
ext.set_extension_enabled_immediate("omni.kit.capture.viewport", True)
from omni.kit.capture.viewport import CaptureExtension, CaptureOptions, CaptureRenderPreset, CaptureRangeType

stage = omni.usd.get_context().get_stage()
cam = next((str(p.GetPath()) for p in stage.Traverse() if p.GetName() == CAM_NAME and p.GetTypeName() == "Camera"), None)
if not cam:
    raise RuntimeError(f"camera {CAM_NAME} not found - open seattle_city_jiayue.usda (or main.usda) first")
os.makedirs(OUT, exist_ok=True)

o = CaptureOptions()


def put(name, value):
    try:
        setattr(o, name, value)
    except Exception as e:
        print("skip option", name, e)


put("camera", cam)
put("range_type", CaptureRangeType.FRAMES)
put("start_frame", START)
put("end_frame", END)
put("capture_every_Nth_frames", EVERY_NTH)
put("fps", FPS)
put("res_width", WIDTH)
put("res_height", HEIGHT)
put("render_preset", getattr(CaptureRenderPreset, PRESET))
put("path_trace_spp", PT_SPP)
put("spp_per_iteration", 1)
put("real_time_settle_latency_frames", 8)   # lets textures/trees stream in when using RAY_TRACE
put("output_folder", OUT)
put("file_name", "seattle_sunset")
put("file_type", ".mp4")
put("overwrite_existing_frames", True)
put("save_alpha", False)

cap = CaptureExtension.get_instance()
cap.options = o
cap.start()
print(f"[video] rendering {cam} {START}-{END} (every {EVERY_NTH}) at {WIDTH}x{HEIGHT}, {PRESET} -> {OUT}")
