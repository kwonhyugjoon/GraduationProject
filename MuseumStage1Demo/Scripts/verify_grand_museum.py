"""Exercise the saved architecture using the normal first-person pawn in PIE."""
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import traceback

import unreal

ROOT = Path(unreal.Paths.project_dir())
sys.path.insert(0, str(ROOT / 'Scripts'))
from grand_museum_layout import BONE_SPOTS, MAP, PUBLIC_RING, SHORTCUT, WEST_LINK, layout, upper_hide_candidates

levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
assert levels.load_level(MAP)
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
review = ROOT/'Saved/Review'
review.mkdir(parents=True,exist_ok=True)

UP = [(1420,-2690),(2436,-2690),(2440,-2140)]
EAST_BALCONY = [(3300,-2110),(3300,1765),(1295,1765),(1295,-2105)]
BALCONY = [(-1275,-2050),(-1275,-238),(-3420,-238),(-3420,1930),(-2740,1930),
           (1250,1930),(1750,2420),(1945,2635),(2015,2635)]
DOWN = [(3330,2635)]
WEST = [(3330,2325),(780,2325),(292,2100),(310,1470),(-990,948),(-1950,955),
        (-2670,965),(-3435,967),(-4140,970),(-4140,1820),(-2780,2205)]
EAST = [(1830,-1195),(1845,-1040),(1845,795),(1065,796)]
LION = [(-1880,-1173),(-2308,-860),(-2308,-435),(-2308,375)]
GALLERY_REVIEWS = [
    ('13_Lower_Wall_Relief',(-965,-760,94),(-1450,-1085,174)),
    ('14_Upper_Savannah_Exhibits',(-3980,-590,594),(-4380,-310,610)),
    ('15_Upper_Flight_Exhibits',(3358,-742,594),(3625,-480,615)),
    ('16_Presentation_Flight_Vitrine',(1820,-325,94),(2300,88,122)),
    ('17_Presentation_Origins',(-2290,862,94),(-2680,1115,120)),
    ('18_Presentation_Savannah',(-2614,-1570,94),(-2850,-1690,126)),
]
state = {'phase':'start','index':0,'born':time.monotonic(),'since':time.monotonic()}
report = {'routes':{},'cases':{},'screenshots':[]}


def vec(actor):
    p = actor.get_actor_location()
    return [round(p.x,2),round(p.y,2),round(p.z,2)]


def begin(phase):
    state.update(phase=phase,index=0,since=time.monotonic())
    state.pop('waypoint_since',None)


def finish(error=None):
    report.update(passed=error is None,error=error,phase=state['phase'],
        waypoint=state['index'],map_sha256=hashlib.sha256(
            (ROOT/'Content/Redesign/Maps/L_GrandMuseum.umap').read_bytes()).hexdigest())
    (ROOT/'Saved/Validation/Grand_Museum_PIE.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    unreal.log('GRAND_MUSEUM_PLAY_CHECK ' + ('PASS' if not error else error))
    begin('quit')
    levels.editor_request_end_play()


def sight(game,pc,target):
    eye=unreal.GameplayStatics.get_player_camera_manager(game,0).get_camera_location()
    pc.set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye,unreal.Vector(*target)))


def photo(game,pc,name):
    if name not in report['screenshots']:
        report['screenshots'].append(name)
        unreal.SystemLibrary.execute_console_command(game,
            f'HighResShot 1520x890 filename="{review / (name+".png")}"',pc)


def place(pawn,walk,x,y,z):
    walk.stop_movement_immediately()
    assert pawn.set_actor_location(unreal.Vector(x,y,z),False,True)


def check_slab(game,pawn):
    probes=[(2440,-2400,False),(2850,2635,False),(2440,-2180,True),(2850,-2635,True),
            (-2860,610,False),(-2860,-900,False),(2100,-1820,False),(2100,1820,True)]
    for x,y,has_floor in probes:
        hit=unreal.SystemLibrary.line_trace_single(game,unreal.Vector(x,y,527),unreal.Vector(x,y,488),
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,False,[pawn],unreal.DrawDebugTrace.NONE,True)
        assert bool(hit)==has_floor,(x,y,has_floor,hit)
    report['cases']['slab_openings_in_play']=len(probes)


