"""Instance the existing detailed masonry buildings into eight ruined districts.

Only the requested expansion subtree is authored. Original architecture and
its materials are referenced, never rebuilt or edited. Prototype-local Looks
keep material relationships inside the instance reference scope.
"""
import math
import random

from pxr import Gf, Sdf, Usd, UsdGeom, UsdShade
from expansion_layout import (
    BLOCK_SIZE, GROUND, HERO_BOUNDS, LANDMARK_CLEAR_RADIUS, district_blocks,
)


def _district(x,y):
    if y >= 460:
        return 'NorthwestCivic' if x < 0 else 'NortheastCommercial'
    if y <= -420:
        if abs(x) < 305:
            return 'SouthernCivicRemnants'
        return 'SouthwestFoundries' if x < 0 else 'SoutheastTenements'
    if abs(x) < 305:
        return 'InnerNeighborhoods'
    return 'WesternWorkshops' if x < 0 else 'EasternArcades'


def _intersects(a,b,gap=0.0):
    return not (a[2]+gap <= b[0] or b[2]+gap <= a[0]
                or a[3]+gap <= b[1] or b[3]+gap <= a[1])


def _horizontal_bounds(low,high,position,scale,yaw):
    c,s=math.cos(math.radians(yaw)),math.sin(math.radians(yaw))
    points=[]
    for x in (low[0],high[0]):
        for y in (low[1],high[1]):
            sx,sy=x*scale[0],y*scale[1]
            points.append((position[0]+c*sx-s*sy,position[1]+s*sx+c*sy))
    return (min(p[0] for p in points),min(p[1] for p in points),
            max(p[0] for p in points),max(p[1] for p in points))


def _clear(bounds):
    # Preserve the landmark, axial approach and the original hero street.
    if bounds[0] < 30 and bounds[2] > -30:
        return False
    if _intersects(bounds,HERO_BOUNDS,2):
        return False
    near_x=max(bounds[0],0,-bounds[2])
    near_y=max(bounds[1],0,-bounds[3])
    if near_x*near_x+near_y*near_y < LANDMARK_CLEAR_RADIUS**2:
        return False
    # Reserved optional elevated-road lane on the eastern side.
    if bounds[0] < 562 and bounds[2] > 528:
        return False
    return True


