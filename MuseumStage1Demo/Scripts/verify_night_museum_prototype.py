"""Exercise the saved prototype in PIE using the real pawn, materials and collision."""
import json
import math
from pathlib import Path
import sys
import time
import traceback

import unreal

ROOT = Path(unreal.Paths.project_dir())
sys.path.insert(0, str(ROOT / 'Scripts'))
from prototype_layout import TURN_RADIUS, TURN_ROUTES, TYRANNO_SIZE, turn_pose, world as world_pos

PATH = '/Game/Prototype/Maps/L_NightMuseumPrototype'
level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
assert level.load_level(PATH)
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
state = {'phase':'start', 'time':time.monotonic(), 'born':time.monotonic()}
report = {'map':PATH, 'turn_radius_cm':TURN_RADIUS, 'tyranno_proxy_cm':TYRANNO_SIZE}
review = ROOT / 'Saved/Review'
review.mkdir(parents=True, exist_ok=True)
out = ROOT / 'Saved/Validation/prototype_pie.json'
walk_paths = (
    ('Pterosaur', (670,802.5,97), (1460,802.5,97)),
    ('Lion', (670,-802.5,97), (1460,-802.5,97)),
    ('EarlyHumans', (-850,0,97), (-1530,0,97)),
    ('ImpactCornerPlayerExit', (2530,1370,97), (1890,1370,97)),
    ('Stairs', (0,568,97), (0,1490,545)),
)


def box_cast(world, position, yaw, ignore=()):
    point = unreal.Vector(*position)
    hit = unreal.SystemLibrary.box_trace_single(
        world, point, point + unreal.Vector(0,0,.5), unreal.Vector(*(v/2 for v in TYRANNO_SIZE)),
        unreal.Rotator(pitch=0,yaw=yaw,roll=0), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
        False, list(ignore), unreal.DrawDebugTrace.NONE, True)
    return hit is not None


def check_turns(world):
    stats = {}
    impact_wall = unreal.GameplayStatics.get_all_actors_with_tag(world, 'Prototype.Tyranno.ImpactWall')
    assert len(impact_wall) == 1
    for name, route in TURN_ROUTES.items():
        contacts = []
        for i in range(61):
            pos, yaw = turn_pose(route, i / 60, 178)
            contact = box_cast(world, pos, yaw)
            if contact:
                contacts.append({'sample':i,'position_cm':pos,'yaw_deg':yaw})
        stats[name] = {'samples':61, 'blocked_samples':len(contacts), 'first_contact':contacts[0] if contacts else None}
    report['turns'] = stats
    assert stats['ClearTurn']['blocked_samples'] == 0, stats
    assert stats['ImpactCorner']['first_contact'], stats
    first = stats['ImpactCorner']['first_contact']
    report['impact_wall_causes_first_contact'] = not box_cast(
        world, first['position_cm'], first['yaw_deg'], impact_wall)

    # The approach has a usable width. Try other early/late entries in that aisle.
    viable, blocked = 0, 0
    for x in range(-2730,-2350,45):
        for y in range(550,1096,30):
            route = dict(TURN_ROUTES['ImpactCorner'],start=(x,y))
            if box_cast(world,*turn_pose(route,0,178)):
                continue
            viable += 1
            if any(box_cast(world,*turn_pose(route,i / 30,178)) for i in range(1,31)):
                blocked += 1
    report['other_impact_entries'] = {'start_poses_clear':viable,'turn_blocked':blocked}
    assert viable > 30 and blocked == viable, report['other_impact_entries']


def check_colors(world, pawn, appearance):
    selections = [1,2,4,5]
    for region, choice in enumerate(selections):
        appearance.set_palette_index(region, choice)
        assert appearance.get_palette_index(region) == choice
    targets = list(pawn.get_components_by_class(unreal.SkeletalMeshComponent))
    targets.extend(pawn.get_components_by_class(unreal.StaticMeshComponent))
    preview = unreal.GameplayStatics.get_all_actors_with_tag(world,'PatrolColorPreview')
    assert len(preview) == 1
    targets.append(preview[0].get_component_by_class(unreal.StaticMeshComponent))
    tinted = {}
    for mesh in targets:
        tinted[mesh.get_name()] = {}
        for i, slot in enumerate(mesh.get_material_slot_names()):
            material = mesh.get_material(i)
            if not isinstance(material,unreal.MaterialInstanceDynamic):
                continue
            slot_name = str(slot)
            if not (slot_name.startswith(('M_Skin_Color','M_Upper_Color','M_Lower_Color','M_Shoes_Color'))
                    or slot_name in ('Equipment_Skin','Equipment_Shirt')):
                continue
            color = material.get_vector_parameter_value('PatrolTint')
            tinted[mesh.get_name()][str(slot)] = [color.r,color.g,color.b]
    report['palette'] = {'choices':selections,'tinted_parts':tinted}
    assert len(tinted['CharacterMesh0']) == 4
    assert any(name.startswith('FirstPersonBody') and len(value) == 4 for name,value in tinted.items())
    assert len(tinted['HeldFlashlight']) == 2 and len(tinted['HeldNotebook']) == 2
    assert len(tinted[targets[-1].get_name()]) == 4


