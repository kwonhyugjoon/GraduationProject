"""Import ONLY new /Game/Server/Equipment meshes, sharing the existing materials."""
import json
from pathlib import Path
import unreal

root = Path(unreal.Paths.project_dir())
dest = '/Game/Server/Equipment'
unreal.EditorAssetLibrary.make_directory(dest)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
unreal.SystemLibrary.execute_console_command(world, 'Interchange.FeatureFlags.Import.FBX 0')
tools = unreal.AssetToolsHelpers.get_asset_tools()
report = {}
items = ['NotebookRight', 'NotebookLeft'] if '-NMNotebookLeaves' in unreal.SystemLibrary.get_command_line() else ['Flashlight', 'Notebook']
for item in items:
    name = 'SM_Patrol' + item + 'World'
    options = unreal.FbxImportUI()
    options.set_editor_properties({'automated_import_should_detect_type': False,
        'mesh_type_to_import': unreal.FBXImportType.FBXIT_STATIC_MESH, 'import_as_skeletal': False,
        'import_mesh': True, 'import_animations': False, 'import_materials': False, 'import_textures': False})
    options.static_mesh_import_data.set_editor_properties({'combine_meshes': True,
        'transform_vertex_to_absolute': True, 'convert_scene': True, 'convert_scene_unit': True,
        'force_front_x_axis': True, 'import_rotation': unreal.Rotator(pitch=0, yaw=90, roll=0),
        'normal_import_method': unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS})
    task = unreal.AssetImportTask()
    existing = unreal.load_asset(dest + '/' + name) if unreal.EditorAssetLibrary.does_asset_exist(dest + '/' + name) else None
    if existing:
        existing.get_editor_property('asset_import_data').set_editor_property('import_rotation', unreal.Rotator(pitch=0, yaw=90, roll=0))
    task.set_editor_properties({'filename': str(root.parent / 'Assets/Player/PatrolEquipment/World' / (name + '.fbx')),
        'destination_path': dest, 'destination_name': name, 'automated': True, 'save': False,
        'replace_existing': True, 'replace_existing_settings': True, 'factory': unreal.FbxFactory(), 'options': options})
    tools.import_asset_tasks([task])
    mesh = unreal.load_asset(dest + '/' + name)
    assert mesh
    for i, slot in enumerate(mesh.static_materials):
        material = str(slot.material_slot_name)
        assert material not in ('Equipment_Skin', 'Equipment_Shirt'), 'Baked arms must not be present'
        mat = unreal.load_asset('/Game/Stage1/Equipment/M_' + material)
        assert mat, material
        mesh.set_material(i, mat)
    assert unreal.EditorAssetLibrary.save_loaded_asset(mesh)
    bounds = mesh.get_bounds()
    report[item] = {'path': mesh.get_path_name(), 'origin': str(bounds.origin), 'extent': str(bounds.box_extent),
                    'materials': [str(x.material_slot_name) for x in mesh.static_materials]}
report['rotation_constructors'] = {'positional': str(unreal.Rotator(0, 90, 0)), 'named': str(unreal.Rotator(pitch=0, yaw=90, roll=0))}
out = root / 'Saved/EquipmentNetwork'
out.mkdir(parents=True, exist_ok=True)
(out / 'world-assets.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
unreal.log('WORLD_EQUIPMENT_IMPORTED')
