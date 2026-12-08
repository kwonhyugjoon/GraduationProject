"""Walk the presentation route and complete the objective through normal input."""
import hashlib
import json
import math
from pathlib import Path
import time
import traceback

import unreal


ROOT=Path(unreal.Paths.project_dir())
MAP='/Game/Redesign/Maps/L_GrandMuseum'
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
assert levels.load_level(MAP)
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
outbound=[(105,-2390),(-320,-1745),(-930,-1172),(-1855,-1172),(-2190,-1048),(-2615,-1285)]
inbound=[(-2500,-1044),(-1940,-1168),(-1250,-1168),(-680,-827),(-320,-380),(380,4)]
state={'phase':'boot','started':time.monotonic(),'since':time.monotonic(),'waypoint':0}
report={'phases':[]}


def stage(name):
    state.update(phase=name,since=time.monotonic(),waypoint=0)
    report['phases'].append(name)
    unreal.log('PRESENTATION_BONE_STAGE '+name)


def finish(error=None):
    report.update(passed=error is None,error=error,map_sha256=hashlib.sha256(
        (ROOT/'Content/Redesign/Maps/L_GrandMuseum.umap').read_bytes()).hexdigest())
    (ROOT/'Saved/Validation/Presentation_Bone_PIE.json').write_text(
        json.dumps(report,indent=2),encoding='utf-8')
    unreal.log('PRESENTATION_BONE '+('PASS' if error is None else error))
    stage('closed')
    levels.editor_request_end_play()


def movement(pawn, waypoints):
    i=state['waypoint']
    position=pawn.get_actor_location()
    x,y=waypoints[i]
    dx,dy=x-position.x,y-position.y
    distance=math.hypot(dx,dy)
    if distance < 32:
        state['waypoint']+=1
        state['since']=time.monotonic()
        return state['waypoint']==len(waypoints)
    assert time.monotonic()-state['since'] < 12, (state['phase'],i,position,x,y)
    pawn.add_movement_input(unreal.Vector(dx/distance,dy/distance,0),1.0 if distance>90 else .67,True)
    return False


def aim(game,pc,target):
    eye=unreal.GameplayStatics.get_player_camera_manager(game,0).get_camera_location()
    pc.set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye,target))


def interact(game,pc,pressed):
    unreal.SystemLibrary.execute_console_command(game,'Patrol.TestKey E '+('down' if pressed else 'up'),pc)


def tick(_dt):
    try:
        now=time.monotonic()
        phase=state['phase']
        age=now-state['since']
        if phase=='closed':
            if age>2:
                unreal.unregister_slate_post_tick_callback(callback)
                unreal.SystemLibrary.quit_editor()
            return
        if now-state['started']>130:
            finish('Timed out in '+phase)
            return
        if phase=='boot':
            if age>1.4:
                levels.editor_request_begin_play()
                stage('ready')
            return
        game=unreal.EditorLevelLibrary.get_game_world()
        if not game:
            return
        pawn=unreal.GameplayStatics.get_player_character(game,0)
        pc=unreal.GameplayStatics.get_player_controller(game,0)
        if not pawn or not pc:
            return
        bone,=unreal.GameplayStatics.get_all_actors_of_class(game,unreal.PresentationBone)
        phase_name=str(bone.get_editor_property('state')).upper()
        if phase=='ready':
            assert 'HIDDEN' in phase_name
            pc.set_ignore_move_input(True)
            pc.set_ignore_look_input(True)
            unreal.GameplayStatics.set_global_time_dilation(game,1.7)
            interact(game,pc,True)
            stage('out_of_range')
        elif phase=='out_of_range' and age>.23:
            interact(game,pc,False)
            assert 'HIDDEN' in phase_name
            report['distance_guard']=True
            stage('search_walk')
        elif phase=='search_walk':
            if movement(pawn,outbound):
                stage('aim_at_bone')
        elif phase=='aim_at_bone':
            aim(game,pc,bone.get_actor_location()+unreal.Vector(0,0,4))
            if age>.35:
                interact(game,pc,True)
                stage('pick')
        elif phase=='pick' and age>.24:
            interact(game,pc,False)
            assert 'CARRIED' in phase_name,(phase_name,pawn.get_actor_location())
            report['picked_up']=True
            stage('return_walk')
        elif phase=='return_walk':
            if movement(pawn,inbound):
                stage('aim_at_cradle')
        elif phase=='aim_at_cradle':
            aim(game,pc,bone.get_editor_property('return_position')+unreal.Vector(0,0,4))
            if age>.35:
                interact(game,pc,True)
                stage('return')
        elif phase=='return' and age>.26:
            interact(game,pc,False)
            assert 'RETURNED' in phase_name,(phase_name,pawn.get_actor_location())
            delta=bone.get_actor_location()-bone.get_editor_property('return_position')
            assert max(abs(delta.x),abs(delta.y),abs(delta.z))<.2,delta
            report['returned']=True
            report['return_location_cm']=[round(v,2) for v in (bone.get_actor_location().x,
                bone.get_actor_location().y,bone.get_actor_location().z)]
            file=ROOT/'Saved/Review/38_Tyranno_Exhibit_Bone_Returned.png'
            unreal.SystemLibrary.execute_console_command(game,
                f'HighResShot 1520x890 filename="{file}"',pc)
            stage('return_review')
        elif phase=='return_review' and age>.7:
            finish()
    except Exception:
        finish(traceback.format_exc())


callback=unreal.register_slate_post_tick_callback(tick)
