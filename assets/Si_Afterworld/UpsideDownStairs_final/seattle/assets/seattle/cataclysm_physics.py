"""Real CPU PhysX toppling/falling rig and deterministic transform recording.

setup_physics() authors only /SeattleRuins/Cataclysm/Physics.
bake_physics() runs the installed PhysX solver, samples its world poses, writes
local USD transforms and disables the recorded rigid bodies for clean replay.
It never synthesizes a falling trajectory or modifies the source city file.
"""
import math
import random

from pxr import Gf, Sdf, Usd, UsdGeom, UsdPhysics, UsdShade, UsdUtils

ROOT='/SeattleRuins/Cataclysm/Physics'
TOP=22.0
BOTTOM=-450.0
try:
    from pxr import PhysxSchema
except ImportError:
    PhysxSchema=None


def chasm_edges(y):
    center=160.0+.24*y+40.0*math.sin(y/230.0)
    half=122.0+22.0*math.sin(y/230.0+.1)+18.0*math.sin(y/93.0)**2
    return center-half,center+half


def _vec3(value):
    try:return [float(value[i]) for i in range(3)]
    except TypeError:return [float(value.x),float(value.y),float(value.z)]


def _quat(value):
    return Gf.Quatf(float(value.GetReal()),Gf.Vec3f(value.GetImaginary()))


def _rotation(x=0,y=0,z=0):
    return (Gf.Rotation(Gf.Vec3d(1,0,0),x)*Gf.Rotation(Gf.Vec3d(0,1,0),y)
            *Gf.Rotation(Gf.Vec3d(0,0,1),z)).GetQuat()


def _pose(prim,position,orientation=None):
    xf=UsdGeom.Xformable(prim)
    xf.ClearXformOpOrder()
    xf.AddTranslateOp(precision=UsdGeom.XformOp.PrecisionDouble).Set(Gf.Vec3d(*position))
    xf.AddOrientOp(precision=UsdGeom.XformOp.PrecisionFloat).Set(
        _quat(orientation) if orientation is not None else Gf.Quatf(1))


def _physx_api(prim,name):
    if PhysxSchema is not None and hasattr(PhysxSchema,name):
        return getattr(PhysxSchema,name).Apply(prim)
    return None


def _cube(stage,path,position,size,invisible=False):
    cube=UsdGeom.Cube.Define(stage,path)
    cube.CreateSizeAttr(1.0)
    cube.AddTranslateOp().Set(Gf.Vec3d(*position))
    cube.AddScaleOp().Set(Gf.Vec3f(*size))
    if invisible:cube.CreateVisibilityAttr(UsdGeom.Tokens.invisible)
    return cube.GetPrim()


def _collision(prim,material,scene_path):
    api=UsdPhysics.CollisionAPI.Apply(prim)
    api.CreateCollisionEnabledAttr(True)
    if hasattr(api,'CreateSimulationOwnerRel'):
        api.CreateSimulationOwnerRel().SetTargets([Sdf.Path(scene_path)])
    UsdShade.MaterialBindingAPI.Apply(prim).Bind(material,materialPurpose='physics')
    physx=_physx_api(prim,'PhysxCollisionAPI')
    if physx is not None:
        physx.CreateContactOffsetAttr(.06)
        physx.CreateRestOffsetAttr(.0)


def _body(stage,path,position,orientation,size,mass,velocity,angular,material,scene_path):
    prim=UsdGeom.Xform.Define(stage,path).GetPrim()
    _pose(prim,position,orientation)
    rb=UsdPhysics.RigidBodyAPI.Apply(prim)
    rb.CreateRigidBodyEnabledAttr(True)
    rb.CreateKinematicEnabledAttr(False)
    rb.CreateVelocityAttr(Gf.Vec3f(*velocity))
    rb.CreateAngularVelocityAttr(Gf.Vec3f(*angular))
    if hasattr(rb,'CreateSimulationOwnerRel'):
        rb.CreateSimulationOwnerRel().SetTargets([Sdf.Path(scene_path)])
    inertia=UsdPhysics.MassAPI.Apply(prim)
    inertia.CreateMassAttr(float(mass))
    inertia.CreateCenterOfMassAttr(Gf.Vec3f(0))
    collider=_cube(stage,path+'/CollisionProxy',(0,0,0),size,invisible=True)
    _collision(collider,material,scene_path)
    extra=_physx_api(prim,'PhysxRigidBodyAPI')
    if extra is not None:
        extra.CreateEnableCCDAttr(True)
        extra.CreateSolverPositionIterationCountAttr(16)
        extra.CreateSolverVelocityIterationCountAttr(6)
        extra.CreateMaxDepenetrationVelocityAttr(3.0)
        extra.CreateLinearDampingAttr(.015)
        extra.CreateAngularDampingAttr(.025)
    contact=_physx_api(prim,'PhysxContactReportAPI')
    if contact is not None:contact.CreateThresholdAttr(0.0)
    return prim


