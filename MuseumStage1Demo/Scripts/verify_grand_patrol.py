"""Observe the saved patrol and scrape timing in a real PIE session."""
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback

import unreal

ROOT=Path(unreal.Paths.project_dir())
sys.path.insert(0,str(ROOT/'Scripts'))
from grand_museum_layout import MAP

levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
assert levels.load_level(MAP)
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
started=time.monotonic()
mode='boot'
checked={}
last_log=None
minutes=[]
laps=[]
scrapes=[]
archive_entered=None
blocked_scrape=None
saved_clip=None
previous_pattern=''


def finish(error=None):
    global mode,closed
    report=dict(passed=error is None,error=error,visits=checked,motion=minutes,
        laps=laps,completed_scrapes=scrapes,simulated_blocked_scrape=blocked_scrape,
        map_sha256=hashlib.sha256((ROOT/'Content/Redesign/Maps/L_GrandMuseum.umap').read_bytes()).hexdigest())
    (ROOT/'Saved/Validation/Grand_Museum_Patrol.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    unreal.log('GRAND_PUBLIC_PATROL '+('PASS' if not error else error))
    mode='closed'
    closed=time.monotonic()
    levels.editor_request_end_play()


def tick(_delta):
    global mode,last_log,previous_pattern,archive_entered,saved_clip,blocked_scrape
    try:
        elapsed=time.monotonic()-started
        if mode=='closed':
            if time.monotonic()-closed>2:
                unreal.unregister_slate_post_tick_callback(callback)
                unreal.SystemLibrary.quit_editor()
            return
        if elapsed>205:
            finish('Patrol verification timed out. Last sampled pose '+str(minutes[-1:]))
            return
        if mode=='boot' and elapsed>1.4:
            levels.editor_request_begin_play()
            mode='start'
        world=unreal.EditorLevelLibrary.get_game_world()
        if not world:
            return
        pawn=unreal.GameplayStatics.get_player_character(world,0)
        pc=unreal.GameplayStatics.get_player_controller(world,0)
        if not pawn or not pc:
            return
        boss,=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.TyrannoPursuer)
        if mode=='start':
            pc.set_ignore_move_input(True)
            pc.set_ignore_look_input(True)
            pawn.set_actor_location(unreal.Vector(330,-760,94),False,True)
            assert boss.get_editor_property('scrape_after_seconds')==45
            unreal.GameplayStatics.set_global_time_dilation(world,3.0)
            mode='observe'
        p=boss.get_actor_location()
        pattern=str(boss.get_editor_property('pattern')).split('.')[-1]
        seconds=unreal.GameplayStatics.get_time_seconds(world)
        sample=[round(seconds,2),pattern,[round(v,1) for v in (p.x,p.y,p.z)]]
        if not minutes or seconds-minutes[-1][0]>=.5 or pattern!=previous_pattern:
            minutes.append(sample)
        if not last_log or seconds-last_log[0]>=3 or pattern!=last_log[1]:
            last_log=sample
            unreal.log('GRAND_PATROL_SAMPLE '+json.dumps(sample))
        if 'WALL_SCRAPE' in pattern and pattern!=previous_pattern:
            scrapes.append(sample)
        if 'SCRAPE_APPROACH' in pattern and pattern!=previous_pattern and len(scrapes)==2 and not blocked_scrape:
            saved_clip=boss.get_editor_property('scrape_right')
            boss.set_editor_property('scrape_right',None)
            blocked_scrape={'start':sample}
        if saved_clip and 'PATROL' in pattern:
            boss.set_editor_property('scrape_right',saved_clip)
            saved_clip=None
            blocked_scrape['fallback']=sample
        previous_pattern=pattern
        if boss.get_editor_property('scrape_strikes')>0:
            checked.setdefault('wall_scrape',sample)
        if p.y<-2020:
            checked.setdefault('entrance_hall',sample)
        if 'entrance_hall' in checked and p.x<-3950:
            checked.setdefault('west_promenade',sample)
        if 'west_promenade' in checked and p.y>2020 and -3300<p.x<-700:
            checked.setdefault('fossil_archive',sample)
            if not archive_entered:
                archive_entered=sample
        if laps and -3500<p.x<-1900 and -390<p.y<-50:
            checked.setdefault('west_shortcut',sample)
        if archive_entered and abs(p.x)<485 and 610<p.y<1585:
            checked.setdefault('returned_to_hall',sample)
            laps.append({'archive':archive_entered,'hall':sample})
            archive_entered=None
        if len(laps)>=3 and len(scrapes)>=2 and 'west_shortcut' in checked and blocked_scrape and 'fallback' in blocked_scrape:
            if laps[-1]['archive'][0]>blocked_scrape['fallback'][0]:
                finish()
    except Exception:
        finish(traceback.format_exc())


callback=unreal.register_slate_post_tick_callback(tick)
