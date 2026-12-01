"""Animated 3D foreground destruction for the first-person escape sequence.

New close-up cracks, slabs, debris, dust growth and facade tremors are authored
keyframe effects, NOT an additional physics solve. The previous cataclysm's
PhysX-baked bodies and time samples are never edited by this module.

Use a NEW escape USD edit layer. A small road corridor is cut through existing
flat ground using topology overrides in that layer; original source files are
not saved. All added objects live below Escape/ForegroundEffects.
"""
import json
import math
import random
from pathlib import Path

from pxr import Gf, Sdf, Usd, UsdGeom, UsdShade, Vt

ROOT='/SeattleRuins/Escape/ForegroundEffects'
ROAD_Z=23.0
ROI=(108.0,412.0,141.0,514.0)
SHOCKS=(1.8,6.2,10.4,13.6)


def _route(t):
    try:
        from escape_camera import route_at
        return route_at(t)
    except ImportError:
        y=500.0-77.0*min(1,max(0,t/16.0))
        return (120.0,y,24.82),(0.0,-1.0,0.0)


def _smooth(value):
    value=min(1.0,max(0.0,value))
    return value*value*(3.0-2.0*value)


def _shock(t):
    return sum(math.sin((t-event)*29)*math.exp(-(t-event)*2.6)
               for event in SHOCKS if t>=event)


def _halfplane(poly,distance):
    if not poly:return []
    out=[];a=poly[-1];da=distance(a)
    for b in poly:
        db=distance(b)
        if (da>=-1e-7)!=(db>=-1e-7):
            f=da/(da-db)
            out.append(tuple(a[i]+f*(b[i]-a[i]) for i in range(len(a))))
        if db>=-1e-7:out.append(b)
        a,da=b,db
    return out


def _valid(poly):
    if len(poly)<3:return False
    a=Gf.Vec3d(*poly[0][:3])
    return any(Gf.Cross(Gf.Vec3d(*poly[i][:3])-a,Gf.Vec3d(*poly[i+1][:3])-a).GetLength()>1e-7
               for i in range(1,len(poly)-1))


def _outside_rectangle(poly):
    x0,y0,x1,y1=ROI
    if (max(p[0] for p in poly)<=x0 or min(p[0] for p in poly)>=x1
            or max(p[1] for p in poly)<=y0 or min(p[1] for p in poly)>=y1):
        return [poly]
    # Disjoint pieces of the complement: left, right, then lower/upper middle.
    result=[]
    for fn in (lambda p:x0-p[0],lambda p:p[0]-x1):
        piece=_halfplane(poly,fn)
        if _valid(piece):result.append(piece)
    middle=_halfplane(_halfplane(poly,lambda p:p[0]-x0),lambda p:x1-p[0])
    for fn in (lambda p:y0-p[1],lambda p:p[1]-y1):
        piece=_halfplane(middle,fn)
        if _valid(piece):result.append(piece)
    return result