def _source_candidates(stage,falling_sources):
    if falling_sources is not None:
        result=[]
        for item in falling_sources:
            path=item.get('path',item.get('source')) if isinstance(item,dict) else str(item)
            prim=stage.GetPrimAtPath(path or '')
            if prim:result.append(prim)
        return result
    parent=stage.GetPrimAtPath('/SeattleRuins/Expansion/Districts')
    candidates=[]
    if parent:
        for prim in Usd.PrimRange(parent):
            if prim.IsInstance() and '/Prototypes/' not in str(prim.GetPath()):
                candidates.append(prim)
    if not candidates:
        parent=stage.GetPrimAtPath('/SeattleRuins/WastelandArchitecture/Buildings')
        candidates=list(parent.GetChildren()) if parent else []
    return candidates


def setup_physics(stage,falling_sources=None,support_paths=None,slab_count=100):
    """Create eight unstable towers plus independent rigid concrete fragments.

    falling_sources accepts prim paths or dictionaries containing 'path'.
    The input objects are referenced, never moved/hidden here; source_to_hide is
    returned for the caller's new-layer visibility overrides. support_paths is
    accepted for coordination; local analytic ledges match the chasm curve and
    avoid assigning collision to any legacy intact ground spanning the valley.
    """
    rng=random.Random(20120031)
    candidates=_source_candidates(stage,falling_sources)
    if not candidates:
        raise RuntimeError('No existing ruined building sources were supplied or found')
    cache=UsdGeom.BBoxCache(Usd.TimeCode.Default(),[UsdGeom.Tokens.default_],
                           useExtentsHint=True,ignoreVisibility=True)
    xform_cache=UsdGeom.XformCache(Usd.TimeCode.Default())
    infos=[]
    for prim in candidates:
        box=cache.ComputeWorldBound(prim).ComputeAlignedRange()
        if box.IsEmpty():continue
        lo,hi=box.GetMin(),box.GetMax()
        size=[float(hi[i]-lo[i]) for i in range(3)]
        if min(size)<1:continue
        center=[float((hi[i]+lo[i])*.5) for i in range(3)]
        infos.append({'prim':prim,'center':center,'size':size,
                      'world':xform_cache.GetLocalToWorldTransform(prim)})
    if not infos:raise RuntimeError('Supplied building sources have no usable visible geometry bounds')
    # Prefer fully material-contained masonry instances, never resurrect the
    # original hidden, structural-only Destruction shell when city instances exist.
    expanded=[item for item in infos if '/Expansion/Districts/' in str(item['prim'].GetPath())
              and item['prim'].IsInstance()]
    if expanded:infos=expanded
    # Prefer high, detailed masonry rather than low warehouse blocks.
    infos.sort(key=lambda item:item['size'][2],reverse=True)
    if stage.GetPrimAtPath(ROOT):stage.RemovePrim(ROOT)
    physics_root=UsdGeom.Xform.Define(stage,ROOT)
    physics_root.SetResetXformStack(True)  # explicit world-coordinate simulation space
    scene_path=ROOT+'/Scene'
    scene=UsdPhysics.Scene.Define(stage,scene_path)
    scene.CreateGravityDirectionAttr(Gf.Vec3f(0,0,-1))
    scene.CreateGravityMagnitudeAttr(9.81)
    scene_extra=_physx_api(scene.GetPrim(),'PhysxSceneAPI')
    if scene_extra is not None:
        scene_extra.CreateEnableGPUDynamicsAttr(False)
        scene_extra.CreateBroadphaseTypeAttr('SAP')
        scene_extra.CreateSolverTypeAttr('TGS')
        scene_extra.CreateEnableCCDAttr(True)
        scene_extra.CreateTimeStepsPerSecondAttr(120)

    contact_material=UsdShade.Material.Define(stage,ROOT+'/Materials/ConcreteContact')
    friction=UsdPhysics.MaterialAPI.Apply(contact_material.GetPrim())
    friction.CreateStaticFrictionAttr(.55)
    friction.CreateDynamicFrictionAttr(.43)
    friction.CreateRestitutionAttr(.07)
    top_y=(-320.,-150.,20.,200.,400.,-240.,110.,310.)
    heights=(140.,122.,102.,86.,130.,78.,110.,94.)
    tower_paths=[];fragments=[];source_to_hide=[];tower_info=[];ledge_paths=[]
    actual_supports=[]
    for i,source_path in enumerate(support_paths or []):
        source=stage.GetPrimAtPath(str(source_path))
        if not source or not source.IsA(UsdGeom.Mesh):continue
        target=stage.DefinePrim(ROOT+f'/Static/TerrainCollider_{i+1:02d}','Mesh')
        target.GetReferences().AddInternalReference(source.GetPath())
        xf=UsdGeom.Xformable(target)
        xf.ClearXformOpOrder()
        xf.AddTransformOp(opSuffix='supportWorld').Set(xform_cache.GetLocalToWorldTransform(source))
        UsdGeom.Imageable(target).CreateVisibilityAttr(UsdGeom.Tokens.invisible)
        _collision(target,contact_material,scene_path)
        UsdPhysics.MeshCollisionAPI.Apply(target).CreateApproximationAttr('none')
        actual_supports.append(str(source_path))
        ledge_paths.append(str(target.GetPath()))

    for i,y in enumerate(top_y):
        source=infos[i%len(infos)]
        side=1 if i%2==0 else -1  # west -> +X, east -> -X
        left,right=chasm_edges(y)
        lip=left if side>0 else right
        width,depth,old_height=source['size']
        height=heights[i]
        # Slightly over-half cantilevered: COM outside support makes toppling real.
        x=lip+side*min(4.5,width*.08)
        tilt=3.2*side
        z=TOP+.5*height*math.cos(math.radians(tilt))+.5*width*abs(math.sin(math.radians(tilt)))+.15
        path=ROOT+f'/Dynamic/Tower_{i+1:02d}'
        size=(width*.94,depth*.94,height*.98)
        mass=width*depth*height*145.0
        body=_body(stage,path,(x,y,z),_rotation(y=tilt),size,mass,
                   (side*rng.uniform(2.8,4.6),rng.uniform(-.6,.6),0),
                   (rng.uniform(-2,2),side*rng.uniform(22,36),rng.uniform(-2,2)),
                   contact_material,scene_path)
        graphics=UsdGeom.Xform.Define(stage,path+'/Building')
        graphics.GetPrim().GetReferences().AddInternalReference(source['prim'].GetPath())
        graphics.GetPrim().SetInstanceable(True)
        graphics.ClearXformOpOrder()
        # The reference's site transform is replaced by a COM-relative matrix.
        relative=(source['world']*Gf.Matrix4d().SetTranslate(-Gf.Vec3d(*source['center']))
                  *Gf.Matrix4d().SetScale(Gf.Vec3d(1,1,height/old_height)))
        graphics.AddTransformOp(opSuffix='rigLocal').Set(relative)
        graphics.CreateVisibilityAttr(UsdGeom.Tokens.inherited)
        tower_paths.append(path)
        source_to_hide.append(str(source['prim'].GetPath()))
        tower_info.append({'path':path,'source':str(source['prim'].GetPath()),
                           'side':'west' if side>0 else 'east','lip_x':lip,
                           'initial_com':[x,y,z],'height_m':height,'mass_kg':mass})
        # Short static ledge matching this edge; no hidden support spans the gap.
        if not actual_supports:
            support=_cube(stage,ROOT+f'/Static/Ledge_{i+1:02d}',
                          (lip-side*46,y,TOP-7),(92,max(depth+20,82),14),True)
            _collision(support,contact_material,scene_path)
            ledge_paths.append(str(support.GetPath()))

    # A floor at the real canyon bottom permits genuine impacts and settling.
    if not any('floor' in path.lower() or 'bottom' in path.lower() for path in actual_supports):
        floor=_cube(stage,ROOT+'/Static/CanyonBottom',(100,0,BOTTOM-4),(2000,2400,8),True)
        _collision(floor,contact_material,scene_path)
        ledge_paths.append(str(floor.GetPath()))
    materials=[stage.GetPrimAtPath('/SeattleRuins/WastelandArchitecture/Looks/'+name)
               for name in ('ConcreteAsh','ConcreteDust','ConcreteExposed','Masonry')]
    materials=[UsdShade.Material(p) for p in materials if p]
    for i in range(int(slab_count)):
        cluster=i%len(tower_info)
        entry=tower_info[cluster];side=1 if entry['side']=='west' else -1
        y=entry['initial_com'][1]+rng.uniform(-26,26)
        left,right=chasm_edges(y);lip=left if side>0 else right
        # A mixture of supported fragments and already overhanging slabs.
        x=lip+side*rng.uniform(-5,25)
        large=i<24
        size=(rng.uniform(7,17) if large else rng.uniform(2,7),
              rng.uniform(4,11) if large else rng.uniform(1.8,6),
              rng.uniform(.9,2.8) if large else rng.uniform(.6,2.0))
        z=TOP+size[2]*.5+rng.uniform(.2,18)
        path=ROOT+f'/Dynamic/Fragment_{i+1:03d}'
        body=_body(stage,path,(x,y,z),_rotation(rng.uniform(-20,20),rng.uniform(-20,20),rng.uniform(0,360)),
                   size,math.prod(size)*1800,(side*rng.uniform(3,10),rng.uniform(-3,3),rng.uniform(0,3)),
                   (rng.uniform(-55,55),side*rng.uniform(15,65),rng.uniform(-25,25)),
                   contact_material,scene_path)
        hx,hy,hz=(v*.5 for v in size)
        outline=[(-hx,-hy),(hx*.73,-hy),(hx,hy*.12),(hx*.70,hy),(-hx,hy*.80)]
        points=[Gf.Vec3f(x,y,z) for z in (-hz,hz) for x,y in outline]
        visual=UsdGeom.Mesh.Define(stage,path+'/BrokenConcrete')
        visual.CreatePointsAttr(points)
        faces=[(4,3,2,1,0),(5,6,7,8,9)]+[(j,(j+1)%5,(j+1)%5+5,j+5) for j in range(5)]
        visual.CreateFaceVertexCountsAttr([len(f) for f in faces])
        visual.CreateFaceVertexIndicesAttr([v for f in faces for v in f])
        visual.CreateSubdivisionSchemeAttr(UsdGeom.Tokens.none)
        if materials:UsdShade.MaterialBindingAPI.Apply(visual.GetPrim()).Bind(materials[i%len(materials)])
        fragments.append(path)
    return {'root':ROOT,'scene_path':scene_path,'body_paths':tower_paths+fragments,
            'tower_paths':tower_paths,'fragment_paths':fragments,'tower_count':len(tower_paths),
            'fragment_count':len(fragments),'source_to_hide':list(dict.fromkeys(source_to_hide)),
            'tower_info':tower_info,'static_collider_paths':ledge_paths,
            'support_geometry_source_paths':list(support_paths or []),
            'gravity_m_s2':9.81,'cpu_physics':True,'seed':20120031,
            'note':'Eight whole-building rigid bodies and independent slab fragments; real dynamics, not procedural mesh fracture.'}


