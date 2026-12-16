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
outbound=[(1420,-2690),(2436,-2690),(2440,-2140),(1295,-2105),(-1275,-2050),
          (-1275,-238),(-3420,-238),(-3420,1930),(-4007,1930)]
inbound=[(-4007,1930),(-3420,1930),(-2740,1930),(1250,1930),(1750,2420),(1945,2635),(2015,2635),
         (3330,2635),(3330,2325),(780,2325),(292,2100),(310,1470),(-220,990),(-220,40),(380,4)]
state={'phase':'boot','started':time.monotonic(),'since':time.monotonic(),'waypoint':0}
report={'phases':[]}


def stage(name):
    state.update(phase=name,since=time.monotonic(),waypoint=0)
    report['phases'].append(name)
    unreal.log('PRESENTATION_BONE_STAGE '+name)


def finish(error=None):
    report.update(passed=error is None,error=error,map_sha256=hashlib.sha256(
        (ROOT/'Content/Redesign/Maps/L_GrandMuseum.umap').read_bytes()).hexdigest())
    (ROOT/'Saved/Validation').mkdir(parents=True,exist_ok=True)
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
    pawn.add_movement_input(unreal.Vector(dx/distance,dy/distance,0),1.0 if distance>90 else .67,False)
    return False


def aim(game,pc,target):
    eye=unreal.GameplayStatics.get_player_camera_manager(game,0).get_camera_location()
    pc.set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye,target))


