"""Cool disaster daylight and mineral cliff textures, in the new layer only."""
from pxr import Gf,UsdGeom,UsdShade


def apply_look(stage):
    for path,color,intensity in (
        ('/SeattleReference/Lighting/OvercastFill',(.58,.74,1.40),1200),
        ('/SeattleRuins/Atmosphere/ColdBreakInClouds',(.79,.88,1.0),1800),
        ('/SeattleRuins/Atmosphere/StreetAmbientFill',(.66,.77,.94),600),
    ):
        prim=stage.GetPrimAtPath(path)
        if prim:
            prim.GetAttribute('inputs:color').Set(Gf.Vec3f(*color))
            prim.GetAttribute('inputs:intensity').Set(float(intensity))
    for path in ('/SeattleRuins/Atmosphere','/SeattleRuins/Expansion/Atmosphere'):
        parent=stage.GetPrimAtPath(path)
        if parent:
            for prim in parent.GetChildren():
                if prim.GetTypeName()=='Cube':UsdGeom.Imageable(prim).CreateVisibilityAttr('invisible')
    root='/SeattleRuins/Cataclysm/Terrain'
    colors={}
    parent=stage.GetPrimAtPath(root+'/Looks')
    if parent:
        for material in parent.GetChildren():
            for child in material.GetChildren():
                if child.IsA(UsdShade.Shader):
                    shader=UsdShade.Shader(child)
                    if shader.GetIdAttr().Get()=='UsdPreviewSurface':
                        value=shader.GetInput('diffuseColor').Get()
                        if value:colors[str(material.GetPath())]=tuple(value)
    from wasteland_materials import apply_weathered_materials
    result=apply_weathered_materials(stage,root_prefix=root)
    for path,color in colors.items():
        texture=stage.GetPrimAtPath(path+'/WeatheredTexture')
        if texture:
            scale=[min(.95,max(.16,float(c)*2.1)) for c in color]
            UsdShade.Shader(texture).GetInput('scale').Set(Gf.Vec4f(*scale,1))
    return result


def renderer_settings(settings):
    from ruins_atmosphere import apply_renderer_settings
    apply_renderer_settings(settings)
    for key,value in {
        '/rtx/fog/fogColor':[.34,.41,.48],
        '/rtx/fog/fogStartHeight':10.0,
        '/rtx/fog/fogHeightDensity':.00016,
        '/rtx/fog/fogHeightFalloff':.008,
        '/rtx/fog/fogStartDist':80.0,
        '/rtx/fog/fogEndDist':3000.0,
        '/rtx/fog/fogDistanceDensity':.14,
        '/rtx/pathtracing/totalSpp':64,
        '/persistent/app/viewport/camMoveVelocity':.4,
    }.items():settings.set(key,value)
