# TouchDesigner -> USD Composer live video bridge (receiver, runs in USD Composer)
# Developer > Script Editor:
#   exec(open("C:/path/to/composer_frame_receiver.py").read())
# Creates /World/TDScreen (a 16:9 plane) whose material shows the live TouchDesigner image.
# Move / scale the plane like any object (select it, W = move, E = rotate, R = scale).
import asyncio, struct
import numpy as np
import omni.ui as ui
import omni.usd, omni.kit.commands
from pxr import Usd, UsdGeom, UsdShade, Sdf, Gf

PORT = 9100
TEX = "td_portal"                     # -> texture path dynamic://td_portal
SCREEN = "/World/TDScreen"
MAT = "/World/Looks/TDScreenMat"
WIDTH = 16.0                          # plane size in stage units (height follows 16:9)

stage = omni.usd.get_context().get_stage()

# keep the provider alive across re-runs
try:
    _td_provider
except NameError:
    _td_provider = ui.DynamicTextureProvider(TEX)
    _td_provider.set_data_array(np.zeros((4, 4, 4), np.uint8) + 255, [4, 4])

# ---- the screen plane ----
if not stage.GetPrimAtPath(SCREEN):
    h = WIDTH * 9 / 16
    m = UsdGeom.Mesh.Define(stage, SCREEN)
    m.CreatePointsAttr([(-WIDTH/2, -h/2, 0), (WIDTH/2, -h/2, 0), (WIDTH/2, h/2, 0), (-WIDTH/2, h/2, 0)])
    m.CreateFaceVertexCountsAttr([4]); m.CreateFaceVertexIndicesAttr([0, 1, 2, 3])
    m.CreateNormalsAttr([(0, 0, 1)] * 4); m.SetNormalsInterpolation("vertex")
    m.CreateDoubleSidedAttr(True)
    st = UsdGeom.PrimvarsAPI(m).CreatePrimvar("st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.vertex)
    st.Set([(0, 0), (1, 0), (1, 1), (0, 1)])
    UsdGeom.XformCommonAPI(m).SetTranslate(Gf.Vec3d(0, h/2 + 1, 0))

# ---- material: OmniPBR with the dynamic texture as colour + emission ----
if not stage.GetPrimAtPath(MAT):
    try:
        omni.kit.commands.execute("CreateMdlMaterialPrim", mtl_url="OmniPBR.mdl", mtl_name="OmniPBR", mtl_path=MAT)
    except Exception as e:
        print("TD screen: could not create OmniPBR ->", e)
sh = UsdShade.Shader(stage.GetPrimAtPath(MAT + "/Shader"))
if sh:
    tex = Sdf.AssetPath("dynamic://" + TEX)
    sh.CreateInput("diffuse_texture", Sdf.ValueTypeNames.Asset).Set(tex)
    sh.CreateInput("emissive_color_texture", Sdf.ValueTypeNames.Asset).Set(tex)
    sh.CreateInput("enable_emission", Sdf.ValueTypeNames.Bool).Set(True)
    sh.CreateInput("emissive_intensity", Sdf.ValueTypeNames.Float).Set(2000.0)
    sh.CreateInput("reflection_roughness_constant", Sdf.ValueTypeNames.Float).Set(1.0)
    UsdShade.MaterialBindingAPI.Apply(stage.GetPrimAtPath(SCREEN)).Bind(UsdShade.Material(stage.GetPrimAtPath(MAT)))

# ---- network: receive frames from TouchDesigner ----
async def _client(reader, writer):
    print("TD screen: TouchDesigner connected")
    n = 0
    try:
        while True:
            hdr = await reader.readexactly(12)
            tag, w, h = struct.unpack(">4sII", hdr)
            if tag != b"TDFR":
                print("TD screen: bad data, closing"); break
            data = await reader.readexactly(w * h * 4)
            _td_provider.set_data_array(np.frombuffer(data, np.uint8).reshape(h, w, 4), [w, h])
            n += 1
            if n == 1: print(f"TD screen: receiving {w}x{h}")
    except asyncio.IncompleteReadError:
        pass
    except Exception as e:
        print("TD screen error:", e)
    print("TD screen: TouchDesigner disconnected")
    writer.close()

try:
    _td_server.close()           # re-running restarts the server
except NameError:
    pass

async def _start():
    global _td_server
    _td_server = await asyncio.start_server(_client, "127.0.0.1", PORT)
    print(f"TD screen: waiting for TouchDesigner on port {PORT}  (plane: {SCREEN})")
asyncio.ensure_future(_start())
