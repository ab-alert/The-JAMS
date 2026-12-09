"""Heavy, physically open ruined masonry architecture for the Seattle block.

No cameras, lights, renderer settings or pre-existing destruction are changed.
Window apertures and breaches are genuine gaps between thick wall solids.
"""
import math
import random

from pxr import Gf, Sdf, UsdGeom
from ruins_geometry import _Author, _Batch


def build_architecture(stage, origin=(0,270,22)):
    root = '/SeattleRuins/WastelandArchitecture'
    if stage.GetPrimAtPath(root):
        stage.RemovePrim(root)
    author = _Author(stage, root)
    root_prim = author.xform(root, origin).GetPrim()
    root_prim.SetDocumentation('Thick destroyed masonry street architecture. Real window apertures, arched stone headers, layered cornices, broken balconies and exposed floor plates. Independent replacement for the original structural-only buildings.')
    rng = random.Random(19630734)
    for name,color in (
        ('ConcreteAsh',(.34,.345,.31)), ('ConcreteDust',(.44,.40,.31)),
        ('ConcreteSoot',(.17,.18,.16)), ('ConcreteExposed',(.38,.36,.29)),
        ('Masonry',(.32,.205,.14)), ('WindowBlack',(.026,.032,.027))):
        author.material(name,color,.89)
    author.material('RustDark',(.19,.10,.045),.86,.33)
    author.material('RustOrange',(.32,.17,.075),.88,.30)
    author.material('BlackSteel',(.075,.083,.073),.7,.55)

    specs = (
        ('WestStreetSouth',(-34,-62),20,34,29,6),
        ('WestStreetMid',(-33,62),22,29,36,7),
        ('WestStreetNorth',(-33,96),22,24,32,6),
        ('EastStreetWall',(29.5,73),20,60,42,8),
        ('NorthwestGrandHotel',(-74,57),39,36,47,8),
        ('NortheastCivic',(62,62),42,37,49,8),
        ('SouthwestTenement',(-76,-61),46,37,33,6),
        ('SoutheastOffice',(64,-62),44,40,44,8),
        ('EastOuter',(103,62),19,36,25,5),
        ('EastOuterSouth',(103,-61),18,34,19,4),
        ('NorthEdge',(-72,99),44,16,16,3),
        ('SouthEdge',(63,-99),43,16,13,3),
    )
    buildings = []
    arch_count = balcony_count = opening_count = 0
    masonry = ('ConcreteAsh','ConcreteDust','ConcreteExposed','Masonry')

    for index,(name,center,w,d,h,floors) in enumerate(specs):
        parent = root+'/Buildings/'+name
        author.xform(parent,(center[0],center[1],.12))
        story = h/floors
        main_mat = masonry[index%len(masonry)]
        hx,hy = w*.5,d*.5

        # Four floor quadrants per storey, with actual collapsed corner voids.
        for floor in range(floors+1):
            for ix in range(2):
                for iy in range(2):
                    if floor > floors-2 and ((ix+iy+index)%3 == 0 or rng.random()<.15):
                        continue
                    if floor > 2 and (ix+iy+index)%4 == 0 and rng.random()<.18:
                        continue
                    author.batch(parent,'BrokenFloors',rng.choice(masonry[:3])).slab_piece(
                        (-hx+ix*hx+.03,-hx+(ix+1)*hx-.03,
                         -hy+iy*hy+.03,-hy+(iy+1)*hy-.03),
                        floor*story+.16,.34,rng,jagged=floor>=floors-2)

        # Deep opaque rear/interior strips prevent windows reading as an empty cage.
        for x in (-w*.22,w*.23):
            author.batch(parent,'InteriorWalls','ConcreteSoot').box(
                (x,d*.12,h*.39),(.32,d*.52,h*.78))

        for side in range(4):
            span = w if side in (0,2) else d
            count = max(3,round(span/5.25))
            pitch = span/count
            thick = .92 if index%3 else 1.12
            def at(u,z,t=0):
                if side == 0:return (u,-hy-t,z)
                if side == 1:return (hx+t,u,z)
                if side == 2:return (-u,hy+t,z)
                return (-hx-t,-u,z)
            def wall_box(part,mat,u,z,width,height,depth=thick,t=0):
                size = (width,depth,height) if side in (0,2) else (depth,width,height)
                author.batch(parent,part,mat).box(at(u,z,t),size)
            def solid_poly(part,mat,poly,depth=thick,t=0,lean=0):
                n=len(poly)
                pts=[at(u,z,t-depth*.5+z*lean) for u,z in poly]+[at(u,z,t+depth*.5+z*lean) for u,z in poly]
                faces=[list(range(n-1,-1,-1)),list(range(n,2*n))]
                faces += [[j,(j+1)%n,(j+1)%n+n,j+n] for j in range(n)]
                author.batch(parent,part,mat).add(pts,faces)
            def alive(col,floor):
                drop=int(2.6*(.5+.5*math.sin(col*.83+index+side*1.1))**2)
                if floor>=floors-drop:return False
                breach=(side==(index+1)%4 and abs(col-count*.48)<max(1,count*.2)
                        and floors*.34<floor<floors*.85)
                return not (breach and (col+floor+index)%3!=0)

            for floor in range(floors):
                base=floor*story
                for col in range(count):
                    if not alive(col,floor):
                        continue
                    u=-span*.5+(col+.5)*pitch
                    pier=max(.92,pitch*.26)
                    opening_w=pitch-pier
                    sill=1.25 if floor else .32
                    opening_top=base+story-.90
                    bottom=base+sill
                    # Wide solid piers + deep sills/headers leave a real central hole.
                    wall_box('HeavyMasonry',main_mat,u-pitch*.5+pier*.25,
                             base+story*.5,pier*.5,story)
                    wall_box('HeavyMasonry',main_mat,u+pitch*.5-pier*.25,
                             base+story*.5,pier*.5,story)
                    wall_box('WindowSills',main_mat,u,base+sill*.5,opening_w,sill)
                    arched=(floor==0 and (col+side)%2==0) or (floor==floors-3 and col%3==1)
                    if arched:
                        radius=opening_w*.5
                        spring=max(bottom+.9,opening_top-radius)
                        # Solid header above a segmented semicircular arch.
                        wall_box('ArchHeaders',main_mat,u,(spring+radius+base+story)*.5,
                                 opening_w,max(.12,base+story-spring-radius))
                        segments=6
                        for k in range(segments):
                            a,b=math.pi*k/segments,math.pi*(k+1)/segments
                            r0,r1=radius,radius+.35
                            poly=[(u+r0*math.cos(a),spring+r0*math.sin(a)),
                                  (u+r1*math.cos(a),spring+r1*math.sin(a)),
                                  (u+r1*math.cos(b),spring+r1*math.sin(b)),
                                  (u+r0*math.cos(b),spring+r0*math.sin(b))]
                            solid_poly('StoneArchVoussoirs','ConcreteExposed',poly,thick+.17,.04)
                        # Spandrel corner solids fill the region outside the curve.
                        for sign in (-1,1):
                            wall_box('ArchShoulders',main_mat,u+sign*(radius+.20),
                                     (spring+base+story)*.5,.40,base+story-spring)
                        arch_count+=1
                    else:
                        wall_box('WindowHeaders',main_mat,u,(opening_top+base+story)*.5,
                                 opening_w,base+story-opening_top)
                    opening_count+=1

                    # Stone reveals and sills project beyond the weathered plaster.
                    if (col+floor)%3!=0:
                        wall_box('ProjectingSills','ConcreteExposed',u,bottom-.04,
                                 opening_w+.38,.16,thick+.36,.08)
                    for sign in (-1,1):
                        if (col+floor+index)%3==0:
                            wall_box('StoneWindowReveals','ConcreteAsh',u+sign*(opening_w*.5+.05),
                                     (bottom+opening_top)*.5,.12,opening_top-bottom,
                                     thick+.16,.025)

                    # A few remnant frames/shutters, with most apertures genuinely open.
                    if floor==0 and (col+index+side)%4==0:
                        for rail in range(5):
                            author.batch(parent,'BrokenShopShutters','RustDark').beam(
                                at(u-opening_w*.45,bottom+.18+rail*.16,.10),
                                at(u+opening_w*.42,bottom+.20+rail*.16,.10),.09,.065)
                        author.batch(parent,'ShopSignFrame','RustOrange').beam(
                            at(u-pitch*.45,base+story-.12,.65),
                            at(u+pitch*.45,base+story-.12,.65),.18,.14)

                    # Shattered upper wall tops have full thickness and exposed edges.
                    if floor==floors-2 or not alive(col,floor+1):
                        wall_box('CrumbledRoofEdge','ConcreteSoot',u,base+story+.19,
                                 pitch*rng.uniform(.26,.65),rng.uniform(.25,.7),thick*.72)
                        for rod in range(2):
                            start=at(u+rng.uniform(-pitch*.3,pitch*.3),base+story+.12)
                            end=(start[0]+rng.uniform(-.4,.4),start[1]+rng.uniform(-.4,.4),
                                 start[2]+rng.uniform(.7,1.9))
                            author.batch(parent,'ExposedRebar','RustDark').beam(start,end,.045,.045)

                    # Broken retro iron balconies on the street-facing walls.
                    street_face=(center[0]<0 and side==1) or (center[0]>0 and side==3)
                    if street_face and 0<floor<4 and col%3==1:
                        level=base+.18
                        wall_box('BalconySlabs','ConcreteSoot',u,level,opening_w+.7,.19,1.50,1.04)
                        for height in (.46,1.03):
                            author.batch(parent,'IronBalconyRails','RustDark').beam(
                                at(u-opening_w*.6,level+height,1.77),
                                at(u+opening_w*.6*(.82 if (floor+col)%2 else 1),level+height+.06,1.77),
                                .065,.065)
                        for post in range(5):
                            if post==3 and (floor+col)%2:continue
                            q=u-opening_w*.6+post*opening_w*.30
                            author.batch(parent,'IronBalconyRails','RustDark').beam(
                                at(q,level,1.77),at(q,level+1.04,1.77),.05,.05)
                        balcony_count+=1

                # Layered, partly missing projecting cornices establish heavy mass.
                if floor%2==1 or floor==floors-1:
                    for col in range(count):
                        if not alive(col,floor):continue
                        u=-span*.5+(col+.5)*pitch
                        for step in range(2):
                            wall_box('LayeredCornices','ConcreteExposed',u,
                                     base+story-.17+step*.15,pitch-.10,.15,
                                     thick+.14+step*.20,.08+step*.06)
            # Full-height classical pilasters, with broken capitals.
            for col in range(0,count+1,3):
                u=-span*.5+col*pitch
                cap_h=min(h-1,story*(floors-1-(col+index)%2))
                if cap_h<5:continue
                wall_box('FacadePilasters','ConcreteAsh',u,cap_h*.5,.56,cap_h,
                         thick+.40,.12)
                wall_box('PilasterCapitals','ConcreteExposed',u,cap_h,.92,.33,
                         thick+.68,.20)
            # A cracked, leaning surviving wall wing and a fallen floor fragment.
            if side==index%4:
                u=span*.19
                solid_poly('JaggedSurvivingWall',main_mat,
                           [(u-1.8,0),(u+1.8,0),(u+1.5,story*2.7),
                            (u+.1,story*3.3),(u-.35,story*2.4),(u-1.8,story*3.0)],
                           thick,.18,lean=.045)
                a=at(u-2.5,story*.55,2.2)
                author.batch(parent,'CollapsedSlabWings','ConcreteSoot').box(
                    a,(5.8,4.2,.35),(28 if side%2==0 else 8,18,side*24))

        buildings.append({'name':name,'position':[center[0],center[1],.12],
                          'footprint':[w,d],'height':h,'storeys':floors})

    author.flush()
    bounds=UsdGeom.BBoxCache(0,[UsdGeom.Tokens.default_]).ComputeWorldBound(root_prim).ComputeAlignedRange()
    return {'root':root,'origin':list(origin),'building_count':len(buildings),
            'buildings':buildings,'actual_window_openings':opening_count,
            'arched_openings':arch_count,'iron_balconies':balcony_count,
            'mesh_count':author.mesh_count,'face_count':author.face_count,
            'point_count':author.point_count,'materials':list(author.materials),
            'world_bounds':{'min':list(bounds.GetMin()),'max':list(bounds.GetMax())},
            'notes':'Independent thick masonry architecture; no old Destruction geometry, lights, cameras or global settings changed.'}
