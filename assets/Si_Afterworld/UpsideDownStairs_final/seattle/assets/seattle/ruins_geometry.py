"""Editable, deterministic ruined city block, authored entirely as USD geometry.

Public entry point: build_ruins(stage, root=..., origin=(x, y, z)).
Local coordinates are meters, Z-up. The main street runs along Y, with the
central X[-12,12] corridor kept free of raised objects. No camera, light,
atmosphere, renderer setting, asset download, or Cesium prim is touched.
"""
import math
import random

from pxr import Gf, Sdf, UsdGeom, UsdShade

SEED = 734921
_BOX_FACES = ((3,2,1,0), (4,5,6,7), (0,1,5,4),
              (1,2,6,5), (2,3,7,6), (3,0,4,7))


def _rotate(p, angles):
    x, y, z = p
    for axis, angle in enumerate(angles):
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        if axis == 0:
            y, z = y*c-z*s, y*s+z*c
        elif axis == 1:
            x, z = x*c+z*s, -x*s+z*c
        else:
            x, y = x*c-y*s, x*s+y*c
    return (x, y, z)


class _Batch:
    def __init__(self):
        self.points, self.counts, self.indices = [], [], []

    def add(self, points, faces):
        offset = len(self.points)
        self.points.extend(tuple(p) for p in points)
        for face in faces:
            self.counts.append(len(face))
            self.indices.extend(offset+i for i in face)

    def box(self, center, size, rotation=(0,0,0)):
        hx, hy, hz = (v*.5 for v in size)
        local = ((-hx,-hy,-hz), (hx,-hy,-hz), (hx,hy,-hz), (-hx,hy,-hz),
                 (-hx,-hy,hz), (hx,-hy,hz), (hx,hy,hz), (-hx,hy,hz))
        points = []
        for p in local:
            q = _rotate(p, rotation)
            points.append(tuple(q[i]+center[i] for i in range(3)))
        self.add(points, _BOX_FACES)

    def beam(self, a, b, width, depth=None, i_section=False):
        depth = width if depth is None else depth
        axis = Gf.Vec3d(*(b[i]-a[i] for i in range(3)))
        length = axis.GetLength()
        if length < .001:
            return
        axis /= length
        helper = Gf.Vec3d(0,0,1) if abs(axis[2]) < .95 else Gf.Vec3d(1,0,0)
        u = Gf.Cross(helper, axis).GetNormalized()
        v = Gf.Cross(axis, u).GetNormalized()
        center = Gf.Vec3d(*(0.5*(a[i]+b[i]) for i in range(3)))

        def oriented(w, d, v_offset=0):
            points = []
            for sx,sy,sz in ((-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),
                             (-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)):
                p = center + u*(sx*w*.5) + v*(sy*d*.5+v_offset) + axis*(sz*length*.5)
                points.append(tuple(p))
            self.add(points, _BOX_FACES)

        if i_section:
            oriented(width*.20, depth)
            oriented(width, depth*.16, depth*.42)
            oriented(width, depth*.16, -depth*.42)
        else:
            oriented(width, depth)

    def slab_piece(self, bounds, z, thickness, rng, jagged=False):
        x0, x1, y0, y1 = bounds
        corners = [(x0,y0), (x1,y0), (x1,y1), (x0,y1)]
        if jagged:
            corners = [(x+rng.uniform(-.65,.65), y+rng.uniform(-.65,.65)) for x,y in corners]
            cut = rng.randrange(4)
            a, b = corners[cut], corners[(cut+1)%4]
            corners.insert(cut+1, (a[0]*.38+b[0]*.62+rng.uniform(-1.0,1.0),
                                   a[1]*.38+b[1]*.62+rng.uniform(-1.0,1.0)))
        n = len(corners)
        points = [(x,y,z-thickness*.5) for x,y in corners]
        points += [(x,y,z+thickness*.5+rng.uniform(-.08,.08)) for x,y in corners]
        faces = [list(reversed(range(n))), list(range(n,2*n))]
        faces += [[i,(i+1)%n,(i+1)%n+n,i+n] for i in range(n)]
        self.add(points, faces)


