"""Build the editable prototype in a new map and leave Stage 1's source level intact."""
import json
from pathlib import Path
import sys

import unreal

ROOT = Path(unreal.Paths.project_dir())
sys.path.insert(0, str(ROOT / 'Scripts'))
from camera_collision import configure_architecture_collision
from patrol_equipment import LIGHT_SCALE
from prototype_layout import prototype_layout
from stage1_layout import make_layout

BASE_MAP = '/Game/Stage1/Maps/L_MuseumStage1'
MAP = '/Game/Prototype/Maps/L_NightMuseumPrototype'
PREFIX = '/Game/Prototype'
assets = unreal.AssetToolsHelpers.get_asset_tools()
library = unreal.EditorAssetLibrary
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
subobjects = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
worlds = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(['/Game'], force_rescan=True)
library.make_directory(PREFIX + '/Maps')

if library.does_asset_exist(MAP):
    assert levels.load_level(MAP), MAP
    for actor in actors.get_all_level_actors():
        if str(actor.get_folder_path()).startswith('Prototype/'):
            actors.destroy_actor(actor)
else:
    assert levels.new_level_from_template(MAP, BASE_MAP), BASE_MAP
level_actors = {actor.get_actor_label(): actor for actor in actors.get_all_level_actors()}
world = worlds.get_editor_world()
layout, base = prototype_layout(), make_layout()
prototype = layout['prototype']


def rot(pitch, yaw, roll):
    return unreal.Rotator(pitch=pitch, yaw=yaw, roll=roll)


def tag(actor, name, folder, tags=()):
    actor.set_actor_label(name)
    actor.set_folder_path('Prototype/' + folder)
    actor.set_editor_property('tags', [unreal.Name(n) for n in tags])
    return actor


def transform(item):
    return unreal.Transform(location=unreal.Vector(*item['p']), rotation=rot(*item['r']),
                            scale=unreal.Vector(*item['s']))


def load_material(key):
    material = unreal.load_asset('/Game/Stage1/Materials/M_' + key)
    assert material, key
    return material


def detail(key, item):
    mesh, material, solid = key
    actor = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(*item['p']), rot(*item['r']))
    tags = ['Prototype.Tyranno.ImpactWall'] if item['label'] == 'ImpactReturn_Wall' else []
    tag(actor, item['label'], 'Displays', tags)
    actor.set_actor_scale3d(unreal.Vector(*item['s']))
    component = actor.get_component_by_class(unreal.StaticMeshComponent)
    assert component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/' + mesh))
    component.set_material(0, load_material(material))
    if item['label'].startswith('Hide_'):
        component.set_collision_profile_name('NoCollision')
    else:
        configure_architecture_collision(component, solid)


# Update only the original architecture batches whose arrangement differs.
# Each new prop is an editable actor with a meaningful label.
updated_batches = {}
for key, items in layout['groups'].items():
    mesh, material, solid = key
    existing = [item for item in items if 'label' not in item]
    if base['groups'].get(key, []) != existing:
        name = f'Cube_{material}_' if mesh == 'Cube' else f'{mesh}_{material}_'
        name += 'Solid' if solid else 'Detail'
        assert name in level_actors, f'Missing baseline batch {name}'
        component = level_actors[name].get_component_by_class(unreal.InstancedStaticMeshComponent)
        component.modify()
        component.clear_instances()
        if existing:
            component.add_instances([transform(item) for item in existing], False, False, False)
        assert component.get_instance_count() == len(existing), name
        updated_batches[name] = len(existing)
    for item in items:
        if 'label' in item:
            detail(key, item)

text_mat = load_material('MuseumSignage')
for obsolete in ('GALLERY_A', 'GALLERY_B', 'GALLERY_C', 'PATROL_MODEL', 'NIGHT_WATCH'):
    existing_sign = level_actors.get('Sign_' + obsolete)
    if existing_sign:
        actors.destroy_actor(existing_sign)
for entry in layout['signs']:
    if entry in base['signs'] and entry['text'] not in ('NIGHT WATCH',):
        continue
    actor = actors.spawn_actor_from_class(unreal.TextRenderActor, unreal.Vector(*entry['p']), rot(0, entry['yaw'], 0))
    tag(actor, 'PrototypeSign_' + entry['text'].replace(' ', '_'), 'Signs')
    comp = actor.get_component_by_class(unreal.TextRenderComponent)
    comp.set_text(unreal.Text(entry['text']))
    comp.set_world_size(entry['size'])
    comp.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
    comp.set_vertical_alignment(unreal.VerticalTextAligment.EVRTA_TEXT_CENTER)
    comp.set_text_render_color(unreal.Color(233,207,147,255))
    comp.set_text_material(text_mat)

