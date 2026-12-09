"""Continuous low rubble beds and angular debris for the expanded ruined city.

All positions are meter-scale, Z-up; the only authored subtree is ``root``.
Building footprints remain clear and the block edges settle into the ground.
"""
import math
import random

from ruins_geometry import _Author, _make_materials, _rotate
from wasteland_props import _chunk


def _smooth(value):
    t = max(0.0, min(1.0, value))
    return t*t*(3.0-2.0*t)


def _distance_rect(x, y, rect):
    a, b, c, d = rect
    return math.hypot(max(a-x, 0.0, x-c), max(b-y, 0.0, y-d))


def _clear(x, y, footprints, padding):
    return all(_distance_rect(x, y, rect) > padding for rect in footprints)


def _wall(batch, center, length, thick, heights, angle):
    """A closed, thick remnant with a deliberately irregular broken top."""
    x, y, z = center
    n = len(heights)
    points = []
    for side in (-1, 1):
        for upper in (False, True):
            for i, h in enumerate(heights):
                q = _rotate((-length*.5+length*i/(n-1), side*thick*.5,
                             h if upper else -.10), (0, 0, angle))
                points.append((q[0]+x, q[1]+y, q[2]+z))
    faces = []
    for i in range(n-1):
        faces.extend(((i, i+1, n+i+1, n+i),
                      (2*n+i+1, 2*n+i, 3*n+i, 3*n+i+1),
                      (n+i, n+i+1, 3*n+i+1, 3*n+i),
                      (i+1, i, 2*n+i, 2*n+i+1)))
    faces.extend(((0, n, 3*n, 2*n), (n-1, 3*n-1, 4*n-1, 2*n-1)))
    batch.add(points, faces)