class _Author:
    def __init__(self, stage, root):
        self.stage, self.root = stage, root
        self.materials, self.batches = {}, {}
        self.mesh_count = self.face_count = self.point_count = 0

    def xform(self, path, translate=(0,0,0), rotate=(0,0,0)):
        xf = UsdGeom.Xform.Define(self.stage, path)
        xf.ClearXformOpOrder()
        xf.AddTranslateOp().Set(Gf.Vec3d(*translate))
        if any(rotate):
            xf.AddRotateXYZOp().Set(Gf.Vec3f(*rotate))
        return xf

    def material(self, name, color, roughness=.85, metallic=0.0):
        mat = UsdShade.Material.Define(self.stage, self.root+'/Looks/'+name)
        surface = UsdShade.Shader.Define(self.stage, str(mat.GetPath())+'/Surface')
        surface.CreateIdAttr('UsdPreviewSurface')
        surface.CreateInput('diffuseColor', Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color))
        surface.CreateInput('roughness', Sdf.ValueTypeNames.Float).Set(roughness)
        surface.CreateInput('metallic', Sdf.ValueTypeNames.Float).Set(metallic)
        mat.CreateSurfaceOutput().ConnectToSource(surface.ConnectableAPI(), 'surface')
        self.materials[name] = mat

    def batch(self, parent, part, material):
        key = (parent, part, material)
        if key not in self.batches:
            self.batches[key] = _Batch()
        return self.batches[key]

    def flush(self):
        for (parent, part, material), data in self.batches.items():
            if not data.points:
                continue
            mesh = UsdGeom.Mesh.Define(self.stage, parent+'/'+part+'_'+material)
            mesh.CreatePointsAttr([Gf.Vec3f(*p) for p in data.points])
            mesh.CreateFaceVertexCountsAttr(data.counts)
            mesh.CreateFaceVertexIndicesAttr(data.indices)
            mesh.CreateSubdivisionSchemeAttr(UsdGeom.Tokens.none)
            mesh.CreateDoubleSidedAttr(True)
            low = [min(p[i] for p in data.points) for i in range(3)]
            high = [max(p[i] for p in data.points) for i in range(3)]
            mesh.CreateExtentAttr([Gf.Vec3f(*low), Gf.Vec3f(*high)])
            UsdShade.MaterialBindingAPI.Apply(mesh.GetPrim()).Bind(self.materials[material])
            self.mesh_count += 1
            self.face_count += len(data.counts)
            self.point_count += len(data.points)


def _make_materials(author):
    for name, color in (
        ('ConcreteAsh', (.22,.235,.23)), ('ConcreteDust', (.34,.31,.255)),
        ('ConcreteSoot', (.115,.125,.12)), ('ConcreteExposed', (.285,.275,.24)),
        ('Masonry', (.235,.135,.095)), ('Asphalt', (.052,.058,.055)),
        ('AsphaltPatch', (.082,.087,.078)), ('CrackInterior', (.012,.016,.014)),
        ('FadedRoadPaint', (.29,.245,.12)), ('TyreRubber', (.018,.021,.020)),
        ('CarBlue', (.065,.115,.13)), ('CarOlive', (.12,.14,.105)),
        ('CarSand', (.24,.205,.145))):
        author.material(name, color)
    author.material('RustDark', (.18,.070,.030), .88, .35)
    author.material('RustOrange', (.31,.13,.045), .82, .32)
    author.material('BlackSteel', (.065,.074,.075), .67, .65)
    author.material('GlassShard', (.042,.085,.092), .23, .48)
    author.material('WindowBlack', (.018,.029,.030), .37, .25)


