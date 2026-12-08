"""Read-only audit of existing Blueprints; create ONLY the new /Game/Server test map."""
import json
from pathlib import Path
import unreal

root = Path(unreal.Paths.project_dir())
out = root / 'Saved/ServerPhase1'
out.mkdir(parents=True, exist_ok=True)
report = {'blueprints': [], 'map': '/Game/Server/Maps/L_ServerTest'}
sub = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
for path in ['/Game/ThirdPerson/Blueprints/BP_ThirdPersonCharacter',
             '/Game/Stage1/Blueprints/BP_Stage1_FirstPerson',
             '/Game/Prototype/Blueprints/BP_NightMuseumPatrol',
             '/Game/Prototype/Blueprints/BP_NightMuseumMode']:
    bp = unreal.load_asset(path)
    assert bp, path
    cdo = unreal.get_default_object(bp.generated_class())
    components = []
    for handle in sub.k2_gather_subobject_data_for_blueprint(bp):
        obj = unreal.SubobjectDataBlueprintFunctionLibrary.get_object_for_blueprint(
            sub.k2_find_subobject_data_from_handle(handle), bp)
        if obj:
            entry = {'name': obj.get_name(), 'class': obj.get_class().get_name()}
            if isinstance(obj, unreal.SkeletalMeshComponent):
                mesh = obj.get_editor_property('skeletal_mesh_asset')
                anim = obj.get_editor_property('anim_class')
                entry.update(mesh=mesh.get_path_name() if mesh else None, anim=anim.get_path_name() if anim else None)
            components.append(entry)
    entry = {'path': path, 'components': components, 'replicates': cdo.get_editor_property('replicates')}
    if isinstance(cdo, unreal.Character):
        movement = cdo.get_component_by_class(unreal.CharacterMovementComponent)
        entry.update(speed=movement.get_editor_property('max_walk_speed'), jump=movement.get_editor_property('jump_z_velocity'))
    if isinstance(cdo, unreal.GameModeBase):
        entry['pawn'] = cdo.get_editor_property('default_pawn_class').get_path_name()
    report['blueprints'].append(entry)

levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
path = report['map']
# Create only our own new map. Existing team maps are never saved.
if not unreal.EditorAssetLibrary.does_asset_exist(path):
    assert levels.new_level(path)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    world.get_world_settings().set_editor_property('default_game_mode', unreal.NMGameMode.static_class())
    floor = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, -10))
    floor.set_actor_label('ServerTest_Floor')
    floor.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cube'))
    floor.set_actor_scale3d(unreal.Vector(60, 60, .2))
    floor.static_mesh_component.set_collision_profile_name('BlockAll')
    for y in [-75, 75, 250]:
        actors.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(-20, y, 100))
    light = actors.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 500), unreal.Rotator(-45, -30, 0))
    light.light_component.set_editor_property('intensity', 5.)
    actors.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 300))
    assert levels.save_current_level()
else:
    assert levels.load_level(path)
# Dynamic lighting keeps this disposable networking map independent of a light bake.
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for actor in actors.get_all_level_actors():
    if isinstance(actor, (unreal.DirectionalLight, unreal.SkyLight)):
        actor.light_component.set_mobility(unreal.ComponentMobility.MOVABLE)
assert levels.save_current_level()
report['passed'] = True
(out / 'asset-audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
unreal.log('SERVER_TEST_MAP_READY')
