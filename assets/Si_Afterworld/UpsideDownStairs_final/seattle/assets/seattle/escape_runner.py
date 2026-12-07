"""Detailed local skinned human with an authored IK running cycle (not physics)."""
from pathlib import Path
import math, os
from pxr import Gf, Sdf, Usd, UsdGeom, UsdShade, UsdSkel, Vt

ROOT = '/SeattleRuins/EscapeRunner'
ASSETS = Path(__file__).resolve().parent / 'Assets' / 'Runner'


def _asset_path(stage, path):
    layer_path=stage.GetEditTarget().GetLayer().realPath
    return os.path.relpath(path,Path(layer_path).parent).replace('\\','/') if layer_path else Path(path).as_posix()


def _rotation(matrix):
    return Gf.Matrix4d(1).SetRotate(Gf.Transform(matrix).GetRotation())


def _pose(rotation, position):
    result = Gf.Matrix4d(rotation)
    result.SetTranslateOnly(Gf.Vec3d(position))
    return result


def _swing(rest, source_direction, target_direction):
    return _rotation(rest) * Gf.Matrix4d(1).SetRotate(
        Gf.Rotation(Gf.Vec3d(source_direction).GetNormalized(), Gf.Vec3d(target_direction).GetNormalized()))


def _ik_knee(hip, foot, thigh, calf):
    line = foot - hip
    dist = min(line.GetLength(), (thigh + calf) * .997)
    direction = line.GetNormalized()
    pole = Gf.Vec3d(0, -1, 0)
    pole -= direction * Gf.Dot(pole, direction)
    pole.Normalize()
    along = (thigh * thigh - calf * calf + dist * dist) / (2 * dist)
    bend = math.sqrt(max(.1, thigh * thigh - along * along))
    return hip + direction * along + pole * bend


def _material(stage, name, color, roughness=.9, textured=False):
    path = ROOT + '/Looks/' + name
    mat = UsdShade.Material.Define(stage, path)
    shader = UsdShade.Shader.Define(stage, path + '/Surface')
    shader.CreateIdAttr('UsdPreviewSurface')
    shader.CreateInput('diffuseColor', Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color))
    shader.CreateInput('roughness', Sdf.ValueTypeNames.Float).Set(roughness)
    shader.CreateInput('metallic', Sdf.ValueTypeNames.Float).Set(0.)
    mat.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), 'surface')
    if textured:
        reader = UsdShade.Shader.Define(stage, path + '/UV')
        reader.CreateIdAttr('UsdPrimvarReader_float2')
        reader.CreateInput('varname', Sdf.ValueTypeNames.Token).Set('st')
        tex = UsdShade.Shader.Define(stage, path + '/Fabric')
        tex.CreateIdAttr('UsdUVTexture')
        tex.CreateInput('file', Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath(_asset_path(stage,ASSETS / 'weathered_fabric.png')))
        tex.CreateInput('sourceColorSpace', Sdf.ValueTypeNames.Token).Set('sRGB')
        tex.CreateInput('st', Sdf.ValueTypeNames.Float2).ConnectToSource(reader.ConnectableAPI(), 'result')
        tex.CreateInput('wrapS', Sdf.ValueTypeNames.Token).Set('repeat')
        tex.CreateInput('wrapT', Sdf.ValueTypeNames.Token).Set('repeat')
        tex.CreateInput('scale', Sdf.ValueTypeNames.Float4).Set(Gf.Vec4f(color[0]*1.05,color[1]*1.05,color[2]*1.05,1))
        tex.CreateInput('bias', Sdf.ValueTypeNames.Float4).Set(Gf.Vec4f(color[0]*.30,color[1]*.30,color[2]*.30,0))
        shader.GetInput('diffuseColor').ConnectToSource(tex.ConnectableAPI(), 'rgb')
    return mat


