"""Editable artistic Seattle context; locally authored geometry, not map data."""
import math
import random
from pxr import Gf, UsdGeom, UsdShade, Sdf, Vt

ROOT = '/SeattleRuins/SeattleContext'


def _material(stage, path, color, roughness=.85, metallic=0):
    mat = UsdShade.Material.Define(stage, path)
    shader = UsdShade.Shader.Define(stage, path+'/Surface')
    shader.CreateIdAttr('UsdPreviewSurface')
    shader.CreateInput('diffuseColor', Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color))
    shader.CreateInput('roughness', Sdf.ValueTypeNames.Float).Set(roughness)
    shader.CreateInput('metallic', Sdf.ValueTypeNames.Float).Set(metallic)
    mat.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), 'surface')
    return mat


class _Mesh:
    def __init__(self):
        self.points=[]; self.counts=[]; self.indices=[]; self.normals=[]

    def add(self, points, faces):
        offset=len(self.points)
        self.points.extend(points)
        for face in faces:
            self.counts.append(len(face)); self.indices.extend(offset+i for i in face)
            a,b,c=(Gf.Vec3d(*points[i]) for i in face[:3])
            n=Gf.Cross(b-a,c-a)
            self.normals.append(tuple(n.GetNormalized()) if n.GetLength()>1e-8 else (0,0,1))

    def box(self, center, size):
        x,y,z=center; a,b,c=(v*.5 for v in size)
        self.add([(x+sx*a,y+sy*b,z+sz*c) for sx,sy,sz in
                  [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),
                   (-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]],
                 [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])

    def lathe(self, profile, center=(0,0,0), segments=64):
        x,y,z=center; points=[]
        for radius,height in profile:
            points.extend((x+radius*math.cos(i*math.tau/segments),
                           y+radius*math.sin(i*math.tau/segments),z+height) for i in range(segments))
        faces=[]
        for row in range(len(profile)-1):
            for i in range(segments):
                j=(i+1)%segments; k=row*segments
                faces.append((k+i,k+j,k+segments+j,k+segments+i))
        self.add(points,faces)

    def tube(self, centers, radii, segments=8):
        points=[]
        for i,(center,radius) in enumerate(zip(centers,radii)):
            tangent=Gf.Vec3d(*(centers[min(i+1,len(centers)-1)][j]-centers[max(0,i-1)][j] for j in range(3))).GetNormalized()
            u=Gf.Cross(tangent,Gf.Vec3d(0,0,1))
            if u.GetLength()<.01: u=Gf.Vec3d(1,0,0)
            u=u.GetNormalized(); v=Gf.Cross(tangent,u).GetNormalized()
            for k in range(segments):
                angle=k*math.tau/segments
                p=Gf.Vec3d(*center)+radius*(math.cos(angle)*u+math.sin(angle)*v)
                points.append(tuple(p))
        faces=[]
        for i in range(len(centers)-1):
            for k in range(segments):
                j=(k+1)%segments; a=i*segments
                faces.append((a+k,a+j,a+segments+j,a+segments+k))
        faces.extend([tuple(reversed(range(segments))),tuple((len(centers)-1)*segments+k for k in range(segments))])
        self.add(points,faces)

    def write(self,stage,path,material):
        mesh=UsdGeom.Mesh.Define(stage,path)
        mesh.CreatePointsAttr(Vt.Vec3fArray(self.points))
        mesh.CreateFaceVertexCountsAttr(Vt.IntArray(self.counts))
        mesh.CreateFaceVertexIndicesAttr(Vt.IntArray(self.indices))
        mesh.CreateSubdivisionSchemeAttr('none')
        mesh.CreateNormalsAttr(Vt.Vec3fArray(self.normals)); mesh.SetNormalsInterpolation('uniform')
        UsdShade.MaterialBindingAPI.Apply(mesh.GetPrim()).Bind(material)
        return len(self.counts)


