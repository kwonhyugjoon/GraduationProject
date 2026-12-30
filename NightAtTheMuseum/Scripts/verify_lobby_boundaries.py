"""Run with -ExecutePythonScript in UE. All lobby fixtures are temporary, never saved."""
import json, math, time, traceback
from pathlib import Path
import unreal as u

session_test = '-PatrolSessionTest' in u.SystemLibrary.get_command_line().split()
report = Path(u.Paths.project_dir()) / 'Saved/Validation' / ('patrol_session.json' if session_test else 'lobby_boundaries.json')
report.parent.mkdir(parents=True, exist_ok=True)
level = u.get_editor_subsystem(u.LevelEditorSubsystem)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
assert level.load_level('/Engine/Maps/Templates/Template_Default')
floor = 2000  # Keep local lobby coordinates clear of the engine template.
cube = u.load_asset('/Engine/BasicShapes/Cube.Cube')
fixtures = []
boxes = []
walls = []
results = []
# Main doors and pickup markers from the presentation demo's grand_museum_layout.
# The security room, screens and target IDs are test fixtures. No puzzle locks.
# Room, main door centre, width, inward normal, marker centre, approach side on X.
rooms = [
    ('Security', (-280,-3000), 240, (0,-1), (-690,-3650,96), 1),
    ('Spear', (-1450,925), 262, (-1,0), (-1840,370,96), -1),
    ('Shield', (1450,-1200), 262, (1,0), (2760,-1525,100), -1),
    ('LionBone', (-1450,-1170), 252, (-1,0), (-2200,-1320,71), -1),
]
route = [(-280,-3500),(-280,-2650),(-280,925),(-2070,925),(-2070,430),
         (-2070,925),(950,925),(950,-1200),(2500,-1200),(2540,-1525),
         (2500,-1200),(-2410,-1170),(-2410,-1320)]

def block(name, x, y, z, w, d, h, *tags):
    boxes.append([name,x,y,z,w,d,h])
    a = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(x,y,z+floor))
    fixtures.append(a)
    a.set_actor_label(name)
    a.set_editor_property('tags', [name,*tags])
    a.set_actor_scale3d(u.Vector(w/100,d/100,h/100))
    mesh = a.get_component_by_class(u.StaticMeshComponent)
    if 'Patrol.Grabbable' in tags:
        mesh.set_mobility(u.ComponentMobility.MOVABLE)
    assert mesh.set_static_mesh(cube)
    mesh.set_collision_profile_name('BlockAll')

def wall(axis, fixed, lo, hi, *openings):
    # Only the sections used by the route are reproduced.
    start = lo
    for mid,width in (*openings,(hi,0)):
        end = mid-width/2
        xy = (fixed,(start+end)/2)
        size = (38,end-start)
        if axis == 'Y':
            xy, size = xy[::-1], size[::-1]
        walls.append((*xy,*size))
        block('Wall_'+str(len(fixtures)), *xy, 160, *size, 320)
        start = mid+width/2

block('Floor',0,-1000,-50,8000,6500,100)
wall('Y',-3000,-3200,3200,(-280,240))
wall('Y',-3950,-880,320)
for x in (-880,320):
    wall('X',x,-3950,-3000)
for lo,hi,door in [(235,1570,(925,262)),(-1980,-675,(-1170,252))]:
    wall('X',-1450,lo,hi,door)
    wall('X',-3100,lo,hi)
    for y in (lo,hi):
        wall('Y',y,-3100,-1450)
wall('X',1450,-1970,1580,(-1200,262),(796,252))
wall('X',3098,-1970,1580)
for y in (-1970,1580):
    wall('Y',y,1450,3098)
block('Exhibit',380,330,24,510,450,48)
for name,(x,y),width,(nx,ny),(tx,ty,tz),side in rooms:
    block('Entry_'+name,x,y,284,38 if nx else width,width if nx else 38,72)
    block(name,tx,ty,tz,24,24,24,'Patrol.Grabbable','Patrol.Id.'+name)
    block('Screen_'+name,tx,ty+95,120,104,16,240)

def check(name, ok, **values):
    results.append(dict(name=name, passed=bool(ok), **values))
    assert ok, results[-1]

