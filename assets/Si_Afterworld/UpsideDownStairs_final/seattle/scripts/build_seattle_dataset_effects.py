"""New reversible USGS response layer over the existing Cesium rooftop shot."""
from pathlib import Path
import json
import math
import sys
from pxr import Gf, Sdf, Usd, UsdGeom, UsdLux, UsdShade, Vt

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'assets'/'seattle'))
from seattle_landmarks import _Mesh, _material
from ruins_atmosphere import mdl_material
from seattle_dataset_driver import responses, export_mapping, FPS

WORLD='/SeattleQuake'
FX=WORLD+'/DatasetEffects'
CAMERA=WORLD+'/Cameras/DatasetRooftop'
BASE_CAMERA=WORLD+'/Cameras/Rooftop/BroadStreet'
SCENE=ROOT/'Seattle_Dataset_Behaviors.usda'


def material(stage,name,color,metal=.0):
    return _material(stage,FX+'/Looks/'+name,color,.65,metal)


def build_geometry(stage):
    if stage.GetPrimAtPath(FX):stage.RemovePrim(FX)
    UsdGeom.Xform.Define(stage,FX)
    steel=material(stage,'Steel',(.065,.083,.095),.65)
    rust=material(stage,'OxidizedMount',(.24,.12,.045),.42)
    base=UsdGeom.Xform.Define(stage,FX+'/RoofFixtures')
    source=UsdGeom.Xformable(stage.GetPrimAtPath(WORLD+'/RooftopForeground/BroadStreet/RoofStructures'))
    base.AddTransformOp().Set(source.GetLocalTransformation())
    fixtures=[]
    for i,(x,y,height) in enumerate(((-15.8,23.7,3.1),(-10.7,25.9,2.5),(-22.,24.8,4.2))):
        pivot=UsdGeom.Xform.Define(stage,str(base.GetPath())+f'/ServiceLight_{i+1}')
        pivot.AddTranslateOp().Set(Gf.Vec3d(x,y,.25))
        rotation=pivot.AddRotateXYZOp()
        shaft=_Mesh();shaft.tube([(0,0,0),(0,0,height)],[.058,.044],10)
        shaft.box((0,0,.02),(.36,.36,.09))
        shaft.box((0,0,height),(.74,.32,.38))
        shaft.write(stage,str(pivot.GetPath())+'/Steel',steel)
        lens=_Mesh();lens.box((0,-.175,height),(.59,.03,.24))
        lamp=material(stage,f'EmergencyLens_{i+1}',(.08,.14,.11))
        surface=UsdShade.Shader.Get(stage,str(lamp.GetPath())+'/Surface')
        emission=surface.CreateInput('emissiveColor',Sdf.ValueTypeNames.Color3f)
        lens.write(stage,str(pivot.GetPath())+'/Lens',lamp)
        light=UsdLux.SphereLight.Define(stage,str(pivot.GetPath())+'/LocalGlow')
        light.AddTranslateOp().Set(Gf.Vec3d(0,-.28,height))
        light.CreateRadiusAttr(.18)
        light.CreateColorAttr(Gf.Vec3f(1,.14,.025))
        fixtures.append((rotation,emission,light.CreateIntensityAttr()))
    # A loose overhead panel provides a readable, signed acceleration response.
    sign=UsdGeom.Xform.Define(stage,str(base.GetPath())+'/LooseRoofPanel')
    sign.AddTranslateOp().Set(Gf.Vec3d(-19.,24.2,3.3))
    sign_rotation=sign.AddRotateXYZOp()
    mesh=_Mesh();mesh.box((0,0,-.54),(1.70,.075,1.03))
    mesh.tube([(-.65,0,.12),(-.65,0,-.10)],[.018,.018],6)
    mesh.tube([(.65,0,.12),(.65,0,-.10)],[.018,.018],6)
    mesh.write(stage,str(sign.GetPath())+'/WeatheredPanel',rust)
    dust=[]
    for i,(x,y,z) in enumerate(((25.,-77.,17.),(65.,-77.,16.),(-27.,-73.,19.))):
        mat=mdl_material(stage,FX+f'/Looks/SeismicDust_{i}','OmniVolumeDensity.mdl','OmniVolumeDensity',{
            'volume_density_texture':(Sdf.ValueTypeNames.Asset,Sdf.AssetPath('assets/seattle/Assets/smoke.nvdb')),
            'volume_albedo':(Sdf.ValueTypeNames.Color3f,Gf.Vec3f(.50,.46,.39)),
            'volume_density_scale':(Sdf.ValueTypeNames.Float,0.)})
        density=UsdShade.Shader.Get(stage,str(mat.GetPath())+'/Shader').GetInput('volume_density_scale')
        # Local default opinions are stronger than variant time samples.
        density.GetAttr().Clear()
        cube=UsdGeom.Cube.Define(stage,FX+f'/Dust/Response_{i+1}')
        cube.CreateSizeAttr(1.)
        cube.GetPrim().CreateAttribute('primvars:isVolume',Sdf.ValueTypeNames.Bool).Set(True)
        cube.AddTranslateOp().Set(Gf.Vec3d(x,y,z-1.))
        cube.AddRotateXYZOp().Set(Gf.Vec3f(90,0,i*31))
        scale=cube.AddScaleOp()
        cube.AddTranslateOp(opSuffix='nativeGridBase').Set(Gf.Vec3d(7.142857143,12.142857143,-.714285714))
        UsdShade.MaterialBindingAPI.Apply(cube.GetPrim()).Bind(mat)
        dust.append((density,scale))
    return fixtures,sign_rotation,dust


