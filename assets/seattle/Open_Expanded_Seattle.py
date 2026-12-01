"""Open an expanded city layer while preserving a snapshot of the user's street."""
import asyncio
import importlib
import json
import os
from pathlib import Path
import sys
import time

import carb.settings
import omni.appwindow
import omni.kit.app
import omni.timeline
import omni.usd
from pxr import Gf,Sdf,Usd,UsdGeom

OUT=Path(__file__).resolve().parent
PROJECT=OUT.parent.parent
WORK=(PROJECT/'work'/'seattle_expanded') if (PROJECT/'outputs').is_dir() else (OUT/'_runtime_expanded')
WORK.mkdir(parents=True,exist_ok=True)
SOURCE=OUT/'Seattle_Wasteland.usda'
SNAPSHOT=OUT/'Seattle_Wasteland_Base.usdc'
SCENE=OUT/'Seattle_Wasteland_Expanded.usda'
APP=omni.kit.app.get_app()
sys.path.insert(0,str(OUT));sys.dont_write_bytecode=True
STATE={'camera':'/SeattleRuins/Cameras/ExpandedWorking','city_mode':'expanded_artistic_reconstruction'}
TASKS={}


def status(state,**extra):
    value={'state':state,'updated':time.time(),'process_id':os.getpid(),'file':str(SCENE),**STATE,**extra}
    temporary=WORK/'status.tmp'
    temporary.write_text(json.dumps(value,indent=2),encoding='utf-8')
    temporary.replace(WORK/'status.json')


async def updates(n):
    for _ in range(n):await APP.next_update_async()


def camera(stage,name,eye,target,focal=32):
    path='/SeattleRuins/Cameras/'+name
    cam=UsdGeom.Camera.Define(stage,path)
    cam.CreateProjectionAttr(UsdGeom.Tokens.perspective)
    cam.CreateFocalLengthAttr(float(focal));cam.CreateHorizontalApertureAttr(36);cam.CreateVerticalApertureAttr(20.25)
    cam.CreateClippingRangeAttr(Gf.Vec2f(.2,100000));cam.CreateFStopAttr(0)
    xf=UsdGeom.Xformable(cam);xf.ClearXformOpOrder()
    xf.AddTransformOp().Set(Gf.Matrix4d().SetLookAt(Gf.Vec3d(*eye),Gf.Vec3d(*target),Gf.Vec3d(0,0,1)).GetInverse())
    return path


def make_cameras(stage):
    camera(stage,'ExpandedAerial',(-1020,1220,650),(0,0,38),31)
    camera(stage,'ExpandedWorking',(-305,552,25.8),(-285,-180,72),25)
    camera(stage,'EastHighway',(507,560,55),(498,0,33),31)
    camera(stage,'Waterfront',(-690,350,40),(-255,-140,55),32)
    camera(stage,'ExpandedStreet',(-121,590,25.5),(-80,50,70),29)


def build_expansion(stage):
    importlib.invalidate_caches()
    import expansion_districts,expansion_infrastructure,expansion_ruinfields,expansion_atmosphere,wasteland_materials
    for module in (expansion_districts,expansion_infrastructure,expansion_ruinfields,expansion_atmosphere,wasteland_materials):importlib.reload(module)
    root=UsdGeom.Xform.Define(stage,'/SeattleRuins/Expansion').GetPrim()
    root.SetDocumentation('City expansion: instanced ruined districts, connected broken avenues, a collapsed elevated highway and derelict industrial waterfront. The original hero street is preserved in the base layer.')
    districts=expansion_districts.build_districts(stage)
    infrastructure=expansion_infrastructure.build_infrastructure(stage)
    ruinfields=expansion_ruinfields.build_ruinfields(stage,districts)
    atmosphere=expansion_atmosphere.build_expanded_atmosphere(stage)
    textures=wasteland_materials.apply_weathered_materials(stage,root_prefix='/SeattleRuins/Expansion')
    make_cameras(stage)
    layer=stage.GetRootLayer()
    layer.customLayerData={'expansionVersion':2,'preferredCamera':'/SeattleRuins/Cameras/ExpandedWorking',
                          'cityMode':'expanded_artistic_reconstruction','baseSnapshot':SNAPSHOT.name,
                          'description':'Expanded wasteland Seattle districts surrounding the original ruined street and Space Needle.'}
    layer.Save()
    return {'districts':districts,'infrastructure':infrastructure,'ruinfields':ruinfields,'atmosphere':atmosphere,'textures':textures}


