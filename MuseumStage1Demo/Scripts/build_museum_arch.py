"""Build a continuous masonry arch. Run with Blender --background --python ... -- target.fbx."""
from pathlib import Path
import math
import sys

import bmesh
import bpy

out = Path(sys.argv[sys.argv.index('--')+1])
out.parent.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
parts=[]
materials=[]
for name,color in [
    ('Arch_Limestone',(.59,.49,.37,1)), ('Arch_DressedStone',(.74,.66,.52,1)),
    ('Arch_ShadowStone',(.23,.20,.16,1)), ('Arch_Bronze',(.33,.23,.10,1)),
]:
    mat=bpy.data.materials.new(name)
    mat.diffuse_color=color
    materials.append(mat)


def arc(radius_x,rise,spring=3.18,count=64):
    return [(radius_x*math.cos(math.pi*(1-i/count)),spring+rise*math.sin(math.pi*(1-i/count)))
            for i in range(count+1)]


def profile(name,points,faces,depth,mat,bevel=0.,smooth_edges=()):
    vertices=[(x,y,z) for y in depth for x,z in points]
    n=len(points)
    back_faces=[tuple(index+n for index in reversed(f)) for f in faces]
    outline={tuple(sorted((f[i],f[(i+1)%len(f)]))) for f in faces for i in range(len(f))}
    boundary=[(a,b) for a,b in outline if sum(
        any({f[i],f[(i+1)%len(f)]}=={a,b} for i in range(len(f))) for f in faces)==1]
    edge_faces=[(a,b,b+n,a+n) for a,b in boundary]
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(vertices,[],faces+back_faces+edge_faces)
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    assert all(edge.is_manifold for edge in bm.edges), name
    bm.to_mesh(mesh)
    bm.free()
    obj=bpy.data.objects.new(name,mesh)
    bpy.context.collection.objects.link(obj)
    for m in materials:
        mesh.materials.append(m)
    for i,face in enumerate(mesh.polygons):
        face.material_index=mat
        if i>=2*len(faces):
            corner=boundary[i-2*len(faces)]
            face.use_smooth=all(v in smooth_edges for v in corner)
    if bevel:
        bpy.context.view_layer.objects.active=obj
        mod=obj.modifiers.new('Soft stone edges','BEVEL')
        mod.width=bevel
        mod.segments=3
        mod.angle_limit=math.radians(32)
        mod.harden_normals=True
        bpy.ops.object.modifier_apply(modifier=mod.name)
    parts.append(obj)


# One wall cap with an open underside. Shared arc vertices give an uninterrupted soffit.
inside=arc(6.12,1.12)
count=len(inside)
points=inside+[(x,4.80) for x,_ in inside]+[(-7.49,4.80),(-7.49,0),(-6.12,0),
                                          (6.12,0),(7.49,0),(7.49,4.80)]
faces=[(i,i+1,i+1+count,i+count) for i in range(count-1)]
edge=count*2
faces.extend([(edge,edge+1,edge+2,0,count),(count-1,edge+3,edge+4,edge+5,edge-1)])
profile('Solid Arch and Piers',points,faces,(-.51,.51),0,.015,set(range(count)))


def ribbon(name,inner,outer,y,mat,bevel=.005,legs=False):
    if legs:
        inner=[(inner[0][0],.36),*inner,(inner[-1][0],.36)]
        outer=[(outer[0][0],.36),*outer,(outer[-1][0],.36)]
    size=len(inner)
    profile(name,inner+outer,[(i,i+1,i+1+size,i+size) for i in range(size-1)],
        y,mat,bevel,set(range(size*2)))


for side in (-1,1):
    facing=tuple(sorted((side*.502, side*.554)))
    ribbon('Architrave ring',arc(6.116,1.113),arc(6.51,1.392),facing,1,.012,True)
    ribbon('Architrave bead',arc(6.442,1.335),arc(6.505,1.387),
        tuple(sorted((side*.547,side*.571))),2,.005,True)
    # Keystone and end blocks leave the full opening uninterrupted.
    y=tuple(sorted((side*.551,side*.606)))
    profile('Crown Keystone',[(-.25,4.308),(.25,4.308),(.34,4.59),(-.34,4.59)],[(0,1,2,3)],y,1,.013)
    for x in (-1,1):
        a,b=sorted((x*6.06,x*7.49))
        profile('Pier plinth',[(a,0),(b,0),(b,.37),(a,.37)],[(0,1,2,3)],
            tuple(sorted((side*.49,side*.593))),2,.015)
        profile('Pier spring course',[(a,3.025),(b,3.025),(b,3.19),(a,3.19)],[(0,1,2,3)],
            tuple(sorted((side*.496,side*.576))),1,.01)

bpy.ops.object.select_all(action='DESELECT')
for obj in parts:
    obj.select_set(True)
bpy.context.view_layer.objects.active=parts[0]
bpy.ops.object.join()
arch=bpy.context.object
arch.name='SM_ArchiveArch'
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(68),island_margin=.008)
bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.export_scene.fbx(filepath=str(out),use_selection=True,object_types={'MESH'},
    mesh_smooth_type='FACE',apply_scale_options='FBX_SCALE_NONE',axis_forward='-Y',axis_up='Z')
