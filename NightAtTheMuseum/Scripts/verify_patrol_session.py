"""PIE cases for verify_lobby_boundaries.py -PatrolSessionTest. No network or saved map."""
from pathlib import Path
import unreal as u


ROOM_IDS = (41,73,0)


def session_checks(pawn,controls,gear,item,key,check,rooms):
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

    def record_session(req):
        sent.append(req.copy())
        if req.message_id==0x0221: items.append(req.copy())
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
        key('W',True)
        key('E',True)
        cancel = request(action.SET_READY,0x0121)
        assert receive(cancel) and not session.request_session(action.START)
        assert not receive(cancel,message_id=0x0133,request_id=0)
        yield .08
        key('E',False)
        assert receive(cancel,2)
        phase('ready_cancelled',state.LOBBY)
        yield .1
        idle('cancel_with_held_move_and_grab_tap')
        confirm(request(action.SET_READY,0x0121,True))
        start = request(action.START,0x0131)
        assert receive(start,approved=False) and not receive(start,2)
        phase('start_rejected',state.READY)
        for k in held:
            if k!='W': key(k,True)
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
        pc = pawn.get_controller()
        for button in ('W','E','SpaceBar'):
            u.SystemLibrary.execute_console_command(pawn.get_world(),'Patrol.TestKey '+button+' repeat',pc)
        yield .25
        idle('no_buffered_input')
        for k in held: key(k,False)
        yield .15
        idle('no_action_on_release')
        assert controls.find_grab_target()==item
        key('E',True)
        key('E',False)
        yield .1
        check('fresh_quick_grab_once',len(items)==1 and items[0].action==u.PatrolInteractionAction.GRAB,
              requests=len(items))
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
        key('W',True)
        key('LeftShift',True)
        yield from press('E')
        idle('loading_grab_tap')
        confirm(request(action.LOAD_COMPLETE,0x0141))
        assert not resolve(old_drop,True,origin) and not gear.resolve_equipment_request(old_click,True)
        assert not receive(leave,2)
        phase('rejoined_same_id',state.PLAYING)
        yield .1
        idle('remote_start_no_buffered_input')
        # Release a blocked press and press again before the next input tick.
        for button in ('W','LeftShift'):
            key(button,False)
            key(button,True)
        yield .2
        intent = controls.get_editor_property('movement_request')
        check('same_frame_repress_sprints',intent.sprint and intent.world_input.x<-.9 and
              pawn.get_velocity().x<-150 and not items,speed=pawn.get_velocity().length())
        key('W',False)
        key('LeftShift',False)
        yield .25
        idle('repressed_keys_stop')
        # A valid quick tap must still process its own release.
        key('W',True)
        key('W',False)
        yield .2
        idle('same_frame_tap_does_not_stick')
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
        # Replay the same three lanes from each player's camera in a single PIE run.
        for player in ROOM_IDS:
            roster = [u.PatrolRoomMember(pid,u.Vector(-720,-2000+i*200,pawn.get_actor_location().z),0)
                      for i,pid in enumerate(ROOM_IDS)]
            join = request(action.JOIN,0x0101)
            assert receive(join) and receive(join,2,members=roster)
            confirm(request(action.SET_READY,0x0121,True))
            confirm(request(action.START,0x0131))
            confirm(request(action.LOAD_COMPLETE,0x0141))
            yield from boundary_checks(pawn,controls,gear,key,check,rooms,items)
            if player==0:
                # Only the room transport is bound for this pass.
                direct = gear.get_editor_property('on_interaction_request')
                direct.remove_callable(record_item)
                try:
                    yield from ownership_checks(pawn,controls,gear,item,join,request,receive,confirm,press,key,check,items,equipment)
                finally:
                    direct.add_callable(record_item)
            confirm(request(action.LEAVE,0x0111))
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


