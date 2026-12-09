"""Editable connected roads, collapsed freeway and industrial waterfront."""
import math
import random
from pxr import Gf, Sdf, UsdGeom
from ruins_geometry import _Author, _make_materials
from expansion_layout import (BLOCK_X, BLOCK_Y, BLOCK_SIZE, AVENUE_X,
                              AVENUE_Y, HERO_BOUNDS, LANDMARK_CLEAR_RADIUS)


def _clear(x,y,margin=0):
    a,b,c,d=HERO_BOUNDS
    return (a-margin<x<c+margin and b-margin<y<d+margin) or x*x+y*y<(LANDMARK_CLEAR_RADIUS+margin)**2


def _road(author,parent,name,a,b,width,rng):
    """Many short physical road pieces allow protected areas and missing slabs."""
    dx=b[0]-a[0];dy=b[1]-a[1];length=math.hypot(dx,dy)
    pieces=max(1,math.ceil(length/17));ux=dx/length;uy=dy/length
    asphalt=author.batch(parent,name,'Asphalt')
    patch=author.batch(parent,name+'Patches','AsphaltPatch')
    for i in range(pieces):
        t=(i+.5)/pieces;x=a[0]+dx*t;y=a[1]+dy*t
        if _clear(x,y,width*.52):continue
        pitch=length/pieces
        angle=math.degrees(math.atan2(dy,dx))
        asphalt.box((x,y,-.055),(pitch-.045,width,.14),rotation=(0,0,angle))
        if rng.random()<.52:
            patch.box((x+rng.uniform(-2,2),y+rng.uniform(-2,2),.022),
                      (rng.uniform(1,5),rng.uniform(1,4),.045),rotation=(0,rng.uniform(-1,1),angle+rng.uniform(-25,25)))
        # Actual sunken split strips form dark, branching cracks.
        if i%2==0:
            crack=author.batch(parent,'DeepRoadCracks','CrackInterior')
            p=(x-uy*width*.45,y+ux*width*.45,.019)
            q=(x+uy*width*.42+ux*1.3,y-ux*width*.42+uy*1.3,.02)
            crack.beam(p,q,.045,.012)


def _chunk(batch,x,y,z,size,rng):
    angle=rng.uniform(0,math.tau)
    pts=[]
    for level in range(2):
        for i in range(5):
            a=angle+i*math.tau/5;r=size*rng.uniform(.38,.66)
            pts.append((x+r*math.cos(a),y+r*math.sin(a),z+(rng.uniform(.05,.8)*size if level else -.12*size)))
    batch.add(pts,[(4,3,2,1,0),(5,6,7),(5,7,8),(5,8,9),
                   (0,1,6,5),(1,2,7,6),(2,3,8,7),(3,4,9,8),(4,0,5,9)])