def check_specimen_shelves(game,pawn):
    def hit(a,b):
        return unreal.SystemLibrary.line_trace_single(game,a,b,
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,False,[pawn],unreal.DrawDebugTrace.NONE,True)

    results={}
    for name,(x,y,z) in [(name,p) for name,p,_ in BONE_SPOTS]+upper_hide_candidates():
        floor=500 if z>=500 else 0
        target=unreal.Vector(x,y,z+5)
        assert hit(target,target-unreal.Vector(0,0,110)),name
        counts=[]
        for radius in (125,190,250,500):
            seen=0
            for i in range(8):
                angle=i*math.pi/4
                sx,sy=x+radius*math.cos(angle),y+radius*math.sin(angle)
                if not hit(unreal.Vector(sx,sy,floor+6),unreal.Vector(sx,sy,floor-8)):
                    continue
                center=unreal.Vector(sx,sy,floor+92)
                if unreal.SystemLibrary.capsule_trace_single(game,center,center+unreal.Vector(0,0,.5),
                        40,89,unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,False,[pawn],unreal.DrawDebugTrace.NONE,True):
                    continue
                seen+=not hit(unreal.Vector(sx,sy,floor+157),target)
            counts.append(seen)
        results[name]=counts
    report['cases']['bone_approach_visibility']=results
    assert all(any(counts[:3]) for counts in results.values()),results
    assert sum(results[name][-1] <= 2 for name in (
        'Archive_Field_Trays','Origins_Catalogue','Savannah_Horn_Shelf',
        'Savannah_Track_Table','Flight_Feather_Shelf','Flight_Joint_Tray')) >= 3,results

    static=unreal.GameplayStatics.get_all_actors_with_tag(game,'Presentation.StaticSpecimen')
    assert len(static)==len(layout()['exhibits'])
    distinct_meshes={item.get_component_by_class(unreal.StaticMeshComponent)
                    .get_editor_property('static_mesh').get_path_name() for item in static}
    assert len(distinct_meshes)==len(static),(len(distinct_meshes),len(static))
    report['cases']['unique_exhibit_meshes']=len(distinct_meshes)
    assert not unreal.GameplayStatics.get_all_actors_with_tag(game,'Prototype.Exhibit.PteranodonMount')
    report['cases']['static_exhibits_in_play']=len(static)


def check_visitor_amenities(game,pawn):
    plan=layout()
    trace=unreal.TraceTypeQuery.TRACE_TYPE_QUERY1
    debug=unreal.DrawDebugTrace.NONE
    checked=[]
    for item in plan['amenities']:
        point=unreal.Vector(*item['approach'])
        hit=unreal.SystemLibrary.line_trace_single(game,point+unreal.Vector(0,0,10),
            point-unreal.Vector(0,0,12),trace,False,[pawn],debug,True)
        assert hit,item
        center=point+unreal.Vector(0,0,92)
        hit=unreal.SystemLibrary.capsule_trace_single(game,center,center+unreal.Vector(0,0,1),
            40,89,trace,False,[pawn],debug,True)
        assert not hit,(item,hit)
        if item['kind']=='restroom':
            a,b=(unreal.Vector(*p) for p in item['door_trace'])
            assert unreal.SystemLibrary.line_trace_single(game,a,b,trace,False,[pawn],debug,True),item
        checked.append(item['kind'])

    ground_seats=[part for part in plan['parts'] if part['p'][2]<500 and part['name'].endswith('_Seat')]
    for part in ground_seats:
        x,y,_=part['p']
        angle=math.radians(part['r'][1])
        forward=unreal.Vector(-math.sin(angle),math.cos(angle),0)
        mid=unreal.Vector(x,y,102)
        assert unreal.SystemLibrary.line_trace_single(game,mid-forward*35,mid-forward*125,
            trace,False,[pawn],debug,True),(part,'wall behind seat')
        approach=unreal.Vector(x,y,92)+forward*96
        assert not unreal.SystemLibrary.capsule_trace_single(game,approach,
            approach+unreal.Vector(0,0,1),40,89,trace,False,[pawn],debug,True),(part,'seat approach')
    report['cases']['ground_seats_at_walls']=len(ground_seats)

    # Measure all upper seat footprints against atrium, exhibit and stair edges.
    distances=[]
    for part in plan['parts']:
        x,y,z=part['p']
        if z<500 or not part['name'].endswith('_Seat'):
            continue
        angle=math.radians(part['r'][1])
        c,s=math.cos(angle),math.sin(angle)
        # Include the cushioned backs and arms in the obstacle's footprint.
        corners=[(x+c*u-s*v,y+s*u+c*v) for u in (-part['size'][0]/2,part['size'][0]/2)
                 for v in (-34,29)]
        for px,py in corners:
            for (ax,ay),(bx,by) in plan['deck']['hole_edges']:
                dx,dy=bx-ax,by-ay
                t=max(0,min(1,((px-ax)*dx+(py-ay)*dy)/(dx*dx+dy*dy)))
                distances.append(math.hypot(px-ax-t*dx,py-ay-t*dy))
    assert min(distances)>=300,min(distances)
    report['cases']['amenities_with_clear_approach']={kind:checked.count(kind) for kind in sorted(set(checked))}
    report['cases']['upper_seat_clearance_cm']=round(min(distances),1)


