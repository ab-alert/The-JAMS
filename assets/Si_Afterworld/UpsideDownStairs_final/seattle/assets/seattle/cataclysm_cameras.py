"""Three world-space Z-up cameras for the Seattle chasm catastrophe.

Only these three cameras are authored. No simulation, timeline, renderer,
lighting, existing camera, or geometry is changed.
"""
from pxr import Gf, Sdf, UsdGeom


PRESETS = (
    ('CataclysmHero', (-720.0, 1150.0, 550.0), (165.0, 0.0, -65.0), 24.0,
     'High view from northwest along the chasm: Space Needle on the west, both broken city banks and the deep collapse corridor.'),
    ('ChasmLow', (-100.0, 680.0, 165.0), (145.0, -115.0, -90.0), 18.0,
     'Lower northern west-bank view looking south along the abyss, retaining the complete Space Needle and the falling east-bank towers.'),
    ('CollapseDetail', (-240.0, 190.0, 260.0), (175.0, -70.0, -75.0), 18.0,
     'Closer west-bank view of nearby tilted structures and the descending chasm wall; the Space Needle remains visible high on the west.'),
)


def build_cameras(stage):
    """Create static cinematic presets; coordinates are absolute stage meters."""
    root = '/SeattleRuins/Cameras'
    UsdGeom.Xform.Define(stage, root)
    report = {}
    for name, eye, target, focal_length, description in PRESETS:
        path = root+'/'+name
        if stage.GetPrimAtPath(path):
            stage.RemovePrim(path)
        camera = UsdGeom.Camera.Define(stage, path)
        camera.CreateProjectionAttr(UsdGeom.Tokens.perspective)
        camera.CreateHorizontalApertureAttr(36.0)
        camera.CreateVerticalApertureAttr(20.25)
        camera.CreateFocalLengthAttr(focal_length)
        camera.CreateClippingRangeAttr(Gf.Vec2f(.2, 8000.0))
        camera.CreateFocusDistanceAttr((Gf.Vec3d(*target)-Gf.Vec3d(*eye)).GetLength())
        camera.CreateFStopAttr(0.0)
        xform = UsdGeom.Xformable(camera.GetPrim())
        xform.ClearXformOpOrder()
        xform.SetResetXformStack(True)
        world = Gf.Matrix4d().SetLookAt(
            Gf.Vec3d(*eye), Gf.Vec3d(*target), Gf.Vec3d(0, 0, 1)).GetInverse()
        xform.AddTransformOp(precision=UsdGeom.XformOp.PrecisionDouble).Set(world)
        camera.GetPrim().SetDocumentation(description+' Intended atmosphere: cool blue-gray disaster daylight and pale mineral dust; lighting is controlled by the scene builder.')
        camera.GetPrim().CreateAttribute('cataclysm:target', Sdf.ValueTypeNames.Double3, custom=True).Set(Gf.Vec3d(*target))
        report[name] = {'path': path, 'eye': list(eye), 'target': list(target),
                        'focal_length_mm': focal_length,
                        'description': description}
    return {'root_path': root, 'preferred_camera': root+'/CataclysmHero',
            'cameras': report, 'projection': 'perspective',
            'aperture_mm': [36.0, 20.25], 'image_aspect': 16.0/9.0,
            'near_far_m': [.2, 8000.0]}