def interaction_checks(gear,player_id,item,name,case,expected,key):
    action = u.PatrolInteractionAction
    requests,uses = [],[]
    listener = gear.get_editor_property('on_interaction_request')
    used = gear.get_editor_property('on_item_used')
    resolve = gear.resolve_interaction_request
    origin = item.get_actor_location()
    def receive(req):
        requests.append(req.copy())
    def on_use(actor):
        uses.append(actor)
    def verify(held):
        assert gear.get_editor_property('held_item') == (item if held else None)
        assert item.get_editor_property('hidden') == held
        assert item.get_actor_enable_collision() != held
    def press(button,kind=None,hold=.07):
        count = len(requests)
        key(button,True)
        yield hold
        key(button,False)
        yield .05
        assert len(requests)==count+int(kind is not None),(name,case,button,count,len(requests))
        if kind is not None:
            req = requests[-1]
            assert req.action==kind and req.player_id==player_id
            assert str(req.target_id)=='Patrol.Id.'+name
            assert all(old.request_id<req.request_id for old in requests[:-1])
            return req

    listener.add_callable(receive)
    used.add_callable(on_use)
    try:
        verify(False)
        grab = yield from press('E',action.GRAB if expected else None)
        verify(False)
        if expected:
            # A rejection must release the pending request without transferring the item.
            assert resolve(grab,False,origin)
            verify(False)
            retry = yield from press('E',action.GRAB,.2)
            assert not resolve(grab,True,origin)
            yield from press('E')
            verify(False)
            assert resolve(retry,True,origin) and not resolve(retry,True,origin)
            verify(True)
            yield from press('E')
            if case=='retry':
                # The item stays held while the normal slots keep their left-click actions.
                assert gear.get_editor_property('hand_slot')==1
                light = gear.get_editor_property('flashlight_on')
                yield from press('LeftMouseButton')
                assert gear.get_editor_property('flashlight_on')!=light
                yield from press('LeftMouseButton')
                yield from press('Two',hold=.45)
                yield from press('LeftMouseButton',hold=.35)
                yield from press('Q')
                yield from press('LeftMouseButton',hold=.3)
                # Press during the actual transition, not after a timed key release.
                count = len(requests)
                key('Three',True)
                for _ in range(4):
                    yield 0
                    if gear.get_editor_property('hand_slot')==3:
                        break
                assert gear.get_editor_property('hand_slot')==3 and not gear.is_equipment_ready()
                key('Three',False)
                key('LeftMouseButton',True)
                yield .2
                key('LeftMouseButton',False)
                yield .07
                assert len(requests)==count
                verify(True)
                assert gear.get_editor_property('hand_slot')==3 and gear.is_equipment_ready()
                use = yield from press('LeftMouseButton',action.USE)
                assert resolve(use,False,origin) and not uses
                use = yield from press('LeftMouseButton',action.USE,.3)
                assert not uses and resolve(use,True,origin)
                assert not resolve(use,True,origin) and uses==[item]
                verify(True)
                late = yield from press('LeftMouseButton',action.USE)
                yield from press('One',hold=.35)
                assert not resolve(late,True,origin) and uses==[item]
            drop = yield from press('Q',action.DROP)
            assert resolve(drop,False,origin)
            verify(True)
            retry = yield from press('Q',action.DROP)
            verify(True)
            destination = origin+u.Vector(0,5 if case=='retry' else 0,0)
            assert resolve(retry,True,destination) and not resolve(retry,True,origin)
            assert (item.get_actor_location()-destination).length()<.01
            verify(False)
        check(name+'_'+case+'_requests',len(uses)==int(case=='retry'),player=player_id,
              target_id='Patrol.Id.'+name,requests=[r.request_id for r in requests],
              actions=[str(r.action) for r in requests],uses=len(uses))
    finally:
        listener.remove_callable(receive)
        used.remove_callable(on_use)

