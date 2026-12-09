"""Build an oblique rooftop camera over the existing Cesium collapse."""
import argparse
import math
import random

from pxr import Gf, Sdf, Usd, UsdGeom, UsdLux, UsdShade

from build_seattle_cesium_quake import SHOT, _Mesh, _material
from seattle_quake_motion import FPS, ROOT, smooth


SCENE = ROOT/'Seattle_Cesium_Rooftop_Cinematic.usda'
FRAMING = ROOT/'assets'/'seattle'/'Seattle_Rooftop_Camera.usda'
START, END = 96, 431
CAMERA_GROUP = SHOT+'/Cameras/Rooftop'
RAILINGS = SHOT+'/RooftopForeground'
VIEWS = {
    'BroadStreet': ((142.,-371.,80.),(40.,-53.,54.),22.6),
    'WestApproach': ((-160.,-370.,75.),(12.,-57.,60.),22.6),
    'Southeast': ((270.,-310.,98.),(12.,-60.,64.),23.6),
}


def track(stage,name,origin,target,focal):
    path=CAMERA_GROUP+'/'+name
    cam=UsdGeom.Camera.Define(stage,path)
    cam.CreateHorizontalApertureAttr(36.)
    cam.CreateVerticalApertureAttr(20.25)
    cam.CreateFocalLengthAttr(focal)
    cam.CreateClippingRangeAttr(Gf.Vec2f(.10,1850.))
    cam.CreateFocusDistanceAttr(100.)
    # Leave the skyline legible while the foreground crosses the frame.
    cam.CreateFStopAttr(0.)
    move=cam.AddTransformOp()
    origin=Gf.Vec3d(*origin)
    target=Gf.Vec3d(*target)
    ahead=Gf.Vec3d(target[0]-origin[0],target[1]-origin[1],0).GetNormalized()
    right=Gf.Cross(ahead,Gf.Vec3d(0,0,1))
    for frame in range(END+1):
        s=max(0.,min(1.,(frame-START)/(END-START)))
        # A short left-to-right dolly advances out from the foreground steel.
        ease=.23*s+.77*smooth(0.,1.,s)
        p=origin+ahead*(13.*ease)+right*(11.5*ease)+Gf.Vec3d(0,0,2.1*ease)
        aim=target+right*(12.0*ease)+Gf.Vec3d(0,0,3.7*ease)
        move.Set(Gf.Matrix4d().SetLookAt(p,aim,Gf.Vec3d(0,0,1)).GetInverse(),frame)
    cam.GetPrim().SetDocumentation('Low oblique rooftop dolly. Sky, ruined roof steel, city and moving fault are composed in depth.')
    return path,ahead,right


