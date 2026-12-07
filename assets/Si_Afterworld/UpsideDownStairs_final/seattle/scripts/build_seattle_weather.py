"""Build an independent, editable pre-collapse city and bake NOAA-controlled weather."""
from pathlib import Path
import json
import math
import random
import sys

from pxr import Gf, Sdf, Usd, UsdGeom, UsdLux, UsdShade, Vt
from seattle_weather import ROOT, FPS, load, states

sys.path.insert(0, str(ROOT/'assets'/'seattle'))
from seattle_landmarks import _Mesh, _material

WORLD = '/SeattleBefore'
STAGE = ROOT/'Seattle_Before_Weather.usda'
ASSET = ROOT/'assets'/'seattle'/'Seattle_Before_Weather.usdc'
CAMERA = WORLD+'/Cameras/WeatherComparison'


def city(stage):
    rng = random.Random(33)
    parts = {}

    def batch(name, color, roughness=.78, metallic=0., emission=None):
        path = f'{WORLD}/Looks/{name}'
        material = _material(stage, path, color, roughness, metallic)
        shader = UsdShade.Shader.Get(stage, path+'/Surface')
        if emission:
            shader.CreateInput('emissiveColor', Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*emission))
        mesh = _Mesh()
        parts[name] = mesh, material, shader
        return mesh

    land = batch('Ground', (.105,.125,.094))
    asphalt = batch('Asphalt', (.08,.088,.094), .84)
    curb = batch('Concrete', (.32,.34,.33))
    white = batch('RoadPaint', (.73,.73,.62), .63)
    amber = batch('LanePaint', (.65,.40,.065), .6)
    white_steel = batch('NeedleSteel', (.73,.78,.77), .37, .19)
    roof = batch('NeedleRoof', (.65,.69,.68), .4, .35)
    glass = batch('NeedleGlass', (.066,.14,.18), .18, .33)
    tower_core = batch('NeedleCore', (.38,.43,.43), .52, .24)
    steel = batch('StreetSteel', (.085,.097,.10), .48, .31)
    warm = batch('ElectricWarm', (.62,.32,.07), .28, 0, (.68,.33,.07))
    blue = batch('ElectricCool', (.23,.46,.58), .31, 0, (.17,.40,.52))
    leaves = [batch('Leaves'+str(i), c) for i,c in enumerate(((.052,.16,.089),(.095,.23,.125),(.18,.23,.097)))]
    cars = [batch('Car'+str(i), c, .27, .28) for i,c in enumerate(((.31,.07,.045),(.045,.16,.24),(.53,.56,.53),(.07,.13,.11),(.52,.38,.09)))]

    land.box((0,0,-1.5),(1200,1550,2.8))
    asphalt.box((0,135,.02),(22,451,.09))
    for y in (95,196,295):
        asphalt.box((0,y,.02),(627,15,.1))
        for x in range(-9,10,2):
            white.box((x,y+9,.091),(.9,3,.025))
        for x in (-11,11):
            white.box((x,y,.091),(3,.26,.02))
    for y in range(41,350,7):
        if not any(abs(y-intersection)<12 for intersection in (95,196,295)):
            amber.box((-.22,y,.087),(.13,3.6,.024))
            amber.box((.22,y,.087),(.13,3.6,.024))
    for side in (-1,1):
        for a,b in ((35,86),(104,187),(205,286),(304,352)):
            curb.box((side*14,(a+b)/2,.105),(6,b-a,.23))
        for y in range(54,288,17):
            if any(abs(y-i)<10 for i in (95,196,295)):
                continue
            x = side*12.3
            steel.box((x,y,4),(.15,.15,8))
            steel.box((x-side*1.6,y,7.93),(3.4,.13,.13))
            warm.box((x-side*3.1,y,7.84),(.56,.32,.13))
            if y%3:
                tx = side*15.8
                tower_core.box((tx,y,1.8),(.30,.30,3.45))
                radius = rng.uniform(1.6,2.6)
                leaves[(y+side)%3].lathe([(0,2.0),(radius*.8,2.8),(radius,4.4),(radius*.56,6.2),(0,6.8)],(tx,y,0),9)
        for y in (229,246,270,311,327):
            x = side*8.0
            car = cars[rng.randrange(len(cars))]
            car.box((x,y,.57),(1.9,4.6,.81))
            glass.box((x,y+.05,1.04),(1.67,2.32,.61))
            car.box((x,y+.05,1.37),(1.65,2.24,.12))
            for side_wheel in (-1,1):
                for axle in (-1.42,1.42):
                    steel.box((x+.96*side_wheel,y+axle,.39),(.18,.57,.58))
            for offset in (-.64,.64):
                warm.box((x+offset,y-2.31,.66),(.38,.045,.18))

    # Rebuild the recognizable landmark at the same origin as the ruined city.
    spans = [(0,23),(12,19),(30,13),(50,8.5),(70,6.6),(90,7.6),(110,10.8),(130,15.3),(143,18)]
    for leg in range(3):
        for side in (-1,1):
            ang = leg*math.tau/3 + .3 + side*.065
            white_steel.tube([(r*math.cos(ang),r*math.sin(ang),z) for z,r in spans],
                             [2.1,1.85,1.5,1.2,1.05,1.1,1.2,1.35,1.5],10)
    tower_core.lathe([(0,0),(4,0),(4,141),(0,141)],segments=48)
    roof.lathe([(0,0),(31,0),(31,1.5),(27,2.25),(0,2.25)])
    white_steel.lathe([(0,137),(12,137),(16,140),(20.7,144),(22,147.3),(20,148)])
    glass.lathe([(20,147.7),(20,153.2)])
    warm.lathe([(20,148.2),(20,148.55)])
    roof.lathe([(21.9,152.8),(21.2,154.5),(16,158),(10,160.9),(5,162.2),(0,163)])
    white_steel.lathe([(0,162.9),(2,162.9),(1.15,165),(.43,182),(0,184)],segments=32)
    warm.lathe([(.42,181.6),(.42,182.5),(0,183)])

    # Four depth bands use the same visibility value with stronger distance attenuation.
    palettes = ((.22,.29,.32),(.34,.34,.29),(.25,.35,.39),(.42,.42,.37))
    depth_shaders = []
    for band in range(4):
        facade = [batch(f'Facade{band}_{i}', c, .62) for i,c in enumerate(palettes)]
        for i,c in enumerate(palettes):
            depth_shaders.append((parts[f'Facade{band}_{i}'][2],c,0.18+(band+1)*.19))
        shades = ((.042,.102,.137),(.066,.157,.191),(.12,.245,.295))
        windows = [batch(f'Windows{band}_{i}', c, .24, .21) for i,c in enumerate(shades)]
        for i,c in enumerate(shades):
            depth_shaders.append((parts[f'Windows{band}_{i}'][2],c,0.18+(band+1)*.19))

        def building(x,y,w,d,h,index):
            body = facade[index%4]
            body.box((x,y,h/2),(w,d,h))
            body.box((x,y,h+.48),(w+.5,d+.5,.96))
            body.box((x-w*.19,y+d*.17,h+1.7),(w*.32,d*.40,2.5))
            for k,z in enumerate(range(3,int(h)-1,4)):
                dark = windows[(k+index)%len(windows)]
                if band == 0:
                    for dx in range(int(-w/2+2),int(w/2-1),3):
                        win = warm if rng.random()<.095 else dark
                        win.box((x+dx,y+d/2+.05,z),(2.2,.13,2.15))
                    for side in (-1,1):
                        for dy in range(int(-d/2+2),int(d/2-1),3):
                            dark.box((x+side*(w/2+.05),y+dy,z),(.13,2.10,2.15))
                else:
                    dark.box((x,y+d/2+.051,z),(w*.88,.14,2.04))
                    for side in (-1,1):
                        dark.box((x+side*(w/2+.05),y,z),(.14,d*.89,2.04))
            if band == 0:
                awning = warm if index%3 == 0 else blue
                awning.box((x,y+d/2+.18,3.6),(w*.57,.24,.34))

        if band == 0:
            for side in (-1,1):
                for index,y in enumerate((120,161,220,263,327)):
                    for j in range(3):
                        x = side*(31+27*j)
                        building(x,y,23,rng.uniform(16,26),rng.uniform(13,30)+(11 if j else 0),index+j)
        else:
            for i in range(20):
                side = -1 if i%2 else 1
                x = side*(rng.uniform(52,273)+42*(band-1))
                y = 76 - (band-1)*122 - (i//2)*12 + rng.uniform(-12,12)
                h = rng.uniform(23,71)+(band-1)*rng.uniform(13,36)
                if i%7==0:
                    h += 42
                building(x,y,rng.uniform(15,35),rng.uniform(16,35),h,i)

    wet = batch('Rainwater', (.045,.075,.086), .15, .25)
    for i in range(19):
        x=rng.choice((-1,1))*rng.uniform(4.5,9.8)
        y=rng.uniform(195,306)
        sx, sy=rng.uniform(.6,2.9),rng.uniform(.7,4.5)
        ring=[]
        for j in range(15):
            u=j*math.tau/15
            r=rng.uniform(.78,1.1)
            ring.append((x+r*sx*math.cos(u),y+r*sy*math.sin(u),.082))
        wet.add(ring,[tuple(range(15))])
    for name,(mesh,material,shader) in parts.items():
        if mesh.points:
            mesh.write(stage,f'{WORLD}/City/{name}',material)
    puddles = parts['Rainwater'][2].CreateInput('opacity', Sdf.ValueTypeNames.Float)
    asphalt_shader = parts['Asphalt'][2]
    return asphalt_shader, puddles, depth_shaders


def build():
    rows=load()
    weather=list(states(rows))
    stage=Usd.Stage.CreateInMemory()
    root=UsdGeom.Xform.Define(stage,WORLD).GetPrim()
    stage.SetDefaultPrim(root)
    UsdGeom.SetStageUpAxis(stage,UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage,1)
    stage.SetStartTimeCode(0)
    stage.SetEndTimeCode(len(weather)-1)
    stage.SetTimeCodesPerSecond(FPS)
    stage.SetFramesPerSecond(FPS)
    asphalt,puddles,facades=city(stage)

    dome=UsdLux.DomeLight.Define(stage,WORLD+'/Lighting/CloudSky')
    dome.CreateTextureFileAttr(Sdf.AssetPath('Assets/wasteland_sky.png'))
    dome.CreateTextureFormatAttr('latlong')
    dome.OrientToStageUpAxis()
    dome.CreateColorAttr(Gf.Vec3f(.94,.98,1.06))
    sky=dome.CreateIntensityAttr()
    sun=UsdLux.DistantLight.Define(stage,WORLD+'/Lighting/CloudBreak')
    sun.AddRotateXYZOp().Set(Gf.Vec3f(27,-31,-28))
    sun.CreateColorAttr(Gf.Vec3f(1,.87,.67))
    sun.CreateAngleAttr(12)
    sunlight=sun.CreateIntensityAttr()
    for i,x in enumerate((-12,12)):
        light=UsdLux.SphereLight.Define(stage,f'{WORLD}/Lighting/AvenueLamp_{i}')
        light.AddTranslateOp().Set(Gf.Vec3d(x,258,6.8))
        light.CreateColorAttr(Gf.Vec3f(1,.6,.26))
        light.CreateIntensityAttr(4500.)
        light.CreateRadiusAttr(.24)

    camera=UsdGeom.Camera.Define(stage,CAMERA)
    camera.CreateHorizontalApertureAttr(36)
    camera.CreateVerticalApertureAttr(20.25)
    camera.CreateFocalLengthAttr(24)
    camera.CreateClippingRangeAttr(Gf.Vec2f(.08,1800))
    camera.AddTransformOp().Set(Gf.Matrix4d().SetLookAt(Gf.Vec3d(-3.2,319,4.6),Gf.Vec3d(-1,0,67),Gf.Vec3d(0,0,1)).GetInverse())

    data=UsdGeom.Xform.Define(stage,WORLD+'/Weather').GetPrim()
    data.SetDocumentation('NOAA NCEI Local Climatological Data, Sea-Tac 72793024233. 2024-01-03 12:53–16:53 PST. Visual mappings and time compression are authored for this scene.')
    attr={name:data.CreateAttribute('weather:'+name,Sdf.ValueTypeNames.Float,custom=True)
          for name in ('rainMm','visibilityKm','wetness','haze','windEast','windNorth')}
    drop_count=780
    inst=UsdGeom.PointInstancer.Define(stage,WORLD+'/Weather/Rain')
    # A true 3D prism prototype and time-sampled instances keep the scene portable.
    cube=UsdGeom.Cube.Define(stage,WORLD+'/Weather/Rain/Drop')
    cube.CreateSizeAttr(1.)
    rain_material=_material(stage,WORLD+'/Looks/RainStreak',(.38,.54,.63),.24,.06)
    shader=UsdShade.Shader.Get(stage,WORLD+'/Looks/RainStreak/Surface')
    shader.CreateInput('emissiveColor',Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(.15,.21,.26))
    shader.CreateInput('opacity',Sdf.ValueTypeNames.Float).Set(.43)
    UsdShade.MaterialBindingAPI.Apply(cube.GetPrim()).Bind(rain_material)
    inst.CreatePrototypesRel().SetTargets([cube.GetPath()])
    inst.CreateProtoIndicesAttr([0]*drop_count)
    inst.CreateIdsAttr(list(range(drop_count)))
    inst.CreateExtentAttr([Gf.Vec3f(-45,222,0),Gf.Vec3f(45,332,32)])
    pos=inst.CreatePositionsAttr()
    ori=inst.CreateOrientationsAttr()
    scale=inst.CreateScalesAttr()
    mask=inst.CreateInvisibleIdsAttr()
    rng=random.Random(321)
    seeds=[(rng.uniform(-27,27),rng.uniform(230,322),rng.uniform(0,22),rng.uniform(7,12),rng.uniform(.22,.55),rng.uniform(.005,.014)) for _ in range(drop_count)]
    scale.Set(Vt.Vec3fArray([Gf.Vec3f(w,w,h) for x,y,z,s,h,w in seeds]))
    drift_x=drift_y=0.
    for s in weather:
        f=s['frame']
        time=f/FPS
        intensity,haze,wet=s['intensity'],s['haze'],s['wetness']
        for key,value in zip(attr,(s['rain_mm'],s['visibility_km'],wet,haze,s['east'],s['north'])):
            attr[key].Set(value,f)
        asphalt.GetInput('roughness').Set(.84-.67*wet,f)
        asphalt.GetInput('diffuseColor').Set(Gf.Vec3f(*[c*(1-.43*wet) for c in (.08,.088,.094)]),f)
        puddles.Set(max(0.,min(.9,(wet-.13)*1.5)),f)
        sky.Set(1260-190*haze,f)
        sunlight.Set(1800-1550*haze,f)
        for facade,color,depth in facades:
            mist=(.43,.49,.54)
            amount=haze*depth*.92
            facade.GetInput('diffuseColor').Set(Gf.Vec3f(*[base+(gray-base)*amount for base,gray in zip(color,mist)]),f)
        drift_x+=s['east']*.65/FPS
        drift_y+=s['north']*.65/FPS
        pos.Set(Vt.Vec3fArray([Gf.Vec3f((x+drift_x+27)%54-27,230+(y-230+drift_y)%92,.18+(z-speed*time)%22)
                              for x,y,z,speed,h,w in seeds]),f)
        rotation=Gf.Rotation(Gf.Vec3d(0,0,1),Gf.Vec3d(-s['east']*.65,-s['north']*.65,9)).GetQuat()
        quaternion=Gf.Quath(rotation.GetReal(),Gf.Vec3h(*rotation.GetImaginary()))
        ori.Set(Vt.QuathArray([quaternion]*drop_count),f)
        mask.Set(Vt.Int64Array(range(round(intensity*drop_count),drop_count)),f)

    stage.GetRootLayer().Export(str(ASSET))
    STAGE.write_text(f'''#usda 1.0
(
    defaultPrim = "SeattleBefore"
    upAxis = "Z"
    metersPerUnit = 1
    framesPerSecond = {FPS}
    timeCodesPerSecond = {FPS}
    startTimeCode = 0
    endTimeCode = {len(weather) - 1}
    subLayers = [@assets/seattle/Seattle_Before_Weather.usdc@]
)
''', encoding='utf-8')
    metadata={'source':'NOAA NCEI Local Climatological Data','station':'72793024233 (KSEA)',
              'camera':CAMERA,'fps':FPS,'frames':len(weather),'weather_samples':len(weather),
              'peak_visible_drops':round(max(s['intensity'] for s in weather)*drop_count),
              'peak_wetness':max(s['wetness'] for s in weather), 'snapshot_times':[r['DATE'] for r in rows]}
    (ROOT/'data'/'seattle_weather_mapping.json').write_text(json.dumps(metadata,indent=2),encoding='utf-8')
    print(json.dumps(metadata))


if __name__ == '__main__':
    build()
