"""Derive prop-only, grip-centred world meshes. Never save or alter the source blend."""
import bpy
import bmesh
import json
from pathlib import Path
from mathutils import Matrix, Vector
import math

root = Path(__file__).resolve().parent
out = root / 'World'
out.mkdir(exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(root / 'PatrolEquipment.blend'))
report = {}
for item, grip in [('Flashlight', (38, -14, -15.5)), ('Notebook', (46.2, 0, -13))]:
    source = bpy.data.objects['SM_Patrol' + item + 'View']
    prop = source.copy()
    prop.data = source.data.copy()
    bpy.context.scene.collection.objects.link(prop)
    bm = bmesh.new()
    bm.from_mesh(prop.data)
    removed = [f for f in bm.faces if prop.data.materials[f.material_index].name in ('Equipment_Skin', 'Equipment_Shirt')]
    bmesh.ops.delete(bm, geom=removed, context='FACES')
    unused = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=unused, context='VERTS')
    transform = Matrix.Translation(-Vector(grip))
    if item == 'Flashlight':
        transform = Matrix.Rotation(math.radians(10), 4, 'Y') @ transform
    bmesh.ops.transform(bm, matrix=transform, verts=list(bm.verts))
    bm.to_mesh(prop.data)
    bm.free()
    # Remove unused arm material slots as well as all their geometry.
    bpy.ops.object.select_all(action='DESELECT')
    prop.select_set(True)
    bpy.context.view_layer.objects.active = prop
    bpy.ops.object.material_slot_remove_unused()
    prop.name = 'SM_Patrol' + item + 'World'
    bpy.ops.export_scene.fbx(filepath=str(out / (prop.name + '.fbx')), use_selection=True,
                             object_types={'MESH'}, axis_forward='X', axis_up='Z',
                             apply_unit_scale=True, bake_anim=False, mesh_smooth_type='FACE')
    report[item] = {'vertices': len(prop.data.vertices), 'faces': len(prop.data.polygons),
                    'materials': [m.name for m in prop.data.materials], 'grip': grip}
    bpy.data.objects.remove(prop, do_unlink=True)
(out / 'world-props.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print('WORLD_PROPS_EXPORTED', json.dumps(report))