def foreground(stage,name,origin,ahead,right):
    path=RAILINGS+'/'+name
    UsdGeom.Xform.Define(stage,path)
    origin=Gf.Vec3d(*origin)
    base=origin+Gf.Vec3d(0,0,-4.7)
    angle=math.degrees(math.atan2(right[1],right[0]))
    root=UsdGeom.Xform.Define(stage,path+'/RoofStructures')
    root.AddTranslateOp().Set(base)
    root.AddRotateZOp().Set(angle)
    local=str(root.GetPath())
    mat={key:_material(stage,path+'/Looks/'+key,color,rough,.36 if key in ('Frame','Rust') else .04)
         for key,color,rough in (('Frame',(.085,.10,.115),.50),('Rust',(.155,.075,.043),.77),
                                 ('Concrete',(.092,.106,.118),.91),('Wire',(.040,.054,.066),.6),
                                 ('Lamp',(.59,.22,.067),.30))}
    steel,rust,deck,wires,lamp=(_Mesh() for _ in range(5))
    deck.box((-20.8,20.1,-.45),(29.,15.5,.92))
    deck.box((-21.,27.8,.28),(29.4,.39,.68))
    deck.box((-6.30,20.7,.24),(.37,14.,.50))
    # Industrial roof steel: incomplete original bays close to camera.
    line_x=(-31.7,-24.3,-16.4,-8.5)
    for y in (12.7,22.3):
        for i,x in enumerate(line_x):
            z=(5.5,6.4,5.1,2.75)[i]
            steel.box((x,y,z*.5),(.20,.23,z))
            rust.box((x,y,.14),(.49,.52,.26))
            if i<2:
                steel.tube([(x,y,z),(line_x[i+1],y,6.35-.13*i)],[.105,.105],4)
            elif i==2:
                steel.tube([(x,y,z),(-11.6,y-.51,4.61)],[.102,.090],4)
    for x in line_x[:3]:
        h=(5.52,6.35,4.95)[line_x.index(x)]
        steel.tube([(x,12.7,h),(x+.12,22.3,h-.16)],[.115,.115],4)
    for x,y1,y2 in ((-25.1,14.1,21.9),(-16.6,12.7,21.5),(-31.6,12.7,20.79)):
        rust.tube([(x,y1,1.4),(x+.25,y2,4.27)],[.061,.057],4)
    posts=((-12.2,17.6,7.72),(-7.8,24.5,6.31),(-14.5,24.6,6.85))
    for x,y,z in posts:
        steel.box((x,y,z*.5),(.29,.28,z))
        rust.box((x,y,.15),(.71,.66,.27))
    steel.tube([(-17.6,17.8,7.55),posts[0],(-8.48,17.81,7.34)],[.15,.15,.125],4)
    steel.tube([posts[0],posts[1],(-7.8,26.10,5.76)],[.124,.115,.092],4)
    steel.tube([posts[2],(-11.5,24.53,6.67),posts[1]],[.165,.146,.13],4)
    rust.tube([(-13.8,17.65,.23),(-12.4,18.,4.48),posts[1]],[.088,.10,.075],4)
    rust.tube([(-7.83,24.3,1.11),(-10.8,24.5,4.06),posts[2]],[.085,.076,.065],4)
    deck.box((-9.8,25.3,.1),(2.65,1.47,.15))
    for x,y in ((-12.8,24.8),(-8.8,23.7),(-5.9,25.7)):
        steel.box((x,y,.86),(.072,.067,1.72))
        rust.tube([(x,y,1.63),(x+1.61,y+.31,1.48)],[.028,.028],5)
    rng=random.Random(358)
    for i in range(21):
        x=-30.4+i*1.06
        p=[(x,24.6,.45),(x+.15,24.63,1.72+rng.uniform(-.15,.17))]
        wires.tube(p,[.015,.015],5)
    for level in (.56,.98,1.48):
        wires.tube([(-30.7,24.61,level),(-21.2,24.67,level+.10),(-11.1,24.58,level-.11)],[.017]*3,5)
    for x,y,span,h0,h1 in ((-23.,27.6,13.7,2.64,3.26),(-21.,27.6,16.6,2.69,2.75)):
        points=[(x+span*i/19,y+.36*i/19,h0+(h1-h0)*i/19-3.65*(i/19)*(1-i/19)) for i in range(20)]
        wires.tube(points,[.023]*20,5)
    for x,y,z in ((-15.78,19.05,1.22),(-22.23,12.65,2.77),(-7.60,23.4,.84)):
        steel.box((x,y,z),(.38,.28,.29))
        lamp.box((x,y-.15,z),(.23,.025,.11))
    for name,mesh,key in (('ExposedSteel',steel,'Frame'),('OxideBraces',rust,'Rust'),('RoofSlab',deck,'Concrete'),
                          ('LooseCables',wires,'Wire'),('ServiceLights',lamp,'Lamp')):
        mesh.write(stage,local+'/'+name,mat[key])
    uv=UsdGeom.PrimvarsAPI(stage.GetPrimAtPath(local+'/RoofSlab')).CreatePrimvar(
        'st',Sdf.ValueTypeNames.TexCoord2fArray,UsdGeom.Tokens.vertex)
    uv.Set([Gf.Vec2f(p[0]/6.,p[1]/6.) for p in deck.points])
    node=UsdShade.Shader.Define(stage,path+'/Looks/Concrete/ConcreteUV')
    node.CreateIdAttr('UsdPrimvarReader_float2')
    node.CreateInput('varname',Sdf.ValueTypeNames.Token).Set('st')
    node.CreateOutput('result',Sdf.ValueTypeNames.Float2)
    tex=UsdShade.Shader.Define(stage,path+'/Looks/Concrete/SurfaceTexture')
    tex.CreateIdAttr('UsdUVTexture')
    tex.CreateInput('file',Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath('Assets/weathered_concrete.png'))
    tex.CreateInput('st',Sdf.ValueTypeNames.Float2).ConnectToSource(node.ConnectableAPI(),'result')
    tex.CreateInput('sourceColorSpace',Sdf.ValueTypeNames.Token).Set('sRGB')
    tex.CreateInput('wrapS',Sdf.ValueTypeNames.Token).Set('repeat')
    tex.CreateInput('wrapT',Sdf.ValueTypeNames.Token).Set('repeat')
    tex.CreateInput('scale',Sdf.ValueTypeNames.Float4).Set(Gf.Vec4f(.34,.37,.41,1.))
    tex.CreateOutput('rgb',Sdf.ValueTypeNames.Float3)
    concrete=UsdShade.Shader.Get(stage,path+'/Looks/Concrete/Surface')
    concrete.GetInput('diffuseColor').ConnectToSource(tex.ConnectableAPI(),'rgb')
    emitter=UsdShade.Shader.Get(stage,str(mat['Lamp'].GetPath())+'/Surface')
    glow=emitter.CreateInput('emissiveColor',Sdf.ValueTypeNames.Color3f)
    for f in range(0,END+1,4):
        t=f/FPS
        flicker=.70+.19*math.sin(t*21.0)+.11*math.sin(t*44.)*smooth(6.0,7.4,t)
        glow.Set(Gf.Vec3f(1.18,.31,.065)*flicker,f)