def build_infrastructure(stage,root='/SeattleRuins/Expansion/Infrastructure',ground=22):
    """Build only inside ``root``; no lights, camera or base edits are made."""
    path=Sdf.Path(root)
    if not path.IsAbsolutePath() or path==Sdf.Path.absoluteRootPath or not path.IsPrimPath():
        raise ValueError('root must be an absolute non-root prim path')
    if stage.GetPrimAtPath(path):stage.RemovePrim(path)
    rng=random.Random(246902)
    author=_Author(stage,root)
    prim=author.xform(root,(0,0,float(ground))).GetPrim()
    prim.SetDocumentation('Artistic expanded urban infrastructure using shared expansion_layout.py. Separate editable ground, roads, foundations, collapsed freeway, waterfront and vehicle references. Original hero street and landmark plaza are preserved.')
    _make_materials(author)
    terrain=root+'/Ground';author.xform(terrain)
    earth=author.batch(terrain,'UrbanGround','ConcreteSoot')
    # Lower than the original hero surfaces; split to leave its authored area open.
    a,b,c,d=HERO_BOUNDS
    rectangles=[(-800,a,-850,815),(c,800,-850,815),(a,c,-850,b),(a,c,d,815)]
    for x0,x1,y0,y1 in rectangles:
        earth.box(((x0+x1)/2,(y0+y1)/2,-.56),(x1-x0,y1-y0,.68))
    roads=root+'/RoadNetwork';author.xform(roads)
    for x in AVENUE_X:
        _road(author,roads,'NorthSouth',(x,-835),(x,805),18 if x else 20,rng)
    for y in AVENUE_Y:
        _road(author,roads,'EastWest',(-790,y),(790,y),18,rng)
    # Curved broken junction ramps connect straight avenue edges.
    curves=author.batch(roads,'ShatteredCurvedJunctions','AsphaltPatch')
    exposed=author.batch(roads,'ExposedJunctionEdges','ConcreteExposed')
    for cx,cy in [(-345,-560),(345,-360),(-540,530),(540,70),(160,530)]:
        for i in range(22):
            if i in (10,11):continue
            t0=i*math.pi/44;t1=(i+1)*math.pi/44
            pts=[]
            for z in (-.65,.035):
                for radius,t in ((34,t0),(47,t0),(47,t1),(34,t1)):
                    pts.append((cx+radius*math.cos(t),cy+radius*math.sin(t),z))
            if any(_clear(p[0],p[1],2) for p in pts):continue
            curves.add(pts,[(4,5,6,7)])
            exposed.add(pts,[(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    foundations=root+'/DistrictFoundations';author.xform(foundations)
    foundation_count=0
    for y in BLOCK_Y:
        for x in BLOCK_X:
            if _clear(x,y,max(BLOCK_SIZE)/2):continue
            concrete=author.batch(foundations,'BrokenBuildingPads','ConcreteAsh')
            concrete.box((x,y,-.02),(BLOCK_SIZE[0]-3,BLOCK_SIZE[1]-3,.30))
            # Broken curbs and inset slabs mark the shared block perimeter.
            curb=author.batch(foundations,'FracturedCurbs','ConcreteExposed')
            for sign in (-1,1):
                for j in range(9):
                    if rng.random()<.18:continue
                    u=-66+j*16
                    curb.box((x+u,y+sign*74,.14),(14,.38,.32))
                    curb.box((x+sign*74,y+u,.14),(.38,14,.32))
            foundation_count+=1
    # East-side elevated highway follows the shared X500 road corridor.
    highway=root+'/CollapsedElevatedHighway';author.xform(highway)
    deck=author.batch(highway,'SurvivingDeck','ConcreteAsh')
    surface=author.batch(highway,'CrackedDeckAsphalt','Asphalt')
    steel=author.batch(highway,'TwistedReinforcement','RustDark')
    pillars=author.batch(highway,'ExposedPiers','ConcreteSoot')
    hx=500;missing=(-70,50,170)
    for y in range(-790,771,120):
        if y in missing:continue
        h=21+2*math.sin(y/240)
        pillars.box((hx,y-58,h/2),(5.5,3.4,h))
        pillars.box((hx,y-58,h-1.1),(25,3.6,2.0))
        deck.box((hx,y,h),(28,119.4,1.2))
        surface.box((hx,y,h+.65),(27,119.3,.12))
        for side in (-1,1):
            for j in range(8):
                if rng.random()<.16:continue
                py=y-52+j*15
                steel.beam((hx+side*13.2,py,h+.7),(hx+side*13.2,py,h+1.65),.09)
                steel.beam((hx+side*13.2,py,h+1.6),(hx+side*13.2,py+13,h+1.5),.10)
    # Bare columns and several hanging rods remain beneath the absent decks.
    for y in missing:
        pillars.box((hx,y,9.5),(5.5,3.4,19))
        pillars.box((hx,y,18.8),(22,3.2,1.3))
        for i in range(14):
            x=hx-12+i*1.8
            steel.beam((x,y-13,20),(x+rng.uniform(-1,1),y+12,17+rng.uniform(-2,1)),.035)
    fallen=author.batch(highway,'FallenRoadSection','ConcreteExposed')
    fallen.box((hx+20,80,8.2),(27,72,1.4),rotation=(12,-18,-14))
    surface.box((hx+20,80,8.95),(26,71,.12),rotation=(12,-18,-14))
    for i in range(18):
        steel.beam((hx+6+i*.9,47,8),(hx+6+i*.9+rng.uniform(-2,2),35,5+rng.uniform(-2,2)),.035)
    # Low industrial waterfront and broken wharf structures on the west side.
    port=root+'/IndustrialWaterfront';author.xform(port)
    portcon=author.batch(port,'DamagedWharves','ConcreteSoot')
    rusty=author.batch(port,'DerelictIndustrialSteel','RustDark')
    for i in range(7):
        y=-470+i*96
        portcon.box((-685,y,-.1),(165,48,1.5))
        for j in range(5):
            portcon.box((-755+j*33,y,-4),(2.6,3.2,9))
        for j in range(3):
            x=-680+j*34
            rusty.box((x,y,2.3),(rng.uniform(16,25),rng.uniform(9,16),rng.uniform(3,6)),rotation=(0,rng.uniform(-7,7),rng.uniform(-8,8)))
        # Empty roofless warehouse skeletons keep the waterfront see-through.
        for xx in (-625,-590):
            for yy in (y-18,y+18):rusty.beam((xx,yy,0),(xx,yy,9),.20,i_section=True)
        for yy in (y-18,y+18):
            rusty.beam((-625,yy,9),(-607.5,yy,13),.16,i_section=True)
            rusty.beam((-607.5,yy,13),(-590,yy,9),.16,i_section=True)
        rusty.beam((-625,y-18,9),(-625,y+18,9),.15,i_section=True)
    # Two thousand individual angular chunks, biased toward road shoulders.
    rubble=root+'/LooseRubble';author.xform(rubble)
    placed=0;attempts=0
    materials=('ConcreteAsh','ConcreteExposed','ConcreteSoot','Masonry','RustDark')
    while placed<2000 and attempts<8000:
        attempts+=1
        if attempts%2:
            x=rng.choice(AVENUE_X)+rng.choice((-1,1))*rng.uniform(11,22);y=rng.uniform(-820,780)
        else:
            x=rng.uniform(-780,780);y=rng.choice(AVENUE_Y)+rng.choice((-1,1))*rng.uniform(11,22)
        if abs(x)<25 or _clear(x,y,8):continue
        size=rng.uniform(.25,2.5)
        _chunk(author.batch(rubble,'AngularDebris',rng.choice(materials)),x,y,.05,size,rng)
        placed+=1
    # Reuse existing editable vehicle geometry through internal USD references.
    vehicles=root+'/AbandonedVehicles';author.xform(vehicles)
    bus='/SeattleRuins/StreetDressing/AbandonedBus'
    cars=[str(p.GetPath()) for p in stage.Traverse()
          if p.GetParent().GetName()=='WreckedCars' and p.IsA(UsdGeom.Xform)]
    sites=[(-290,-650),(-510,-360),(305,-175),(710,40),(-120,-470),
           (120,635),(-710,350),(500,-620),(-305,495),(710,705)]
    reference_count=0
    for i,(x,y) in enumerate(sites):
        vp=vehicles+f'/Wreck_{i+1:02d}'
        source=bus if i in (1,6) and stage.GetPrimAtPath(bus) else (cars[i%len(cars)] if cars else None)
        if source:
            clone=stage.DefinePrim(vp,'Xform');clone.GetReferences().AddInternalReference(Sdf.Path(source))
            xf=UsdGeom.Xformable(clone);xf.ClearXformOpOrder()
            xf.AddTranslateOp().Set(Gf.Vec3d(x,y,.05))
            xf.AddRotateXYZOp().Set(Gf.Vec3f(0,0,rng.uniform(-165,165)))
            reference_count+=1
        else:
            wreck=author.batch(vehicles,'FallbackCarShells','RustDark')
            wreck.box((x,y,.65),(1.9,4.5,.95),rotation=(2,5,rng.uniform(-40,40)))
            wreck.box((x,y+.15,1.35),(1.6,2.1,.55))
    author.flush()
    if author.face_count>100000:raise RuntimeError('Infrastructure exceeded face budget')
    from expansion_road_debris import build_road_debris
    road_dereliction=build_road_debris(stage,root=root+'/RoadDereliction',ground=ground)
    return {'root_path':root,'ground':float(ground),'mesh_count':author.mesh_count,
            'face_count':author.face_count,'point_count':author.point_count,
            'foundations':foundation_count,'loose_chunks':placed,'vehicles':10,
            'vehicle_references':reference_count,'highway_x':hx,
            'road_dereliction':road_dereliction,
            'shared_layout':'expansion_layout.py','hero_preserved':True,
            'extent_xy':[-800,-850,800,815]}