def check_night_circuit(game):
    plan=layout()
    visible_lights=unreal.GameplayStatics.get_all_actors_of_class(game,unreal.PointLight)
    assert len(visible_lights)==sum(fixture['lit'] for fixture in plan['fixtures'])
    for lamp,expected in zip(sorted(visible_lights,key=lambda lamp:tuple(vec(lamp))),
                             sorted(plan['lights'],key=lambda light:light['p'])):
        assert math.dist(vec(lamp),expected['p'])<.1
    assert sum(not fixture['lit'] for fixture in plan['fixtures'])>len(visible_lights)
    report['cases']['night_fixture_count']=len(plan['fixtures'])


def along(pawn,path):
    i=state['index']
    x,y,z=vec(pawn)
    px,py=path[i]
    length=math.hypot(px-x,py-y)
    if length<33:
        state['index']+=1
        state['waypoint_since']=time.monotonic()
        return state['index']==len(path)
    assert time.monotonic()-state.setdefault('waypoint_since',time.monotonic())<15., (
        state['phase'],i,vec(pawn),path[i])
    scale=1. if length>100 else .67
    pawn.add_movement_input(unreal.Vector((px-x)/length,(py-y)/length,0),scale,True)
    return False


def turn_probes(game,pawn,boss):
    def sweep(origin,yaw):
        x,y=origin
        angle=math.radians(yaw)
        upper=unreal.Vector(x-58*math.cos(angle), y-58*math.sin(angle),249)
        lower=unreal.Vector(x,y,76)
        rotation=unreal.Rotator(pitch=0,yaw=yaw,roll=0)
        return any(unreal.SystemLibrary.box_trace_single(game,at,at+unreal.Vector(0,0,.5),
            unreal.Vector(*half),rotation,unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,False,[pawn,boss],
            unreal.DrawDebugTrace.NONE,True) is not None
            for at,half in ((upper,(428,150,101)),(lower,(130,111,70))))
    def arc(start,heading,direction):
        blocked=[]
        step=direction*math.pi/2
        radius=math.copysign(600,step)
        from_=math.radians(heading)
        for index in range(61):
            a=from_+step*index/60
            pos=(start[0]+radius*(math.sin(a)-math.sin(from_)),
                 start[1]+radius*(math.cos(from_)-math.cos(a)))
            if sweep(pos,math.degrees(a)):
                blocked.append(index)
        return blocked
    public=arc((-500,-1340),90,-1)
    assert not public,public
    report['cases']['rotation_proxy']={'radius_cm':600,'samples':61,'blocked_open_hall':len(public)}
    samples=0
    blocked=[]
    directions=[]
    for i,(a,b) in enumerate(zip(PUBLIC_RING,PUBLIC_RING[1:])):
        yaw=math.degrees(math.atan2(b[1]-a[1],b[0]-a[0]))
        directions.append(yaw)
        size=math.ceil(math.dist(a,b)/65)
        for j in range(size+1):
            p=tuple(a[k]+(b[k]-a[k])*j/size for k in (0,1))
            samples+=1
            if sweep(p,yaw):
                blocked.append((i,p,yaw))
    for i,here in enumerate(PUBLIC_RING[:-1]):
        yaw=directions[i-1]
        delta=(directions[i]-yaw+180)%360-180
        for j in range(1,6):
            samples+=1
            if sweep(here,yaw+delta*j/6):
                blocked.append((i,here,yaw+delta*j/6))
    assert not blocked,blocked[:24]
    report['cases']['public_ring_clearance']={'samples':samples,'blocked':0,
        'length_m':round(sum(map(lambda pair:math.dist(*pair),zip(PUBLIC_RING,PUBLIC_RING[1:])))/100,1)}
    assert not [p for p in WEST_LINK if sweep(p,180)],WEST_LINK
    report['cases']['public_crosslink_clearance']=len(WEST_LINK)
    shortcut=[]
    for a,b in zip(SHORTCUT,SHORTCUT[1:]):
        yaw=math.degrees(math.atan2(b[1]-a[1],b[0]-a[0]))
        divisions=math.ceil(math.dist(a,b)/65)
        for i in range(divisions):
            point=tuple(a[j]+(b[j]-a[j])*i/divisions for j in (0,1))
            shortcut.append((point,yaw))
    assert not [(point,yaw) for point,yaw in shortcut if sweep(point,yaw)],shortcut
    report['cases']['shortcut_clearance_samples']=len(shortcut)
    doors=[((-1450,-1170),180),((-1450,925),180),((1450,-1200),0),((1450,796),0),
           ((-3100,965),0),((1800,-2320),90)]
    assert all(sweep(*opening) for opening in doors),doors
    report['cases']['tyranno_blocked_at_doors']=len(doors)


