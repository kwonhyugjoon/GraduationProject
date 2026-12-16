"""Create the new museum as an independent level using the demo's current player and assets."""
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import sys

import unreal

ROOT = Path(unreal.Paths.project_dir())
sys.path.insert(0, str(ROOT / 'Scripts'))
from camera_collision import configure_architecture_collision
from grand_museum_layout import (DEMO_BONE, DEMO_RETURN, EXHIBIT, MAP, PATROL_ROUTE,
    PLANNED_SCRAPE_SECONDS, PLAYER, SCRAPE, SCRAPE_ENTRY, layout)

PREFIX = '/Game/Redesign'
library = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
objects = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(['/Game'], force_rescan=True)
library.make_directory(PREFIX + '/Maps')
if library.does_asset_exist(MAP):
    assert levels.load_level(MAP)
    for actor in actors.get_all_level_actors():
        if 'GrandMuseumGenerated' in [str(tag) for tag in actor.tags]:
            assert actors.destroy_actor(actor)
else:
    assert levels.new_level(MAP)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()


def rot(pitch=0,yaw=0,roll=0):
    return unreal.Rotator(pitch=pitch,yaw=yaw,roll=roll)


def spawn(cls, name, folder, p, rotation=None, tags=()):
    actor = actors.spawn_actor_from_class(cls, unreal.Vector(*p), rotation or rot())
    assert actor, name
    actor.set_actor_label(name)
    actor.set_folder_path('GrandMuseum/' + folder)
    actor.set_editor_property('tags', [unreal.Name('GrandMuseumGenerated'), *(unreal.Name(tag) for tag in tags)])
    return actor


def batch_class():
    path = PREFIX + '/Geometry/BP_MuseumInstances'
    bp = unreal.load_asset(path) if library.does_asset_exist(path) else None
    if not bp:
        factory = unreal.BlueprintFactory()
        factory.set_editor_property('parent_class', unreal.Actor)
        bp = tools.create_asset('BP_MuseumInstances', PREFIX+'/Geometry', unreal.Blueprint, factory)
        handles = objects.k2_gather_subobject_data_for_blueprint(bp)
        handle, error = objects.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=handles[0],
            new_class=unreal.InstancedStaticMeshComponent, blueprint_context=bp))
        data = objects.k2_find_subobject_data_from_handle(handle)
        component = unreal.SubobjectDataBlueprintFunctionLibrary.get_object_for_blueprint(data,bp)
        assert component, str(error)
        objects.rename_subobject(handle, unreal.Text('Architecture'))
        unreal.BlueprintEditorLibrary.compile_blueprint(bp)
        assert library.save_loaded_asset(bp, False)
    return bp.generated_class()


def transform(part):
    return unreal.Transform(location=unreal.Vector(*part['p']),rotation=rot(*part['r']),
        scale=unreal.Vector(*(x/100 for x in part['size'])))

