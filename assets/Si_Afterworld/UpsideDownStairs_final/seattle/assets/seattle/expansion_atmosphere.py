"""Additional properly scaled 3D smoke across the extended neighborhoods."""
from pxr import Gf,Sdf,UsdGeom,UsdLux,UsdShade


def build_expanded_atmosphere(stage):
    root='/SeattleRuins/Expansion/Atmosphere'
    if stage.GetPrimAtPath(root):stage.RemovePrim(root)
    UsdGeom.Xform.Define(stage,root)
    material=UsdShade.Material(stage.GetPrimAtPath('/SeattleRuins/Looks/SmokeVolume'))
    plumes=[(-420,-380,22,55,125,25),(-590,215,22,48,90,150),
            (410,-570,22,60,135,80),(655,420,22,45,105,215),
            (-180,640,22,34,78,315),(185,-240,22,42,92,170)]
    for i,(x,y,z,w,h,yaw) in enumerate(plumes):
        cube=UsdGeom.Cube.Define(stage,root+f'/DistrictSmoke_{i+1:02d}')
        cube.CreateSizeAttr(1)
        cube.GetPrim().CreateAttribute('primvars:isVolume',Sdf.ValueTypeNames.Bool).Set(True)
        cube.AddTranslateOp().Set(Gf.Vec3d(x,y,z))
        cube.AddRotateXYZOp().Set(Gf.Vec3f(90,0,yaw))
        cube.AddScaleOp().Set(Gf.Vec3f(w/52.857142857,h/105.714285714,w/53.333333333))
        cube.AddTranslateOp(opSuffix='centerGrid').Set(Gf.Vec3d(7.142857143,12.142857143,-.714285714))
        UsdShade.MaterialBindingAPI.Apply(cube.GetPrim()).Bind(material)
    # These stronger opinions belong to the expansion layer, so the original
    # saved street keeps its own lighting and material values.
    for path,intensity in (
        ('/SeattleReference/Lighting/OvercastFill',900),
        ('/SeattleRuins/Atmosphere/ColdBreakInClouds',1000),
        ('/SeattleRuins/Atmosphere/StreetAmbientFill',350),
    ):
        prim=stage.GetPrimAtPath(path)
        if prim:prim.GetAttribute('inputs:intensity').Set(float(intensity))
    texture=stage.GetPrimAtPath('/SeattleRuins/SeattleContext/Looks/DampCityGround/WeatheredTexture')
    if texture:UsdShade.Shader(texture).GetInput('scale').Set(Gf.Vec4f(.24,.26,.22,1))
    water=stage.GetPrimAtPath('/SeattleRuins/SeattleContext/Looks/ElliottBay/Surface')
    if water:
        shader=UsdShade.Shader(water)
        color=shader.GetInput('diffuseColor');color.DisconnectSource();color.Set(Gf.Vec3f(.028,.047,.043))
        shader.GetInput('roughness').Set(.25);shader.GetInput('metallic').Set(.15)
    return {'smoke_columns':len(plumes),'root':root}
