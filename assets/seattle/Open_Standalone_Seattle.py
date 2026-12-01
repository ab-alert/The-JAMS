"""Open an editable artistic reconstruction using the installed Composer SDK."""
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
from pxr import Gf, Sdf, Usd, UsdGeom

OUT=Path(__file__).resolve().parent
PROJECT=OUT.parent.parent
WORK=(PROJECT/'work'/'seattle_wasteland') if (PROJECT/'outputs').is_dir() else (OUT/'_runtime')
WORK.mkdir(parents=True,exist_ok=True)
SCENE=OUT/'Seattle_Wasteland.usda'
APP=omni.kit.app.get_app()
sys.path.insert(0,str(OUT))
sys.dont_write_bytecode=True
STATE={'camera':'/SeattleRuins/Cameras/Street','ground':22.0,'city_mode':'editable_artistic_reconstruction'}
TASKS={}


def status(state,**extra):
    payload={'state':state,'updated':time.time(),'process_id':os.getpid(),'file':str(SCENE),**STATE,**extra}
    temp=WORK/'status.tmp'
    temp.write_text(json.dumps(payload,indent=2),encoding='utf-8')
    temp.replace(WORK/'status.json')


async def updates(n):
    for _ in range(n):
        await APP.next_update_async()


def camera(stage,name,eye,target,focal=32):
    path='/SeattleRuins/Cameras/'+name
    cam=UsdGeom.Camera.Define(stage,path)
    cam.CreateProjectionAttr(UsdGeom.Tokens.perspective)
    cam.CreateFocalLengthAttr(float(focal))
    cam.CreateHorizontalApertureAttr(36)
    cam.CreateVerticalApertureAttr(20.25)
    cam.CreateClippingRangeAttr(Gf.Vec2f(.2,100000))
    cam.CreateFStopAttr(0)
    xf=UsdGeom.Xformable(cam)
    xf.ClearXformOpOrder()
    xf.AddTransformOp().Set(Gf.Matrix4d().SetLookAt(Gf.Vec3d(*eye),Gf.Vec3d(*target),Gf.Vec3d(0,0,1)).GetInverse())
    return path


def make_cameras(stage):
    camera(stage,'Aerial',(-205,610,257),(0,65,100),32)
    camera(stage,'Street',(-3.8,384,25.8),(0,0,100),32)
    camera(stage,'Working',(-25,395,37),(0,180,40),30)


def rebuild(stage):
    import ruins_geometry,ruins_atmosphere,seattle_landmarks,wasteland_architecture,wasteland_props,wasteland_materials
    for module in (ruins_geometry,ruins_atmosphere,seattle_landmarks,wasteland_architecture,wasteland_props,wasteland_materials):
        importlib.reload(module)
    geometry=ruins_geometry.build_ruins(stage,origin=(0,270,22))
    city=seattle_landmarks.build_seattle_context(stage,ground=22)
    UsdGeom.Imageable(stage.GetPrimAtPath('/SeattleRuins/Destruction/Buildings')).CreateVisibilityAttr('invisible')
    architecture=wasteland_architecture.build_architecture(stage,origin=(0,270,22))
    props=wasteland_props.build_props(stage,origin=(0,270,22))
    atmosphere=ruins_atmosphere.build_atmosphere(stage,(0,270,22))
    textures=wasteland_materials.apply_weathered_materials(stage)
    make_cameras(stage)
    root=stage.GetRootLayer()
    root.customLayerData={'ruinsVersion':1,'groundHeight':22.0,'preferredCamera':'/SeattleRuins/Cameras/Street',
                          'cityMode':'editable_artistic_reconstruction',
                          'description':'Post-apocalyptic Seattle: ruined masonry street, dense debris, abandoned transit, storm sky, Space Needle. Editable artistic reconstruction.'}
    root.Save()
    return {'geometry':geometry,'city':city,'architecture':architecture,'props':props,'atmosphere':atmosphere,'textures':textures}


async def capture(viewport,name):
    from omni.kit.viewport.utility import capture_viewport_to_file
    await viewport.wait_for_rendered_frames(80)
    path=OUT/(Path(name).stem+'.png')
    cap=capture_viewport_to_file(viewport,file_path=str(path))
    await cap.wait_for_result(completion_frames=20)
    return str(path)