def build_seattle_context(stage, ground=22):
    """Build a recognizable 184m Space Needle and an invented ruined skyline.

    All coordinates are meters and Z-up.  The original Seattle source is never
    read or changed.  This root can be hidden or removed independently.
    """
    ground=float(ground)
    if stage.GetPrimAtPath(ROOT): stage.RemovePrim(ROOT)
    root=UsdGeom.Xform.Define(stage,ROOT).GetPrim()
    root.SetDocumentation('Artistic Seattle reconstruction, not surveyed map data. Space Needle proportions are approximate; skyline destruction and shoreline are invented. All geometry is local and editable.')
    looks=ROOT+'/Looks/'
    materials={
        'Steel':_material(stage,looks+'WeatheredWhiteSteel',(.48,.49,.48),.64,.28),
        'Roof':_material(stage,looks+'AgedSaucerRoof',(.30,.31,.30),.78,.3),
        'Glass':_material(stage,looks+'SootedObservationGlass',(.035,.045,.047),.32,.5),
        'Dark':_material(stage,looks+'CharredConcrete',(.065,.069,.068),.96),
        'Grey':_material(stage,looks+'WeatheredConcrete',(.125,.13,.128),.96),
        'Light':_material(stage,looks+'BrokenConcreteEdges',(.23,.23,.215),.93),
        'Ground':_material(stage,looks+'DampCityGround',(.105,.11,.10),.97),
        'Road':_material(stage,looks+'WetAsphalt',(.045,.05,.048),.68),
        'Water':_material(stage,looks+'ElliottBay',(.045,.065,.07),.24,.35),
    }
    batches={key:_Mesh() for key in materials}
    white=batches['Steel']; roof=batches['Roof']; glass=batches['Glass']
    # Six curved columns grouped into the landmark's three tapering legs.
    profile=[(0,23),(12,19),(30,13),(50,8.5),(70,6.6),(90,7.6),(110,10.8),(130,15.3),(143,18.0)]
    for leg in range(3):
        for side in (-1,1):
            angle=leg*math.tau/3+.3+side*.065
            centers=[(r*math.cos(angle),r*math.sin(angle),ground+z) for z,r in profile]
            white.tube(centers,[2.1,1.85,1.5,1.2,1.05,1.1,1.2,1.35,1.5],8)
    roof.lathe([(0,0),(32,0),(32,1.2),(28,2),(0,2)],center=(0,0,ground),segments=64)
    batches['Dark'].lathe([(0,0),(3.2,0),(3.2,141),(0,141)],center=(0,0,ground),segments=32)
    white.lathe([(0,137),(12,137),(15,140),(19.5,143),(21,146),(20.4,147.5)],center=(0,0,ground))
    glass.lathe([(19.8,147.5),(19.8,152.2)],center=(0,0,ground))
    white.lathe([(19.8,147),(21,147),(21,148),(19.8,148)],center=(0,0,ground))
    white.lathe([(19.8,152),(21.2,152),(21.2,153.2),(19.8,153.2)],center=(0,0,ground))
    roof.lathe([(21.2,153.2),(19,155),(16,157),(11,159.5),(5,161.5),(0,162)],center=(0,0,ground))
    white.lathe([(0,161),(3.5,161),(3.5,163),(1.3,165),(.55,182),(0,184)],center=(0,0,ground),segments=32)
    for i in range(48):
        a=i*math.tau/48
        white.tube([(19.85*math.cos(a),19.85*math.sin(a),ground+147.6),
                    (19.85*math.cos(a),19.85*math.sin(a),ground+152.1)],[.11,.11],4)
    # Dark wet land and a broad bay to the west.  The replacement ruins sit on
    # top of this context, so this broad terrain is slightly lower.
    batches['Ground'].box((880,-350,ground-2.7),(2060,3100,4))
    batches['Water'].box((-1500,-450,ground-15),(2700,4000,.3))
    for x in (80,255,450,680,940,1220):
        batches['Road'].box((x,-590,ground-.63),(20,2250,.08))
    for y in (-200,-430,-690,-980,-1270):
        batches['Road'].box((750,y,ground-.58),(1710,18,.08))
    # Several damaged piers along the invented shoreline.
    for i in range(8):
        batches['Dark'].box((-205,-210-i*150,ground-8),(120,35,5))
    rng=random.Random(21483)
    building_count=0
    for row in range(7):
        for col in range(8):
            x=350+col*125+rng.uniform(-28,28)
            y=-350-row*147+rng.uniform(-26,26)
            width=rng.uniform(39,76); depth=rng.uniform(43,88)
            # Central taller towers give a legible Seattle-like distant mass.
            height=rng.uniform(46,142)+(110 if 2<=col<=4 and 2<=row<=4 else 0)
            if (row,col)==(3,3): height=282
            z0=ground-.6
            target=batches['Grey' if rng.random()<.45 else 'Dark']
            top=[height+rng.uniform(-12,8) for _ in range(4)]
            corners=[(x-width/2,y-depth/2),(x+width/2,y-depth/2),
                     (x+width/2,y+depth/2),(x-width/2,y+depth/2)]
            # Leave one broken wall top, sloping exposed roof slabs, and voids.
            pts=[(a,b,z0) for a,b in corners]+[(a,b,z0+top[i]) for i,(a,b) in enumerate(corners)]
            target.add(pts,[(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
            inner=[(x+(a-x)*.70,y+(b-y)*.70,z0+top[i]-rng.uniform(3,10)) for i,(a,b) in enumerate(corners)]
            batches['Light'].add(pts[4:]+inner,[(0,1,5,4),(1,2,6,5),(2,3,7,6)])
            # Recessed dark window ribbons and projecting weathered floor edges.
            for floor in range(3,int(height/4.3)-2,3):
                z=z0+floor*4.3
                if z>z0+min(top)-7: continue
                for side in (-1,1):
                    batches['Glass'].box((x,y+side*(depth/2+.05),z),(width*.90,.12,2.0))
                    batches['Glass'].box((x+side*(width/2+.05),y,z),(.12,depth*.90,2.0))
            for k in range(rng.randrange(2,5)):
                bx=x+rng.uniform(-width*.35,width*.35); by=y+rng.uniform(-depth*.35,depth*.35)
                batches['Dark'].box((bx,by,z0+min(top)+rng.uniform(0,7)),(rng.uniform(2,6),rng.uniform(2,6),rng.uniform(8,20)))
            building_count+=1
    # Lower, broken neighborhood masses carry the skyline toward the landmark.
    for i in range(22):
        x=rng.uniform(100,600); y=rng.uniform(-270,-80)
        h=rng.uniform(9,32)
        batches['Dark'].box((x,y,ground+h/2),(rng.uniform(22,49),rng.uniform(24,52),h))
    total=0
    for name,batch in batches.items():
        total+=batch.write(stage,ROOT+'/'+name,materials[name])
    return {'root_path':ROOT,'source':'editable artistic reconstruction; not map data',
            'space_needle_position':[0,0,ground],'space_needle_height_m':184,
            'downtown_buildings':building_count,'face_count':total}