def _backpack(stage, model, skel_path, spine_joint, material):
    """Soft rounded cloth volume, rigidly skinned to the upper spine."""
    points, faces = [], []
    rings = [(114., .63),(118., .94),(124., 1.),(140., 1.),(149., .87),(153., .42)]
    sides = 20
    for z, radius in rings:
        for k in range(sides):
            a = 2*math.pi*k/sides
            points.append(Gf.Vec3f(15.5*math.cos(a)*radius, 25.5+9.0*math.sin(a)*radius, z))
    for r in range(len(rings)-1):
        for k in range(sides):
            a=r*sides+k; b=r*sides+(k+1)%sides; c=b+sides; d=a+sides
            faces.extend([(a,b,c),(a,c,d)])
    for r, reverse in [(0,True),(len(rings)-1,False)]:
        center=len(points);points.append(Gf.Vec3f(0,25.5,rings[r][0]))
        for k in range(sides):
            ids=(center,r*sides+k,r*sides+(k+1)%sides)
            faces.append(tuple(reversed(ids)) if reverse else ids)
    mesh=UsdGeom.Mesh.Define(stage, model+'/Backpack')
    mesh.CreatePointsAttr(points);mesh.CreateFaceVertexCountsAttr([3]*len(faces));mesh.CreateFaceVertexIndicesAttr([i for f in faces for i in f])
    mesh.CreateSubdivisionSchemeAttr('catmullClark')
    mesh.CreateDoubleSidedAttr(True)
    UsdGeom.PrimvarsAPI(mesh).CreatePrimvar('st',Sdf.ValueTypeNames.TexCoord2fArray,'vertex').Set([Gf.Vec2f(p[0]/20,p[2]/30) for p in points])
    UsdShade.MaterialBindingAPI.Apply(mesh.GetPrim()).Bind(material)
    binding=UsdSkel.BindingAPI.Apply(mesh.GetPrim())
    binding.CreateSkeletonRel().SetTargets([skel_path])
    binding.CreateGeomBindTransformAttr().Set(Gf.Matrix4d(1))
    binding.CreateJointsAttr([spine_joint])
    binding.CreateJointIndicesPrimvar(False,1).Set([0]*len(points))
    binding.CreateJointWeightsPrimvar(False,1).Set([1.]*len(points))
    return str(mesh.GetPath())


