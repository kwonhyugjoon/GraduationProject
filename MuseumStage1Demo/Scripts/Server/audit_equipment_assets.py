"""Read equipment geometry and skeleton sockets without saving any existing assets."""
import json
from pathlib import Path
import unreal

root = Path(unreal.Paths.project_dir())
result = {'meshes': {}}
for name in ['SM_PatrolFlashlightView', 'SM_PatrolNotebookView']:
    mesh = unreal.load_asset('/Game/Stage1/Equipment/' + name)
    bounds = mesh.get_bounds()
    result['meshes'][name] = {'origin': [bounds.origin.x, bounds.origin.y, bounds.origin.z],
                              'extent': [bounds.box_extent.x, bounds.box_extent.y, bounds.box_extent.z],
                              'materials': [str(x.material_slot_name) for x in mesh.static_materials]}
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
actor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).spawn_actor_from_class(unreal.NMCharacter, unreal.Vector(0, 0, 100))
body = actor.get_component_by_class(unreal.SkeletalMeshComponent)
result['sockets'] = [str(x) for x in body.get_all_socket_names()]
for bone in ['hand_r', 'hand_l']:
    tr = body.get_socket_transform(bone, unreal.RelativeTransformSpace.RTS_COMPONENT)
    result[bone] = str(tr)
unreal.get_editor_subsystem(unreal.EditorActorSubsystem).destroy_actor(actor)
out = root / 'Saved/EquipmentNetwork'
out.mkdir(parents=True, exist_ok=True)
(out / 'asset-audit.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
unreal.log('EQUIPMENT_ASSET_AUDIT_COMPLETE')
