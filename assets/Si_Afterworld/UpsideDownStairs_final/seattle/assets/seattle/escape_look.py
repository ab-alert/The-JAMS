"""Close-range surface treatment for the existing animated escape road.

Only Escape/ForegroundEffects materials, road bindings and local surface-detail
children are authored. Plate transforms, cracks and previous physics samples
are untouched. All added gravel/ash/rebar inherits its owning plate's motion.
"""
import math
import random
from pathlib import Path

from pxr import Gf, Sdf, Usd, UsdGeom, UsdShade
from ruins_geometry import _Batch

ROOT='/SeattleRuins/Escape/ForegroundEffects'


def _inside(point,polygon):
    x,y=point;inside=False
    for i,b in enumerate(polygon):
        a=polygon[i-1]
        if (a[1]>y)!=(b[1]>y):
            at=a[0]+(y-a[1])*(b[0]-a[0])/(b[1]-a[1])
            if x<at:inside=not inside
    return inside


def apply_look(stage):
    roads=stage.GetPrimAtPath(ROOT+'/RoadPlates')
    if not roads:
        raise RuntimeError('Build the escape foreground road before applying its surface look')
    texture_path=Path(__file__).resolve().parent/'Assets'/'weathered_concrete.png'
    if not texture_path.is_file():
        raise FileNotFoundError('The existing Assets/weathered_concrete.png texture is missing')
    rng=random.Random(20121679)

    def textured(name,scale,bias):
        location=ROOT+'/Looks/'+name
        mat=UsdShade.Material.Define(stage,location)
        surface=UsdShade.Shader.Define(stage,location+'/Surface')
        surface.CreateIdAttr('UsdPreviewSurface')
        surface.CreateInput('roughness',Sdf.ValueTypeNames.Float).Set(.96)
        surface.CreateInput('metallic',Sdf.ValueTypeNames.Float).Set(0)
        reader=UsdShade.Shader.Define(stage,location+'/SurfaceUV')
        reader.CreateIdAttr('UsdPrimvarReader_float2')
        reader.CreateInput('varname',Sdf.ValueTypeNames.String).Set('st')
        reader.CreateOutput('result',Sdf.ValueTypeNames.Float2)
        image=UsdShade.Shader.Define(stage,location+'/WeatheredSurface')
        image.CreateIdAttr('UsdUVTexture')
        image.CreateInput('file',Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath('Assets/weathered_concrete.png'))
        image.CreateInput('sourceColorSpace',Sdf.ValueTypeNames.Token).Set('sRGB')
        image.CreateInput('wrapS',Sdf.ValueTypeNames.Token).Set('repeat')
        image.CreateInput('wrapT',Sdf.ValueTypeNames.Token).Set('repeat')
        image.CreateInput('scale',Sdf.ValueTypeNames.Float4).Set(Gf.Vec4f(*scale,1))
        image.CreateInput('bias',Sdf.ValueTypeNames.Float4).Set(Gf.Vec4f(*bias,0))
        image.CreateInput('st',Sdf.ValueTypeNames.Float2).ConnectToSource(reader.ConnectableAPI(),'result')
        image.CreateOutput('rgb',Sdf.ValueTypeNames.Float3)
        surface.CreateInput('diffuseColor',Sdf.ValueTypeNames.Color3f).ConnectToSource(image.ConnectableAPI(),'rgb')
        mat.CreateSurfaceOutput().ConnectToSource(surface.ConnectableAPI(),'surface')
        return mat

    asphalt=textured('BrokenAsphalt',(.24,.26,.25),(.005,.005,.005))
    concrete=textured('FreshFracture',(.65,.65,.65),(.03,.03,.03))
    ash=textured('SurfaceAsh',(.42,.40,.35),(.005,.005,.005))

    def simple(name,color,metallic=0):
        mat=UsdShade.Material.Define(stage,ROOT+'/Looks/'+name)
        surface=UsdShade.Shader.Define(stage,str(mat.GetPath())+'/Surface')
        surface.CreateIdAttr('UsdPreviewSurface')
        surface.CreateInput('diffuseColor',Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color))
        surface.CreateInput('roughness',Sdf.ValueTypeNames.Float).Set(.96)
        surface.CreateInput('metallic',Sdf.ValueTypeNames.Float).Set(metallic)
        mat.CreateSurfaceOutput().ConnectToSource(surface.ConnectableAPI(),'surface')
        return mat
    grit_materials=[simple('SurfaceGritAsh',(.10,.095,.080)),
                    simple('SurfaceGritDust',(.145,.14,.12)),
                    simple('SurfaceGritSoot',(.07,.068,.06))]
    rust=simple('SurfaceRebarRust',(.12,.075,.035),.35)
    cache=UsdGeom.XformCache(Usd.TimeCode(0))
    gravel_count=ash_count=rebar_count=detail_mesh_count=0
    treated=[]

    def write_mesh(path,batch,mat):
        nonlocal detail_mesh_count
        if not batch.points:return
        obj=UsdGeom.Mesh.Define(stage,path)
        obj.CreatePointsAttr([Gf.Vec3f(*p) for p in batch.points])
        obj.CreateFaceVertexCountsAttr(batch.counts)
        obj.CreateFaceVertexIndicesAttr(batch.indices)
        obj.CreateSubdivisionSchemeAttr('none')
        obj.CreateDoubleSidedAttr(True)
        uv=UsdGeom.PrimvarsAPI(obj).CreatePrimvar('st',Sdf.ValueTypeNames.TexCoord2fArray,'faceVarying')
        uv.BlockIndices()
        uv.Set([Gf.Vec2f(batch.points[i][0]/1.8,batch.points[i][1]/1.8) for i in batch.indices])
        UsdShade.MaterialBindingAPI.Apply(obj.GetPrim()).Bind(mat)
        detail_mesh_count+=1

    for prim in list(roads.GetChildren()):
        if not prim.IsA(UsdGeom.Mesh):continue
        plate=UsdGeom.Mesh(prim)
        points=plate.GetPointsAttr().Get();counts=plate.GetFaceVertexCountsAttr().Get()
        indices=plate.GetFaceVertexIndicesAttr().Get()
        if not points or not counts or len(counts)<2:continue
        UsdShade.MaterialBindingAPI.Apply(prim).Bind(concrete)
        subset=UsdGeom.Subset.Define(stage,str(prim.GetPath())+'/AsphaltTop')
        top_indices=list(subset.GetIndicesAttr().Get() or [1])
        subset.CreateElementTypeAttr('face')
        subset.CreateIndicesAttr(top_indices)
        subset.CreateFamilyNameAttr('materialBind')
        UsdGeom.Subset.SetFamilyType(UsdGeom.Imageable(prim),'materialBind','nonOverlapping')
        UsdShade.MaterialBindingAPI.Apply(subset.GetPrim()).Bind(asphalt)
        treated.append(str(prim.GetPath()))

        top_polygons=[];offset=0
        for fi,count in enumerate(counts):
            if fi in top_indices:
                top_polygons.append([(float(points[k][0]),float(points[k][1]))
                                     for k in indices[offset:offset+count]])
            offset+=count
        if not top_polygons:continue
        xmin=min(p[0] for poly in top_polygons for p in poly)
        xmax=max(p[0] for poly in top_polygons for p in poly)
        ymin=min(p[1] for poly in top_polygons for p in poly)
        ymax=max(p[1] for poly in top_polygons for p in poly)
        world=cache.GetLocalToWorldTransform(prim)

        def fits(vertices,avoid_running=False):
            for x,y in vertices:
                if not any(_inside((x,y),poly) for poly in top_polygons):return False
                if avoid_running:
                    wx=world.Transform(Gf.Vec3d(x,y,0))[0]
                    if 118.45<=wx<=120.35:return False
            return True

        details_path=str(prim.GetPath())+'/EscapeSurfaceDetails'
        if stage.GetPrimAtPath(details_path):stage.RemovePrim(details_path)
        UsdGeom.Xform.Define(stage,details_path)
        grit=[_Batch(),_Batch(),_Batch()]
        target=24 if prim.GetName().startswith('SafeWest') else 12
        made=0
        for attempt in range(target*16):
            if made>=target:break
            x,y=rng.uniform(xmin+.06,xmax-.06),rng.uniform(ymin+.06,ymax-.06)
            # Most deposits collect near panel fractures instead of even speckling.
            if rng.random()<.65:
                if rng.random()<.5:x=rng.choice((xmin,xmax))+rng.choice((-1,1))*rng.uniform(.08,.65)
                else:y=rng.choice((ymin,ymax))+rng.choice((-1,1))*rng.uniform(.08,.50)
            radius=rng.uniform(.018,.068)
            angle=rng.uniform(0,math.tau)
            ring=[(x+radius*rng.uniform(.65,1.0)*math.cos(angle+i*math.tau/5),
                   y+radius*rng.uniform(.65,1.0)*math.sin(angle+i*math.tau/5)) for i in range(5)]
            if not fits(ring,True):continue
            height=rng.uniform(.009,.038)
            vertices=[(px,py,.0015) for px,py in ring]+[(x+radius*.12,y-radius*.11,height)]
            faces=[(4,3,2,1,0)]+[(i,(i+1)%5,5) for i in range(5)]
            grit[made%3].add(vertices,faces)
            gravel_count+=1;made+=1
        for index,batch in enumerate(grit):
            write_mesh(details_path+f'/CentimeterGravel_{index}',batch,grit_materials[index])

        dust=_Batch()
        wanted=2 if prim.GetName().startswith('SafeWest') else 1
        made=0
        for attempt in range(24):
            if made>=wanted:break
            x,y=rng.uniform(xmin+.1,xmax-.1),rng.uniform(ymin+.1,ymax-.1)
            radius=rng.uniform(.18,.58)
            ring=[]
            for i in range(7):
                angle=i*math.tau/7
                reach=radius*rng.uniform(.57,1.0)
                ring.append((x+reach*math.cos(angle),y+reach*math.sin(angle)))
            if not fits(ring):continue
            dust.add([(x,y,.0010)]+[(px,py,.0010) for px,py in ring],
                     [(0,i+1,(i+1)%7+1) for i in range(7)])
            made+=1;ash_count+=1
        write_mesh(details_path+'/ThinIrregularAsh',dust,ash)

        if len(treated)%5==0:
            bars=_Batch()
            for attempt in range(12):
                x,y=rng.uniform(xmin+.2,xmax-.2),rng.uniform(ymin+.3,ymax-.3)
                length=rng.uniform(.28,.74);angle=rng.uniform(0,math.tau)
                end=(x+length*math.cos(angle),y+length*math.sin(angle))
                if not fits([(x,y),end],True):continue
                bars.beam((x,y,.008),(end[0],end[1],.008),.010,.010)
                rebar_count+=1
                if len(bars.counts)>=12:break
            write_mesh(details_path+'/LowRustedRebar',bars,rust)

    return {'root':ROOT,'road_plate_count':len(treated),'treated_plate_paths':treated,
            'asphalt_material':str(asphalt.GetPath()),'concrete_material':str(concrete.GetPath()),
            'texture':'Assets/weathered_concrete.png','texture_color_space':'sRGB',
            'wrap':'repeat','roughness':.96,'material_subset_family':'materialBind/nonOverlapping',
            'centimeter_gravel_count':gravel_count,'gravel_max_height_m':.038,
            'thin_ash_patches':ash_count,'low_rebar_pieces':rebar_count,
            'detail_mesh_count':detail_mesh_count,'running_band_avoided_x':[118.45,120.35],
            'notes':'All surface details use plate-local coordinates and inherit the existing motion. No plate/camera/physics transforms or animation channels were changed.'}