async def bake_physics(stage,rig_or_body_path_list,frames=288,fps=24,substeps=5,progress_callback=None):
    """Run fixed-step PhysX and record 0..frames as local USD pose samples.

    Also works for an independently authored small rigid-body probe: pass its
    prim path list. No scene is auto-saved. Caller's current edit layer receives
    recorded attributes, allowing a new cataclysm layer without changing bases.
    """
    import asyncio
    import carb.settings
    import omni.kit.app
    import omni.physx
    import omni.timeline
    paths=list(rig_or_body_path_list.get('body_paths',[]) if isinstance(rig_or_body_path_list,dict)
               else rig_or_body_path_list)
    if not paths:raise ValueError('No rigid-body paths were supplied for simulation')
    dt=1.0/(float(fps)*int(substeps))
    if dt>1.0/60.0+1e-12:raise ValueError('Use enough substeps to keep dt <= 1/60 second')
    app=omni.kit.app.get_app()
    timeline=omni.timeline.get_timeline_interface()
    timeline.stop()
    await app.next_update_async()
    simulation=omni.physx.get_physx_simulation_interface()
    physx=omni.physx.get_physx_interface()
    settings=carb.settings.get_settings()
    keys=('/physics/updateToUsd','/physics/fabricEnabled')
    old_settings={key:settings.get(key) for key in keys}
    records={path:[] for path in paths}
    parent_inverse={}
    world_cache=UsdGeom.XformCache(Usd.TimeCode.Default())
    initial={}
    for path in paths:
        prim=stage.GetPrimAtPath(path)
        parent_inverse[path]=world_cache.GetLocalToWorldTransform(prim.GetParent()).GetInverse()
        m=world_cache.GetLocalToWorldTransform(prim)
        q=m.ExtractRotationQuat()
        initial[path]={'position':list(m.ExtractTranslation()),
                       'rotation':[float(q.GetImaginary()[j]) for j in range(3)]+[float(q.GetReal())]}
        records[path].append(initial[path])
    contact_events=contact_points=0
    steps=0
    try:
        for key in keys:settings.set(key,False)
        stage_id=UsdUtils.StageCache.Get().Insert(stage).ToLongInt()
        if not simulation.attach_stage(stage_id):
            raise RuntimeError('PhysX could not attach the supplied USD stage')
        physx.start_simulation()
        for frame in range(1,int(frames)+1):
            for _ in range(int(substeps)):
                simulation.simulate(dt,steps*dt)
                simulation.fetch_results()
                steps+=1
                try:
                    contact=simulation.get_contact_report()
                    if contact is not None and len(contact)==2:
                        headers,data=contact
                        contact_events+=len(headers);contact_points+=len(data)
                except (TypeError,AttributeError,ValueError):
                    pass
            for path in paths:
                value=physx.get_rigidbody_transformation(path)
                if not value.get('ret_val'):
                    raise RuntimeError('PhysX did not create a dynamic actor for '+path)
                rotation=value['rotation']
                records[path].append({'position':_vec3(value['position']),
                                      'rotation':[float(rotation[j]) for j in range(4)]})
            if frame%8==0:
                if progress_callback is not None:
                    value=progress_callback({'frame':frame,'frames':int(frames),'simulation_steps':steps})
                    if hasattr(value,'__await__'):await value
                await app.next_update_async()
        simulation.detach_stage()
    finally:
        if simulation.get_attached_stage():simulation.detach_stage()
        for key,value in old_settings.items():
            if value is None:settings.destroy_item(key)
            else:settings.set(key,value)

    stage.SetStartTimeCode(0)
    stage.SetEndTimeCode(int(frames))
    stage.SetFramesPerSecond(float(fps))
    stage.SetTimeCodesPerSecond(float(fps))
    summaries=[]
    for path in paths:
        prim=stage.GetPrimAtPath(path)
        xf=UsdGeom.Xformable(prim)
        translate=prim.GetAttribute('xformOp:translate')
        orient=prim.GetAttribute('xformOp:orient')
        if not translate or not orient:
            # Probe objects may use another op layout; preserve default pose.
            default=world_cache.GetLocalToWorldTransform(prim)*parent_inverse[path]
            _pose(prim,default.ExtractTranslation(),default.ExtractRotationQuat())
            translate=prim.GetAttribute('xformOp:translate');orient=prim.GetAttribute('xformOp:orient')
        previous=None
        for frame,value in enumerate(records[path]):
            x,y,z,w=value['rotation']
            world=Gf.Matrix4d().SetRotate(Gf.Quatd(w,Gf.Vec3d(x,y,z)))
            world.SetTranslateOnly(Gf.Vec3d(*value['position']))
            local=world*parent_inverse[path]
            q=local.ExtractRotationQuat()
            components=[float(q.GetReal())]+list(q.GetImaginary())
            if previous is not None and sum(a*b for a,b in zip(previous,components))<0:
                components=[-v for v in components]
            previous=components
            translate.Set(local.ExtractTranslation(),Usd.TimeCode(frame))
            orient.Set(Gf.Quatf(components[0],Gf.Vec3f(*components[1:])),Usd.TimeCode(frame))
        UsdPhysics.RigidBodyAPI(prim).CreateRigidBodyEnabledAttr(False)
        first,last=records[path][0],records[path][-1]
        displacement=math.dist(first['position'],last['position'])
        dot=abs(sum(a*b for a,b in zip(first['rotation'],last['rotation'])))
        angle=math.degrees(2*math.acos(min(1,max(-1,dot))))
        summaries.append({'path':path,'initial_position':first['position'],
                          'final_position':last['position'],
                          'initial_rotation_xyzw':first['rotation'],
                          'final_rotation_xyzw':last['rotation'],
                          'displacement_m':displacement,
                          'vertical_drop_m':first['position'][2]-last['position'][2],
                          'lowest_com_z':min(v['position'][2] for v in records[path]),
                          'orientation_change_degrees':angle})
    return {'engine':'Installed NVIDIA PhysX CPU solver','body_count':len(paths),
            'fps':fps,'frames':int(frames),'samples_per_body':int(frames)+1,
            'duration_seconds':int(frames)/float(fps),'fixed_dt_seconds':dt,
            'physics_steps':steps,'contact_event_count':contact_events,
            'contact_point_count':contact_points,
            'max_displacement_m':max(s['displacement_m'] for s in summaries),
            'max_vertical_drop_m':max(s['vertical_drop_m'] for s in summaries),
            'baked_rigid_bodies_disabled':True,'bodies':summaries}