def _building(author, name, center, width, depth, height, index, rng):
    path = author.root+'/Buildings/'+name
    author.xform(path, (center[0],center[1],.12))
    floors = max(6, int(height/4.1))
    story = height/floors
    hx, hy = width*.5, depth*.5
    concrete = ('ConcreteAsh','ConcreteDust','ConcreteSoot','ConcreteExposed')
    ncols, nrows = 4, 3
    damage_corner = index % 4
    roof_drop = (2,4,3,5,2,3,4,2,2,2)[index]

    # Cell-wise floor plates retain real voids and independently jagged edges.
    for floor in range(floors+1):
        fraction = floor/max(1,floors)
        for ix in range(ncols):
            for iy in range(nrows):
                corner = ((ix/(ncols-1) if damage_corner in (0,3) else 1-ix/(ncols-1))
                          +(iy/(nrows-1) if damage_corner in (0,1) else 1-iy/(nrows-1)))*.5
                cap = floors - int(roof_drop*(1-corner)**1.25)
                if floor > cap:
                    continue
                blast = (.35 < fraction < .82 and corner < .38)
                if floor > 1 and rng.random() < (.64 if blast else .055+.08*fraction):
                    continue
                x0 = -hx + ix*width/ncols + .035
                x1 = -hx + (ix+1)*width/ncols - .035
                y0 = -hy + iy*depth/nrows + .035
                y1 = -hy + (iy+1)*depth/nrows - .035
                mat = rng.choices(concrete, (5,2,2,3))[0]
                author.batch(path,'ExposedSlabs',mat).slab_piece(
                    (x0,x1,y0,y1), floor*story+.20, .31, rng,
                    jagged=(blast or floor >= cap-1))

    # Per-story piers and spandrels make large genuine openings, not black decals.
    for side in range(4):
        span = width if side in (0,2) else depth
        panels = max(5, min(9, round(span/4.6)))
        pitch = span/panels
        blasted = side in (index%4, (index+1)%4)

        def at(u,z,outset=0):
            if side == 0: return (u,-hy-outset,z)
            if side == 1: return (hx+outset,u,z)
            if side == 2: return (-u,hy+outset,z)
            return (-hx-outset,-u,z)

        def wall_box(part, material, u, z, length, tall, thick):
            size = (length,thick,tall) if side in (0,2) else (thick,length,tall)
            author.batch(path,part,material).box(at(u,z),size)

        for column in range(panels+1):
            u = -span*.5+column*pitch
            roof_cap = floors-int(roof_drop*(.5+.5*math.sin(column*.88+index+side))**2)
            for floor in range(roof_cap):
                f = floor/max(1,floors)
                if floor > 2 and blasted and .30 < f < .82 and rng.random() < .33:
                    continue
                length = story-rng.uniform(.0,.20)
                wall_box('BrokenPiers',rng.choice(concrete),u,floor*story+length*.5,
                         .44 if floor < 3 else .34,length,.42)
            # Rebar protruding beyond several broken concrete column heads.
            if roof_cap < floors and rng.random() < .65:
                a = at(u, roof_cap*story)
                b = at(u+rng.uniform(-.55,.55), roof_cap*story+rng.uniform(1.1,2.9))
                author.batch(path,'RoofRebar','RustDark').beam(a,b,.065,.065)

        for floor in range(1,floors+1):
            z = floor*story
            for window in range(panels):
                u = -span*.5+(window+.5)*pitch
                wave = .5+.5*math.sin(window*.71+index+side*1.7)
                cap = floors-int(roof_drop*wave*wave)
                if floor > cap:
                    continue
                impact = blasted and abs(u/span+.12) < .30 and .30 < floor/floors < .83
                if rng.random() < (.61 if impact else .12):
                    continue
                mat = rng.choice(concrete)
                band_h = rng.uniform(.42,.95)
                wall_box('FacadeRemnants',mat,u,z-.16,pitch-.09,band_h,.30)
                if rng.random() < .34:
                    # Half a wall section survives with an angular snapped edge.
                    l, r = u-pitch*.46, u+pitch*.46
                    points = [at(l,z+.18,.025), at(r,z+.18,.025),
                              at(r,z+rng.uniform(.55,1.65),.025),
                              at(u+rng.uniform(-.6,.6),z+rng.uniform(.45,1.25),.025),
                              at(l,z+rng.uniform(1.5,2.4),.025)]
                    author.batch(path,'SnappedConcretePanels',mat).add(points,[(0,1,2,3,4)])
                if floor < floors and rng.random() < .42:
                    # Sparse jagged glass remains around a real, empty window.
                    l, r = u-pitch*.39, u+pitch*.39
                    bottom, top = z+.45, z+story-.48
                    cut = rng.uniform(.18,.68)
                    points = [at(l,bottom,.045),at(l,top,.045),
                              at(l+(r-l)*.23,top-.35,.045),
                              at(l+(r-l)*cut,bottom+.33,.045)]
                    author.batch(path,'BrokenWindows','GlassShard').add(points,[(0,1,2,3)])
                    if rng.random() < .28:
                        author.batch(path,'BrokenWindows','WindowBlack').add(
                            [at(r,bottom,.045),at(r,top,.045),
                             at(r-(r-l)*.37,bottom+(top-bottom)*.44,.045)],[(0,1,2)])

    # Interior rusted framing is visible through removed facade bays.
    for floor in range(2,floors,3):
        z = floor*story+.42
        for y in (-depth*.26,depth*.25):
            if rng.random() < .78:
                author.batch(path,'InteriorSteel','BlackSteel').beam(
                    (-hx+.8,y,z),(hx-.8,y,z),.32,.45)
    for k in range(7):
        side = rng.choice((-1,1))
        z = rng.uniform(height*.37,height*.82)
        a = (side*(hx-.2),rng.uniform(-hy,hy),z)
        b = (a[0]+side*rng.uniform(.7,2.6),a[1]+rng.uniform(-2.6,2.6),z-rng.uniform(3.0,9.0))
        author.batch(path,'HangingGirders','RustOrange').beam(a,b,.27,.40,i_section=k%3==0)

    # A broken lift/stair core creates an individual, asymmetric skyline.
    core_x,core_y = width*.17,depth*.16
    for k in range(3):
        cx = core_x+(k-1)*1.2
        author.batch(path,'RoofCore','ConcreteSoot').box(
            (cx,core_y,height*.88),(.75,3.0,height*.18+rng.uniform(-1.5,1.8)))
    return {'name':name,'center':[center[0],center[1],.12],
            'footprint':[width,depth],'nominal_height':height,'floors':floors}


