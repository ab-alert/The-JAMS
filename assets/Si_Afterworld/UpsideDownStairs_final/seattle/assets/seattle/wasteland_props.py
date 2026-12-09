"""Dense, editable wasteland street dressing made of real USD geometry."""
import math
import random
from pxr import Gf, Sdf
from ruins_geometry import _Author, _Batch, _make_materials, _rotate

ROOT='/SeattleRuins/StreetDressing'


def _tube(batch, points, radius, sides=6):
    vertices=[]
    for i,p in enumerate(points):
        a=points[max(0,i-1)]; b=points[min(len(points)-1,i+1)]
        tangent=Gf.Vec3d(*(b[j]-a[j] for j in range(3))).GetNormalized()
        u=Gf.Cross(tangent,Gf.Vec3d(0,0,1))
        if u.GetLength()<.001: u=Gf.Vec3d(1,0,0)
        u=u.GetNormalized(); v=Gf.Cross(tangent,u).GetNormalized()
        for k in range(sides):
            q=Gf.Vec3d(*p)+radius*(u*math.cos(k*math.tau/sides)+v*math.sin(k*math.tau/sides))
            vertices.append(tuple(q))
    faces=[]
    for i in range(len(points)-1):
        for k in range(sides):
            j=(k+1)%sides; a=i*sides
            faces.append((a+k,a+j,a+sides+j,a+sides+k))
    faces.extend([tuple(reversed(range(sides))),tuple((len(points)-1)*sides+k for k in range(sides))])
    batch.add(vertices,faces)


def _lane(y):
    return 1.1*math.sin(y/23)+.5*math.sin(y/8)


def _heap(x,y):
    # A continuous physical underlayer prevents piles of floating stones.
    edge=abs(x-_lane(y))
    if edge<2.1: return .015
    envelope=max(0,min(1,(edge-2.1)/2.2))*math.exp(-((edge-11)/16)**2)
    return envelope*(.32+1.0*(.5+.5*math.sin(y/17))**2
                     +.55*(.5+.5*math.sin(y/7+1.3))**3)


def _chunk(batch,center,size,angles,rng):
    sx,sy,sz=size
    ring=[]
    for i in range(5):
        a=i*math.tau/5
        ring.append((sx*.5*math.cos(a)*rng.uniform(.75,1.2),
                     sy*.5*math.sin(a)*rng.uniform(.75,1.2),-sz*.45))
    pts=ring+[(p[0]*rng.uniform(.45,.9),p[1]*rng.uniform(.45,.9),sz*rng.uniform(.15,.65)) for p in ring]
    transformed=[]
    for p in pts:
        q=_rotate(p,angles); transformed.append(tuple(q[j]+center[j] for j in range(3)))
    batch.add(transformed,[(4,3,2,1,0),(5,6,7),(5,7,8),(5,8,9),
                           (0,1,6,5),(1,2,7,6),(2,3,8,7),(3,4,9,8),(4,0,5,9)])


def _slab(author,path,center,size,angles,rng):
    """Three rough strata and protruding bent reinforcement; no flat card."""
    sx,sy,thick=size
    polygon=[]
    for i in range(7):
        a=i*math.tau/7
        polygon.append((sx*.5*math.cos(a)*rng.uniform(.82,1.12),
                        sy*.5*math.sin(a)*rng.uniform(.82,1.12)))
    for layer in range(3):
        z0=-thick*.5+layer*thick/3; z1=z0+thick/3
        pts=[(x,y,z0+rng.uniform(-.04,.02)) for x,y in polygon]
        pts += [(x+rng.uniform(-.09,.09),y+rng.uniform(-.09,.09),z1+rng.uniform(-.04,.04)) for x,y in polygon]
        rotated=[]
        for p in pts:
            q=_rotate(p,angles); rotated.append(tuple(q[j]+center[j] for j in range(3)))
        faces=[tuple(reversed(range(7))),(7,8,9),(7,9,10),(7,10,11),(7,11,12),(7,12,13)]
        faces += [(i,(i+1)%7,(i+1)%7+7,i+7) for i in range(7)]
        author.batch(path,'LayeredSlabs',('ConcreteAsh','ConcreteExposed','ConcreteDust')[layer]).add(rotated,faces)
    for k in range(3):
        local=[(-sx*.20,sy*.15*(k-1),0),(sx*.45,sy*.15*(k-1),0),
               (sx*.7,sy*.15*(k-1)+.2,.15),(sx*.82,sy*.15*(k-1)+.34,.5)]
        pts=[]
        for p in local:
            q=_rotate(p,angles);pts.append(tuple(q[j]+center[j] for j in range(3)))
        _tube(author.batch(path,'ExposedRebar','RustDark'),pts,.019,5)