def light_camera_scene(stage):
    sky=UsdLux.DomeLight.Define(stage,SHOT+'/Lighting/CloudSky')
    sun=UsdLux.DistantLight.Define(stage,SHOT+'/Lighting/Sun')
    cool=sky.CreateColorAttr()
    ambient=sky.CreateIntensityAttr()
    energy=sun.CreateIntensityAttr()
    for f in range(END+1):
        storm=smooth(2.0,11.9,f/FPS)
        cool.Set(Gf.Vec3f(.78-.10*storm,.95,1.22+.02*storm),f)
        ambient.Set(1480.-455.*storm,f)
        energy.Set(1230.-1030.*storm,f)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--angle',choices=VIEWS,default='BroadStreet')
    chosen=parser.parse_args().angle
    layer=Usd.Stage.CreateInMemory()
    for key,(eye,aim,lens) in VIEWS.items():
        _,ahead,right=track(layer,key,eye,aim,lens)
        foreground(layer,key,eye,ahead,right)
        if key!=chosen:
            UsdGeom.Imageable(layer.GetPrimAtPath(RAILINGS+'/'+key)).MakeInvisible()
    light_camera_scene(layer)
    layer.GetRootLayer().Export(str(FRAMING))
    # Keep the new take in an independent camera layer over the existing simulation.
    text='''#usda 1.0
(
    defaultPrim = "SeattleQuake"
    metersPerUnit = 1
    upAxis = "Z"
    startTimeCode = 0
    endTimeCode = 431
    framesPerSecond = 24
    timeCodesPerSecond = 24
    subLayers = [@assets/seattle/Seattle_Rooftop_Camera.usda@, @Seattle_Cesium_Collapse.usda@]
    customLayerData = {
        string preferredCamera = "/SeattleQuake/Cameras/Rooftop/BroadStreet"
        int shotStartFrame = 96
        int shotEndFrame = 431
        string composition = "Low oblique rooftop dolly over Seattle Center"
    }
)
'''
    SCENE.write_text(text.replace('/Rooftop/BroadStreet','/Rooftop/'+chosen),encoding='utf-8')
    print(SCENE)


if __name__=='__main__':
    main()
