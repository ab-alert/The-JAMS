"""Author independent building failures over the Seattle Cesium footage."""
import math
import random
from dataclasses import dataclass

from pxr import Gf, Sdf, Usd, UsdGeom, Vt

from build_seattle_cesium_collapse import CUT_FRAME, FRAMES, GROUND, elevation, motion_frames, show_mesh
from build_seattle_cesium_quake import ASSETS, SHOT, _Mesh, _material
from seattle_quake_motion import FPS, ROOT, smooth


SCENE = ROOT/'Seattle_Cesium_District_Collapse.usda'
LAYER = ASSETS/'Seattle_District_Collapse.usdc'
ROOFTOP = SHOT+'/Cameras/Rooftop/BroadStreet'
DISTRICT = SHOT+'/DistrictCollapse'
TILES = '/Google_Photorealistic_3D_Tiles'


@dataclass(frozen=True)
class Building:
    name: str
    xy: tuple
    size: tuple
    floors: int
    angle: float
    style: str
    mode: str
    earliest: float
    heading: tuple

    @property
    def inside_fault(self):
        return self.mode == 'fault'

    @property
    def ground(self):
        return elevation(*self.xy)


BUILDINGS = (
    Building('SeattleCenterBrick', (23.,-57.), (15.,13.), 7, -9., 'Brick', 'fault', 6.45, (.68,-.74)),
    Building('BroadStreetFlats', (42.,-68.), (15.,16.), 8, 9., 'Limestone', 'fault', 7.38, (.51,-.86)),
    Building('WesternMasonry', (-74.,-73.), (21.,17.), 12, -11., 'Brick', 'fault', 9.28, (.34,-.94)),
    Building('SouthTerraces', (60.,-174.), (27.,22.), 10, 26., 'Limestone', 'stack', 10.28, (.55,.83)),
    Building('EastOffices', (118.,-129.), (24.,21.), 13, -10., 'Glazing', 'hinge', 11.08, (.27,.96)),
    Building('WestApartments', (-10.,-120.), (23.,19.), 9, -13., 'Brick', 'stack', 11.88, (.69,.72)),
    Building('EastApartments', (179.,-139.), (25.,21.), 10, -12., 'Limestone', 'stack', 12.66, (-.31,.95)),
    Building('EasternAnnex', (213.,-103.), (18.,13.), 11, 5., 'Glazing', 'fault', 13.62, (-.96,.28)),
)


def failure_time(building, frames):
    first = round(building.earliest*FPS)
    # Local failure is seeded at a stronger jolt after the wave reaches that block.
    def intensity(frame):
        _, _, acceleration, strength = frames[frame]
        return strength*.6 + math.hypot(*acceleration[:2])*.008
    return max(range(first, first+9), key=intensity)/FPS


def impact_time(building, start):
    return start+{'fault':.78, 'stack':.85, 'hinge':1.18}[building.mode]


def looks(stage):
    colors = {
        'Brick':(.27,.175,.126), 'BrickShade':(.19,.124,.092),
        'Limestone':(.46,.413,.344), 'LimestoneShade':(.36,.32,.263),
        'Glazing':(.13,.25,.28), 'GlazingShade':(.087,.142,.166),
        'Sill':(.47,.433,.385), 'Slab':(.30,.28,.249), 'Rock':(.21,.176,.142),
        'Steel':(.093,.109,.122), 'Roof':(.15,.152,.147),
        'Pane':(.093,.163,.176), 'DimPane':(.047,.076,.083), 'LitPane':(.29,.212,.145),
    }
    return {key:_material(stage,DISTRICT+'/Looks/'+key,rgb,
                         .31 if key in ('Glazing','GlazingShade','Pane','DimPane') else .78,
                         .28 if key in ('Steel','Glazing') else .0)
            for key,rgb in colors.items()}


def clip_footprint(stage, building, path):
    # Replace the photogrammetry under the synthetic lot and cap it with a fitted pad.
    if building.inside_fault:
        return None
    x,y = building.xy
    w,d = building.size
    angle = math.radians(building.angle)
    w,d = w/2+.20,d/2+.20
    points = [(x+u*math.cos(angle)-v*math.sin(angle),
               y+u*math.sin(angle)+v*math.cos(angle),building.ground)
              for u,v in ((-w,-d),(w,-d),(w,d),(-w,d))]
    curve = UsdGeom.BasisCurves.Define(stage,path)
    curve.CreateTypeAttr('linear')
    curve.CreateWrapAttr('periodic')
    curve.CreateCurveVertexCountsAttr([4])
    curve.CreateWidthsAttr([0.])
    curve.CreatePointsAttr([Gf.Vec3f(*point) for point in points])
    curve.MakeInvisible()
    curve.GetPrim().AddAppliedSchema('CesiumGlobeAnchorSchemaAPI')
    curve.GetPrim().CreateRelationship('cesium:georeferenceBinding',custom=False).SetTargets(['/CesiumGeoreference'])
    return curve.GetPath()