def check_slots(world):
    counted = {}
    for name, expected in [('Prototype.SmallBone.Hide',4),('Prototype.Monkey.EmptyDisplay',1),
            ('Prototype.Pterosaur.LargeBone',1), ('Prototype.Tool.TurtleShield',1),
            ('Prototype.Tool.RopeSpear',1), ('Prototype.Room.Pterosaur',3),
            ('Prototype.Room.Lion',3), ('Prototype.Room.EarlyHumans',4)]:
        found = unreal.GameplayStatics.get_all_actors_with_tag(world,name)
        counted[name] = len(found)
        assert len(found) == expected, (name,len(found))
    report['markers_in_game_world'] = counted


def finish(error=None):
    report.update(passed=error is None,error=error)
    out.write_text(json.dumps(report,indent=2),encoding='utf-8')
    state.update(phase='quit',time=time.monotonic())
    level.editor_request_end_play()


def tick(delta):
    try:
        now = time.monotonic()
        elapsed = now-state['time']
        if state['phase'] == 'quit':
            if elapsed >= 2:
                unreal.unregister_slate_post_tick_callback(callback)
                unreal.SystemLibrary.quit_editor()
            return
        if now-state['born'] > 110:
            finish('PIE timeout in phase ' + state['phase'])
            return
        if state['phase'] == 'start':
            if elapsed < 2:
                return
            level.editor_request_begin_play()
            state.update(phase='wait',time=now)
            return
        game = unreal.EditorLevelLibrary.get_game_world()
        if not game:
            return
        pawn = unreal.GameplayStatics.get_player_character(game,0)
        pc = unreal.GameplayStatics.get_player_controller(game,0)
        if not pawn or not pc:
            return
        appearance = pawn.get_component_by_class(unreal.PatrolAppearanceComponent)
        assert appearance, pawn.get_class().get_name()
        if state['phase'] == 'wait':
            if elapsed < 3:
                return
            check_turns(game)
            check_slots(game)
            check_colors(game,pawn,appearance)
            state.update(phase='walk',time=now,walk_index=0,walk_placed=False)
            report['walked_in_PIE'] = []
            return
        if state['phase'] == 'walk':
            if state['walk_index'] == len(walk_paths):
                pawn.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
                pawn.set_actor_location(unreal.Vector(*world_pos(365,-1465,105)),False,True)
                pc.set_control_rotation(unreal.Rotator(pitch=-4,yaw=118,roll=0))
                state.update(phase='request_picker',time=now)
                return
            label, start, target = walk_paths[state['walk_index']]
            if not state['walk_placed']:
                pawn.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
                pawn.set_actor_location(unreal.Vector(*start),False,True)
                state.update(walk_placed=True,time=now)
                return
            p = pawn.get_actor_location()
            direction = unreal.Vector(target[0]-p.x,target[1]-p.y,0)
            distance = direction.length()
            if distance < 50 and abs(p.z-target[2]) < 40:
                report['walked_in_PIE'].append(label)
                state.update(walk_index=state['walk_index']+1,walk_placed=False,time=now)
                return
            assert elapsed < 10, (label,p,target)
            if distance > 1:
                pawn.add_movement_input(direction / distance,1.,True)
            return
        if state['phase'] == 'request_picker':
            if elapsed < 1:
                return
            unreal.SystemLibrary.execute_console_command(game,'Patrol.TestKey C down',pc)
            state.update(phase='picker',time=now)
            return
        if state['phase'] == 'picker':
            if elapsed < .6:
                return
            unreal.SystemLibrary.execute_console_command(game,'Patrol.TestKey C up',pc)
            assert appearance.is_picker_open()
            report['opened_picker_with_C'] = True
            unreal.SystemLibrary.execute_console_command(game,'Shot showui',pc)
            state.update(phase='screenshot',time=now)
            return
        if elapsed < 1.:
            return
        for region in range(4):
            appearance.set_palette_index(region, 0)
        finish()
    except Exception:
        finish(traceback.format_exc())


callback = unreal.register_slate_post_tick_callback(tick)
