"""PIE cases for verify_lobby_boundaries.py -PatrolSessionTest. No network or saved map."""
from pathlib import Path
import unreal as u


def session_checks(pawn,controls,gear,item,key,check):
    session = controls.get_patrol_session()
    action,state = u.PatrolSessionAction,u.PatrolSessionState
    sent,equipment,items = [],[],[]
    player = 41
    origin = item.get_actor_location()
    seq = 0

    def request(kind,code,ready=False):
        count = len(sent)
        assert session.request_session(kind,ready) and len(sent)==count+1
        req = sent[-1]
        assert req.message_id==code and req.ready==ready
        assert all(r.request_id<req.request_id for r in sent[:-1])
        return req

    def receive(req,offset=1,approved=True,**overrides):
        nonlocal seq
        seq += 1
        msg = req.copy()
        msg.message_id += offset
        msg.sequence = seq
        msg.player_id = player
        msg.approved = approved
        for field,value in overrides.items():
            setattr(msg,field,value)
        return session.receive_session_signal(msg)

    def confirm(req):
        assert receive(req) and receive(req,2)

    def phase(name,expected):
        actual = session.get_editor_property('state')
        allowed = session.allows_gameplay()
        check(name,actual==expected and allowed==(expected==state.PLAYING),
              state=str(actual),allowed=allowed,sequence=seq,requests=len(sent))

    def idle(name):
        intent = controls.get_editor_property('movement_request')
        speed = pawn.get_velocity().length()
        check(name,speed<1 and intent.world_input.length()<.01 and not intent.sprint
              and gear.get_editor_property('hand_slot')==1 and not equipment and not items,
              speed=speed,slot=gear.get_editor_property('hand_slot'))

    def press(button):
        key(button,True)
        yield .08
        key(button,False)
        yield .06

    def record_session(req): sent.append(req.copy())
    def record_gear(req): equipment.append(req.copy())
    def record_item(req): items.append(req.copy())
    listeners = [(session.get_editor_property('on_session_request'),record_session),
                 (gear.get_editor_property('on_equipment_request'),record_gear),
                 (gear.get_editor_property('on_interaction_request'),record_item)]
    check('unbound_join_keeps_solo',not session.request_session(action.JOIN) and session.allows_gameplay())
    for delegate,callback in listeners:
        delegate.add_callable(callback)
    held = ['W','LeftShift','SpaceBar','Two','LeftMouseButton','E']
    resolve = gear.resolve_interaction_request
    try:
        check('solo',session.allows_gameplay() and controls.find_grab_target()==item)
        assert not session.request_session(action.START)
        join = request(action.JOIN,0x0101)
        assert not session.request_session(action.JOIN)
        assert receive(join,approved=False)
        phase('join_rejected',state.DISCONNECTED)
        join = request(action.JOIN,0x0101)
        assert not receive(join,2) and not receive(join,request_id=join.request_id+1)
        assert receive(join) and not receive(join)
        assert not receive(join,2,sequence=seq) and not receive(join,2,player_id=42)
        assert receive(join,2)
        phase('joined',state.LOBBY)
        assert session.get_editor_property('player_id')==player
        assert not session.request_session(action.START)
        yield from press('E')
        yield from press('SpaceBar')
        gear.select_hand_slot(2)
        gear.toggle_flashlight()
        sprint = u.PatrolMoveInput(u.Vector(1,0,0),True)
        controls.set_movement_response(sprint,join.connection_id)
        yield .15
        idle('lobby_input_blocked')

        ready = request(action.SET_READY,0x0121,True)
        assert not session.request_session(action.SET_READY,True)
        assert receive(ready) and not receive(ready,2,ready=False)
        phase('ready_ack_only',state.LOBBY)
        assert receive(ready,2)
        phase('ready',state.READY)
        confirm(request(action.SET_READY,0x0121))
        phase('ready_cancelled',state.LOBBY)
        confirm(request(action.SET_READY,0x0121,True))
        start = request(action.START,0x0131)
        assert receive(start,approved=False) and not receive(start,2)
        phase('start_rejected',state.READY)
        for k in held: key(k,True)
        yield .3
        idle('held_during_ready')
        start = request(action.START,0x0131)
        assert not receive(start,2)
        assert receive(start)
        phase('start_ack_only',state.READY)
        assert receive(start,2)
        phase('loading',state.LOADING)
        load = request(action.LOAD_COMPLETE,0x0141)
        assert not receive(load,2)
        assert receive(load)
        phase('load_ack_only',state.LOADING)
        yield .2
        idle('held_during_loading')
        assert receive(load,2) and not receive(load,2)
        phase('playing',state.PLAYING)
        yield .25
        idle('no_buffered_input')
        for k in held: key(k,False)
        yield .15
        idle('no_action_on_release')
        assert controls.find_grab_target()==item
        yield from press('E')
        first, = items
        assert first.player_id==player and first.connection_id==join.connection_id
        assert str(first.target_id)=='Patrol.Id.Security'
        assert resolve(first,False,origin)
        yield from press('E')
        grab = items[-1]
        assert resolve(grab,True,origin)
        yield from press('Q')
        old_drop = items[-1]
        yield from press('LeftMouseButton')
        old_click, = equipment
        check('fresh_interaction',len(items)==3 and old_drop.action==u.PatrolInteractionAction.DROP
              and gear.get_editor_property('held_item')==item,player=grab.player_id)
        equipment.clear()
        items.clear()
        key('S',True)
        key('LeftShift',True)
        yield .36
        check('fresh_sprint',pawn.get_velocity().length()>500,speed=pawn.get_velocity().length())
        leave = request(action.LEAVE,0x0111)
        yield .18
        idle('leave_stops_sprint')
        key('S',False)
        key('LeftShift',False)
        assert receive(leave,approved=False)
        phase('leave_rejected',state.PLAYING)
        check('late_event_after_rejected_leave',not receive(leave,2) and session.allows_gameplay())
        assert gear.get_editor_property('held_item')==item
        leave = request(action.LEAVE,0x0111)
        assert not receive(leave,2) and receive(leave)
        assert not receive(leave,2,player_id=42) and receive(leave,2)
        phase('left',state.DISCONNECTED)
        check('released_on_leave',not gear.get_editor_property('held_item') and item.get_actor_enable_collision()
              and not item.get_editor_property('hidden'))

        again = request(action.JOIN,0x0101)
        assert again.connection_id!=join.connection_id and not session.disconnect(join.connection_id)
        assert not receive(join,2,sequence=9999)
        confirm(again)
        confirm(request(action.SET_READY,0x0121,True))
        assert receive(start,2,connection_id=again.connection_id,request_id=0)
        phase('another_player_started',state.LOADING)
        confirm(request(action.LOAD_COMPLETE,0x0141))
        assert not resolve(old_drop,True,origin) and not gear.resolve_equipment_request(old_click,True)
        assert not receive(leave,2)
        phase('rejoined_same_id',state.PLAYING)
        controls.set_movement_response(sprint,join.connection_id)
        yield .3
        idle('old_movement_ignored')
        controls.set_movement_response(sprint,again.connection_id)
        yield .38
        check('current_movement_applied',pawn.get_velocity().x>500,speed=pawn.get_velocity().x)
        controls.clear_movement_response()
        yield .3
        yield from press('LeftMouseButton')
        new_click, = equipment
        assert new_click.connection_id==again.connection_id and new_click.connection_id!=old_click.connection_id
        assert not gear.resolve_equipment_request(old_click,True)
        check('only_current_click_applied',gear.resolve_equipment_request(new_click,True)
              and not gear.get_editor_property('flashlight_on'))
        equipment.clear()
        yield from press('Two')
        check('fresh_equipment',len(equipment)==1 and equipment[0].target_id==2)
        assert session.disconnect(again.connection_id)
        assert not gear.resolve_equipment_request(equipment.pop(),True)
        phase('connection_lost',state.DISCONNECTED)
        yield from press('W')
        idle('disconnected_input_blocked')
        player = 73
        third = request(action.JOIN,0x0101)
        confirm(third)
        assert not receive(again,2,sequence=9999,player_id=41)
        check('replacement_keeps_new_id',session.get_editor_property('player_id')==player,player=player)
        pending = request(action.SET_READY,0x0121,True)
        assert not receive(pending,player_id=41)
        assert not receive(pending,message_id=0x0113,player_id=41,request_id=0)
        phase('previous_player_cannot_ready_or_remove_replacement',state.LOBBY)
        assert receive(pending,message_id=0x0113,request_id=0)
        assert not receive(pending)
        phase('forced_leave_during_ready',state.DISCONNECTED)
        yield from room_checks(pawn,session,player,request,receive,confirm,key,check,equipment)
        yield from reentry_checks(pawn,controls,player,request,receive,confirm,key,check)
    finally:
        for k in held+['S']: key(k,False)
        for delegate,callback in listeners:
            delegate.remove_callable(callback)