def build_ruinfields(stage, district_report,
                     root='/SeattleRuins/Expansion/RuinFields'):
    """Build deterministic non-flat rubble lots, safely below 120,000 faces."""
    grouped = {}
    for placement in district_report.get('placements', []):
        center = tuple(float(v) for v in placement['block_center'])
        grouped.setdefault(center, []).append(tuple(float(v) for v in placement['bounds_xy']))

    # Include empty blocks as rubble lots as well as blocks containing buildings.
    try:
        from expansion_layout import district_blocks
        for center in district_blocks():
            grouped.setdefault(tuple(center), [])
    except ImportError:
        pass

    if stage.GetPrimAtPath(root):
        stage.RemovePrim(root)
    author = _Author(stage, root)
    prim = author.xform(root, (0, 0, 22)).GetPrim()
    prim.SetDocumentation('Low triangulated rubble terrain, fractured solid debris and broken wall stumps filling expanded city lots; building pads and block edges stay clear. Meter-scale Z-up, ground datum 22m.')
    _make_materials(author)
    materials = ('ConcreteAsh', 'ConcreteDust', 'ConcreteSoot', 'ConcreteExposed', 'Masonry')
    shard_count = wall_count = 0
    report_blocks = []

    for index, ((cx, cy), footprints) in enumerate(sorted(grouped.items())):
        rng = random.Random(927601+index*1039)
        path = root+'/Block_%02d' % (index+1)
        author.xform(path)
        mounds = []
        for _ in range(80):
            x, y = cx+rng.uniform(-62, 62), cy+rng.uniform(-62, 62)
            if _clear(x, y, footprints, 5):
                mounds.append((x, y, rng.uniform(.5, 2.8),
                               rng.uniform(8, 20), rng.uniform(7, 19)))
            if len(mounds) == 10:
                break

        def height(x, y):
            edge = min(74-abs(x-cx), 74-abs(y-cy))
            envelope = _smooth(edge/8)
            if footprints:
                envelope *= _smooth((min(_distance_rect(x, y, r) for r in footprints)-2)/5)
            raw = .14+sum(h*math.exp(-.5*(((x-mx)/sx)**2+((y-my)/sy)**2))
                          for mx, my, h, sx, sy in mounds)
            raw += .08*math.sin(x*.47+y*.19)*math.sin(y*.39-x*.13)
            return .12+envelope*min(2.68, max(0.0, raw))

        # A continuous triangulated mesh remains underneath every fragment.
        n = 13
        points = []
        for iy in range(n):
            for ix in range(n):
                x = cx-74+148*ix/(n-1)
                y = cy-74+148*iy/(n-1)
                if ix not in (0, n-1) and iy not in (0, n-1):
                    x += rng.uniform(-2.3, 2.3)
                    y += rng.uniform(-2.3, 2.3)
                points.append((x, y, height(x, y)))
        faces = []
        for iy in range(n-1):
            for ix in range(n-1):
                a = iy*n+ix
                if (ix+iy+index) % 2:
                    faces.extend(((a, a+1, a+n), (a+1, a+n+1, a+n)))
                else:
                    faces.extend(((a, a+1, a+n+1), (a, a+n+1, a+n)))
        # Flatten entire triangles touching a padded foundation, so triangles
        # cannot bridge from a mound through a building pad between grid nodes.
        flat = set()
        for face in faces:
            tri = [points[i] for i in face]
            tx0, tx1 = min(p[0] for p in tri), max(p[0] for p in tri)
            ty0, ty1 = min(p[1] for p in tri), max(p[1] for p in tri)
            if any(tx1 >= a-2 and tx0 <= c+2 and ty1 >= b-2 and ty0 <= d+2
                   for a, b, c, d in footprints):
                flat.update(face)
        points = [(x, y, .12 if i in flat else z) for i, (x, y, z) in enumerate(points)]
        author.batch(path, 'IrregularRubbleBed', 'ConcreteSoot').add(points, faces)

        def surface_height(x, y):
            # The grid is jittered horizontally. Search its immediate neighbor
            # cells, then interpolate the real triangle under this contact.
            ix = max(0, min(n-2, int((x-cx+74)*(n-1)/148)))
            iy = max(0, min(n-2, int((y-cy+74)*(n-1)/148)))
            for gy in range(max(0, iy-1), min(n-2, iy+1)+1):
                for gx in range(max(0, ix-1), min(n-2, ix+1)+1):
                    fi = 2*(gy*(n-1)+gx)
                    for face in faces[fi:fi+2]:
                        a, b, c = (points[i] for i in face)
                        den = (b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
                        u = ((b[1]-c[1])*(x-c[0])+(c[0]-b[0])*(y-c[1]))/den
                        v = ((c[1]-a[1])*(x-c[0])+(a[0]-c[0])*(y-c[1]))/den
                        if u >= -1e-8 and v >= -1e-8 and u+v <= 1+1e-8:
                            return u*a[2]+v*b[2]+(1-u-v)*c[2]
            return .12

        target = rng.randint(135, 165)
        count = 0
        for _ in range(target*25):
            x, y = cx+rng.uniform(-65, 65), cy+rng.uniform(-65, 65)
            size = rng.uniform(.6, 3.8)
            if not _clear(x, y, footprints, 2+size*1.2):
                continue
            batch = author.batch(path, 'FracturedDebris', rng.choices(materials, (5, 3, 2, 4, 2))[0])
            offset = len(batch.points)
            _chunk(batch, (x, y, 0),
                   (size, size*rng.uniform(.55, 1.15), size*rng.uniform(.28, .72)),
                   (rng.uniform(-42, 42), rng.uniform(-38, 38), rng.uniform(-180, 180)), rng)
            # Ground a rotated shard on its real lowest contact, rather than
            # guessing a bounding-box half-height and leaving floating rocks.
            lift = max(surface_height(p[0], p[1])-p[2] for p in batch.points[offset:])-.055
            batch.points[offset:] = [(p[0], p[1], p[2]+lift) for p in batch.points[offset:]]
            count += 1
            if count >= target:
                break
        shard_count += count

        walls = 0
        for _ in range(150):
            x, y = cx+rng.uniform(-59, 59), cy+rng.uniform(-59, 59)
            length = rng.uniform(3.5, 9.0)
            if not _clear(x, y, footprints, 2+length*.58):
                continue
            angle = rng.uniform(-180, 180)
            z = surface_height(x, y)-.05
            heights = [rng.uniform(.35, 1.9) for _ in range(6)]
            _wall(author.batch(path, 'JaggedWallStumps', rng.choice(materials)),
                  (x, y, z), length, rng.uniform(.32, .70), heights, angle)
            if walls % 2 == 0:
                for k in (-1, 1):
                    q = _rotate((k*length*.22, 0, 0), (0, 0, angle))
                    a = (x+q[0], y+q[1], z+.45)
                    b = (a[0]+rng.uniform(-.4, .4), a[1]+rng.uniform(-.4, .4), z+1.7)
                    author.batch(path, 'ExposedStumpRebar', 'RustDark').beam(a, b, .045)
            walls += 1
            if walls == 5:
                break
        wall_count += walls
        report_blocks.append({'block_center': [cx, cy], 'debris_count': count,
                              'wall_count': walls, 'height_range': [.12, 2.8]})

    author.flush()
    if author.face_count >= 120000:
        raise ValueError('Ruinfields exceeded 120000-face budget')
    return {'root': root, 'ground_z': 22.0, 'block_count': len(grouped),
            'shard_count': shard_count, 'wall_count': wall_count,
            'mesh_count': author.mesh_count, 'face_count': author.face_count,
            'point_count': author.point_count, 'blocks': report_blocks}