async def capture(viewport,name):
    from omni.kit.viewport.utility import capture_viewport_to_file
    await viewport.wait_for_rendered_frames(100)
    target=OUT/(Path(name).stem+'.png')
    result=capture_viewport_to_file(viewport,file_path=str(target))
    await result.wait_for_result(completion_frames=20)
    return str(target)


async def main():
    phase='starting'
    try:
        status(phase);await updates(30)
        import ruins_atmosphere
        from omni.kit.viewport.utility import get_active_viewport_window
        required=[OUT/'expansion_districts.py',OUT/'expansion_infrastructure.py',OUT/'expansion_ruinfields.py',OUT/'expansion_road_debris.py']
        while not all(path.is_file() for path in required):
            status('preparing_expansion',waiting_for=[p.name for p in required if not p.is_file()]);await updates(90)
        if not SNAPSHOT.exists():
            source=Sdf.Layer.FindOrOpen(str(SOURCE))
            if not source or not source.Export(str(SNAPSHOT)):raise RuntimeError('Could not preserve the existing street snapshot')
        if not SCENE.exists():
            phase='building_expanded_city';status(phase)
            new=Usd.Stage.CreateNew(str(SCENE));new.GetRootLayer().subLayerPaths=[SNAPSHOT.name]
            UsdGeom.SetStageUpAxis(new,UsdGeom.Tokens.z);UsdGeom.SetStageMetersPerUnit(new,1)
            new.SetDefaultPrim(new.GetPrimAtPath('/SeattleRuins'))
            STATE['build']=build_expansion(new);new=None
        context=omni.usd.get_context()
        result=await context.open_stage_async(str(SCENE))
        if not result[0]:raise RuntimeError('Could not open the expanded city')
        await updates(30)
        stage=context.get_stage();layer=stage.GetRootLayer();stage.SetEditTarget(layer)
        if int(layer.customLayerData.get('expansionVersion',0))<2:
            phase='finishing_road_destruction';status(phase)
            STATE['build']=build_expansion(stage)
        window=get_active_viewport_window()
        if not window:
            from omni.kit.viewport.window import ViewportWindow
            window=ViewportWindow('Expanded Seattle Wasteland',width=1600,height=900)
        TASKS['window']=window;viewport=window.viewport_api
        viewport.resolution=(1600,900);viewport.camera_path=STATE['camera']
        timeline=omni.timeline.get_timeline_interface();timeline.stop();timeline.set_current_time(0)
        settings=carb.settings.get_settings();ruins_atmosphere.apply_renderer_settings(settings)
        settings.set('/rtx/fog/fogEndDist',3500.0)
        settings.set('/rtx/fog/fogDistanceDensity',.18)
        app_window=omni.appwindow.get_default_app_window();STATE['app_window_created']=bool(app_window and app_window.get_window())
        phase='rendering_expanded_preview';status(phase)
        preview=await capture(viewport,'Seattle_Wasteland_Expanded_Preview')
        status('ready_for_editing',preview=preview,edit_layer=layer.identifier)
        last_nonce=None;control=WORK/'control.json'
        allowed={'ExpandedAerial','ExpandedWorking','EastHighway','Waterfront','ExpandedStreet','Street','Aerial','Working'}
        while True:
            await updates(15)
            try:command=json.loads(control.read_text(encoding='utf-8-sig')) if control.exists() else {}
            except (ValueError,OSError):continue
            nonce=command.get('nonce')
            if not nonce or nonce==last_nonce:continue
            last_nonce=nonce
            if command.get('quit'):
                settings.set('/app/file/ignoreUnsavedOnExit',True);APP.post_quit();return
            if command.get('rebuild_expansion'):STATE['build']=build_expansion(stage)
            if command.get('camera') in allowed:
                STATE['camera']='/SeattleRuins/Cameras/'+command['camera'];viewport.camera_path=STATE['camera']
            if command.get('camera_eye') and command.get('camera_target'):
                STATE['camera']=camera(stage,'ExpandedWorking',command['camera_eye'],command['camera_target'],command.get('focal',32));viewport.camera_path=STATE['camera']
            for key,value in command.get('settings',{}).items():
                if key.startswith(('/rtx/','/persistent/app/viewport/')):settings.set(key,value)
            if command.get('save'):layer.Save()
            if command.get('capture'):preview=await capture(viewport,str(command['capture']))
            status('ready_for_editing',preview=preview,last_nonce=last_nonce,edit_layer=layer.identifier)
    except Exception as exc:status('error',phase=phase,error_type=type(exc).__name__,error=str(exc))


TASKS['main']=asyncio.ensure_future(main())