def matte_surface(name,rgb,emissive=None):
    path=PREFIX+'/Materials/'+name
    edit=unreal.MaterialEditingLibrary
    mat=unreal.load_asset(path) if library.does_asset_exist(path) else tools.create_asset(
        name,PREFIX+'/Materials',unreal.Material,unreal.MaterialFactoryNew())
    edit.delete_all_material_expressions(mat)
    if name in ('M_DemoReveal','M_DemoFanGlass'):
        mat.set_editor_property('used_with_instanced_static_meshes',True)
    color=edit.create_material_expression(mat,unreal.MaterialExpressionConstant3Vector,-475,-110)
    color.set_editor_property('constant',unreal.LinearColor(*rgb,1))
    assert edit.connect_material_property(color,'',unreal.MaterialProperty.MP_BASE_COLOR)
    if emissive:
        glow=edit.create_material_expression(mat,unreal.MaterialExpressionConstant3Vector,-470,20)
        glow.set_editor_property('constant',unreal.LinearColor(*emissive,1))
        assert edit.connect_material_property(glow,'',unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    for prop,value,y in ((unreal.MaterialProperty.MP_ROUGHNESS,.86,120),
                         (unreal.MaterialProperty.MP_SPECULAR,.18,220)):
        scalar=edit.create_material_expression(mat,unreal.MaterialExpressionConstant,-220,y)
        scalar.set_editor_property('r',value)
        assert edit.connect_material_property(scalar,'',prop)
    edit.recompile_material(mat)
    assert library.save_loaded_asset(mat,False)
    return mat

def custom_floor():
    path=PREFIX+'/Materials/M_GrandMuseumFloor'
    edit=unreal.MaterialEditingLibrary
    mat=unreal.load_asset(path) if library.does_asset_exist(path) else tools.create_asset(
        'M_GrandMuseumFloor',PREFIX+'/Materials',unreal.Material,unreal.MaterialFactoryNew())
    edit.delete_all_material_expressions(mat)
    mat.set_editor_property('used_with_instanced_static_meshes',True)
    custom=edit.create_material_expression(mat,unreal.MaterialExpressionCustom,-375,0)
    custom.set_editor_property('output_type',unreal.CustomMaterialOutputType.CMOT_FLOAT4)
    custom.set_editor_property('code',(ROOT/'Scripts/grand_museum_floor.hlsl').read_text(encoding='utf-8'))
    inputs=[]
    for key in ('WorldPos','Normal'):
        pin=unreal.CustomInput()
        pin.set_editor_property('input_name',key)
        inputs.append(pin)
    custom.set_editor_property('inputs',inputs)
    for pin,kind,y in zip(inputs,(unreal.MaterialExpressionWorldPosition,unreal.MaterialExpressionPixelNormalWS),(0,132)):
        node=edit.create_material_expression(mat,kind,-680,y)
        assert edit.connect_material_expressions(node,'',custom,str(pin.get_editor_property('input_name')))
    for prop,modes,y in [(unreal.MaterialProperty.MP_BASE_COLOR,(True,True,True,False),0),
                         (unreal.MaterialProperty.MP_ROUGHNESS,(False,False,False,True),143)]:
        mask=edit.create_material_expression(mat,unreal.MaterialExpressionComponentMask,-133,y)
        mask.set_editor_properties(dict(zip(('r','g','b','a'),modes)))
        assert edit.connect_material_expressions(custom,'',mask,'')
        assert edit.connect_material_property(mask,'',prop)
    edit.recompile_material(mat)
    assert library.save_loaded_asset(mat,False)
    return mat


def architecture_mesh(name,slots,refresh=False):
    path=PREFIX+'/Geometry/'+name
    if library.does_asset_exist(path) and not refresh:
        return unreal.load_asset(path)
    unreal.SystemLibrary.execute_console_command(world,'Interchange.FeatureFlags.Import.FBX 0')
    options=unreal.FbxImportUI()
    options.set_editor_properties(dict(automated_import_should_detect_type=False,
        mesh_type_to_import=unreal.FBXImportType.FBXIT_STATIC_MESH,import_as_skeletal=False,
        import_mesh=True,import_animations=False,import_materials=False,import_textures=False))
    options.static_mesh_import_data.set_editor_properties(dict(combine_meshes=True,
        transform_vertex_to_absolute=True,convert_scene=True,convert_scene_unit=True,
        force_front_x_axis=False,auto_generate_collision=False,generate_lightmap_u_vs=False,
        normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS))
    task=unreal.AssetImportTask()
    task.set_editor_properties(dict(filename=str(ROOT/'References'/(name+'.fbx')),
        destination_path=PREFIX+'/Geometry',destination_name=name,automated=True,
        save=True,replace_existing=True,options=options,factory=unreal.FbxFactory()))
    tools.import_asset_tasks([task])
    mesh=next(a for a in task.get_objects() if isinstance(a,unreal.StaticMesh))
    for i,slot in enumerate(mesh.get_editor_property('static_materials')):
        key=str(slot.get_editor_property('material_slot_name'))
        assert key in slots,key
        mesh.set_material(i,slots[key])
    body=mesh.get_editor_property('body_setup')
    body.set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    assert library.save_loaded_asset(mesh,False)
    return mesh


plan = layout()
architectural_models={'SoftBlock','ArchPanel','ReliefFrame','ReliefInlay','Fanlight','FlutedPier','ShellCrest','Outcrop','Foliage'}
meshes = {key:unreal.load_asset('/Engine/BasicShapes/'+key)
          for key in {p['mesh'] for p in plan['parts']}-architectural_models}
materials = {key:unreal.load_asset('/Game/Stage1/Materials/M_'+('GalleryFloor' if key=='gallery_floor' else key))
             for key in {p['mat'] for p in plan['parts']} if key not in ('fossil','window_matte','fixture_on','fixture_off','fixture_metal','frond')}
materials['gallery_floor']=custom_floor()
materials['frond']=matte_surface('M_MuseumFrond',(.042,.144,.081))
materials['fossil']=matte_surface('M_ExhibitFossil',(.34,.245,.158))
materials['window_matte']=matte_surface('M_NightWindowPanel',(.029,.066,.12))
materials['fixture_on']=matte_surface('M_NightFixtureLit',(.58,.39,.21),(6.5,3.4,1.5))
materials['fixture_off']=matte_surface('M_NightFixtureOff',(.16,.175,.19))
materials['fixture_metal']=unreal.load_asset('/Game/Stage1/Materials/M_bronze')
palette={
    'Bone':(.48,.356,.23),'Matrix':(.061,.093,.122),'Clay':(.41,.165,.070),
    'Flint':(.125,.173,.204),'Ochre':(.64,.394,.172),'Band':(.20,.075,.044),
    'Shell':(.57,.466,.309),'Ivory':(.72,.545,.30),
    'StoneGrey':(.295,.31,.285),'Copper':(.108,.294,.21),
    'Limestone':(.63,.59,.51),'Reveal':(.29,.234,.176),'FanGlass':(.026,.059,.101),
}
surfaces={key:matte_surface('M_Demo'+key,tint) for key,tint in palette.items()}
for key in sorted(architectural_models):
    meshes[key]=architecture_mesh('SM_Demo'+key,surfaces,refresh=True)
assert all(meshes.values()) and all(materials.values()), [k for k,a in (meshes | materials).items() if not a]
specimens={name:architecture_mesh(name,surfaces,refresh=True)
           for name in sorted({'SM_DemoSmallBone',*(item['mesh'] for item in plan['exhibits'])})}
for item in plan['exhibits']:
    display=spawn(unreal.StaticMeshActor,item['name'],'Exhibits',item['p'],rot(yaw=item['yaw'],roll=item['roll']),
                  tags=('Presentation.StaticSpecimen',))
    display.set_actor_scale3d(unreal.Vector(*([item['scale']]*3)))
    component=display.get_component_by_class(unreal.StaticMeshComponent)
    assert component.set_static_mesh(specimens[item['mesh']]), item
    component.set_collision_profile_name('NoCollision')

bone=spawn(unreal.PresentationBone,'Presentation Small Tyranno Bone','Gameplay',DEMO_BONE,
           tags=('Presentation.RecoverableBone',))
bone.set_editor_property('return_position',unreal.Vector(*DEMO_RETURN))
assert bone.get_component_by_class(unreal.StaticMeshComponent).set_static_mesh(specimens['SM_DemoSmallBone'])

grouped = defaultdict(list)
for part in plan['parts']:
    grouped[(part['mesh'],part['mat'],part['solid'])].append(part)
batch = batch_class()
counts = []
for (mesh,mat,solid), parts in sorted(grouped.items()):
    if not materials[mat].get_editor_property('used_with_instanced_static_meshes'):
        materials[mat].set_editor_property('used_with_instanced_static_meshes',True)
        unreal.MaterialEditingLibrary.recompile_material(materials[mat])
        assert library.save_loaded_asset(materials[mat], False)
    actor = spawn(batch, f'{mesh}_{mat}_' + ('Solid' if solid else 'Trim'), 'Architecture', (0,0,0))
    component = actor.get_component_by_class(unreal.InstancedStaticMeshComponent)
    component.set_static_mesh(meshes[mesh])
    component.set_material(0,materials[mat])
    if mat.startswith('fixture_'):
        component.set_cast_shadow(False)
    configure_architecture_collision(component,solid)
    component.add_instances([transform(p) for p in parts],False,False,False)
    assert component.get_instance_count() == len(parts), (mesh,mat,solid)
    counts.append([mesh,mat,solid,len(parts)])

arch=spawn(unreal.StaticMeshActor,'Archive Stone Arch','Architecture',(0,1695,0))
arch_component=arch.get_component_by_class(unreal.StaticMeshComponent)
arch_mesh=architecture_mesh('SM_ArchiveArch',{'Arch_Limestone':materials['stone'],
    'Arch_DressedStone':materials['stone_light'],'Arch_ShadowStone':materials['stone_dark'],
    'Arch_Bronze':materials['brass']})
assert arch_component.set_static_mesh(arch_mesh)
configure_architecture_collision(arch_component,True)
for frame in plan['arch_frames']:
    arch=spawn(unreal.StaticMeshActor,frame['name'],'Architecture/'+frame.get('folder','Facade'),frame['p'])
    arch.set_actor_scale3d(unreal.Vector(*frame['scale']))
    component=arch.get_component_by_class(unreal.StaticMeshComponent)
    assert component.set_static_mesh(arch_mesh)
    component.set_collision_profile_name('NoCollision')

slab_mesh=architecture_mesh('SM_UpperGallerySlab',{'Deck_Stone':materials['gallery_floor'],
    'Deck_Edge':materials['stone_dark']},refresh=True)
slab_bounds=slab_mesh.get_bounds()
assert abs(slab_bounds.origin.z-490)<.5 and abs(slab_bounds.box_extent.z-10)<.5,slab_bounds
slab=spawn(unreal.StaticMeshActor,'Upper Gallery Slab','Architecture',(0,0,0))
slab_component=slab.get_component_by_class(unreal.StaticMeshComponent)
assert slab_component.set_static_mesh(slab_mesh)
configure_architecture_collision(slab_component,True)

text_material = unreal.load_asset('/Game/Stage1/Materials/M_MuseumSignage')
for entry in plan['signs']:
    actor = spawn(unreal.TextRenderActor,entry['name'],'Wayfinding',entry['p'],rot(yaw=entry['yaw']))
    label = actor.get_component_by_class(unreal.TextRenderComponent)
    label.set_text(unreal.Text(entry['label']))
    width, height = entry['w'], entry['h']
    cap=16 if len(entry['label'])>17 else 20
    label.set_world_size(min(cap,width/(.64*len(entry['label'])),height*.75))
    label.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
    label.set_vertical_alignment(unreal.VerticalTextAligment.EVRTA_TEXT_CENTER)
    label.set_text_render_color(unreal.Color(235,215,168,255))
    label.set_text_material(text_material)

for entry in plan['lights']:
    lamp = spawn(unreal.PointLight,entry['name'],'Lighting',entry['p'])
    light = lamp.get_component_by_class(unreal.PointLightComponent)
    light.set_mobility(unreal.ComponentMobility.MOVABLE)
    light.set_intensity(entry['power'])
    light.set_attenuation_radius(entry['radius'])
    light.set_light_color(unreal.LinearColor(1,.81,.59,1))
    light.set_cast_shadows(True)
    light.set_editor_property('source_radius',8)

sky = spawn(unreal.SkyLight,'Night Ambient','Lighting',(0,0,800))
ambient = sky.get_component_by_class(unreal.SkyLightComponent)
ambient.set_mobility(unreal.ComponentMobility.MOVABLE)
ambient.set_editor_property('source_type',unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
night_cube=unreal.load_asset('/Engine/MapTemplates/Sky/DaylightAmbientCubemap')
ambient.set_editor_property('cubemap',night_cube)
ambient.set_light_color(unreal.LinearColor(.62,.72,.93,1))
ambient.set_intensity(.18)
post = spawn(unreal.PostProcessVolume,'Museum Exposure','Lighting',(0,0,300))
post.set_editor_property('unbound',True)
settings = post.get_editor_property('settings')
settings.set_editor_properties(dict(override_auto_exposure_method=True,
    auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL,override_auto_exposure_bias=True,
    auto_exposure_bias=-3.78,override_auto_exposure_apply_physical_camera_exposure=True,
    auto_exposure_apply_physical_camera_exposure=False,override_bloom_intensity=True,bloom_intensity=.18,
    ambient_cubemap=night_cube,override_ambient_cubemap_intensity=True,ambient_cubemap_intensity=.18,
    override_ambient_cubemap_tint=True,ambient_cubemap_tint=unreal.LinearColor(.52,.64,.84,1)))
post.set_editor_property('settings',settings)

for marker in plan['marks']:
    point = spawn(unreal.TargetPoint,marker['name'],'Gameplay markers',marker['p'],tags=marker['tags'])
    point.set_editor_property('hidden', True)

spawn(unreal.PlayerStart,'Visitor Entrance','Gameplay',PLAYER,rot(yaw=79))
mode_bp = unreal.load_asset('/Game/Prototype/Blueprints/BP_NightMuseumMode')
assert mode_bp
world.get_world_settings().set_editor_property('default_game_mode',mode_bp.generated_class())
model = spawn(unreal.StaticMeshActor,'Patrol Uniform Display','Gameplay',(-1410,-2540,24),rot(yaw=-50),
    tags=('PatrolColorPreview',))
comp = model.get_component_by_class(unreal.StaticMeshComponent)
assert comp.set_static_mesh(unreal.load_asset('/Game/Stage1/Characters/SM_PatrolV15_Dummy'))
comp.set_collision_profile_name('NoCollision')

boss = spawn(unreal.TyrannoPursuer,'Tyrannosaurus Exhibit','Gameplay',EXHIBIT,rot(yaw=-90),
    tags=('Prototype.Tyranno.Live',))
for key,name in dict(fossil_mesh='SK_Tyranno',idle='AN_Tyranno_Idle',walk='AN_Tyranno_Walk',
    run='AN_Tyranno_Run',run_stop='AN_Tyranno_RunStop',skid_left='AN_Tyranno_SkidTurn_L',
    skid_right='AN_Tyranno_SkidTurn_R',hit_left='AN_Tyranno_TurnWallHit_L',hit_right='AN_Tyranno_TurnWallHit_R',
    scrape_left='AN_Tyranno_WallScrape_L',scrape_right='AN_Tyranno_WallScrape_R').items():
    asset = unreal.load_asset('/Game/TyrannoMotionV17/' + name)
    assert asset, name
    boss.set_editor_property(key,asset)
boss.set_editor_property('patrol_points',[unreal.Vector(x,y,0) for x,y in PATROL_ROUTE])
boss.set_editor_property('scrape_position',unreal.Vector(*SCRAPE))
boss.set_editor_property('scrape_patrol_entry',unreal.Vector(*SCRAPE_ENTRY,0))
boss.set_editor_property('scrape_after_seconds',PLANNED_SCRAPE_SECONDS)
boss.get_editor_property('body').set_skinned_asset_and_update(boss.get_editor_property('fossil_mesh'),True)
assert levels.save_current_level()
path = ROOT / ('Content/' + MAP.removeprefix('/Game/') + '.umap')
report = ROOT / 'Saved/Validation/Grand_Museum_Layout.json'
report.parent.mkdir(parents=True, exist_ok=True)
report.write_text(json.dumps(dict(map=MAP,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
    geometry=len(plan['parts']),batches=counts,lights=len(plan['lights']),marks=plan['marks'],
    static_specimens=len(plan['exhibits']), specimen_types=len(specimens)-1, exhibits=plan['exhibits'], amenities=plan['amenities'], fixtures=plan['fixtures'],
    planned_scrape_seconds=PLANNED_SCRAPE_SECONDS),indent=2), encoding='utf8')
unreal.log('GRAND_MUSEUM_SAVED ' + MAP)