def tick(_dt):
    try:
        now=time.monotonic()
        phase=state['phase']
        age=now-state['since']
        if phase=='quit':
            if age>1.9:
                unreal.unregister_slate_post_tick_callback(callback)
                unreal.SystemLibrary.quit_editor()
            return
        if now-state['born']>210:
            finish('Timeout in '+phase)
            return
        if phase=='start':
            if age>1.4:
                levels.editor_request_begin_play()
                begin('entry')
            return
        game=unreal.EditorLevelLibrary.get_game_world()
        if not game:
            return
        pawn=unreal.GameplayStatics.get_player_character(game,0)
        pc=unreal.GameplayStatics.get_player_controller(game,0)
        if not pawn or not pc:
            return
        walk=pawn.get_component_by_class(unreal.CharacterMovementComponent)
        boss,=unreal.GameplayStatics.get_all_actors_of_class(game,unreal.TyrannoPursuer)
        pattern=str(boss.get_editor_property('pattern')).split('.')[-1].upper()
        if 'DISMOUNT' in pattern:
            gap=boss.get_editor_property('lowest_plinth_clearance')
            state['minimum_plinth_gap']=min(state.get('minimum_plinth_gap',0),gap)
        if phase=='entry':
            if not state.get('isolated'):
                pc.set_ignore_move_input(True)
                pc.set_ignore_look_input(True)
                check_slab(game,pawn)
                turn_probes(game,pawn,boss)
                check_specimen_shelves(game,pawn)
                check_visitor_amenities(game,pawn)
                check_night_circuit(game)
                for tag,count in [('Prototype.SmallBone.Hide',4),('Prototype.Monkey.EmptyDisplay',1),
                    ('Prototype.SmallBone.HideCandidate',len(upper_hide_candidates())),
                    ('Prototype.Stage.2',1),('Prototype.Stage.3',1)]:
                    assert len(unreal.GameplayStatics.get_all_actors_with_tag(game,tag))==count,tag
                state['isolated']=True
            sight(game,pc,(-750,-2435,148))
            if age>.9:
                photo(game,pc,'01_Entrance')
                unreal.GameplayStatics.set_global_time_dilation(game,1.65)
                begin('entry_stairs')
        elif phase in ('entry_stairs','upper_east_gallery','upper_gallery','archive_stairs','west_bypass','east_loop','west_gallery_link'):
            paths={'entry_stairs':UP,'upper_east_gallery':EAST_BALCONY,'upper_gallery':BALCONY,'archive_stairs':DOWN,
                'west_bypass':WEST,'east_loop':EAST,'west_gallery_link':LION}
            if phase=='upper_gallery' and state['index']==0:
                sight(game,pc,(380,280,238))
                if age<.55:
                    return
                photo(game,pc,'03_Upper_Gallery')
            if phase=='upper_gallery' and state['index']==4:
                sight(game,pc,(-2560,2530,656))
                photo(game,pc,'07_Study_Gallery')
            if phase=='west_bypass' and state['index']==9:
                sight(game,pc,(-4640,1415,178))
                photo(game,pc,'10_West_Promenade')
            if phase=='east_loop' and state['index']==2:
                sight(game,pc,(2355,460,160))
                photo(game,pc,'05_Flight_Gallery')
            if along(pawn,paths[phase]):
                walk.stop_movement_immediately()
                at=vec(pawn)
                floor=500 if phase in ('entry_stairs','upper_east_gallery','upper_gallery') else 0
                assert abs(at[2]-floor-90)<24,(phase,at)
                report['routes'][phase]=at
                next_={'entry_stairs':'upper_east_gallery','upper_east_gallery':'upper_gallery','upper_gallery':'archive_stairs',
                    'archive_stairs':'west_bypass','west_bypass':'bypass_end',
                    'east_loop':'lion_start','west_gallery_link':'show_fossil'}
                begin(next_[phase])
        elif phase=='bypass_end':
            sight(game,pc,(-870,2455,147))
            if age>.5:
                photo(game,pc,'04_Archive')
                begin('east_start')
        elif phase=='east_start' and age>.36:
            place(pawn,walk,1065,-1195,94)
            begin('east_loop')
        elif phase=='lion_start':
            place(pawn,walk,-1073,-1172,94)
            begin('west_gallery_link')
        elif phase=='show_fossil':
            if age<.18:
                place(pawn,walk,120,-1295,94)
            sight(game,pc,(372,245,248))
            if age>.9:
                photo(game,pc,'02_Fossil_Hall')
                begin('arch_review')
        elif phase=='arch_review':
            if state['index']==0:
                place(pawn,walk,-175,699,94)
                boss.set_actor_hidden_in_game(True)
                state['index']=1
            sight(game,pc,(0,1691,276))
            if age>.7:
                photo(game,pc,'06_Archive_Arch')
            if age>1.1:
                boss.set_actor_hidden_in_game(False)
                begin('join_review')
        elif phase=='join_review':
            if state['index']==0:
                place(pawn,walk,-2290,-200,594)
                state['index']=1
            sight(game,pc,(-2290,770,418))
            if age>.7:
                photo(game,pc,'11_Aligned_Gallery_Boundary')
                begin('stonework_review')
        elif phase=='stonework_review':
            if state['index']==0:
                place(pawn,walk,-3220,2080,594)
                state['index']=1
            sight(game,pc,(-3200,2947,753))
            if age>.7:
                photo(game,pc,'12_Gallery_Stonework')
                begin('exhibit_review')
        elif phase=='exhibit_review':
            name,point,look=GALLERY_REVIEWS[state['index']]
            if age<.18:
                place(pawn,walk,*point)
            sight(game,pc,look)
            if age>.72:
                photo(game,pc,name)
            if age>1.25:
                state['index']+=1
                state['since']=now
            if state['index']==len(GALLERY_REVIEWS):
                begin('stair_review')
        elif phase=='stair_review':
            if state['index']==0:
                place(pawn,walk,3595,2510,94)
                state['index']=1
            sight(game,pc,(2520,2635,249))
            if age>.8:
                photo(game,pc,'08_Archive_Stair')
                unreal.GameplayStatics.set_global_time_dilation(game,1.)
                begin('boss_wide_setup')
        elif phase=='boss_wide_setup':
            if 'PATROL' in pattern and not boss.get_editor_property('player_stunned'):
                assert state.get('minimum_plinth_gap',-1.) >= -.30,state.get('minimum_plinth_gap')
                report['cases']['dismount_plinth_penetration_cm']=max(0.,-state['minimum_plinth_gap'])
                boss.set_actor_location(unreal.Vector(-230,-1125,0),False,True)
                boss.set_actor_rotation(unreal.Rotator(pitch=0,yaw=90,roll=0),True)
                place(pawn,walk,-315,-456,94)
                state['before_wide']=boss.get_editor_property('body_impacts')
                begin('boss_wide')
            assert age<22,(pattern,vec(boss))
        elif phase=='boss_wide':
            pawn.add_movement_input(unreal.Vector(1,.1,0),1.,True)
            yaw=boss.get_actor_rotation().yaw
            state['wide_angle']=max(state.get('wide_angle',0),abs((yaw-90+180)%360-180))
            if 'CHASE' in pattern:
                state['saw_chase']=True
            if state.get('saw_chase') and state['wide_angle']>22.:
                assert boss.get_editor_property('body_impacts')==state['before_wide']
                report['cases']['live_wide_yaw_degrees']=round(state['wide_angle'],2)
                begin('boss_settle')
            assert age<6,(pattern,state['wide_angle'],vec(boss),vec(pawn))
        elif phase=='boss_settle':
            if 'PATROL' in pattern and not boss.get_editor_property('player_stunned'):
                assert boss.set_actor_location(unreal.Vector(65,1000,0),False,True)
                boss.set_actor_rotation(unreal.Rotator(pitch=0,yaw=90,roll=0),True)
                place(pawn,walk,65,1865,94)
                begin('boss_public_arch')
            assert age<10,(pattern,vec(boss))
        elif phase=='boss_public_arch':
            pawn.add_movement_input(unreal.Vector(0,1,0),1.,True)
            if 'CHASE' in pattern and vec(boss)[1]>1750:
                report['cases']['public_arch_chase']=vec(boss)
                begin('crossing_settle')
            assert age<5,(pattern,vec(boss),vec(pawn))
        elif phase=='crossing_settle':
            if 'PATROL' in pattern and not boss.get_editor_property('player_stunned'):
                boss.set_actor_location(unreal.Vector(-640,-212,0),False,True)
                boss.set_actor_rotation(unreal.Rotator(pitch=0,yaw=180,roll=0),True)
                # Allow enough lead to cross the opening before a hit breaks pursuit.
                place(pawn,walk,-1740,-212,94)
                begin('boss_west_crossing')
            assert age<10,(pattern,vec(boss))
        elif phase=='boss_west_crossing':
            pawn.add_movement_input(unreal.Vector(-1,0,0),1.,True)
            if 'CHASE' in pattern and vec(boss)[0]<-1630:
                report['cases']['live_west_crossing']=vec(boss)
                begin('exterior_review')
            assert age<6,(pattern,vec(boss),vec(pawn))
        elif phase=='exterior_review':
            if not state['index']:
                walk.disable_movement()
                place(pawn,walk,-1880,-8150,850)
                unreal.SystemLibrary.execute_console_command(game,'Patrol.TestKey Three down',pc)
                state['index']=1
            sight(game,pc,(-520,-3030,470))
            if age>.28 and state['index']==1:
                unreal.SystemLibrary.execute_console_command(game,'Patrol.TestKey Three up',pc)
                state['index']=2
            if age>.85:
                photo(game,pc,'09_Museum_Facade')
            if age>1.6:
                finish()
    except Exception:
        finish(traceback.format_exc())


callback=unreal.register_slate_post_tick_callback(tick)