def room_checks(pawn,session,player,request,receive,confirm,key,check,equipment):
    pc = pawn.get_controller()
    world = pawn.get_world()
    action = u.PatrolSessionAction
    find = session.find_room_character
    z = pawn.get_actor_location().z
    pawn.set_actor_location(u.Vector(-600,-2000,z),False,True)
    pc.set_control_rotation(u.Rotator(pitch=-10,yaw=0))
    me = u.PatrolRoomMember(player,pawn.get_actor_location(),0)
    left = u.PatrolRoomMember(0,u.Vector(-110,-2110,z),180)
    right = u.PatrolRoomMember(82,u.Vector(-110,-1950,z),180)
    roster = [left,me,right]

    def actors():
        return u.GameplayStatics.get_all_actors_of_class(world,u.Character)

    def shot(name):
        path = Path(u.Paths.project_dir()) / 'Saved/Review' / ('room_'+name+'.png')
        path.parent.mkdir(parents=True,exist_ok=True)
        u.SystemLibrary.execute_console_command(world,'Shot filename="'+str(path)+'" -nosuffix',pc)

    join = request(action.JOIN,0x0101)
    assert receive(join)
    check('room_ack_only',not find(player) and len(actors())==1)
    assert not receive(join,2,members=[left,right])
    assert receive(join,2,members=roster+[left])
    yield .5
    a,b = find(0),find(82)
    check('room_unique_ids',find(player)==pawn and a and b and a!=b and len(actors())==3,
          actors=[c.get_name() for c in actors()],ids=[player,0,82])
    mesh, = a.get_components_by_class(u.SkeletalMeshComponent)
    check('room_world_body',not a.get_controller() and not a.get_component_by_class(u.CameraComponent)
          and not a.get_component_by_class(u.PatrolEquipmentComponent) and pc.get_view_target()==pawn
          and mesh.get_editor_property('skeletal_mesh_asset').get_name()=='SK_PatrolWorld'
          and mesh.get_anim_instance() and not mesh.get_editor_property('owner_no_see'))
    check('room_grounded',all(c.get_component_by_class(u.CharacterMovementComponent).is_moving_on_ground()
          and abs(c.get_actor_location().z-z)<1 for c in (a,b)),z=[c.get_actor_location().z for c in (a,b)])

    def update(members,**kw):
        return receive(join,2,request_id=0,members=members,**kw)

    ready = request(action.SET_READY,0x0121,True)
    extra = u.PatrolRoomMember(99,u.Vector(50,-2000,z),180)
    assert not update([me,left,right,extra]) and not update([me,left,u.PatrolRoomMember()])
    assert not update([me],connection_id=join.connection_id-1,sequence=99999)
    assert not update([me],sequence=1)
    check('room_bad_lists_ignored',len(actors())==3 and not find(99) and find(0)==a and find(82)==b)
    blocked = u.PatrolRoomMember(88,u.Vector(1450,-600,z),180)
    accepted = update([me,extra,blocked])
    check('room_blocked_spawn_preserves_team',not accepted and len(actors())==3 and not find(99) and
          not find(88) and find(0)==a and find(82)==b and a.get_actor_enable_collision()
          and b.get_actor_enable_collision(),accepted=accepted,actors=[c.get_name() for c in actors()])
    assert update([right,left,me]) and receive(ready) and receive(ready,2)
    check('room_ready_preserved',session.get_editor_property('state')==u.PatrolSessionState.READY)
    confirm(request(action.START,0x0131))
    confirm(request(action.LOAD_COMPLETE,0x0141))
    gear = pawn.get_component_by_class(u.PatrolEquipmentComponent)
    if not gear.get_editor_property('flashlight_on'):
        gear.toggle_flashlight()
        assert gear.resolve_equipment_request(equipment.pop(),True)
    yield .25
    shot('three')
    yield .8

    initial = a.get_actor_location()
    waiting = b.get_actor_location()
    steps = []
    key('W',True)
    repeated = False
    while initial.x-a.get_actor_location().x<145:
        a.add_movement_input(u.Vector(-1,0,0),1,True)
        yield 0
        steps.append(mesh.get_socket_location('foot_l').x-a.get_actor_location().x)
        if not repeated and initial.x-a.get_actor_location().x>=40:
            repeated = True
            before = a.get_actor_location()
            speed = a.get_velocity().length()
            assert update(roster)
            check('room_duplicate_during_walk',find(0)==a and find(82)==b and len(actors())==3 and
                  (a.get_actor_location()-before).length()<.01 and a.get_velocity().length()==speed and speed>0,
                  speed=speed)
            shot('walk')
        assert len(steps)<180
    key('W',False)
    check('room_independent_walk',repeated and pawn.get_velocity().x>250 and a.get_velocity().x<-250 and
          (b.get_actor_location()-waiting).length()<1 and max(steps)-min(steps)>5,
          local=pawn.get_velocity().x,peer=a.get_velocity().x,foot_range=max(steps)-min(steps))
    yield .55
    check('room_stop',all(c.get_velocity().length()<1 for c in (pawn,a,b)),
          speeds=[c.get_velocity().length() for c in (pawn,a,b)])
    assert receive(join,message_id=0x0113,player_id=0,request_id=0)
    assert not receive(join,message_id=0x0113,player_id=0,request_id=0)
    yield .2
    check('room_only_departed_removed',not find(0) and find(player)==pawn and find(82)==b and
          len(actors())==2 and (b.get_actor_location()-waiting).length()<1 and pc.get_view_target()==pawn,
          actors=[c.get_name() for c in actors()],ids=[player,82])
    shot('two')
    yield .8
    key('S',True)
    yield .3
    key('S',False)
    check('room_still_playable',pawn.get_velocity().x<-250 and find(82)==b and b.get_velocity().length()<1)
    replacement = u.PatrolRoomMember(99,waiting,180)
    assert update([me,replacement])
    yield .2
    check('room_replace_same_position',not find(82) and find(99) and len(actors())==2 and
          (find(99).get_actor_location()-waiting).length()<1 and find(player)==pawn)

    # Same distance on opposite sides of the doorway and the adjoining solid wall.
    lamp = next(c for c in pawn.get_components_by_class(u.SpotLightComponent) if c.get_name()=='PatrolFlashlightBeam')
    def intensity():
        assert lamp.is_visible()
        return lamp.get_editor_property('intensity')
    def position(x,y):
        pawn.set_actor_location(u.Vector(x,y,z),False,True)
        find(99).set_actor_location(u.Vector(1710,y,z),False,True)
        pc.set_control_rotation(u.Rotator(pitch=-7,yaw=0))
    position(1200,-760)
    yield .85
    full = intensity()
    check('room_light_behind_wall',full==2850,cd=full)
    position(1200,-1200)
    yield .3
    far = intensity()
    check('room_light_doorway',0<far<full,cd=far)
    position(1480,-1200)
    yield .3
    near = intensity()
    check('room_light_near',0<near<far,cd=near)
    shot('near')
    yield .3
    pc.set_control_rotation(u.Rotator(yaw=90))
    yield .1
    check('room_light_recovering',near<intensity()<full,cd=intensity())
    yield .9
    check('room_light_restored',intensity()==full,cd=intensity())
    assert session.disconnect(join.connection_id)
    yield .2
    check('room_cleanup',not find(player) and not find(99) and actors()==[pawn] and pc.get_view_target()==pawn)


