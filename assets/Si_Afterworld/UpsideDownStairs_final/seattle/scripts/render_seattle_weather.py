"""Composer script for the fixed-camera pre-collapse weather sequence."""
from pathlib import Path
import asyncio
import ctypes
import json
import os
import sys
import time

import carb.settings
import omni.kit.app
import omni.timeline
import omni.usd
from omni.kit.viewport.utility import capture_viewport_to_file, get_active_viewport_window
from pxr import Usd, UsdGeom

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT/'.local'/'weather_export'
CAMERA = '/SeattleBefore/Cameras/WeatherComparison'
SETTINGS = carb.settings.get_settings()
APP = omni.kit.app.get_app()
TIMELINE = omni.timeline.get_timeline_interface()
sys.path.insert(0,str(ROOT/'assets'/'seattle'))
sys.dont_write_bytecode = True


def status(state, **extras):
    info = {'state':state,'process_id':os.getpid(),'updated':time.time(), **extras}
    target=RUNTIME/'status.json'
    tmp=target.with_suffix('.tmp')
    tmp.write_text(json.dumps(info),encoding='utf-8')
    tmp.replace(target)


async def capture(view, path, settle):
    await view.wait_for_rendered_frames(settle)
    result=capture_viewport_to_file(view,file_path=str(path))
    await result.wait_for_result(completion_frames=4)


async def main():
    power=ctypes.WinDLL('kernel32').SetThreadExecutionState
    power(0x80000003)
    try:
        status('opening')
        TIMELINE.stop()
        ctx=omni.usd.get_context()
        opened=await ctx.open_stage_async(str(ROOT/'Seattle_Before_Weather.usda'))
        if not opened[0]:
            raise RuntimeError('Cannot open the pre-collapse USD scene')
        stage=ctx.get_stage()
        view=get_active_viewport_window().viewport_api
        view.resolution=(1920,1080)
        view.camera_path=CAMERA
        from cataclysm_look import renderer_settings
        renderer_settings(SETTINGS)
        SETTINGS.set('/rtx/pathtracing/spp',4)
        SETTINGS.set('/rtx/pathtracing/totalSpp',12)
        SETTINGS.set('/rtx/fog/fogColor',[.58,.66,.72])
        SETTINGS.set('/rtx/fog/fogStartHeight',0.)
        SETTINGS.set('/rtx/fog/fogHeightFalloff',.003)
        SETTINGS.set('/rtx/fog/fogStartDist',35.)
        SETTINGS.set('/rtx/fog/fogEndDist',1300.)
        weather=stage.GetPrimAtPath('/SeattleBefore/Weather')
        haze=weather.GetAttribute('weather:haze')
        fps=stage.GetTimeCodesPerSecond()
        count=int(stage.GetEndTimeCode())+1
        frames=RUNTIME/'frames'
        frames.mkdir(exist_ok=True)

        def time_frame(frame):
            value=float(haze.Get(Usd.TimeCode(frame)))
            SETTINGS.set('/rtx/fog/fogDistanceDensity',.05+value*.59)
            SETTINGS.set('/rtx/fog/fogHeightDensity',.00006+value*.001)
            TIMELINE.set_current_time(frame/fps)

        for frame in (0,96):
            time_frame(frame)
            await capture(view,RUNTIME/f'preview_{frame:03d}.png',22)
        status('preview_ready')
        # Keep the file renderer isolated from the user's editing stage.
        marker=RUNTIME/'render_requested'
        while not marker.exists():
            await APP.next_update_async()
        for frame in range(count):
            time_frame(frame)
            await capture(view,frames/f'frame_{frame:04d}.png',4)
            if frame%8==0 or frame==count-1:
                status('rendering',frames_completed=frame+1,total_frames=count)
        deadline=time.monotonic()+30
        expected=[frames/f'frame_{frame:04d}.png' for frame in range(count)]
        while not all(p.is_file() and p.stat().st_size>1000 for p in expected):
            if time.monotonic()>deadline:
                raise RuntimeError('Some viewport captures did not reach disk.')
            await APP.next_update_async()
        status('frames_ready',frames_completed=count,total_frames=count)
        time_frame(96)
        power(0x80000000)
        # Match the replayed fog to the USD data when the user scrubs the clip.
        last = 96
        while ctx.get_stage() == stage:
            await APP.next_update_async()
            frame=min(count-1,max(0,int(TIMELINE.get_current_time()*fps+.5)))
            if frame != last:
                value=float(haze.Get(Usd.TimeCode(frame)))
                SETTINGS.set('/rtx/fog/fogDistanceDensity',.05+value*.59)
                SETTINGS.set('/rtx/fog/fogHeightDensity',.00006+value*.001)
                last=frame
    except Exception as exc:
        status('error',error=repr(exc))
    finally:
        power(0x80000000)


TASK = asyncio.ensure_future(main())
