"""First-person escape camera on a safe west-bank avenue, meters and Z-up.

The effects module can import route_at(t): it returns the unshaken eye and
ground-plane travel direction.  Ground is 23.0m; nominal eye height is 1.82m.
No application, renderer, existing camera, or source-file saves are touched.
"""
import math
from pxr import Gf, Sdf, UsdGeom

CAMERA_PATH='/SeattleRuins/Escape/Cameras/FirstPersonRun'
GROUND_Z=23.0
EYE_HEIGHT=1.82
ROUTE_X=120.0
START_Y=500.0
DEFAULT_SECONDS=16.0
QUAKE_TIMES=(1.8,6.2,10.4,13.6)
ROUTE_WAYPOINTS=((120.0,500.0,23.0),(120.0,465.0,23.0),
                 (120.0,430.0,23.0),(120.0,423.0,23.0))


def _smooth(a,b,t):
    u=max(0.0,min(1.0,(t-a)/(b-a)))
    return u*u*(3.0-2.0*u)


def _dodge(t):
    x=velocity=0.0
    for start,end in ((5.5,7.2),(10.0,11.5)):
        if start<t<end:
            u=(t-start)/(end-start)
            x-=1.2*math.sin(math.pi*u)**2
            velocity-=1.2*math.pi/(end-start)*math.sin(2*math.pi*u)
    return x,velocity


def route_at(t,seconds=DEFAULT_SECONDS):
    """Return ``(eye_xyz, forward_xyz)`` without bob, shake or head turns.

    Travel is south at 5m/s, easing to 2m/s during the final two seconds.
    Two brief 1.2m dodges west pass the new branching road cracks safely.
    At the default duration the 77m route ends at (120,423,24.82).
    East/+X is the runner's LEFT and the abyss; west/-X is the safe right side.
    To place ground effects, subtract EYE_HEIGHT from eye_xyz[2].
    """
    duration=float(seconds)
    t=max(0.0,min(float(t),duration))
    braking=max(0.0,t-max(0.0,duration-2.0))
    distance=5.0*t-.75*braking*braking
    shift,vx=_dodge(t)
    vy=-5.0+1.5*braking
    magnitude=math.hypot(vx,vy)
    return ((ROUTE_X+shift,START_Y-distance,GROUND_Z+EYE_HEIGHT),
            (vx/magnitude,vy/magnitude,0.0))


def _quake(t):
    # A short onset, irregular high-frequency shake and a controlled decay.
    value=0.0
    for index,when in enumerate(QUAKE_TIMES):
        dt=t-when
        if dt<0 or dt>1.15:continue
        envelope=(1-math.exp(-dt*35))*math.exp(-dt*4.2)
        value+=envelope*(math.sin(dt*math.tau*(14.7+index))
                         +.43*math.sin(dt*math.tau*23.3+.8))
    return value


def _view_angles(t,duration):
    # Ground-level gaze, quick road checks, then a leftward abyss look.
    pitch=-1.5+2.8*math.sin(math.pi*min(t,9.0)/9.0)**2
    for when in (1.8,6.2,10.4):
        pitch-=10.0*math.exp(-((t-when-.35)/.46)**2)
    glance=9.5*math.exp(-((t-2.75)/.7)**2)
    glance+=5.5*math.exp(-((t-11.05)/.8)**2)
    finale=_smooth(duration-2.5,duration-.1,t)
    yaw_left=glance+39.0*finale
    pitch=pitch*(1-finale)-24.0*finale
    return yaw_left,pitch


def _lip(y):
    return (160+.24*y+40*math.sin(y/230)
            -(122+22*math.sin(y/230+.1)+18*math.sin(y/93)**2))


