"""Stage 1 prototype locations in centimetres. Artist plan X is mirrored into Unreal."""
import math
from stage1_layout import make_layout

PTEROSAUR = [-2155, -940, 375, 1230]
LION = [-2155, -940, -1230, -375]
EARLY_HUMANS = [1190, 2100, -1410, 1410]
SPAWN = (365, -1465, 105)
WARDROBE = (590, -1190, 18)

# Shared temporary hull and speed-turn radius, used for both map collision checks.
TYRANNO_SIZE = (856, 300, 350)
TURN_RADIUS = 600
TURN_ROUTES = {
    'ClearTurn': {'start': (230, -1130), 'heading': 90, 'turn': 90},
    'ImpactCorner': {'start': (-2530, 795), 'heading': 90, 'turn': -90},
}


def world(x, y, z):
    return [-x, y, z]


def turn_pose(route, u, z):
    heading = math.radians(route['heading'])
    angle = heading + math.radians(route['turn']) * u
    radius = math.copysign(TURN_RADIUS, route['turn'])
    x, y = route['start']
    return world(x + radius * (math.sin(angle) - math.sin(heading)),
                 y + radius * (math.cos(heading) - math.cos(angle)), z), 180 - math.degrees(angle)


def prototype_layout():
    layout = make_layout(prototype=True)
    markings, bones = [], []

    def shape(label, mesh, mat, p, size, yaw=0, solid=False, pitch=0, roll=0):
        key = mesh, mat, solid
        layout['groups'][key].append({'p':world(*p), 's':[s / 100 for s in size],
                                     'r':[pitch, 180-yaw, roll], 'label':label})

    def box(label, mat, p, size, yaw=0, solid=True):
        shape(label, 'Cube', mat, p, size, yaw, solid)

    def mark(name, p, *tags):
        markings.append({'name':name, 'p':world(*p), 'tags':list(tags)})

    def light(p, color, power, radius):
        layout['lights'].append({'p':world(*p), 'color':color, 'power':power, 'radius':radius})

    def sign(p, text, yaw=-90, size=16):
        layout['signs'].append({'p':world(*p), 'text':text, 'yaw':180-yaw, 'size':size})

    def plinth(name, x, y, z=0, w=132, d=80, h=76):
        box(name+'_Foot', 'stone_dark', (x, y, z+7), (w+12, d+12, 14))
        box(name+'_Face', 'wood_dark', (x, y, z+h/2+7), (w, d, h-14))
        box(name+'_Cap', 'wood_alt', (x, y, z+h+3), (w+8, d+8, 8))
        box(name+'_Brass', 'brass', (x, y-d/2-2, z+h-13), (w-7, 3, 3), solid=False)

    def small_bone(name, group, p, angle):
        x,y,z = p
        ux,uy = math.cos(math.radians(angle)),math.sin(math.radians(angle))
        # Rounded head and uneven condyles make it readable as a fossil from a distance.
        shape(name+'_Shaft','Sphere','fossil',p,(36,9,9),angle)
        for i, signum in enumerate((-1, 1)):
            cx,cy = x + signum * 14 * ux, y + signum * 14 * uy
            shape(name+f'_Knob{i}A','Sphere','fossil',(cx-4*uy,cy+4*ux,z+.7),(15,11,11),angle)
            shape(name+f'_Knob{i}B','Sphere','fossil',(cx+4*uy,cy-4*ux,z-.4),(14,10,10),angle)
        mark(name,p,'Prototype.SmallBone.Hide',f'Prototype.Room.{group}')
        bones.append({'name':name,'p':world(*p),'zone':group})

    # The three mission rooms remain distinct from the shared pursuit hall.
    mark('Room_Pterosaur',(-1470,803,100),'Prototype.Room.Pterosaur')
    shape('Pterosaur_LandingInlay','Cylinder','brass',(-1550,790,4.4),(405,360,1.6))
    shape('Pterosaur_LandingStone','Cylinder','stone_dark',(-1550,790,5.8),(385,340,1.2))
    mark('Pterosaur_Landing',(-1550,790,8),'Prototype.Pterosaur.Landing')
    mark('Pterosaur_LargeBoneReward',(-1550,790,110),'Prototype.Pterosaur.LargeBone')
    plinth('TurtleShieldStand',-1932,1065,w=143,d=83,h=72)
    shape('TurtleShield','Sphere','bronze',(-1932,1065,96),(66,53,20),yaw=20,pitch=23)
    shape('ShieldRim','Sphere','brass',(-1932,1065,93),(69,55,6),yaw=20)
    sign((-1932,1019,63),'TURTLE SHIELD',size=11)
    mark('Tool_TurtleShield',(-1932,1065,100),'Prototype.Tool.TurtleShield','Prototype.Room.Pterosaur')
    plinth('FossilSpecimenCase',-1210,1089,w=188,d=73,h=78)
    sign((-1210,1047,66),'FLIGHT COLLECTION',size=10)
    small_bone('Hide_01_DisplayRear','Pterosaur',(-1205,1151,11),-20)
    light((-1650,805,280),(173,208,234),260,500)
    light((-1280,1155,127),(220,204,162),105,275)

    mark('Room_Lion',(-1460,-798,100),'Prototype.Room.Lion')
    shape('LionDen_Base','Cylinder','stone_dark',(-1832,-1047,22),(322,240,36),solid=True)
    for i,(x,y,z,s) in enumerate([(-1920,-1089,51,112),(-2006,-1031,53,119),(-1760,-1101,46,87)]):
        shape(f'Den_Rock{i}','Sphere','stone',(x,y,z),(s,82,85),yaw=i*19,solid=True)
    mark('Lion_Den',(-1810,-1018,80),'Prototype.Lion.Den')
    plinth('EmptyPrimateDisplay',-1885,-564,w=152,d=94,h=63)
    box('Primate_Plaque','brass',(-1885,-613,49),(111,3,22),solid=False)
    box('Primate_Plaque_Inset','door',(-1885,-615,49),(106,1,17),solid=False)
    sign((-1885,-616,49),'PRIMATE EXHIBIT',size=9)
    mark('Monkey_EmptyDisplay',(-1885,-564,76),'Prototype.Monkey.EmptyDisplay','Prototype.Room.Lion')
    for x in (-1259,-1401):
        for y in (-510,-569):
            box(f'LionCabinet_leg_{x}_{y}','bronze',(x,y,48),(12,12,90))
    box('LionCabinet_Box','wood_dark',(-1330,-539,82),(168,84,65))
    box('LionCabinet_Top','wood_alt',(-1330,-539,118),(175,90,8))
    for x in (-1372,-1288):
        box(f'LionDrawer_{x}','wood_alt',(x,-492,83),(77,8,37),solid=False)
        box(f'LionHandle_{x}','brass',(x,-485,83),(31,5,7),solid=False)
    sign((-1330,-488,107),'SAVANNAH COLLECTION',size=8)
    small_bone('Hide_02_CabinetBottom','Lion',(-1330,-548,10),31)
    light((-1750,-940,265),(255,187,108),355,545)

    mark('Room_EarlyHumans',(1635,0,100),'Prototype.Room.EarlyHumans')
    mark('EarlyHumans_Cave',(1800,1070,85),'Prototype.EarlyHumans.Cave')
    for i,(x,y,z,w,d,h) in enumerate(((1640,1201,79,138,158,150),(1916,1170,95,130,171,184),
                                     (1808,1294,132,302,133,157),(1945,1014,54,120,147,102))):
        shape(f'Cave_Rock{i}','Sphere','stone_dark',(x,y,z),(w,d,h),yaw=i*12,solid=True)
    plinth('RopeSpearStand',1750,-500,w=172,d=86,h=64)
    shape('RopeSpear_Shaft','Cylinder','wood',(1750,-493,96),(7,7,153),yaw=0,pitch=75)
    shape('RopeSpear_Tip','Sphere','bronze',(1819,-493,116),(31,10,8),pitch=-15)
    for j in range(5):
        shape(f'RopeSpear_Winding{j}','Sphere','linen',(1741+j*3,-493,97+j*.6),(7,13,11))
    sign((1750,-546,51),'ROPE SPEAR',size=12)
    mark('Tool_RopeSpear',(1750,-493,97),'Prototype.Tool.RopeSpear','Prototype.Room.EarlyHumans')
    for i in range(7):
        a=math.tau*i/7
        shape(f'FireRing_{i}','Sphere','stone',(1740+46*math.cos(a),864+46*math.sin(a),13),(30,24,21),yaw=i*11,solid=True)
    mark('Tool_FireSite',(1740,864,18),'Prototype.Tool.FireSite','Prototype.Room.EarlyHumans')
    cx,cy = 1715,367
    box('Crate_Base','wood_dark',(cx,cy,15),(181,109,28))
    box('Crate_Back','wood',(cx,cy+49,55),(178,13,55))
    for x in (cx-83,cx+83):
        box(f'Crate_Side_{x}','wood',(x,cy,47),(13,110,48))
    box('Crate_FrontLip','wood_alt',(cx,cy-51,31),(178,8,13))
    box('Crate_PartialLid','wood_dark',(cx+42,cy+12,81),(83,82,12))
    small_bone('Hide_03_OpenPackingCrate','EarlyHumans',(cx-30,cy+5,38),63)
    light((1750,1040,248),(255,177,91),315,495)
    light((1622,291,214),(223,193,162),110,300)

    # A fourth route branches upstairs and returns to the lobby.
    x,y = -1330,1607
    for xoff in (-77,77):
        box(f'UpperBench_Leg{xoff}','bronze',(x+xoff,y,476),(19,48,46))
    box('UpperBench_Seat','wood_alt',(x,y,503),(198,54,12))
    box('UpperBench_Back','wood_dark',(x,y+24,530),(198,10,47))
    small_bone('Hide_04_UpperBench','UpperGallery',(x+15,y+8,458),9)
    light((x,y+40,666),(165,195,224),170,380)

    for i,dx in enumerate((-26,0,30)):
        shape(f'Lobby_Wood{i}','Cylinder','wood_dark',(976+dx,-1320,15),(13,13,95),yaw=i*12,pitch=83)
    mark('Tool_LobbyWood',(976,-1320,18),'Prototype.Tool.Wood','Prototype.Room.Lobby')
    mark('Tyranno_Exhibit',(-380,330,53),'Prototype.Tyranno.Exhibit')
    mark('Tyranno_PursuitStart',(290,135,5),'Prototype.Tyranno.PursuitStart')

    # A full-height stone return creates a hard turn at the end of the outer aisle.
    # Its public-facing frame also provides a concrete wall component for impact binding.
    box('ImpactReturn_Wall','stone',(-2600,1550,190),(685,56,380))
    box('ImpactReturn_Skirting','stone_dark',(-2600,1517,37),(688,16,72),solid=False)
    box('ImpactReturn_Cap','brass',(-2600,1518,361),(682,14,11),solid=False)
    for x in (-2910,-2300):
        box(f'ImpactReturn_Pilaster_{x}','stone_light',(x,1507,197),(41,39,352))
    sign((-2595,1520,315),'CONSERVATION',size=16)
    mark('Tyranno_ImpactCorner',(-2530,1519,158),'Prototype.Tyranno.ImpactCorner')
    mark('Tyranno_ClearTurn',(55,-708,12),'Prototype.Tyranno.ClearTurn')
    light((-2550,1320,390),(255,168,110),260,475)

    # These are display labels and markers. The later stages are still separate maps.
    mark('Door_Astronomy',(3000,0,500),'Prototype.Stage.2')
    mark('Door_Art',(-2500,0,500),'Prototype.Stage.3')
    layout['prototype'] = {
        'player_start':world(*SPAWN), 'wardrobe':world(*WARDROBE),
        'turn_radius_cm':TURN_RADIUS, 'tyranno_hull_cm':TYRANNO_SIZE, 'turn_routes':TURN_ROUTES,
        'rooms':{'Pterosaur':PTEROSAUR,'Lion':LION,'EarlyHumans':EARLY_HUMANS},
        'stages':['Lobby','Astronomy','Art','Greece/Rome','Ancient Egypt'],
        'bone_locations':bones, 'markers':markings,
    }
    return layout