def facade_section(stage, path, building, story, count, mats, rng):
    w,d = building.size
    story_height = 3.45 if building.style == 'Limestone' else 3.66
    total_height = story_height*count
    style = building.style
    trim = 'Steel' if style == 'Glazing' else 'Sill'
    frame = {name:_Mesh() for name in ('Slab','Steel','Sill','Roof','Pane','DimPane','LitPane',style,style+'Shade')}
    for floor in range(count):
        z = floor*story_height
        frame['Slab'].box((0.,0.,z+.20),(w*.99,d*.99,.40))
        for line, length, edge in ((0,w,d*.5),(1,d,w*.5)):
            bay_count = max(4,round(length/(2.20 if style == 'Glazing' else 2.62)))
            pitch = length/bay_count
            pier = .18 if style == 'Glazing' else pitch*.40
            for side in (-1,1):
                def panel(u,v,h,du,dv,dh,material):
                    center = (u,v,h) if line==0 else (v,u,h)
                    frame[material].box(center,(du,dv,dh) if line==0 else (dv,du,dh))
                belt = .62 if style == 'Glazing' else 1.05
                panel(0.,side*(edge-.18),z+belt/2,length,.44,belt,style+'Shade')
                panel(0.,side*edge,z+belt+.07,length,.29,.14,trim)
                for bay in range(bay_count):
                    u = -length/2+pitch*(bay+.5)
                    h = story_height-belt-.27
                    choice = rng.random()
                    glass = 'DimPane' if choice<.22 else 'LitPane' if choice>.93 else 'Pane'
                    panel(u,side*(edge-.23),z+belt+.14+h/2,pitch-pier*.87,.13,h,glass)
                    panel(u-pitch*.5,side*(edge-.12),z+story_height/2,pier,.49,story_height,style)
                    if style != 'Glazing':
                        panel(u,side*(edge+.08),z+belt+.02,pitch-pier*.72,.30,.18,'Sill')
        for dx in (-1,1):
            for dy in (-1,1):
                frame['Steel'].box((dx*w*.23,dy*d*.24,z+story_height/2),(.43,.43,story_height))
    if story+count == building.floors:
        top = total_height
        frame['Roof'].box((0.,0.,top),(w*1.02,d*1.02,.53))
        for k in (-1,1):
            frame[trim].box((k*w*.5,0,top+.43),(.31,d,.88))
            frame[trim].box((0,k*d*.5,top+.43),(w,.31,.88))
        for k in range(3):
            frame['Steel'].box(((k-1)*w*.16,(-1)**k*d*.16,top+.70),(w*.10,d*.15,1.18))
        frame['Roof'].box((-w*.31,d*.27,top+1.3),(w*.18,d*.25,2.6))
    for key,mesh in frame.items():
        if mesh.points:
            show_mesh(stage,path+'/'+key,mesh,mats[key])
    return story_height


