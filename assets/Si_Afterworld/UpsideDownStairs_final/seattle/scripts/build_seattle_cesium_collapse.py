"""Build the two-camera Seattle Center fault and the falling towers."""
import math
import random

from pxr import Gf, Sdf, Usd, UsdGeom, UsdLux, UsdShade, Vt

from build_seattle_cesium_quake import ASSETS, SHOT, cesium, prism, _Mesh, _material
from ruins_atmosphere import mdl_material
from seattle_quake_motion import ROOT, FPS, motion, smooth


DURATION = 18
CUT_FRAME = 228
FRAMES = FPS*DURATION
GROUND = SHOT+'/Cameras/WalkerEyes'
AERIAL = SHOT+'/Cameras/CollapseOverview'
START_LAYER = ROOT/'Seattle_Cesium_Collapse.usda'
EFFECT_LAYER = ASSETS/'Seattle_Cesium_Collapse.usdc'
FAULT = SHOT+'/Fault'
TOWER_PLAN = (
    (-23.,-68.,24.,20.,72.,9.45,(.22,-.98),'WestTower'),
    (64.,-61.,24.,24.,95.,6.56,(-.36,-.93),'BroadTower'),
    (120.,-81.,32.,25.,82.,10.7,(-.25,.97),'EastTower'),
    (179.,-97.,22.,24.,64.,11.8,(-.75,.66),'FarTower'),
)
PROFILE = (
    (-199,-91,2),(-178,-89,9),(-155,-82,16),(-131,-82,19),(-107,-70,24),
    (-85,-68,22),(-65,-61,24),(-42,-63,25),(-22,-66,27),(-2,-69,23),
    (19,-71,16),(36,-73,18),(55,-72,21),(72,-70,27),(94,-75,28),
    (114,-79,29),(137,-85,27),(155,-91,22),(176,-96,19),
    (195,-95,15),(211,-104,10),(227,-106,2),
)


def elevation(x,y):
    return max(7.,min(23.,17.0-.028*x + .014*(y+74.)))


def motion_frames():
    frames=list(motion())
    _,last,_,strength=frames[-1]
    for f in range(len(frames),FRAMES):
        t=f/FPS
        frames.append((t,last,(0.,0.,0.),strength*math.exp(-(t-15.))))
    return frames


def animated_xform(stage,path):
    item=UsdGeom.Xform.Define(stage,path)
    return item.AddTranslateOp(),item.AddRotateXYZOp()


def show_mesh(stage,path,mesh,material):
    mesh.write(stage,path,material)
    stage.GetPrimAtPath(path).GetAttribute('doubleSided').Set(True)


def materials(stage):
    palette={
        'Street':(.21,.21,.207),'Walk':(.46,.441,.39),'Stripe':(.60,.54,.42),
        'Rim':(.34,.265,.188),'Sandstone':(.23,.179,.130),'Bedrock':(.106,.103,.098),
        'Layer':(.17,.129,.112),'Deep':(.039,.036,.042),'Steel':(.097,.118,.132),
        'Metal':(.23,.26,.265),'Slab':(.32,.293,.249),'BlueGlass':(.105,.217,.255),
        'ShadeGlass':(.041,.083,.103),'CopperGlass':(.23,.165,.112),'WarmGlass':(.37,.236,.13),
    }
    return {name:_material(stage,SHOT+'/Looks/'+name,color,
                .22 if 'Glass' in name else .85,.32 if name in ('Steel','Metal','BlueGlass') else .0)
            for name,color in palette.items()}


