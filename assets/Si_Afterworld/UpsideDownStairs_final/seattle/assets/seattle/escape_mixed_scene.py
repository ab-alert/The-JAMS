"""Build an editable USD camera-cut master matching the 16-second video edit.

The source third-person layer is delayed 48 frames. Its nested -48-frame
first-person offset therefore cancels out, preserving the original world clock.
Only the new master layer and its JSON report are written. Importing this
module performs no work; call build_mixed_scene() in Composer or a USD Python.
"""
from pathlib import Path
import hashlib
import json
import os
import tempfile

OUT = Path(__file__).resolve().parent
SOURCE = OUT / 'Seattle_ThirdPerson_Collapse.usda'
TARGET = OUT / 'Seattle_Escape_Mixed.usda'
SOURCE_REPORT = OUT / 'Seattle_ThirdPerson_Sequence_Report.json'
REPORT = OUT / 'Seattle_Escape_Mixed_Sequence_Report.json'
FIRST_CAMERA = '/SeattleRuins/Escape/Cameras/FirstPersonRun'
THIRD_CAMERA = '/SeattleRuins/ThirdPerson/Cameras/ChaseCollapse'
MIXED_CAMERA = '/SeattleRuins/ThirdPerson/Cameras/MixedCut'
FPS = 24
LAST_FRAME = 384

# Same half-open intervals as escape_thirdperson_edit.CUTS. Frame 384 is the
# final timeline pose and uses the last first-person segment.
CUTS = (
    (0, 48, 'first_person', FIRST_CAMERA),
    (48, 192, 'third_person', THIRD_CAMERA),
    (192, 240, 'first_person', FIRST_CAMERA),
    (240, 336, 'third_person', THIRD_CAMERA),
    (336, 384, 'first_person', FIRST_CAMERA),
)


