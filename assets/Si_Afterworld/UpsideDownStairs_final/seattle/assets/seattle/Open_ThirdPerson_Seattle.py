"""Build and open a third-person escape shot with the real baked tower fall."""
import asyncio
import importlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import carb.settings
import omni.appwindow
import omni.kit.app
import omni.timeline
import omni.usd
from pxr import Sdf, Usd, UsdGeom

OUT = Path(__file__).resolve().parent
PROJECT = OUT.parent.parent
WORK = PROJECT / 'work' / 'seattle_thirdperson' if (PROJECT / 'outputs').is_dir() else OUT / '_runtime_thirdperson'
WORK.mkdir(parents=True, exist_ok=True)
SCENE = OUT / 'Seattle_ThirdPerson_Collapse.usda'
SOURCE = OUT / 'Seattle_FirstPerson_Earthquake.usda'
APP = omni.kit.app.get_app()
FPS, SECONDS = 24, 12
FRAMES = FPS * SECONDS
CAMERA = '/SeattleRuins/ThirdPerson/Cameras/ChaseCollapse'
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


async def still(viewport, name, frame):
    from omni.kit.viewport.utility import capture_viewport_to_file
    timeline = omni.timeline.get_timeline_interface()
    timeline.stop()
    timeline.set_current_time(frame / FPS)
    STATE['frame'] = int(frame)
    await viewport.wait_for_rendered_frames(28)
    path = OUT / (Path(name).stem + '.png')
    capture = capture_viewport_to_file(viewport, file_path=str(path))
    await capture.wait_for_result(completion_frames=12)
    return str(path)


async def native_movie(viewport):
    from omni.kit.capture.viewport import CaptureExtension, CaptureOptions, CaptureRangeType, CaptureRenderPreset
    capture = CaptureExtension.get_instance()
    if capture is None:
        capture = CaptureExtension()
        capture.on_startup()
    TASKS['capture_extension'] = capture
    options = CaptureOptions()
    options.camera = CAMERA
    options.output_folder = str(OUT)
    options.file_name = 'Seattle_ThirdPerson_Collapse_12s'
    options.file_type = '.mp4'
    options.range_type = CaptureRangeType.FRAMES
    options.start_frame, options.end_frame = 0, FRAMES - 1
    options.fps = options.animation_fps = FPS
    options.capture_every_Nth_frames = 1
    options.res_width, options.res_height = 1280, 720
    options.render_preset = CaptureRenderPreset.PATH_TRACE
    options.spp_per_iteration, options.path_trace_spp = 1, 16
    options.ptmb_subframes_per_frame = 1
    options.real_time_settle_latency_frames = 1
    options.overwrite_existing_frames = True
    capture.options = options
    if not capture.start():
        raise RuntimeError('Composer Movie Capture could not start')
    started, last_status = time.monotonic(), 0
    while not capture.done:
        await APP.next_update_async()
        elapsed = time.monotonic() - started
        if elapsed - last_status > 4:
            status('rendering_third_person_video', elapsed_seconds=round(elapsed))
            last_status = elapsed
        if elapsed > 1800:
            raise RuntimeError('Movie Capture exceeded 30 minutes')
    await updates(10)
    target = OUT / 'Seattle_ThirdPerson_Collapse_12s.mp4'
    if not target.is_file() or target.stat().st_size < 100000:
        raise RuntimeError('Movie Capture did not produce a usable MP4')
    from escape_thirdperson_edit import add_thirdperson_audio, edit_mixed
    STATE['audio'] = add_thirdperson_audio(target)
    status('editing_mixed_perspective_video')
    STATE['mixed_video'] = edit_mixed()
    return str(target)


