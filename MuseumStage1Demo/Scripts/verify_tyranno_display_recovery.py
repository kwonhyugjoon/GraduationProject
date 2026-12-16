"""Exercise pursuit recovery at a display and the entrance seating corner, without saving the level."""
import hashlib
import json
from pathlib import Path
import time
import traceback
import unreal

ROOT=Path(unreal.Paths.project_dir())
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
assert levels.load_level('/Game/Redesign/Maps/L_GrandMuseum')
obstacle=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(180,-1060,62.5))
obstacle.set_actor_scale3d(unreal.Vector(1.10,4.6,1.25))
mesh=obstacle.get_component_by_class(unreal.StaticMeshComponent)
assert mesh.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cube.Cube'))
mesh.set_collision_profile_name('BlockAll')
unreal.EditorPythonScripting.set_keep_python_script_alive(True)

state={'phase':'boot','since':time.monotonic(),'changes':[]}

def position(actor):
    p=actor.get_actor_location()
    return (round(p.x,2),round(p.y,2),round(p.z,2))

def finish(error=None):
    report={'passed':error is None,'error':error,'changes':state['changes'],
            'entrance':state.get('entrance',[]),
            'map_sha256':hashlib.sha256((ROOT/'Content/Redesign/Maps/L_GrandMuseum.umap').read_bytes()).hexdigest()}
    (ROOT/'Saved/Validation/Tyranno_Display_Recovery.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    unreal.log('TYRANNO_DISPLAY_RECOVERY '+('PASS' if not error else error))
    state.update(phase='closed',since=time.monotonic())
    levels.editor_request_end_play()

def tick(_dt):
    try:
        now=time.monotonic()
        age=now-state['since']
        phase=state['phase']
        if phase=='closed':
            if age>1.6:
                # The obstacle exists only in this editor's temporary review world.
                levels.load_level('/Game/Stage1/Maps/L_MuseumStage1')
                unreal.unregister_slate_post_tick_callback(callback)
                unreal.SystemLibrary.quit_editor()
            return
        if phase=='boot':
            if age>1.3:
                levels.editor_request_begin_play()
                state.update(phase='spawn',since=now)
            return
        world=unreal.EditorLevelLibrary.get_game_world()
        if not world:
            return
        boss,=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.TyrannoPursuer)
        pawn=unreal.GameplayStatics.get_player_character(world,0)
        pc=unreal.GameplayStatics.get_player_controller(world,0)
        if not pawn or not pc:
            return
        pattern=str(boss.get_editor_property('pattern')).split('.')[-1].split(':')[0].upper()
        if phase=='spawn':
            pc.set_ignore_move_input(True)
            assert pawn.set_actor_location(unreal.Vector(380,-740,94),False,True)
            state.update(phase='warm',since=now)
        elif phase=='warm':
            if pattern=='PATROL':
                assert boss.set_actor_location(unreal.Vector(-610,-1060,0),False,True)
                boss.set_actor_rotation(unreal.Rotator(0,0,0),True)
                assert pawn.set_actor_location(unreal.Vector(610,-1090,94),False,True)
                state.update(phase='trial',since=now,last=None,move=1)
            assert age<12,(pattern,position(boss))
        elif phase=='trial':
            y=pawn.get_actor_location().y
            if y>-980:
                state['move']=-1
            elif y<-1140:
                state['move']=1
            pawn.add_movement_input(unreal.Vector(0,state['move'],0),1.,True)
            current=position(boss)
            if pattern!=state['last']:
                state['changes'].append([round(age,2),pattern,current])
                unreal.log('TYRANNO_DISPLAY_SAMPLE '+str(state['changes'][-1]))
                state['last']=pattern
            stops=[c for c in state['changes'] if c[1]=='RUN_STOP']
            if stops and age-stops[0][0]>=3.25:
                assert not any(c[1]=='WALL_IMPACT' for c in state['changes']),state['changes']
                assert len(stops)==1,('Repeated chase/stop near the same display',state['changes'])
                assert ((current[0]-stops[0][2][0])**2+(current[1]-stops[0][2][1])**2)**.5>95,(
                    'Insufficient movement after stop',current,state['changes'])
                pawn.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
                assert pawn.set_actor_location(unreal.Vector(-3420,100,594),False,True)
                state.update(phase='reset',since=now)
            assert age<13,(current,state['changes'])
        elif phase=='reset':
            assert age<15,(pattern,position(boss))
            if pattern=='PATROL' and age>3:
                assert boss.set_actor_location(unreal.Vector(-3360,-2220,0),False,True)
                boss.set_actor_rotation(unreal.Rotator(pitch=0,yaw=-90,roll=0),True)
                assert pawn.set_actor_location(unreal.Vector(-3330,-2720,94),False,True)
                state.update(phase='entrance',since=now,entrance=[],move=1,
                             initial_hits=boss.get_editor_property('player_hits'))
        elif phase=='entrance':
            # Lose the player at the bench, then require a real exit from the corner.
            changes=state['entrance']
            current=position(boss)
            if not changes or changes[-1][1]!=pattern:
                changes.append([round(age,2),pattern,current])
                if pattern=='RUN_STOP':
                    pawn.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
                    assert pawn.set_actor_location(unreal.Vector(-3420,100,594),False,True)
            modes=[entry[1] for entry in changes]
            # A direct hit now ends pursuit before a braking animation can start.
            launched=boss.get_editor_property('player_hits')>state['initial_hits']
            if 'RUN_STOP' not in modes and not launched:
                offset=pawn.get_actor_location().x+3330
                if abs(offset)>33:
                    state['move']=-1 if offset>0 else 1
                pawn.add_movement_input(unreal.Vector(state['move'],0,0),.52,True)
            elif pattern=='PATROL' and current[1]>-1700 and age-changes[-1][0]>4:
                assert 'CHASE' in modes and modes.count('BACK_AWAY')<=1,changes
                finish()
                return
            assert age<20,('Stuck at entrance seating',current,changes)
    except Exception:
        if state['phase']=='closed':
            unreal.unregister_slate_post_tick_callback(callback)
            unreal.SystemLibrary.quit_editor()
        else:
            finish(traceback.format_exc())

callback=unreal.register_slate_post_tick_callback(tick)
