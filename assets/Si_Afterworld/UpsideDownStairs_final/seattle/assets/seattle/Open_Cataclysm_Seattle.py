"""Create, physically simulate, bake and open the Seattle chasm catastrophe."""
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
from pxr import Gf,Sdf,Usd,UsdGeom,UsdPhysics,UsdUtils

OUT=Path(__file__).resolve().parent
PROJECT=OUT.parent.parent
WORK=(PROJECT/'work'/'seattle_cataclysm') if (PROJECT/'outputs').is_dir() else (OUT/'_runtime_cataclysm')
WORK.mkdir(parents=True,exist_ok=True)
SOURCE=OUT/'Seattle_Wasteland_Expanded.usda'
SNAPSHOT=OUT/'Seattle_Cataclysm_Base.usdc'
SCENE=OUT/'Seattle_Wasteland_Cataclysm.usda'
LIVE=OUT/'Seattle_Cataclysm_LivePhysics.usdc'
REPORT=OUT/'Seattle_Cataclysm_Physics_Report.json'
APP=omni.kit.app.get_app()
sys.path.insert(0,str(OUT));sys.dont_write_bytecode=True
STATE={'camera':'/SeattleRuins/Cameras/CollapseDetail','frame':96}
TASKS={}


def status(state,**extra):
    value={'state':state,'updated':time.time(),'process_id':os.getpid(),'file':str(SCENE),**STATE,**extra}
    temporary=WORK/'status.tmp';temporary.write_text(json.dumps(value,indent=2),encoding='utf-8');temporary.replace(WORK/'status.json')


async def updates(n):
    for _ in range(n):await APP.next_update_async()


async def physics_probe():
    from cataclysm_physics import bake_physics
    probe=Usd.Stage.CreateInMemory()
    UsdGeom.SetStageUpAxis(probe,UsdGeom.Tokens.z);UsdGeom.SetStageMetersPerUnit(probe,1)
    scene=UsdPhysics.Scene.Define(probe,'/Probe/Scene')
    scene.CreateGravityDirectionAttr(Gf.Vec3f(0,0,-1));scene.CreateGravityMagnitudeAttr(9.81)
    body=UsdGeom.Xform.Define(probe,'/Probe/Body')
    body.AddTranslateOp().Set(Gf.Vec3d(0,0,10));body.AddOrientOp().Set(Gf.Quatf(1))
    UsdPhysics.RigidBodyAPI.Apply(body.GetPrim()).CreateRigidBodyEnabledAttr(True)
    UsdPhysics.MassAPI.Apply(body.GetPrim()).CreateMassAttr(1000)
    cube=UsdGeom.Cube.Define(probe,'/Probe/Body/Collider');cube.CreateSizeAttr(1)
    UsdPhysics.CollisionAPI.Apply(cube.GetPrim())
    report=await bake_physics(probe,['/Probe/Body'],frames=24,fps=24,substeps=5)
    cache=UsdGeom.XformCache(Usd.TimeCode(24));final_z=float(cache.GetLocalToWorldTransform(body.GetPrim()).ExtractTranslation()[2])
    drop=10-final_z
    if not 3.7<drop<6.0:raise RuntimeError('The real PhysX freefall probe did not obey gravity: drop='+str(drop))
    value={'valid':True,'engine':report['engine'],'seconds':1,'expected_freefall_m':4.905,'measured_drop_m':drop,'steps':report['physics_steps']}
    (WORK/'physics_probe.json').write_text(json.dumps(value,indent=2),encoding='utf-8')
    UsdUtils.StageCache.Get().Erase(probe)
    return value


async def still(viewport,name,frame):
    from omni.kit.viewport.utility import capture_viewport_to_file
    timeline=omni.timeline.get_timeline_interface();timeline.stop();timeline.set_current_time(float(frame)/24)
    STATE['frame']=int(frame)
    await viewport.wait_for_rendered_frames(48)
    target=OUT/(Path(name).stem+'.png')
    capture=capture_viewport_to_file(viewport,file_path=str(target));await capture.wait_for_result(completion_frames=20)
    return str(target)


async def manual_movie(viewport):
    from omni.kit.viewport.utility import capture_viewport_to_file
    folder=WORK/'manual_frames';folder.mkdir(parents=True,exist_ok=True)
    timeline=omni.timeline.get_timeline_interface();timeline.stop()
    viewport.resolution=(1280,720)
    settings=carb.settings.get_settings();old_spp=settings.get('/rtx/pathtracing/totalSpp')
    settings.set('/rtx/pathtracing/totalSpp',8)
    for frame in range(288):
        timeline.set_current_time(frame/24)
        await viewport.wait_for_rendered_frames(5)
        result=capture_viewport_to_file(viewport,file_path=str(folder/f'frame_{frame:04d}.png'))
        await result.wait_for_result(completion_frames=1)
        if frame%8==0:status('rendering_falling_video',frame_completed=frame+1,total_frames=288,method='viewport_frame_sequence')
    settings.set('/rtx/pathtracing/totalSpp',old_spp or 64)
    return [str(folder/'frame_%04d.png')]


