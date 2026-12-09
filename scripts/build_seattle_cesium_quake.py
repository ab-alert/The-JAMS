"""Author one street-level Cesium shot with an editable seismic event."""
from pathlib import Path
import math
import random
import sys

from pxr import Gf, Sdf, Usd, UsdGeom, UsdLux, UsdShade, Vt

from seattle_quake_motion import ROOT, FPS, FRAME_COUNT, QUAKE_START, motion, smooth

ASSETS = ROOT / 'assets' / 'seattle'
sys.path.insert(0, str(ASSETS))
from seattle_landmarks import _Mesh, _material

STAGE = ROOT / 'Seattle_Cesium_FirstPerson_Quake.usda'
SHOT = '/SeattleQuake'
CAMERA = SHOT + '/Cameras/WalkerEyes'
TILES = '/Google_Photorealistic_3D_Tiles'
GEOREFERENCE = '/CesiumGeoreference'
SERVER = '/CesiumServers/IonOfficial'
CENTER = Gf.Vec2d(27.5, -74.5)
FORWARD = Gf.Vec2d(-.39, .921).GetNormalized()
RIGHT = Gf.Vec2d(FORWARD[1], -FORWARD[0])


def world(u, v, z=0.):
    p = CENTER + u*RIGHT + v*FORWARD
    return p[0], p[1], 16.34 - .025*u + .014*v + z


def add_attr(prim, name, kind, value):
    return prim.CreateAttribute(name, kind, custom=False).Set(value)


def cesium(stage, boundary, point_to_world=world):
    geo = stage.DefinePrim(GEOREFERENCE, 'CesiumGeoreferencePrim')
    for key, value in (('latitude',47.6205), ('longitude',-122.3493), ('height',0.)):
        add_attr(geo,'cesium:georeferenceOrigin:'+key,Sdf.ValueTypeNames.Double,value)
    data = stage.DefinePrim('/Cesium','CesiumDataPrim')
    data.CreateRelationship('cesium:selectedIonServer',custom=False).SetTargets([SERVER])
    server = stage.DefinePrim(SERVER,'CesiumIonServerPrim')
    add_attr(server,'cesium:displayName',Sdf.ValueTypeNames.String,'ion.cesium.com')
    add_attr(server,'cesium:ionServerApiUrl',Sdf.ValueTypeNames.String,'https://api.cesium.com/')
    add_attr(server,'cesium:ionServerUrl',Sdf.ValueTypeNames.String,'https://ion.cesium.com/')
    add_attr(server,'cesium:ionServerApplicationId',Sdf.ValueTypeNames.Int64,413)
    tile = stage.DefinePrim(TILES, 'CesiumTilesetPrim')
    tile.CreateRelationship('cesium:georeferenceBinding',custom=False).SetTargets([GEOREFERENCE])
    tile.CreateRelationship('cesium:ionServerBinding',custom=False).SetTargets([SERVER])
    add_attr(tile,'cesium:sourceType',Sdf.ValueTypeNames.Token,'ion')
    add_attr(tile,'cesium:ionAssetId',Sdf.ValueTypeNames.Int64,2275207)
    add_attr(tile,'cesium:showCreditsOnScreen',Sdf.ValueTypeNames.Bool,True)
    add_attr(tile,'cesium:maximumScreenSpaceError',Sdf.ValueTypeNames.Float,10.)
    add_attr(tile,'cesium:maximumSimultaneousTileLoads',Sdf.ValueTypeNames.UInt,32)
    add_attr(tile,'cesium:preloadSiblings',Sdf.ValueTypeNames.Bool,False)
    add_attr(tile,'cesium:enforceCulledScreenSpaceError',Sdf.ValueTypeNames.Bool,False)
    add_attr(tile,'cesium:maximumCachedBytes',Sdf.ValueTypeNames.UInt64,268435456)

    cut = UsdGeom.BasisCurves.Define(stage,'/CesiumCartographicPolygons/StreetCut')
    cut.GetPrim().AddAppliedSchema('CesiumGlobeAnchorSchemaAPI')
    cut.CreateTypeAttr('linear')
    cut.CreateWrapAttr('periodic')
    cut.CreateCurveVertexCountsAttr([len(boundary)])
    cut.CreateWidthsAttr([0.])
    cut.SetWidthsInterpolation(UsdGeom.Tokens.constant)
    cut.CreatePointsAttr([Gf.Vec3f(*point_to_world(u,v)) for u,v in boundary])
    cut.GetPrim().CreateRelationship('cesium:georeferenceBinding',custom=False).SetTargets([GEOREFERENCE])
    UsdGeom.Imageable(cut).MakeInvisible()
    overlay = stage.DefinePrim(TILES+'/StreetExcavation','CesiumPolygonRasterOverlayPrim')
    overlay.CreateRelationship('cesium:cartographicPolygonBinding',custom=False).SetTargets([cut.GetPath()])
    add_attr(overlay,'cesium:overlayRenderMethod',Sdf.ValueTypeNames.Token,'clip')
    add_attr(overlay,'cesium:maximumTextureSize',Sdf.ValueTypeNames.Int,1024)
    add_attr(overlay,'cesium:maximumScreenSpaceError',Sdf.ValueTypeNames.Float,1.25)
    tile.CreateRelationship('cesium:rasterOverlayBinding',custom=False).SetTargets([overlay.GetPath()])


