"""Test an exhibit crossing, a free throw, a wall impact and target loss in single-player PIE."""
import json
from pathlib import Path
import time
import traceback

import unreal as u

root=Path(u.Paths.project_dir())
levels=u.get_editor_subsystem(u.LevelEditorSubsystem)
assert levels.load_level('/Game/Redesign/Maps/L_GrandMuseum')
u.EditorPythonScripting.set_keep_python_script_alive(True)
state=dict(phase='start',since=time.monotonic(),start=time.monotonic())
results={}
V=u.Vector


def stage(name,now):
    state.update(phase=name,since=now)
    u.log('CONTACT_STAGE '+name)


def finish(error=None):
    results.update(passed=error is None,error=error)
    path=root/'Saved/Validation/Tyranno_Player_Contact.json'
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(results,indent=2))
    u.log('TYRANNO_PLAYER_CONTACT '+(error or 'PASS'))
    levels.editor_request_end_play()
    stage('done',time.monotonic())


def tick(_dt):
    try:
        now=time.monotonic()
        age=now-state['since']
        phase=state['phase']
        if phase=='done':
            if age>1.8:
                u.unregister_slate_post_tick_callback(callback)
                u.SystemLibrary.quit_editor()
            return
        assert now-state['start']<70,state
        if phase=='start':
            if age>1.2:
                levels.editor_request_begin_play()
                stage('spawn',now)
            return
        world=u.EditorLevelLibrary.get_game_world()
        if not world:return
        pawn=u.GameplayStatics.get_player_character(world,0)
        pc=u.GameplayStatics.get_player_controller(world,0)
        if not pawn or not pc:return
        boss,=u.GameplayStatics.get_all_actors_of_class(world,u.TyrannoPursuer)
        pattern=str(boss.get_editor_property('pattern')).split('.')[-1].split(':')[0].upper()
        hits=boss.get_editor_property('player_hits')
        walls=boss.get_editor_property('player_wall_hits')
        stunned=boss.get_editor_property('player_stunned')
        move=pawn.get_component_by_class(u.CharacterMovementComponent)
        pos=pawn.get_actor_location()
        def place(x,y,z=94):
            move.stop_movement_immediately()
            assert pawn.set_actor_location(V(x,y,z),False,True)

        if phase=='spawn':
            state['exhibit']=boss.get_actor_transform()
            boss.set_actor_tick_enabled(False)
            boss.set_actor_location(V(0,-1270,0),False,True)
            place(-305,-1270)
            stage('cross',now)
        elif phase=='cross':
            pawn.add_movement_input(V(1,0,0),1.,True)
            if age>2.4:
                results['exhibit_x']=pos.x
                assert -170<pos.x<-80 and hits==0,(pos,hits)
                boss.set_actor_transform(state['exhibit'],False,True)
                boss.set_actor_tick_enabled(True)
                place(-540,-280)
                stage('wake',now)
        elif phase=='wake':
            assert age<10,(pattern,hits)
            if pattern=='PATROL':
                assert hits==0,hits
                boss.set_actor_location(V(1320,-740,0),False,True)
                boss.set_actor_rotation(u.Rotator(pitch=0,yaw=0,roll=0),True)
                place(1535,-740)
                stage('partition',now)
        elif phase=='partition' and age>.32:
            assert hits==0,hits
            place(-3420,100,594)
            stage('upstairs',now)
        elif phase=='upstairs' and age>.55:
            assert hits==0,hits
            state['trial']=0
            stage('prepare',now)
        elif phase=='prepare':
            assert age<15,pattern
            if pattern=='PATROL' and age>1.2:
                n=state['trial']
                x=-20 if n==0 else 1250
                boss.set_actor_location(V(x-810,-740,0),False,True)
                boss.set_actor_rotation(u.Rotator(pitch=0,yaw=0,roll=0),True)
                place(x,-740)
                state.update(x=x,dx=1,chased=False)
                stage('contact',now)
        elif phase=='contact':
            n=state['trial']
            if pattern=='CHASE':state['chased']=True
            if hits==n:
                if abs(pos.y+740)>26:state['dx']=1 if pos.y<-740 else -1
                pawn.add_movement_input(V(0,state['dx'],0),.45,True)
                assert age<6,(n,pattern,pos,boss.get_actor_location(),state['chased'])
            else:
                assert state['chased'] and stunned and pattern!='CHASE',(n,stunned,pattern)
                state.update(origin=pos,max_z=pos.z,distance=0.,landed=False)
                stage('thrown',now)
        elif phase=='thrown':
            n=state['trial']
            assert hits==n+1 and pattern!='CHASE',(hits,pattern)
            state['max_z']=max(state['max_z'],pos.z)
            state['distance']=max(state['distance'],(pos-state['origin']).length())
            if stunned:
                assert pc.is_move_input_ignored()
                assert age<3.5,age
            else:
                r=dict(hits=hits,walls=walls,rise=state['max_z']-state['origin'].z,
                       distance=state['distance'],end=pos.to_tuple(),pattern=pattern)
                results['open' if n==0 else 'wall']=r
                assert not pc.is_move_input_ignored(),r
                assert r['rise']>15 and r['distance']>110,r
                assert walls==n and pos.x<1425,r
                stage('recovered',now)
        elif phase=='recovered':
            assert pattern!='CHASE' and not stunned,(pattern,hits)
            if age>1.2:
                if state['trial']==1:
                    finish()
                    return
                state['trial']=1
                place(-3420,100,594)
                stage('prepare',now)
    except Exception:
        finish(traceback.format_exc())


callback=u.register_slate_post_tick_callback(tick)