def _bus(author,rng):
    path=ROOT+'/AbandonedBus'
    author.xform(path,(-9.5,84,0),(-5,4,-155))
    rusty=author.batch(path,'CorrodedBody','RustDark')
    pale=author.batch(path,'FlakingPaint','CarOlive')
    dark=author.batch(path,'EmptyInterior','WindowBlack')
    rusty.box((0,0,.82),(2.9,12.8,.32))
    dark.box((0,0,1.04),(2.6,12.3,.15))
    for side in (-1,1):
        rusty.box((side*1.43,0,1.52),(.10,12.5,.95))
        pale.box((side*1.49,.1,1.68),(.035,11.7,.22))
        rusty.box((side*1.43,0,3.32),(.13,12.5,.14))
        for i in range(10):
            y=-5.9+i*1.29
            rusty.box((side*1.43,y,2.67),(.12,.11,1.28))
            if i%3==0:
                # Remaining opaque fragments only occupy a corner of the void.
                author.batch(path,'WindowFragments','GlassShard').box((side*1.445,y+.2,3.12),(.025,.28,.2))
    # Real missing roof panels and a buckled front, rather than painted windows.
    for i in range(7):
        if i in (2,5): continue
        rusty.box((0,-5.4+i*1.7,3.43),(2.95,1.55,.12),rotation=(rng.uniform(-4,7),rng.uniform(-3,3),0))
    rusty.box((0,-6.15,1.35),(2.7,.22,1.0),rotation=(12,-5,3))
    rusty.box((0,6.13,1.65),(2.8,.16,1.8))
    rusty.box((0,-6.49,.85),(3,.21,.23),rotation=(0,5,-7))
    for x in (-1.05,1.05):
        dark.box((x,-6.3,1.52),(.40,.06,.30))
    for x in (-.75,.75):
        for y in (-4,-2.2,-.4,1.4,3.2,5):
            rusty.box((x,y,1.45),(.61,.57,.08))
            rusty.box((x,y+.25,1.8),(.61,.09,.7))
    wheels=author.batch(path,'DeflatedTyres','TyreRubber')
    for side in (-1,1):
        for y in (-4.35,4.1):
            _tube(wheels,[(side*1.30,y,.63),(side*1.69,y,.63)],.57,12)
            _tube(rusty,[(side*1.69,y,.63),(side*1.72,y,.63)],.27,12)
    for _ in range(32):
        side=rng.choice((-1,1)); y=rng.uniform(-5.7,5.7)
        pale.box((side*1.496,y,rng.uniform(1.2,1.8)),(.014,rng.uniform(.1,.55),rng.uniform(.07,.23)))