def rock_face(stage,frames,mats,rng):
    north=[(x,y+w) for x,y,w in PROFILE]
    south=[(x,y-w) for x,y,w in PROFILE]
    def surface(x,y):
        return (x,y,elevation(x,y)+.17)
    def floor_point(point):
        return (point[0],point[1],-63.)
    cesium(stage,south+list(reversed(north)),surface)
    caps=[]
    rock={key:_Mesh() for key in ('Rim','Sandstone','Layer','Bedrock','Deep')}
    for i,((left,cy,w),(right,dy,d)) in enumerate(zip(PROFILE,PROFILE[1:])):
        # Roughly meter-scale terraces continue all the way down to the floor.
        for bank,name in ((south,'South'),(north,'North')):
            p,q=bank[i:i+2]
            sign=1 if name=='South' else -1
            ridge=[]
            for k in range(8):
                u=k/7
                x=p[0]+(q[0]-p[0])*u
                y=p[1]+(q[1]-p[1])*u
                ridge.append((x,y))
            points=[]
            for j,depth in enumerate((0.,3.4,10.,20.,34.,51.,70.,83.)):
                points.append([(x+rng.uniform(-1.25,1.25)*(j>0), y+sign*(j*.53+rng.uniform(-2.,2.)*(j>0)),
                                elevation(x,y)-depth+rng.uniform(-4.8,4.8)*(j>0)) for x,y in ridge])
            for j,(row,next_row) in enumerate(zip(points,points[1:])):
                for k in range(7):
                    mesh=rock[('Rim','Sandstone','Layer','Bedrock','Layer','Bedrock','Deep')[j]]
                    mesh.add([row[k],row[k+1],next_row[k+1],next_row[k]],[(0,1,2),(0,2,3)])
        rock['Deep'].add([floor_point(p) for p in (south[i],south[i+1],north[i+1],north[i])],[(0,1,2,3)])
        for wing in range(4):
            u0,u1=wing/4,(wing+1)/4
            # Break each cross-section into independently rotating asphalt rafts.
            inset_l=((i*17%9)-4)*.65 if wing not in (0,) else .0
            inset_r=(((i+1)*17%9)-4)*.65 if wing not in (0,) else .0
            ya=cy+w*(2*u0-1)+inset_l*math.sin(math.pi*u0)
            yb=cy+w*(2*u1-1)+inset_l*math.sin(math.pi*u1)
            yc=dy+d*(2*u0-1)+inset_r*math.sin(math.pi*u0)
            yd=dy+d*(2*u1-1)+inset_r*math.sin(math.pi*u1)
            pts=[(left,ya),(right,yc),(right,yd),(left,yb)]
            pivot=Gf.Vec3d(*surface((left+right)/2,(ya+yb+yc+yd)/4))
            path=f'{FAULT}/MovingStreet/Section_{i:02}_{wing}'
            tr,rot=animated_xform(stage,path)
            asphalt=_Mesh()
            prism(asphalt,[tuple(Gf.Vec3d(*surface(x,y))-pivot) for x,y in pts],1.05)
            show_mesh(stage,path+'/Slab',asphalt,mats['Walk' if i in (8,9,10,11,12) else 'Street'])
            delay=.13*wing+abs((left+right)*.5-17.)/52.+rng.uniform(0,.35)
            cap_end=rng.uniform(-36,-58)
            for f,(t,_,_,level) in enumerate(frames):
                a=max(0.,t-6.28-delay)
                rotation=smooth(0.,1.38,a)
                drop=min(-cap_end,4.905*a*a*(1.+.16*level))
                drift=rotation*(wing-1.5)*2.5
                tr.Set(pivot+Gf.Vec3d(.25*drift,drift,-drop+.025*level*math.sin(32*t+i)),f)
                rot.Set(Gf.Vec3f((wing-1.5)*32*rotation,(-1)**i*27*rotation,(-1)**wing*19*rotation),f)
            if i in (8,9,10,11,13,14):
                caps.append((float(pivot[0]),float(pivot[1]),6.60+delay))
    for name,mesh in rock.items():
        show_mesh(stage,FAULT+'/Cliff/'+name,mesh,mats[name])
    return caps


