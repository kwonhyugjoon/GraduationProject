"""Read-only rig, prop and authored museum-light audit. Does not save team assets."""
import json
from pathlib import Path
import unreal

out = Path(unreal.Paths.project_dir()) / 'Saved/EquipmentNetwork/rig-light-audit.json'
result = {'map': '/Game/Redesign/Maps/L_GrandMuseum', 'lights': [], 'bones': {}, 'props': {}}
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(result['map'])
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for actor in actors.get_all_level_actors():
    for light in actor.get_components_by_class(unreal.LightComponentBase):
        result['lights'].append({'actor': actor.get_actor_label(), 'class': light.get_class().get_name(),
                                 'position': str(light.get_world_location()),
                                 'rotation': str(light.get_world_rotation()),
                                 'mobility': str(light.get_editor_property('mobility')),
                                 'cast_shadows': bool(light.get_editor_property('cast_shadows')),
                                 'intensity': light.get_editor_property('intensity')})
character = actors.spawn_actor_from_class(unreal.NMCharacter, unreal.Vector(0, 0, 100))
body = character.mesh
for bone in ['pelvis', 'spine_01', 'spine_02', 'spine_03', 'neck', 'head',
             'upperarm_r', 'lowerarm_r', 'hand_r', 'upperarm_l', 'lowerarm_l', 'hand_l']:
    result['bones'][bone] = str(body.get_socket_transform(bone, unreal.RelativeTransformSpace.RTS_COMPONENT))
result['locomotion_class'] = str(body.get_editor_property('anim_class'))
result['world_mesh'] = str(body.get_editor_property('skeletal_mesh_asset'))
for name in ['SM_PatrolFlashlightWorld', 'SM_PatrolNotebookWorld']:
    mesh = unreal.load_asset('/Game/Server/Equipment/' + name)
    result['props'][name] = {'bounds': str(mesh.get_bounds()),
                             'materials': [str(m.material_slot_name) for m in mesh.static_materials]}
actors.destroy_actor(character)
pose = unreal.load_asset('/Game/Server/Equipment/ABP_PatrolEquipmentPose')
result['postprocess_native_parent_valid'] = isinstance(unreal.get_default_object(pose.generated_class()), unreal.PatrolEquipmentAnimInstance)
result['postprocess_skeleton'] = str(pose.get_editor_property('target_skeleton'))
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
unreal.log('EQUIPMENT_RIG_LIGHT_AUDIT_COMPLETE lights=' + str(len(result['lights'])))
