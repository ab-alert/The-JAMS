"""A separate, portable sun-lighting layer over the recorded-data detail scene."""
from pathlib import Path
from pxr import Gf,Sdf,Usd,UsdGeom,UsdLux,UsdShade

ROOT=Path(__file__).resolve().parents[1]
CAMERA='/SeattleQuake/Cameras/DatasetSun'

def glow_material(stage,path,color):
    material=UsdShade.Material.Define(stage,path)
    shader=UsdShade.Shader.Define(stage,path+'/Surface')
    shader.CreateIdAttr('UsdPreviewSurface')
    shader.CreateInput('diffuseColor',Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(0))
    shader.CreateInput('emissiveColor',Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color))
    shader.CreateInput('roughness',Sdf.ValueTypeNames.Float).Set(1.)
    material.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(),'surface')
    return material

def build():
    path=ROOT/'Seattle_Dataset_Sun.usda'
    stage=Usd.Stage.Open(str(path)) if path.exists() else Usd.Stage.CreateNew(str(path))
    layer=stage.GetRootLayer();layer.Clear()
    layer.subLayerPaths=['Seattle_Dataset_Detail_Preview.usda']
    UsdGeom.SetStageUpAxis(stage,'Z');UsdGeom.SetStageMetersPerUnit(stage,1)
    stage.SetDefaultPrim(stage.GetPrimAtPath('/SeattleQuake'))
    stage.SetStartTimeCode(0);stage.SetEndTimeCode(431)
    stage.SetFramesPerSecond(24);stage.SetTimeCodesPerSecond(24)
    camera=UsdGeom.Camera.Define(stage,CAMERA)
    camera.CreateFocalLengthAttr(24.5);camera.CreateHorizontalApertureAttr(36.)
    camera.CreateVerticalApertureAttr(20.25);camera.CreateClippingRangeAttr(Gf.Vec2f(.08,1800))
    xf=UsdGeom.Xformable(camera);xf.SetResetXformStack(True)
    xf.AddTransformOp().Set(Gf.Matrix4d(
        .9342372919542271,.3566520465692467,0,0,
        -.10077502371337434,.2639765736836346,.959250104582646,0,
        .3421185129711647,-.8961672200121004,.28255837778799364,0,
        122.030427942777,-361.12750326151576,81.1,1))
    # A stronger default masks the original shot's time-sampled key light.
    oldsun=UsdLux.DistantLight.Get(stage,'/SeattleQuake/Lighting/Sun')
    oldsun.CreateIntensityAttr(0.)
    sky=UsdLux.DomeLight.Get(stage,'/SeattleQuake/Lighting/CloudSky')
    sky.CreateIntensityAttr(660.)
    sky.CreateColorAttr(Gf.Vec3f(.84,.84,.77))
    sky.GetPrim().CreateAttribute('inputs:exposure',Sdf.ValueTypeNames.Float).Set(0.)
    root='/SeattleQuake/SunAtmosphere'
    UsdGeom.Xform.Define(stage,root)
    direction=Gf.Vec3d(-.7370818767550896,.6748441150556173,.03599621277295291)
    sun=UsdLux.DistantLight.Define(stage,root+'/GoldenHourSun')
    sun.CreateIntensityAttr(2100.);sun.CreateAngleAttr(1.2)
    sun.CreateColorAttr(Gf.Vec3f(1.,.69,.40))
    sun.AddTransformOp().Set(Gf.Matrix4d().SetLookAt(Gf.Vec3d(0),-direction,Gf.Vec3d(0,0,1)).GetInverse())
    body=UsdGeom.Sphere.Define(stage,root+'/VisibleSun')
    body.CreateRadiusAttr(5.7)
    body.AddTranslateOp().Set(Gf.Vec3d(-467.6350734612947,178.74778878297798,109.89697021836234))
    body.GetPrim().CreateAttribute('primvars:doNotCastShadows',Sdf.ValueTypeNames.Bool).Set(True)
    UsdShade.MaterialBindingAPI.Apply(body.GetPrim()).Bind(glow_material(stage,root+'/Looks/SolarEmission',(18.,8.,2.4)))
    # Warm soft fill keeps the foreground and red data alarms readable.
    fill=UsdLux.SphereLight.Define(stage,root+'/WarmBounce')
    fill.CreateRadiusAttr(4.);fill.CreateIntensityAttr(8000.)
    fill.CreateColorAttr(Gf.Vec3f(1.,.78,.57))
    fill.AddTranslateOp().Set(Gf.Vec3d(122,-368,86))
    layer.customLayerData={'preferredCamera':CAMERA,'shotStartFrame':96,'shotEndFrame':431,
        'datasetMapping':'data/usgs_dataset_mapping.json','purpose':'Offline sunlit USGS response shot; editable lighting and visible sun geometry',
        'sunAltitudeDegrees':2.06288,'outputWidth':1920,'outputHeight':1080}
    layer.Save()
    return str(path)

if __name__=='__main__':print(build())
