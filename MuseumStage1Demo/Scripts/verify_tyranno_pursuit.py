"""Exercise the live Tyranno actor and a real moving player inside PIE."""
import hashlib
import json
import math
from pathlib import Path
import time
import traceback

import unreal

ROOT = Path(unreal.Paths.project_dir())
MAP = '/Game/Prototype/Maps/L_NightMuseumPrototype'
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
assert levels.load_level(MAP)
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
out = ROOT/'Saved/Validation/tyranno_pie.json'
review = ROOT/'Saved/Review'
review.mkdir(exist_ok=True)
state = {'case':'begin', 'since':time.monotonic(), 'born':time.monotonic(), 'guide':[]}
report = {'map':MAP, 'pattern_history':[], 'cases':{}, 'shots':[], 'samples':[]}


def xyz(actor):
    p = actor.get_actor_location()
    return [round(p.x,2),round(p.y,2),round(p.z,2)]


def transition(label):
    state.update(case=label,since=time.monotonic())


def set_point(actor, x, y, z, yaw=None):
    actor.set_actor_location(unreal.Vector(x,y,z),False,True)
    if yaw is not None:
        actor.set_actor_rotation(unreal.Rotator(pitch=0,yaw=yaw,roll=0),True)


def look_at(pc, game, boss):
    camera = unreal.GameplayStatics.get_player_camera_manager(game,0).get_camera_location()
    point = boss.get_actor_location() + unreal.Vector(0,0,169)
    pc.set_control_rotation(unreal.MathLibrary.find_look_at_rotation(camera,point))


def shot(game, pc, boss, label):
    if label in report['shots']:
        return
    look_at(pc,game,boss)
    filename = str(review/f'tyranno_{label}.png')
    unreal.SystemLibrary.execute_console_command(game,f'HighResShot 1400x800 filename="{filename}"',pc)
    report['shots'].append(label)


def state_name(boss):
    return str(boss.get_editor_property('pattern')).split('.')[-1]


def finish(error=None):
    report.update(passed=error is None,error=error,failed_case=state['case'] if error else None,
        map_sha256=hashlib.sha256((ROOT/'Content/Prototype/Maps/L_NightMuseumPrototype.umap').read_bytes()).hexdigest())
    out.write_text(json.dumps(report,indent=2),encoding='utf-8')
    transition('quit')
    levels.editor_request_end_play()


