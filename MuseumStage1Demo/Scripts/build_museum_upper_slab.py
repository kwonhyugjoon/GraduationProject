"""Export the slab whose open edges match the ground-floor partitions."""
from pathlib import Path
import sys

import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
from grand_museum_layout import DECK_UNDERSIDE, UPPER, upper_deck

bpy.ops.wm.read_factory_settings(use_empty=True)
deck=upper_deck()
vertices,faces,slots=[],[],[]
indices={}


def face(points,slot):
    # Unreal's legacy FBX import reflects the Y axis. Preserve the map-space outline.
    keys=[(round(x/100,6),round(-y/100,6),round(z/100,6)) for x,y,z in reversed(points)]
    corners=[]
    for key in keys:
        if key not in indices:
            indices[key]=len(vertices)
            vertices.append(key)
        if indices[key] not in corners:
            corners.append(indices[key])
    if len(corners)>=3:
        faces.append(corners)
        slots.append(slot)


for poly in deck['spans']:
    face([(*p,UPPER) for p in poly],0)
    face([(*p,DECK_UNDERSIDE) for p in reversed(poly)],0)
outer=deck['outer']
edges=list(zip(outer,outer[1:]+outer[:1]))+[(b,a) for a,b in deck['hole_edges']]
for a,b in edges:
    face([(*a,DECK_UNDERSIDE),(*b,DECK_UNDERSIDE),(*b,UPPER),(*a,UPPER)],1)

mesh=bpy.data.meshes.new('SM_UpperGallerySlab')
mesh.from_pydata(vertices,[],faces)
mesh.update()
for name in ('Deck_Stone','Deck_Edge'):
    mesh.materials.append(bpy.data.materials.new(name))
for poly,slot in zip(mesh.polygons,slots):
    poly.material_index=slot
uv=mesh.uv_layers.new(name='UVMap')
for polygon in mesh.polygons:
    for i in polygon.loop_indices:
        x,y,z=mesh.vertices[mesh.loops[i].vertex_index].co
        uv.data[i].uv=(x/20,y/20) if polygon.material_index==0 else ((x-y)/20,z)
actor=bpy.data.objects.new('SM_UpperGallerySlab',mesh)
bpy.context.collection.objects.link(actor)
actor.select_set(True)
bpy.context.view_layer.objects.active=actor
out=Path(sys.argv[sys.argv.index('--')+1])
bpy.ops.export_scene.fbx(filepath=str(out),use_selection=True,object_types={'MESH'},
    mesh_smooth_type='FACE',apply_scale_options='FBX_SCALE_NONE',axis_forward='-Y',axis_up='Z')
