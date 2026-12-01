"""Third-person runner-to-collapse camera, fitted to actual baked tower motion.

Compose Seattle_FirstPerson_Earthquake.usda with Sdf.LayerOffset(-48,1).
That cancels its internal 48-frame physics delay: the complete physical
0..288-frame collapse then plays during this independent 12-second shot.
"""
import math
from pxr import Gf, Usd, UsdGeom
from escape_camera import route_at as _firstperson_route

CAMERA_PATH='/SeattleRuins/ThirdPerson/Cameras/ChaseCollapse'
TOWER_PATH='/SeattleRuins/Cataclysm/Physics/Dynamic/Tower_05/Building'
GROUND_Z=23.0
EYE_HEIGHT=1.82
RUNNER_HEIGHT=1.78


def _smooth(a,b,t):
    u=max(0.0,min(1.0,(t-a)/(b-a)))
    return u*u*(3-2*u)


def route_at(t):
    """Return (unshaken eye, forward); subtract 1.82m for runner feet Z23.

    Matches old foreground effects at source seconds t+2.  Southbound runner
    travels Y490..430, X120 with two small westward dodges, during 0..12s.
    """
    return _firstperson_route(max(0.0,min(12.0,float(t)))+2.0,seconds=16.0)


def _left_edge(y):
    return 160+.24*y+40*math.sin(y/230)-(122+22*math.sin(y/230+.1)+18*math.sin(y/93)**2)


def _corners(box):
    bounds=box.GetRange();matrix=box.GetMatrix()
    lo,hi=bounds.GetMin(),bounds.GetMax()
    return [matrix.Transform(Gf.Vec3d(x,y,z))
            for x in (lo[0],hi[0]) for y in (lo[1],hi[1]) for z in (lo[2],hi[2])]


def _runner_points(foot):
    return [Gf.Vec3d(foot[0]+x,foot[1]+y,foot[2]+z)
            for x in (-.52,.52) for y in (-.4,.4) for z in (-.08,1.96)]


def _basis(forward):
    forward=forward.GetNormalized()
    right=Gf.Cross(forward,Gf.Vec3d(0,0,1))
    if right.GetLength()<1e-5:right=Gf.Vec3d(1,0,0)
    right=right.GetNormalized()
    return right,Gf.Cross(right,forward).GetNormalized(),forward


def _allowed_focal(eye,forward,points,margin=.91):
    right,up,forward=_basis(forward)
    maximum=1000.0
    for point in points:
        delta=point-eye;depth=Gf.Dot(delta,forward)
        if depth<=.05:return .1
        horizontal=abs(Gf.Dot(delta,right));vertical=abs(Gf.Dot(delta,up))
        if horizontal>1e-7:maximum=min(maximum,margin*18*depth/horizontal)
        if vertical>1e-7:maximum=min(maximum,margin*10.125*depth/vertical)
    return maximum


def _projection(eye,forward,focal,point):
    right,up,forward=_basis(forward);delta=point-eye;depth=Gf.Dot(delta,forward)
    if depth<=1e-7:return (999.,999.,depth)
    return (focal*Gf.Dot(delta,right)/(18*depth),
            focal*Gf.Dot(delta,up)/(10.125*depth),depth)


