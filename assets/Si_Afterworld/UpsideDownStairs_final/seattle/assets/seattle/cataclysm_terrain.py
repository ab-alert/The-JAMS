"""A real open chasm cut into composed USD geometry, plus fractured 3D cliffs.

Call with a NEW layer as the stage edit target.  This module does not save any
file, change physics/renderer settings, or load Cesium.  All original source
files remain untouched; cuts are ordinary USD topology/visibility overrides.
"""
import json
import math
import random
from pathlib import Path
from pxr import Gf, Sdf, Usd, UsdGeom, UsdShade, Vt
from ruins_geometry import _Author, _make_materials

ROOT='/SeattleRuins/Cataclysm/Terrain'
Y_MIN=-900.0
Y_MAX=900.0
GROUND=22.0
FLOOR=-450.0
STRIPE=12.0


def centerline(y):
    return 160.0+.24*y+40.0*math.sin(y/230.0)


def half_width(y):
    return 122.0+22.0*math.sin(y/230.0+.1)+18.0*math.sin(y/93.0)**2


def left_edge(y):return centerline(y)-half_width(y)
def right_edge(y):return centerline(y)+half_width(y)


def inside_chasm(x,y,margin=0.0):
    return Y_MIN<=y<=Y_MAX and left_edge(y)-margin<x<right_edge(y)+margin


def _halfplane(poly, signed_distance):
    """Sutherland-Hodgman, carrying interpolated face-varying UVs as well."""
    if not poly:return []
    result=[];a=poly[-1];da=signed_distance(a);ina=da>=-1e-7
    for b in poly:
        db=signed_distance(b);inb=db>=-1e-7
        if ina!=inb:
            t=da/(da-db)
            result.append(tuple(a[j]+(b[j]-a[j])*t for j in range(len(a))))
        if inb:result.append(b)
        a,da,ina=b,db,inb
    return result


def _nonzero(poly):
    if len(poly)<3:return False
    a=Gf.Vec3d(*poly[0][:3])
    return any(Gf.Cross(Gf.Vec3d(*poly[i][:3])-a,Gf.Vec3d(*poly[i+1][:3])-a).GetLength()>1e-7
               for i in range(1,len(poly)-1))


def _outside_polygons(poly):
    """Keep the complement of the wavy vertical corridor, including huge faces.

    Long faces are split into 12m Y strips before their two side cuts.  Thus a
    kilometre-wide ground quad becomes an actual hole rather than being kept
    or removed by its centroid.  Small untouched faces are returned unchanged.
    """
    ymin=min(p[1] for p in poly);ymax=max(p[1] for p in poly)
    if ymax<Y_MIN or ymin>Y_MAX:return [poly]
    # Conservative fast rejection using strip endpoints and midpoint.
    samples=[max(Y_MIN,ymin),min(Y_MAX,ymax)]
    if ymax-ymin>STRIPE:
        samples.extend(Y_MIN+i*STRIPE for i in range(151) if ymin<Y_MIN+i*STRIPE<ymax)
    else:samples.append((samples[0]+samples[1])*.5)
    xmin=min(p[0] for p in poly);xmax=max(p[0] for p in poly)
    if xmax<min(left_edge(y) for y in samples)-.1 or xmin>max(right_edge(y) for y in samples)+.1:
        return [poly]
    if (ymin>=Y_MIN and ymax<=Y_MAX and
        xmin>max(left_edge(y) for y in samples)+.1 and xmax<min(right_edge(y) for y in samples)-.1):
        return []
    kept=[]
    if ymin<Y_MIN:
        p=_halfplane(poly,lambda v:Y_MIN-v[1])
        if _nonzero(p):kept.append(p)
    if ymax>Y_MAX:
        p=_halfplane(poly,lambda v:v[1]-Y_MAX)
        if _nonzero(p):kept.append(p)
    start=max(0,int(math.floor((max(ymin,Y_MIN)-Y_MIN)/STRIPE)))
    end=min(149,int(math.floor((min(ymax,Y_MAX)-Y_MIN)/STRIPE)))
    for i in range(start,end+1):
        y0=Y_MIN+i*STRIPE;y1=y0+STRIPE
        band=_halfplane(poly,lambda v:v[1]-y0)
        band=_halfplane(band,lambda v:y1-v[1])
        if not _nonzero(band):continue
        l0,l1=left_edge(y0),left_edge(y1);r0,r1=right_edge(y0),right_edge(y1)
        left=_halfplane(band,lambda v:l0+(l1-l0)*(v[1]-y0)/STRIPE-v[0])
        right=_halfplane(band,lambda v:v[0]-(r0+(r1-r0)*(v[1]-y0)/STRIPE))
        if _nonzero(left):kept.append(left)
        if _nonzero(right):kept.append(right)
    return kept