async def movie(viewport):
    """Render the reviewed viewport directly, avoiding Movie Capture overrides."""
    from omni.kit.viewport.utility import capture_viewport_to_file
    from cataclysm_look import renderer_settings
    import ctypes
    settings = carb.settings.get_settings()
    renderer_settings(settings)
    settings.set('/rtx/pathtracing/spp', 4)
    settings.set('/rtx/pathtracing/totalSpp', 16)
    viewport.camera_path = CAMERA
    viewport.resolution = (1280, 720)
    timeline = omni.timeline.get_timeline_interface()
    timeline.stop()
    folder = WORK / 'viewport_frames'
    folder.mkdir(exist_ok=True)
    power = ctypes.WinDLL('kernel32').SetThreadExecutionState
    power(0x80000003)
    started = time.monotonic()
    try:
        for frame in range(FRAMES):
            timeline.set_current_time(frame / FPS)
            await viewport.wait_for_rendered_frames(5)
            path = folder / f'frame_{frame:04d}.png'
            result = capture_viewport_to_file(viewport, file_path=str(path))
            await result.wait_for_result(completion_frames=1)
            if frame % 6 == 0 or frame == FRAMES - 1:
                status('rendering_third_person_video', frames_completed=frame+1,
                       total_frames=FRAMES, elapsed_seconds=round(time.monotonic()-started),
                       method='reviewed_viewport_frame_sequence')
        executable = shutil.which('ffmpeg') or r'C:\Jianying\JianyingPro\11.6.0.14552\ffmpeg.exe'
        target = OUT / 'Seattle_ThirdPerson_Collapse_12s.mp4'
        from escape_thirdperson_edit import h264_options
        command = [executable, '-v', 'error', '-y', '-framerate', str(FPS),
                   '-i', str(folder / 'frame_%04d.png'), '-frames:v', str(FRAMES),
                   *h264_options(executable),
                   '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709',
                   '-color_trc', 'bt709', '-colorspace', 'bt709',
                   '-movflags', '+faststart', str(target)]
        subprocess.run(command, check=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        from escape_thirdperson_edit import add_thirdperson_audio, edit_mixed
        STATE['audio'] = add_thirdperson_audio(target)
        status('editing_mixed_perspective_video')
        STATE['mixed_video'] = edit_mixed()
        return str(target)
    finally:
        power(0x80000000)


async def main():
    phase = 'starting_third_person_project'
    try:
        status(phase)
        await updates(30)
        needed = ('escape_runner.py', 'escape_thirdperson_camera.py', 'escape_thirdperson_edit.py')
        while not all((OUT / name).is_file() for name in needed):
            status('preparing_character_and_cameras')
            await updates(60)
            importlib.invalidate_caches()
        import escape_runner
        import escape_thirdperson_camera
        import cataclysm_look
        timeline = omni.timeline.get_timeline_interface()
        timeline.stop()
        if not SCENE.exists():
            stage = Usd.Stage.CreateNew(str(SCENE))
            layer = stage.GetRootLayer()
            layer.subLayerPaths = [SOURCE.name]
            layer.subLayerOffsets[0] = Sdf.LayerOffset(-48, 1)
            UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
            UsdGeom.SetStageMetersPerUnit(stage, 1)
            stage.SetDefaultPrim(stage.GetPrimAtPath('/SeattleRuins'))
            layer.Save()
            stage = None
        context = omni.usd.get_context()
        opened = await context.open_stage_async(str(SCENE))
        if not opened[0]:
            raise RuntimeError('Could not open third-person scene')
        await updates(20)
        stage = context.get_stage()
        layer = stage.GetRootLayer()
        stage.SetEditTarget(layer)
        if layer.customLayerData.get('thirdPersonVersion') != 1:
            phase = 'building_animated_runner_and_camera'
            status(phase)
            runner = escape_runner.build_runner(stage, fps=FPS, seconds=SECONDS)
            stage.SetStartTimeCode(0)
            stage.SetEndTimeCode(FRAMES)
            stage.SetTimeCodesPerSecond(FPS)
            stage.SetFramesPerSecond(FPS)
            report = {'runner': runner, 'seconds': SECONDS, 'fps': FPS,
                      'first_person_layer_offset_frames': -48, 'first_person_source_seconds': [2, 14],
                      'tower_motion': 'Existing baked PhysX trajectory, unchanged'}
            (OUT / 'Seattle_ThirdPerson_Sequence_Report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
            layer.customLayerData = {'thirdPersonVersion': 1, 'preferredCamera': CAMERA,
                                     'sequenceReport': 'Seattle_ThirdPerson_Sequence_Report.json'}
            layer.Save()
        camera = escape_thirdperson_camera.build_camera(stage, fps=FPS, seconds=SECONDS)
        report_path = OUT / 'Seattle_ThirdPerson_Sequence_Report.json'
        report = json.loads(report_path.read_text(encoding='utf-8'))
        report['camera'] = camera
        report_path.write_text(json.dumps(report, indent=2), encoding='utf-8')
        layer.Save()
        from omni.kit.viewport.utility import get_active_viewport_window
        window = get_active_viewport_window()
        if not window:
            from omni.kit.viewport.window import ViewportWindow
            window = ViewportWindow('Seattle Third Person Escape', width=1600, height=900)
        TASKS['window'] = window
        viewport = window.viewport_api
        viewport.resolution, viewport.camera_path = (1280, 720), CAMERA
        settings = carb.settings.get_settings()
        cataclysm_look.renderer_settings(settings)
        settings.set('/rtx/pathtracing/totalSpp', 32)
        status('rendering_third_person_preview')
        preview = await still(viewport, 'Seattle_ThirdPerson_Preview', 48)
        STATE['app_window_created'] = bool(omni.appwindow.get_default_app_window().get_window())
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
            if command.get('quit'):
                settings.set('/app/file/ignoreUnsavedOnExit', True)
                APP.post_quit()
                return
            if 'frame' in command:
                STATE['frame'] = max(0, min(FRAMES, int(command['frame'])))
                timeline.stop()
                timeline.set_current_time(STATE['frame'] / FPS)
            if command.get('refresh_camera'):
                importlib.reload(escape_thirdperson_camera)
                report['camera'] = escape_thirdperson_camera.build_camera(stage, fps=FPS, seconds=SECONDS)
                report_path.write_text(json.dumps(report, indent=2), encoding='utf-8')
                layer.Save()
            if command.get('refresh_runner'):
                importlib.reload(escape_runner)
                report['runner'] = escape_runner.build_runner(stage, fps=FPS, seconds=SECONDS)
                report_path.write_text(json.dumps(report, indent=2), encoding='utf-8')
                layer.Save()
            if command.get('capture'):
                preview = await still(viewport, str(command['capture']), STATE['frame'])
            if command.get('video'):
                STATE.pop('video_error', None)
                try:
                    STATE['video'] = await movie(viewport)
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
