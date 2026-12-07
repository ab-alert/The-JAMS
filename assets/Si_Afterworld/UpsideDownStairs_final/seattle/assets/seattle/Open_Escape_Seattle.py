"""Open the editable first-person Seattle earthquake sequence in Composer."""
import asyncio
import importlib
import json
import math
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

OUT = Path(__file__).resolve().parent
PROJECT = OUT.parent.parent
WORK = PROJECT / 'work' / 'seattle_escape' if (PROJECT / 'outputs').is_dir() else OUT / '_runtime_escape'
WORK.mkdir(parents=True, exist_ok=True)
SCENE = OUT / 'Seattle_FirstPerson_Earthquake.usda'
SOURCE = OUT / 'Seattle_Wasteland_Cataclysm.usda'
APP = omni.kit.app.get_app()
FPS = 24
SECONDS = 16
FRAMES = FPS * SECONDS
CAMERA = '/SeattleRuins/Escape/Cameras/FirstPersonRun'
STATE = {'camera': CAMERA, 'frame': 0}
TASKS = {}
sys.path.insert(0, str(OUT))
sys.dont_write_bytecode = True


def status(state, **extra):
    value = {'state': state, 'updated': time.time(), 'process_id': os.getpid(), 'file': str(SCENE), **STATE, **extra}
    temporary = WORK / 'status.tmp'
    temporary.write_text(json.dumps(value, indent=2), encoding='utf-8')
    temporary.replace(WORK / 'status.json')


async def updates(count):
    for _ in range(count):
        await APP.next_update_async()


def city_tremor(stage):
    """A small shared ground displacement, independent of the reset-stack camera."""
    root = UsdGeom.Xformable(stage.GetPrimAtPath('/SeattleRuins'))
    previous = root.GetPrim().GetAttribute('xformOp:translate:escapeCityTremor')
    op = UsdGeom.XformOp(previous) if previous else root.AddTranslateOp(UsdGeom.XformOp.PrecisionDouble, 'escapeCityTremor')
    peaks = (1.8, 6.2, 10.4, 13.6)
    for frame in range(FRAMES + 1):
        t = frame / FPS
        envelope = min(1.0, sum(math.exp(-((t - peak) / .48) ** 2) for peak in peaks))
        quake = Gf.Vec3d(.11 * math.sin(2 * math.pi * 5.7 * t),
                         .08 * math.sin(2 * math.pi * 4.1 * t + .6),
                         .045 * math.sin(2 * math.pi * 6.7 * t)) * envelope
        op.Set(quake, frame)
    return {'root': '/SeattleRuins', 'peak_seconds': list(peaks), 'max_translation_m': [.11, .08, .045]}


async def capture_still(viewport, name, frame):
    from omni.kit.viewport.utility import capture_viewport_to_file
    timeline = omni.timeline.get_timeline_interface()
    timeline.stop()
    timeline.set_current_time(frame / FPS)
    STATE['frame'] = int(frame)
    await viewport.wait_for_rendered_frames(28)
    path = OUT / (Path(name).stem + '.png')
    result = capture_viewport_to_file(viewport, file_path=str(path))
    await result.wait_for_result(completion_frames=12)
    return str(path)


async def capture_movie(viewport):
    from omni.kit.capture.viewport import CaptureExtension, CaptureOptions, CaptureRangeType, CaptureRenderPreset
    capture = CaptureExtension.get_instance()
    if capture is None:
        capture = CaptureExtension()
        capture.on_startup()
    TASKS['capture_extension'] = capture
    options = CaptureOptions()
    options.camera = CAMERA
    options.output_folder = str(OUT)
    options.file_name = 'Seattle_FirstPerson_Earthquake_16s'
    options.file_type = '.mp4'
    options.range_type = CaptureRangeType.FRAMES
    options.start_frame = 0
    options.end_frame = FRAMES - 1
    options.fps = FPS
    options.animation_fps = FPS
    options.capture_every_Nth_frames = 1
    options.res_width = 1280
    options.res_height = 720
    options.render_preset = CaptureRenderPreset.PATH_TRACE
    options.spp_per_iteration = 1
    options.path_trace_spp = 16
    options.ptmb_subframes_per_frame = 1
    options.real_time_settle_latency_frames = 1
    options.overwrite_existing_frames = True
    capture.options = options
    if not capture.start():
        raise RuntimeError('Composer Movie Capture could not start')
    started = time.monotonic()
    last_status = 0
    while not capture.done:
        await APP.next_update_async()
        elapsed = time.monotonic() - started
        if elapsed - last_status > 4:
            status('rendering_first_person_video', elapsed_seconds=round(elapsed))
            last_status = elapsed
        if elapsed > 1800:
            raise RuntimeError('Movie Capture exceeded 30 minutes')
    await updates(10)
    target = OUT / 'Seattle_FirstPerson_Earthquake_16s.mp4'
    if not target.is_file() or target.stat().st_size < 100000:
        raise RuntimeError('Movie Capture did not produce a usable MP4')
    from mux_escape_audio import mux
    STATE['video_audio'] = mux(target)
    return [str(path) for path in capture.get_outputs()]


