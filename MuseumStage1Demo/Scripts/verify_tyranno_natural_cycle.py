"""Check the exhibit trigger and one-minute patrol timer without repositioning either pawn."""
import json
from pathlib import Path
import time
import traceback

import unreal

ROOT = Path(unreal.Paths.project_dir())
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
assert levels.load_level('/Game/Prototype/Maps/L_NightMuseumPrototype')
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
state = {'start':time.monotonic(),'started':False,'quit':False}
report = {'states':[]}


def finish(error=None):
    (ROOT/'Saved/Validation/tyranno_natural_cycle.json').write_text(
        json.dumps(dict(report,passed=not error,error=error),indent=2),encoding='utf-8')
    state.update(quit=True,finished=time.monotonic())
    levels.editor_request_end_play()


def tick(delta):
    try:
        now = time.monotonic()
        if state['quit']:
            if now-state['finished'] > 2:
                unreal.unregister_slate_post_tick_callback(callback)
                unreal.SystemLibrary.quit_editor()
            return
        if now-state['start'] > 85:
            finish('Natural cycle timeout')
            return
        if not state['started']:
            if now-state['start'] > 2:
                levels.editor_request_begin_play()
                state['started'] = True
            return
        world = unreal.EditorLevelLibrary.get_game_world()
        if not world:
            return
        player = unreal.GameplayStatics.get_player_character(world,0)
        pc = unreal.GameplayStatics.get_player_controller(world,0)
        if not player or not pc:
            return
        boss = unreal.GameplayStatics.get_all_actors_of_class(world,unreal.TyrannoPursuer)[0]
        clock = unreal.GameplayStatics.get_time_seconds(world)
        if not state.get('isolated'):
            assert boss.get_editor_property('scrape_after_seconds') == 60.
            pc.set_ignore_move_input(True)
            pc.set_ignore_look_input(True)
            unreal.GameplayStatics.set_global_time_dilation(world, 2.5)
            state['isolated'] = True
        mode = str(boss.get_editor_property('pattern')).split('.')[-1].split(':')[0]
        pos = boss.get_actor_location()
        if not report['states'] or report['states'][-1]['state'] != mode:
            report['states'].append({'state':mode,'game_seconds':clock,'position':[pos.x,pos.y,pos.z]})
        if mode == 'EXHIBIT':
            # Advance naturally up the entrance lane until the fossil wakes.
            player.add_movement_input(unreal.Vector(0,1,0),1.,True)
            return
        if mode == 'DISMOUNT':
            player.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
        if mode == 'PATROL' and 'patrol_started' not in report:
            report['patrol_started'] = clock
        if mode == 'SCRAPE_APPROACH' and 'scrape_timer_reached' not in report:
            report['scrape_timer_reached'] = clock
            assert 59.5 < clock-report['patrol_started'] < 65., report
        if boss.get_editor_property('scrape_strikes') >= 2:
            assert 'scrape_timer_reached' in report
            report['strikes'] = 2
            report['natural_setup'] = 'No actor teleports and no override of the 60-second timer'
            finish()
    except Exception:
        finish(traceback.format_exc())


callback = unreal.register_slate_post_tick_callback(tick)