async def movie(viewport,kind='.mp4'):
    if kind=='.manual':return await manual_movie(viewport)
    manager=APP.get_extension_manager()
    manager.set_extension_enabled_immediate('omni.kit.capture.viewport',True)
    await updates(5)
    from omni.kit.capture.viewport import CaptureExtension,CaptureOptions,CaptureRangeType,CaptureRenderPreset
    options=CaptureOptions();options.camera=STATE['camera']
    options.output_folder=str(OUT if kind=='.mp4' else WORK/'frames')
    Path(options.output_folder).mkdir(parents=True,exist_ok=True)
    options.file_name='Seattle_Cataclysm_Falling_12s';options.file_type=kind
    options.range_type=CaptureRangeType.FRAMES;options.start_frame=0;options.end_frame=287
    options.fps=24;options.animation_fps=24;options.capture_every_Nth_frames=1
    options.res_width=1280;options.res_height=720
    options.render_preset=CaptureRenderPreset.PATH_TRACE
    options.spp_per_iteration=1;options.path_trace_spp=8;options.ptmb_subframes_per_frame=1
    options.real_time_settle_latency_frames=1;options.overwrite_existing_frames=True
    capture=CaptureExtension.get_instance()
    if capture is None:
        capture=CaptureExtension();capture.on_startup();TASKS['capture_extension']=capture
    capture.options=options
    if not capture.start():raise RuntimeError('Composer Movie Capture could not start')
    started=time.monotonic();last=0
    while not capture.done:
        await APP.next_update_async()
        if time.monotonic()-last>3:
            status('rendering_falling_video',elapsed_seconds=round(time.monotonic()-started));last=time.monotonic()
        if time.monotonic()-started>1500:raise RuntimeError('Movie capture exceeded its time limit')
    await updates(10)
    outputs=[str(path) for path in capture.get_outputs()]
    if kind=='.mp4':
        candidates=[Path(path) for path in outputs if str(path).lower().endswith('.mp4')]
        candidates += list(OUT.glob('Seattle_Cataclysm_Falling_12s*.mp4'))
        if not any(path.is_file() and path.stat().st_size>100000 for path in candidates):raise RuntimeError('Movie Capture did not produce a usable MP4')
    return outputs