for i, entry in enumerate(layout['lights']):
    name = f'Museum_Warm_Light_{i:02}'
    # Unchanged light actors keep their tuned base settings.
    if i < len(base['lights']) and entry == base['lights'][i]:
        continue
    if name in level_actors:
        actor = level_actors[name]
        actor.set_actor_location(unreal.Vector(*entry['p']), False, True)
    else:
        actor = actors.spawn_actor_from_class(unreal.PointLight, unreal.Vector(*entry['p']))
        tag(actor, f'Prototype_Light_{i:02}', 'Lighting')
    comp = actor.get_component_by_class(unreal.PointLightComponent)
    comp.set_mobility(unreal.ComponentMobility.MOVABLE)
    comp.set_intensity(entry['power'] * LIGHT_SCALE)
    comp.set_attenuation_radius(entry['radius'])
    comp.set_light_color(unreal.LinearColor(*(v / 255 for v in entry['color']), 1))
    comp.set_cast_shadows(False)

entry = level_actors['Museum_Visitor_Entrance']
entry.set_actor_location(unreal.Vector(*prototype['player_start']), False, True)
entry.set_actor_rotation(rot(0, 129, 0), True)
dummy = level_actors['Patrol_v15_Display_Dummy']
dummy_mesh = dummy.get_component_by_class(unreal.StaticMeshComponent).get_editor_property('static_mesh')
dummy_p = prototype['wardrobe'].copy()
bounds = dummy_mesh.get_bounds()
dummy_p[2] -= bounds.origin.z - bounds.box_extent.z
dummy.set_actor_location(unreal.Vector(*dummy_p), False, True)
dummy.set_actor_rotation(rot(0, -51, 0), True)
dummy.set_editor_property('tags', [unreal.Name('PatrolColorPreview')])

for marker in prototype['markers']:
    actor = actors.spawn_actor_from_class(unreal.TargetPoint, unreal.Vector(*marker['p']))
    tag(actor, marker['name'], 'Markers', marker['tags'])
    actor.set_editor_property('hidden', True)

material_path = PREFIX + '/Materials/M_PatrolUniformTint'
library.make_directory(PREFIX + '/Materials')
if library.does_asset_exist(material_path):
    tint = unreal.load_asset(material_path)
else:
    tint = assets.create_asset('M_PatrolUniformTint', PREFIX+'/Materials', unreal.Material,
                               unreal.MaterialFactoryNew())
    ml = unreal.MaterialEditingLibrary
    tint.set_editor_property('used_with_skeletal_mesh', True)
    node = ml.create_material_expression(tint, unreal.MaterialExpressionVectorParameter, -300, 0)
    node.set_editor_properties({'parameter_name':'PatrolTint', 'default_value':unreal.LinearColor(.45,.45,.45,1)})
    assert ml.connect_material_property(node, '', unreal.MaterialProperty.MP_BASE_COLOR)
    node = ml.create_material_expression(tint, unreal.MaterialExpressionScalarParameter, -300, 130)
    node.set_editor_properties({'parameter_name':'PatrolRoughness', 'default_value':.82})
    assert ml.connect_material_property(node, '', unreal.MaterialProperty.MP_ROUGHNESS)
    ml.recompile_material(tint)
    assert library.save_loaded_asset(tint)


def clone_bp(source_name, name):
    target_path = PREFIX + '/Blueprints/' + name
    if library.does_asset_exist(target_path):
        return unreal.load_asset(target_path)
    return assets.duplicate_asset(name, PREFIX + '/Blueprints', unreal.load_asset('/Game/Stage1/Blueprints/' + source_name))


pawn = clone_bp('BP_Stage1_FirstPerson', 'BP_NightMuseumPatrol')
mode = clone_bp('BP_Stage1Mode_FirstPerson', 'BP_NightMuseumMode')
assert pawn and mode
handles = subobjects.k2_gather_subobject_data_for_blueprint(pawn)


def component_template(h):
    return unreal.SubobjectDataBlueprintFunctionLibrary.get_object_for_blueprint(
        subobjects.k2_find_subobject_data_from_handle(h), pawn)


component = next((component_template(h) for h in handles
                  if isinstance(component_template(h), unreal.PatrolAppearanceComponent)), None)
if not component:
    handle, error = subobjects.add_new_subobject(unreal.AddNewSubobjectParams(
        parent_handle=handles[0], new_class=unreal.PatrolAppearanceComponent, blueprint_context=pawn))
    component = component_template(handle)
    assert component, str(error)
    subobjects.rename_subobject(handle, unreal.Text('PatrolAppearance'))
component.set_editor_property('tint_material', tint)
unreal.BlueprintEditorLibrary.compile_blueprint(pawn)
assert library.save_loaded_asset(pawn)
unreal.get_default_object(mode.generated_class()).set_editor_property('default_pawn_class', pawn.generated_class())
unreal.BlueprintEditorLibrary.compile_blueprint(mode)
assert library.save_loaded_asset(mode)
world.get_world_settings().set_editor_property('default_game_mode', mode.generated_class())
assert levels.save_current_level(), 'Unable to save prototype map'

validation = ROOT / 'Saved/Validation'
validation.mkdir(parents=True, exist_ok=True)
(validation/'prototype_map_setup.json').write_text(json.dumps({
    'map':MAP, 'prototype':prototype, 'changed_architecture_batches':updated_batches, 'saved':True,
},indent=2), encoding='utf-8')
unreal.log('NIGHT_MUSEUM_PROTOTYPE_SAVED ' + MAP)