def tick(delta):
    try:
        now = time.monotonic()
        elapsed = now-state['since']
        case = state['case']
        if case == 'quit':
            if elapsed > 2:
                unreal.unregister_slate_post_tick_callback(callback)
                unreal.SystemLibrary.quit_editor()
            return
        if now-state['born'] > 140:
            finish('Timeout in '+case)
            return
        if case == 'begin':
            if elapsed > 1.5:
                levels.editor_request_begin_play()
                transition('warmup')
            return
        game = unreal.EditorLevelLibrary.get_game_world()
        if not game:
            return
        player = unreal.GameplayStatics.get_player_character(game,0)
        pc = unreal.GameplayStatics.get_player_controller(game,0)
        if not player or not pc:
            return
        if not state.get('isolated_input'):
            # Tests inject movement on the pawn below. Ignore desktop keys while PIE has focus.
            pc.set_ignore_move_input(True)
            pc.set_ignore_look_input(True)
            state['isolated_input'] = True
        bosses = unreal.GameplayStatics.get_all_actors_of_class(game,unreal.TyrannoPursuer)
        assert len(bosses) == 1, bosses
        boss = bosses[0]
        pattern = state_name(boss)
        location = xyz(boss)
        yaw = boss.get_actor_rotation().yaw
        lowest = boss.get_editor_property('lowest_foot_clearance')
        sample = {'case':case,'elapsed':round(elapsed,2),'pattern':pattern,'position':location,
                  'yaw':round(yaw,2),'lowest_foot_cm':round(lowest,3),'player':xyz(player)}
        if case == 'dismount':
            gap = boss.get_editor_property('lowest_plinth_clearance')
            state['minimum_plinth_gap'] = min(state.get('minimum_plinth_gap',0.),gap)
            sample['minimum_plinth_gap_cm'] = round(gap,4)
        if not report['pattern_history'] or report['pattern_history'][-1]['pattern'] != pattern:
            report['pattern_history'].append(sample)
        if now-state.get('last_sample',0) > .22:
            report['samples'].append(sample)
            state['last_sample'] = now

        if case == 'warmup':
            if elapsed < 3:
                return
            assert 'EXHIBIT' in pattern.upper() and 48 < location[2] < 56, sample
            movement = player.get_component_by_class(unreal.CharacterMovementComponent)
            movement.stop_movement_immediately()
            set_point(player,-43,-710,100)
            look_at(pc,game,boss)
            transition('dismount')
        elif case == 'dismount':
            if 'DISMOUNT' in pattern.upper() and elapsed > .80:
                shot(game,pc,boss,'dismount')
            if 'DISMOUNT' in pattern.upper() and 2.5 < elapsed < 3.5:
                shot(game,pc,boss,'step_down')
            if 'PATROL' in pattern.upper():
                assert abs(location[2]) < 5 and location[1] < -85, sample
                assert state['minimum_plinth_gap'] >= -.30, state['minimum_plinth_gap']
                report['cases']['dismount'] = {'finish':location,'plinth_penetration_cm':
                    max(0.,-state['minimum_plinth_gap'])}
                state['patrol_distance'] = 0.
                state['last_pos'] = location
                transition('patrol')
            assert elapsed < 8.5, ('Never left the exhibit', sample)
        elif case == 'patrol':
            assert 'PATROL' in pattern.upper(), sample
            state['patrol_distance'] += math.dist(location,state['last_pos'])
            state['last_pos'] = location
            if elapsed > 3.0:
                shot(game,pc,boss,'patrol')
            if elapsed > 16:
                assert state['patrol_distance'] > 1350., state['patrol_distance']
                report['cases']['patrol_travel_cm'] = round(state['patrol_distance'],1)
                set_point(boss,-230,-1125,0,90)
                set_point(player,-315,-456,97)
                transition('open_chase')
        elif case == 'open_chase':
            player.add_movement_input(unreal.Vector(1,.1,0),1.,True)
            if ('CHASE' in pattern.upper() or 'SKIDTURN' in pattern.upper()) and elapsed > 1.1:
                shot(game,pc,boss,'chase')
            if 'CHASE' in pattern.upper():
                state['open_chase_seen'] = True
            state['wide_angle'] = max(state.get('wide_angle',0.),abs((yaw-90.+180.)%360.-180.))
            if elapsed > 2.45:
                assert state.get('open_chase_seen') and state['wide_angle'] > 22., (sample,state.get('wide_angle'))
                assert boss.get_editor_property('body_impacts') == 0, 'The wide turn hit a wall'
                report['cases']['wide_turn_angle'] = state['wide_angle']
                transition('open_settle')
        elif case == 'open_settle':
            if 'PATROL' in pattern.upper():
                set_point(boss,2530,795,0,90)
                set_point(player,2510,1401,97)
                transition('corner')
            assert elapsed < 7, ('Wide turn did not return to patrol',sample)
        elif case == 'corner':
            if elapsed < 1.1:
                player.add_movement_input(unreal.Vector(-1,0,0),1.,True)
            if boss.get_editor_property('body_impacts') > 0 and boss.get_editor_property('tail_impacts') == 0:
                shot(game,pc,boss,'impact')
            if 'STUNNED' in pattern.upper():
                assert boss.get_editor_property('body_impacts') == 1 and boss.get_editor_property('tail_impacts') == 1
                report['cases']['impact'] = {'body':1,'tail':1,'stun':True,'position':location}
                state['stun_position'] = location
                transition('recover')
            assert elapsed < 10, ('The hard corner did not play a wall impact',sample)
        elif case == 'recover':
            if 'PATROL' in pattern.upper() and math.dist(location,state['stun_position']) > 180:
                report['cases']['recovered_and_moved_cm'] = round(math.dist(location,state['stun_position']),1)
                # Shorten only this isolated observation; the saved map still uses one minute.
                assert abs(boss.get_editor_property('scrape_after_seconds')-60.) < .01
                boss.set_editor_property('scrape_after_seconds',5.)
                set_point(boss,-810,-892,0,90)
                set_point(player,80,-690,97)
                transition('scrape')
            assert elapsed < 18, ('Recovery did not resume movement',sample)
        elif case == 'scrape':
            if 'WALLSCRAPE' in pattern.upper() and boss.get_editor_property('scrape_strikes') >= 1:
                shot(game,pc,boss,'scrape')
            if boss.get_editor_property('scrape_strikes') >= 2:
                report['cases']['scrape'] = {'strikes':2,'separate_shortened_wait':True,'position':location}
                unreal.SystemLibrary.execute_console_command(game,'Shot showui',pc)
                transition('equipment_hud')
                return
            assert elapsed < 31, ('No scrape strikes after the shortened delay',sample)
        elif case == 'equipment_hud':
            if elapsed >= .7:
                unreal.SystemLibrary.execute_console_command(game,'Patrol.TestKey Two down',pc)
                transition('manual_equip')
        elif case == 'manual_equip':
            if elapsed >= 1.1:
                unreal.SystemLibrary.execute_console_command(game,'Patrol.TestKey Two up',pc)
                equipment = player.get_component_by_class(unreal.PatrolEquipmentComponent)
                assert equipment.get_editor_property('hand_slot') == 2
                unreal.SystemLibrary.execute_console_command(game,'Patrol.TestKey LeftMouseButton down',pc)
                transition('manual_open')
        elif case == 'manual_open':
            if 1.4 <= elapsed < 2 and not state.get('manual_captured'):
                unreal.SystemLibrary.execute_console_command(game,'Patrol.TestKey LeftMouseButton up',pc)
                views = player.get_components_by_class(unreal.StaticMeshComponent)
                notebook = next(v for v in views if v.get_name() == 'HeldNotebook')
                assert notebook.get_editor_property('visible')
                unreal.SystemLibrary.execute_console_command(game,'Shot showui',pc)
                state['manual_captured'] = True
                report['cases']['equipment_ui'] = {'notebook_selected':True,'manual_click_sent':True,
                                                  'manual_capture_requested':True}
            if elapsed >= 2.4:
                assert state.get('manual_captured'), 'Manual UI was not captured'
                finish()
    except Exception:
        finish(traceback.format_exc())


callback = unreal.register_slate_post_tick_callback(tick)