def _cut_ground(stage):
    """Remove only a local underlay; carry face-varying UVs and material subsets."""
    cache=UsdGeom.BBoxCache(0,['default','render','proxy'],True,False)
    transforms=UsdGeom.XformCache()
    modified=[];old_faces=new_faces=0;ground_heights=[]
    for prim in list(stage.Traverse()):
        path=str(prim.GetPath())
        if (not prim.IsA(UsdGeom.Mesh) or '/Escape/' in path or '/Prototypes/' in path
                or '/Physics/' in path or prim.IsInstanceProxy()):continue
        if UsdGeom.Imageable(prim).ComputeVisibility()=='invisible':continue
        box=cache.ComputeWorldBound(prim).ComputeAlignedRange()
        if box.IsEmpty():continue
        lo,hi=box.GetMin(),box.GetMax()
        if (hi[0]<=ROI[0] or lo[0]>=ROI[2] or hi[1]<=ROI[1] or lo[1]>=ROI[3]
                or lo[2]<-10 or hi[2]>25.6):continue
        mesh=UsdGeom.Mesh(prim)
        points=mesh.GetPointsAttr().Get();counts=mesh.GetFaceVertexCountsAttr().Get()
        indices=mesh.GetFaceVertexIndicesAttr().Get()
        if not points or not counts:continue
        matrix=transforms.GetLocalToWorldTransform(prim)
        world=[tuple(matrix.Transform(Gf.Vec3d(*p))) for p in points]
        uvprim=UsdGeom.PrimvarsAPI(mesh).GetPrimvar('st')
        uv=None;interpolation=None
        if uvprim and uvprim.HasValue():
            interpolation=uvprim.GetInterpolation()
            if interpolation in ('vertex','varying','faceVarying'):uv=uvprim.ComputeFlattened()
        pieces=[];source_ids=[];offset=0;changed=False
        for face,count in enumerate(counts):
            polygon=[]
            for corner,index in enumerate(indices[offset:offset+count]):
                point=world[index]
                if uv is not None:
                    ui=offset+corner if interpolation=='faceVarying' else index
                    point=point+(float(uv[ui][0]),float(uv[ui][1]))
                polygon.append(point)
            kept=_outside_rectangle(polygon)
            if len(kept)!=1 or kept[0]!=polygon:changed=True
            pieces.extend(kept);source_ids.extend([face]*len(kept));offset+=count
        if not changed:continue
        ground_heights.append([float(lo[2]),float(hi[2])])
        modified.append(path);old_faces+=len(counts);new_faces+=len(pieces)
        if not pieces:
            UsdGeom.Imageable(prim).CreateVisibilityAttr('invisible');continue
        inverse=matrix.GetInverse();newpoints=[];newcounts=[];newindices=[];newuv=[];normals=[]
        for polygon in pieces:
            local=[inverse.Transform(Gf.Vec3d(*p[:3])) for p in polygon]
            n=len(newpoints);newpoints.extend(Gf.Vec3f(*p) for p in local)
            newcounts.append(len(local));newindices.extend(range(n,n+len(local)))
            normal=Gf.Vec3d(0,0,1)
            for k in range(1,len(local)-1):
                normal=Gf.Cross(local[k]-local[0],local[k+1]-local[0])
                if normal.GetLength()>1e-8:break
            normals.append(Gf.Vec3f(*normal.GetNormalized()))
            if uv is not None:newuv.extend(Gf.Vec2f(p[3],p[4]) for p in polygon)
        mesh.GetPointsAttr().Set(Vt.Vec3fArray(newpoints))
        mesh.GetFaceVertexCountsAttr().Set(Vt.IntArray(newcounts))
        mesh.GetFaceVertexIndicesAttr().Set(Vt.IntArray(newindices))
        mesh.CreateSubdivisionSchemeAttr('none')
        mesh.CreateNormalsAttr(Vt.Vec3fArray(normals));mesh.SetNormalsInterpolation('uniform')
        mesh.CreateExtentAttr([Gf.Vec3f(*(min(p[i] for p in newpoints) for i in range(3))),
                               Gf.Vec3f(*(max(p[i] for p in newpoints) for i in range(3)))])
        if uv is not None:
            uvprim.SetInterpolation('faceVarying');uvprim.BlockIndices();uvprim.Set(Vt.Vec2fArray(newuv))
        for child in prim.GetChildren():
            if child.IsA(UsdGeom.Subset):
                subset=UsdGeom.Subset(child)
                if subset.GetElementTypeAttr().Get()=='face':
                    old=set(subset.GetIndicesAttr().Get() or [])
                    subset.GetIndicesAttr().Set(Vt.IntArray([i for i,source in enumerate(source_ids) if source in old]))
    return {'overridden_ground_meshes':modified,'source_faces':old_faces,
            'remaining_or_split_faces':new_faces,'observed_ground_z_ranges':ground_heights}


