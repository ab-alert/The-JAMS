"""World-scaled texture coordinates and weathered surfaces for editable USD."""
from pathlib import Path
from pxr import Gf,Sdf,UsdGeom,UsdShade


def apply_weathered_materials(stage,root_prefix=None):
    root=Path(__file__).resolve().parent
    texture='Assets/weathered_concrete.png'
    if not (root/texture).is_file():
        return {'textured':False,'reason':'texture not yet available'}
    count=0
    for prim in stage.Traverse():
        if root_prefix and not str(prim.GetPath()).startswith(root_prefix+'/'):
            continue
        if not prim.IsA(UsdShade.Material):
            continue
        name=prim.GetName().lower()
        if any(token in name for token in ('smoke','volume','glass','windowblack','water')):
            continue
        material=UsdShade.Material(prim)
        shaders=[p for p in prim.GetChildren() if p.IsA(UsdShade.Shader) and UsdShade.Shader(p).GetIdAttr().Get()=='UsdPreviewSurface']
        if not shaders:
            continue
        shader=UsdShade.Shader(shaders[0])
        is_metal=any(token in name for token in ('rust','car','steel','iron','bus'))
        material_texture='Assets/rusted_metal.png' if is_metal and (root/'Assets/rusted_metal.png').is_file() else texture
        if is_metal:
            tint=(.92,.85,.70)
        elif root_prefix and '/Infrastructure/Looks/' in str(prim.GetPath()) and 'concrete' in name:
            tint=(.26,.28,.23) if 'soot' in name else (.45,.47,.40)
        elif root_prefix and '/RuinFields/Looks/' in str(prim.GetPath()):
            tint=(.46,.44,.36)
        elif root_prefix and 'soot' in name:
            tint=(.30,.32,.27)
        elif root_prefix and 'concrete' in name:
            tint=(.74,.76,.69)
        elif 'asphalt' in name or 'road' in name or name in ('dark','blacksteel'):
            tint=(.38,.39,.32)
        elif any(token in name for token in ('masonry','brick','sand')):
            tint=(.92,.76,.53)
        elif 'crack' in name or 'tyre' in name:
            continue
        else:
            tint=(.92,.93,.88)
        reader=UsdShade.Shader.Define(stage,str(prim.GetPath())+'/WeatheredUV')
        reader.CreateIdAttr('UsdPrimvarReader_float2')
        reader.CreateInput('varname',Sdf.ValueTypeNames.Token).Set('st')
        reader.CreateOutput('result',Sdf.ValueTypeNames.Float2)
        tex=UsdShade.Shader.Define(stage,str(prim.GetPath())+'/WeatheredTexture')
        tex.CreateIdAttr('UsdUVTexture')
        tex.CreateInput('file',Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath(material_texture))
        tex.CreateInput('sourceColorSpace',Sdf.ValueTypeNames.Token).Set('sRGB')
        tex.CreateInput('wrapS',Sdf.ValueTypeNames.Token).Set('repeat')
        tex.CreateInput('wrapT',Sdf.ValueTypeNames.Token).Set('repeat')
        tex.CreateInput('scale',Sdf.ValueTypeNames.Float4).Set(Gf.Vec4f(*tint,1))
        tex.CreateInput('st',Sdf.ValueTypeNames.Float2).ConnectToSource(reader.ConnectableAPI(),'result')
        tex.CreateOutput('rgb',Sdf.ValueTypeNames.Float3)
        shader.CreateInput('diffuseColor',Sdf.ValueTypeNames.Color3f).ConnectToSource(tex.ConnectableAPI(),'rgb')
        shader.CreateInput('roughness',Sdf.ValueTypeNames.Float).Set(.91 if 'rust' not in name else .82)
        count+=1
    meshes=0
    cache=UsdGeom.XformCache()
    for prim in stage.Traverse():
        if root_prefix and not str(prim.GetPath()).startswith(root_prefix+'/'):
            continue
        if not prim.IsA(UsdGeom.Mesh):
            continue
        mesh=UsdGeom.Mesh(prim)
        points=mesh.GetPointsAttr().Get()
        counts=mesh.GetFaceVertexCountsAttr().Get()
        indices=mesh.GetFaceVertexIndicesAttr().Get()
        if not points or not counts:
            continue
        matrix=cache.GetLocalToWorldTransform(prim)
        world=[matrix.Transform(Gf.Vec3d(*p)) for p in points]
        uv=[];offset=0
        for n in counts:
            face=[world[indices[offset+i]] for i in range(n)]
            offset+=n
            normal=Gf.Cross(face[1]-face[0],face[2]-face[0])
            dominant=max(range(3),key=lambda i:abs(normal[i]))
            for p in face:
                if dominant==0:
                    uv.append(Gf.Vec2f(p[1]/3.0,p[2]/3.0))
                elif dominant==1:
                    uv.append(Gf.Vec2f(p[0]/3.0,p[2]/3.0))
                else:
                    uv.append(Gf.Vec2f(p[0]/4.0,p[1]/4.0))
        UsdGeom.PrimvarsAPI(prim).CreatePrimvar('st',Sdf.ValueTypeNames.TexCoord2fArray,UsdGeom.Tokens.faceVarying).Set(uv)
        meshes+=1
    return {'textured':True,'materials':count,'uv_meshes':meshes,'texture':texture}
