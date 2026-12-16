"""Author the museum display meshes and export one FBX per exhibit in meters."""
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from grand_museum_layout import layout
from museum_exhibit_geometry import collection
from museum_architecture import modules


destination = Path(sys.argv[sys.argv.index('--') + 1])
destination.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)

materials = {}
for name, color in {
    'Bone':(.55,.43,.28,1), 'Matrix':(.13,.16,.19,1), 'Clay':(.45,.18,.09,1),
    'Flint':(.17,.23,.28,1), 'Ochre':(.64,.41,.19,1), 'Band':(.23,.09,.05,1),
    'Shell':(.72,.61,.45,1), 'Ivory':(.78,.65,.44,1),
    'StoneGrey':(.36,.39,.37,1), 'Copper':(.16,.38,.27,1),
    'Limestone':(.66,.62,.55,1), 'Reveal':(.28,.22,.18,1), 'FanGlass':(.032,.079,.113,1),
}.items():
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = color
    materials[name] = mat


def finish_object(obj, material):
    obj.data.materials.append(materials[material])
    return obj


def ellipsoid(p, radii, material, segments=12, rings=6):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, location=p)
    obj = bpy.context.object
    obj.scale = radii
    return finish_object(obj, material)


def slab(p, size, material, bevel=.04):
    bpy.ops.mesh.primitive_cube_add(size=1, location=p)
    obj = bpy.context.object
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    modifier = obj.modifiers.new('Dressed edge', 'BEVEL')
    modifier.width, modifier.segments = bevel, 1
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    return finish_object(obj, material)


def shaft(a, b, start, end, material, sides=9):
    a, b = Vector(a), Vector(b)
    bpy.ops.mesh.primitive_cone_add(vertices=sides, radius1=start, radius2=end,
        depth=(b-a).length, location=(a+b)/2)
    obj = bpy.context.object
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = (b-a).to_track_quat('Z', 'Y')
    return finish_object(obj, material)


def pottery():
    # Closed wheel-thrown profile with separate foot, dark painted shoulder, rim and interior.
    profile = [(.135,0),(.135,.022),(.15,.045),(.14,.09),(.24,.15),(.29,.26),(.29,.33),
        (.246,.43),(.16,.51),(.128,.54),(.133,.59),(.154,.61),(.153,.633),(.126,.633),
        (.111,.603),(.105,.55),(.14,.49),(.216,.427),(.265,.322),(.262,.258),(.196,.168),
        (.106,.09)]
    n=20
    verts=[(r*math.cos(math.tau*i/n),r*math.sin(math.tau*i/n),z) for r,z in profile for i in range(n)]
    faces=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(len(profile)-1)
        for i in range(n)]
    faces += [tuple(reversed(range(n))),tuple(range((len(profile)-1)*n,len(profile)*n))]
    data=bpy.data.meshes.new('Terracotta profile')
    data.from_pydata(verts, [], faces)
    data.update()
    obj=bpy.data.objects.new('Terracotta',data)
    bpy.context.collection.objects.link(obj)
    for material in ('Clay','Band','Ochre'):
        obj.data.materials.append(materials[material])
    for face in data.polygons:
        band, i=divmod(face.index,n)
        if band in (1,6,10,12):
            face.material_index=1
        elif band==7 and i%4 in (0,1):
            face.material_index=2


def flint_tools():
    slab((0,0,.027),(1.31,.70,.054),'Matrix',.025)
    for i,(x,y,length,angle) in enumerate(((-.34,-.01,.45,.32),(0,.095,.51,-.24),(.37,-.09,.33,.46))):
        base = [(-.5,0),(-.28,-.24),(.12,-.15),(.48,0),(.15,.18),(-.27,.23)]
        verts=[(x+length*(u*math.cos(angle)-v*math.sin(angle)),
                y+length*(u*math.sin(angle)+v*math.cos(angle)),.065) for u,v in base]
        verts += [(x-.06,y+.02,.126+i*.008),(x+.044,y-.024,.108)]
        faces=[(5,4,3,2,1,0),(0,1,6),(1,2,6),(2,7,6),(2,3,7),(3,4,7),(4,6,7),(4,5,6),(5,0,6)]
        mesh=bpy.data.meshes.new('Knapped tool')
        mesh.from_pydata(verts,[],faces)
        obj=bpy.data.objects.new('Knapped tool',mesh)
        bpy.context.collection.objects.link(obj)
        finish_object(obj,'Flint')
        obj.data.materials.append(materials['Ochre'])
        for face in mesh.polygons:
            if face.index in (2,5,8):
                face.material_index=1