def _bbox_intersects(box):
    lo,hi=box.GetMin(),box.GetMax()
    if hi[1]<Y_MIN or lo[1]>Y_MAX:return False
    samples=[max(Y_MIN,lo[1]),min(Y_MAX,hi[1])]
    samples.extend(Y_MIN+i*30 for i in range(61) if lo[1]<Y_MIN+i*30<hi[1])
    return hi[0]>=min(left_edge(y) for y in samples) and lo[0]<=max(right_edge(y) for y in samples)


def _clip_mesh(mesh,matrix):
    points=mesh.GetPointsAttr().Get()
    counts=mesh.GetFaceVertexCountsAttr().Get()
    indices=mesh.GetFaceVertexIndicesAttr().Get()
    if not points or not counts:return None
    wp=[tuple(matrix.Transform(Gf.Vec3d(*p))) for p in points]
    pv=UsdGeom.PrimvarsAPI(mesh).GetPrimvar('st');uv=None;interp=None
    if pv and pv.HasValue():
        uv=pv.ComputeFlattened();interp=pv.GetInterpolation()
        if interp not in ('vertex','varying','faceVarying'):uv=None
    output=[];source_ids=[];changed=False;offset=0;removed=0
    for fi,count in enumerate(counts):
        ids=indices[offset:offset+count];poly=[]
        for corner,index in enumerate(ids):
            p=wp[index]
            if uv is not None:
                at=offset+corner if interp=='faceVarying' else index
                p=p+(float(uv[at][0]),float(uv[at][1]))
            poly.append(p)
        pieces=_outside_polygons(poly)
        if len(pieces)!=1 or pieces[0]!=poly:changed=True
        if not pieces:removed+=1
        for p in pieces:output.append(p);source_ids.append(fi)
        offset+=count
    if not changed:return None
    if not output:
        UsdGeom.Imageable(mesh).CreateVisibilityAttr('invisible')
        return {'source_faces':len(counts),'removed_faces':len(counts),'new_faces':0,'hidden':True}
    inverse=matrix.GetInverse();newpoints=[];newcounts=[];newindices=[];newuv=[];normals=[]
    for poly in output:
        start=len(newpoints);local=[inverse.Transform(Gf.Vec3d(*p[:3])) for p in poly]
        newpoints.extend(Gf.Vec3f(*p) for p in local)
        newcounts.append(len(poly));newindices.extend(range(start,start+len(poly)))
        normal=Gf.Vec3d(0,0,1)
        for i in range(1,len(local)-1):
            normal=Gf.Cross(local[i]-local[0],local[i+1]-local[0])
            if normal.GetLength()>1e-8:break
        normals.append(Gf.Vec3f(*normal.GetNormalized()))
        if uv is not None:newuv.extend(Gf.Vec2f(p[3],p[4]) for p in poly)
    mesh.GetPointsAttr().Set(Vt.Vec3fArray(newpoints))
    mesh.GetFaceVertexCountsAttr().Set(Vt.IntArray(newcounts))
    mesh.GetFaceVertexIndicesAttr().Set(Vt.IntArray(newindices))
    mesh.CreateSubdivisionSchemeAttr('none')
    mesh.CreateNormalsAttr(Vt.Vec3fArray(normals));mesh.SetNormalsInterpolation('uniform')
    mesh.GetExtentAttr().Set(Vt.Vec3fArray([Gf.Vec3f(*(min(p[j] for p in newpoints) for j in range(3))),
                                         Gf.Vec3f(*(max(p[j] for p in newpoints) for j in range(3)))]))
    if uv is not None:
        pv.SetInterpolation('faceVarying');pv.BlockIndices();pv.Set(Vt.Vec2fArray(newuv))
    for child in mesh.GetPrim().GetChildren():
        if child.IsA(UsdGeom.Subset):
            subset=UsdGeom.Subset(child)
            if subset.GetElementTypeAttr().Get()=='face':
                old=set(subset.GetIndicesAttr().Get() or [])
                subset.GetIndicesAttr().Set(Vt.IntArray([i for i,source in enumerate(source_ids) if source in old]))
    return {'source_faces':len(counts),'removed_faces':removed,'new_faces':len(newcounts),'hidden':False}


