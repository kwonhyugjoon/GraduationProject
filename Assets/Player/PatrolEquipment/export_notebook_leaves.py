"""Split a COPY of the original book at its paper mid-plane, preserving team assets.

The two closed halves share the old world prop coordinate system. The runtime
rotates the left half around (0,-11,0); cut faces reuse Equipment_Paper.
"""
import json
from pathlib import Path
import bpy
import bmesh
from mathutils import Matrix, Vector

root = Path(__file__).resolve().parent
bpy.ops.wm.open_mainfile(filepath=str(root / 'PatrolEquipment.blend'))
source = bpy.data.objects['SM_PatrolNotebookView']
report = {}
for side in ['Right', 'Left']:
    prop = source.copy()
    prop.data = source.data.copy()
    bpy.context.scene.collection.objects.link(prop)
    bm = bmesh.new()
    bm.from_mesh(prop.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if prop.data.materials[f.material_index].name in ('Equipment_Skin', 'Equipment_Shirt')], context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bmesh.ops.transform(bm, matrix=Matrix.Translation(-Vector((46.2, 0, -13))), verts=list(bm.verts))
    cut = bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces),
        dist=.0001, plane_co=(0, 0, 0), plane_no=(1, 0, 0),
        clear_inner=side == 'Right', clear_outer=side == 'Left')
    edges = [e for e in cut['geom_cut'] if isinstance(e, bmesh.types.BMEdge) and e.is_boundary]
    faces = bmesh.ops.holes_fill(bm, edges=edges, sides=0)['faces']
    paper = next(i for i, m in enumerate(prop.data.materials) if m.name == 'Equipment_Paper')
    for face in faces:
        face.material_index = paper
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(prop.data)
    bm.free()
    prop.name = 'SM_PatrolNotebook' + side + 'World'
    bpy.ops.object.select_all(action='DESELECT')
    prop.select_set(True)
    bpy.context.view_layer.objects.active = prop
    bpy.ops.object.material_slot_remove_unused()
    bpy.ops.export_scene.fbx(filepath=str(root / 'World' / (prop.name + '.fbx')), use_selection=True,
        object_types={'MESH'}, axis_forward='X', axis_up='Z', apply_unit_scale=True,
        bake_anim=False, mesh_smooth_type='FACE')
    report[side] = {'vertices': len(prop.data.vertices), 'faces': len(prop.data.polygons),
        'min': [min(v.co[i] for v in prop.data.vertices) for i in range(3)],
        'max': [max(v.co[i] for v in prop.data.vertices) for i in range(3)],
        'paper_cut_faces': len(faces), 'materials': [m.name for m in prop.data.materials]}
    bpy.data.objects.remove(prop, do_unlink=True)
(root / 'World/notebook-leaves.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print('NOTEBOOK_LEAVES_EXPORTED', json.dumps(report))
