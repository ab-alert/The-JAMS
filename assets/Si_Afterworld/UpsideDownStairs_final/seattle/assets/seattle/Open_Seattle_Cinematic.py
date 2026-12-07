"""Open the editable Seattle mixed-camera master in USD Composer."""
import asyncio
import json
import os
from pathlib import Path
import sys
import time

import carb.settings
import omni.kit.app
import omni.timeline
import omni.usd

OUT = Path(__file__).resolve().parent
PROJECT = OUT.parent.parent
WORK = PROJECT / 'work' / 'seattle_cinematic' if (PROJECT / 'outputs').is_dir() else OUT / '_runtime_cinematic'
WORK.mkdir(parents=True, exist_ok=True)
SCENE = OUT / 'Seattle_Escape_Mixed.usda'
CAMERA = '/SeattleRuins/ThirdPerson/Cameras/MixedCut'
FPS, FRAMES = 24, 384
APP = omni.kit.app.get_app()
STATE = {'camera': CAMERA, 'frame': 0, 'resolution': [1280, 720]}
TASKS = {}
sys.path.insert(0, str(OUT))
sys.dont_write_bytecode = True


def status(state, **extra):
    value = {'state': state, 'updated': time.time(), 'process_id': os.getpid(),
             'file': str(SCENE), **STATE, **extra}
    temporary = WORK / 'status.tmp'
    temporary.write_text(json.dumps(value, indent=2), encoding='utf-8')
    temporary.replace(WORK / 'status.json')


async def updates(count):
    for _ in range(count):
        await APP.next_update_async()


async def still(viewport, name, frame):
    from omni.kit.viewport.utility import capture_viewport_to_file
    timeline = omni.timeline.get_timeline_interface()
    timeline.stop()
    timeline.set_current_time(frame / FPS)
    viewport.camera_path = CAMERA
    STATE['frame'] = int(frame)
    await viewport.wait_for_rendered_frames(28)
    path = OUT / (Path(name).stem + '.png')
    result = capture_viewport_to_file(viewport, file_path=str(path))
    await result.wait_for_result(completion_frames=12)
    return str(path)


async def main():
    phase = 'waiting_for_cinematic_master'
    try:
        status(phase)
        await updates(30)
        while not SCENE.is_file():
            await updates(60)
            status(phase)
        phase = 'opening_cinematic_master'
        status(phase)
        timeline = omni.timeline.get_timeline_interface()
        timeline.stop()
        context = omni.usd.get_context()
        opened = await context.open_stage_async(str(SCENE))
        if not opened[0]:
            raise RuntimeError('Could not open Seattle_Escape_Mixed.usda: ' + str(opened))
        await updates(24)
        stage = context.get_stage()
        if not stage.GetPrimAtPath(CAMERA):
            raise RuntimeError('The master is missing its MixedCut camera: ' + CAMERA)
        from omni.kit.viewport.utility import get_active_viewport_window
        window = get_active_viewport_window()
        if not window:
            from omni.kit.viewport.window import ViewportWindow
            window = ViewportWindow('Seattle Cinematic Master', width=1600, height=900)
        TASKS['window'] = window
        viewport = window.viewport_api
        viewport.resolution, viewport.camera_path = (1280, 720), CAMERA
        settings = carb.settings.get_settings()
        from cataclysm_look import renderer_settings
        renderer_settings(settings)
        settings.set('/rtx/pathtracing/totalSpp', 32)
        timeline.stop()
        timeline.set_current_time(0.)
        phase = 'rendering_start_preview'
        status(phase)
        preview = await still(viewport, 'Seattle_Cinematic_Start', 0)
        status('ready_for_editing', preview=preview)
        control, last_nonce = WORK / 'control.json', None
        while True:
            await updates(15)
            try:
                command = json.loads(control.read_text(encoding='utf-8-sig')) if control.exists() else {}
            except (ValueError, OSError):
                continue
            nonce = command.get('nonce')
            if not nonce or nonce == last_nonce:
                continue
            last_nonce = nonce
            try:
                if command.get('quit'):
                    status('closing', last_nonce=last_nonce)
                    settings.set('/app/file/ignoreUnsavedOnExit', True)
                    APP.post_quit()
                    return
                if 'frame' in command:
                    STATE['frame'] = max(0, min(FRAMES, int(command['frame'])))
                    timeline.stop()
                    timeline.set_current_time(STATE['frame'] / FPS)
                    viewport.camera_path = CAMERA
                if command.get('capture'):
                    name = command['capture'] if isinstance(command['capture'], str) else f"Seattle_Cinematic_Frame_{STATE['frame']:03d}"
                    preview = await still(viewport, name, STATE['frame'])
                if command.get('save'):
                    stage.GetRootLayer().Save()
                status('ready_for_editing', preview=preview, last_nonce=last_nonce)
            except Exception as exc:
                status('command_error', preview=preview, last_nonce=last_nonce,
                       error_type=type(exc).__name__, error=str(exc))
    except Exception as exc:
        status('error', phase=phase, error_type=type(exc).__name__, error=str(exc))


TASKS['main'] = asyncio.ensure_future(main())