def _sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def build_mixed_scene():
    """Return a plain report dict after saving the independent mixed USD master."""
    from pxr import Gf, Sdf, Usd, UsdGeom

    if not SOURCE.is_file():
        raise FileNotFoundError('Render/build the third-person source scene first: ' + str(SOURCE))
    if not SOURCE_REPORT.is_file():
        raise FileNotFoundError('The runner sequence report is required: ' + str(SOURCE_REPORT))
    source_info = json.loads(SOURCE_REPORT.read_text(encoding='utf-8'))
    runner_path = source_info.get('runner', {}).get('root_path')
    if not isinstance(runner_path, str) or not runner_path.startswith('/'):
        raise ValueError('The third-person report has no valid runner.root_path')
    protected = [SOURCE, OUT / 'Seattle_FirstPerson_Earthquake.usda']
    original_hashes = {str(path): _sha256(path) for path in protected if path.is_file()}

    # An anonymous layer keeps source scenes immutable and avoids overwriting an
    # existing master until all camera samples and visibility cuts are valid.
    root = Sdf.Layer.CreateAnonymous('Seattle_Escape_Mixed.usda')
    root.subLayerPaths = [str(SOURCE.resolve()).replace('\\', '/')]
    root.subLayerOffsets[0] = Sdf.LayerOffset(48, 1)
    stage = Usd.Stage.Open(root)
    if not stage:
        raise RuntimeError('Could not compose the third-person source')
    stage.SetEditTarget(root)
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1)
    stage.SetStartTimeCode(0)
    stage.SetEndTimeCode(LAST_FRAME)
    stage.SetTimeCodesPerSecond(FPS)
    stage.SetFramesPerSecond(FPS)
    stage.SetDefaultPrim(stage.GetPrimAtPath('/SeattleRuins'))

    source_cameras = {}
    for path in (FIRST_CAMERA, THIRD_CAMERA):
        prim = stage.GetPrimAtPath(path)
        if not prim or not prim.IsA(UsdGeom.Camera):
            raise RuntimeError('Required composed source camera is missing: ' + path)
        source_cameras[path] = UsdGeom.Camera(prim)
    runner = stage.GetPrimAtPath(runner_path)
    if not runner:
        raise RuntimeError('Runner root from the sequence report is missing: ' + runner_path)

    camera = UsdGeom.Camera.Define(stage, MIXED_CAMERA)
    transform = UsdGeom.Xformable(camera.GetPrim())
    transform.ClearXformOpOrder()
    transform.SetResetXformStack(True)
    matrix_op = transform.AddTransformOp(UsdGeom.XformOp.PrecisionDouble)
    intrinsic_names = (
        'projection', 'horizontalAperture', 'verticalAperture',
        'horizontalApertureOffset', 'verticalApertureOffset', 'focalLength',
        'clippingRange', 'focusDistance', 'fStop',
    )

    def sample(source_path, frame):
        time = Usd.TimeCode(frame)
        source = source_cameras[source_path]
        # Both source cameras are already evaluated in the composed master
        # clock. Do not subtract 48 from the third-person camera here.
        world = UsdGeom.XformCache(time).GetLocalToWorldTransform(source.GetPrim())
        matrix_op.Set(Gf.Matrix4d(world), time)
        for name in intrinsic_names:
            value = source.GetPrim().GetAttribute(name).Get(time)
            if value is not None:
                camera.GetPrim().GetAttribute(name).Set(value, time)

    def active_camera(frame):
        return next((path for start, end, _, path in CUTS if start <= frame < end), FIRST_CAMERA)

    for frame in range(LAST_FRAME + 1):
        sample(active_camera(frame), frame)

    # Source cameras can contain their own hard cuts, such as Third's local
    # 119.999 -> 120 cut. GetTimeSamples() already includes layer offsets here,
    # so that guard arrives as master 167.999 and must not receive another +48.
    # Keep every active fractional xform/intrinsic sample, copying all camera
    # channels at that instant to preserve its complete pre-cut pose and lens.
    source_fractional_samples = {}
    for source_path, source in source_cameras.items():
        fractional = set()
        for attr in source.GetPrim().GetAttributes():
            name = attr.GetName()
            if not (name.startswith('xformOp:') or name in intrinsic_names):
                continue
            for frame in attr.GetTimeSamples():
                if (0 <= frame <= LAST_FRAME and abs(frame - round(frame)) > 1e-7
                        and active_camera(frame) == source_path):
                    fractional.add(float(frame))
        source_fractional_samples[source_path] = sorted(fractional)
        for frame in sorted(fractional):
            sample(source_path, frame)

    # USD matrix interpolation otherwise blends across a cut for a whole frame.
    # A previous-view sample just before the cut holds the intended perspective.
    cut_guards = []
    for index in range(1, len(CUTS)):
        cut_frame = CUTS[index][0]
        guard = cut_frame - .001
        sample(CUTS[index - 1][3], guard)
        cut_guards.append(guard)

    visibility = UsdGeom.Imageable(runner).CreateVisibilityAttr()
    visibility.Set(UsdGeom.Tokens.invisible)
    for start, _, view, _ in CUTS:
        visibility.Set(UsdGeom.Tokens.inherited if view == 'third_person' else UsdGeom.Tokens.invisible, start)
    camera.GetPrim().SetDocumentation(
        'Camera-cut master matching Seattle_Escape_Mixed_16s.mp4: '
        'first 0-2s, third 2-8s, first 8-10s, third 10-14s, first 14-16s. '
        'The third-person source layer is delayed 48 frames; the physical world clock is continuous.'
    )

    cut_report = [
        {'start_frame': start, 'end_frame_exclusive': end, 'view': view,
         'camera': path, 'start_seconds': start / FPS, 'end_seconds': end / FPS}
        for start, end, view, path in CUTS
    ]
    summary = {
        'file': str(TARGET.resolve()), 'preferred_camera': MIXED_CAMERA,
        'fps': FPS, 'duration_seconds': 16, 'start_frame': 0, 'end_frame': LAST_FRAME,
        'source_layer': SOURCE.name, 'source_layer_offset_frames': 48,
        'nested_first_person_offset_frames': -48,
        'world_time_matches_first_person': True,
        'third_person_camera_evaluated_in_master_clock': True,
        'runner_root': runner_path,
        'runner_visibility_cuts': [
            {'frame': start, 'visibility': 'inherited' if view == 'third_person' else 'invisible'}
            for start, _, view, _ in CUTS
        ],
        'camera_sample_count': len(matrix_op.GetTimeSamples()),
        'cut_guard_frames': cut_guards, 'cuts': cut_report,
        'source_fractional_camera_samples': source_fractional_samples,
        'source_fractional_samples_already_in_master_clock': True,
        'source_scenes_modified': False,
        'source_sha256': original_hashes,
    }
    expected_samples = set(float(frame) for frame in range(LAST_FRAME + 1))
    expected_samples.update(cut_guards)
    for samples in source_fractional_samples.values():
        expected_samples.update(samples)
    assert summary['camera_sample_count'] == len(expected_samples)
    root.customLayerData = {
        'mixedVersion': 1, 'preferredCamera': MIXED_CAMERA,
        'sequenceReport': REPORT.name, 'physicalTimeContinuous': True,
    }

    # Final files live beside their relative dependency. No source layer is
    # saved or exported. A short-lived file is atomically replaced on success.
    descriptor, temporary_name = tempfile.mkstemp(prefix='Seattle_Escape_Mixed_', suffix='.tmp.usda', dir=str(OUT))
    os.close(descriptor)
    temporary = Path(temporary_name)
    try:
        if not root.Export(str(temporary)):
            raise RuntimeError('Could not export the mixed USD master')
        # Re-anchor the dependency only after export gives it a filesystem
        # identifier. Relative paths cannot resolve from an anonymous layer.
        exported = Sdf.Layer.FindOrOpen(str(temporary))
        if not exported:
            raise RuntimeError('Could not re-open the new master layer')
        exported.subLayerPaths = [SOURCE.name]
        exported.subLayerOffsets[0] = Sdf.LayerOffset(48, 1)
        exported.Save()
        for name, checksum in original_hashes.items():
            if _sha256(Path(name)) != checksum:
                raise RuntimeError('A protected source scene changed during master construction: ' + name)
        temporary.replace(TARGET)
    finally:
        if temporary.exists():
            temporary.unlink()
    REPORT.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    cached = Sdf.Layer.Find(str(TARGET))
    if cached:
        cached.Reload()
    return summary


if __name__ == '__main__':
    print(json.dumps(build_mixed_scene(), ensure_ascii=False, indent=2))
