"""Editable USD lights and genuine three-dimensional VDB smoke."""
from pathlib import Path
import json
from pxr import Gf, Sdf, UsdGeom, UsdLux, UsdShade


def mdl_material(stage, path, filename, name, inputs):
    material = UsdShade.Material.Define(stage, path)
    shader = UsdShade.Shader.Define(stage, path + '/Shader')
    shader.CreateImplementationSourceAttr().Set(UsdShade.Tokens.sourceAsset)
    shader.SetSourceAsset(Sdf.AssetPath(filename), 'mdl')
    shader.SetSourceAssetSubIdentifier(name, 'mdl')
    for key, (kind, value) in inputs.items():
        field=shader.CreateInput(key, kind)
        field.Set(value)
        if key=='volume_density_texture':
            field.SetRenderType('texture_3d')
            field.GetAttr().SetColorSpace('raw')
    for output in (material.CreateSurfaceOutput('mdl'), material.CreateVolumeOutput('mdl')):
        output.ConnectToSource(shader.ConnectableAPI(), 'out')
    return material


def build_atmosphere(stage, origin=(0,270,22)):
    root = '/SeattleRuins/Atmosphere'
    if stage.GetPrimAtPath(root):
        stage.RemovePrim(root)
    UsdGeom.Xform.Define(stage, root)
    mats = '/SeattleRuins/Looks'
    volume_path='Assets/smoke.vdb'
    try:
        import omni.volume
        assets=Path(__file__).resolve().parent/'Assets'
        iface=omni.volume.acquire_volume_interface()
        grid=iface.create_from_file(str(assets/'smoke.vdb'))
        grid_info=[]
        for index in range(iface.get_num_grids(grid)):
            grid_info.append({'name':iface.get_short_grid_name(grid,index),
                              'world_bbox':iface.get_world_bounding_box(grid,index),
                              'index_bbox':iface.get_index_bounding_box(grid,index)})
        saved=iface.save_volume(grid,str(assets/'smoke.nvdb'))
        if saved:
            volume_path='Assets/smoke.nvdb'
        (assets/'volume_info.json').write_text(json.dumps({'grids':grid_info,'saved_nvdb':saved},indent=2),encoding='utf-8')
    except Exception as exc:
        (Path(__file__).resolve().parent/'Assets'/'volume_info.json').write_text(json.dumps({'error':str(exc)}),encoding='utf-8')
    smoke = mdl_material(stage, mats+'/SmokeVolume', 'OmniVolumeDensity.mdl', 'OmniVolumeDensity', {
        'volume_density_texture': (Sdf.ValueTypeNames.Asset, Sdf.AssetPath(volume_path)),
        'volume_albedo': (Sdf.ValueTypeNames.Color3f, Gf.Vec3f(.18,.20,.22)),
        'volume_density_scale': (Sdf.ValueTypeNames.Float, .45),
        'directional_bias': (Sdf.ValueTypeNames.Float, .2),
    })
    # The sample volume is Y-up. Rotate its long axis into this Z-up stage.
    plumes = [(-74,52,20,32,75), (70,-38,12,28,110), (-88,-78,18,34,85), (89,88,6,22,58)]
    for i,(x,y,base,width,height) in enumerate(plumes):
        cube = UsdGeom.Cube.Define(stage, root+f'/Smoke_{i+1:02d}')
        cube.CreateSizeAttr(1)
        cube.GetPrim().CreateAttribute('primvars:isVolume', Sdf.ValueTypeNames.Bool).Set(True)
        cube.AddTranslateOp().Set(Gf.Vec3d(origin[0]+x,origin[1]+y,origin[2]+base))
        cube.AddRotateXYZOp().Set(Gf.Vec3f(90,0,i*47))
        # A VDB carries its own native-space bounding box. Scaling it as a
        # unit cube would create kilometer-wide smoke and enclose the camera.
        cube.AddScaleOp().Set(Gf.Vec3f(width/52.857142857,height/105.714285714,width/53.333333333))
        cube.AddTranslateOp(opSuffix='centerGrid').Set(Gf.Vec3d(7.142857143,12.142857143,-.714285714))
        UsdShade.MaterialBindingAPI.Apply(cube.GetPrim()).Bind(smoke)
        cube.GetPrim().SetDocumentation('True 3D VDB smoke; visible with RTX Interactive / non-uniform volumes enabled. Editable position, scale and density.')

    # Keep the existing map's fill light but replace its featureless sky.
    dome = UsdLux.DomeLight.Define(stage, '/SeattleReference/Lighting/OvercastFill')
    dome.CreateTextureFileAttr(Sdf.AssetPath('Assets/wasteland_sky.png'))
    dome.CreateTextureFormatAttr('latlong')
    dome.CreateColorAttr(Gf.Vec3f(.80,.76,.98))
    dome.CreateIntensityAttr(1350)
    if hasattr(dome, 'OrientToStageUpAxis'):
        dome.OrientToStageUpAxis()
    key = UsdLux.DistantLight.Define(stage, root+'/ColdBreakInClouds')
    key.CreateColorAttr(Gf.Vec3f(.88,.92,.87))
    key.CreateIntensityAttr(1500)
    key.CreateAngleAttr(12)
    key.AddRotateXYZOp().Set(Gf.Vec3f(-35,-22,-125))
    fill=UsdLux.DistantLight.Define(stage,root+'/StreetAmbientFill')
    fill.CreateColorAttr(Gf.Vec3f(.78,.82,.83))
    fill.CreateIntensityAttr(500)
    fill.CreateAngleAttr(45)
    fill.AddRotateXYZOp().Set(Gf.Vec3f(-65,0,0))
    for i,(x,y,base,width,height) in enumerate(plumes):
        light = UsdLux.SphereLight.Define(stage, root+f'/SmolderLight_{i+1:02d}')
        light.CreateColorAttr(Gf.Vec3f(1,.13,.025))
        light.CreateIntensityAttr(3800)
        light.CreateRadiusAttr(2.5)
        light.AddTranslateOp().Set(Gf.Vec3d(origin[0]+x,origin[1]+y,origin[2]+base+1))
    return {'smoke_volumes':len(plumes),'lights':len(plumes)+2,'vdb':'Assets/smoke.vdb'}