def _build_terrain(stage):
    rng=random.Random(710122)
    author=_Author(stage,ROOT);author.xform(ROOT)
    _make_materials(author)
    author.material('BedrockDark',(.072,.068,.058),.99)
    author.material('BedrockAsh',(.17,.15,.12),.98)
    author.material('StrataDust',(.255,.225,.17),.98)
    author.material('DeepStone',(.035,.034,.030),1)
    support=[];wall_paths=[]
    rows=151;depths=[0,7,22,48,82,130,195,275,365,472]
    for side,edge,sign in [('West',left_edge,-1),('East',right_edge,1)]:
        path=ROOT+'/'+side+'RimSupport';author.xform(path)
        top=author.batch(path,'TopSurface','ConcreteSoot')
        pts=[]
        for i in range(rows):
            y=Y_MIN+i*STRIPE;lip=edge(y)
            for dist in (0,5,18,65):
                x=lip+sign*dist
                z=GROUND+(rng.uniform(-.25,.7) if dist<18 else 0)
                pts.append((x,y,z))
        faces=[]
        for i in range(rows-1):
            for k in range(3):
                a=i*4+k;b=a+4
                face=(a,a+1,b+1,b) if side=='East' else (a,b,b+1,a+1)
                faces.extend([(face[0],face[1],face[2]),(face[0],face[2],face[3])])
        top.add(pts,faces);support.append(path+'/TopSurface_ConcreteSoot')
        # Independent fractured strata form genuine faceted vertical relief.
        grid=[]
        for row,depth in enumerate(depths):
            for i in range(rows):
                y=Y_MIN+i*STRIPE
                inward=-sign*min(depth*.18,72)
                jitter=0 if row==0 else rng.uniform(-8,8)*(1+depth/300)
                grid.append((edge(y)+inward+jitter,y,GROUND-depth+rng.uniform(-2,2)*(row>0)))
        for j in range(len(depths)-1):
            material=('BedrockAsh','StrataDust','BedrockDark','BedrockAsh')[j%4]
            batch=author.batch(ROOT,side+'CliffStratum'+str(j),material)
            faces=[]
            for i in range(rows-1):
                a=j*rows+i;b=a+rows
                face=(a,b,b+1,a+1) if side=='West' else (a,a+1,b+1,b)
                faces.extend([(face[0],face[1],face[2]),(face[0],face[2],face[3])])
            batch.add(grid,faces)
            wall_paths.append(ROOT+'/'+side+'CliffStratum'+str(j)+'_'+material)
        broken=author.batch(ROOT,side+'FrayedLip','ConcreteExposed')
        rods=author.batch(ROOT,side+'DanglingRebar','RustDark')
        for i in range(124):
            y=rng.uniform(Y_MIN,Y_MAX);x=edge(y)+sign*rng.uniform(-1,6)
            broken.box((x,y,GROUND+rng.uniform(-.8,.6)),
                       (rng.uniform(2,7),rng.uniform(3,12),rng.uniform(.25,1.1)),
                       rotation=(rng.uniform(-12,12),rng.uniform(-24,24),rng.uniform(-20,20)))
            for k in range(3):
                rods.beam((x,y+k*.27,GROUND-.2),(x-sign*rng.uniform(3,8),y+k*.27+rng.uniform(-1,1),GROUND-rng.uniform(1,7)),.025)
    floor=author.batch(ROOT,'UnevenAbyssFloor','DeepStone');pts=[]
    for i in range(rows):
        y=Y_MIN+i*STRIPE
        for k in range(9):
            x=left_edge(y)+60+(right_edge(y)-left_edge(y)-120)*k/8
            pts.append((x,y,FLOOR+rng.uniform(-12,12)))
    faces=[]
    for i in range(rows-1):
        for k in range(8):
            a=i*9+k;b=a+9;faces.extend([(a,a+1,b+1),(a,b+1,b)])
    floor.add(pts,faces);floor_path=ROOT+'/UnevenAbyssFloor_DeepStone';support.append(floor_path)
    # Protruding blocks and detached shards give the interior real depth cues.
    rocks=author.batch(ROOT,'InteriorRockSpurs','BedrockAsh')
    for i in range(520):
        y=rng.uniform(Y_MIN,Y_MAX);west=i%2==0
        edge=left_edge(y) if west else right_edge(y);sign=1 if west else -1
        depth=rng.uniform(15,430);x=edge+sign*(min(depth*.18,72)+rng.uniform(-2,12))
        rocks.box((x,y,GROUND-depth),(rng.uniform(5,18),rng.uniform(6,20),rng.uniform(2,9)),
                  rotation=(rng.uniform(-28,28),rng.uniform(-32,32),rng.uniform(-35,35)))
    author.flush()
    # Genuine 3D VDB haze within the abyss; never a camera-facing dust image.
    material=UsdShade.Material.Define(stage,ROOT+'/Looks/AbyssDust')
    shader=UsdShade.Shader.Define(stage,ROOT+'/Looks/AbyssDust/Shader')
    shader.CreateImplementationSourceAttr('sourceAsset')
    shader.SetSourceAsset(Sdf.AssetPath('OmniVolumeDensity.mdl'),'mdl')
    shader.SetSourceAssetSubIdentifier('OmniVolumeDensity','mdl')
    volume_input=shader.CreateInput('volume_density_texture',Sdf.ValueTypeNames.Asset)
    volume_input.Set(Sdf.AssetPath('Assets/smoke.nvdb'))
    volume_input.SetRenderType('texture_3d')
    volume_input.GetAttr().SetColorSpace('raw')
    shader.CreateInput('volume_albedo',Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(.62,.67,.73))
    shader.CreateInput('volume_density_scale',Sdf.ValueTypeNames.Float).Set(.008)
    material.CreateVolumeOutput('mdl').ConnectToSource(shader.ConnectableAPI(),'out')
    material.CreateSurfaceOutput('mdl').ConnectToSource(shader.ConnectableAPI(),'out')
    for i,y in enumerate((-650,-220,210,640)):
        cube=UsdGeom.Cube.Define(stage,ROOT+f'/VolumetricAbyssDust_{i+1:02d}')
        cube.CreateSizeAttr(1)
        cube.GetPrim().CreateAttribute('primvars:isVolume',Sdf.ValueTypeNames.Bool).Set(True)
        cube.AddTranslateOp().Set(Gf.Vec3d(centerline(y),y,-430))
        cube.AddRotateXYZOp().Set(Gf.Vec3f(90,0,0))
        # VDB coordinates carry a native 52.857 x 105.714 x 53.333m box.
        # Divide desired dimensions by that box; do not scale as a unit cube.
        cube.AddScaleOp().Set(Gf.Vec3f(half_width(y)*1.2/52.857142857,
                                     310/105.714285714,150/53.333333333))
        cube.AddTranslateOp(opSuffix='centerGrid').Set(Gf.Vec3d(7.142857143,12.142857143,-.714285714))
        UsdShade.MaterialBindingAPI.Apply(cube.GetPrim()).Bind(material)
    return {'support_paths':support,'cliff_collision_paths':wall_paths,
            'terrain_faces':author.face_count,'floor_path':floor_path}