def ownership_checks(pawn,controls,gear,item,join,request,receive,confirm,press,key,check,items,equipment):
    session = controls.get_patrol_session()
    player = session.get_editor_property('player_id')
    pc = pawn.get_controller()
    camera = u.GameplayStatics.get_player_camera_manager(pawn.get_world(),0)
    origin = item.get_actor_location()
    action = u.PatrolInteractionAction
    used = []
    def on_use(actor): used.append(actor)
    def owner(expected):
        holders = [pid for pid in ROOM_IDS if session.find_held_item(pid)==item]
        return (holders==([] if expected is None else [expected]) and
                gear.get_editor_property('held_item')==(item if expected==player else None) and
                item.get_editor_property('hidden')==(expected is not None) and
                item.get_actor_enable_collision()==(expected is None))
    def signal(req,code=0x0223,**overrides):
        fields = dict(message_id=code,request_id=req.request_id,player_id=req.player_id,
                      action=req.action,target_id=req.target_id)
        fields.update(overrides)
        return receive(join,**fields)
    def distance():
        return (item.get_actor_location()-pawn.get_actor_location()).length()
    def walk(button):
        key(button,True)
        yield .3
        key(button,False)
        yield .25
        for _ in range(5):
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(),origin))
            yield 0
    def send(button,kind):
        before = len(items)
        yield from press(button)
        assert len(items)==before+1
        req = items[-1]
        assert req.message_id==0x0221 and req.player_id==player and req.connection_id==join.connection_id
        assert str(req.target_id)=='Patrol.Id.Security' and req.action==kind
        return req

    listener = gear.get_editor_property('on_item_used')
    listener.add_callable(on_use)
    try:
        pawn.set_actor_location(u.Vector(origin.x+265,origin.y,pawn.get_actor_location().z),False,True)
        pc.set_control_rotation(u.Rotator(yaw=180,pitch=-15))
        yield .2
        before = len(items)
        yield from press('E')
        check('item_too_far',distance()>235 and len(items)==before and owner(None),distance=distance())
        yield from walk('W')
        first = yield from send('E',action.GRAB)
        yield from walk('S')
        assert distance()>235 and signal(first,0x0222,approved=False)
        check('item_range_rejected',owner(None) and not signal(first),distance=distance())
        yield from walk('W')
        grab = yield from send('E',action.GRAB)
        assert not signal(grab,connection_id=join.connection_id-1)
        assert not signal(grab,target_id='Patrol.Id.Shield') and not signal(grab,action=action.DROP)
        assert not signal(grab,0x0222,player_id=73) and signal(grab,0x0222)
        check('item_waits_for_event',owner(None) and distance()<=235,distance=distance())
        assert signal(grab) and not signal(grab)
        check('item_grabbed',owner(player) and not signal(grab,player_id=41),player=player)
        yield from press('Three')
        assert gear.resolve_equipment_request(equipment[-1],True)
        yield .45
        use = yield from send('LeftMouseButton',action.USE)
        assert signal(use,0x0222) and not used and signal(use)
        check('item_used_once',not signal(use) and used==[item] and owner(player))
        drop = yield from send('Q',action.DROP)
        assert signal(drop,0x0222,approved=False) and owner(player)
        retry = yield from send('Q',action.DROP)
        assert not signal(drop) and signal(retry,0x0222) and owner(player)
        point = origin+u.Vector(0,-12,0)
        assert signal(retry,drop_location=point) and not signal(retry,drop_location=origin)
        check('item_dropped',owner(None) and (item.get_actor_location()-point).length()<.01)

        # A peer wins while we are waiting for the same target. IDs are per player.
        item.set_actor_location(origin,False,True)
        yield .1
        pending = yield from send('E',action.GRAB)
        assert signal(pending,player_id=41) and signal(pending,0x0222,approved=False)
        assert not signal(pending,player_id=73) and not signal(pending,player_id=99)
        assert not signal(pending,player_id=73,action=action.DROP)
        check('item_peer_wins',owner(41) and not controls.find_grab_target())
        assert signal(pending,player_id=41,request_id=pending.request_id+1,action=action.USE)
        assert not signal(pending,player_id=41,request_id=pending.request_id+2,action=action.DROP,
                          target_id='Patrol.Grabbable',drop_location=point)
        assert not signal(pending,player_id=41,request_id=pending.request_id+2,action=action.DROP,
                          target_id='Patrol.Id.Spear',drop_location=point)
        check('item_wrong_id_ignored',owner(41) and (item.get_actor_location()-origin).length()<.01)
        assert signal(pending,player_id=41,request_id=pending.request_id+2,action=action.DROP,drop_location=point)
        check('item_peer_drop',not signal(pending,player_id=41) and owner(None) and used==[item] and
              (item.get_actor_location()-point).length()<.01)
        assert signal(pending,player_id=73)
        assert receive(join,message_id=0x0113,request_id=0,player_id=73)
        check('item_peer_left',owner(None) and not session.find_room_character(73))
        assert signal(pending,player_id=41,request_id=pending.request_id+3)
        me = u.PatrolRoomMember(player,pawn.get_actor_location(),180)
        assert receive(join,2,request_id=0,members=[me])
        check('item_peer_removed_by_roster',owner(None) and not session.find_room_character(41))

        # A pending leave stops new input, but ownership can still change before a refusal.
        room = u.PatrolSessionAction
        item.set_actor_location(origin,False,True)
        yield .1
        for order in ('refusal_first','event_first','approval_first'):
            for button,kind,holder in [('E',action.GRAB,player),('Q',action.DROP,None)]:
                req = yield from send(button,kind)
                if order=='approval_first': assert signal(req,0x0222)
                leave = request(room.LEAVE,0x0111)
                assert not session.allows_gameplay()
                if order=='refusal_first': assert receive(leave,approved=False)
                if order!='approval_first': assert signal(req,0x0222)
                assert signal(req,drop_location=origin) and not signal(req,drop_location=point)
                if order!='refusal_first': assert receive(leave,approved=False)
                check('item_leave_'+button+'_'+order,session.allows_gameplay() and owner(holder)
                      and (item.get_actor_location()-origin).length()<.01,request=req.request_id,
                      offset_cm=(item.get_actor_location()-origin).length())

        # A confirmed exit must still clear the old holder and any pending drop.
        grab = yield from send('E',action.GRAB)
        assert signal(grab,0x0222) and signal(grab)
        late = yield from send('Q',action.DROP)
        assert signal(late,0x0222)
        confirm(request(room.LEAVE,0x0111))
        check('item_left_with_pending_drop',owner(None) and not session.find_room_character(player))
        join = request(room.JOIN,0x0101)
        assert receive(join) and receive(join,2,members=[me])
        confirm(request(room.SET_READY,0x0121,True))
        confirm(request(room.START,0x0131))
        confirm(request(room.LOAD_COMPLETE,0x0141))
        for _ in range(5):
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(),origin))
            yield 0
        grab = yield from send('E',action.GRAB)
        assert signal(grab,0x0222) and signal(grab)
        check('item_rejoin_ignores_old_drop',not receive(late,2,drop_location=point) and owner(player)
              and (item.get_actor_location()-origin).length()<.01,connection=join.connection_id)
    finally:
        listener.remove_callable(on_use)
        item.set_actor_location(origin,False,True)


