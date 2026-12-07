"""Composer SDK viewer and reviewed-viewport capture for the USGS response layer."""
import asyncio
import ctypes
import json
import os
from pathlib import Path
import time
import traceback
import carb.settings
import omni.kit.app
import omni.timeline
import omni.usd
from omni.kit.viewport.utility import get_active_viewport_window, capture_viewport_to_file
from pxr import Sdf, Usd, UsdGeom

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/'.local'/'dataset_behaviors'
RUN.mkdir(parents=True,exist_ok=True)
SCENE=ROOT/'Seattle_Dataset_Behaviors.usda'
CAMERA='/SeattleQuake/Cameras/DatasetRooftop'
APP=omni.kit.app.get_app()
SETTINGS=carb.settings.get_settings()
STATE={}


def report(state,**extras):
    data={'state':state,'pid':os.getpid(),'updated':time.time(),'scene':str(SCENE),**STATE,**extras}
    temporary=RUN/'status.tmp'
    temporary.write_text(json.dumps(data,indent=2),encoding='utf-8')
    temporary.replace(RUN/'status.json')


async def main():
    power=ctypes.WinDLL('kernel32').SetThreadExecutionState
    try:
        report('opening_dataset_scene')
        from cesium.omniverse.bindings import acquire_cesium_omniverse_interface
        from omni.kit.viewport.window import ViewportWindow
        iface=acquire_cesium_omniverse_interface()
        context=omni.usd.get_context()
        timeline=omni.timeline.get_timeline_interface();timeline.stop()
        opened=await context.open_stage_async(str(SCENE))
        if not opened[0]:raise RuntimeError('Could not open data response scene')
        stage=context.get_stage()
        # Cesium authorization is handled only by its normal in-app UI.
        iface.reload_tileset('/Google_Photorealistic_3D_Tiles')
        window=get_active_viewport_window() or ViewportWindow('Seattle USGS Dataset',width=1280,height=720)
        view=window.viewport_api;view.resolution=(1280,720);view.camera_path=CAMERA
        SETTINGS.set('/rtx/rendermode','RaytracedLighting')
        SETTINGS.set('/rtx/post/aa/op',3)
        SETTINGS.set('/rtx-transient/dlssg/enabled',False)
        SETTINGS.set('/rtx/fog/enabled',True)
        SETTINGS.set('/rtx/fog/fogZup/enabled',True)
        SETTINGS.set('/rtx/fog/fogStartHeight',17.)
        SETTINGS.set('/rtx/fog/fogHeightFalloff',.025)
        SETTINGS.set('/rtx/fog/fogStartDist',10.)
        SETTINGS.set('/rtx/fog/fogEndDist',1150.)
        SETTINGS.set('/persistent/app/viewport/camMoveVelocity',.4)
        variants=stage.GetPrimAtPath('/SeattleQuake').GetVariantSets().GetVariantSet('datasetResponse')
        variants.SetVariantSelection('enabled')
        motion=stage.GetPrimAtPath('/SeattleQuake/USGS_Motion')
        credits={}

        def stats():
            value=iface.get_render_statistics()
            return {'tiles':value.tiles_rendered,'triangles':value.triangles_rendered,
                    'pending':value.tiles_loading_worker+value.tiles_loading_main}

        def pose(frame):
            timeline.set_current_time(frame/24.)
            storm=float(motion.GetAttribute('look:stormProgress').Get(frame))
            strength=float(motion.GetAttribute('quake:shakingStrength').Get(frame))
            SETTINGS.set('/rtx/fog/fogColor',[.52-.12*storm,.58-.13*storm,.60-.09*storm])
            SETTINGS.set('/rtx/fog/fogDistanceDensity',.025+.29*storm+.09*strength)
            SETTINGS.set('/rtx/fog/fogHeightDensity',.00004+.0005*storm+.0007*strength)
            SETTINGS.set('/rtx/post/tonemap/exposureBias',.57-.82*storm-.10*strength)

        async def wait_tiles(limit=90):
            started=time.monotonic();last=0.;stable=0
            while time.monotonic()-started<limit:
                await APP.next_update_async()
                s=stats();stable=stable+1 if s['triangles']>500000 and s['pending']<90 else 0
                elapsed=time.monotonic()-started
                if elapsed-last>4:
                    report('loading_cesium_map',elapsed_seconds=round(elapsed),**s);last=elapsed
                if stable>=8:return
            if stats()['triangles']<10000:raise RuntimeError('Select an authorized project token in the Composer Cesium panel; map tiles have not loaded')

        async def capture(frame,path,settle=3):
            pose(frame)
            await view.wait_for_rendered_frames(settle)
            result=capture_viewport_to_file(view,file_path=str(path))
            await result.wait_for_result(completion_frames=2)
            for html,onscreen in iface.get_credits():credits[html]=onscreen or credits.get(html,False)

        pose(177)
        try:
            await wait_tiles()
        except RuntimeError:
            # Leave the viewer alive while the user selects authorization in
            # Cesium's own UI; no account or token data is accessed by this code.
            report('requires_user_cesium_authorization',frame=177,**stats())
            last_notice=time.monotonic()
            while stats()['triangles']<10000:
                await APP.next_update_async()
                if time.monotonic()-last_notice>8:
                    report('requires_user_cesium_authorization',frame=177,**stats())
                    last_notice=time.monotonic()
            await wait_tiles(45)
        await capture(177,RUN/'Dataset_Enabled_Preview.png',8)
        variants.SetVariantSelection('bypass')
        await capture(177,RUN/'Dataset_Bypass_Preview.png',8)
        variants.SetVariantSelection('enabled');pose(96)
        report('ready',frame=96,variant='enabled',**stats())
        control=RUN/'control.json';last_nonce=None;last_frame=96
        while context.get_stage()==stage:
            await APP.next_update_async()
            current=min(431,max(0,round(timeline.get_current_time()*24)))
            if current!=last_frame:pose(current);last_frame=current
            try:command=json.loads(control.read_text(encoding='utf-8-sig')) if control.exists() else {}
            except (OSError,ValueError):continue
            nonce=command.get('nonce')
            if not nonce or nonce==last_nonce:continue
            last_nonce=nonce
            if command.get('quit'):APP.post_quit();return
            if command.get('variant') in ('enabled','bypass'):
                variants.SetVariantSelection(command['variant'])
            if 'frame' in command:timeline.stop();pose(max(0,min(431,int(command['frame']))))
            if command.get('capture'):
                await capture(int(command.get('frame',177)),RUN/(Path(command['capture']).stem+'.png'),8)
            if command.get('render'):
                timeline.stop();variants.SetVariantSelection('enabled')
                folder=RUN/'frames';folder.mkdir(exist_ok=True)
                power(0x80000003)
                pose(96);await wait_tiles(45)
                started=time.monotonic()
                for frame in range(96,432):
                    if stats()['triangles']<100000:await wait_tiles(30)
                    await capture(frame,folder/f'frame_{frame-96:04d}.png',2)
                    if frame%8==0 or frame==431:
                        report('rendering_dataset_demo',completed=frame-95,total=336,
                            elapsed_seconds=round(time.monotonic()-started),**stats())
                (RUN/'credits.json').write_text(json.dumps([{'html':k,'onscreen':v} for k,v in credits.items()]),encoding='utf-8')
                power(0x80000000);STATE['frames_ready']=336
                pose(96)
            report('ready',last_nonce=nonce,variant=variants.GetVariantSelection(),**stats())
    except Exception as exc:
        report('error',error_type=type(exc).__name__,error=str(exc),trace=traceback.format_exc()[-1500:])
    finally:power(0x80000000)


TASK=asyncio.ensure_future(main())