def animate_sections(stage, building, start, frames, mats, rng):
    path = DISTRICT+'/Buildings/'+building.name
    root = UsdGeom.Xform.Define(stage,path)
    root.AddTranslateOp().Set(Gf.Vec3d(*building.xy,building.ground))
    root.GetPrim().CreateAttribute('quake:failureSeconds',Sdf.ValueTypeNames.Double).Set(start)
    root.GetPrim().CreateAttribute('quake:impactSeconds',Sdf.ValueTypeNames.Double).Set(impact_time(building,start))
    root.GetPrim().CreateAttribute('quake:failureStyle',Sdf.ValueTypeNames.Token).Set(building.mode)
    foundation = _Mesh()
    w,d = building.size
    pad_depth = 3. if building.inside_fault else 9.
    foundation.box((0.,0.,.12-pad_depth*.5),(w*1.017,d*1.017,pad_depth))
    foundation_path = path+'/Foundation'
    support = UsdGeom.Xform.Define(stage,foundation_path)
    pad = support.AddTranslateOp()
    support.AddRotateZOp().Set(building.angle)
    show_mesh(stage,foundation_path+'/Concrete',foundation,mats['Slab'])
    if building.inside_fault:
        for frame,(t,_,_,_) in enumerate(frames):
            pad.Set(Gf.Vec3d(0,0,-min(50.,4.905*max(0.,t-start-.21)**2)),frame)
    else:
        pad.Set(Gf.Vec3d(0))

    direction = Gf.Vec3d(*building.heading,0.).GetNormalized()
    axis = Gf.Cross(Gf.Vec3d(0,0,1),direction)
    story = 0
    lower = building.floors//3
    middle = (building.floors-lower)//2
    for index, count in enumerate((lower,middle,building.floors-lower-middle)):
        segment_path = path+f'/Section_{index+1}'
        seg = UsdGeom.Xform.Define(stage,segment_path)
        translate = seg.AddTranslateOp()
        tilt = seg.AddOrientOp(UsdGeom.XformOp.PrecisionDouble)
        seg.AddRotateZOp().Set(building.angle)
        compression = seg.AddScaleOp()
        unit = facade_section(stage,segment_path,building,story,count,mats,rng)
        base = story*unit
        mass_delay = index*.16
        for frame,(t,_,accel,strength) in enumerate(frames):
            age = max(0.,t-start)
            released = max(0.,age-mass_delay)
            noise = strength*(1.-smooth(0.,.52,age))*(.42*math.sin(t*31.+index)+.055*accel[0])
            common = min(1.0,.27*age**2+.06*age)
            lift, shift, shrink = 0.,0.,1.
            if building.mode=='fault':
                lean = common*(58.+index*7.)
                shift = min(19.,age**2*(3.0+.9*index))
                lift = -min(73.,4.905*max(0.,age-.21)**2*(1.+.11*index))
                lift -= min(base*.28,1.8*released**2)
            elif building.mode=='hinge':
                lean = min(72.,(24.+8.*index)*released**2)
                shift = min(10.,(1.8+.75*index)*released**2)
                lift = -min(base*.94,4.905*released**2)
                shrink = 1.-.78*smooth(.9,2.0,released)
            else:
                lean = min(15.,(9.+4.*index)*released**2)
                shift = min(4.0,(.58+index*.45)*released**2)
                lift = -min(base*.93,4.905*released**2)
                shrink = 1.-.87*smooth(.53,1.59,released)
            # Move stacked pieces around a common centerline before their own breakup.
            centerline = Gf.Vec3d(0.,0.,base) if building.mode=='stack' else Gf.Rotation(axis,common*44.).TransformDir(Gf.Vec3d(0.,0.,base))
            translate.Set(centerline+direction*shift+Gf.Vec3d(0.,0.,lift),frame)
            tilt.Set(Gf.Rotation(axis,lean+noise).GetQuat(),frame)
            compression.Set(Gf.Vec3f(1.,1.,shrink),frame)
        story += count