async def main():
    phase='starting'
    try:
        status(phase);await updates(30);importlib.invalidate_caches()
        required=['cataclysm_terrain.py','cataclysm_physics.py','cataclysm_cameras.py','cataclysm_look.py']
        while not all((OUT/path).is_file() for path in required):
            status('preparing_cataclysm_modules');await updates(90);importlib.invalidate_caches()
        import cataclysm_terrain,cataclysm_physics,cataclysm_cameras,cataclysm_look
        context=omni.usd.get_context()
        settings=carb.settings.get_settings()
        timeline=omni.timeline.get_timeline_interface();timeline.stop()
        if not SCENE.exists():
            phase='testing_real_physx';status(phase)
            STATE['physics_probe']=await physics_probe()
            if not SNAPSHOT.exists():
                source=Sdf.Layer.FindOrOpen(str(SOURCE))
                if not source or not source.Export(str(SNAPSHOT)):raise RuntimeError('Could not preserve the expanded city snapshot')
            fresh=Usd.Stage.CreateNew(str(SCENE));fresh.GetRootLayer().subLayerPaths=[SNAPSHOT.name]
            UsdGeom.SetStageUpAxis(fresh,UsdGeom.Tokens.z);UsdGeom.SetStageMetersPerUnit(fresh,1)
            fresh.SetDefaultPrim(fresh.GetPrimAtPath('/SeattleRuins'));fresh.GetRootLayer().Save();fresh=None
        opened=await context.open_stage_async(str(SCENE))
        if not opened[0]:raise RuntimeError('Could not open the chasm city')
        await updates(20)
        stage=context.get_stage();layer=stage.GetRootLayer();stage.SetEditTarget(layer)
        if not layer.customLayerData.get('physicsBaked'):
            phase='cutting_real_chasm';status(phase)
            terrain=cataclysm_terrain.apply_chasm(stage)
            STATE['terrain_summary']={key:terrain[key] for key in ('terrain_faces','fully_removed_faces','ground_z','floor_z','needle_west_lip_x')}
            sources=[row for row in terrain['falling_candidates'] if '/Expansion/Districts/' in row['path']]
            if not sources:sources=terrain['falling_candidates']
            phase='building_collapse_rig';status(phase)
            rig=cataclysm_physics.setup_physics(stage,sources,terrain['collision_supportpaths']+terrain['cliff_collision_paths'],slab_count=100)
            for path in rig['source_to_hide']:
                prim=stage.GetPrimAtPath(path)
                if prim:UsdGeom.Imageable(prim).CreateVisibilityAttr('invisible')
            cataclysm_cameras.build_cameras(stage)
            cataclysm_look.apply_look(stage)
            layer.customLayerData={'cataclysmVersion':1,'physicsBaked':False,'livePhysicsFile':LIVE.name}
            layer.Export(str(LIVE))
            phase='simulating_and_baking_physx';status(phase,body_count=len(rig['body_paths']))
            def progress(value):status(phase,simulation_progress=value)
            result=await cataclysm_physics.bake_physics(stage,rig,frames=288,fps=24,substeps=5,progress_callback=progress)
            if result['max_vertical_drop_m']<50:raise RuntimeError('The solver did not produce the intended falling motion')
            result['physics_probe']=STATE.get('physics_probe')
            result['terrain']=STATE['terrain_summary'];result['tower_info']=rig['tower_info']
            REPORT.write_text(json.dumps(result,indent=2),encoding='utf-8')
            STATE['physics_summary']={key:result[key] for key in ('body_count','duration_seconds','physics_steps','max_vertical_drop_m','contact_event_count')}
            layer.customLayerData={'cataclysmVersion':1,'physicsBaked':True,'engine':'PhysX CPU fixed-step 120Hz',
                                   'preferredCamera':STATE['camera'],'physicsReport':REPORT.name,'livePhysicsFile':LIVE.name}
            layer.Save()
        from omni.kit.viewport.utility import get_active_viewport_window
        window=get_active_viewport_window()
        if not window:
            from omni.kit.viewport.window import ViewportWindow
            window=ViewportWindow('Seattle Chasm Collapse',width=1600,height=900)
        TASKS['window']=window;viewport=window.viewport_api;viewport.resolution=(1600,900);viewport.camera_path=STATE['camera']
        cataclysm_look.renderer_settings(settings)
        from omni.kit.capture.viewport import CaptureExtension
        capture_extension=CaptureExtension.get_instance()
        if capture_extension is None:
            capture_extension=CaptureExtension();capture_extension.on_startup()
        TASKS['capture_extension']=capture_extension
        app_window=omni.appwindow.get_default_app_window();STATE['app_window_created']=bool(app_window and app_window.get_window())
        phase='rendering_cataclysm_preview';status(phase)
        preview=await still(viewport,'Seattle_Cataclysm_Preview',STATE['frame'])
        phase='ready_for_editing';status(phase,preview=preview,edit_layer=layer.identifier)
        # Capture on explicit local command after the initial visual review.
        control=WORK/'control.json';last_nonce=None
        while True:
            await updates(15)
            try:command=json.loads(control.read_text(encoding='utf-8-sig')) if control.exists() else {}
            except (ValueError,OSError):continue
            nonce=command.get('nonce')
            if not nonce or nonce==last_nonce:continue
            last_nonce=nonce
            if command.get('quit'):settings.set('/app/file/ignoreUnsavedOnExit',True);APP.post_quit();return
            if command.get('camera') in ('CataclysmHero','ChasmLow','CollapseDetail'):
                STATE['camera']='/SeattleRuins/Cameras/'+command['camera'];viewport.camera_path=STATE['camera']
            if 'frame' in command:
                STATE['frame']=max(0,min(288,int(command['frame'])));timeline.stop();timeline.set_current_time(STATE['frame']/24)
            if command.get('capture'):preview=await still(viewport,str(command['capture']),STATE['frame'])
            if command.get('video'):
                try:STATE['video_outputs']=await movie(viewport,command.get('file_type','.mp4'))
                except Exception as exc:STATE['video_error']=str(exc)
                timeline.stop();timeline.set_current_time(STATE['frame']/24);viewport.resolution=(1600,900)
            if command.get('save'):layer.Save()
            status('ready_for_editing',preview=preview,last_nonce=last_nonce,edit_layer=layer.identifier)
    except Exception as exc:status('error',phase=phase,error_type=type(exc).__name__,error=str(exc))


TASKS['main']=asyncio.ensure_future(main())