def prism(mesh, ring, thickness):
    top = list(ring)
    bottom = [(x,y,z-thickness) for x,y,z in ring]
    n = len(top)
    mesh.add(top+bottom, [tuple(range(n)), tuple(range(n*2-1,n-1,-1))]
             + [(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)])


def excavation(stage, states, rms_state):
    route = SHOT+'/Earthquake'
    colors = {'Asphalt':(.43,.41,.364), 'Concrete':(.24,.215,.185),
              'Stratum':(.112,.086,.067), 'Deep':(.032,.025,.021),
              'Paint':(.56,.53,.46), 'Steel':(.10,.114,.112), 'Amber':(.7,.37,.095)}
    look = {name:_material(stage,SHOT+'/Looks/'+name,c,.82,.42 if name=='Steel' else 0.)
            for name,c in colors.items()}
    rng = random.Random(573)
    width = [-6.15,-4.80,-3.35,-1.80,-.30,1.10,2.65,4.25,6.15]
    jagged = [0.10,-.87,.27,-.56,.20,-.64,.31,-.34,.55]
    near_v, far_v = -2.12, 2.55
    boundary = [(width[0]+.33,near_v+.26),(width[-1]-.34,near_v+.26),
                (width[-1]-.34,far_v-.26),(width[0]+.33,far_v-.26)]
    cesium(stage,boundary)

    rock, bottom = _Mesh(), _Mesh()
    bottom.box(world(0.,.1,-6.6),(12.55,7.3,.5))
    for side in (-1,1):
        v = near_v+.13 if side<0 else far_v-.13
        for i,(left,right) in enumerate(zip(width,width[1:])):
            a,b = world(left,v,-.09),world(right,v,-.09)
            for depth in (.0,1.0,2.55,4.40):
                points=[(a[0],a[1],a[2]-depth),(b[0],b[1],b[2]-depth),
                        (b[0]+rng.uniform(-.25,.25),b[1]-side*.38,b[2]-depth-2.05),
                        (a[0]+rng.uniform(-.25,.25),a[1]-side*.38,a[2]-depth-1.90)]
                (rock if depth<3 else bottom).add(points,[(0,1,2),(0,2,3)])
    rock.write(stage,route+'/ExposedConcrete',look['Stratum'])
    bottom.write(stage,route+'/FaultFloor',look['Deep'])
    for path in ('ExposedConcrete','FaultFloor'):
        stage.GetPrimAtPath(route+'/'+path).GetAttribute('doubleSided').Set(True)

    pieces = []
    for i,(a,b) in enumerate(zip(width,width[1:])):
        pivot_u = (a+b)/2.
        for side in (-1,1):
            name = f'Plate_{i:02d}_{"Near" if side<0 else "Far"}'
            part = UsdGeom.Xform.Define(stage,route+'/RoadSlabs/'+name)
            rim = near_v if side<0 else far_v
            pivot_v = (rim+(jagged[i]+jagged[i+1])/2)*.5
            pivot = world(pivot_u,pivot_v,.05)
            ring = [(a,rim),(b,rim),(b,jagged[i+1]),(a,jagged[i])]
            if side>0:
                ring.reverse()
            surface = _Mesh()
            prism(surface, [tuple(Gf.Vec3d(*world(u,v,.05))-Gf.Vec3d(*pivot)) for u,v in ring], .22)
            surface.write(stage,str(part.GetPath())+'/Asphalt',look['Asphalt'])
            if i in (0,1,2,3,5,6,7) and side>0:
                stripe = _Mesh()
                pts = [(a+.10,.72),(a+.31,.72),(a+.31,2.23),(a+.10,2.23)]
                stripe.add([tuple(Gf.Vec3d(*world(u,v,.057))-Gf.Vec3d(*pivot)) for u,v in pts], [(0,1,2,3)])
                stripe.write(stage,str(part.GetPath())+'/CrosswalkPaint',look['Paint'])
            translate = part.AddTranslateOp()
            rotate = part.AddRotateXYZOp()
            delay = .055*i + (.24 if side>0 else 0.) + rng.uniform(0,.11)
            pieces.append((translate,rotate,pivot,delay,side,rng.uniform(.82,1.15),rng.uniform(-18,18)))

    cumulative = 0.
    released = None
    for f, (t,_,_,level) in enumerate(states):
        cumulative += max(0.,level-.13)/FPS
        if released is None and cumulative > .24:
            released=t
        rms_state.Set(cumulative,f)
    if released is None:
        raise ValueError('USGS record did not cross the artistic fracture threshold.')

    for translate,rotate,pivot,delay,side,factor,yaw in pieces:
        for f,(t,_,_,level) in enumerate(states):
            elapsed = max(0.,t-released-delay)
            slide = smooth(0.,.86,elapsed)*factor
            fall = min(6.1*factor, 4.905*elapsed**2)
            roll = smooth(0.,1.18,elapsed)
            quiver = (1-roll)*level*math.sin(t*38+delay*30)
            p = Gf.Vec3d(*pivot)+Gf.Vec3d(FORWARD[0],FORWARD[1],0)*(-side*slide*.37)
            translate.Set(p+Gf.Vec3d(0,0,-fall+.035*quiver),f)
            rotate.Set(Gf.Vec3f(side*(58*roll+2.5*quiver),-21*roll,yaw*roll),f)

    pole = UsdGeom.Xform.Define(stage,route+'/FallingStreetlight')
    pole_translate = pole.AddTranslateOp()
    pole_translate.Set(Gf.Vec3d(*world(5.55,3.5)))
    axis = pole.AddRotateXYZOp()
    metal = _Mesh()
    metal.lathe([(.23,0),(.23,.18),(.12,.4),(.087,5.4),(.066,6.2)],segments=14)
    metal.tube([(0,0,5.95),(-.30,-.04,6.32),(-1.13,-.18,6.46),(-1.64,-.29,6.45)],
               [.065,.052,.043,.038],10)
    metal.box((-1.55,-.27,6.43),(.45,.25,.13))
    metal.write(stage,str(pole.GetPath())+'/Metal',look['Steel'])
    housing = _Mesh()
    housing.box((-1.54,-.27,6.35),(.36,.21,.04))
    light = UsdShade.Shader.Get(stage,SHOT+'/Looks/Amber/Surface').CreateInput('emissiveColor',Sdf.ValueTypeNames.Color3f)
    housing.write(stage,str(pole.GetPath())+'/Lamp',look['Amber'])
    for f,(t,_,_,level) in enumerate(states):
        fall = smooth(released+.65,released+2.06,t)
        axis.Set(Gf.Vec3f(-16*fall, -86*fall+1.4*level*math.sin(t*29), -14*fall),f)
        stutter = (.40+.63*(math.sin(t*48)>-.17)) if t>QUAKE_START else 1.
        active = (1.-smooth(released+.7,released+1.35,t))*stutter
        light.Set(Gf.Vec3f(.86,.37,.09)*active,f)

    debris = UsdGeom.PointInstancer.Define(stage,route+'/BallisticDebris')
    for i in range(3):
        chip = _Mesh()
        chip.add([(-.42,-.52,-.25),(.47,-.39,-.21),(.54,.21,-.30),(.11,.55,-.16),(-.57,.22,-.33),
                  (-.22,-.06,.61),(.28,.13,.30)],
                 [(4,3,2,1,0),(0,1,5),(1,2,6,5),(2,3,6),(3,4,5,6),(4,0,5)])
        chip.write(stage,str(debris.GetPath())+f'/Stone_{i}',look['Concrete' if i<=1 else 'Asphalt'])
    n = 145
    debris.CreatePrototypesRel().SetTargets([debris.GetPath().AppendChild(f'Stone_{i}') for i in range(3)])
    debris.CreateIdsAttr(list(range(n)))
    debris.CreateProtoIndicesAttr([i%3 for i in range(n)])
    seeds=[(rng.uniform(-5.5,5.5),rng.uniform(-1.5,1.5),rng.uniform(.03,1.6),
            rng.uniform(-2.8,2.8),rng.uniform(-2.1,2.1),rng.uniform(1.5,5.5),rng.uniform(.035,.32),
            Gf.Vec3d(rng.uniform(-1,1),rng.uniform(-1,1),rng.uniform(-1,1)).GetNormalized()) for _ in range(n)]
    debris.CreateScalesAttr([Gf.Vec3f(size*1.25,size,size*.64) for *_, size, axis in seeds])
    positions=debris.CreatePositionsAttr()
    orientations=debris.CreateOrientationsAttr()
    invisible=debris.CreateInvisibleIdsAttr()
    a,b=world(-13,-11,-12),world(13,11,4)
    debris.CreateExtentAttr([Gf.Vec3f(min(a[0],b[0])-11,min(a[1],b[1])-11,a[2]),
                             Gf.Vec3f(max(a[0],b[0])+11,max(a[1],b[1])+11,b[2])])
    for f,(t,_,_,_) in enumerate(states):
        xyz,rot,mask=[],[],[]
        for i,(u,v,delay,du,dv,up,size,axis) in enumerate(seeds):
            d = max(0.,t-released-delay)
            z = up*d-4.905*d*d
            if d==0. or z<-6.2 or (z<.025 and abs(v+dv*d)>2.6):
                mask.append(i)
            xyz.append(Gf.Vec3f(*world(u+du*d,v+dv*d,z+.13)))
            q=Gf.Rotation(axis,(160.+i%14*18)*d).GetQuat()
            rot.append(Gf.Quath(q.GetReal(),Gf.Vec3h(*q.GetImaginary())))
        positions.Set(Vt.Vec3fArray(xyz),f)
        orientations.Set(Vt.QuathArray(rot),f)
        invisible.Set(Vt.Int64Array(mask),f)
    return released