def build_props(stage,origin=(0,270,22)):
    """Add rubble, derelict bus and broken street infrastructure, under 50k faces."""
    if stage.GetPrimAtPath(ROOT): stage.RemovePrim(ROOT)
    rng=random.Random(713088)
    author=_Author(stage,ROOT)
    root=author.xform(ROOT,tuple(float(v) for v in origin)).GetPrim()
    root.SetDocumentation('Real editable wasteland geometry: rubble mounds, layered fractured slabs, open-window rusted bus, broken utilities and hanging cables. A narrow serpentine path preserves the southward Space Needle view. Extends to world Y100, beyond the original block.')
    _make_materials(author)
    field=ROOT+'/RubbleHeaps';author.xform(field)
    # Triangulated, irregular continuous rubble bed on both sides of the route.
    for sign in (-1,1):
        pts=[]; nx=13; ny=70
        for iy in range(ny):
            y=-170+iy*280/(ny-1)
            for ix in range(nx):
                x=_lane(y)+sign*(2.1+ix*45/(nx-1))
                z=_heap(x,y)+rng.uniform(-.035,.06)*(ix>0)
                pts.append((x,y,z))
        faces=[]
        for iy in range(ny-1):
            for ix in range(nx-1):
                a=iy*nx+ix;b=a+1;c=a+nx;d=c+1
                faces.extend([(a,b,d),(a,d,c)] if sign>0 else [(a,d,b),(a,c,d)])
        author.batch(field,'HeapedGround','ConcreteSoot').add(pts,faces)
    concrete=('ConcreteAsh','ConcreteDust','ConcreteSoot','ConcreteExposed','Masonry')
    for i in range(2350):
        y=rng.uniform(-170,109)
        x=_lane(y)+rng.choice((-1,1))*(rng.uniform(2.7,8) if i%3 else rng.uniform(8,43))
        size=rng.uniform(.14,1.00)*(1.75 if i%8==0 else 1)
        z=_heap(x,y)+size*.28
        _chunk(author.batch(field,'FracturedChunks',rng.choice(concrete)),(x,y,z),
               (size*rng.uniform(.8,2),size*rng.uniform(.65,1.7),size*rng.uniform(.35,.85)),
               (rng.uniform(-30,30),rng.uniform(-35,35),rng.uniform(-180,180)),rng)
    # Low central fragments keep the route from looking artificially swept.
    for i in range(280):
        y=rng.uniform(-165,105); x=_lane(y)+rng.uniform(-1.7,1.7)
        _chunk(author.batch(field,'RoadChips',rng.choice(concrete)),(x,y,.035),
               (rng.uniform(.08,.34),rng.uniform(.08,.4),rng.uniform(.025,.11)),(0,0,rng.uniform(0,360)),rng)
    slabs=ROOT+'/BrokenRoadAndSlabs';author.xform(slabs)
    for i in range(75):
        y=rng.uniform(-162,108); x=rng.choice((-1,1))*rng.uniform(4.3,28)
        _slab(author,slabs,(x,y,_heap(x,y)+rng.uniform(.15,.7)),
              (rng.uniform(1.1,4.8),rng.uniform(.8,3.2),rng.uniform(.18,.58)),
              (rng.uniform(-32,32),rng.uniform(-28,28),rng.uniform(-180,180)),rng)
    # Hero fractured slabs close to the low camera, framing rather than blocking.
    for x,y,sx,sy,pitch in [(-5.3,83,5.4,3.8,23),(5.7,76,4.6,3.0,-28),
                           (-8.5,93,5.6,2.7,37),(8,62,4.2,3.6,18)]:
        _slab(author,slabs,(x,y,_heap(x,y)+.6),(sx,sy,.62),(pitch,12,x*5),rng)
    _bus(author,rng)
    infra=ROOT+'/BrokenStreetFurniture';author.xform(infra)
    rust=author.batch(infra,'BentPolesAndRails','RustDark')
    pale=author.batch(infra,'MetalScars','RustOrange')
    for i,y in enumerate(range(-145,105,31)):
        side=(-1 if i%2 else 1);x=side*(7.5+rng.uniform(0,3))
        bend=rng.uniform(1,3)*side; h=rng.uniform(5.5,8.4)
        _tube(rust,[(x,y,0),(x+.2,y,h*.48),(x+bend,y+.5,h*.83),
                    (x+bend-side*1.9,y+.6,h*.91)],.095,8)
        rust.box((x,y,.14),(.45,.48,.28))
        rust.box((x+bend-side*1.8,y+.6,h*.87),(.68,.30,.16),rotation=(0,side*22,12))
        if i%2:
            rust.box((x+.15,y,2.5),(.09,.09,1.8),rotation=(10,side*28,0))
            pale.box((x+.25,y,3.1),(.75,.08,.55),rotation=(15,side*28,side*12))
    # Jersey barriers with real sloping sides and chipped ends.
    for i in range(13):
        x=rng.choice((-1,1))*rng.uniform(4.4,8.0);y=rng.uniform(-130,72)
        pts=[(-1.4,-.36,0),(1.4,-.36,0),(1.3,.36,0),(-1.4,.36,0),
             (-1.25,-.13,.85),(1.2,-.13,.91),(1.2,.13,.87),(-1.25,.13,.86)]
        angle=rng.uniform(-60,60)
        pts=[tuple(q[j]+(x,y,_heap(x,y))[j] for j in range(3)) for q in [_rotate(p,(0,0,angle)) for p in pts]]
        author.batch(infra,'ConcreteBarriers','ConcreteAsh').add(pts,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    for side in (-1,1):
        for j in range(5):
            y=-130+j*43;x=side*15
            points=[(x+side*math.sin(k)*.8,y+k*2.7,.65+.27*math.sin(k*1.9)) for k in range(6)]
            _tube(rust,points,.08,6)
            for p in points[::2]:rust.beam((p[0],p[1],0),p,.10)
    # An empty, hanging billboard frame; no image planes or lettering textures.
    billboard=ROOT+'/EmptyBillboard';author.xform(billboard,(-17,39,0),(0,0,8))
    frame=author.batch(billboard,'CollapsedFrame','RustDark')
    frame.beam((-4,0,0),(-3.5,.4,8.4),.18,i_section=True)
    frame.beam((4,0,0),(3.8,.5,7.8),.18,i_section=True)
    for a,b in [((-5,0,5.8),(5,0,5.4)),((-5,0,9.5),(5,0,9.1)),
                ((-5,0,5.8),(-5,0,9.5)),((5,0,5.4),(5,0,9.1)),
                ((-5,0,5.8),(5,0,9.1)),((-5,0,9.5),(5,0,5.4))]:frame.beam(a,b,.11)
    for k in range(4):frame.beam((-3+k*2,0,5.7),(-3+k*2,.1,9.4),.045)
    # Sagging utility ropes overhead.  High enough to leave the landmark visible.
    wires=author.batch(infra,'SaggingWires','BlackSteel')
    for j,y in enumerate((-80,-8,58)):
        for k in range(3):
            pts=[]
            for i in range(19):
                t=i/18;x=-24+48*t
                pts.append((x,y+k*.38+math.sin(t*3)*.4,13+j*.8-3.4*4*t*(1-t)))
            _tube(wires,pts,.019,4)
    # Crushed service pipes run diagonally through side piles.
    for i in range(15):
        x=rng.choice((-1,1))*rng.uniform(7,28);y=rng.uniform(-140,95)
        radius=rng.uniform(.07,.22);z=_heap(x,y)+radius
        _tube(rust,[(x,y,z),(x+1.2,y+1.5,z+.15),(x+.7,y+3.4,z+.05),
                    (x+1.4,y+5,z+.3)],radius,8)
    author.flush()
    if author.face_count>50000:raise RuntimeError('Street dressing exceeded its face budget')
    return {'root_path':ROOT,'seed':713088,'face_count':author.face_count,
            'mesh_count':author.mesh_count,'point_count':author.point_count,
            'rubble_chunks':2350,'small_road_fragments':280,'layered_slabs':79,
            'bus_path':ROOT+'/AbandonedBus','world_y_extent':[origin[1]-170,origin[1]+110],
            'route':'narrow serpentine pedestrian gap, Space Needle line of sight retained'}