def create_tower(stage,frames,plan,mats,rng):
    x,y,w,d,height,start,heading,name=plan
    path=SHOT+'/FallingTowers/'+name
    tr,rot=animated_xform(stage,path)
    stories=round(height/4.0)
    step=height/stories
    shells={key:_Mesh() for key in ('Slab','Metal','Steel','BlueGlass','ShadeGlass','WarmGlass','CopperGlass')}
    wall='BlueGlass' if name in ('WestTower','EastTower') else 'CopperGlass'
    for i in range(stories):
        z=i*step
        shells['Slab'].box((0,0,z+.08),(w,d,.36))
        shells['Steel'].box((0,0,z+.31),(w*.34,d*.32,.5))
        # Glass panels alternate clear, recessed and warm panes in a steel grid.
        for along,length,offset in ((0,w,d/2),(1,d,w/2)):
            bay=length/(7 if along==0 else 6)
            for j in range(round(length/bay)):
                offset2=-length/2+(j+.5)*bay
                for sign in (-1,1):
                    p=(offset2,sign*offset,z+2.0) if along==0 else (sign*offset,offset2,z+2.0)
                    choose=rng.random()
                    key='ShadeGlass' if choose<.18 else 'WarmGlass' if choose>.94 else wall
                    psize=(bay*.84,.16,step-.78) if along==0 else (.16,bay*.84,step-.78)
                    shells[key].box(p,psize)
                    mullion=(p[0]+bay*.45,p[1],p[2]) if along==0 else (p[0],p[1]+bay*.45,p[2])
                    shells['Metal'].box(mullion,(.13,.30,step) if along==0 else (.30,.13,step))
    for dx in (-1,1):
        for dy in (-1,1):
            shells['Steel'].box((dx*w*.5,dy*d*.5,height/2),(.65,.65,height))
            shells['Steel'].box((dx*w*.28,dy*d*.27,height/2),(.64,.64,height))
    shells['Slab'].box((0,0,height),(w*1.02,d*1.02,1.05))
    shells['Metal'].box((w*.14,-d*.12,height+1.42),(w*.29,d*.26,2.75))
    shells['Metal'].tube([(-w*.18,0,height),(-w*.18,0,height+5.7)],[.26,.078],10)
    for key,mesh in shells.items():
        show_mesh(stage,path+'/'+key,mesh,mats[key])

    chunks=[]
    for i in range(12):
        cpath=f'{SHOT}/StructuralDebris/{name}/Panel_{i:02}'
        ctr,crot=animated_xform(stage,cpath)
        chunk=_Mesh()
        chunk.box((0,0,0),(rng.uniform(2.3,4.1),rng.uniform(.55,1.75),rng.uniform(1.4,3.7)))
        show_mesh(stage,cpath+'/Panel',chunk,mats['Slab' if i%2 else wall])
        local=Gf.Vec3d(rng.uniform(-w*.46,w*.46),rng.uniform(-d*.50,d*.50),rng.uniform(height*.20,height*.95))
        chunks.append((ctr,crot,local,rng.uniform(.23,1.30),rng.uniform(-12.,12.),rng.uniform(1.1,6.0)))
    anchor=Gf.Vec3d(x,y,elevation(x,y))
    fall_dir=Gf.Vec3d(*heading,0.).GetNormalized()
    axis=Gf.Cross(Gf.Vec3d(0,0,1),fall_dir)
    segment_pose=[]
    for f,(t,_,_,level) in enumerate(frames):
        age=max(0.,t-start)
        tilt=min(1.57,.35*age**2+.10*age)
        drop=min(94,4.905*max(0.,age-.47)**2)
        p=anchor+fall_dir*min(16.,2.30*age**2)+Gf.Vec3d(0.,0.,-drop)
        degrees=math.degrees(tilt)
        wobble=1.6*level*math.sin(t*21+x)*(1-smooth(.0,.50,age))
        r=Gf.Vec3f(axis[0]*degrees+wobble,axis[1]*degrees-.18*wobble,8.*smooth(0.,2.2,age))
        tr.Set(p,f)
        rot.Set(r,f)
        segment_pose.append((p,Gf.Rotation(axis,degrees)))
    for j,(ctr,crot,offset,released,lateral,kick) in enumerate(chunks):
        release_f=min(FRAMES-1,round((start+released)*FPS))
        release_pos,release_rot=segment_pose[release_f]
        launch=release_pos+release_rot.TransformDir(offset)
        for f,(t,_,_,_) in enumerate(frames):
            age=max(0.,(f-release_f)/FPS)
            position=release_pos+release_rot.TransformDir(offset) if age==0. and f>=release_f else launch
            if f<release_f:
                position=Gf.Vec3d(x,y,-115.)
            position+=fall_dir*(age*(7.+kick))+Gf.Vec3d(lateral*age,kick*age,kick*age-4.905*age**2)
            ctr.Set(position,f)
            crot.Set(Gf.Vec3f(114.*age,94.*age,j*19.*age),f)


