"""Solid fractured road dressing, with a dense walkable showcase avenue."""
import math
import random

from pxr import Gf, Sdf, Usd, UsdGeom, UsdShade
from ruins_geometry import _Author, _make_materials
from wasteland_props import _chunk, _slab
from expansion_layout import AVENUE_X, AVENUE_Y, HERO_BOUNDS, LANDMARK_CLEAR_RADIUS


def _gap(v):
    return .65*math.sin(v/19)+.27*math.sin(v/7.5)


def _protected(x, y, radius=0):
    a, b, c, d = HERO_BOUNDS
    if a-radius < x < c+radius and b-radius < y < d+radius:
        return True
    if math.hypot(x, y) < LANDMARK_CLEAR_RADIUS+radius:
        return True
    if math.hypot(x+305, y-552) < 4+radius:
        return True
    if min(abs(x-a-_gap(y)) for a in AVENUE_X) < 1.7+radius:
        return True
    if min(abs(y-a-_gap(x)) for a in AVENUE_Y) < 1.7+radius:
        return True
    return False


def _showcase_height(x, y):
    if not 430 <= y <= 548:
        return .025
    u = abs(x+305-_gap(y))
    if u <= 2.2 or u >= 12.2:
        return .025
    cross = math.sin(math.pi*(u-2.2)/10)**1.2
    end = min(1, max(0, (y-430)/8), max(0, (548-y)/5))
    return .025+cross*end*(.22+.85*(.5+.5*math.sin(y/8.8))**2
                          +.25*(.5+.5*math.sin(y/3.8))**2)


def _vehicle(stage, author, path, source, position, yaw):
    if not source or not stage.GetPrimAtPath(source):
        return False
    clone = stage.DefinePrim(path, 'Xform')
    clone.GetReferences().AddInternalReference(Sdf.Path(source))
    xf = UsdGeom.Xformable(clone)
    xf.ClearXformOpOrder()
    xf.AddTranslateOp().Set(Gf.Vec3d(*position))
    xf.AddRotateXYZOp().Set(Gf.Vec3f(0, 0, yaw))
    xf.AddScaleOp().Set(Gf.Vec3f(1, 1, 1))
    for prim in Usd.PrimRange(clone):
        if prim.IsA(UsdGeom.Mesh) and not UsdShade.MaterialBindingAPI(prim).ComputeBoundMaterial()[0]:
            UsdShade.MaterialBindingAPI.Apply(prim).Bind(author.materials['RustDark'])
    return True


