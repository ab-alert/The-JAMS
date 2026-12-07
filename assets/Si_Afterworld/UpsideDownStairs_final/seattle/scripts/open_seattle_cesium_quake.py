"""Run inside USD Composer to load Cesium and optionally capture the shot."""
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
from omni.kit.viewport.utility import capture_viewport_to_file, get_active_viewport_window
from pxr import Sdf, Usd, UsdGeom


ROOT = Path(__file__).resolve().parents[1]
SPECTACLE = os.environ.get('SEATTLE_CESIUM_COLLAPSE')=='1'
ROOFTOP = os.environ.get('SEATTLE_CESIUM_ROOFTOP')=='1'
DISTRICT = os.environ.get('SEATTLE_CESIUM_DISTRICT')=='1'
RESUME = os.environ.get('SEATTLE_CESIUM_RESUME')=='1'
STAGE = ROOT/('Seattle_Cesium_District_Collapse.usda' if DISTRICT else
              'Seattle_Cesium_Rooftop_Cinematic.usda' if ROOFTOP else
              'Seattle_Cesium_Collapse.usda' if SPECTACLE else 'Seattle_Cesium_FirstPerson_Quake.usda')
RUNTIME = ROOT/'.local'/('seattle_district' if DISTRICT else 'seattle_rooftop' if ROOFTOP else
                        'cesium_collapse_export' if SPECTACLE else 'cesium_quake_export')
TILE = '/Google_Photorealistic_3D_Tiles'
SERVER = '/CesiumServers/IonOfficial'
CAMERA = '/SeattleQuake/Cameras/WalkerEyes'
APP = omni.kit.app.get_app()
SETTINGS = carb.settings.get_settings()


def report(state, **detail):
    file=RUNTIME/'status.json'
    temp=file.with_suffix('.tmp')
    temp.write_text(json.dumps({'state':state,'pid':os.getpid(),'updated':time.time(),**detail}),encoding='utf-8')
    temp.replace(file)


def authorize(stage):
    server = stage.GetPrimAtPath(SERVER)
    token = server.GetAttribute('cesium:projectDefaultIonAccessToken').Get()
    if token:
        return True
    desktop = Path.home()/'OneDrive'/'Desktop'
    path = 'Jiayue_Ren_midterm/Ren_Jiayue_2.0.usd'
    folder = desktop/'\u684c\u9762\u6587\u4ef6\u5939'
    supplied = os.environ.get('SEATTLE_CESIUM_AUTH_STAGE')
    candidates = [Path(supplied)] if supplied else [folder/path, desktop/path]
    for candidate in candidates:
        if not candidate.is_file():
            continue
        source = Sdf.Layer.FindOrOpen(str(candidate))
        secret = source.GetAttributeAtPath(SERVER+'.cesium:projectDefaultIonAccessToken')
        if secret and secret.default:
            # Only the in-memory session receives the existing local authorization.
            with Sdf.ChangeBlock():
                defaults = stage.GetSessionLayer()
                spec=Sdf.CreatePrimInLayer(defaults,SERVER)
                Sdf.AttributeSpec(spec,'cesium:projectDefaultIonAccessToken',Sdf.ValueTypeNames.String).default=secret.default
                tile=Sdf.CreatePrimInLayer(defaults,TILE)
                Sdf.AttributeSpec(tile,'cesium:ionAccessToken',Sdf.ValueTypeNames.String).default=secret.default
            return True
    return False


def stats(iface):
    s=iface.get_render_statistics()
    return {'tiles':s.tiles_rendered,'triangles':s.triangles_rendered,
            'tiles_pending':s.tiles_loading_worker+s.tiles_loading_main}


async def wait_tiles(iface, limit, phase, minimum=6000, pending_limit=0, allow_pending=True):
    start=time.monotonic()
    last=0.
    stable=0
    while time.monotonic()-start<limit:
        await APP.next_update_async()
        now=stats(iface)
        elapsed=time.monotonic()-start
        if elapsed-last>3.:
            report(phase,elapsed=round(elapsed,1),**now)
            last=elapsed
        ready=now['triangles']>minimum and now['tiles_pending']<=pending_limit
        stable=stable+1 if ready else 0
        if stable>=10:
            return now
    now=stats(iface)
    if now['triangles']>minimum and (allow_pending or now['tiles_pending']<=pending_limit):
        return now
    raise RuntimeError(f'Cesium tile detail was below {minimum} during {phase}')


def sight(storm, dust):
    SETTINGS.set('/rtx/fog/fogColor',[.52-.12*storm,.58-.13*storm,.60-.09*storm])
    SETTINGS.set('/rtx/fog/fogDistanceDensity',.025+.29*storm+.09*dust)
    SETTINGS.set('/rtx/fog/fogHeightDensity',.00004+.0005*storm+.0007*dust)
    SETTINGS.set('/rtx/post/tonemap/exposureBias',.57-.82*storm-.10*dust)