def boundary_checks(pawn,controls,gear,key,check,rooms,requests):
    world = pawn.get_world()
    pc = pawn.get_controller()
    camera = u.GameplayStatics.get_player_camera_manager(world,0)
    session = controls.get_patrol_session()
    player = session.get_editor_property('player_id')
    team = [session.find_room_character(pid) for pid in ROOM_IDS]
    actors = u.GameplayStatics.get_all_actors_of_class(world,u.Character)
    prefix = 'team_'+str(player)+'_'
    check(prefix+'roster',len(actors)==3 and all(c in team for c in actors) and
          session.find_room_character(player)==pawn and pc.get_view_target()==pawn,
          ids=list(ROOM_IDS),local=player,count=len(actors))
    radius = pawn.get_component_by_class(u.CapsuleComponent).get_scaled_capsule_radius()
    signs = (1,-1,1)

    def walk(offsets,wall):
        for c,side,sign in zip(team,offsets,signs):
            c.get_component_by_class(u.CharacterMovementComponent).stop_movement_immediately()
            start = door+tangent*side-normal*(205*sign)
            c.set_actor_location(start,False,True)
        yield 0
        key('W',True)
        start_time = u.GameplayStatics.get_time_seconds(world)
        while u.GameplayStatics.get_time_seconds(world)-start_time<1.25:
            for i,c in enumerate(team):
                direction = normal*signs[i]
                # The third lane approaches the partition obliquely, then faces the wall.
                if wall and i==2 and (c.get_actor_location()-door).dot(normal)<-56:
                    direction = (direction-tangent*.3).normal()
                facing = u.MathLibrary.find_look_at_rotation(door,door+direction)
                if c==pawn:
                    pc.set_control_rotation(facing)
                else:
                    c.set_actor_rotation(facing,False)
                    c.add_movement_input(direction,1,True)
            yield 0
        key('W',False)

    for name,(x,y),width,(nx,ny),_,_ in rooms:
        door = u.Vector(x,y,pawn.get_actor_location().z)
        normal,tangent = u.Vector(nx,ny,0),u.Vector(-ny,nx,0)
        label = prefix+name
        # Opposing lanes leave 5 cm between each outside capsule and the door frame.
        lane = width/2-radius-5
        offsets = (-lane,0,lane)
        yield from walk(offsets,False)
        depth = [(c.get_actor_location()-door).dot(normal)*s for c,s in zip(team,signs)]
        drift = [abs((c.get_actor_location()-door).dot(tangent)-o) for c,o in zip(team,offsets)]
        # Measure both the crossing and the coast after releasing the key.
        for _ in range(18):
            yield 0
        coast = [(c.get_actor_location()-door).dot(normal)*s-d for c,s,d in zip(team,signs,depth)]
        check(label+'_door',min(depth)>100 and max(drift)<1 and max(depth)-min(depth)<1 and
              max(coast)-min(coast)<1 and all(c.get_velocity().length()<1 for c in team),
              depth=depth,drift=drift,coast=coast)
        yield from walk((185,260,385),True)
        gaps = [-(c.get_actor_location()-door).dot(normal)*s-19 for c,s in zip(team,signs)]
        speeds = [c.get_velocity().length() for c in team]
        check(label+'_wall',all(abs(g-radius)<1 for g in gaps) and max(speeds)<1,
              gaps=gaps,speeds=speeds,radius=radius)

        item, = u.GameplayStatics.get_all_actors_with_tag(world,name)
        original = item.get_actor_location()
        try:
            for side in (1,-1):
                # Keep the same target within reach of all three, on alternate sides.
                target = door+tangent*260+normal*(side*130)
                item.set_actor_location(target,False,True)
                for _ in range(5):
                    pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(),target))
                    yield 0
                eye = camera.get_camera_location()
                alignment = camera.get_camera_rotation().get_forward_vector().dot((target-eye).normal())
                hit = u.SystemLibrary.line_trace_single(world,eye,target,u.TraceTypeQuery.TRACE_TYPE_QUERY1,
                    False,[pawn,item],u.DrawDebugTrace.NONE,True)
                # HitActor is output 9 of the engine's BreakHitResult tuple.
                blocker = hit.to_tuple()[9].get_actor_label() if hit else None
                distance = (item.get_actor_location()-pawn.get_actor_location()).length()
                visible = side==-signs[ROOM_IDS.index(player)]
                candidate = controls.find_grab_target()
                before = len(requests)
                key('E',True)
                yield 0
                key('E',False)
                yield 0
                sent = requests[before:]
                check(label+('_inside' if side==1 else '_outside'),
                      alignment>.999 and distance<=235 and (target-item.get_actor_location()).length()<.01 and
                      (blocker is None if visible else (blocker or '').startswith('Wall_')) and
                      candidate==(item if visible else None) and len(sent)==int(visible) and
                      all(r.player_id==player and r.action==u.PatrolInteractionAction.GRAB and
                          str(r.target_id)=='Patrol.Id.'+name for r in sent),
                      distance=distance,blocker=blocker,candidate=candidate.get_actor_label() if candidate else None,
                      requests=len(sent),aim_dot=alignment)
                if sent:
                    assert gear.resolve_interaction_request(sent[0],False,target)
        finally:
            item.set_actor_location(original,False,True)