def apply_renderer_settings(settings):
    """App settings are reapplied by the bundled launcher on reopening."""
    values = {
        '/rtx/rendermode': 'PathTracing',
        '/rtx/pathtracing/ptvol/enabled': True,
        '/rtx/pathtracing/spp': 1,
        '/rtx/pathtracing/totalSpp': 128,
        '/rtx/pathtracing/maxBounces': 4,
        '/rtx/pathtracing/optixDenoiser/enabled': True,
        '/rtx/pathtracing/optixDenoiser/temporalMode/enabled': False,
        '/rtx/post/aa/op': 0,
        '/rtx-transient/dlssg/enabled': False,
        '/rtx/fog/enabled': True,
        '/rtx/fog/fogZup/enabled': True,
        '/rtx/fog/fogStartHeight': 50.0,
        '/rtx/fog/fogHeightDensity': .00045,
        '/rtx/fog/fogHeightFalloff': .018,
        '/rtx/fog/fogStartDist': 45.0,
        '/rtx/fog/fogEndDist': 1900.0,
        '/rtx/fog/fogDistanceDensity': .24,
        '/rtx/fog/fogColor': [.25,.28,.20],
        '/rtx/fog/fogColorIntensity': 1.0,
        '/persistent/app/viewport/camMoveVelocity': .4,
        '/persistent/app/viewport/camVelocityScalerMultAmount': 1.1,
        '/persistent/app/viewport/displayOptions': 1024,
    }
    for key,value in values.items():
        settings.set(key,value)
    return values