def interact(game,pc,pressed,key='E'):
    unreal.SystemLibrary.execute_console_command(game,f'Patrol.TestKey {key} '+('down' if pressed else 'up'),pc)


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
        boss,=unreal.GameplayStatics.get_all_actors_of_class(game,unreal.TyrannoPursuer)
        if boss.get_editor_property('player_stunned'):
            if phase in ('return_walk','aim_at_cradle','return'):
                assert 'CARRIED' in phase_name,phase_name
                if phase=='return':
                    interact(game,pc,False)
                if phase!='return_walk':
                    stage('return_walk')
                    state['waypoint']=len(inbound)-1
                report['kept_bone']=True
            return
        if phase=='ready':
            assert 'HIDDEN' in phase_name
            state['exhibit']=boss.get_actor_transform()
            state['yaw']=boss.get_actor_rotation().yaw
            state['start']=pawn.get_actor_location()
            report['bone']=bone.get_actor_location().to_tuple()
            assert (bone.get_actor_location()-unreal.Vector(-4007,2089,522.3)).length()<.1
            (ROOT/'Saved/Review').mkdir(parents=True,exist_ok=True)
            pc.set_ignore_look_input(True)
            unreal.GameplayStatics.set_global_time_dilation(game,1.7)
            interact(game,pc,True)
            stage('out_of_range')
        elif phase=='out_of_range' and age>1.4:
            assert 'EXHIBIT' in str(boss.get_editor_property('pattern')).upper()
            interact(game,pc,False)
            assert 'HIDDEN' in phase_name
            report['distance_guard']=True
            stage('search_walk')
        elif phase=='search_walk':
            if 'wake_cm' not in report:
                offset=pawn.get_actor_location()-state['start']
                distance=math.hypot(offset.x,offset.y)
                if 'DISMOUNT' in str(boss.get_editor_property('pattern')).upper():
                    report['wake_cm']=distance
                    assert 396<=distance<455,distance
                else:
                    assert distance<455,distance
            if movement(pawn,outbound):
                assert 'wake_cm' in report
                assert pawn.get_actor_location().z>580
                stage('aim_at_bone')
        elif phase=='aim_at_bone':
            aim(game,pc,bone.get_actor_location()+unreal.Vector(0,0,4))
            if age>.35 and not state.get('captured'):
                file=ROOT/'Saved/Review/51_Archive_Crate_Bone.png'
                unreal.SystemLibrary.execute_console_command(game,
                    f'HighResShot 1520x890 filename="{file}"',pc)
                state['captured']=True
            if age>.95:
                interact(game,pc,True)
                stage('pick')
        elif phase=='pick' and age>.24:
            interact(game,pc,False)
            assert 'CARRIED' in phase_name,(phase_name,pawn.get_actor_location())
            report['picked_up']=True
            views={m.get_name():m for m in pawn.get_components_by_class(unreal.StaticMeshComponent)}
            state['held']=views['HeldBone']
            assert not state['held'].is_visible()
            world_mesh=bone.get_component_by_class(unreal.StaticMeshComponent)
            assert world_mesh.get_num_materials()==1 and state['held'].get_num_materials()==3
            ivory=world_mesh.get_material(0).get_base_material()
            assert state['held'].get_material(2).get_base_material()==ivory
            report['bone_material']=ivory.get_name()
            interact(game,pc,True,'Two')
            stage('notebook')
        elif phase=='notebook' and age>.55:
            interact(game,pc,False,'Two')
            interact(game,pc,True,'LeftMouseButton')
            stage('reading')
        elif phase=='reading' and age>.08:
            interact(game,pc,False,'LeftMouseButton')
            interact(game,pc,True,'Q')
            stage('manual_guard')
        elif phase=='manual_guard' and age>.38:
            interact(game,pc,False,'Q')
            assert 'CARRIED' in phase_name,phase_name
            report['kept_during_read']=True
            interact(game,pc,True,'Three')
            stage('inspect')
        elif phase=='inspect' and age>.8:
            interact(game,pc,False,'Three')
            assert state['held'].is_visible()
            report['bone_in_hand']=True
            stage('approach')
        elif phase=='approach':
            if not movement(pawn,[(-4007,2010)]):
                return
            interact(game,pc,True,'Q')
            stage('blocked')
        elif phase=='blocked' and age>.20:
            interact(game,pc,False,'Q')
            assert 'CARRIED' in phase_name,phase_name
            report['blocked_crate_drop']=True
            pc.set_control_rotation(unreal.Rotator(pitch=-45,yaw=-90,roll=0))
            stage('turn')
        elif phase=='turn' and age>.3:
            interact(game,pc,True,'Q')
            stage('drop')
        elif phase=='drop' and age>.2:
            interact(game,pc,False,'Q')
            assert 'DROPPED' in phase_name,phase_name
            assert not state['held'].is_visible()
            assert abs(bone.get_actor_location().z-500.3)<1,bone.get_actor_location()
            report['dropped']=bone.get_actor_location().to_tuple()
            stage('look_down')
        elif phase=='look_down':
            aim(game,pc,bone.get_actor_location()+unreal.Vector(0,0,4))
            if age>.38:
                interact(game,pc,True)
                stage('recover')
        elif phase=='recover' and age>.25:
            interact(game,pc,False)
            assert 'CARRIED' in phase_name,phase_name
            assert state['held'].is_visible()
            report['recovered_drop']=True
            interact(game,pc,True,'One')
            stage('reequip')
        elif phase=='reequip' and age>.42:
            interact(game,pc,False,'One')
            assert not state['held'].is_visible()
            stage('return_walk')
        elif phase=='return_walk':
            if movement(pawn,inbound):
                stage('aim_at_cradle')
        elif phase=='aim_at_cradle':
            aim(game,pc,bone.get_editor_property('return_position')+unreal.Vector(0,0,4))
            if age>.35:
                interact(game,pc,True)
                stage('return')
        elif phase=='return' and age>.85:
            interact(game,pc,False)
            assert 'RETURNED' in phase_name,(phase_name,pawn.get_actor_location(),boss.get_actor_location(),
                boss.get_editor_property('pattern'),boss.get_editor_property('player_hits'))
            delta=bone.get_actor_location()-bone.get_editor_property('return_position')
            assert max(abs(delta.x),abs(delta.y),abs(delta.z))<.2,delta
            report['returned']=True
            report['return_location_cm']=[round(v,2) for v in (bone.get_actor_location().x,
                bone.get_actor_location().y,bone.get_actor_location().z)]
            file=ROOT/'Saved/Review/38_Tyranno_Exhibit_Bone_Returned.png'
            unreal.SystemLibrary.execute_console_command(game,
                f'HighResShot 1520x890 filename="{file}"',pc)
            stage('return_review')
        elif phase=='return_review' and age>2.1:
            origin=state['exhibit']
            assert 'EXHIBIT' in str(boss.get_editor_property('pattern')).upper()
            assert not boss.is_actor_tick_enabled()
            assert (boss.get_actor_location()-origin.translation).length()<.2
            assert abs(boss.get_actor_rotation().yaw-state['yaw'])<.2
            assert 'RETURNED' in phase_name
            report['exhibit_restored']=True
            assert not pc.is_move_input_ignored()
            interact(game,pc,True,'C')
            stage('color')
        elif phase=='color' and age>.45:
            interact(game,pc,False,'C')
            assert pawn.get_component_by_class(unreal.PatrolAppearanceComponent).is_picker_open()
            report['opened_colors']=True
            finish()
    except Exception:
        finish(traceback.format_exc())


callback=unreal.register_slate_post_tick_callback(tick)