def apply_chasm(stage):
    """Cut the composed base into a new edit layer and return JSON-safe details."""
    target=stage.GetEditTarget().GetLayer()
    if Path(target.identifier).name=='Seattle_Wasteland_Expanded.usda':
        raise ValueError('Select a new cataclysm edit layer; do not author into the expanded source.')
    existing=stage.GetPrimAtPath(ROOT)
    if existing and existing.GetAttribute('cataclysm:report').HasAuthoredValueOpinion():
        return json.loads(existing.GetAttribute('cataclysm:report').Get())
    bbox=UsdGeom.BBoxCache(Usd.TimeCode.Default(),['default','render','proxy'],True,True)
    xform=UsdGeom.XformCache()
    hidden=[];candidates=[];skip=[]
    # Cull building instances as independent objects, never edit their prototypes.
    buildings=[]
    for p in stage.Traverse():
        path=str(p.GetPath())
        if '/Prototypes' in path or '/Cataclysm' in path:continue
        # Hidden legacy shells must not become duplicate falling actors.
        if p.IsA(UsdGeom.Imageable) and UsdGeom.Imageable(p).ComputeVisibility()=='invisible':continue
        individual=(p.GetParent().GetName()=='Buildings')
        if p.IsInstance() or (individual and p.IsA(UsdGeom.Xform)):
            buildings.append(p)
    for p in buildings:
        box=bbox.ComputeWorldBound(p).ComputeAlignedRange()
        if box.IsEmpty() or not _bbox_intersects(box):continue
        lo,hi=box.GetMin(),box.GetMax();cx=(lo[0]+hi[0])/2;cy=(lo[1]+hi[1])/2
        corners=[(x,y) for x in (lo[0],hi[0]) for y in (lo[1],hi[1])]
        occupancy=sum(inside_chasm(x,y) for x,y in corners)/4
        path=str(p.GetPath());skip.append(path)
        dl=abs(cx-left_edge(cy));dr=abs(cx-right_edge(cy))
        if min(dl,dr)<max(hi[0]-lo[0],25)*.9+15:
            candidates.append({'path':path,'center':[cx,cy,(lo[2]+hi[2])/2],
                'bounds_min':list(lo),'bounds_max':list(hi),'side':'west' if dl<dr else 'east',
                'toward_abyss':[1,0,0] if dl<dr else [-1,0,0],
                'corner_occupancy':occupancy,'lip_distance':min(dl,dr)})
        if inside_chasm(cx,cy) and occupancy>=.5:
            UsdGeom.Imageable(p).CreateVisibilityAttr('invisible');hidden.append(path)
    modified=[];source_faces=removed_faces=new_faces=0
    for p in list(stage.Traverse()):
        path=str(p.GetPath())
        if not p.IsA(UsdGeom.Mesh) or '/Prototypes' in path or '/Cataclysm' in path:continue
        if any(path==s or path.startswith(s+'/') for s in skip):continue
        if UsdGeom.Imageable(p).ComputeVisibility()=='invisible':continue
        box=bbox.ComputeWorldBound(p).ComputeAlignedRange()
        if box.IsEmpty() or not _bbox_intersects(box):continue
        result=_clip_mesh(UsdGeom.Mesh(p),xform.GetLocalToWorldTransform(p))
        if result:
            modified.append(path)
            source_faces+=result['source_faces'];removed_faces+=result['removed_faces'];new_faces+=result['new_faces']
            if result['hidden']:hidden.append(path)
    geometry=_build_terrain(stage)
    report={'root_path':ROOT,'centerline_formula':'160 + .24*y + 40*sin(y/230)',
            'half_width_formula':'122 + 22*sin(y/230+.1) + 18*sin(y/93)^2',
            'y_bounds':[Y_MIN,Y_MAX],'ground_z':GROUND,'floor_z':FLOOR,
            'needle_west_lip_x':left_edge(0),'overridden_mesh_paths':modified,
            'hidden_paths':hidden,'source_faces_processed':source_faces,
            'fully_removed_faces':removed_faces,'remaining_or_split_faces':new_faces,
            'falling_candidates':sorted(candidates,key=lambda c:c['lip_distance']),
            'collision_supportpaths':geometry['support_paths'],
            'cliff_collision_paths':geometry['cliff_collision_paths'],
            'terrain_faces':geometry['terrain_faces'],'floor_path':geometry['floor_path']}
    stage.GetPrimAtPath(ROOT).CreateAttribute('cataclysm:report',Sdf.ValueTypeNames.String,custom=True).Set(json.dumps(report))
    return report