async def main():
    phase='starting'
    try:
        status(phase)
        await updates(30)
        import ruins_atmosphere
        from omni.kit.viewport.utility import get_active_viewport_window
        required=[OUT/'wasteland_architecture.py',OUT/'wasteland_props.py',OUT/'Assets'/'weathered_concrete.png',OUT/'Assets'/'wasteland_sky.png']
        while not all(path.is_file() for path in required):
            status('preparing_scene_assets',waiting_for=[path.name for path in required if not path.is_file()])
            await updates(90)
        created=not SCENE.exists()
        if created:
            stage=Usd.Stage.CreateNew(str(SCENE))
            UsdGeom.SetStageUpAxis(stage,UsdGeom.Tokens.z)
            UsdGeom.SetStageMetersPerUnit(stage,1)
            stage.SetStartTimeCode(0);stage.SetEndTimeCode(287)
            stage.SetFramesPerSecond(24);stage.SetTimeCodesPerSecond(24)
            prim=UsdGeom.Xform.Define(stage,'/SeattleRuins').GetPrim()
            prim.SetDocumentation('Editable post-disaster Seattle art scene. Space Needle and skyline are artistic reconstructions, not survey geometry. Original Cesium file remains separate.')
            stage.SetDefaultPrim(prim)
            phase='building_ruins';status(phase)
            STATE['build']=rebuild(stage)
            stage=None
        context=omni.usd.get_context()
        opened=await context.open_stage_async(str(SCENE))
        if not opened[0]:
            raise RuntimeError('Composer could not open the new ruins scene')
        await updates(30)
        stage=context.get_stage();root=stage.GetRootLayer()
        stage.SetEditTarget(root)
        window=get_active_viewport_window()
        if not window:
            from omni.kit.viewport.window import ViewportWindow
            window=ViewportWindow('Ruined Seattle',width=1280,height=720)
        TASKS['window']=window
        viewport=window.viewport_api
        viewport.resolution=(1600,900)
        viewport.camera_path=STATE['camera']
        timeline=omni.timeline.get_timeline_interface();timeline.stop();timeline.set_current_time(0)
        settings=carb.settings.get_settings()
        STATE['renderer_settings']=ruins_atmosphere.apply_renderer_settings(settings)
        app_window=omni.appwindow.get_default_app_window()
        STATE['app_window_created']=bool(app_window and app_window.get_window())
        phase='rendering_preview';status(phase)
        preview=await capture(viewport,'Seattle_Wasteland_Preview')
        status('ready_for_editing',preview=preview,edit_layer=root.identifier)
        control=WORK/'control.json';last_nonce=None
        while True:
            await updates(15)
            try:
                command=json.loads(control.read_text(encoding='utf-8-sig')) if control.exists() else {}
            except (ValueError,OSError):
                continue
            nonce=command.get('nonce')
            if nonce and nonce!=last_nonce:
                last_nonce=nonce
                if command.get('quit'):
                    settings.set('/app/file/ignoreUnsavedOnExit',True);APP.post_quit();return
                if command.get('rebuild'):
                    STATE['build']=rebuild(stage)
                if command.get('rebuild_atmosphere'):
                    importlib.reload(ruins_atmosphere)
                    ruins_atmosphere.build_atmosphere(stage,(0,270,22))
                    ruins_atmosphere.apply_renderer_settings(settings)
                if command.get('camera') in ('Aerial','Street','Working'):
                    STATE['camera']='/SeattleRuins/Cameras/'+command['camera']
                    viewport.camera_path=STATE['camera']
                if command.get('camera_eye') and command.get('camera_target'):
                    STATE['camera']=camera(stage,'Working',command['camera_eye'],command['camera_target'],command.get('focal',32))
                    viewport.camera_path=STATE['camera']
                for key,value in command.get('settings',{}).items():
                    if key.startswith(('/rtx/','/persistent/app/viewport/')):
                        settings.set(key,value)
                if command.get('hide_atmosphere') is not None:
                    UsdGeom.Imageable(stage.GetPrimAtPath('/SeattleRuins/Atmosphere')).GetVisibilityAttr().Set('invisible' if command['hide_atmosphere'] else 'inherited')
                if command.get('save'):
                    root.Save()
                if command.get('capture'):
                    preview=await capture(viewport,str(command['capture']))
                status('ready_for_editing',preview=preview,last_nonce=last_nonce,edit_layer=root.identifier)
    except Exception as exc:
        status('error',phase=phase,error_type=type(exc).__name__,error=str(exc))


TASKS['main']=asyncio.ensure_future(main())