def build_runner(stage, fps=24, seconds=12):
    from escape_thirdperson_camera import route_at
    stage.RemovePrim(ROOT)
    root = UsdGeom.Xform.Define(stage, ROOT)
    root.SetResetXformStack(True)
    translate = root.AddTranslateOp()
    turn = root.AddRotateZOp()
    normalize = UsdGeom.Xform.Define(stage, ROOT+'/Normalize')
    # Real mesh shoes bottom=3.080758cm, cap top=181.452866cm.
    scale = 1.78 / (181.4528656 - 3.0807583)
    normalize.AddScaleOp().Set(Gf.Vec3f(scale))
    normalize.AddTranslateOp().Set(Gf.Vec3d(0,0,-3.0807583))
    model = ROOT+'/Normalize/Human'
    stage.DefinePrim(model).GetReferences().AddReference(_asset_path(stage,ASSETS/'Runner_Character.usdc'),'/Worker')
    skel_path=model+'/Worker'
    skel=UsdSkel.Skeleton(stage.GetPrimAtPath(skel_path))
    if not skel: raise RuntimeError('Missing local Worker skeleton')
    joints=list(skel.GetJointsAttr().Get()); rest=list(skel.GetRestTransformsAttr().Get())
    byname={j.split('/')[-1]:i for i,j in enumerate(joints)}
    index={j:i for i,j in enumerate(joints)}
    parents=[index.get(j.rsplit('/',1)[0],-1) if '/' in j else -1 for j in joints]
    rest_world=[]
    for i,m in enumerate(rest): rest_world.append(m*rest_world[parents[i]] if parents[i]>=0 else Gf.Matrix4d(m))
    pos=[m.ExtractTranslation() for m in rest_world]
    animation=UsdSkel.Animation.Define(stage, ROOT+'/RunAnimation')
    animation.CreateJointsAttr(joints)
    ta=animation.CreateTranslationsAttr(); ra=animation.CreateRotationsAttr(); sa=animation.CreateScalesAttr()
    UsdSkel.BindingAPI.Apply(skel.GetPrim()).CreateAnimationSourceRel().SetTargets([animation.GetPath()])
    palette={
        'OrangeJacket':(.61,.205,.058), 'DustyPants':(.105,.123,.104),
        'Shirt':(.155,.16,.14), 'Shoes':(.055,.052,.043), 'Cap':(.145,.09,.035),
        'Skin':(.49,.30,.205),'Eye':(.30,.27,.22),'Teeth':(.59,.53,.43),'Pack':(.10,.12,.058)}
    mats={k:_material(stage,k,v,textured=k in ('OrangeJacket','DustyPants','Shirt','Cap','Pack')) for k,v in palette.items()}
    mesh_count=0; vertices=0
    for p in list(Usd.PrimRange(stage.GetPrimAtPath(model))):
        if not p.IsA(UsdGeom.Mesh):continue
        name=p.GetName().lower(); mat='Skin'
        if 'jacket' in name:mat='OrangeJacket'
        elif 'pant' in name:mat='DustyPants'
        elif 'shirt' in name:mat='Shirt'
        elif 'shoes' in name:mat='Shoes'
        elif 'cap' in name:mat='Cap'
        elif 'teeth' in name:mat='Teeth'
        elif 'eye' in name or 'tear' in name:mat='Eye'
        UsdShade.MaterialBindingAPI.Apply(p).Bind(mats[mat],UsdShade.Tokens.strongerThanDescendants)
        mesh_count+=1;vertices+=len(UsdGeom.Mesh(p).GetPointsAttr().Get())
    backpack=_backpack(stage,model,skel_path,joints[byname['Spine02']],mats['Pack'])
    frames=int(round(fps*seconds)); cycle=.60
    floor_samples={'L':[],'R':[]}; hand_samples={'L':[],'R':[]}
    max_error=0.
    for frame in range(frames+1):
        t=frame/fps
        eye,forward=route_at(min(float(seconds),t))
        translate.Set(Gf.Vec3d(eye[0],eye[1],eye[2]-1.82),frame)
        # Native human faces -Y; yaw maps -Y to route tangent.
        turn.Set(math.degrees(math.atan2(forward[0],-forward[1])),frame)
        phase=(t/cycle)%1.
        hip_z=86.2+2.4*math.cos(4*math.pi*phase)
        hip_y=2.824
        targets={}; knees={}; arm_elbows={}; arm_hands={}
        global_m=[]
        for side,offset in [('L',0.),('R',.5)]:
            p=(phase+offset)%1.
            if p<.30:
                ankle_y=-43+86*p/.30; ankle_lift=0.
                foot_pitch=22*max(0.,(p-.18)/.12)
                # Push off from the forefoot: raise ankle as the toe points down.
                ankle_lift=24.4*math.sin(math.radians(foot_pitch))
            else:
                u=(p-.30)/.70
                ankle_y=43*math.cos(math.pi*u)
                ankle_lift=50*math.sin(math.pi*u)**1.25
                foot_pitch=14*math.cos(math.pi*u)
            foot_i=byname[side+'_Foot']
            targets[side]=(Gf.Vec3d(pos[foot_i][0],ankle_y,9.8687+ankle_lift),foot_pitch)
        for i,joint in enumerate(joints):
            name=joint.split('/')[-1]
            m=rest[i]*global_m[parents[i]] if parents[i]>=0 else Gf.Matrix4d(rest[i])
            p=m.ExtractTranslation()
            if name=='Hip':
                lean=Gf.Matrix4d(1).SetRotate(Gf.Rotation(Gf.Vec3d(1,0,0),10))
                yaw=Gf.Matrix4d(1).SetRotate(Gf.Rotation(Gf.Vec3d(0,0,1),2.5*math.sin(2*math.pi*phase)))
                m=_pose(_rotation(rest_world[i])*lean*yaw,(0,hip_y,hip_z))
            elif name in ('Spine01','Spine02'):
                angle=3.0 if name=='Spine01' else 1.5
                m=_pose(_rotation(m)*Gf.Matrix4d(1).SetRotate(Gf.Rotation(Gf.Vec3d(1,0,0),angle)),p)
            elif name in ('L_Thigh','R_Thigh'):
                side=name[0];calf=byname[side+'_Calf'];foot=byname[side+'_Foot']
                knee=_ik_knee(p,targets[side][0],(pos[calf]-pos[i]).GetLength(),(pos[foot]-pos[calf]).GetLength())
                knees[side]=knee
                m=_pose(_swing(rest_world[i],pos[calf]-pos[i],knee-p),p)
            elif name in ('L_Calf','R_Calf'):
                side=name[0];foot=byname[side+'_Foot']
                m=_pose(_swing(rest_world[i],pos[foot]-pos[i],targets[side][0]-p),p)
            elif name in ('L_Foot','R_Foot'):
                side=name[0]
                max_error=max(max_error,(p-targets[side][0]).GetLength())
                m=_pose(_rotation(rest_world[i])*Gf.Matrix4d(1).SetRotate(Gf.Rotation(Gf.Vec3d(1,0,0),targets[side][1])),p)
                floor_samples[side].append(round(float(p[2]),3))
            elif name in ('L_Upperarm','R_Upperarm'):
                side=name[0];sgn=1. if side=='L' else -1.
                a=math.radians(37)*math.cos(2*math.pi*(phase+(0 if side=='L' else .5)))
                elbow_i=byname[side+'_Forearm'];hand_i=byname[side+'_Hand']
                upper_len=(pos[elbow_i]-pos[i]).GetLength();lower_len=(pos[hand_i]-pos[elbow_i]).GetLength()
                elbow=p+Gf.Vec3d(.12*sgn,math.sin(a),-math.cos(a)).GetNormalized()*upper_len
                hand=elbow+Gf.Vec3d(-.08*sgn,-math.cos(a),-math.sin(a)).GetNormalized()*lower_len
                arm_elbows[side]=elbow;arm_hands[side]=hand
                m=_pose(_swing(rest_world[i],pos[elbow_i]-pos[i],elbow-p),p)
            elif name in ('L_Forearm','R_Forearm'):
                side=name[0];hand=byname[side+'_Hand']
                m=_pose(_swing(rest_world[i],pos[hand]-pos[i],arm_hands[side]-p),p)
            elif name in ('L_Hand','R_Hand'):
                side=name[0]
                hand_samples[side].append(round(float(p[1]),3))
            global_m.append(m)
        local=[m*global_m[parents[i]].GetInverse() if parents[i]>=0 else m for i,m in enumerate(global_m)]
        trans,rots,scales=UsdSkel.DecomposeTransforms(Vt.Matrix4dArray(local))
        ta.Set(trans,frame);ra.Set(rots,frame);sa.Set(scales,frame)
    # Rest-pose fallback default is the first run pose, preventing T-pose flashes.
    ta.Set(ta.Get(0));ra.Set(ra.Get(0));sa.Set(sa.Get(0))
    UsdGeom.Boundable(stage.GetPrimAtPath(model)).CreateExtentAttr().Set([Gf.Vec3f(-105,-115,-10),Gf.Vec3f(105,115,195)])
    report={
        'root_path':ROOT,'asset':(ASSETS/'Runner_Character.usdc').as_posix(),
        'animation':'Authored 2-bone IK run on a detailed real skinned human; no new physics simulation',
        'character_height_m':1.78,'source_units':'centimeters','normalize_scale':scale,
        'frames':frames+1,'fps':fps,'duration_seconds':seconds,'cycle_seconds':cycle,
        'joint_count':len(joints),'skinned_mesh_count':mesh_count+1,'source_vertices':vertices,
        'backpack':backpack,'foot_ankle_height_cm':{s:[min(v),max(v)] for s,v in floor_samples.items()},
        'hand_foreaft_cm':{s:[min(v),max(v)] for s,v in hand_samples.items()},
        'max_ankle_ik_error_cm':round(max_error,5),
        'materials':'orange weathered field jacket, dark cargo pants, shoes, cap, warm skin, olive cloth backpack',
    }
    root.GetPrim().SetCustomDataByKey('runnerReport',str(report))
    return report
