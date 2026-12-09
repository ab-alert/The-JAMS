# Make /World/TDScreen see-through outside the portal (uses the alpha that TouchDesigner sends).
import carb.settings, omni.usd
from pxr import Sdf, UsdShade
stage = omni.usd.get_context().get_stage()
sh = UsdShade.Shader(stage.GetPrimAtPath("/World/Looks/TDScreenMat/Shader"))
tex = Sdf.AssetPath("dynamic://td_portal")
sh.CreateInput("enable_opacity", Sdf.ValueTypeNames.Bool).Set(True)
sh.CreateInput("enable_opacity_texture", Sdf.ValueTypeNames.Bool).Set(True)
sh.CreateInput("opacity_texture", Sdf.ValueTypeNames.Asset).Set(tex)
sh.CreateInput("opacity_mode", Sdf.ValueTypeNames.Int).Set(0)          # 0 = use the alpha channel
sh.CreateInput("opacity_threshold", Sdf.ValueTypeNames.Float).Set(0.0)
carb.settings.get_settings().set("/rtx/raytracing/fractionalCutoutOpacity", True)   # soft (not cut-out) transparency
print("TDScreen: transparency on")
