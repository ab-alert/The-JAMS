"""Run inside Kit: open Jiayue's scene and select her authoring layer."""
import asyncio
import json
from pathlib import Path
import sys

import carb.settings
import omni.kit.app
import omni.timeline
import omni.usd
from pxr import Sdf, Usd

PROJECT = Path(__file__).resolve().parents[1]
SCENE = PROJECT / 'Seattle_Cinematic.usda'
AUTHORING_LAYER = PROJECT / 'layers' / 'firstworld_jiayue.usda'
CAMERA = '/SeattleRuins/ThirdPerson/Cameras/MixedCut'
APP = omni.kit.app.get_app()
TASKS = {}


def status(state, **extra):
    runtime = PROJECT / '.local' / 'composer'
    runtime.mkdir(parents=True, exist_ok=True)
    (runtime / 'status.json').write_text(json.dumps({
        'state': state, 'scene': str(SCENE), 'camera': CAMERA,
        'authoring_layer': str(AUTHORING_LAYER), **extra,
    }, indent=2), encoding='utf-8')


async def main():
    try:
        status('opening_scene')
        for _ in range(24):
            await APP.next_update_async()
        if not SCENE.is_file() or not AUTHORING_LAYER.is_file():
            raise FileNotFoundError('The contribution scene or personal authoring layer is missing.')
        context = omni.usd.get_context()
        opened = await context.open_stage_async(str(SCENE))
        if not opened[0]:
            raise RuntimeError('Composer could not open Seattle_Cinematic.usda.')
        for _ in range(24):
            await APP.next_update_async()
        stage = context.get_stage()
        personal_layer = Sdf.Layer.FindOrOpen(str(AUTHORING_LAYER))
        if not personal_layer or not stage.GetPrimAtPath(CAMERA):
            raise RuntimeError('The personal layer or MixedCut camera is missing.')
        if stage.GetTimeCodesPerSecond() != 24:
            raise RuntimeError('The source project must retain its 24fps timeline.')
        stage.SetEditTarget(Usd.EditTarget(personal_layer))
        from omni.kit.viewport.utility import get_active_viewport_window
        window = get_active_viewport_window()
        if not window:
            from omni.kit.viewport.window import ViewportWindow
            window = ViewportWindow('Seattle Cinematic', width=1280, height=720)
        TASKS['window'] = window
        window.viewport_api.resolution = (1280, 720)
        window.viewport_api.camera_path = CAMERA
        source_scripts = PROJECT / 'assets' / 'seattle'
        sys.path.insert(0, str(source_scripts))
        sys.dont_write_bytecode = True
        from cataclysm_look import renderer_settings
        renderer_settings(carb.settings.get_settings())
        timeline = omni.timeline.get_timeline_interface()
        timeline.stop()
        timeline.set_current_time(0)
        status('ready_for_editing', frame=0, fps=24, timeline=[0, 384])
    except Exception as error:
        status('error', error_type=type(error).__name__, error=str(error))


TASKS['main'] = asyncio.ensure_future(main())