async def main():
    RUNTIME.mkdir(parents=True,exist_ok=True)
    power=ctypes.WinDLL('kernel32').SetThreadExecutionState
    render=os.environ.get('SEATTLE_CESIUM_RENDER')=='1'
    if render:
        power(0x80000003)
    try:
        from cesium.omniverse.bindings import acquire_cesium_omniverse_interface
        from omni.kit.viewport.window import ViewportWindow
        iface=acquire_cesium_omniverse_interface()
        context=omni.usd.get_context()
        timeline=omni.timeline.get_timeline_interface()
        timeline.stop()
        report('opening_scene')
        loaded=await context.open_stage_async(str(STAGE))
        if not loaded[0]:
            raise RuntimeError('Could not open the Seattle quake stage')
        stage=context.get_stage()
        have_token=authorize(stage)
        if have_token:
            for _ in range(8):
                await APP.next_update_async()
            iface.reload_tileset(TILE)
        elif render:
            report('requires_ion_token')
            return
        window=get_active_viewport_window() or ViewportWindow('Seattle Earthquake',width=1920,height=1080)
        view=window.viewport_api
        view.resolution=(1920,1080)
        view.camera_path=CAMERA
        SETTINGS.set('/persistent/app/viewport/camMoveVelocity',.55)
        SETTINGS.set('/rtx/fog/enabled',True)
        SETTINGS.set('/rtx/fog/fogStartHeight',17.)
        SETTINGS.set('/rtx/fog/fogHeightFalloff',.025)
        SETTINGS.set('/rtx/fog/fogStartDist',10.)
        SETTINGS.set('/rtx/fog/fogEndDist',1150.)

        fps=stage.GetTimeCodesPerSecond()
        end=int(stage.GetEndTimeCode())
        metadata=stage.GetRootLayer().customLayerData
        start=int(metadata.get('shotStartFrame',0))
        first_frame=start
        primary=metadata.get('preferredCamera',CAMERA)
        cut=end+1 if ROOFTOP else int(metadata.get('cameraCutFrame',end+1))
        overview=metadata.get('overviewCamera',primary)
        data=stage.GetPrimAtPath('/SeattleQuake/USGS_Motion')
        storm=data.GetAttribute('look:stormProgress')
        quake=data.GetAttribute('quake:shakingStrength')
        credits={}
        if RESUME and (RUNTIME/'credits.json').is_file():
            for credit in json.loads((RUNTIME/'credits.json').read_text(encoding='utf-8')):
                credits[credit['html']]=credit['onscreen']

        def select_rooftop(name):
            nonlocal primary
            primary='/SeattleQuake/Cameras/Rooftop/'+name
            if not stage.GetPrimAtPath(primary):
                raise ValueError('Unknown camera angle')
            root=stage.GetPrimAtPath('/SeattleQuake/RooftopForeground')
            with Usd.EditContext(stage,stage.GetSessionLayer()):
                for member in root.GetChildren():
                    mode='inherited' if member.GetName()==name else 'invisible'
                    UsdGeom.Imageable(member).CreateVisibilityAttr().Set(mode)

        def collect():
            for html, on_screen in iface.get_credits():
                credits[html]=bool(on_screen) or credits.get(html,False)

        def pose(frame, set_time=True):
            sight(float(storm.Get(frame)),float(quake.Get(frame)))
            if set_time:
                camera=overview if frame>=cut else primary
                if str(view.camera_path)!=camera:
                    view.camera_path=camera
                timeline.set_current_time(frame/fps)

        async def capture(frame,path,settle):
            pose(frame)
            await view.wait_for_rendered_frames(settle)
            result=capture_viewport_to_file(view,file_path=str(path))
            await result.wait_for_result()
            collect()

        if RESUME:
            while first_frame<=end:
                existing = RUNTIME/'frames'/f'frame_{first_frame:04d}.png'
                if not existing.is_file() or existing.stat().st_size<1000:
                    break
                first_frame+=1
            if first_frame>=cut:
                with Usd.EditContext(stage,stage.GetSessionLayer()):
                    stage.GetPrimAtPath(TILE).GetAttribute('cesium:maximumScreenSpaceError').Set(15.)
        pose(min(first_frame,end))
        if render:
            await view.wait_for_rendered_frames(8)
            request=RUNTIME/'render_requested'
            if DISTRICT and not RESUME and not request.is_file():
                view.resolution=(1280,720)
                for frame in (152,183,245,281,328,375):
                    pose(frame)
                    await view.wait_for_rendered_frames(4)
                    if frame in (152,245):
                        await wait_tiles(iface,60,'loading_district_preview',minimum=130000,pending_limit=24)
                    await capture(frame,RUNTIME/f'preview_{frame:04d}.png',5)
                report('preview_ready',**stats(iface))
                while not request.is_file():
                    await APP.next_update_async()
                view.resolution=(1920,1080)
            elif ROOFTOP and not request.is_file():
                view.resolution=(1280,720)
                for name in ('BroadStreet','WestApproach','Southeast'):
                    select_rooftop(name)
                    pose(177)
                    await view.wait_for_rendered_frames(4)
                    await wait_tiles(iface,29,'preview_'+name)
                    await capture(177,RUNTIME/f'preview_{name}.png',3)
                report('preview_ready',**stats(iface))
                while not request.is_file():
                    await APP.next_update_async()
            elif not RESUME and not request.is_file():
                await wait_tiles(iface,60,'loading_street_tiles')
                previews=[(0,'walk'),(165,'fracture'),(250,'look_down'),(350,'storm')]
                if SPECTACLE:
                    previews=[(15,'walk'),(180,'ground'),(224,'ground_late'),
                              (239,'wide'),(282,'wide_falls'),(353,'wide_after')]
                for frame, name in previews:
                    if SPECTACLE and frame in (15,239):
                        pose(frame)
                        await view.wait_for_rendered_frames(4)
                        await wait_tiles(iface,24,'loading_preview_'+name)
                    await capture(frame,RUNTIME/f'preview_{name}.png',7)
                report('preview_ready',**stats(iface))
                while not request.is_file():
                    await APP.next_update_async()
            frames=RUNTIME/'frames'
            frames.mkdir(exist_ok=True)
            if ROOFTOP:
                selection=RUNTIME/'selected_angle.txt'
                if selection.is_file():
                    select_rooftop(selection.read_text(encoding='utf-8').strip())
                view.resolution=(1280,720)
                pose(start)
                try:
                    await wait_tiles(iface,100,'warming_roof_tiles',minimum=680000,pending_limit=65,allow_pending=False)
                except RuntimeError:
                    iface.reload_tileset(TILE)
                    await wait_tiles(iface,100,'retrying_roof_tiles',minimum=680000,pending_limit=65,allow_pending=False)
                # Match the established geometric LOD when switching to the larger output buffer.
                with Usd.EditContext(stage,stage.GetSessionLayer()):
                    stage.GetPrimAtPath(TILE).GetAttribute('cesium:maximumScreenSpaceError').Set(15.)
                view.resolution=(1920,1080)
            pose(min(first_frame,end))
            if ROOFTOP:
                await wait_tiles(iface,65,'settling_full_resolution',minimum=670000,pending_limit=95,allow_pending=False)
            elif DISTRICT and first_frame>=cut:
                await wait_tiles(iface,100,'resuming_district_roof',minimum=670000,pending_limit=95)
            else:
                await wait_tiles(iface,48,'warming_walk')
            min_triangles=0
            for frame in range(first_frame,end+1):
                roof_detail=ROOFTOP or (DISTRICT and frame>=cut)
                if frame==cut:
                    pose(frame)
                    await view.wait_for_rendered_frames(4)
                    if DISTRICT:
                        with Usd.EditContext(stage,stage.GetSessionLayer()):
                            stage.GetPrimAtPath(TILE).GetAttribute('cesium:maximumScreenSpaceError').Set(15.)
                        await wait_tiles(iface,65,'warming_district_roof',minimum=670000,pending_limit=95)
                    else:
                        await wait_tiles(iface,35,'warming_overview')
                if roof_detail and stats(iface)['triangles']<590000:
                    await wait_tiles(iface,50,'recovering_roof_detail',minimum=640000,pending_limit=120,allow_pending=False)
                await capture(frame,frames/f'frame_{frame:04d}.png',1)
                triangles=stats(iface)['triangles']
                if triangles < (590000 if roof_detail else 6000):
                    if roof_detail:
                        await wait_tiles(iface,50,'recovering_roof_detail',minimum=640000,pending_limit=120,allow_pending=False)
                    else:
                        await wait_tiles(iface,45,'recovering_tiles')
                    await capture(frame,frames/f'frame_{frame:04d}.png',3)
                    triangles=stats(iface)['triangles']
                min_triangles=min(min_triangles,triangles) if min_triangles else triangles
                if frame%8==0 or frame==end:
                    report('rendering',completed=frame-start+1,total=end-start+1,**stats(iface))
            (RUNTIME/'credits.json').write_text(json.dumps([{'html':h,'onscreen':v} for h,v in credits.items()]),encoding='utf-8')
            report('frames_ready',completed=end-start+1,min_cesium_triangles=min_triangles,**stats(iface))
            APP.post_quit(0)
            return

        report('open' if have_token else 'requires_ion_token')
        last=start
        while context.get_stage()==stage:
            await APP.next_update_async()
            frame=min(end,max(0,round(timeline.get_current_time()*fps)))
            if frame!=last:
                if (SPECTACLE or DISTRICT) and (last<cut)!=(frame<cut):
                    previous=CAMERA if last<cut else overview
                    if str(view.camera_path)==previous:
                        view.camera_path=CAMERA if frame<cut else overview
                pose(frame,False)
                last=frame
    except Exception as exc:
        frames=[(f.name,f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        report('error',kind=type(exc).__name__,trace=frames)
        if render:
            APP.post_quit(1)
    finally:
        if render:
            power(0x80000000)


TASK=asyncio.ensure_future(main())