async def main():
    phase = 'starting_first_person_project'
    try:
        status(phase)
        await updates(30)
        while not all((OUT / name).is_file() for name in ('escape_camera.py', 'escape_destruction.py', 'escape_look.py')):
            status('waiting_for_sequence_modules')
            await updates(60)
            importlib.invalidate_caches()
        import escape_camera
        import escape_destruction
        import escape_look
        import cataclysm_look
        timeline = omni.timeline.get_timeline_interface()
        timeline.stop()
        if not SCENE.exists():
            stage = Usd.Stage.CreateNew(str(SCENE))
            layer = stage.GetRootLayer()
            layer.subLayerPaths = [SOURCE.name]
            layer.subLayerOffsets[0] = Sdf.LayerOffset(48, 1)
            UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
            UsdGeom.SetStageMetersPerUnit(stage, 1)
            stage.SetDefaultPrim(stage.GetPrimAtPath('/SeattleRuins'))
            layer.Save()
            stage = None
        context = omni.usd.get_context()
        result = await context.open_stage_async(str(SCENE))
        if not result[0]:
            raise RuntimeError('Could not open first-person project')
        await updates(20)
        stage = context.get_stage()
        layer = stage.GetRootLayer()
        stage.SetEditTarget(layer)
        if layer.customLayerData.get('escapeVersion') != 2:
            phase = 'building_first_person_sequence'
            status(phase)
            camera_report = escape_camera.build_camera(stage, fps=FPS, seconds=SECONDS)
            destruction_report = escape_destruction.build_destruction(stage, fps=FPS, seconds=SECONDS)
            tremor_report = city_tremor(stage)
            stage.SetStartTimeCode(0)
            stage.SetEndTimeCode(FRAMES)
            stage.SetTimeCodesPerSecond(FPS)
            stage.SetFramesPerSecond(FPS)
            report = {'camera': camera_report, 'destruction': destruction_report, 'city_tremor': tremor_report,
                      'fps': FPS, 'seconds': SECONDS, 'source_collapse_offset_frames': 48,
                      'source_collapse': 'Existing baked PhysX',
                      'foreground_effects': 'Deterministic editable USD animation'}
            (OUT / 'Seattle_FirstPerson_Sequence_Report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
            layer.customLayerData = {'escapeVersion': 2, 'preferredCamera': CAMERA, 'sequenceReport': 'Seattle_FirstPerson_Sequence_Report.json'}
            layer.Save()
        look_report = escape_look.apply_look(stage)
        report_path = OUT / 'Seattle_FirstPerson_Sequence_Report.json'
        if report_path.is_file():
            report = json.loads(report_path.read_text(encoding='utf-8'))
            report['foreground_look'] = look_report
            report_path.write_text(json.dumps(report, indent=2), encoding='utf-8')
        layer.Save()
        from omni.kit.viewport.utility import get_active_viewport_window
        window = get_active_viewport_window()
        if not window:
            from omni.kit.viewport.window import ViewportWindow
            window = ViewportWindow('Seattle First Person Escape', width=1600, height=900)
        TASKS['window'] = window
        viewport = window.viewport_api
        viewport.resolution = (1280, 720)
        viewport.camera_path = CAMERA
        settings = carb.settings.get_settings()
        cataclysm_look.renderer_settings(settings)
        settings.set('/rtx/pathtracing/totalSpp', 32)
        phase = 'rendering_first_person_preview'
        status(phase)
        preview = await capture_still(viewport, 'Seattle_FirstPerson_Preview', 144)
        STATE['app_window_created'] = bool(omni.appwindow.get_default_app_window().get_window())
        status('ready_for_editing', preview=preview)
        control = WORK / 'control.json'
        last_nonce = None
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
            if command.get('quit'):
                settings.set('/app/file/ignoreUnsavedOnExit', True)
                APP.post_quit()
                return
            if 'frame' in command:
                STATE['frame'] = max(0, min(FRAMES, int(command['frame'])))
                timeline.stop()
                timeline.set_current_time(STATE['frame'] / FPS)
            if command.get('capture'):
                preview = await capture_still(viewport, str(command['capture']), STATE['frame'])
            if command.get('refresh_look'):
                importlib.reload(escape_look)
                escape_look.apply_look(stage)
                layer.Save()
            if command.get('video'):
                STATE.pop('video_error', None)
                try:
                    STATE['video_outputs'] = await capture_movie(viewport)
                except Exception as exc:
                    STATE['video_error'] = str(exc)
                timeline.stop()
                timeline.set_current_time(STATE['frame'] / FPS)
            if command.get('save'):
                layer.Save()
            status('ready_for_editing', preview=preview, last_nonce=last_nonce)
    except Exception as exc:
        status('error', phase=phase, error_type=type(exc).__name__, error=str(exc))


TASKS['main'] = asyncio.ensure_future(main())