def build_districts(stage,root='/SeattleRuins/Expansion/Districts'):
    path=Sdf.Path(root)
    if not path.IsAbsolutePath() or not path.IsPrimPath() or path==Sdf.Path.absoluteRootPath:
        raise ValueError('root must be an absolute non-root USD prim path')
    source_root=stage.GetPrimAtPath('/SeattleRuins/WastelandArchitecture/Buildings')
    if not source_root:
        raise RuntimeError('Existing WastelandArchitecture/Buildings is required; no base rebuild is performed')
    sources=[p for p in source_root.GetChildren() if p.IsA(UsdGeom.Xform)]
    if not sources:
        raise RuntimeError('The existing architecture contains no reusable building Xforms')
    if stage.GetPrimAtPath(path):
        stage.RemovePrim(path)
    destination=UsdGeom.Xform.Define(stage,path)
    destination.AddTranslateOp().Set(Gf.Vec3d(0,0,float(GROUND)))
    destination.GetPrim().SetDocumentation('Eight districts of real instanced ruined masonry. Original hero block, landmark plaza and central avenue remain clear. Deterministic seed 19630795. All bindings are local to the prototype reference scope.')
    prototypes_path=root+'/Prototypes'
    hidden=UsdGeom.Xform.Define(stage,prototypes_path)
    hidden.CreateVisibilityAttr(UsdGeom.Tokens.invisible)
    cache=UsdGeom.BBoxCache(0,[UsdGeom.Tokens.default_])
    prototypes=[]
    binding_repairs=0
    for source in sources:
        wrapper_path=prototypes_path+'/'+source.GetName()
        UsdGeom.Xform.Define(stage,wrapper_path)
        building_path=wrapper_path+'/Building'
        building=UsdGeom.Xform.Define(stage,building_path)
        building.GetPrim().GetReferences().AddInternalReference(source.GetPath())
        # Strong empty op order suppresses the original site's translation.
        building.ClearXformOpOrder()
        local=cache.ComputeUntransformedBound(source).ComputeAlignedRange()
        low,high=tuple(local.GetMin()),tuple(local.GetMax())
        if local.IsEmpty():
            continue
        remapped_materials={}
        for child in Usd.PrimRange(source):
            if not child.IsA(UsdGeom.Mesh):
                continue
            material,_relationship=UsdShade.MaterialBindingAPI(child).ComputeBoundMaterial()
            if not material:
                continue
            material_key=str(material.GetPath())
            if material_key not in remapped_materials:
                material_path=wrapper_path+'/Looks/'+material.GetPrim().GetName()
                local_material=UsdShade.Material.Define(stage,material_path)
                local_material.GetPrim().GetReferences().AddInternalReference(material.GetPath())
                remapped_materials[material_key]=local_material
            suffix=str(child.GetPath())[len(str(source.GetPath())):]
            target=stage.OverridePrim(building_path+suffix)
            UsdShade.MaterialBindingAPI.Apply(target).Bind(remapped_materials[material_key])
            binding_repairs+=1
        prototypes.append({'name':source.GetName(),'path':wrapper_path,
                           'source':str(source.GetPath()),'low':low,'high':high,
                           'height':high[2]-low[2]})

    rng=random.Random(19630795)
    placements=[]
    group_counts={}
    for block_index,(bx,by) in enumerate(district_blocks()):
        district=_district(bx,by)
        group_path=root+'/'+district
        UsdGeom.Xform.Define(stage,group_path)
        spots=((-36,-36),(36,-36),(-36,36),(36,36))
        if bx==600:
            spots=((-4,-38),(38,0),(-4,38))
        accepted=[]
        block_rotation=rng.uniform(-4.0,4.0)
        for slot,(ox,oy) in enumerate(spots):
            candidate=None
            for attempt in range(96):
                prototype=rng.choice(prototypes)
                target_horizontal_span=rng.uniform(55.0,62.0)
                if attempt>35:
                    target_horizontal_span*=.77
                if district in ('SouthwestFoundries','WesternWorkshops'):
                    scale_z=rng.uniform(.48,.92)
                elif district in ('NorthwestCivic','NortheastCommercial'):
                    scale_z=rng.uniform(.82,1.62)
                else:
                    scale_z=rng.uniform(.65,1.19)
                anisotropy=rng.uniform(.86,1.10)
                native_x=prototype['high'][0]-prototype['low'][0]
                native_y=prototype['high'][1]-prototype['low'][1]
                scale_xy=target_horizontal_span/max(native_x,native_y*anisotropy)
                scale=(scale_xy,scale_xy*anisotropy,scale_z)
                yaw=rng.choice((0,0,90,180,270))+block_rotation+rng.uniform(-5.0,5.0)
                position=(bx+ox+rng.uniform(-5,5),
                          min(698,by+oy+rng.uniform(-6,6)),.12)
                bounds=_horizontal_bounds(prototype['low'],prototype['high'],position,scale,yaw)
                margin=4.0
                if not (bx-BLOCK_SIZE[0]*.5+margin<=bounds[0]
                        and bounds[2]<=bx+BLOCK_SIZE[0]*.5-margin
                        and by-BLOCK_SIZE[1]*.5+margin<=bounds[1]
                        and bounds[3]<=by+BLOCK_SIZE[1]*.5-margin):
                    continue
                if not _clear(bounds) or any(_intersects(bounds,old,4) for old in accepted):
                    continue
                candidate=(prototype,position,scale,yaw,bounds)
                break
            if candidate is None:
                continue
            prototype,position,scale,yaw,bounds=candidate
            number=len(placements)+1
            instance_path=group_path+f'/Ruin_{number:03d}_{prototype["name"]}'
            instance=UsdGeom.Xform.Define(stage,instance_path)
            instance.GetPrim().GetReferences().AddInternalReference(Sdf.Path(prototype['path']))
            instance.ClearXformOpOrder()
            transform=Gf.Transform()
            transform.SetScale(Gf.Vec3d(*scale))
            transform.SetRotation(Gf.Rotation(Gf.Vec3d(0,0,1),yaw))
            transform.SetTranslation(Gf.Vec3d(*position))
            instance.AddTransformOp(opSuffix='districtPlacement').Set(transform.GetMatrix())
            instance.GetPrim().SetInstanceable(True)
            accepted.append(bounds)
            group_counts[district]=group_counts.get(district,0)+1
            placements.append({'path':instance_path,'source':prototype['source'],
                               'position':[position[0],position[1],position[2]+GROUND],
                               'scale':list(scale),'yaw_degrees':yaw,
                               'bounds_xy':list(bounds),'block_center':[bx,by]})

    # Confirm at least one descendant proxy has an actual composed material.
    checked_mesh=None
    checked_material=None
    if placements:
        first=stage.GetPrimAtPath(placements[0]['path'])
        for child in Usd.PrimRange(first,Usd.TraverseInstanceProxies()):
            if child.IsA(UsdGeom.Mesh):
                material,_relationship=UsdShade.MaterialBindingAPI(child).ComputeBoundMaterial()
                checked_mesh=str(child.GetPath())
                checked_material=str(material.GetPath()) if material else None
                if not material:
                    raise RuntimeError('An instanced masonry mesh lost its local material binding')
                break
    cache.Clear()
    bounds=cache.ComputeWorldBound(destination.GetPrim()).ComputeAlignedRange()
    return {'root':root,'district_count':len(group_counts),'districts':group_counts,
            'added_building_count':len(placements),'prototype_count':len(prototypes),
            'instanceable':True,'seed':19630795,'shared_ground_height':GROUND,
            'prototype_binding_overrides':binding_repairs,
            'verified_instance_mesh':checked_mesh,'verified_instance_material':checked_material,
            'world_bounds':{'min':list(bounds.GetMin()),'max':list(bounds.GetMax())},
            'placements':placements,
            'preserved':{'hero_bounds':list(HERO_BOUNDS),'landmark_clear_radius':LANDMARK_CLEAR_RADIUS,
                         'central_axis_half_width':30,'eastern_reserved_lane_x':[528,562]},
            'notes':'Real internal-reference instancing; no billboard, floor, camera, light or original architecture edits.'}