def reentry_checks(pawn,controls,player,request,receive,confirm,key,check):
    session = controls.get_patrol_session()
    find = session.find_room_character
    action = u.PatrolSessionAction
    pc = pawn.get_controller()
    z = pawn.get_actor_location().z

    def count():
        return len(u.GameplayStatics.get_all_actors_of_class(pawn.get_world(),u.Character))

    def start():
        confirm(request(action.SET_READY,0x0121,True))
        confirm(request(action.START,0x0131))
        confirm(request(action.LOAD_COMPLETE,0x0141))

    def member(pid,x,y,yaw=0):
        return u.PatrolRoomMember(pid,u.Vector(x,y,z),yaw)

    me = member(player,-720,-2000)
    staying = member(82,-720,-1740)
    slot = member(0,-720,-2260)
    roster = [me,staying,slot]
    join = request(action.JOIN,0x0101)
    assert receive(join) and receive(join,2,members=roster)
    start()
    yield .25
    check('entry_uses_assigned_position',find(player)==pawn and count()==3 and
          (pawn.get_actor_location()-me.spawn_location).length()<1,
          error_cm=(pawn.get_actor_location()-me.spawn_location).length())

    # Keep both survivors moving across departures, including immediate reuse of the same ID.
    other = find(82)
    key('W',True)
    for _ in range(12):
        other.add_movement_input(u.Vector(1,0,0),1,True)
        yield 0
    for step,next_id in enumerate([0,41,0,0]):
        departing = find(slot.player_id)
        previous = departing.get_name()
        for _ in range(5):
            departing.add_movement_input(u.Vector(1,0,0),1,True)
            other.add_movement_input(u.Vector(1,0,0),1,True)
            yield 0
        assert departing.get_velocity().x>0
        departing.add_movement_input(u.Vector(1,0,0),1,True)
        assert receive(join,message_id=0x0113,request_id=0,player_id=slot.player_id)
        assert not find(slot.player_id) and count()==2
        slot = member(next_id,-720,-2260)
        roster = [slot,me,staying]
        assert receive(join,2,request_id=0,members=roster)
        fresh = find(next_id)
        assert receive(join,2,request_id=0,members=roster[::-1])
        assert not receive(join,message_id=0x0113,request_id=0,player_id=next_id,sequence=1)
        other.add_movement_input(u.Vector(1,0,0),1,True)
        yield 0
        check('reentry_slot_'+str(step),count()==3 and fresh==find(next_id) and fresh.get_name()!=previous
              and fresh.get_velocity().length()<1 and (fresh.get_actor_location()-slot.spawn_location).length()<1
              and find(player)==pawn and find(82)==other and min(other.get_velocity().x,pawn.get_velocity().x)>250,
              player=next_id,old=previous,new=fresh.get_name(),speeds=[c.get_velocity().x for c in (pawn,other,fresh)])

    # Leave mid-sprint without a frame between disconnect and the next join.
    key('LeftShift',True)
    sprint = u.PatrolMoveInput(u.Vector(1,0,0),True)
    controls.set_movement_response(sprint,join.connection_id)
    yield .3
    assert pawn.get_velocity().length()>500
    old = pawn.get_actor_location()
    # A shove queued on the last frame belongs to the old connection.
    pawn.launch_character(u.Vector(0,480,0),True,True)
    assert session.disconnect(join.connection_id)
    assert count()==1 and not find(player)
    again = request(action.JOIN,0x0101)
    assert receive(again)
    # Neither an obstructed local start nor a failed teammate spawn can commit a partial room.
    blocked = member(7,1450,-600)
    new_start = member(player,-840,-2100,90)
    assert not receive(again,2,members=[member(player,1450,-600),staying])
    assert not receive(again,2,members=[new_start,staying,blocked])
    check('reentry_rollback',count()==1 and not find(player) and pawn.get_actor_enable_collision()
          and abs(pc.get_control_rotation().yaw)<.1 and abs(pawn.get_actor_rotation().yaw)<.1
          and (pawn.get_actor_location()-old).length()<.01 and not session.allows_gameplay())
    swap = u.PatrolRoomMember(41,old,180)
    assert receive(again,2,members=[swap,staying,new_start])
    start()
    # Later rosters are membership updates, even if they repeat an earlier start pose.
    assert receive(again,2,request_id=0,members=[me,staying,swap])
    controls.set_movement_response(sprint,join.connection_id)
    yield .3
    intent = controls.get_editor_property('movement_request')
    check('reentry_no_old_input',count()==3 and find(player)==pawn and pc.get_view_target()==pawn and
          pawn.get_velocity().length()<1 and not intent.sprint and intent.world_input.length()<.01 and
          abs(pc.get_control_rotation().yaw-90)<.1 and (pawn.get_actor_location()-new_start.spawn_location).length()<1
          and (find(41).get_actor_location()-old).length()<1,speed=pawn.get_velocity().length(),
          offset_cm=(pawn.get_actor_location()-new_start.spawn_location).length(),
          pending=intent.world_input.length(),sprint=intent.sprint,yaw=pc.get_control_rotation().yaw)
    key('W',False)
    key('LeftShift',False)
    yield .1
    key('W',True)
    yield .3
    key('W',False)
    check('reentry_fresh_input',pawn.get_velocity().y>290 and abs(pawn.get_velocity().x)<1,
          speed=pawn.get_velocity().y)
    confirm(request(action.LEAVE,0x0111))
    check('reentry_left_clean',count()==1 and not find(41) and not find(82) and not find(player))