def build_road_debris(stage, root='/SeattleRuins/Expansion/Infrastructure/RoadDereliction', ground=22):
    """Add 14,200 angular chunks, 180 reinforced slabs and local vehicle refs."""
    if stage.GetPrimAtPath(root):
        stage.RemovePrim(root)
    rng = random.Random(226431)
    author = _Author(stage, root)
    xf = author.xform(root, (0, 0, float(ground)))
    # Infrastructure is already translated; this independent datum must not add
    # a second 22m through the parent hierarchy.
    xf.SetResetXformStack(True)
    xf.GetPrim().SetDocumentation('Broken concrete shoulders, collapsed lane-edge heaps, reinforced tilted slabs and abandoned vehicles. Central serpentine footpaths, landmark plaza, hero block and camera standing space remain clear.')
    _make_materials(author)
    field = root+'/FracturedRoadShoulders'
    author.xform(field)
    mats = ('ConcreteAsh', 'ConcreteExposed', 'ConcreteDust', 'ConcreteSoot', 'Masonry')

    # Two real, irregular low rubble ribbons frame the low street camera.
    for side in (-1, 1):
        points = []
        nx, ny = 9, 41
        for iy in range(ny):
            y = 430+118*iy/(ny-1)
            for ix in range(nx):
                x = -305+_gap(y)+side*(2.2+10*ix/(nx-1))
                points.append((x, y, _showcase_height(x, y)))
        faces = []
        for iy in range(ny-1):
            for ix in range(nx-1):
                a = iy*nx+ix
                if side > 0:
                    faces.extend(((a, a+1, a+nx+1), (a, a+nx+1, a+nx)))
                else:
                    faces.extend(((a, a+nx+1, a+1), (a, a+nx, a+nx+1)))
        author.batch(field, 'CollapsedLaneEdgeHeaps', 'ConcreteSoot').add(points, faces)

    placed = foreground = 0
    while placed < 14200:
        showcase = placed >= 12000
        size = rng.uniform(.4, 2.4)
        radius = size*1.14
        sign = rng.choice((-1, 1))
        if showcase:
            y = rng.uniform(441, 548)
            x = -305+_gap(y)+sign*rng.uniform(2.2+radius, 11.7)
        elif placed % 2:
            avenue = rng.choice(AVENUE_X)
            y = rng.uniform(-820, 790)
            u = rng.uniform(3.0+radius, 10.8) if placed % 5 == 0 else rng.uniform(5, 11)
            x = avenue+_gap(y)+sign*u
        else:
            avenue = rng.choice(AVENUE_Y)
            x = rng.uniform(-780, 780)
            u = rng.uniform(3.0+radius, 10.8) if placed % 5 == 0 else rng.uniform(5, 11)
            y = avenue+_gap(x)+sign*u
        if _protected(x, y, radius):
            continue
        batch = author.batch(field, 'AngularConcreteShards', rng.choices(mats, (4, 4, 2, 3, 1))[0])
        start = len(batch.points)
        _chunk(batch, (x, y, 0), (size, size*rng.uniform(.55, 1.0), size*rng.uniform(.24, .65)),
               (rng.uniform(-32, 32), rng.uniform(-32, 32), rng.uniform(-180, 180)), rng)
        base = _showcase_height(x, y) if showcase else .025
        lift = base-min(p[2] for p in batch.points[start:])-.04
        batch.points[start:] = [(p[0], p[1], p[2]+lift) for p in batch.points[start:]]
        placed += 1
        foreground += int(showcase)

    slabs = root+'/ReinforcedBrokenRoadSlabs'
    author.xform(slabs)
    count = 0
    while count < 180:
        near = count < 40
        sx, sy = rng.uniform(2, 6), rng.uniform(1.8, 4.2)
        radius = math.hypot(sx, sy)*.8+1.0
        if near:
            y = rng.uniform(445, 542)
            x = -305+_gap(y)+rng.choice((-1, 1))*rng.uniform(6.5, 12.5)
        elif count % 2:
            y = rng.uniform(-815, 780)
            x = rng.choice(AVENUE_X)+_gap(y)+rng.choice((-1, 1))*rng.uniform(7, 12.5)
        else:
            x = rng.uniform(-775, 775)
            y = rng.choice(AVENUE_Y)+_gap(x)+rng.choice((-1, 1))*rng.uniform(7, 12.5)
        if _protected(x, y, radius):
            continue
        z = (_showcase_height(x, y) if near else .025)+.08
        _slab(author, slabs, (x, y, z), (sx, sy, rng.uniform(.20, .48)),
              (rng.choice((-1, 1))*rng.uniform(2, 15), rng.uniform(-8, 8), rng.uniform(-180, 180)), rng)
        count += 1
    author.flush()

    vehicles = root+'/AbandonedVehicles'
    author.xform(vehicles)
    bus = '/SeattleRuins/StreetDressing/AbandonedBus'
    refs = int(_vehicle(stage, author, vehicles+'/ShoulderBus', bus, (-313, 510, .05), -155))
    cars = [str(p.GetPath()) for p in stage.Traverse()
            if p.GetParent().GetName() == 'WreckedCars' and p.IsA(UsdGeom.Xform)]
    sites = [(-299, 525), (-313, 488), (-298, 475), (-512, 625),
             (312, 642), (704, 205), (-118, -600), (126, -383)]
    for i, (x, y) in enumerate(sites):
        if cars:
            refs += int(_vehicle(stage, author, vehicles+'/Wreck_%02d' % (i+1),
                                 cars[i % len(cars)], (x, y, .05), rng.uniform(-170, 170)))
    if author.face_count >= 170000:
        raise ValueError('Road dereliction exceeded 170000-face budget')
    return {'root': root, 'ground': float(ground), 'chunk_count': placed,
            'foreground_chunk_count': foreground, 'slab_count': count,
            'vehicle_references': refs, 'mesh_count': author.mesh_count,
            'face_count': author.face_count, 'point_count': author.point_count,
            'pedestrian_gap_halfwidth': 1.7, 'camera_clear_radius': 4.0}
