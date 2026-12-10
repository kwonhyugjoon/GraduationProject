"""Hold each first-person view long enough to review exhibit and stair craftsmanship."""
from pathlib import Path
import time
import traceback

import unreal

review=Path(unreal.Paths.project_dir())/'Saved/Review'
views=[
    ('42_Marine_Fossil_Case',(-2510,2290,154),(-2525,2580,125)),
    ('43_Ammonite_Display',(-1010,2000,94),(-804,2475,192)),
    ('44_Wall_Mounted_Handaxe',(-2745,753,94),(-3054,650,192)),
    ('45_Upper_Adze_And_Fanlight',(-3540,2544,594),(-3663,2915,760)),
    ('46_Upper_Archaeology_Cases',(-3300,2286,594),(-3300,2540,632)),
    ('47_Facade_Fanlight',(-1200,-3650,314),(-1220,-3075,677)),
    ('48_Upper_Window_Profiles',(-4380,-2316,594),(-4730,-2420,825)),
    ('50_Savannah_Sign_Clearance',(-4140,-1810,594),(-4730,-1665,848)),
    ('49_Archive_Fossil_Impressions',(-145,2530,94),(56,2779,115)),
    ('34_Night_Circuit_Entrance',(-620,-2905,94),(-405,-2340,199)),
    ('35_Night_Circuit_Atrium',(-465,-1250,94),(75,650,438)),
    ('36_Night_Gallery_Flashlight_Off',(1980,-710,94),(2390,110,360)),
    ('37_Night_Gallery_Flashlight_On',(1980,-710,94),(2390,110,360)),
    ('16_Presentation_Flight_Vitrine',(1870,-264,94),(2300,88,131)),
    ('17_Presentation_Origins',(-2310,883,94),(-2700,1115,139)),
    ('18_Presentation_Savannah',(-2614,-1570,94),(-2910,-1685,124)),
    ('19_Archive_Stair_Side',(3070,2220,94),(2630,2498,173)),
    ('20_Archive_Stair_Back',(1650,2350,94),(2060,2580,241)),
    ('21_Entry_Stair_Side',(1715,-2375,94),(2035,-2571,159)),
    ('22_Entry_Stair_Back',(2675,-2035,94),(2465,-2205,219)),
    ('23_Entrance_Rest_Area',(-3510,-2330,94),(-3615,-2820,126)),
    ('24_Upper_Rest_Area',(3222,2360,594),(3540,2738,633)),
    ('25_Upper_Water_Station',(3320,2325,594),(3668,2510,592)),
    ('26_Flight_Seats',(2540,-1005,94),(2997,-1200,132)),
    ('27_Origins_Seat',(-2140,1065,94),(-1990,1469,132)),
    ('28_West_Promenade',(-4150,-760,94),(-4740,-306,211)),
    ('29_Upper_West_Reading',(-4205,1150,594),(-4580,1310,645)),
    ('30_Upper_South_Seat',(800,-2460,594),(931,-2815,633)),
    ('31_Archive_Wall_Seat',(-2940,2720,94),(-2480,2809,115)),
    ('40_Entry_Wall_Bench',(-2070,-2470,94),(-2465,-2850,85)),
    ('41_East_Stair_Wall_Bench',(3280,2130,94),(3670,2290,92)),
    ('32_Staff_Threshold',(1930,1030,94),(1910,1570,151)),
    ('33_Upper_Stair_Landing',(3270,2753,594),(2480,2600,600)),

]
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
assert levels.load_level('/Game/Redesign/Maps/L_GrandMuseum')
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
state={'index':-1,'since':time.monotonic(),'placed':False,'captured':False}


def stop():
    unreal.unregister_slate_post_tick_callback(callback)
    levels.editor_request_end_play()
    unreal.SystemLibrary.quit_editor()


def tick(_dt):
    try:
        now=time.monotonic()
        age=now-state['since']
        if state['index']==-1:
            if age>1.3:
                levels.editor_request_begin_play()
                state['index']=0
            return
        if state['index']==len(views):
            stop()
            return
        world=unreal.EditorLevelLibrary.get_game_world()
        if not world:
            return
        pawn=unreal.GameplayStatics.get_player_character(world,0)
        pc=unreal.GameplayStatics.get_player_controller(world,0)
        if not pawn or not pc:
            return
        name,p,look=views[state['index']]
        if not state['placed']:
            if name.startswith(('34_','37_')):
                for value in ('down','up'):
                    unreal.SystemLibrary.execute_console_command(
                        world,'Patrol.TestKey LeftMouseButton '+value,pc)
            pawn.get_component_by_class(unreal.CharacterMovementComponent).disable_movement()
            assert pawn.set_actor_location(unreal.Vector(*p),False,True)
            camera=pawn.get_component_by_class(unreal.CameraComponent)
            camera.set_field_of_view(77 if state['index']>=3 else 74)
            state.update(placed=True,since=now)
            return
        camera=unreal.GameplayStatics.get_player_camera_manager(world,0)
        pc.set_control_rotation(unreal.MathLibrary.find_look_at_rotation(
            camera.get_camera_location(),unreal.Vector(*look)))
        if age>1.25 and not state['captured']:
            unreal.log(f'PRESENTATION_REVIEW {name} {camera.get_camera_location()}')
            unreal.SystemLibrary.execute_console_command(world,
                f'HighResShot 1520x890 filename="{review/(name+".png")}"',pc)
            state['captured']=True
        if age>2.55:
            state.update(index=state['index']+1,placed=False,captured=False)
    except Exception:
        unreal.log_error(traceback.format_exc())
        stop()


callback=unreal.register_slate_post_tick_callback(tick)