def horn_and_teeth():
    slab((0,0,.033),(1.26,.72,.066),'Matrix',.025)
    path=[(-.51,.10,.22),(-.28,.10,.215),(-.05,.07,.215),(.19,.05,.27),(.33,.015,.35),(.43,-.02,.45)]
    radii=[.103,.092,.074,.050,.027,.005]
    for i,(a,b) in enumerate(zip(path,path[1:])):
        shaft(a,b,radii[i],radii[i+1],'Bone')
        if i:
            ellipsoid(a,(radii[i],)*3,'Bone',10,5)
    for x,h in ((-.22,.20),(.015,.17),(.22,.145)):
        shaft((x,-.20,.070),(x+.04,-.203,h),.055,.008,'Ivory')
    for x in (-.43,.13):
        shaft((x,.08,.068),(x,.08,.175),.012,.012,'Flint')


def track_cast():
    slab((0,0,.058),(1.31,.71,.116),'Ochre',.075)
    for x,y,scale in ((-.34,-.05,1.0),(.28,.08,.81)):
        ellipsoid((x,y-.075,.112),(.128*scale,.087*scale,.017),'Band')
        for i in range(4):
            ellipsoid((x+(i-1.5)*.073*scale,y+.075-abs(i-1.5)*.019,.111),
                (.034*scale,.040*scale,.013),'Band',10,5)


def fossil_wing():
    slab((0,0,.061),(3.65,1.31,.122),'Matrix',.069)
    joints=[(-1.43,-.36,.195),(-.91,-.12,.256),(-.61,.24,.226),(.05,.29,.223),(.77,.13,.178),
        (1.46,-.19,.152)]
    radii=[.080,.093,.074,.055,.036,.017]
    for i,(a,b) in enumerate(zip(joints,joints[1:])):
        shaft(a,b,radii[i],radii[i+1],'Bone')
        ellipsoid(a,(radii[i],)*3,'Ivory')
    shaft((-.91,-.117,.216),(-.59,.198,.185),.032,.024,'Shell')
    for dx,dy in ((.34,-.48),(.63,-.35),(.47,-.18)):
        end=(-.61+dx,.24+dy,.15)
        shaft(joints[2],end,.032,.012,'Shell')
        ellipsoid(end,(.028,.027,.021),'Ivory')
    for x in (-1.4,.65):
        slab((x,.51,.128),(.26,.039,.027),'Ochre',.012)


def eggs():
    slab((0,0,.055),(1.30,.74,.11),'Matrix')
    for i,(x,y,r,h) in enumerate(((-.37,.06,.16,.247),(.04,-.05,.173,.277),(.37,.09,.124,.208))):
        obj=ellipsoid((x,y,h+.078),(r,r*.94,h),'Shell',14,8)
        obj.rotation_euler[1]=(-.17,.12,.31)[i]
        for j in range(4):
            theta=(j+1)*1.37
            ellipsoid((x+.67*r*math.cos(theta),y+.70*r*math.sin(theta),.13),
                (.078,.057,.039),'Ochre',8,4)


def feather():
    slab((0,0,.055),(1.41,.78,.11),'Matrix')
    shaft((-.55,-.20,.124),(.49,.24,.14),.029,.007,'Shell')
    for i in range(14):
        s=i/14
        x,y=-.46+s*.94,-.17+s*.40
        width=.20*math.sin(math.pi*s)+.032
        for side in (-1,1):
            shaft((x,y,.126),(x+.135,y+side*width,.131),.014,.004,'Bone',7)


def stratigraphy():
    slab((0,0,.048),(1.28,.74,.096),'Matrix',.025)
    for i,(w,material) in enumerate(((1.10,'Flint'),(1.02,'Ochre'),(.93,'Band'),(.88,'Shell'))):
        obj=slab((-.04+i*.014,.025,.132+i*.085),(w,.56-i*.050,.086),material,.035)
        obj.rotation_euler[2]=-.13+i*.075
    ellipsoid((.24,-.235,.106),(.122,.083,.043),'Ivory',12,6)