def debris(stage, frames, mats, schedule):
    path = DISTRICT+'/FallingMasonry'
    scatter = UsdGeom.PointInstancer.Define(stage,path)
    rng = random.Random(8001)
    prototypes = []
    for index,key in enumerate(('Rock','Slab','Brick','Steel')):
        rock = _Mesh()
        rock.add([(-.6,-.42,-.21),(.56,-.36,-.34),(.68,.31,-.27),(-.61,.52,-.21),
                  (-.44,-.37,.23),(.51,-.29,.38),(.38,.42,.31),(-.31,.34,.45)],
                 [(3,2,1,0),(4,5,6),(4,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
        prototype = path+f'/Prototypes/Rubble_{index}'
        show_mesh(stage,prototype,rock,mats[key])
        prototypes.append(prototype)
    pieces = []
    for b,start in schedule:
        for i in range(38):
            x,y = b.xy
            w,d = b.size
            scale = rng.uniform(.28,1.35)*(1.7 if i%9==0 else 1.)
            pieces.append((x+rng.uniform(-w*.48,w*.48),y+rng.uniform(-d*.48,d*.48),
                           b.ground+rng.uniform(2.,b.floors*3.03),b.ground if not b.inside_fault else -50.,
                           start+rng.uniform(.17,1.22),b.heading[0]*3.+rng.uniform(-4.,4.),
                           b.heading[1]*3.+rng.uniform(-4.,4.),rng.uniform(.4,3.2),
                           rng.uniform(72.,208.),scale,i%4))
    scatter.CreatePrototypesRel().SetTargets(prototypes)
    scatter.CreateProtoIndicesAttr([p[-1] for p in pieces])
    scatter.CreateIdsAttr(list(range(len(pieces))))
    scatter.CreateScalesAttr([Gf.Vec3f(p[-2],p[-2]*.7,p[-2]*.62) for p in pieces])
    scatter.CreateExtentAttr([Gf.Vec3f(-150,-220,-60),Gf.Vec3f(286,-20,100)])
    position = scatter.CreatePositionsAttr()
    rotations = scatter.CreateOrientationsAttr()
    hidden = scatter.CreateInvisibleIdsAttr()
    for frame,(t,_,_,_) in enumerate(frames):
        points,quats,invisible = [],[],[]
        for i,(x,y,z,floor,birth,vx,vy,vz,spin,scale,_) in enumerate(pieces):
            age = max(0.,t-birth)
            hit = (vz+math.sqrt(vz*vz+19.62*(z-floor-.2*scale)))/9.81
            if age==0.:
                invisible.append(i)
            travel = min(age,hit) + .19*(1.-math.exp(-2.6*max(0.,age-hit)))
            bounce_t = min(.42,max(0.,age-hit))
            height = z+vz*age-4.905*age**2 if age<hit else floor+.2*scale+4.905*bounce_t*(.42-bounce_t)
            points.append(Gf.Vec3f(x+travel*vx,y+travel*vy,height))
            q = Gf.Rotation(Gf.Vec3d(.6,.8,1.),spin*(travel+i*.03)).GetQuat()
            quats.append(Gf.Quath(q.GetReal(),Gf.Vec3h(*q.GetImaginary())))
        position.Set(Vt.Vec3fArray(points),frame)
        rotations.Set(Vt.QuathArray(quats),frame)
        hidden.Set(Vt.Int64Array(invisible),frame)


def continuity(stage):
    stage.GetRootLayer().subLayerPaths=[str(ROOT/'Seattle_Cesium_Rooftop_Cinematic.usda')]
    roof = UsdGeom.Xform.Define(stage,SHOT+'/RooftopForeground')
    visibility = roof.CreateVisibilityAttr()
    visibility.Set('invisible',0)
    visibility.Set('inherited',CUT_FRAME)
    # Preserve the street take's outdoor lighting until the roof cut.
    base = Usd.Stage.Open(str(ROOT/'Seattle_Cesium_Collapse.usda'))
    for name,attr_names in (('CloudSky',('intensity','color')),('Sun',('intensity',))):
        path = SHOT+'/Lighting/'+name
        for name_attr in attr_names:
            source = base.GetPrimAtPath(path).GetAttribute('inputs:'+name_attr)
            attr = stage.GetPrimAtPath(path).GetAttribute('inputs:'+name_attr)
            samples = [source.Get(f) if f<CUT_FRAME else attr.Get(f) for f in range(FRAMES)]
            for f,value in enumerate(samples):
                attr.Set(value,f)
    stage.GetRootLayer().subLayerPaths=[]


def main():
    layer = Usd.Stage.CreateInMemory()
    frames = motion_frames()
    rng = random.Random(1916)
    material = looks(layer)
    schedule = [(building,failure_time(building,frames)) for building in BUILDINGS]
    polygons = [Sdf.Path('/CesiumCartographicPolygons/StreetCut')]
    for building,start in schedule:
        points = clip_footprint(layer,building,'/CesiumCartographicPolygons/'+building.name)
        if points is not None:
            polygons.append(points)
        animate_sections(layer,building,start,frames,material,rng)
        print(f'{building.name}: {start:.2f}s to impact at {impact_time(building,start):.2f}s')
    overlay = layer.OverridePrim(TILES+'/StreetExcavation')
    overlay.CreateRelationship('cesium:cartographicPolygonBinding',custom=False).SetTargets(polygons)
    debris(layer,frames,material,schedule)
    continuity(layer)
    if not layer.GetRootLayer().Export(str(LAYER)):
        raise RuntimeError('Could not save the district animation layer')
    root = Usd.Stage.CreateInMemory()
    usd = root.GetRootLayer()
    usd.subLayerPaths=['assets/seattle/'+LAYER.name,'Seattle_Cesium_Rooftop_Cinematic.usda']
    usd.defaultPrim=SHOT.lstrip('/')
    root.SetStartTimeCode(0)
    root.SetEndTimeCode(FRAMES-1)
    root.SetTimeCodesPerSecond(FPS)
    root.SetFramesPerSecond(FPS)
    UsdGeom.SetStageUpAxis(root,UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(root,1.)
    usd.customLayerData={'preferredCamera':GROUND,'overviewCamera':ROOFTOP,
                         'shotStartFrame':24,'cameraCutFrame':CUT_FRAME,
                         'districtBuildings':len(BUILDINGS)}
    if not usd.Export(str(SCENE)):
        raise RuntimeError('Could not save the Composer stage')
    print(SCENE)


if __name__=='__main__':
    main()