def build_camera(stage,fps=24,seconds=12):
    """Five-second readable runner chase, then a clean cut to the falling tower.

    Framing never compromises both subjects: the opening uses a real 20.5mm
    lens 7.8m behind the runner, and permits the distant tower roof out of frame.
    At 5s a hard cut switches to an elevated west-lip observation camera.  Its
    18..35mm lens tracks the complete physical Tower05 descent without an actor
    constraint.  This is an intentional edit within one animated camera prim.
    """
    fps=float(fps);seconds=float(seconds)
    if fps<=0 or not math.isfinite(fps) or not math.isclose(seconds,12.0):
        raise ValueError('This route requires 12 seconds and positive fps')
    if UsdGeom.GetStageUpAxis(stage)!='Z' or not math.isclose(UsdGeom.GetStageMetersPerUnit(stage),1):
        raise ValueError('Third-person camera requires meters and Z-up')
    tower=stage.GetPrimAtPath(TOWER_PATH)
    if not tower:raise ValueError('Compose the baked cataclysm source first')
    stage.SetTimeCodesPerSecond(fps);stage.SetFramesPerSecond(fps)
    frames=int(round(fps*seconds));cut=int(round(5.0*fps))
    tower_frames=[]
    for frame in range(frames+1):
        box=UsdGeom.BBoxCache(Usd.TimeCode(frame),['default','render','proxy'],True,True).ComputeWorldBound(tower)
        tower_frames.append(_corners(box))

    # Pick a fixed safe rig on the north-bank gap between building rows.  Only
    # height changes if a longer physical tower needs more framing clearance.
    late_base=None;late_rows=None;late_min=None
    for base_y,base_z in ((560.,72.),(560.,92.),(590.,92.),(560.,122.)):
        rows=[];minimum=1000.
        for frame in range(cut,frames+1):
            t=frame/fps;dolly=_smooth(5,12,t)
            y=base_y-6*dolly
            eye=Gf.Vec3d(_left_edge(y)-1.25,y,base_z+8*dolly)
            points=tower_frames[frame]
            center=sum(points,Gf.Vec3d(0))/len(points)
            forward=(center-eye).GetNormalized()
            allowed=_allowed_focal(eye,forward,points)
            minimum=min(minimum,allowed)
            rows.append((eye,forward,allowed))
        if minimum>=18.5:
            late_base=(base_y,base_z);late_rows=rows;late_min=minimum;break
    if late_base is None:
        raise ValueError('Cannot frame complete falling tower with an 18mm minimum lens')

    if stage.GetPrimAtPath(CAMERA_PATH):stage.RemovePrim(CAMERA_PATH)
    camera=UsdGeom.Camera.Define(stage,CAMERA_PATH)
    camera.CreateProjectionAttr('perspective')
    camera.CreateHorizontalApertureAttr(36);camera.CreateVerticalApertureAttr(20.25)
    focal_attr=camera.CreateFocalLengthAttr()
    camera.CreateClippingRangeAttr(Gf.Vec2f(.08,12000));camera.CreateFStopAttr(0)
    camera.CreateShutterOpenAttr(0);camera.CreateShutterCloseAttr(0)
    xf=UsdGeom.Xformable(camera);xf.ClearXformOpOrder();xf.SetResetXformStack(True)
    transform=xf.AddTransformOp(UsdGeom.XformOp.PrecisionDouble)
    samples=[];opening_pixels=[];focals=[];max_tower=0.;late_allowed=[]
    for index,(eye,forward,allowed) in enumerate(late_rows):
        t=(cut+index)/fps
        late_allowed.append(min(20+15*_smooth(5,12,t),allowed))
    for frame in range(frames+1):
        t=frame/fps;nominal,travel=route_at(t)
        foot=Gf.Vec3d(nominal[0],nominal[1],GROUND_Z)
        if frame<cut:
            eye=Gf.Vec3d(foot[0]-1.5+.012*math.sin(t*7),
                         foot[1]+7.8,GROUND_Z+2.45+.018*math.sin(t*math.tau*2.6))
            # Match the real runner's crouched shoulder/chest at Z24.0..24.1.
            target=foot+Gf.Vec3d(travel[0]*2.2,travel[1]*2.2,1.05)
            forward=(target-eye).GetNormalized();focal=20.5
        else:
            index=frame-cut;eye,forward,allowed=late_rows[index]
            focal=min(late_allowed[max(0,index-5):min(len(late_allowed),index+6)])
        if not 18.0<=focal<=35.00001:raise ValueError('Lens left the required 18..35mm range')
        right,up,forward=_basis(forward)
        transform.Set(Gf.Matrix4d().SetLookAt(eye,eye+forward*20,up).GetInverse(),frame)
        focal_attr.Set(focal,frame);focals.append(focal)
        actor=[_projection(eye,forward,focal,p) for p in _runner_points(foot)]
        actual_body=[_projection(eye,forward,focal,foot+Gf.Vec3d(0,0,z)) for z in (0,1.65)]
        pixels=abs(actual_body[1][1]-actual_body[0][1])*540 if all(p[2]>.1 for p in actual_body) else 0
        if frame<cut:opening_pixels.append(pixels)
        tower_projection=[_projection(eye,forward,focal,p) for p in tower_frames[frame]]
        tower_ndc=max(max(abs(p[0]),abs(p[1])) for p in tower_projection)
        if frame>=cut:max_tower=max(max_tower,tower_ndc)
        if frame%max(1,int(fps))==0 or frame in (cut-1,cut,frames):
            samples.append({'time':t,'shot':'runner chase' if frame<cut else 'collapse observation',
                'eye':list(eye),'focal_mm':focal,'runner_height_1080p':pixels,
                'runner_height_720p':pixels*2/3,
                'runner_fully_in_frame':all(abs(p[0])<=1 and abs(p[1])<=1 and p[2]>0 for p in actor),
                'tower_max_abs_ndc':tower_ndc,'full_tower_required':frame>=cut,
                'camera_west_lip_clearance':_left_edge(eye[1])-eye[0]})
    # Keep the in-scene edit instantaneous even between rendered integer frames.
    transform.Set(transform.Get(cut-1), cut-.001)
    focal_attr.Set(focal_attr.Get(cut-1), cut-.001)
    stage.SetStartTimeCode(0);stage.SetEndTimeCode(frames)
    camera.GetPrim().SetDocumentation('Explicit two-shot edit: 0..5s close 20.5mm shoulder chase with readable real-scale runner, then a hard cut at 5s to an elevated west-lip camera tracking the complete physical building descent with 18..35mm optics. Actor is not forced into the disaster shot. Reset transform stack isolates camera from city tremor.')
    return {'camera_path':CAMERA_PATH,'fps':fps,'seconds':seconds,'sample_count':len(transform.GetTimeSamples()),
        'timeline_range':[0,frames],'capture_range':[0,frames-1],'cut_frame':cut,'cut_seconds':5.,
        'source_offset_frames':-48,'source_scale':1.,'physics_source_range':[0,288],
        'primary_falling_tower':TOWER_PATH,'runner_height_m':RUNNER_HEIGHT,
        'runner_route':'escape_camera.route_at(t+2,seconds=16); feet Z23; Y490..430',
        'route_start':list(route_at(0)[0]),'route_end':list(route_at(12)[0]),
        'camera_parent_transform_reset':True,'focal_range_mm':[min(focals),max(focals)],
        'opening_runner_pixels_1080p':[min(opening_pixels),max(opening_pixels)],
        'opening_runner_pixels_720p':[min(opening_pixels)*2/3,max(opening_pixels)*2/3],
        'full_tower_fit_starts_seconds':5.,'max_tower_abs_ndc':max_tower,
        'late_rig_base_yz':list(late_base),'late_rig_minimum_focal_capacity':late_min,
        'framing_samples':samples,'finale':'complete falling tower; runner may be off-screen'}
