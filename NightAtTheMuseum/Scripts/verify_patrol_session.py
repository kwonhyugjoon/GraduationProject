"""PIE cases for verify_lobby_boundaries.py -PatrolSessionTest. No network or saved map."""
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
    finally:
        for k in held+['S']: key(k,False)
        for delegate,callback in listeners:
            delegate.remove_callable(callback)
