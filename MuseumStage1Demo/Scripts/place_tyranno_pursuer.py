"""Place the v17 fossil and its prototype route in the sandbox copy of the map."""
import hashlib
import json
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.project_dir())
MAP = '/Game/Prototype/Maps/L_NightMuseumPrototype'
MOTION = '/Game/TyrannoMotionV17'
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
assert levels.load_level(MAP)
all_actors = actors.get_all_level_actors()
spawn = next(a for a in all_actors if 'Prototype.Tyranno.Exhibit' in [str(tag) for tag in a.tags])
origin = spawn.get_actor_location()
instance = next((a for a in all_actors if isinstance(a, unreal.TyrannoPursuer)), None)
if not instance:
    instance = actors.spawn_actor_from_class(unreal.TyrannoPursuer,origin,unreal.Rotator(0,-90,0))
assert instance
instance.set_actor_location(origin,False,True)
instance.set_actor_rotation(unreal.Rotator(pitch=0,yaw=-90,roll=0),True)
instance.set_actor_label('Tyranno_Pursuer_V17')
instance.set_folder_path('Prototype/Tyranno')
instance.set_editor_property('tags',[unreal.Name('Prototype.Tyranno.Live')])

fields = {
    'fossil_mesh':'SK_Tyranno', 'idle':'AN_Tyranno_Idle', 'walk':'AN_Tyranno_Walk',
    'run':'AN_Tyranno_Run', 'run_stop':'AN_Tyranno_RunStop',
    'skid_left':'AN_Tyranno_SkidTurn_L', 'skid_right':'AN_Tyranno_SkidTurn_R',
    'hit_left':'AN_Tyranno_TurnWallHit_L', 'hit_right':'AN_Tyranno_TurnWallHit_R',
    'scrape_left':'AN_Tyranno_WallScrape_L', 'scrape_right':'AN_Tyranno_WallScrape_R',
}
for key, name in fields.items():
    asset = unreal.load_asset(MOTION+'/'+name)
    assert asset, name
    instance.set_editor_property(key,asset)

# Clockwise route through the atrium, outside the three exhibition rooms.
patrol = [(415,-434),(383,-795),(145,-1020),(-230,-1004),
          (-479,-800),(-501,-475),(-285,-245),(90,-208),(342,-328)]
instance.set_editor_property('patrol_points',[unreal.Vector(x,y,0) for x,y in patrol])
instance.set_editor_property('scrape_position',unreal.Vector(-1037,-704,0))
instance.set_editor_property('wake_distance',1450.0)
instance.set_editor_property('scrape_after_seconds',60.0)
body = instance.get_editor_property('body')
body.set_skinned_asset_and_update(instance.get_editor_property('fossil_mesh'),True)

for name, location, color, power, radius in [
    ('Tyranno_ExhibitWarm', (310,70,623), (255,209,162), 625, 700),
    ('Tyranno_ExhibitRim', (810,510,594), (154,197,233), 275, 625),
]:
    light = next((a for a in all_actors if a.get_actor_label() == name), None)
    if not light:
        light = actors.spawn_actor_from_class(unreal.PointLight,unreal.Vector(*location))
    light.set_actor_label(name)
    light.set_folder_path('Prototype/Tyranno')
    comp = light.get_component_by_class(unreal.PointLightComponent)
    comp.set_mobility(unreal.ComponentMobility.MOVABLE)
    comp.set_light_color(unreal.LinearColor(*(c/255 for c in color),1))
    comp.set_intensity(power)
    comp.set_attenuation_radius(radius)
    comp.set_cast_shadows(False)

assert levels.save_current_level(), 'Tyranno map could not be saved'
map_file = ROOT/'Content/Prototype/Maps/L_NightMuseumPrototype.umap'
report = {'map':MAP, 'actor':instance.get_actor_label(), 'origin_cm':[origin.x,origin.y,origin.z],
          'asset_revision':'v17', 'patrol_points_cm':patrol, 'animation_assets':fields,
          'saved_map_sha256':hashlib.sha256(map_file.read_bytes()).hexdigest()}
(ROOT/'Saved/Validation/tyranno_placement.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
unreal.log('TYRANNO_PURSUER_SAVED ' + MAP)