def run(world, pc, pawn):
    move = pawn.get_component_by_class(u.CharacterMovementComponent)
    capsule = pawn.get_component_by_class(u.CapsuleComponent)
    radius = capsule.get_scaled_capsule_radius()
    half_height = capsule.get_scaled_capsule_half_height()
    camera = u.GameplayStatics.get_player_camera_manager(world,0)
    player_input = next(i for i in u.ObjectIterator(u.PatrolPlayerInput) if i.get_outer()==pc)
    gear = pawn.get_component_by_class(u.PatrolEquipmentComponent)
    player_id = pc.get_editor_property('player_state').get_editor_property('player_id')
    def key(k,down):
        u.SystemLibrary.execute_console_command(world,'Patrol.TestKey '+k+(' down' if down else ' up'),pc)
    def place(x,y):
        move.stop_movement_immediately()
        pawn.set_actor_location(u.Vector(x,y,floor+92.15),False,True)
    def pos():
        p = pawn.get_actor_location()
        # Rounding the replay position can put an inclusive 235 cm sample out of reach.
        return [p.x,p.y,p.z-floor]

    # Walk a continuous route on the same pawn. Only the isolated wall tests teleport.
    u.SystemLibrary.execute_console_command(world,'t.MaxFPS 60',pc)
    if session_test:
        import sys
        sys.path.insert(0,str(Path(u.Paths.project_dir())/'Scripts'))
        from verify_patrol_session import session_checks
        place(-500,-3650)
        pc.set_control_rotation(u.Rotator(yaw=180,pitch=-20))
        yield .6
        item, = u.GameplayStatics.get_all_actors_with_tag(world,'Security')
        yield from session_checks(pawn,player_input,gear,item,key,check,rooms)
        return
    place(*route[0])
    yield .55
    assert move.is_moving_on_ground()
    key('LeftShift',True)
    key('W',True)
    for index,(x,y) in enumerate(route[1:],1):
        started = time.monotonic()
        while True:
            p = pawn.get_actor_location()
            gap = math.hypot(x-p.x,y-p.y)
            if gap < 32 or time.monotonic()-started > 12:
                break
            pc.set_control_rotation(u.Rotator(yaw=math.degrees(math.atan2(y-p.y,x-p.x))))
            yield 0
        check('route_'+str(index),gap<32 and move.is_moving_on_ground(),goal=[x,y],position=pos())
        move.stop_movement_immediately()
    key('W',False)
    key('LeftShift',False)
    yield .1

    for name,(x,y),width,(nx,ny),target,side in rooms:
        # Aim at the solid partition beside the door, then verify the capsule stops at its face.
        offset = width/2+95
        place(x-ny*offset-nx*210,y+nx*offset-ny*210)
        pc.set_control_rotation(u.Rotator(yaw=math.degrees(math.atan2(ny,nx))))
        key('W',True)
        yield 1.05
        p = pawn.get_actor_location()
        clearance = (x-p.x)*nx+(y-p.y)*ny-19
        speed = pawn.get_velocity().length()
        check(name+'_wall',abs(clearance-radius)<1 and speed<1,
              position=pos(),gap=round(clearance,3),radius=radius,half_height=half_height,speed=round(speed,3))
        key('W',False)
        yield .1

    # Freeze vertical floor correction so the 3D boundary stays exactly reproducible.
    z = pawn.get_actor_location().z
    move.disable_movement()
    for name,door,width,normal,(tx,ty,tz),side in rooms:
        item, = u.GameplayStatics.get_all_actors_with_tag(world,name)
        target = item.get_actor_location()
        for case,d in [('inside',234),('edge',235),('outside',236),('screen',190),('look_away',190),('retry',190)]:
            span = math.sqrt(d*d-(target.z-z)**2)
            x,y = (tx,ty+span) if case=='screen' else (tx+side*span,ty)
            # Keep a rounded boundary coordinate on the inclusive side of the sphere.
            if case=='edge' and (x-tx)**2+(z-target.z)**2>d*d:
                x = math.nextafter(x,tx)
            pawn.set_actor_location(u.Vector(x,y,z),False,True)
            yield .08
            # The first-person camera rotates around the capsule, shifting the eye.
            for _ in range(3):
                aim = u.MathLibrary.find_look_at_rotation(camera.get_camera_location(),target)
                pc.set_control_rotation(aim)
                yield .08
            if case=='look_away':
                aim.yaw += 45
                pc.set_control_rotation(aim)
                yield .1
            eye = camera.get_camera_location()
            facing = camera.get_camera_rotation().get_forward_vector()
            alignment = facing.dot((target-eye).normal())
            demo = target+u.Vector(0,0,4)-eye
            dot = facing.dot(demo.normal())
            hit = u.SystemLibrary.line_trace_single(world,eye,target+u.Vector(0,0,4),
                u.TraceTypeQuery.TRACE_TYPE_QUERY1,False,[pawn,item],u.DrawDebugTrace.NONE,True)
            candidate = player_input.find_grab_target()
            distance = (target-pawn.get_actor_location()).length()
            expected = name if case in ('inside','edge','retry') else None
            actual = candidate.get_actor_label() if candidate else None
            aligned = alignment<.9 if case=='look_away' else alignment>.999
            check(name+'_'+case,aligned and abs(distance-d)<.005 and actual==expected and (hit is not None)==(case=='screen'),
                  position=pos(),target=[tx,ty,tz],distance=distance,expected=expected,candidate=actual,
                  eye=[eye.x,eye.y,eye.z-floor],forward=[facing.x,facing.y,facing.z],
                  demo_distance=round(demo.length(),3),demo_allowed=demo.length()<=235 and dot>=.90 and hit is None,
                  blocked=hit is not None,aim_dot=round(alignment,5))
            yield from interaction_checks(gear,player_id,item,name,case,expected,key)

u.EditorPythonScripting.set_keep_python_script_alive(True)
start = time.monotonic()
due = start+3
task = None
done = False

def tick(delta):
    global due,task,done
    now = time.monotonic()
    if now<due:
        return
    if done:
        u.unregister_slate_post_tick_callback(handle)
        for actor in fixtures:
            actors.destroy_actor(actor)
        u.SystemLibrary.quit_editor()
        return
    error = None
    try:
        if now-start>130:
            raise TimeoutError('Lobby check timed out')
        if task is None:
            world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
            if not world:
                return
            pc = u.GameplayStatics.get_player_controller(world,0)
            pawn = u.GameplayStatics.get_player_character(world,0)
            if not pc or not pawn:
                return
            task = run(world,pc,pawn)
        due = now+next(task)
        return
    except StopIteration:
        pass
    except Exception:
        error = traceback.format_exc()
    report.write_text(json.dumps(dict(passed=not error,error=error,results=results,rooms=rooms,route=route,
                                      floor_z=floor,boxes=boxes,walls=walls),
                                 indent=2),encoding='utf8')
    done = True
    due = now+3
    level.editor_request_end_play()

level.editor_request_begin_play()
handle = u.register_slate_post_tick_callback(tick)
