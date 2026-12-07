"""Offline 3D close-up: view/capture real dataset effects without ion access."""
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
from omni.kit.viewport.utility import capture_viewport_to_file,get_active_viewport_window

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/'.local'/'dataset_sun';RUN.mkdir(parents=True,exist_ok=True)
APP=omni.kit.app.get_app();SETTINGS=carb.settings.get_settings()
CAMERA='/SeattleQuake/Cameras/DatasetSun'

def status(state,**extra):
    value={'state':state,'pid':os.getpid(),'updated':time.time(),**extra}
    temporary=RUN/'status.tmp';temporary.write_text(json.dumps(value),encoding='utf-8');temporary.replace(RUN/'status.json')

async def main():
    power=ctypes.WinDLL('kernel32').SetThreadExecutionState
    try:
        status('opening_sun_preview')
        for _ in range(30):await APP.next_update_async()
        context=omni.usd.get_context();timeline=omni.timeline.get_timeline_interface();timeline.stop()
        result=await context.open_stage_async(str(ROOT/'Seattle_Dataset_Sun.usda'))
        if not result[0]:raise RuntimeError('Could not open data detail scene')
        stage=context.get_stage()
        from omni.kit.viewport.window import ViewportWindow
        window=get_active_viewport_window() or ViewportWindow('USGS Data Responses',width=1920,height=1080)
        view=window.viewport_api;view.resolution=(1920,1080);view.camera_path=CAMERA
        from omni.kit.viewport.actions import toggle_grid_visibility,toggle_axis_visibility
        toggle_grid_visibility(view,False);toggle_axis_visibility(view,False)
        SETTINGS.set('/rtx/rendermode','RaytracedLighting');SETTINGS.set('/rtx/post/aa/op',3)
        SETTINGS.set('/rtx-transient/dlssg/enabled',False)
        SETTINGS.set('/rtx/post/tonemap/exposureBias',.05)
        SETTINGS.set('/rtx/fog/enabled',False)
        SETTINGS.set('/app/viewport/grid/enabled',False)
        SETTINGS.set('/persistent/app/viewport/grid/enabled',False)
        SETTINGS.set('/persistent/app/viewport/displayOptions',0)
        SETTINGS.set('/app/viewport/outline/enabled',False)
        SETTINGS.set('/app/viewport/boundingBoxes/enabled',False)
        SETTINGS.set('/rtx/post/lensFlares/enabled',True)
        SETTINGS.set('/rtx/post/lensFlares/flareScale',.005)
        SETTINGS.set('/rtx/post/lensFlares/energyConstrainingBlend',True)
        SETTINGS.set('/rtx/post/lensFlares/physicalSettings',True)
        variants=stage.GetPrimAtPath('/SeattleQuake').GetVariantSets().GetVariantSet('datasetResponse')
        async def shot(frame,path,settle=4):
            timeline.stop();timeline.set_current_time(frame/24)
            await view.wait_for_rendered_frames(settle)
            capture=capture_viewport_to_file(view,file_path=str(path));await capture.wait_for_result(completion_frames=1)
        for mode in ('enabled','bypass'):
            variants.SetVariantSelection(mode)
            await shot(185,RUN/f'Dataset_{mode}.png',16)
        variants.SetVariantSelection('enabled')
        timeline.set_current_time(96/24)
        status('ready',camera=CAMERA)
        control=RUN/'control.json';last=None
        while context.get_stage()==stage:
            await APP.next_update_async()
            try:command=json.loads(control.read_text(encoding='utf-8-sig')) if control.exists() else {}
            except (OSError,ValueError):continue
            nonce=command.get('nonce')
            if not nonce or nonce==last:continue
            last=nonce
            if command.get('quit'):APP.post_quit();return
            if command.get('reload_sun'):stage.GetRootLayer().Reload()
            if command.get('sky_intensity') is not None:
                stage.GetPrimAtPath('/SeattleQuake/Lighting/CloudSky').GetAttribute('inputs:intensity').Set(float(command['sky_intensity']))
            if command.get('variant') in ('enabled','bypass'):variants.SetVariantSelection(command['variant'])
            if command.get('capture'):await shot(int(command.get('frame',185)),RUN/(Path(command['capture']).stem+'.png'),12)
            if command.get('render'):
                power(0x80000003);variants.SetVariantSelection('enabled')
                folder=RUN/'frames';folder.mkdir(exist_ok=True)
                started=time.monotonic()
                for frame in range(96,432):
                    await shot(frame,folder/f'frame_{frame-96:04d}.png',2)
                    if frame%8==0 or frame==431:status('rendering',completed=frame-95,total=336,elapsed_seconds=round(time.monotonic()-started))
                power(0x80000000)
                status('frames_ready',completed=336,last_nonce=last)
            else:status('ready',last_nonce=last)
    except Exception as exc:status('error',error=str(exc),trace=traceback.format_exc()[-1500:])
    finally:power(0x80000000)

TASK=asyncio.ensure_future(main())