def dust_plumes(stage,frames):
    positions=((-27,-73,10.45,.42),(25,-77,7.15,.29),(66,-77,8.03,.60),
               (108,-79,11.1,.48),(155,-91,11.95,.51),(-100,-69,10.1,.40))
    for i,(x,y,birth,scale) in enumerate(positions):
        path=SHOT+f'/Dust/Cloud_{i:02}'
        material=mdl_material(stage,SHOT+f'/Looks/Dust_{i:02}','OmniVolumeDensity.mdl','OmniVolumeDensity',{
            'volume_density_texture':(Sdf.ValueTypeNames.Asset,Sdf.AssetPath('Assets/smoke.nvdb')),
            'volume_albedo':(Sdf.ValueTypeNames.Color3f,Gf.Vec3f(.52,.435,.345)),
            'volume_density_scale':(Sdf.ValueTypeNames.Float,0.),
        })
        density=UsdShade.Shader.Get(stage,str(material.GetPath())+'/Shader').GetInput('volume_density_scale')
        cube=UsdGeom.Cube.Define(stage,path)
        cube.CreateSizeAttr(1.)
        cube.GetPrim().CreateAttribute('primvars:isVolume',Sdf.ValueTypeNames.Bool).Set(True)
        UsdShade.MaterialBindingAPI.Apply(cube.GetPrim()).Bind(material)
        tr=cube.AddTranslateOp()
        cube.AddRotateXYZOp().Set(Gf.Vec3f(90.,0.,(-1)**i*18.))
        size=cube.AddScaleOp()
        visibility=cube.GetVisibilityAttr()
        visibility.Set('invisible',0)
        visibility.Set('inherited',round(birth*FPS))
        for f,(t,_,_,_) in enumerate(frames):
            a=max(0.,t-birth)
            grow=smooth(0.,3.9,a)
            fade=1.-.52*smooth(4.5,10.,a)
            tr.Set(Gf.Vec3d(x+2.6*a,y-1.1*a,1.5+1.8*a),f)
            size.Set(Gf.Vec3f(scale*(.65+grow),scale*(.37+.90*grow),scale*(.65+1.1*grow)),f)
            density.Set(.020*smooth(0.,.45,a)*fade,f)


