"""Read-only USD closure, timing and skeleton audit. Requires Python with pxr."""
from pathlib import Path
import argparse
import json
import ntpath
import re


def validate(project):
    from pxr import Sdf, Usd, UsdGeom, UsdPhysics, UsdSkel, UsdUtils

    project = Path(project).resolve()
    source = project / 'assets' / 'seattle'
    entry = project / 'Seattle_Cinematic.usda'
    personal = project / 'layers' / 'firstworld_jiayue.usda'
    if not entry.is_file() or not personal.is_file():
        raise RuntimeError('The contribution entry or personal authoring layer is missing.')
    checked_layers, checked_assets, software_shaders = set(), set(), set()
    original_dirty = {}

    def relative(path):
        path = Path(path).resolve()
        try:
            return path.relative_to(project).as_posix()
        except ValueError:
            raise RuntimeError('A dependency resolves outside the repository.') from None

    def check_authored_path(raw, layer):
        if not raw:
            return
        raw = str(raw)
        if raw.endswith('.mdl') and '/' not in raw and '\\' not in raw:
            software_shaders.add(raw)
            return
        location = relative(layer.realPath or layer.identifier)
        if ntpath.isabs(raw) or re.match(r'^[A-Za-z][A-Za-z0-9+.-]*://', raw):
            raise RuntimeError('An absolute or remote asset reference is authored in ' + location)
        resolved = Path(layer.realPath).parent / raw
        relative(resolved)
        if not resolved.is_file():
            raise RuntimeError('A local USD dependency is missing from ' + location)

    def inspect_layer(layer):
        name = relative(layer.realPath or layer.identifier)
        if name in checked_layers:
            return
        checked_layers.add(name)
        original_dirty[layer.identifier] = bool(layer.dirty)
        for path in layer.subLayerPaths:
            check_authored_path(path, layer)

        def inspect_spec(path):
            spec = layer.GetObjectAtPath(path)
            if isinstance(spec, Sdf.PrimSpec):
                for item in spec.referenceList.GetAddedOrExplicitItems():
                    check_authored_path(item.assetPath, layer)
                for item in spec.payloadList.GetAddedOrExplicitItems():
                    check_authored_path(item.assetPath, layer)
            if isinstance(spec, Sdf.AttributeSpec) and spec.typeName in (Sdf.ValueTypeNames.Asset, Sdf.ValueTypeNames.AssetArray):
                values = [spec.default]
                values.extend(layer.QueryTimeSample(spec.path, time) for time in layer.ListTimeSamplesForPath(spec.path))
                for value in values:
                    items = value if spec.typeName == Sdf.ValueTypeNames.AssetArray and value is not None else [value]
                    for item in items:
                        if isinstance(item, Sdf.AssetPath):
                            check_authored_path(item.path, layer)

        layer.Traverse('/', inspect_spec)

    scenes = [entry, source / 'Seattle_Cataclysm_LivePhysics.usdc']
    for scene in scenes:
        layers, assets, unresolved = UsdUtils.ComputeAllDependencies(Sdf.AssetPath(str(scene)))
        for layer in layers:
            inspect_layer(layer)
        for asset in assets:
            path = str(getattr(asset, 'resolvedPath', '') or getattr(asset, 'path', '') or asset)
            if path.endswith('.mdl') and '/' not in path and '\\' not in path:
                software_shaders.add(path)
                continue
            resolved = Path(path)
            if not resolved.is_absolute():
                resolved = project / resolved
            name = relative(resolved)
            if not resolved.is_file():
                raise RuntimeError('A dependency is missing from the repository.')
            checked_assets.add(name)
        for item in unresolved:
            name = str(getattr(item, 'path', '') or item)
            if name.endswith('.mdl') and '/' not in name and '\\' not in name:
                software_shaders.add(name)
            else:
                raise RuntimeError('An unresolved dependency remains; check Git LFS files and relative references.')

    stage = Usd.Stage.Open(str(entry))
    if not stage or not stage.GetDefaultPrim():
        raise RuntimeError('The contribution scene cannot be composed.')
    if stage.GetTimeCodesPerSecond() != 24 or stage.GetFramesPerSecond() != 24:
        raise RuntimeError('The scene frame rate changed.')
    if stage.GetStartTimeCode() != 0 or stage.GetEndTimeCode() != 384:
        raise RuntimeError('The 16-second master timeline changed.')
    if UsdGeom.GetStageUpAxis(stage) != 'Z' or UsdGeom.GetStageMetersPerUnit(stage) != 1:
        raise RuntimeError('The scene axis or meter scale changed.')
    camera_path = '/SeattleRuins/ThirdPerson/Cameras/MixedCut'
    camera = stage.GetPrimAtPath(camera_path)
    if not camera or not camera.IsA(UsdGeom.Camera) or not UsdGeom.Xformable(camera).GetResetXformStack():
        raise RuntimeError('The independent MixedCut camera is missing.')
    camera_samples = len(camera.GetAttribute('xformOp:transform').GetTimeSamples())
    if camera_samples < 390:
        raise RuntimeError('The camera animation or cut guard samples are incomplete.')
    runner_path = '/SeattleRuins/EscapeRunner'
    runner = stage.GetPrimAtPath(runner_path)
    expected_visibility = ((0, 'invisible'), (48, 'inherited'), (192, 'invisible'), (240, 'inherited'), (336, 'invisible'))
    if not runner or any(UsdGeom.Imageable(runner).GetVisibilityAttr().Get(frame) != token for frame, token in expected_visibility):
        raise RuntimeError('Runner visibility no longer matches the camera edit.')
    animation = UsdSkel.Animation(stage.GetPrimAtPath(runner_path + '/RunAnimation'))
    skeleton = UsdSkel.Skeleton(stage.GetPrimAtPath(runner_path + '/Normalize/Human/Worker'))
    if not animation or not skeleton or len(skeleton.GetJointsAttr().Get()) != 101:
        raise RuntimeError('The complete human skeleton is missing.')
    for attr in (animation.GetTranslationsAttr(), animation.GetRotationsAttr(), animation.GetScalesAttr()):
        if len(attr.GetTimeSamples()) != 289:
            raise RuntimeError('The 12-second skeletal animation is incomplete.')
    tower_count = 0
    for prim in stage.Traverse():
        if str(prim.GetPath()).startswith('/SeattleRuins/Cataclysm/Physics/Dynamic/Tower_') and UsdPhysics.RigidBodyAPI(prim):
            if UsdPhysics.RigidBodyAPI(prim).GetRigidBodyEnabledAttr().Get() is not False:
                raise RuntimeError('A baked falling tower was re-enabled for simulation.')
            if len(prim.GetAttribute('xformOp:translate').GetTimeSamples()) != 289:
                raise RuntimeError('A baked falling tower trajectory is incomplete.')
            tower_count += 1
    if tower_count != 8 or len(checked_layers) < 8:
        raise RuntimeError('The source layer stack or eight falling towers are incomplete.')
    for identifier, dirty in original_dirty.items():
        if bool(Sdf.Layer.Find(identifier).dirty) != dirty:
            raise RuntimeError('The read-only audit unexpectedly changed a layer.')
    return {'valid': True, 'entry': entry.name, 'authoring_layer': personal.relative_to(project).as_posix(),
            'checked_layer_count': len(checked_layers), 'checked_layers': sorted(checked_layers),
            'checked_asset_count': len(checked_assets), 'checked_assets': sorted(checked_assets),
            'software_shaders': sorted(software_shaders), 'all_authored_dependencies_relative': True,
            'fps': 24, 'timeline': [0, 384], 'camera': camera_path, 'camera_samples': camera_samples,
            'skeleton_joints': 101, 'skeletal_samples': 289, 'baked_towers': tower_count,
            'read_only': True}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args(argv)
    try:
        result = validate(args.project)
    except ImportError:
        parser.exit(2, 'Run this script with a USD/Composer Python installation that provides pxr.\n')
    except Exception as error:
        parser.exit(1, json.dumps({'valid': False, 'error_type': type(error).__name__, 'error': str(error)}) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
