# THE ESCAPE - "lite" mode for working on a laptop GPU (RTX 2060): hides the heaviest atmosphere parts while you edit,
# and lowers a few renderer settings. Nothing is deleted; full() brings everything back (e.g. before recording).
#   exec(open(r"<scene folder>/upside_lite.py").read())      -> lite on
#   full()                                                                      -> everything back
import omni.usd, carb.settings
from pxr import Usd, UsdGeom
_stage = omni.usd.get_context().get_stage()
_HEAVY = ["/World/Atmosphere/Real/Buildings",          # ~2300 low-rise blocks around the basin
          "/World/Atmosphere/Mega/Mountains/FarRidge",  # far ridge silhouettes
          "/World/Atmosphere/Mega/BaseClouds",          # see-through cloud sprites (expensive to ray trace)
          "/World/Atmosphere/CloudBanks",
          "/World/Atmosphere/Traffic"]                  # 102 animated vehicles
def _vis(show):
    with Usd.EditContext(_stage, _stage.GetSessionLayer()):        # session only: the files are not changed
        for p in _HEAVY:
            pr = _stage.GetPrimAtPath(p)
            if pr: (UsdGeom.Imageable(pr).MakeVisible() if show else UsdGeom.Imageable(pr).MakeInvisible())
def lite():
    _vis(False)
    s = carb.settings.get_settings()
    s.set_bool("/rtx/raytracing/fractionalCutoutOpacity", False)
    s.set_bool("/rtx/reflections/enabled", False)
    s.set_bool("/rtx/translucency/enabled", False)
    s.set_int("/rtx/post/dlss/execMode", 0)                       # DLSS performance
    print("Lite mode: heavy parts hidden. full() to bring them back.")
def full():
    _vis(True)
    s = carb.settings.get_settings()
    s.set_bool("/rtx/raytracing/fractionalCutoutOpacity", True)
    s.set_bool("/rtx/reflections/enabled", True)
    s.set_bool("/rtx/translucency/enabled", True)
    s.set_int("/rtx/post/dlss/execMode", 1)
    print("Full mode: everything visible.")
lite()