def loose_debris(stage,frames,emitters,mats,rng):
    debris=UsdGeom.PointInstancer.Define(stage,FAULT+'/EjectedRock')
    stone=_Mesh()
    stone.add([(-.7,-.35,-.39),(.7,-.44,-.23),(.58,.36,-.38),(-.51,.54,-.32),
               (-.29,-.43,.27),(.54,-.34,.55),(.3,.53,.37),(-.37,.3,.37)],
              [(3,2,1,0),(4,5,6),(4,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    show_mesh(stage,str(debris.GetPath())+'/Stone',stone,mats['Rim'])
    debris.CreatePrototypesRel().SetTargets([debris.GetPath().AppendChild('Stone')])
    n=270
    seed=[]
    for _ in range(n):
        x,y,birth=rng.choice(emitters)
        seed.append((x+rng.uniform(-9.,9.),y+rng.uniform(-4.,4.),birth+rng.uniform(0.,1.05),
                     rng.uniform(-11.,11.),rng.uniform(-8.,8.),rng.uniform(5.,15.),rng.uniform(.20,1.53)))
    debris.CreateProtoIndicesAttr([0]*n)
    debris.CreateIdsAttr(list(range(n)))
    debris.CreateScalesAttr([Gf.Vec3f(s,s,s*.7) for *_,s in seed])
    debris.CreateExtentAttr([Gf.Vec3f(-257.,-170.,-98.),Gf.Vec3f(275.,87.,67.)])
    p=debris.CreatePositionsAttr()
    hide=debris.CreateInvisibleIdsAttr()
    for f,(t,_,_,_) in enumerate(frames):
        positions=[]
        invisible=[]
        for i,(x,y,birth,vx,vy,vz,s) in enumerate(seed):
            age=max(0.,t-birth)
            height=vz*age-4.905*age**2+elevation(x,y)
            positions.append(Gf.Vec3f(x+vx*age,y+vy*age,height))
            if age==0. or height<-64.:
                invisible.append(i)
        p.Set(Vt.Vec3fArray(positions),f)
        hide.Set(Vt.Int64Array(invisible),f)


def cameras_and_sky(stage,frames):
    def camera(path,focal):
        view=UsdGeom.Camera.Define(stage,path)
        view.CreateClippingRangeAttr(Gf.Vec2f(.09,1500.))
        view.CreateFocalLengthAttr(focal)
        view.CreateHorizontalApertureAttr(36.)
        view.CreateVerticalApertureAttr(20.25)
        return view.AddTransformOp()
    eye,wide=camera(GROUND,13.9),camera(AERIAL,19.4)
    sky=UsdLux.DomeLight.Define(stage,SHOT+'/Lighting/CloudSky')
    sky.CreateTextureFormatAttr('latlong')
    sky.CreateTextureFileAttr(Sdf.AssetPath('Assets/wasteland_sky.png'))
    sky.OrientToStageUpAxis()
    UsdGeom.Xformable(sky).AddRotateZOp().Set(44.)
    exposure=sky.CreateIntensityAttr()
    tint=sky.CreateColorAttr()
    light=UsdLux.DistantLight.Define(stage,SHOT+'/Lighting/Sun')
    light.AddRotateXYZOp().Set(Gf.Vec3f(34,-37,2))
    light.CreateAngleAttr(9.)
    light.CreateColorAttr(Gf.Vec3f(1.,.85,.70))
    sun=light.CreateIntensityAttr()
    data=UsdGeom.Xform.Define(stage,SHOT+'/USGS_Motion').GetPrim()
    darkness=data.CreateAttribute('look:stormProgress',Sdf.ValueTypeNames.Float)
    shaking=data.CreateAttribute('quake:shakingStrength',Sdf.ValueTypeNames.Float)
    recorded=data.CreateAttribute('quake:recordSeconds',Sdf.ValueTypeNames.Float)
    measured=data.CreateAttribute('quake:accelerationCmPerSecondSquared',Sdf.ValueTypeNames.Float3)
    for f,(t,source,(e,n,z),level) in enumerate(frames):
        storm=smooth(2.,11.9,t)
        darkness.Set(storm,f)
        shaking.Set(level,f)
        recorded.Set(source,f)
        measured.Set(Gf.Vec3f(e,n,z),f)
        exposure.Set(1550.-705.*storm,f)
        tint.Set(Gf.Vec3f(1.24-.21*storm,1.19-.13*storm,1.14+.18*storm),f)
        sun.Set(1900.-1640.*storm,f)
        recoil=smooth(5.75,6.45,t)
        traveled=1.32*min(t,5.78)+1.55*smooth(5.72,6.62,t)-2.90*smooth(7.24,9.45,t)
        pos=Gf.Vec3d(26.5+.68*math.sin(.42*t)+.018*e+2.2*smooth(5.80,7.15,t), -108.5+traveled+.006*n,
                     17.71+.05*(1-recoil)*math.sin(t*math.tau*1.8)-.44*recoil+.004*z)
        aim_x=16.+91.*smooth(5.57,6.95,t)-33.*smooth(7.15,8.12,t)-57.*smooth(8.15,9.35,t)
        raise_eye=smooth(5.02,6.84,t)
        duck=smooth(7.40,9.20,t)
        pitch=math.radians(28.+12.*raise_eye-48.*duck+.18*z)
        yaw=math.atan2(1.,(aim_x-pos[0])/110.)+.0026*n+.026*math.sin(t*21.0)*level
        direction=Gf.Vec3d(math.cos(yaw)*math.cos(pitch),math.sin(yaw)*math.cos(pitch),math.sin(pitch))
        roll=Gf.Rotation(direction,e*.083+level*2.2*math.sin(t*19)+.32*math.sin(t*math.tau*.90)*(1-recoil))
        eye.Set(Gf.Matrix4d().SetLookAt(pos,pos+direction,roll.TransformDir(Gf.Vec3d(0,0,1))).GetInverse(),f)
        progress=smooth(CUT_FRAME/FPS,17.96,t)
        aircraft=Gf.Vec3d(144.-82.*progress,-319.-65.*progress,193.+28.*progress)
        target=Gf.Vec3d(16.+12.*progress,-44.+3.*progress,59.-17.*progress)
        wide.Set(Gf.Matrix4d().SetLookAt(aircraft,target,Gf.Vec3d(0,0,1)).GetInverse(),f)


def main():
    stage=Usd.Stage.CreateInMemory()
    stage.SetDefaultPrim(UsdGeom.Xform.Define(stage,SHOT).GetPrim())
    UsdGeom.SetStageUpAxis(stage,UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage,1.)
    stage.SetStartTimeCode(0)
    stage.SetEndTimeCode(FRAMES-1)
    stage.SetFramesPerSecond(FPS)
    stage.SetTimeCodesPerSecond(FPS)
    rng=random.Random(514)
    frames=motion_frames()
    mats=materials(stage)
    caps=rock_face(stage,frames,mats,rng)
    for plan in TOWER_PLAN:
        create_tower(stage,frames,plan,mats,rng)
    loose_debris(stage,frames,caps,mats,rng)
    dust_plumes(stage,frames)
    cameras_and_sky(stage,frames)
    stage.GetRootLayer().Export(str(EFFECT_LAYER))
    root=Usd.Stage.CreateInMemory()
    root.GetRootLayer().subLayerPaths=['assets/seattle/'+EFFECT_LAYER.name]
    UsdGeom.SetStageUpAxis(root,UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(root,1.)
    root.SetStartTimeCode(0)
    root.SetEndTimeCode(FRAMES-1)
    root.SetFramesPerSecond(FPS)
    root.SetTimeCodesPerSecond(FPS)
    root.GetRootLayer().defaultPrim=SHOT.lstrip('/')
    root.GetRootLayer().customLayerData={'preferredCamera':GROUND,'overviewCamera':AERIAL,
        'cameraCutFrame':CUT_FRAME,'area':'Seattle Center and Broad Street',
        'source':'Cesium ion Google Photorealistic 3D Tiles and USGS station 7027'}
    root.GetRootLayer().Export(str(START_LAYER))
    print(f'{START_LAYER.name}: {FRAMES} frames, overview from {CUT_FRAME}, {len(TOWER_PLAN)} towers.')


if __name__=='__main__':
    main()