def tapered_bone():
    # Wide joint end, raised tendon ridges, then a curved, blunt distal tip.
    profile=[
        (-.190,-.004,.058,.033,.030),(-.183,-.003,.058,.055,.044),
        (-.168,-.003,.057,.064,.051),(-.145,-.001,.053,.060,.047),
        (-.123,.001,.048,.046,.040),(-.088,.004,.040,.040,.034),
        (-.042,.012,.035,.036,.031),(.003,.023,.030,.029,.026),
        (.057,.041,.026,.023,.023),(.107,.055,.021,.017,.018),
        (.151,.059,.018,.012,.013),(.185,.057,.016,.007,.008),
        (.195,.056,.015,.003,.004),
    ]
    sides=18
    verts=[]
    for j,(x,cy,cz,ry,rz) in enumerate(profile):
        for i in range(sides):
            a=math.tau*i/sides
            ridges=1+.076*math.cos(3*a+.24*j)+.037*math.sin(5*a-.18*j)
            # Two articular lobes surround a shallow groove in the broad end.
            shoulder=.011*math.cos(2*a)*max(0,1-j/4)
            verts.append((x+shoulder,cy+ry*ridges*math.cos(a),cz+rz*ridges*math.sin(a)))
    faces=[]
    for j in range(len(profile)-1):
        for i in range(sides):
            a=j*sides+i
            b=j*sides+(i+1)%sides
            faces.append((a,b,b+sides,a+sides))
    first,last=len(verts),len(verts)+1
    verts.extend([(-.174,-.004,.058),(.197,.056,.015)])
    tail=(len(profile)-1)*sides
    for i in range(sides):
        n=(i+1)%sides
        faces.extend([(n,i,first),(tail+i,tail+n,last)])
    bottom=min(z for _,_,z in verts)
    mesh=bpy.data.meshes.new('Tapered fossil phalanx')
    mesh.from_pydata([(x,y,z-bottom) for x,y,z in verts],[],faces)
    mesh.update()
    obj=bpy.data.objects.new('Tapered fossil phalanx',mesh)
    bpy.context.collection.objects.link(obj)
    finish_object(obj,'Ivory')
    for face in mesh.polygons:
        face.use_smooth=True
    # Viewed up close in the player's hand as well as on the exhibit.
    bpy.context.view_layer.objects.active=obj
    smooth=obj.modifiers.new('Rounded joint','SUBSURF')
    smooth.levels=1
    bpy.ops.object.modifier_apply(modifier=smooth.name)
    obj.location.z=-min(v.co.z for v in obj.data.vertices)
    obj.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(island_margin=.01)
    bpy.ops.object.mode_set(mode='OBJECT')


def rounded_block():
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0,0,0))
    obj=bpy.context.object
    bevel=obj.modifiers.new('Rounded stone edge','BEVEL')
    bevel.width,bevel.segments=.105,3
    bpy.ops.object.modifier_apply(modifier=bevel.name)
    finish_object(obj,'Matrix')


def arched_panel():
    n=12
    perimeter=[(-.5,-.5),(.5,-.5)]+[
        (.5*math.cos(math.pi*i/n),.02+.48*math.sin(math.pi*i/n)) for i in range(n+1)]
    count=len(perimeter)
    verts=[(x,y,z) for y in (-.5,.5) for x,z in perimeter]
    faces=[tuple(range(count)),tuple(reversed(range(count,2*count)))]
    faces.extend((i,i+count,(i+1)%count+count,(i+1)%count) for i in range(count))
    mesh=bpy.data.meshes.new('Arched stone panel')
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    obj=bpy.data.objects.new('Arched stone panel',mesh)
    bpy.context.collection.objects.link(obj)
    finish_object(obj,'Matrix')


def export(name, build):
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    build()
    bpy.ops.object.select_all(action='SELECT')
    bpy.context.view_layer.objects.active = bpy.context.selected_objects[0]
    bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.data.calc_loop_triangles()
    triangles=len(obj.data.loop_triangles)
    assert 0 < triangles <= 2800, (name,triangles)
    bpy.ops.export_scene.fbx(filepath=str(destination/(name+'.fbx')), use_selection=True,
        axis_forward='-Y', axis_up='Z', use_mesh_modifiers=True, bake_anim=False,
        mesh_smooth_type='FACE' if name=='SM_DemoSmallBone' else 'OFF')
    return {'asset':name,'triangles':triangles,'dimensions_m':[round(v,4) for v in obj.dimensions]}


records=[export(name, build) for name,build in (
    ('SM_DemoPottery',pottery),('SM_DemoFlintTools',flint_tools),('SM_DemoHorn',horn_and_teeth),
    ('SM_DemoTracks',track_cast),('SM_DemoWing',fossil_wing),('SM_DemoEggs',eggs),
    ('SM_DemoFeather',feather),('SM_DemoStrata',stratigraphy),('SM_DemoSmallBone',tapered_bone),
    ('SM_DemoSoftBlock',rounded_block),('SM_DemoArchPanel',arched_panel))]
existing={model['asset'] for model in records}
recipes=collection(materials) | modules(materials)
requested={e['mesh'] for e in layout()['exhibits']}
requested.update('SM_Demo'+name for name in modules(materials))
for name in sorted(requested-existing):
    records.append(export(name,recipes[name.removeprefix('SM_Demo')]))

(destination/'Specimen_Meshes.json').write_text(json.dumps(records,indent=2),encoding='utf-8')