def build():
    mapping=export_mapping()
    original=ROOT/'Seattle_Cesium_Rooftop_Cinematic.usda'
    if not original.is_file():raise FileNotFoundError(original)
    if SCENE.exists():
        stage=Usd.Stage.Open(str(SCENE))
        layer=stage.GetRootLayer()
        layer.Clear()
    else:
        stage=Usd.Stage.CreateNew(str(SCENE));layer=stage.GetRootLayer()
    layer.subLayerPaths=[original.name]
    UsdGeom.SetStageUpAxis(stage,'Z');UsdGeom.SetStageMetersPerUnit(stage,1)
    stage.SetDefaultPrim(stage.GetPrimAtPath(WORLD))
    stage.SetStartTimeCode(0);stage.SetEndTimeCode(431)
    stage.SetFramesPerSecond(FPS);stage.SetTimeCodesPerSecond(FPS)
    layer.customLayerData={'preferredCamera':CAMERA,'shotStartFrame':96,'shotEndFrame':431,
        'datasetMapping':'data/usgs_dataset_mapping.json','dataset':'USGS station 7027, 2001 Nisqually',
        'variantPrim':WORLD,'variantSet':'datasetResponse','sceneType':'Artistic data-driven environmental response'}
    fixture_ops,sign,dust=build_geometry(stage)
    signal=UsdGeom.Xform.Define(stage,FX+'/RecordedSignals').GetPrim()
    signal.SetDocumentation('Source CSV, filtered 3-axis acceleration, rolling RMS and artistic outputs, aligned to the USD frame clock.')
    signal.CreateAttribute('data:sourceCsv',Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath('data/nisqually_2001_seattle_7027.csv'))
    signal.CreateAttribute('data:units',Sdf.ValueTypeNames.String).Set('cm/s^2; source 200 Hz; scene 24 fps')
    fields={name:signal.CreateAttribute('data:'+name,kind) for name,kind in (
        ('recordSeconds',Sdf.ValueTypeNames.Double),
        ('filteredAccelerationCmS2',Sdf.ValueTypeNames.Double3),
        ('rmsCmS2',Sdf.ValueTypeNames.Double),
        ('responseStrength',Sdf.ValueTypeNames.Double),
        ('cumulativeShaking',Sdf.ValueTypeNames.Double),
        ('alarmActive',Sdf.ValueTypeNames.Bool))}
    for row in responses():
        f=row['frame']
        fields['recordSeconds'].Set(row['record_seconds'],f)
        fields['filteredAccelerationCmS2'].Set(Gf.Vec3d(row['east_cm_s2'],row['north_cm_s2'],row['up_cm_s2']),f)
        for name,key in (('rmsCmS2','rms_cm_s2'),('responseStrength','strength'),('cumulativeShaking','cumulative_shaking'),('alarmActive','alarm')):
            fields[name].Set(row[key],f)
    base_cam=UsdGeom.Camera(stage.GetPrimAtPath(BASE_CAMERA))
    new_cam=UsdGeom.Camera.Define(stage,CAMERA)
    for field in ('projection','horizontalAperture','verticalAperture','focalLength','clippingRange','fStop'):
        src=base_cam.GetPrim().GetAttribute(field)
        if src and src.Get() is not None:new_cam.GetPrim().CreateAttribute(field,src.GetTypeName()).Set(src.Get())
    xf=UsdGeom.Xformable(new_cam);xf.ClearXformOpOrder();xf.SetResetXformStack(True)
    camera_op=xf.AddTransformOp(UsdGeom.XformOp.PrecisionDouble)
    signal=UsdGeom.Xform.Define(stage,WORLD+'/DatasetSignals').GetPrim()
    signal.SetDocumentation(mapping['interpretation'])
    signal.CreateAttribute('dataset:csv',Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath('data/nisqually_2001_seattle_7027.csv'))
    signal.CreateAttribute('dataset:sha256',Sdf.ValueTypeNames.String).Set(mapping['input_sha256'])
    attr={key:signal.CreateAttribute('dataset:'+key,kind) for key,kind in (
        ('recordSeconds',Sdf.ValueTypeNames.Double),('accelerationCmS2',Sdf.ValueTypeNames.Double3),
        ('rmsCmS2',Sdf.ValueTypeNames.Double),('responseStrength',Sdf.ValueTypeNames.Double),
        ('cumulativeShaking',Sdf.ValueTypeNames.Double),('alarmOn',Sdf.ValueTypeNames.Bool))}
    enabled=responses()
    for row in enabled:
        frame=row['frame']
        attr['recordSeconds'].Set(row['record_seconds'],frame)
        attr['accelerationCmS2'].Set(Gf.Vec3d(row['east_cm_s2'],row['north_cm_s2'],row['up_cm_s2']),frame)
        for key,field in (('rmsCmS2','rms_cm_s2'),('responseStrength','strength'),('cumulativeShaking','cumulative_shaking'),('alarmOn','alarm')):
            attr[key].Set(row[field],frame)
    variants=stage.GetPrimAtPath(WORLD).GetVariantSets().AddVariantSet('datasetResponse')
    for mode,gain in (('enabled',1.),('bypass',0.)):
        variants.AddVariant(mode);variants.SetVariantSelection(mode)
        with variants.GetVariantEditContext():
            for row in responses(gain=gain):
                f=row['frame'];t=row['screen_seconds'];level=row['strength']
                for i,(rot,glow,power) in enumerate(fixture_ops):
                    rot.Set(Gf.Vec3f(row['fixture_pitch_deg']*(1+.1*i),row['fixture_roll_deg']*(1-.07*i),0),f)
                    flash=.65+.35*math.sin(t*math.tau*2.1+i*.9) if row['alarm'] else 1.
                    color=Gf.Vec3f(1.,.13,.025) if row['alarm'] else Gf.Vec3f(.10,.55,.33)
                    glow.Set(color*row['lamp_emission']*flash,f)
                    power.Set((18.+950.*level)*flash if row['alarm'] else 5.,f)
                sign.Set(Gf.Vec3f(row['fixture_pitch_deg']*1.7,row['fixture_roll_deg']*2.,0),f)
                for i,(density,scale) in enumerate(dust):
                    density.Set(row['dust_density']*(1-.12*i),f)
                    scale.Set(Gf.Vec3f((15+12*level)/52.857142857,(15+22*level)/105.714285714,(15+12*level)/53.333333333),f)
                source=UsdGeom.XformCache(Usd.TimeCode(f)).GetLocalToWorldTransform(base_cam.GetPrim())
                delta=Gf.Matrix4d().SetRotate(Gf.Rotation(Gf.Vec3d(1,0,0),row['north_cm_s2']*.025*gain)
                    *Gf.Rotation(Gf.Vec3d(0,0,1),row['east_cm_s2']*.025*gain))
                result=delta*source
                result.SetTranslateOnly(source.ExtractTranslation()+Gf.Vec3d(*row['camera_offset_m']))
                camera_op.Set(result,f)
    variants.SetVariantSelection('enabled')
    layer.Save()
    bypass=ROOT/'Seattle_Dataset_Bypass.usda'
    off=Usd.Stage.CreateNew(str(bypass)) if not bypass.exists() else Usd.Stage.Open(str(bypass))
    off.GetRootLayer().Clear();off.GetRootLayer().subLayerPaths=[SCENE.name]
    off.OverridePrim(WORLD).GetVariantSets().GetVariantSet('datasetResponse').SetVariantSelection('bypass')
    off.SetStartTimeCode(0);off.SetEndTimeCode(431);off.SetTimeCodesPerSecond(FPS);off.SetFramesPerSecond(FPS)
    off.GetRootLayer().customLayerData=dict(layer.customLayerData)
    off.GetRootLayer().Save()
    return {'scene':str(SCENE),'bypass':str(bypass),'camera':CAMERA,'variants':['enabled','bypass'],
        'new_effects':['3 swaying emergency lights','loose rooftop panel','3 RMS-driven dust plumes','three-axis camera response'],
        'alarm_screen_seconds':mapping['first_alarm_screen_seconds'],'frame_samples':432,'source_scene_modified':False}


if __name__=='__main__':
    print(json.dumps(build()))