def build_camera(stage,fps=24,seconds=16):
    """Author one double-precision transform per frame and return a route report.

    At 24fps/16s there are 385 boundary samples, frames 0..384; capture 0..383.
    The camera ignores ancestor transforms, including the city-wide tremor.
    Existing city animation
    may be delayed with a 48-frame sublayer offset independently of this module.
    The adjacent destruction module should provide the raised 23m road surface.
    """
    fps=float(fps);seconds=float(seconds)
    if not (math.isfinite(fps) and math.isfinite(seconds) and fps>0 and seconds>=4):
        raise ValueError('fps must be positive and duration at least four seconds')
    if UsdGeom.GetStageUpAxis(stage)!=UsdGeom.Tokens.z:
        raise ValueError('First-person route requires Z-up')
    if not math.isclose(UsdGeom.GetStageMetersPerUnit(stage),1.0,abs_tol=1e-9):
        raise ValueError('First-person route requires metersPerUnit=1')
    if stage.GetPrimAtPath(CAMERA_PATH):stage.RemovePrim(CAMERA_PATH)
    camera=UsdGeom.Camera.Define(stage,CAMERA_PATH)
    camera.CreateProjectionAttr('perspective')
    camera.CreateFocalLengthAttr(20.0)
    camera.CreateHorizontalApertureAttr(36.0)
    camera.CreateVerticalApertureAttr(20.25)
    camera.CreateClippingRangeAttr(Gf.Vec2f(.08,12000))
    camera.CreateFStopAttr(0.0)
    camera.CreateShutterOpenAttr(0.0)
    camera.CreateShutterCloseAttr(0.0)
    camera.GetPrim().SetDocumentation('Ground-level southbound escape along X120 west-bank avenue. Real eye height 1.82m above dedicated Z23m street. Running bob and brief quake shakes remain modest; final head turn is LEFT/east into the abyss. Camera animation only; no collision simulation is implied.')
    xf=UsdGeom.Xformable(camera)
    xf.ClearXformOpOrder()
    xf.SetResetXformStack(True)
    transform=xf.AddTransformOp(UsdGeom.XformOp.PrecisionDouble)
    frames=max(2,int(round(fps*seconds)))
    positions=[];lip_distances=[]
    for frame in range(frames+1):
        t=frame/fps
        nominal,travel=route_at(t,seconds)
        q=_quake(t)
        running=1.0-.35*_smooth(seconds-2,seconds,t)
        phase=t*math.tau*2.65
        # 4-6cm vertical running motion and under 3cm lateral head travel.
        bob=running*(.041*math.sin(phase)+.013*math.sin(2*phase+.6))
        lateral=running*.023*math.sin(phase*.5+.35)
        eye=Gf.Vec3d(nominal[0]+lateral+.035*q,
                     nominal[1]+.014*q,
                     nominal[2]+bob+.028*q)
        yaw_left,pitch=_view_angles(t,seconds)
        heading=math.degrees(math.atan2(travel[1],travel[0]))
        yaw=math.radians(-90+.25*(heading+90)+yaw_left+.46*math.sin(phase*.5)+.75*q)
        pitch=math.radians(pitch+.37*math.sin(phase)+.95*q)
        forward=Gf.Vec3d(math.cos(yaw)*math.cos(pitch),
                         math.sin(yaw)*math.cos(pitch),math.sin(pitch))
        right=Gf.Cross(forward,Gf.Vec3d(0,0,1)).GetNormalized()
        up=Gf.Cross(right,forward).GetNormalized()
        roll=math.radians(running*.34*math.sin(phase*.5)+.8*q)
        up=up*math.cos(roll)+right*math.sin(roll)
        matrix=Gf.Matrix4d().SetLookAt(eye,eye+forward*20,up).GetInverse()
        transform.Set(matrix,frame)
        positions.append(tuple(eye));lip_distances.append(_lip(eye[1])-eye[0])
    stage.SetTimeCodesPerSecond(fps);stage.SetFramesPerSecond(fps)
    stage.SetStartTimeCode(0);stage.SetEndTimeCode(frames)
    start,_=route_at(0,seconds);finish,_=route_at(seconds,seconds)
    return {
        'camera_path':CAMERA_PATH,'fps':fps,'seconds':seconds,
        'frame_start':0,'frame_end':frames,'frame_count':frames,
        'sample_count':frames+1,'capture_frame_end':frames-1,
        'resets_parent_transform_stack':True,
        'route_start':list(start),'route_end':list(finish),
        'route_distance_m':start[1]-finish[1],
        'ground_z':GROUND_Z,'nominal_eye_height_m':EYE_HEIGHT,
        'eye_z_range':[min(p[2] for p in positions),max(p[2] for p in positions)],
        'speed_m_per_s':{'cruise':5.0,'end':2.0},
        'minimum_west_lip_clearance_m':min(lip_distances),
        'route_ground_waypoints':[list(p) for p in ROUTE_WAYPOINTS],
        'quake_times_seconds':list(QUAKE_TIMES),
        'west_dodge_intervals_seconds':[[5.5,7.2],[10.0,11.5]],
        'west_dodge_max_m':1.2,
        'abyss_side':'left/east/+X; safe retreat is right/west/-X',
        'route_contract':'route_at(t,seconds=16) -> (unshaken_eye_xyz, travel_forward_xyz)',
        'final_look':'decelerate and turn left toward southeast, looking down 24 degrees',
        'requires_dedicated_surface':'Z23m street along X120,Y500..423; effects module authors it',
    }