def _roads(author, rng):
    path = author.root+'/Infrastructure'
    author.xform(path)
    asphalt = author.batch(path,'RoadSurface','Asphalt')
    asphalt.box((0,0,-.11),(240,220,.22))
    # Fragmented sidewalks, with the principal 24 m avenue kept open.
    for side in (-1,1):
        for y in range(-102,104,8):
            if abs(y) < 13 or rng.random() < .09:
                continue
            author.batch(path,'ShatteredSidewalk','ConcreteDust').box(
                (side*17.8,y,.10),(7.5,7.55,.20), (0,rng.uniform(-1.6,1.6),rng.uniform(-1,1)))
        for y in range(-106,109,4):
            if abs(y) > 13 and rng.random() > .14:
                author.batch(path,'BrokenCurbs','ConcreteAsh').box((side*13.55,y,.19),(.38,3.6,.38))
    for y in range(-103,106,9):
        if abs(y) > 12:
            for x in (-.20,.20):
                length = rng.uniform(3.0,6.0)
                author.batch(path,'FadedLaneMarkings','FadedRoadPaint').box((x,y,.018),(.12,length,.018))
    # Flat, irregular fissures and branches remain safe in the camera corridor.
    cracks = author.batch(path,'RoadFissures','CrackInterior')
    for route in range(24):
        x,y = rng.uniform(-23,23),rng.uniform(-107,107)
        angle = rng.uniform(-math.pi,math.pi)
        for step in range(rng.randint(3,8)):
            nx = max(-119,min(119,x+math.cos(angle)*rng.uniform(1.5,6.0)))
            ny = max(-109,min(109,y+math.sin(angle)*rng.uniform(1.5,6.0)))
            dx,dy = nx-x,ny-y
            norm = max(.01,math.hypot(dx,dy))
            w = rng.uniform(.06,.28)
            ux,uy = -dy/norm*w,dx/norm*w
            cracks.add([(x+ux,y+uy,.025),(x-ux,y-uy,.025),
                        (nx-ux*.45,ny-uy*.45,.025),(nx+ux*.45,ny+uy*.45,.025)],[(0,1,2,3)])
            x,y,angle = nx,ny,angle+rng.uniform(-.55,.55)
    for i in range(16):
        side = rng.choice((-1,1))
        author.batch(path,'HeavedPavement','AsphaltPatch').box(
            (side*rng.uniform(16,24),rng.uniform(-102,102),rng.uniform(.12,.36)),
            (rng.uniform(1.1,3.6),rng.uniform(1.5,4.7),.28),
            (rng.uniform(-9,9),rng.uniform(-7,7),rng.uniform(-20,20)))