def animate(stage):
    states = list(motion())
    stage.SetDefaultPrim(UsdGeom.Xform.Define(stage,SHOT).GetPrim())
    data=UsdGeom.Xform.Define(stage,SHOT+'/USGS_Motion').GetPrim()
    data.SetDocumentation('USGS station 7027 Seattle Fire Station 28, 2001 Nisqually. Artistic transfer of the recorded accelerogram to screen motion and fracture timing.')
    seconds=data.CreateAttribute('quake:recordSeconds',Sdf.ValueTypeNames.Float)
    raw=data.CreateAttribute('quake:accelerationCmPerSecondSquared',Sdf.ValueTypeNames.Float3)
    strength=data.CreateAttribute('quake:shakingStrength',Sdf.ValueTypeNames.Float)
    cumulative=data.CreateAttribute('quake:accumulatedShaking',Sdf.ValueTypeNames.Float)
    darkness=data.CreateAttribute('look:stormProgress',Sdf.ValueTypeNames.Float)
    release=excavation(stage,states,cumulative)
    data.CreateAttribute('quake:fractureStartsAt',Sdf.ValueTypeNames.Float).Set(release)

    camera=UsdGeom.Camera.Define(stage,CAMERA)
    camera.CreateClippingRangeAttr(Gf.Vec2f(.10,1000))
    camera.CreateHorizontalApertureAttr(36)
    camera.CreateVerticalApertureAttr(20.25)
    camera.CreateFocalLengthAttr(13.6)
    op=camera.AddTransformOp()
    sky=UsdLux.DomeLight.Define(stage,SHOT+'/Lighting/CloudSky')
    sky.CreateTextureFileAttr(Sdf.AssetPath('assets/seattle/Assets/wasteland_sky.png'))
    sky.CreateTextureFormatAttr('latlong')
    sky.OrientToStageUpAxis()
    heading=UsdGeom.Xformable(sky).AddRotateZOp(opSuffix='cloudDrift')
    sky_color=sky.CreateColorAttr()
    sky_intensity=sky.CreateIntensityAttr()
    sun=UsdLux.DistantLight.Define(stage,SHOT+'/Lighting/Sun')
    sun.AddRotateXYZOp().Set(Gf.Vec3f(35,-28,16))
    sun.CreateAngleAttr(13.)
    sun.CreateColorAttr(Gf.Vec3f(1.,.90,.77))
    sunlight=sun.CreateIntensityAttr()

    walk_phase=0.
    traveled=0.
    for f,(t,record,(east,north,up),level) in enumerate(states):
        storm = smooth(2.7,11.3,t)
        seconds.Set(record,f)
        raw.Set(Gf.Vec3f(east,north,up),f)
        strength.Set(level,f)
        darkness.Set(storm,f)
        sky_intensity.Set(1750.-1130.*storm,f)
        sky_color.Set(Gf.Vec3f(1.075-.30*storm,1.08-.19*storm,1.13+.02*storm),f)
        heading.Set(37.+10.5*storm,f)
        sunlight.Set(1800.-1720.*storm,f)

        stumble=smooth(QUAKE_START,QUAKE_START+1.4,t)
        speed=1.37*(1.-.94*stumble)-.40*(smooth(8.40,9.1,t)-smooth(10.3,11.1,t))
        traveled += speed/FPS
        walk_phase += math.tau*1.75/FPS*max(.16,1-stumble)
        gait = 1.-.94*stumble
        sideways=.038*math.sin(walk_phase*.5)*gait
        bob=.035*math.sin(walk_phase)*gait
        recover=smooth(10.65,14.7,t)
        look_down=smooth(QUAKE_START+.25,release+1.0,t)
        crouch=.50*(look_down-.62*recover)
        head_check=-.44*smooth(QUAKE_START,QUAKE_START+.24,t)*(1-smooth(QUAKE_START+.34,QUAKE_START+.9,t))
        p=Gf.Vec3d(*world(sideways,-16.1+traveled,1.67+bob-crouch))
        p+=Gf.Vec3d(east*.0038,north*.0036,up*.0045+head_check*.12)
        yaw = math.atan2(FORWARD[1],FORWARD[0])-.035+(.09*look_down-.09*recover)
        yaw += math.radians(north*.083)+head_check*.13+math.sin(t*18.3)*level*.041
        pitch=math.radians(29.+1.5*math.sin(t*.85)*(1-look_down)-43.0*look_down+47.*recover)
        pitch += math.radians(up*.152)+head_check*.22+.047*math.sin(t*21.5)*level
        direction=Gf.Vec3d(math.cos(yaw)*math.cos(pitch),math.sin(yaw)*math.cos(pitch),math.sin(pitch))
        roll=Gf.Rotation(direction,east*.105+level*(2.3*math.sin(t*16.3))+math.sin(walk_phase*.5)*.36*gait)
        axis=roll.TransformDir(Gf.Vec3d(0,0,1))
        op.Set(Gf.Matrix4d().SetLookAt(p,p+direction,axis).GetInverse(),f)
    return release


def main():
    stage=Usd.Stage.CreateInMemory()
    UsdGeom.SetStageUpAxis(stage,UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage,1.)
    stage.SetStartTimeCode(0)
    stage.SetEndTimeCode(FRAME_COUNT-1)
    stage.SetFramesPerSecond(FPS)
    stage.SetTimeCodesPerSecond(FPS)
    release=animate(stage)
    stage.GetRootLayer().customLayerData={'preferredCamera':CAMERA,
                                        'cesiumAsset':'Google Photorealistic 3D Tiles (2275207)',
                                        'motionSource':'USGS Nisqually 2001, Seattle station 7027',
                                        'area':'Broad Street approaching Seattle Center'}
    stage.GetRootLayer().Export(str(STAGE))
    print(f'Saved {STAGE.name}. Fracture at {release:.2f}s, {FRAME_COUNT} frames.')


if __name__=='__main__':
    main()