def build_destruction(stage,fps=24,seconds=16):
    rng=random.Random(20121624)
    frames=int(round(float(fps)*float(seconds)))
    previous=stage.GetPrimAtPath(ROOT)
    old_cut=None
    if previous:
        field=previous.GetAttribute('escape:groundCutReport')
        if field and field.HasAuthoredValueOpinion():old_cut=json.loads(field.Get())
        stage.RemovePrim(ROOT)
    UsdGeom.Xform.Define(stage,ROOT)
    cut=_cut_ground(stage)
    if not cut['overridden_ground_meshes'] and old_cut:cut=old_cut
    stage.GetPrimAtPath(ROOT).CreateAttribute('escape:groundCutReport',Sdf.ValueTypeNames.String,custom=True).Set(json.dumps(cut))
    stage.GetPrimAtPath(ROOT).SetDocumentation('Foreground authored destruction animation, separate from the preserved baked PhysX cataclysm. Thick road plates open over a real 78m-deep locally cut trench. West-side escape lane remains intact; two temporary sidesteps avoid transverse branches.')

    def material(name,color,roughness=.9):
        mat=UsdShade.Material.Define(stage,ROOT+'/Looks/'+name)
        surface=UsdShade.Shader.Define(stage,str(mat.GetPath())+'/Surface')
        surface.CreateIdAttr('UsdPreviewSurface')
        surface.CreateInput('diffuseColor',Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color))
        surface.CreateInput('roughness',Sdf.ValueTypeNames.Float).Set(roughness)
        mat.CreateSurfaceOutput().ConnectToSource(surface.ConnectableAPI(),'surface')
        return mat
    asphalt=material('BrokenAsphalt',(.095,.092,.077))
    concrete=material('FreshFracture',(.24,.22,.18))
    stone=material('FaultBedrock',(.095,.079,.060),.99)
    black=material('DepthShadow',(.012,.011,.009),1)
    paint=material('FadedLanePaint',(.31,.28,.17),.94)
    # Reference the existing weathered road texture when available.
    for old in ('/SeattleRuins/Destruction/Looks/Asphalt','/SeattleRuins/Expansion/Infrastructure/Looks/Asphalt'):
        found=stage.GetPrimAtPath(old)
        if found and found.IsA(UsdShade.Material):asphalt=UsdShade.Material(found);break

    def mesh(path,points,faces,mat):
        obj=UsdGeom.Mesh.Define(stage,ROOT+'/'+path)
        obj.CreatePointsAttr([Gf.Vec3f(*p) for p in points])
        obj.CreateFaceVertexCountsAttr([len(f) for f in faces])
        obj.CreateFaceVertexIndicesAttr([v for f in faces for v in f])
        obj.CreateSubdivisionSchemeAttr('none');obj.CreateDoubleSidedAttr(True)
        UsdShade.MaterialBindingAPI.Apply(obj.GetPrim()).Bind(mat)
        uvs=UsdGeom.PrimvarsAPI(obj).CreatePrimvar('st',Sdf.ValueTypeNames.TexCoord2fArray,'vertex')
        uvs.Set([Gf.Vec2f(p[0]/4,p[1]/4) for p in points])
        return obj

    def plate(name,x0,x1,y0,y1,thickness=.65,notch=None):
        poly=[(x0,y0),(x1,y0)]
        if notch is not None:
            a,b=notch
            poly.extend([(x1,a),(119.5,a),(119.5,b),(x1,b)])
        poly.extend([(x1,y1),(x0,y1)])
        cx,cy=(x0+x1)*.5,(y0+y1)*.5
        points=[(x-cx,y-cy,z) for z in (-thickness,0) for x,y in poly]
        n=len(poly)
        faces=[tuple(range(n-1,-1,-1)),tuple(range(n,n*2))]
        faces += [(k,(k+1)%n,(k+1)%n+n,k+n) for k in range(n)]
        obj=mesh('RoadPlates/'+name,points,faces,concrete)
        # Top asphalt and contrasting broken concrete sides are actual surfaces.
        subset=UsdGeom.Subset.CreateGeomSubset(obj,'AsphaltTop','face',[1])
        UsdShade.MaterialBindingAPI.Apply(subset.GetPrim()).Bind(asphalt)
        xf=UsdGeom.Xformable(obj)
        translate=xf.AddTranslateOp();translate.Set(Gf.Vec3d(cx,cy,ROAD_Z))
        rotate=xf.AddRotateXYZOp();rotate.Set(Gf.Vec3f(0))
        return obj,translate,rotate,(cx,cy,ROAD_Z)

    # Match the two planned westward sidesteps with real transverse bites.
    branch_times=(6.35,10.75)
    branches=[(_route(t)[0][1],t) for t in branch_times]
    arrivals=[(_route(frame/float(fps))[0][1],frame/float(fps)) for frame in range(frames+1)]
    def arrival(y):return min(arrivals,key=lambda value:abs(value[0]-y))[1]
    rows=[];falling_panels=[];safe_plates=[]
    y=ROI[1]
    while y<ROI[3]-.1:
        y1=min(ROI[3],y+5.7)
        rows.append((y,y1));y=y1
    for row,(y0,y1) in enumerate(rows):
        notch=None
        for by,_t in branches:
            if y0+.10<by<y1-.10:notch=(max(y0+.08,by-.40),min(y1-.08,by+.40))
        obj,trans,rot,center=plate(f'SafeWest_{row:02d}',ROI[0],120.5,y0+.015,y1-.015,.9,notch)
        safe_plates.append(str(obj.GetPath()))
        for frame in range(frames+1):
            t=frame/float(fps);quake=_shock(t)
            trans.Set(Gf.Vec3d(center[0],center[1],ROAD_Z+.012*quake),frame)
            rot.Set(Gf.Vec3f(.035*quake,.025*quake,0),frame)
        for lane,(x0,x1) in enumerate(((120.53,128.15),(128.18,ROI[2]))):
            obj,trans,rot,center=plate(f'BreakingEast_{row:02d}_{lane}',x0,x1,y0+.02,y1-.02,rng.uniform(.55,1.15))
            start=max(1.8,arrival(center[1])-2.8-rng.uniform(0,.22))
            hanging=(row+lane)%4==0
            for frame in range(frames+1):
                t=frame/float(fps);age=max(0,t-start)
                opening=_smooth(age/.85)
                fall_age=max(0,age-.45)
                drop=(min(68,4.9*fall_age*fall_age) if not hanging else
                      (1.15+(x1-x0)*.5*math.sin(math.radians(52)))*opening)
                trans.Set(Gf.Vec3d(center[0]+opening*(1.3+lane*.8)+fall_age*.48,
                                  center[1]+opening*.25*math.sin(row),ROAD_Z-drop),frame)
                rot.Set(Gf.Vec3f(opening*(7 if row%2 else -5),
                                opening*(-52 if hanging else 13)+fall_age*(0 if hanging else 17),
                                opening*(row%3-1)*5),frame)
            falling_panels.append({'path':str(obj.GetPath()),'trigger_seconds':start,'hanging':hanging})

    # Moving plugs initially fill the side-notch, then reveal its full 78m depth.
    for index,(by,when) in enumerate(branches):
        obj,trans,rot,center=plate(f'TransverseBranchPlug_{index}',119.5,120.51,by-.40,by+.40,.9)
        for frame in range(frames+1):
            age=max(0,frame/float(fps)-(when-1.15));opening=_smooth(age/.45)
            trans.Set(Gf.Vec3d(center[0]+2.5*opening,center[1],ROAD_Z-min(65,6*age*age)),frame)
            rot.Set(Gf.Vec3f(age*20,opening*36,age*9),frame)
        falling_panels.append({'path':str(obj.GetPath()),'trigger_seconds':when-1.15,'hanging':False})

    # Real vertical fracture walls, a dark floor and side pockets, never a black decal.
    bottom=-55.0
    mesh('Rift/DeepFloor',[(120.5,ROI[1],bottom),(ROI[2],ROI[1],bottom),
                         (ROI[2],ROI[3],bottom),(120.5,ROI[3],bottom)],[(0,1,2,3)],black)
    for row,(y0,y1) in enumerate(rows):
        segments=[(y0,y1,120.5)]
        for by,_ in branches:
            if y0<by<y1:
                segments=[(y0,by-.4,120.5),(by-.4,by+.4,119.5),(by+.4,y1,120.5)]
        for part,(a,b,x) in enumerate(segments):
            if b-a<.02:continue
            # Alternating fractured strata provide parallax all the way down.
            for layer,(za,zb) in enumerate(((23,14),(14,0),(0,-22),(-22,bottom))):
                jag=.14*math.sin(row*1.9+layer)
                mesh(f'Rift/WestFace_{row}_{part}_{layer}',
                     [(x,a,za),(x,b,za),(x-.20+jag,b,zb),(x-.20-jag,a,zb)],[(0,1,2,3)],stone)
        mesh(f'Rift/EastFace_{row}',[(ROI[2],y0,ROAD_Z),(ROI[2],y1,ROAD_Z),
                                   (ROI[2]+1.3,y1,bottom),(ROI[2]+.5,y0,bottom)],[(0,1,2,3)],stone)
    # Seal the cut beyond the camera's beginning/end so no intact underlay peeks in.
    for label,y in (('South',ROI[1]),('North',ROI[3])):
        mesh('Rift/'+label+'End',[(120.5,y,ROAD_Z),(ROI[2],y,ROAD_Z),
                                (ROI[2],y,bottom),(120.5,y,bottom)],[(0,1,2,3)],stone)

    # Weathered dash geometry stays on the protected side of the route.
    for i,y in enumerate(range(417,511,9)):
        mesh(f'RoadDetails/Dash_{i}',[(116.9,y,23.025),(117.04,y,23.025),
                                    (117.04,y+4,23.025),(116.9,y+4,23.025)],[(0,1,2,3)],paint)

    # Small angular chunks spray out of the opening, each an editable real mesh.
    shard_count=56
    for index in range(shard_count):
        y=rng.uniform(421,505);x=rng.uniform(122,137);start=max(1.8,arrival(y)-2.3+rng.uniform(-.2,.2))
        size=rng.uniform(.12,.58);height=rng.uniform(.08,.30)
        points=[(-size,-size*.55,0),(size*.75,-size*.4,0),(size*.20,size,0),
                (-size*.45,-size*.20,height),(size*.50,-size*.20,height*.66),(0,size*.48,height*.84)]
        obj=mesh(f'FlyingDebris/Shard_{index:03d}',points,[(2,1,0),(3,4,5),(0,1,4,3),(1,2,5,4),(2,0,3,5)],concrete)
        trans=obj.AddTranslateOp();rot=obj.AddRotateXYZOp()
        for frame in range(frames+1):
            age=max(0,frame/float(fps)-start)
            trans.Set(Gf.Vec3d(x+age*rng.uniform(.0,.0)+age*(1.2+index%4*.5),
                              y+age*math.sin(index)*.7,ROAD_Z+min(.8,age*3)-min(77,3.8*age*age)),frame)
            rot.Set(Gf.Vec3f(age*(32+index%7*9),age*47,age*index%113),frame)

    # Local facade clones tremble as whole 3D masonry, without transforming the city.
    facades=[]
    source_parent=stage.GetPrimAtPath('/SeattleRuins/Expansion/Districts')
    sources=[p for p in Usd.PrimRange(source_parent) if p.IsInstance() and '/Prototypes/' not in str(p.GetPath())] if source_parent else []
    source_cache=UsdGeom.BBoxCache(0,['default'],True,True);xcache=UsdGeom.XformCache()
    for index,(x,y) in enumerate(((78.,507.),(79.,473.),(78.,438.))):
        if not sources:break
        source=sources[(index*23+9)%len(sources)]
        bound=source_cache.ComputeWorldBound(source).ComputeAlignedRange()
        lo,hi=bound.GetMin(),bound.GetMax();cx,cy=(lo[0]+hi[0])*.5,(lo[1]+hi[1])*.5
        horizontal=.55
        scale=Gf.Matrix4d().SetScale(Gf.Vec3d(horizontal,horizontal,.66))
        relative=xcache.GetLocalToWorldTransform(source)*Gf.Matrix4d().SetTranslate(Gf.Vec3d(-cx,-cy,-lo[2]))*scale
        clone=UsdGeom.Xform.Define(stage,ROOT+f'/TremblingFacades/Masonry_{index+1}')
        clone.GetPrim().GetReferences().AddInternalReference(source.GetPath())
        clone.GetPrim().SetInstanceable(True);clone.ClearXformOpOrder()
        clone.CreateVisibilityAttr('inherited')
        op=clone.AddTransformOp(opSuffix='foregroundQuake')
        for frame in range(frames+1):
            t=frame/float(fps);quake=_shock(t)
            transform=Gf.Transform();transform.SetTranslation(Gf.Vec3d(x,y,22.05+.025*quake))
            transform.SetRotation(Gf.Rotation(Gf.Vec3d(0,1,0),.35*quake)
                                  *Gf.Rotation(Gf.Vec3d(0,0,1),.16*quake))
            op.Set(relative*transform.GetMatrix(),frame)
        facades.append(str(clone.GetPath()))

    dust=[]
    volume_asset=Path(__file__).resolve().parent/'Assets'/'smoke.nvdb'
    if volume_asset.is_file():
        from ruins_atmosphere import mdl_material
        for index,y in enumerate((493.,482.,470.,458.,446.,434.)):
            start=max(1.85,arrival(y)-2.3)
            mat=mdl_material(stage,ROOT+f'/Looks/Dust_{index}','OmniVolumeDensity.mdl','OmniVolumeDensity',{
                'volume_density_texture':(Sdf.ValueTypeNames.Asset,Sdf.AssetPath('Assets/smoke.nvdb')),
                'volume_albedo':(Sdf.ValueTypeNames.Color3f,Gf.Vec3f(.30,.27,.21)),
                'volume_density_scale':(Sdf.ValueTypeNames.Float,.018),
                'directional_bias':(Sdf.ValueTypeNames.Float,.1)})
            density=UsdShade.Shader(stage.GetPrimAtPath(str(mat.GetPath())+'/Shader')).GetInput('volume_density_scale')
            obj=UsdGeom.Cube.Define(stage,ROOT+f'/Dust/Plume_{index+1}')
            obj.CreateSizeAttr(1);obj.GetPrim().CreateAttribute('primvars:isVolume',Sdf.ValueTypeNames.Bool).Set(True)
            obj.AddTranslateOp().Set(Gf.Vec3d(130.0,y,22.7))
            obj.AddRotateXYZOp().Set(Gf.Vec3f(90,0,index*31))
            scale_op=obj.AddScaleOp()
            obj.AddTranslateOp(opSuffix='nativeGridBase').Set(Gf.Vec3d(7.142857143,12.142857143,-.714285714))
            for frame in range(frames+1):
                age=frame/float(fps)-start;grow=.005+_smooth(age/1.6)
                fade=1-_smooth((age-3.4)/3.0)
                scale_op.Set(Gf.Vec3f(7.0/52.857142857*grow,5.2/105.714285714*grow,7.0/53.333333333*grow),frame)
                density.Set(.018*_smooth(age/.45)*fade,frame)
            UsdShade.MaterialBindingAPI.Apply(obj.GetPrim()).Bind(mat)
            dust.append(str(obj.GetPath()))

    return {'root':ROOT,'animation_kind':'authored deterministic foreground animation; not a new physics simulation',
            'fps':fps,'seconds':seconds,'authored_samples_per_channel':frames+1,
            'road_surface_z':ROAD_Z,'eye_surface_clearance':1.82,'local_cut_rectangle':list(ROI),
            'new_rift_floor_z':bottom,'new_rift_depth_m':ROAD_Z-bottom,
            'safe_west_plates':len(safe_plates),'moving_road_panels':len(falling_panels),
            'flying_debris_count':shard_count,'trembling_facade_paths':facades,
            'dust_plumes':dust,'shock_seconds':list(SHOCKS),
            'branch_crossings':[{'y':y,'arrival_seconds':t,'west_edge_x':119.5} for y,t in branches],
            'ground_cut_report':cut,'moving_panel_triggers':falling_panels,
            'preserved':'No Cataclysm/Physics body poses, original physics-baked attributes, renderer settings or camera were edited.'}