def _rubble(author, buildings, rng):
    rubble_count = 0
    materials = ('ConcreteAsh','ConcreteDust','ConcreteSoot','ConcreteExposed','Masonry')
    for index,b in enumerate(buildings):
        cx,cy,_ = b['center']
        width,depth = b['footprint']
        # Bias debris toward street-facing collapsed corners, never the open avenue.
        sx = -1 if cx > 0 else 1
        px,py = cx+sx*(width*.40),cy-depth*.48
        field = author.root+f'/Debris/Pile_{index+1:02d}'
        author.xform(field)
        for k in range(42):
            x = max(-112.5,min(112.5,px+rng.gauss(0,5.8)))
            y = max(-102,min(102,py+rng.gauss(0,5.7)))
            if abs(x) < 13.0:
                x = math.copysign(13.5+rng.uniform(.5,3),x or cx)
            size = rng.uniform(.35,2.7)*(1.5 if k < 5 else 1)
            height = rng.uniform(.18,.70)*size
            distance = math.hypot(x-px,y-py)
            z = height*.28+max(0,1-distance/12)*rng.uniform(.1,1.4)
            a = rng.uniform(.55,1.3)*size
            c = rng.uniform(.55,1.25)*size
            points = [(-a,-c,-height*.25),(a*.85,-c*.6,-height*.25),
                      (-a*.20,c,-height*.25),(-a*.74,-c*.62,height*.55),
                      (a*.6,-c*.35,height*.22),(-a*.15,c*.57,height*.72)]
            rotation = (rng.uniform(-24,24),rng.uniform(-24,24),rng.uniform(0,360))
            points = [_rotate(p,rotation) for p in points]
            points = [(p[0]+x,p[1]+y,p[2]+z) for p in points]
            # Keep even the corners of each tilted shard out of the clear avenue.
            low_x,high_x = min(p[0] for p in points),max(p[0] for p in points)
            shift = (max(0,12.6-low_x) if x > 0 else min(0,-12.6-high_x))
            lift = max(0,.025-min(p[2] for p in points))
            points = [(p[0]+shift,p[1],p[2]+lift) for p in points]
            author.batch(field,'AngularShards',rng.choice(materials)).add(
                points,[(2,1,0),(3,4,5),(0,1,4,3),(1,2,5,4),(2,0,3,5)])
            rubble_count += 1
        for beam in range(3):
            x = px+rng.uniform(-5,5)
            if abs(x) < 16:
                x = math.copysign(17,x or cx)
            y = max(-102,min(99,py+rng.uniform(-6,6)))
            bx = x+rng.uniform(-3,3)
            if abs(bx) < 13:
                bx = math.copysign(13.5,x)
            author.batch(field,'FallenIGirders','RustDark').beam(
                (x,y,rng.uniform(.3,1.0)),
                (bx,y+rng.uniform(3.5,9.0),rng.uniform(.25,1.8)),
                rng.uniform(.35,.7),.65,i_section=True)
    return rubble_count


def _wheel(batch, center, radius=.37, width=.25, sides=10):
    x,y,z = center
    points = [(x+side*width*.5,y+radius*math.cos(2*math.pi*i/sides),
               z+radius*math.sin(2*math.pi*i/sides)) for side in (-1,1) for i in range(sides)]
    faces = [list(range(sides-1,-1,-1)),list(range(sides,sides*2))]
    faces += [[i,(i+1)%sides,(i+1)%sides+sides,i+sides] for i in range(sides)]
    batch.add(points,faces)


def _wreck(author, name, position, rotation, color, rng):
    path = author.root+'/WreckedCars/'+name
    author.xform(path,position,rotation)
    shell = author.batch(path,'CrushedBody',color)
    # Unequal vertices and a collapsed front end are actual deformed bodywork.
    points = [(-.93,-2.15,.43),(.93,-2.15,.36),(1.0,1.65,.39),(-.90,1.82,.44),
              (-.83,-2.08,.82),(.92,-1.83,.67),(.91,1.56,.97),(-.90,1.83,.92),
              (-.68,-.91,1.48),(.72,-.81,1.31),(.68,.78,1.43),(-.65,.98,1.53)]
    shell.add(points,[(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(0,3,2,1),
                      (4,5,9,8),(8,9,10,11),(7,11,10,6)])
    # Black gaps replace missing windscreen/side windows; sparse fragments survive.
    glass = author.batch(path,'BrokenGlass','GlassShard')
    glass.add([points[5],points[9],(.57,-1.12,1.07)],[(0,1,2)])
    steel = author.batch(path,'ExposedChassis','RustDark')
    steel.box((0,0,.39),(1.64,3.8,.19))
    steel.beam((-.70,-1.0,.8),(-.63,-.88,1.49),.065)
    steel.beam((.75,-.95,.71),(.69,-.78,1.34),.065)
    steel.beam((-.67,1.02,1.50),(.69,.80,1.42),.075)
    steel.box((.16,-2.0,.59),(1.52,.12,.15),(0,8,11))
    # Bent bonnet and an ajar door add an instantly readable wreck silhouette.
    shell.box((.02,-1.35,1.0),(1.65,1.17,.08),(-17,9,-5))
    shell.box((-1.11,.17,.83),(.09,1.36,.72),(0,-12,23))
    author.batch(path,'WheelRubber','TyreRubber')
    for side in (-1,1):
        for y in (-1.35,1.17):
            _wheel(author.batch(path,'WheelRubber','TyreRubber'),(side*.93,y,.35),
                   radius=.33 if y < 0 else .38)
            author.batch(path,'WheelHubs','BlackSteel').box((side*1.075,y,.35),(.035,.27,.27))
    # Ground the actual deformed/overturned shell instead of guessing a Z offset.
    lowest = min(_rotate(point,rotation)[2]
                 for (parent,part,mat),batch in author.batches.items() if parent == path
                 for point in batch.points)
    author.xform(path,(position[0],position[1],max(position[2],-lowest+.025)),rotation)
    return path


def build_ruins(stage, root='/SeattleRuins/Destruction', origin=(0,0,0)):
    """Author a repeatable 240 x 220 m ruined block and return its statistics.

    Buildings, wrecks and rubble fields have separate editable Xform groups;
    repeated architectural elements are batched by part/material within each
    building. Shared materials remain editable under root/Looks.
    """
    root_path = Sdf.Path(root)
    if not root_path.IsAbsolutePath() or not root_path.IsPrimPath() or root_path == Sdf.Path.absoluteRootPath:
        raise ValueError('root must be an absolute, non-root USD prim path')
    if len(origin) != 3:
        raise ValueError('origin must contain x, y, z')
    rng = random.Random(SEED)
    # This dedicated authored subtree is regenerated as a unit, so a rebuild
    # cannot retain stale geometry or duplicate transform operations.
    if stage.GetPrimAtPath(root_path):
        stage.RemovePrim(root_path)
    author = _Author(stage,str(root_path))
    root_prim = author.xform(str(root_path),tuple(float(v) for v in origin)).GetPrim()
    root_prim.SetDocumentation('Procedural destroyed urban block: real broken floor plates and facade openings, exposed steel, rubble and wrecked cars. The 24m-wide north-south avenue is free of raised objects. Deterministic seed 734921. No cameras/lights/atmosphere authored.')
    root_prim.CreateAttribute('ruins:seed',Sdf.ValueTypeNames.Int,custom=True).Set(SEED)
    _make_materials(author)
    _roads(author,rng)
    specs = (
        ('NorthwestShell',(-74,57),39,36,86),
        ('NortheastOffice',(62,62),42,37,68),
        ('SouthwestMasonry',(-76,-61),46,37,49),
        ('SoutheastTower',(64,-62),44,40,78),
        ('WestInner',(-33,62),22,29,34),
        ('EastOuter',(103,62),19,36,43),
        ('WestInnerSouth',(-34,-62),20,34,61),
        ('EastOuterSouth',(103,-61),18,34,31),
        ('NorthEdge',(-72,99),44,16,29),
        ('SouthEdge',(63,-99),43,16,28),
    )
    buildings = [_building(author,name,center,w,d,h,i,rng)
                 for i,(name,center,w,d,h) in enumerate(specs)]
    rubble_count = _rubble(author,buildings,rng)
    cars = []
    for i,(x,y,angle,flipped) in enumerate((
        (-18,86,8,False),(18,37,-12,False),(-19,-20,19,True),
        (19,-83,-9,False),(-46,1,86,False),(64,-2,75,True),
        (-99,-3,103,False),(99,10,59,False))):
        cars.append(_wreck(author,f'Wreck_{i+1:02d}',(x,y,.04 if not flipped else 1.60),
                           ((0,0,angle) if not flipped else (0,167,angle)),
                           ('CarBlue','CarOlive','CarSand')[i%3],rng))
    author.flush()
    bounds = UsdGeom.BBoxCache(0,[UsdGeom.Tokens.default_]).ComputeWorldBound(root_prim).ComputeAlignedRange()
    low,high = bounds.GetMin(),bounds.GetMax()
    return {
        'root':str(root_path),'seed':SEED,'origin':[float(v) for v in origin],
        'building_count':len(buildings),'buildings':buildings,
        'wrecked_car_count':len(cars),'rubble_shard_count':rubble_count,
        'mesh_count':author.mesh_count,'face_count':author.face_count,
        'point_count':author.point_count,'material_count':len(author.materials),
        'materials':list(author.materials),
        'world_bounds':{'min':[float(v) for v in low],'max':[float(v) for v in high]},
        'footprint_m':[240,220], 'main_avenue':'Y axis; X[-12,12] clear above the road',
        'lighting_and_cameras':'none authored',
    }
