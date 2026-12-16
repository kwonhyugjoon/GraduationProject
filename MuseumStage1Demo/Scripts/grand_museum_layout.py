"""Stage 1 layout in centimetres. North is +Y; the public entrance is south."""
import math

MAP = '/Game/Redesign/Maps/L_GrandMuseum'
BOUNDS = (-4800, 3800, -3000, 3000)
WEST_WALL = BOUNDS[0] + 10
WEST_DECK = BOUNDS[0] + 40
UPPER = 500
DECK_UNDERSIDE = UPPER-20
PARTITION_TOP = DECK_UNDERSIDE+.65
PLAYER = (-280, -2690, 94)
EXHIBIT = (380, 330, 53)
SCRAPE = (-4605, 980, 0)
SCRAPE_ENTRY = (-4310, 430)
PLANNED_SCRAPE_SECONDS = 45
DEMO_BONE = (-4007,2089,522.3)
DEMO_RETURN = (EXHIBIT[0],EXHIBIT[1]-157,EXHIBIT[2]+4)
# name, XY start, facing, tread count, tread depth, width, start/end heights
STAIRS = [
    ('Entry_Lower', (1495,-2690), (1,0), 21, 39, 252, 0, 350),
    ('Entry_Upper', (2440,-2564), (0,1), 9, 39, 252, 350, UPPER),
    ('Archive_Stair', (3200,2635), (-1,0), 30, 38, 310, 0, UPPER),
]
ENTRY_MID = (2314,2566,-2816,-2564)


def stair_end(stair):
    _,(x,y),(dx,dy),steps,run,_,_,_ = stair
    return x+dx*steps*run,y+dy*steps*run


def stair_rect(stair,pad=0):
    _,(x,y),(dx,dy),_,_,w,_,_ = stair
    xx,yy=stair_end(stair)
    wide=(w/2+pad)*abs(dy)
    deep=(w/2+pad)*abs(dx)
    return min(x,xx)-wide,max(x,xx)+wide,min(y,yy)-deep,max(y,yy)+deep


# Public ring centerline, independent of any gallery entrance.
PUBLIC_RING = [
    (400,-446), (230,-960), (-155,-1510), (-490,-1940), (-1000,-2175), (-1420,-2205),
    (-3060,-2205), (-3720,-2160), (-4100,-1930), (-4290,-1450), (-4310,-800),
    SCRAPE_ENTRY, (-4310,1350), (-4300,1750), (-4170,2140), (-3860,2390), (-3370,2420),
    (-2980,2390), (-2450,2380), (-1900,2270), (-1080,2070), (-610,2040), (-220,2050),
    (40,1820), (75,1440), (35,1050), (-250,690), (-340,170), (-315,-300), (400,-446),
]
WEST_LINK = [(-4220,-212),(-3450,-212),(-2840,-212),(-2170,-212),(-1440,-212),(-625,-212)]
SHORTCUT = [(-340,170),(-460,-62),(-720,-207),(-1450,-212),(-2810,-212),
            (-3490,-212),(-3890,-118),(-4200,128),SCRAPE_ENTRY]
_branch = PUBLIC_RING.index(SHORTCUT[0])
_return = PUBLIC_RING.index(SCRAPE_ENTRY)
PATROL_ROUTE = (PUBLIC_RING[:_branch+1] + SHORTCUT[1:-1] +
                PUBLIC_RING[_return:_branch+1] + PUBLIC_RING[_branch+1:-1])
REFUGES = [
    ('고대인 전시실',[(-3100,235),(-1450,235),(-1450,1270),(-1710,1570),(-2840,1570),(-3100,1310)]),
    ('사자 전시실',[(-3100,-1980),(-1760,-1980),(-1450,-1640),(-1450,-675),(-3100,-675)]),
    ('익룡 전시실',[(1450,-1625),(1805,-1970),(3098,-1970),(3098,1580),(1450,1580)]),
]
ROOMS = [
    ('고대인 전시실', (-3080,-1470,235,1570), '#685647'),
    ('사자 전시실', (-3080,-1470,-1980,-675), '#6c4a35'),
    ('익룡 전시실', (1470,3080,-1970,1580), '#395668'),
    ('중앙 화석 홀', (-1450,1450,-1680,1690), '#414f57'),
    ('화석 기록실', (-3080,1450,1710,2950), '#3d5a55'),
    ('입구·안내 데스크', (-3120,1470,-2970,-1990), '#60533d'),
]

# The room wall centerlines also form the edge of the upper deck openings.
DECK_OUTLINE = (WEST_DECK,3760,-2960,2960)
ATRIUM_OPENING = [(-1020,-1335),(1020,-1335),(1125,-1230),(1125,1285),
                  (1020,1390),(-1020,1390),(-1125,1285),(-1125,-1230)]
BONE_SPOTS = [
    ('Pterosaur_Case',(2830,1157,29),'Pterosaur'),
    ('Lion_Platform',(-2665,-1418,26.3),'Lion'),
    ('EarlyHumans_Storage',(-2670,540,40),'EarlyHumans'),
    ('Archive_UpperBench',(-4589,2460,514),'UpperGallery'),
]
UPPER_BONE_ALTERNATIVES = [
    ('Archive_Open_Crate',DEMO_BONE),
    ('Savannah_Bench',(-4617,-1465,511)),
    ('Flight_Lower_Shelf',(3550,-1097,524)),
]
# Each station opens towards the walkable side of its bay.
UPPER_SPECIMEN_TABLES = [
    ('Archive_Field_Trays',-4400,2480,0,'CRINOID FOSSIL','strata'),
    ('Origins_Catalogue',-1830,2710,0,'EARLY HAND TOOLS','tools'),
    ('Savannah_Horn_Shelf',-4390,-310,90,'HORN CASTS','horn'),
    ('Savannah_Track_Table',-2790,-2680,180,'TRACK IMPRESSIONS','tracks'),
    ('Flight_Feather_Shelf',3625,-480,-90,'FEATHER IMPRESSIONS','feathers'),
    ('Flight_Joint_Tray',3605,400,-90,'WING ANATOMY','wing'),
]
SPECIMEN_POCKETS = {
    'strata': (45,24), 'tools': (-41,24), 'horn': (24,20),
    'tracks': (-27,19), 'feathers': (37,26), 'wing': (-38,24),
}


def specimen_space(x,y,yaw,u,v,z):
    a=math.radians(yaw)
    return (x+u*math.cos(a)-v*math.sin(a), y+u*math.sin(a)+v*math.cos(a), UPPER+z)


def upper_hide_candidates():
    return UPPER_BONE_ALTERNATIVES+[
        (name,specimen_space(x,y,yaw,*SPECIMEN_POCKETS[kind],42))
        for name,x,y,yaw,_,kind in UPPER_SPECIMEN_TABLES
    ]


def stair_cutouts():
    holes = [stair_rect(s,12) for s in STAIRS]+[ENTRY_MID]
    xs = sorted({x for r in holes for x in r[:2]})
    ys = sorted({y for r in holes for y in r[2:]})
    cells = {(i,j) for i,(a,b) in enumerate(zip(xs,xs[1:])) for j,(c,d) in enumerate(zip(ys,ys[1:]))
             if any(x0 < (a+b)/2 < x1 and y0 < (c+d)/2 < y1 for x0,x1,y0,y1 in holes)}
    edges = []
    for i,j in sorted(cells):
        a,b,c,d=xs[i],xs[i+1],ys[j],ys[j+1]
        for di,dj,start,end in ((-1,0,(a,c),(a,d)),(1,0,(b,d),(b,c)),
                                (0,-1,(b,c),(a,c)),(0,1,(a,d),(b,d))):
            if (i+di,j+dj) not in cells:
                edges.append((start,end))
    return holes,edges


def upper_deck():
    def rectangle(r):
        a,b,c,d=r
        return [(a,c),(b,c),(b,d),(a,d)]

    stairs,stair_edges=stair_cutouts()
    rooms=[poly for _,poly in REFUGES]+[ATRIUM_OPENING]
    holes=rooms+[rectangle(r) for r in stairs]
    outer=rectangle(DECK_OUTLINE)
    ys=sorted({y for poly in [outer,*holes] for _,y in poly})
    spans=[]
    for lo,hi in zip(ys,ys[1:]):
        middle=(lo+hi)/2
        intervals=[]
        for poly in holes:
            xs=[]
            for (x,y),(u,v) in zip(poly,poly[1:]+poly[:1]):
                if min(y,v)<middle<max(y,v):
                    xs.append((x+(u-x)*(lo-y)/(v-y),x+(u-x)*(hi-y)/(v-y)))
            if xs:
                left,right=sorted(xs,key=sum)
                intervals.append((left,right))
        cuts=[]
        for left,right in sorted(intervals,key=lambda pair:sum(pair[0])):
            if cuts and sum(left)<=sum(cuts[-1][1]):
                cuts[-1]=(cuts[-1][0],max(right,cuts[-1][1],key=sum))
            else:
                cuts.append((left,right))
        previous=(DECK_OUTLINE[0],)*2
        for left,right in cuts+[((DECK_OUTLINE[1],)*2, None)]:
            if sum(left)-sum(previous)>1e-5:
                spans.append([(previous[0],lo),(left[0],lo),(left[1],hi),(previous[1],hi)])
            previous=right
    hole_edges=[(a,b) for poly in rooms for a,b in zip(poly,poly[1:]+poly[:1])]
    hole_edges.extend((b,a) for a,b in stair_edges)
    return dict(spans=spans,hole_edges=hole_edges,outer=outer)


def layout():
    parts, lights, signs, marks, arch_frames = [], [], [], [], []
    exhibits, amenities, fixtures = [], [], []
    relief_faces = []
    def shape(name, mesh, mat, p, size, solid=False, yaw=0, pitch=0):
        parts.append(dict(name=name,mesh=mesh,mat=mat,p=p,size=size,r=(pitch,yaw,0),solid=solid))
    def box(name,mat,p,size,solid=True,yaw=0,pitch=0):
        shape(name,'Cube',mat,p,size,solid,yaw,pitch)
    def rounded(name,mat,p,size,solid=False,yaw=0,pitch=0):
        shape(name,'SoftBlock',mat,p,size,solid,yaw,pitch)
    def cylinder(name,mat,x,y,z,w,d,h,solid=True):
        shape(name,'Cylinder',mat,(x,y,z),(w,d,h),solid)
    def floor(name,mat,rect,z):
        a,b,c,d=rect
        box(name,mat,((a+b)/2,(c+d)/2,z-10),(b-a,d-c,20))
    def fixture(name,body,power,radius,source):
        fixtures.append(dict(name=name,p=body,lit=power>0))
        if power:
            lights.append(dict(name=name+'_Light',p=source,power=power,radius=radius))
    def beam(name,mat,a,b,width,height=None,solid=False,soft=False):
        dx,dy,dz=(b[i]-a[i] for i in range(3))
        (rounded if soft else box)(name,mat,tuple((a[i]+b[i])/2 for i in range(3)),
            (math.sqrt(dx*dx+dy*dy+dz*dz),width,height or width),solid,
            math.degrees(math.atan2(dy,dx)),math.degrees(math.atan2(dz,math.hypot(dx,dy))))
    def rod(name,mat,a,b,diameter):
        dx,dy,dz=(b[i]-a[i] for i in range(3))
        shape(name,'Cylinder',mat,tuple((u+v)/2 for u,v in zip(a,b)),
              (diameter,diameter,math.dist(a,b)),False,
              math.degrees(math.atan2(dy,dx))+180,math.degrees(math.atan2(math.hypot(dx,dy),dz)))
    def sign(name,label,p,yaw,w=230,h=42):
        x,y,z=p
        box(name+'_Plaque','bronze',p,(3.8,w,h),False,yaw)
        a=math.radians(yaw)
        signs.append(dict(name=name,label=label,p=(x+math.cos(a)*2.35,y+math.sin(a)*2.35,z),yaw=yaw,w=w,h=h))
    def intervals(lo,hi,openings):
        start=lo
        for mid,width in sorted(openings):
            a,b=mid-width/2,mid+width/2
            assert start <= a < b <= hi
            if a>start:
                yield start,a
            start=b
        if hi>start:
            yield start,hi
    def wall_relief(name,a,b,base,height,thick,faces=(-1,1),depth=22):
        length=math.dist(a,b)
        if length<54:
            return
        ux,uy=((b[i]-a[i])/length for i in range(2))
        yaw=math.degrees(math.atan2(uy,ux))
        margin=min(39,length*.15)
        span=length-2*margin
        for facing in faces:
            # Reserve a single uninterrupted bay behind a wall-mounted specimen.
            showcase=facing==-1 and name in ('West_Outer_South_0','West_Outer_North_0')
            flight=facing==1 and name=='Staff_East_Screen_0'
            bays=1 if showcase else max(1,math.ceil(span/380))
            step=span/bays
            prefix=f'Relief_{name}_{facing:+d}'
            relief_faces.append(prefix)

            def course(suffix,mat,along,width,z,h,front):
                # Sink each course into the wall; the exposed faces sit at distinct depths.
                inset=facing*(thick/2+(front-2)/2)
                (rounded if suffix in ('_Plinth','_Sill','_Cornice','_Pilaster','_Capital') else box)(
                    prefix+suffix,mat,(a[0]+ux*along-uy*inset,a[1]+uy*along+ux*inset,base+z),
                    (width,front+2,h),False,yaw)

            course('_Plinth','stone_dark',length/2,span,49,20,depth*.56)
            course('_Apron','stone',length/2,span,100,76,depth*.23)
            course('_Sill','stone_light',length/2,span,144,12,depth*.86)
            course('_Cornice','stone_light',length/2,span,height-36,15,depth*.72)
            for j in range(bays):
                along=margin+(j+.5)*step
                course('_Field','stone',along,step*.86,(height+115)/2,height-186,depth*.26)
                if showcase:
                    continue
                if step>132 and (depth>9 or flight):
                    room_yaw=yaw+(180 if facing<0 else 0)
                    if flight:
                        back=facing*(thick/2+depth*.34)
                        shape(prefix+'_Blue_Inset','ReliefInlay','window_matte',
                              (a[0]+ux*along-uy*back,a[1]+uy*along+ux*back,base+(height+118)/2),
                              (step*.76,2,height-222),False,room_yaw)
                    frame_depth=20 if flight else depth
                    inset=facing*(thick/2+frame_depth*.41)
                    shape(prefix+'_Carved_Frame','ReliefFrame','stone_light',
                          (a[0]+ux*along-uy*inset,a[1]+uy*along+ux*inset,base+(height+118)/2),
                          (step*.76,frame_depth*.67,height-222),False,room_yaw)
                    shape(prefix+'_Crest','ShellCrest','stone_light',
                          (a[0]+ux*along-uy*inset,a[1]+uy*along+ux*inset,base+height-68),
                          (min(68,step*.23),depth*.66,29),False,room_yaw)
                else:
                    course('_Inset','marble_b',along,step*.69,(height+121)/2,height-247,depth*.42)
            for j in range(bays+1):
                along=margin+j*step
                width=min(50,step*.26,1.5*margin)
                course('_Pilaster','stone_light',along,width,height*.55,height-154,depth*.63)
                if width>16 and depth>9:
                    inset=facing*(thick/2+depth*.58)
                    shape(prefix+'_Fluted_Pier','FlutedPier','stone_light',
                          (a[0]+ux*along-uy*inset,a[1]+uy*along+ux*inset,base+height*.55),
                          (width*1.09,depth*.62,height-150),False,yaw)
                course('_Capital','stone',along,width*1.2,height-55,18,depth*1.17)

    def wall(name,axis,fixed,lo,hi,openings=(),h=432,base=0,mat='stone',thick=38,trim=True):
        # Perpendicular runs overlap within the joint; their exposed top faces use different elevations.
        if axis=='Y':
            h-=.95
        for i,(a,b) in enumerate(intervals(lo,hi,openings)):
            coords=lambda z: (fixed,(a+b)/2,z) if axis=='X' else ((a+b)/2,fixed,z)
            dims=lambda depth,height: (depth,b-a,height) if axis=='X' else (b-a,depth,height)
            box(f'{name}_{i}',mat,coords(base+h/2),dims(thick,h))
            if trim and h>=320:
                plinth=38 if axis=='X' else 39.2
                box(f'{name}_Plinth_{i}','stone_dark',coords(base+plinth/2),dims(thick+4,plinth),False)
                box(f'{name}_Cornice_{i}','stone_light',coords(base+h-7.31),dims(thick+7,16),False)
            if not name.startswith('Exterior'):
                ends=((fixed,a),(fixed,b)) if axis=='X' else ((a,fixed),(b,fixed))
                wall_relief(f'{name}_{i}',*ends,base,h,thick,depth=9 if name.startswith('Staff') else 20)
    def angled_wall(name,a,b):
        beam(name,'stone',(*a,PARTITION_TOP/2),(*b,PARTITION_TOP/2),40,PARTITION_TOP,True)
        beam(name+'_Plinth','stone_dark',(*a,20.35),(*b,20.35),45,40.7)
        cap=PARTITION_TOP-7.7
        beam(name+'_Cornice','stone_light',(*a,cap),(*b,cap),48,15)
        wall_relief(name,a,b,0,PARTITION_TOP,40,depth=9 if name.startswith('Staff') else 20)
    def portal(name,label,axis,fixed,mid,width):
        x,y=(fixed,mid) if axis=='X' else (mid,fixed)
        head=248
        top=DECK_UNDERSIDE+.25
        box(name+'_Transom','stone',(x,y,(head+top)/2), (38,width,top-head) if axis=='X' else (width,38,top-head))
        box(name+'_Lintel','stone_light',(x,y,head+15), (66,width,28) if axis=='X' else (width,66,28))
        for side in (-1,1):
            shift=side*(width/2+11)
            px,py=(x,y+shift) if axis=='X' else (x+shift,y)
            box(name+'_Jamb','stone_light',(px,py,122),(60,22,244) if axis=='X' else (22,60,244))
            box(name+'_Capital','bronze',(px,py,231),(64,36,13) if axis=='X' else (36,64,13),False)
        facings=(0,180) if axis=='X' else (90,270)
        for f,yaw in enumerate(facings):
            a=math.radians(yaw)
            sign(f'{name}_Wayfinding_{f}',label,(x+33.7*math.cos(a),y+33.7*math.sin(a),head+15),yaw,width*.84,25)
    def locked(name,label,axis,fixed,mid,z=0,facing=None):
        x,y=(fixed,mid) if axis=='X' else (mid,fixed)
        size=(31,225,260) if axis=='X' else (225,31,260)
        box(name,'door',(x,y,z+130),size)
        yaw=(0 if axis=='X' else 270) if facing is None else facing
        a=math.radians(yaw)
        sign(name+'_Notice',label,(x+17*math.cos(a),y+17*math.sin(a),z+217),yaw,172)
        front=local_point(x,y,z,yaw-90)
        for u in (-52,52):
            rounded(name+'_Door_Panel','wood_dark',front(u,17,118),(91,6,157),False,yaw-90)
            rounded(name+'_Inset','door',front(u,20,118),(79,5,142),False,yaw-90)
        rounded(name+'_Kick_Plate','bronze',front(0,17,19),(209,5,22),False,yaw-90)
        for h in (96,124):
            rounded(name+'_Escutcheon','brass',front(78,25,h),(11,12,8),False,yaw-90)
        rod(name+'_Handle','brass',front(78,31,96),front(78,31,124),5)
    def column(name,x,y,base,h,d=92,mat='stone_light'):
        box(name+'_Foot','stone_dark',(x,y,base+13),(d*1.28,d*1.28,26))
        cylinder(name+'_Shaft',mat,x,y,base+h/2,d,d,h-52)
        box(name+'_Capital','stone',(x,y,base+h-14),(d*1.28,d*1.28,28),False)
    def bollard(name,x,y,z=0):
        cylinder(name+'_Base','stone_dark',x,y,z+6,25,25,12,False)
        cylinder(name+'_Stem','brass',x,y,z+51,8,8,91,False)
        cylinder(name+'_Cap','brass',x,y,z+98,15,15,10,False)
    def rail(name,a,b,posts):
        diagonal=abs(a[2]-b[2])>1e-3
        for profile,mat,z,w,h in (('Oak_Cap','wood_dark',101,11,12),('Bronze_Sill','bronze',7,8,11)):
            frac=0 if diagonal else w*.5/math.dist(a,b)
            u=tuple(a[i]+(b[i]-a[i])*frac for i in range(3))
            v=tuple(b[i]+(a[i]-b[i])*frac for i in range(3))
            beam(name+'_'+profile,mat,(*u[:2],u[2]+z),(*v[:2],v[2]+z),w,h,True)
            for end in (a,b):
                key=(profile,end)
                if not diagonal and key not in posts:
                    posts.add(key)
                    box(name+'_'+profile+'_Joint',mat,(*end[:2],end[2]+z),(w,w,h))
        length=math.dist(a[:2],b[:2])
        count=math.ceil(length/68)
        for i in range(count+1):
            t=i/max(1,count)
            p=tuple(a[k]+(b[k]-a[k])*t for k in range(3))
            key=tuple(round(v,2) for v in p)
            if key in posts:
                continue
            posts.add(key)
            box(name+'_Baluster','brass',(p[0],p[1],p[2]+50.5),(7,7,101),True)
    def stair_back(name,x,y,dx,dy,width,height):
        # Local X runs across the wall and local Y faces the visitor.
        yaw=math.degrees(math.atan2(-dx,dy))
        def section(suffix,mesh,mat,u,depth,z,w,d,h):
            shape(name+suffix,mesh,mat,(x+dy*u+dx*depth,y-dx*u+dy*depth,z),(w,d,h),False,yaw)
        section('_Foot','SoftBlock','stone_dark',0,7,23,width-10,18,38)
        section('_Spring','SoftBlock','stone_light',0,6,height-36,width-20,16,30)
        panel_height=height-113
        for u in (-width*.245,width*.245):
            section('_Arched_Back','ArchPanel','stone_dark',u,4,59+panel_height/2,width*.42,10,panel_height)
            section('_Arched_Inset','ArchPanel','stone',u,9,59+panel_height/2,width*.35,8,panel_height-19)
        rod(name+'_Centre_Rosette','bronze',(x+8*dx,y+8*dy,height*.59),
            (x+14*dx,y+14*dy,height*.59),22)

    def stair_cheeks(name,x,y,dx,dy,count,tread,width,base,rise):
        yaw=math.degrees(math.atan2(dy,dx))
        for side in (-1,1):
            nx,ny=-side*dy,side*dx
            def at(distance,depth,z):
                return (x+dx*distance+nx*(width/2+depth),
                        y+dy*distance+ny*(width/2+depth),z)
            start=2*tread if base==0 else 12
            end=count*tread-9
            beam(name+'_Round_Foot','stone_dark',at(start,5,24),at(end,5,24),14,25,soft=True)
            beam(name+'_Sloping_Stringer','stone_light',at(start,6,base+rise*start/tread-15),
                at(end,6,base+rise*end/tread-15),16,19,soft=True)
            for index in range(0,count,4):
                span=min(count-index,4)*tread
                top=base+rise*(index+1)-25
                if top<93 or span<65:
                    continue
                mid=index*tread+span/2
                z=(52+top)/2
                shape(name+'_Cheek_Arch','ArchPanel','stone_dark',at(mid,3,z),
                      (span-16,11,top-52),False,yaw)
                shape(name+'_Cheek_Inset','ArchPanel','stone',at(mid,8,z),
                      (span-29,9,top-65),False,yaw)
    def bench(name,x,y,z,yaw=0):
        for a in (-73,73):
            t=math.radians(yaw)
            box(name+'_Leg','bronze',(x+a*math.cos(t),y+a*math.sin(t),z+24),(13,46,48),True,yaw)
        rounded(name+'_Seat','wood_alt',(x,y,z+51),(191,54,12),True,yaw)
    def local_point(x,y,z,yaw):
        a=math.radians(yaw)
        c,s=math.cos(a),math.sin(a)

        def point(u,v,h):
            return x+u*c-v*s,y+u*s+v*c,z+h

        return point

    def seat(name,x,y,z,yaw,width=178,upholstery='door'):
        p=local_point(x,y,z,yaw)
        for u in (-width/2+17,width/2-17):
            for v in (-19,18):
                cylinder(name+'_Leveling_Foot','bronze',*p(u,v,4),13,13,8,False)
            rounded(name+'_End_Frame','bronze',p(u,0,23),(10,47,37),True,yaw)
            rod(name+'_Back_Support','bronze',p(u,-20,36),p(u,-27,85),9)
            rod(name+'_Arm_Support','bronze',p(u,17,44),p(u,17,66),7)
            rounded(name+'_Arm_Pad','wood_alt',p(u,0,66),(14,50,8),False,yaw)
        rounded(name+'_Seat_Frame','wood_dark',p(0,0,43),(width,54,10),True,yaw)
        rounded(name+'_Seat','wood_alt',p(0,0,49),(width-7,50,9),True,yaw)
        rounded(name+'_Cushion',upholstery,p(0,1,54.5),(width-24,43,9),True,yaw)
        rounded(name+'_Back_Frame','wood_dark',p(0,-25,77),(width-4,12,28),True,yaw,-7)
        rounded(name+'_Back_Pad',upholstery,p(0,-18,77),(width-18,9,20),True,yaw,-7)
        amenities.append(dict(name=name,kind='seat',base=z,approach=p(0,96,0)))

    def wall_lamp(name,x,y,z,yaw,power=0):
        p=local_point(x,y,z,yaw)
        rounded(name+'_Mount','fixture_metal',p(0,3,0),(25,15,53),False,yaw)
        rod(name+'_Stem','fixture_metal',p(0,9,-14),p(0,27,-14),5)
        cylinder(name+'_Shade_Base','fixture_metal',*p(0,27,-11),27,27,9,False)
        glass='fixture_on' if power else 'fixture_off'
        shape(name+'_Glass','Sphere',glass,p(0,27,2),(25,25,23))
        cylinder(name+'_Shade_Cap','fixture_metal',*p(0,27,14),28,28,6,False)
        fixture(name,p(0,27,2),power,475,p(0,45,-4))

    def ceiling_lamp(name,x,y,ceiling,power=0,radius=660,drop=0):
        mount=ceiling-5
        z=ceiling-18-drop
        cylinder(name+'_Canopy','fixture_metal',x,y,mount,30,30,12,False)
        if drop:
            cylinder(name+'_Suspension','fixture_metal',x,y,(mount+z)/2,7,7,mount-z,False)
        cylinder(name+'_Shade','fixture_metal',x,y,z+2,58,58,15,False)
        cylinder(name+'_Rim','fixture_metal',x,y,z-5,59,59,6,False)
        cylinder(name+'_Lens','fixture_on' if power else 'fixture_off',
                 x,y,z-8,48,48,5,False)
        fixture(name,(x,y,z-8),power,radius,(x,y,z-18))

    def restroom(name,x,y,z,yaw):
        p=local_point(x,y,z,yaw)
        for side in (-1,1):
            u=side*122
            box(name+'_Alcove_Wall','stone',p(u,71,159),(26,150,318),True,yaw)
            rounded(name+'_Return_Plinth','stone_dark',p(u,70,25),(32,153,31),False,yaw)
            rounded(name+'_Door_Jamb','stone_light',p(side*94,150,116),(25,23,231),True,yaw)
            rounded(name+'_Jamb_Foot','stone_dark',p(side*94,153,23),(28,27,42),False,yaw)
        box(name+'_Door_Leaf','door',p(0,142,111),(169,16,222),True,yaw)
        box(name+'_Lintel_Wall','stone',p(0,73,269),(218,146,98),True,yaw)
        rounded(name+'_Header','stone_light',p(0,151,234),(219,24,25),True,yaw)
        rounded(name+'_Cornice','stone_light',p(0,149,309),(265,23,23),False,yaw)
        for h,height in ((77,92),(158,53)):
            rounded(name+'_Recess_Frame','wood_dark',p(-5,152,h),(119,9,height),False,yaw)
            rounded(name+'_Door_Field','wood_alt',p(-5,157,h),(104,5,height-14),False,yaw)
        rounded(name+'_Kick_Plate','bronze',p(0,151,15),(149,5,18),False,yaw)
        rounded(name+'_Lock_Escutcheon','bronze',p(70,152,103),(13,8,26),False,yaw)
        rod(name+'_Fixed_Lever','brass',p(70,155,105),p(70,164,105),5)
        rod(name+'_Lever_Grip','brass',p(70,164,105),p(53,164,105),5)
        sign(name+'_Room_Sign','RESTROOM',p(0,146,270),yaw+90,154,32)
        wall_lamp(name+'_Bracket',*p(-106,149,284),yaw,170)
        amenities.append(dict(name=name,kind='restroom',base=z,approach=p(0,254,0),
                              door_trace=[p(0,232,112),p(0,110,112)]))

    def water_station(name,x,y,z,yaw):
        p=local_point(x,y,z,yaw)
        rounded(name+'_Dispenser_Base','door',p(0,0,32),(46,43,64),True,yaw)
        rounded(name+'_Dispenser_Back','stone_light',p(0,-16,81),(46,12,90),True,yaw)
        rounded(name+'_Dispenser_Cap','stone_light',p(0,0,108),(47,43,17),True,yaw)
        rounded(name+'_Drip_Tray','bronze',p(0,6,65),(37,31,6),True,yaw)
        for u in (-11,0,11):
            rounded(name+'_Tray_Slot','stone_dark',p(u,6,68.5),(2,23,1),False,yaw)
        rod(name+'_Faucet','brass',p(0,11,103),p(0,11,92),5)
        rounded(name+'_Water_Button','window',p(0,22,109),(11,5,6),False,yaw)
        cylinder(name+'_Bottle_Collar','stone_dark',*p(0,0,119),23,23,8,False)
        shape(name+'_Reservoir_Shoulder','Sphere','window_matte',p(0,0,133),(34,34,31))
        cylinder(name+'_Reservoir','window_matte',*p(0,0,144),34,34,28,True)
        shape(name+'_Reservoir_End','Sphere','window',p(0,0,154),(33,33,17))
        amenities.append(dict(name=name,kind='water',base=z,approach=p(0,80,0)))

    def waste_bin(name,x,y,z,yaw):
        p=local_point(x,y,z,yaw)
        cylinder(name+'_Bin_Foot','stone_dark',x,y,z+4,29,29,8,True)
        cylinder(name+'_Bin_Body','bronze',x,y,z+25,36,36,40,True)
        cylinder(name+'_Bin_Lid','wood_dark',x,y,z+45,38,38,8,True)
        cylinder(name+'_Bin_Opening','stone_dark',x,y,z+49.5,24,24,1,False)
        for u in (-8,8):
            rod(name+'_Bin_Top_Divider','bronze',p(u,-8,50.5),p(u,8,50.5),2.6)
        amenities.append(dict(name=name,kind='bin',base=z,approach=p(0,72,0)))

    def case(name,x,y,w,d,z=0,h=92,mat='wood_dark',yaw=0):
        rounded(name+'_Kick','stone_dark',(x,y,z+8),(w+7,d+7,16),True,yaw)
        box(name+'_Cabinet',mat,(x,y,z+h/2+5),(w,d,h-12),True,yaw)
        rounded(name+'_Stone_Cap','stone_light',(x,y,z+h+1),(w+8,d+8,9),True,yaw)
        rounded(name+'_Brass_Edge','brass',(x,y,z+h-11),(w+3,d+3,4),False,yaw)
    def glass_case(name,x,y,w,d,z,h=92):
        case(name,x,y,w,d,z,h)
        top=z+h+59
        for dx in (-w/2+6,w/2-6):
            for dy in (-d/2+6,d/2-6):
                box(name+'_Corner','bronze',(x+dx,y+dy,top-29),(5,5,57),False)
            box(name+'_Glass_End','glass',(x+dx,y,top-29),(2,d-15,54),True)
        for dy in (-d/2+6,d/2-6):
            box(name+'_Glass_Side','glass',(x,y+dy,top-29),(w-15,2,54),True)
        box(name+'_Glass_Lid','glass',(x,y,top),(w-12,d-12,2),True)
    def display_mesh(name,mesh,position,yaw=0,scale=1.,roll=0):
        exhibits.append(dict(name=name,mesh='SM_Demo'+mesh,p=position,yaw=yaw,scale=scale,roll=roll))
    def exhibit_case(name,x,y,z,yaw,w,d,label,items,h=87,glass_height=74):
        case(name,x,y,w,d,z,h,'wood_dark',yaw)
        angle=math.radians(yaw)
        def at(u,v,dz):
            return (x+u*math.cos(angle)-v*math.sin(angle),
                    y+u*math.sin(angle)+v*math.cos(angle),z+dz)

        def detail(suffix,mat,u,v,dz,size):
            box(name+suffix,mat,at(u,v,dz),size,mat=='glass',yaw)

        lower=h+5.5
        tall=lower+glass_height
        detail('_Linen','linen',0,0,lower+1,(w-15,d-16,2))
        for a in (-1,1):
            u=a*(w/2-6)
            detail('_Glass_End','glass',u,0,lower+glass_height/2,(2,d-12,glass_height-6))
            detail('_Crown_End','bronze',u,0,tall,(5,d-10,5))
            for b in (-1,1):
                px,py,pz=at(u,b*(d/2-6),lower+glass_height/2)
                cylinder(name+'_Post','bronze',px,py,pz,6,6,glass_height,False)
                shape(name+'_Post_Cap','Sphere','bronze',at(u,b*(d/2-6),tall+1),
                      (7.5,7.5,4.5))
        for b in (-1,1):
            v=b*(d/2-6)
            detail('_Glass_Side','glass',0,v,lower+glass_height/2,(w-14,2,glass_height-6))
            detail('_Crown_Side','bronze',0,v,tall+.4,(w-17,5,5))
        detail('_Glass_Lid','glass',0,0,tall-1, (w-19,d-19,2))
        detail('_Plaque_Back','wood_alt',0,-d/2-1,h-28,(min(w-18,192),7,28))
        sign(name+'_Plaque',label,at(0,-d/2-6,h-28),yaw-90,min(w-22,184),24)
        for mesh,u,v,direction,scale in items:
            display_mesh(name+'_'+mesh,mesh,at(u,v,lower+2.1),yaw+direction,scale)
    def mark(name,p,*tags):
        marks.append(dict(name=name,p=p,tags=tags))

    def wall_panel(name,x,y,z,w,h,mat,yaw=0):
        p=local_point(x,y,z,yaw-90)
        shape(name+'_Recess','ReliefInlay',mat,p(0,-3,0),(w,16,h),False,yaw-90)
        shape(name+'_Moulding','ReliefFrame','stone_light',p(0,10,0),(w,23,h),False,yaw-90)

    def wall_exhibit(name,mesh,x,y,z,w,h,label,yaw,scale,roll=0):
        p=local_point(x,y,z,yaw-90)
        wall_panel(name,x,y,z,w,h,'wood_dark',yaw)
        rounded(name+'_Shelf','wood_alt',p(0,20,-h*.27),(w*.72,51,8),False,yaw-90)
        for u in (-w*.22,w*.22):
            rounded(name+'_Corbel','bronze',p(u,12,-h*.32),(14,27,16),False,yaw-90)
        # Set the lower edge of a tilted specimen above its shelf lip.
        display_mesh(name,mesh,p(0,24,-h*.27+(28 if roll else 4)),yaw-90,scale,roll)
        sign(name+'_Label',label,p(0,27,-h*.39),yaw,w*.71,19)

    def gallery_wall_courses(name, y, left, right, floor_z, facing):
        def course(suffix, mat, inset, z, height, depth):
            box(name+suffix,mat,((left+right)/2,y+facing*inset,floor_z+z),
                (right-left,depth,height),False)
        course('_Stone_Base','stone_dark',5,21,42,16)
        course('_Dado','stone',4,84,81,12)
        course('_Dado_Cap','stone_light',12,129,13,26)
        course('_Bronze_Reveal','bronze',10,139,3,20)
        cornice_offset = -37 if floor_z == 0 else 0
        course('_Frieze','stone',4,458+cornice_offset,44,15)
        course('_Cornice_Lower','stone_light',12,476+cornice_offset,12,28)
        course('_Cornice_Upper','stone_light',15,495+cornice_offset,17,34)
        for i,x in enumerate(range(left+76,right-70,159)):
            box(name+'_Cut_Stone','marble_a' if i%3 else 'marble_b',
                (x,y+facing*11,floor_z+84),(150,4,66),False)

    def gallery_arch(name, x, y, floor_z):
        inward=1 if y<0 else -1
        yaw=0 if inward==1 else 180
        arch_z=388 if floor_z else 369
        spring=arch_z-69
        shape(name+'_Fanlight','Fanlight','stone_light',(x,y+inward*27,floor_z+arch_z),
              (318,36,143),False,yaw)
        for dx in (-171,171):
            shape(name+'_Pilaster','FlutedPier','stone_light',
                  (x+dx,y+inward*20,floor_z+(spring+39)/2),(43,44,spring-39),False,yaw)
            rounded(name+'_Springer','stone_light',(x+dx,y+inward*21,floor_z+spring),
                    (65,52,13),False,yaw)
        shape(name+'_Crest','ShellCrest','stone_light',(x,y+inward*17,floor_z+arch_z+91),
              (84,27,48),False,yaw)

    def specimen_table(name,x,y,yaw,label,kind):
        top_height=113

        def pos(u,v,z):
            return specimen_space(x,y,yaw,u,v,z)

        def stone(suffix,mat,u,v,z,w,d,h,angle=0,solid=False,soft=False):
            (rounded if soft else box)(name+suffix,mat,pos(u,v,z),(w,d,h),solid,yaw+angle)

        for u in (-90,90):
            for v in (-45,45):
                fx,fy,fz=pos(u,v,57)
                cylinder(name+'_Foot','bronze',fx,fy,fz,13,13,114)
        stone('_Lower_Shelf','wood_dark',0,7,31,182,98,10,solid=True)
        stone('_Shelf_Back','wood_alt',0,53,53,182,12,39,solid=True)
        hide_u,_=SPECIMEN_POCKETS[kind]
        opposite=-1 if hide_u>0 else 1
        stone('_Catalogue_Box','wood',opposite*49,18,47,53,49,21,8*opposite)
        if kind in ('strata','tools'):
            stone('_Drawer_Front','wood_alt',0,-39,54,180,8,36,solid=True)
            for u in (-86,86):
                stone('_Drawer_Side','wood_dark',u,1,53,8,74,34,solid=True)
            stone('_Drawer_Pull','bronze',0,-45,61,17,6,5)
        elif kind in ('horn','tracks'):
            stone('_Case_End','wood_dark',opposite*85,7,67,9,91,62,solid=True)
            stone('_Case_Lip','wood_alt',opposite*30,-34,51,114,9,30,solid=True)
        else:
            stone('_Tray_Lip','wood_alt',hide_u*.52,-36,52,128,9,32,solid=True)
            stone('_Tray_Divider','wood_dark',opposite*9,30,52,8,39,32,solid=True)
        stone('_Table_Edge','bronze',0,0,top_height-7,192,111,8)
        stone('_Fascia','wood_alt',0,-59,top_height-7,181,8,18)
        stone('_Top','wood_dark',0,0,top_height,206,124,10,solid=True,soft=True)
        stone('_Linen','linen',0,6,top_height+7,176,92,4)
        sign(name+'_Label',label,pos(0,-64,top_height-8),yaw-90,167,16)

        mesh, scale = {'strata':('Crinoid',1.3), 'tools':('Burin',1.38), 'horn':('SpiralHorn',1.52),
                       'tracks':('HoofTrack',1.22), 'feathers':('FeatherFan',1.37), 'wing':('WingJoint',1.52)}[kind]
        display_mesh(name,mesh,pos(0,6,top_height+9),yaw,scale)

    # Shell with layered corner stone, roof beam and repeated window bays.
    floor('Stone_Foundation','stone_dark',BOUNDS,-20)
    for rect,mat in [
        ((BOUNDS[0],-1470,-3000,-1980),'gallery_floor'), ((-1470,1470,-3000,3000),'gallery_floor'),
        ((1470,3800,-3000,-1980),'gallery_floor'), ((BOUNDS[0],-3080,-1980,1710),'gallery_floor'),
        ((-3080,-1470,-1980,1710),'room_floor'), ((BOUNDS[0],-1470,1710,3000),'gallery_floor'),
        ((1470,3800,-1980,1710),'room_floor'), ((1470,3800,1710,3000),'gallery_floor'),
    ]:
        floor('Museum_Tile_Floor',mat,rect,0)
    for axis,fixed,lo,hi in (('X',WEST_WALL,-3000,3000),('X',3790,-3000,3000),
                              ('Y',-2990,WEST_WALL+20,3770),('Y',2990,WEST_WALL+20,3770)):
        wall('Exterior_'+axis,axis,fixed,lo,hi,h=1080,thick=76)
    # Repeat the front's masonry rhythm on the three other exterior elevations.
    for name,a,b,outward in (
        ('West',(WEST_WALL,-2940),(WEST_WALL,2940),1),
        ('East',(3790,-2940),(3790,2940),-1),
        ('North',(-4720,2990),(3720,2990),1),
    ):
        for z,h in ((0,493),(500,571)):
            wall_relief(f'Facade_{name}_{z}',a,b,z,h,76,(outward,),34)

    for i,(lo,hi,depth) in enumerate(((-2920,688,18),(690,1248,5),(1250,2920,18))):
        wall_relief(f'Ground_West_{i}',(WEST_WALL,lo),(WEST_WALL,hi),0,DECK_UNDERSIDE,76,(-1,),depth)
    wall_relief('Ground_East',(3790,-2920),(3790,2920),0,DECK_UNDERSIDE,76,(1,),9)
    for i,(a,b) in enumerate(((-4715,-314), (314,3718))):
        wall_relief(f'Ground_South_{i}',(a,-2990),(b,-2990),0,DECK_UNDERSIDE,76,(1,),19)
    wall_relief('Ground_North_East',(1390,2990),(3718,2990),0,DECK_UNDERSIDE,76,(-1,),19)
    box('Museum_Roof','ceiling',(-500,0,1095),(8600,6000,78))
    for x in (-4095,-3150,-1520,0,1520,3150):
        box('Roof_Coffer_Beam','stone_dark',(x,0,1040),(31,5912,34),False)
    for y in (-2460,-1650,-830,0,830,1650,2460):
        box('Roof_Coffer_Beam','stone_dark',(-500,y,1037),(8490,38,37),False)
    # Wide illuminated lantern in the atrium roof.
    for x in (-920,920):
        box('Skylight_Frame','bronze',(x,390,1047),(22,3240,22),False)
    for y in (-1230,2010):
        box('Skylight_Frame','bronze',(0,y,1047),(1818,23,22),False)
    for y in range(-1080,1900,243):
        box('Skylight_Glass','window',(0,y,1051),(1790,225,8),False)
    for y in (-2380,-1260,900,1970):
        for side in (-1,1):
            x=3742 if side>0 else WEST_WALL+48
            trim_yaw=90 if side>0 else -90
            shape('Upper_Window_Fanlight','Fanlight','stone_light',(x-side*19,y,851),
                  (365,41,158),False,trim_yaw)
            shape('Upper_Night_Glass','ReliefInlay','window_matte',(x-side*11,y,720),
                  (352,16,146),False,trim_yaw)
            shape('Upper_Window_Lower_Frame','ReliefFrame','stone_light',(x-side*22,y,720),
                  (352,39,146),False,trim_yaw)
            for dy in (-107,107):
                rounded('Window_Mullion','bronze',(x-side*25,y+dy,719),(12,7,122),False)
            rounded('Window_Sill','stone',(x-side*25,y,637),(47,382,27),True)
    locked('Visitor_Doors','VISITOR ENTRANCE','Y',-2948,0.0,facing=90)
    for side in (-1,1):
        x=side*126
        shape('Entrance_Jamb','FlutedPier','stone_light',(x,-2926,138),(31,41,275))
        rounded('Entrance_Springer','stone_light',(x,-2926,276),(44,49,14))
    rounded('Entrance_Lintel','stone_light',(0,-2929,264),(251,51,16))
    rounded('Entrance_Frieze','stone_dark',(0,-2912,344),(386,45,103))
    rounded('Entrance_Crown','stone_light',(0,-2908,399),(487,73,22))
    for x in (-215,215):
        column('Entrance_Pier',x,-2900,0,392,67)
    sign('Museum_Lettering','NATURAL HISTORY MUSEUM',(0,-2888,344),90,345,43)

    # The public front reads as a limestone museum from outside the envelope.
    floor('Exterior_Court','stone_dark',(-5300,4300,-8000,-3000),-39)
    for i,(z,height,depth,mat) in enumerate(((35,94,103,'stone_dark'),(478,31,126,'stone_light'),
                                            (958,43,135,'stone_light'),(1035,65,158,'stone'))):
        box('Facade_Stringcourse',mat,(-500,-3021,z),(8630,depth,height),False)
    for x in (-4708,-3870,-2770,-1670,1670,2770,3708):
        for z in range(133,936,101):
            wide=145 if (z//101)%2 else 124
            box('Facade_Quoin','stone_light',(x,-3050,z),(wide,51,85),False)
    for x in (-4330,-3320,-2210,-1220,1220,2210,3260):
        box('Facade_Shadow_Panel','stone_dark',(x,-3035,287),(425,18,274),False)
        box('Facade_Lower_Panel','stone',(x,-3046,287),(399,9,243),False)
        box('Facade_Lower_Glass','window',(x,-3053,298),(270,11,186),False)
        for dx in (-75,0,75):
            box('Facade_Window_Bar','bronze',(x+dx,-3062,299),(7,9,185),False)
        box('Facade_Stone_Sill','stone_light',(x,-3071,194),(389,106,20),False)
        shape('Facade_Fanlight','Fanlight','stone_light',(x,-3077,701),(452,54,245),False,180)
        for dx in (-257,257):
            shape('Facade_Window_Pier','FlutedPier','stone_light',(x+dx,-3057,701),
                  (61,57,303),False,180)
        shape('Facade_Arch_Crest','ShellCrest','stone_light',(x,-3092,848),(112,49,53),False,180)
        box('Facade_Upper_Sill','stone_light',(x,-3072,548),(388,100,18),False)
    for i in range(4):
        y=-3324-i*43
        h=39-i*9.75
        box('Front_Steps','stone_light',(0,y,-39+h/2),(1800+84*i,43,h))
    box('Portico_Landing','gallery_floor',(0,-3161.5,-11),(1750,282,22))
    for x in (-785,-520,520,785):
        column('Portico_Column',x,-3255,0,882,99)
        shape('Portico_Fluted_Shaft','FlutedPier','stone_light',(x,-3255,462),(117,117,788),False)
        cylinder('Portico_Shaft_Base','bronze',x,-3255,54,118,118,9,False)
    box('Portico_Frieze','stone',(0,-3170,906),(1910,495,71))
    box('Portico_Cornice_Lower','stone_light',(0,-3184,951),(2005,525,31),False)
    box('Portico_Cornice_Upper','stone_light',(0,-3190,978),(2090,548,20),False)
    box('Portico_Parapet','stone',(0,-3341,1020),(1976,188,69),False)
    sign('Portico_Museum_Name','NATURAL HISTORY MUSEUM',(0,-3418,909),270,748,50)
    arch_frames.append(dict(name='Portico_Entrance_Arch',p=(0,-3045,0),scale=(.42,.45,1.5)))
    for x in (-129,129):
        box('Exterior_Entrance_Leaf','door',(x,-3048,273),(244,32,534),False)
        box('Exterior_Entrance_Inset','wood_dark',(x,-3068,278),(216,10,453),False)
        box('Exterior_Entrance_Pull','brass',(x*.38,-3078,168),(9,15,52),False)

    # West exhibit wing, with a parallel aisle that rejoins at both ends.
    west_main=((-1170,252),(925,262))
    west_rear=((-1280,236),(965,252))
    for name,x,start,end,doors in [('Nave',-1450,-1640,1270,west_main),
                                     ('Outer',-3100,-1980,1310,west_rear)]:
        wall(f'West_{name}_South','X',x,start,-675,(doors[0],),h=PARTITION_TOP)
        wall(f'West_{name}_North','X',x,235,end,(doors[1],),h=PARTITION_TOP)
    wall('West_Passage_South','Y',-675,-3100,-1450,((-2308,238),),mat='stone_light',h=PARTITION_TOP)
    wall('West_Passage_North','Y',235,-3100,-1450,((-2308,238),),mat='stone_light',h=PARTITION_TOP)
    wall('West_Front_Return','Y',-1980,-3100,-1760,((-2370,238),),h=PARTITION_TOP)
    wall('West_Back_Return','Y',1570,-2840,-1710,((-2200,238),),h=PARTITION_TOP)
    angled_wall('South_West_Chamfer',(-1760,-1980),(-1450,-1640))
    angled_wall('North_West_Inner_Chamfer',(-1450,1270),(-1710,1570))
    angled_wall('North_West_Outer_Chamfer',(-2840,1570),(-3100,1310))
    for name,label,axis,fixed,mid,w in [
        ('Lion_Main','SAVANNAH','X',-1450,*west_main[0]),
        ('Origins_Main','EARLY HUMANS','X',-1450,*west_main[1]),
        ('Lion_West','SAVANNAH','X',-3100,*west_rear[0]),
        ('Origins_West','EARLY HUMANS','X',-3100,*west_rear[1]),
        ('Link_Savannah','SAVANNAH','Y',-675,-2308,238),
        ('Link_Origins','EARLY HUMANS','Y',235,-2308,238),
        ('West_Front','WEST GALLERIES','Y',-1980,-2370,238),
        ('West_Back','FOSSIL ARCHIVE','Y',1570,-2200,238),
    ]:
        portal(name,label,axis,fixed,mid,w)
    # The tall east flight gallery is the largest room. Staff circulation wraps around it.
    east_doors=((-1200,262),(796,252))
    wall('East_Nave_Wall','X',1450,-1625,1580,east_doors,h=PARTITION_TOP)
    angled_wall('South_East_Chamfer',(1450,-1625),(1805,-1970))
    for name,(mid,w) in zip(('Flight_South','Flight_North'),east_doors):
        portal(name,'FLIGHT COLLECTION','X',1450,mid,w)
    wall('Staff_East_Screen','X',3098,-1970,1580,h=PARTITION_TOP)
    wall('Staff_North_Inner','Y',1580,1440,3760,((1910,225),),h=PARTITION_TOP)
    wall('Staff_North_Outer','Y',2060,1470,3760,h=PARTITION_TOP)
    wall('Staff_South_Inner','Y',-1970,1805,3760,h=PARTITION_TOP)
    angled_wall('Staff_South_Taper',(1460,-2049),(1805,-1970))
    wall('Staff_South_Outer','Y',-2320,1470,3760,((1800,225),),h=PARTITION_TOP)
    wall('Staff_West_North','X',1460,1580,2060,h=PARTITION_TOP)
    wall('Staff_West_South','X',1460,-2320,-1970,h=PARTITION_TOP)
    for label,y,x in [('North',1580,1910),('South',-2320,1800)]:
        locked('Staff_Door_'+label,'STAFF ONLY','Y',y,x)
        top=DECK_UNDERSIDE+.25
        box('Staff_Transom','stone',(x,y,(260+top)/2),(225,35,top-260))
        box('Staff_Keypad','door',(x+132,y-25,122),(20,9,28),True)

    # Archive gateway and round reference exhibit, separated from the chase hall by gates.
    for x in (-1160,1350):
        column('Archive_Arcade',x,1695,0,DECK_UNDERSIDE+.45,110)
    sign('Archive_Entry','FOSSIL ARCHIVE',(0,1642.5,470),270,365,25)
    cylinder('Archive_Rotunda_Plinth','stone_dark',-805,2475,18,585,455,36)
    cylinder('Archive_Rotunda_Rim','brass',-805,2475,39.5,569,439,6,False)
    cylinder('Archive_Rotunda_Table','wood_dark',-805,2475,50,539,404,15)
    # Keep the glass beyond the swept tail when the patrol turns towards the arch.
    marine_y=2740
    glass_case('Archive_Specimen_West',-2340,marine_y,560,116,0)
    glass_case('Archive_Specimen_East',65,2780,375,89,0,h=89)
    for mesh,x,y,scale,yaw in (
        ('GiantScallop',-2536,marine_y,1.29,1),('NautiloidSection',-2332,marine_y-1,.95,22),
        ('Gastropod',-2170,marine_y+2,.99,-21),('Trilobite',-22,2780,.93,8),
        ('FernFossil',134,2780,.88,-9),
    ):
        display_mesh('Archive_'+mesh,mesh,(x,y,99 if x<0 else 95),yaw,scale)
    sign('Marine_Collection_Label','MARINE SHELL FOSSILS',(-2340,marine_y-63,55),270,452,24)
    sign('Fossil_Cast_Label','TRILOBITE AND FERN',(65,2730,53),270,296,24)
    for x in (-3650,-1450):
        bench('Archive_Seat',x,2876,0,180)
    gallery_wall_courses('Archive_Cut_Stone',2952,-4570,1370,0,-1)
    for i,x in enumerate((-4050,-3030,-2060,-810,400)):
        gallery_arch('Archive_Blind_Arch',x,2947,0)
        wall_panel('Archive_Wall_Display',x,2930,209,264,182,'linen' if i%2 else 'wood_dark',270)
    display_mesh('Archive_Ammonite','RibbedAmmonite',(-805,2475,156),12,1.28,-66)
    rounded('Ammonite_Stand','wood_alt',(-805,2475,66),(202,82,26),False,18)
    for dx in (-68,68):
        beam('Ammonite_Support','bronze',(-805+dx,2491,73),(-805+dx,2469,118),14,10)
    sign('Archive_Ammonite_Label','RIBBED AMMONITE',(-805,2242,35),270,242,26)

    cylinder('Flight_Mount_Base','stone_dark',2300,88,14,580,742,28)
    cylinder('Flight_Mount_Edge','brass',2300,88,29.5,560,722,4,False)
    cylinder('Flight_Mount_Top','stone_light',2300,88,33,542,703,6,False)
    sign('Flight_Mount_Plaque','FOSSIL WING',(2300,-285,24),270,178)
    mark('Pterosaur_Room',(2300,88,100),'Prototype.Room.Pterosaur')
    mark('Pterosaur_Landing',(2300,88,37),'Prototype.Pterosaur.Landing')
    exhibit_case('Flight_Central_Vitrine',2300,88,36,90,430,155,'WING FOSSIL',
                  [('Wing',0,0,0,1.04)],h=87,glass_height=72)
    exhibit_case('Flight_Slate_Vitrine',2880,-762,0,90,236,116,'FEATHER FOSSILS',
                  [('FeatherCarbon',-48,0,19,1.15),('ShellBreak',59,-2,-28,1.18)],glass_height=70)
    exhibit_case('Flight_Study_Case',2770,1260,0,0,290,125,'NESTING STUDY',
                  [('EggNest',-50,0,5,1.05),('Strata',80,0,-3,.76)],glass_height=80)
    box('Flight_Transit_Tray','wood_dark',(2820,1158,10),(116,67,20))
    box('Flight_Transit_Back','wood_alt',(2820,1187,25),(116,8,29))
    box('Flight_Transit_End','wood',(2874,1158,24),(8,63,27))
    case('Turtle_Shield_Stand',2760,-1525,185,105)
    mark('Turtle_Shield',(2760,-1525,100),'Prototype.Tool.TurtleShield')
    cylinder('Savannah_Diorama','stone_dark',-2200,-1290,17,525,460,34)
    cylinder('Savannah_Diorama_Cap','soil',-2200,-1290,37,480,414,10,False)
    for x,y,w,h,yaw in [(-2450,-1540,112,83,28),(-2367,-1580,123,104,113),(-2500,-1460,96,65,205)]:
        shape('Savannah_Limestone','Outcrop','stone',(x,y,h/2-1),(w,103,h),True,yaw)
    wall_exhibit('Savannah_Diorama_Track_Panel','ThreeToeTrack',-3071,-1689,246,323,202,
                 'THREE-TOED TRACK',0,.86,72)
    mark('Lion_Den',(-2200,-1320,71),'Prototype.Lion.Den')
    box('Savannah_Field_Tray','wood_dark',(-2705,-1410,13),(146,100,26))
    box('Savannah_Field_Tray_Back','wood_alt',(-2705,-1456,43),(146,8,35))
    box('Savannah_Field_Tray_End','wood',(-2635,-1410,43),(8,84,35))
    box('Savannah_Field_Label_Case','wood',(-2742,-1402,44),(44,49,27),True,8)
    box('Savannah_Field_Tray_Lip','wood_alt',(-2720,-1363,34),(116,7,18))
    exhibit_case('Savannah_Study_Case',-2910,-1685,0,90,271,118,'HORN AND MANDIBLE',
                  [('BovidHorn',-61,0,6,1.12),('Mandible',59,0,-8,.98)],glass_height=78)
    sign('Savannah_Field_Tray_Label','FIELD TRAY',(-2714,-1358,36),90,105,15)
    case('Empty_Primate_Plinth',-2555,-860,164,124,h=66)
    sign('Primate_Label','FIELD RECORDS',(-2555,-924,47),270,127)
    display_mesh('Savannah_Field_Tooth','Canine',(-2555,-860,71),53,1.08)
    mark('Monkey_EmptyDisplay',(-2555,-860,77),'Prototype.Monkey.EmptyDisplay')
    mark('EarlyHumans_Room',(-2265,905,100),'Prototype.Room.EarlyHumans')
    wall_exhibit('Origins_Biface_Mount','Handaxe',-3071,537,255,297,205,'BIFACIAL HAND AXE',0,.95,68)
    for j in range(2):
        case('Origins_Wall_Cabinet',-2900,397+220*j,155,124,h=92,yaw=90)
        display_mesh('Origins_Side_Display',('StoragePithos','ObsidianBlade')[j],(-2900,397+220*j,97.6),90,.84)
    exhibit_case('Origins_Study_Case',-2700,1115,0,0,282,119,'STONE AND CLAY',
                  [('EndScraper',-58,0,-31,1.25),('IncisedBowl',63,-4,9,1.28)],glass_height=79)
    case('Rope_Spear_Stand',-1840,370,195,107,h=76)
    mark('Rope_Spear', (-1840,370,96), 'Prototype.Tool.RopeSpear')
    for x,y,w,h,yaw in ((-2665,1370,237,208,5),(-2840,1367,214,151,163),(-2480,1390,176,128,27)):
        shape('Origins_Diorama_Rock','Outcrop','stone_dark',(x,y,h/2-1),(w,154,h),True,yaw)
    # Close the jump-sized recess behind the formation against the back wall.
    rounded('Origins_Rock_Backing','stone_dark',(-2654,1490,50),(416,126,101),True)
    mark('EarlyHumans_Cave',(-2650,1330,64),'Prototype.EarlyHumans.Cave')
    for i in range(8):
        a=i*math.tau/8
        shape('Fire_Ring_Stone','Outcrop','stone',(-2480+52*math.cos(a),1185+52*math.sin(a),10),(27,23,21),True,i*61)
    mark('Fire_Site',(-2480,1185,15),'Prototype.Tool.FireSite')
    box('Ancient_Crate_Base','wood_dark',(-2655,536,16),(135,95,32))
    box('Ancient_Crate_Back','wood',(-2655,578,51),(135,11,39))
    box('Ancient_Crate_Left','wood',(-2717,536,53),(11,95,42))
    box('Ancient_Crate_Lid','wood_alt',(-2615,544,77),(57,81,10))
    bench('Archive_Gallery_Bench',-4594,2440,UPPER,90)
    for name,p,zone in BONE_SPOTS:
        mark('Hide_'+name,p,'Prototype.SmallBone.Hide','Prototype.Room.'+zone)
    mark('Wood_Supply',(-1930,-2520,51),'Prototype.Tool.Wood')

    # Ticket hall and staffed visitor desk read from the spawn.
    case('Reception_Desk',-725,-2450,506,147,h=106,mat='wood_dark')
    sign('Reception_Title','VISITOR INFORMATION',(-725,-2528,74),270,320)
    box('Visitor_Directory','wood_dark',(-1100,-2443,141),(146,24,190),True)
    sign('Visitor_Directory_Title','NATURAL HISTORY',(-1100,-2458,186),270,133)
    sign('Visitor_Directory_Map','GALLERIES / 1 - 2',(-1100,-2459,131),270,144)
    case('Uniform_Base',-1410,-2540,105,105,h=16,mat='stone_dark')
    for x in (-1200,-975,-745):
        bollard('Queue_Post',x,-2615)
    for a,b in ((-1200,-975),(-975,-745)):
        beam('Queue_Braid','red',(a+9,-2615,90),(b-9,-2615,90),4,4)
    for x in (-1216,1216):
        for y in (-1430,-440,617,1464):
            column('Nave_Column',1380 if x>0 and y==1464 else x,y,0,DECK_UNDERSIDE+.45,90)
    for side in (-1,1):
        for y in (-1430,-440,617,1464):
            for z in (70,445):
                x=1380 if side>0 and y==1464 else side*1216
                cylinder('Nave_Pier_Band','bronze',x,y,z,96,96,7,False)
    # Route cues are bolted to the existing nave columns at the main junctions.
    for name,x,y,label,mount in (
        ('Flight',1216,-1430,'FLIGHT GALLERY  >','window'),
        ('Savannah',-1216,-1430,'<  SAVANNAH','wood_alt'),
        ('Origins',-1216,617,'<  EARLY HUMANS','pottery'),
        ('Archive',1216,617,'FOSSIL ARCHIVE  ^','stone_dark'),
    ):
        box(name+'_Junction_Sign_Bracket',mount,(x,y-46,240),(161,16,48),False)
        sign(name+'_Junction_Direction',label,(x,y-56,240),270,151,32)
    for x,y,yaw in ((-2470,-2860,0),(3672,-2560,90),(3672,2290,90)):
        bench('Public_Bench',x,y,0,yaw)
    for i,y in enumerate((-1560,-820,600,2250)):
        case('West_Promenade_Display',-4635,y,298,115,h=87,mat='stone_dark',yaw=90)
        pair=(('Hydria','SpoutedLamp'),('Kylix','PerfumeFlask'),('LiddedPyxis','OilJug'),
              ('Amphora','FootedBeaker'))[i]
        for mesh,off,yaw,scale in ((pair[0],-71,20,1.09),(pair[1],46,-23,1.12)):
            display_mesh('Promenade_'+mesh,mesh,(-4635,y+off,96),yaw,scale)

    # The plinth matches the collision assumptions of the existing stepping animation.
    x,y,_=EXHIBIT
    cylinder('Tyranno_Exhibit_Base','stone_dark',x,y,24,510,450,48)
    cylinder('Tyranno_Exhibit_Cap','wood',x,y,50,482,422,4,False)
    rx,ry,rz=DEMO_RETURN
    rounded('Tyranno_Bone_Backplate','bronze',(rx,ry,rz-2.5),(51,28,5),False)
    for dx,w in ((-15,20),(14,15)):
        rounded('Tyranno_Bone_Cradle','stone_dark',(rx+dx,ry,rz+.8),(6,w,4),False)
    sign('Tyranno_Plaque','TYRANNOSAURUS REX',(x,y-226,27),270,205)
    mark('Tyranno_Exhibit',EXHIBIT,'Prototype.Tyranno.Exhibit')

    # Use the same outlines for the slab, stair openings and handrails.
    deck=upper_deck()
    exits=[]
    for stair in STAIRS:
        _,_,(dx,dy),_,_,w,_,high=stair
        if high==UPPER:
            x,y=stair_end(stair)
            exits.append((x,y,dx,dy,w/2+12))
    posts=set()
    def skip_rail(a,b):
        return any(
            (dy and a[1]==b[1]==y and min(a[0],b[0])>=x-half and max(a[0],b[0])<=x+half)
            or (dx and a[0]==b[0]==x and min(a[1],b[1])>=y-half and max(a[1],b[1])<=y+half)
            for x,y,dx,dy,half in exits)
    for a,b in deck['hole_edges']:
        if not skip_rail(a,b):
            rail('Gallery_Railing',(*a,UPPER),(*b,UPPER),posts)
    # Cover the wider north staff aisle with the upper gallery; east aisle stays under the outer ring.
    a,b,c,d=ENTRY_MID
    box('Entry_Stair_Turning_Landing','stone_light',((a+b)/2,(c+d)/2,175),(b-a,d-c,350))
    stair_back('Entry_Turning_Landing_South',(a+b)/2,c,0,-1,b-a,350)
    stair_back('Entry_Turning_Landing_East',b,(c+d)/2,1,0,d-c,350)
    rail('Entry_Turn_South',(a,c+5,350),(b-5,c+5,350),posts)
    rail('Entry_Turn_East',(b-5,c+5,350),(b-5,d,350),posts)
    for stair in STAIRS:
        name,(x,y),(dx,dy),count,tread,w,base,high=stair
        xx,yy=stair_end(stair)
        rise=(high-base)/count
        for i in range(count):
            px=x+dx*tread*(i+.5)
            py=y+dy*tread*(i+.5)
            h=base+rise*(i+1)
            size=(tread,w,h) if dx else (w,tread,h)
            box(name+'_Solid_Tread','stone_light',(px,py,h/2),size)
            nose=(3,w-3,1) if dx else (w-3,3,1)
            rounded(name+'_Nosing','bronze',(px-dx*(tread/2-2),py-dy*(tread/2-2),h+.43),nose)
        stair_cheeks(name,x,y,dx,dy,count,tread,w,base,rise)
        if high==UPPER:
            stair_back(name+'_Rear',xx,yy,dx,dy,w,high)
        for side in (-1,1):
            lx=-dy*side*(w/2-5)
            ly=dx*side*(w/2-5)
            rail(name+'_Rail',(x+lx,y+ly,base+rise),(xx+lx,yy+ly,high),posts)
            for distance,level in ((0,base+rise),(count*tread,high)):
                shape(name+'_Rail_End','Sphere','wood_dark',
                      (x+dx*distance+lx,y+dy*distance+ly,level+101),(13,13,12))

    # The next-stage doors remain halfway down the two exterior walls.
    for name,label,x,y,yaw in [('Astronomy','ASTRONOMY',WEST_WALL+75,0,0),('Art','ART GALLERY',3715,0,180)]:
        for dy in (-153,153):
            column(name+'_Upper_Frame',x,y+dy,UPPER,335,53)
        locked(name+'_Upper_Door',label,'X',x,y,UPPER,yaw)
        box(name+'_Upper_Transom','stone_dark',(x,y,UPPER+290),(67,385,61))
        rounded(name+'_Upper_Cornice','stone_light',(x,y,UPPER+333),(88,419,23))
        shape(name+'_Upper_Crest','ShellCrest','stone_light',
              (x+(-36 if yaw else 36),y,UPPER+291),(80,18,37),False,yaw-90)
        mark(name+'_Stage_Exit',(x,y,UPPER+93),'Prototype.Stage.'+str(2 if name=='Astronomy' else 3))

    # Layered gallery walls and furnished bays clear the circulation centerline.
    for side in (-1,1):
        outer=3753 if side>0 else WEST_WALL+37
        for y in (-2730,-1850,-735,370,1430,2550):
            x=outer-side*26
            box('Upper_Pilaster_Back','stone_light',(x,y,758),(61,111,472),True)
            box('Upper_Pilaster_Shaft','stone',(x-side*30,y,754),(25,72,354),False)
            box('Upper_Pilaster_Foot','stone_dark',(x-side*23,y,527),(52,125,53),False)
            box('Upper_Pilaster_Capital','stone_light',(x-side*21,y,944),(46,126,38),False)
        for a,b in ((-2920,-255), (261,2920)):
            for z,h,mat in ((557,53,'stone_dark'),(595,17,'stone_light'),(967,22,'stone_light')):
                box('Upper_Wall_Dado',mat,(outer-side*13,(a+b)/2,z),(33,b-a,h),False)
        for y in ((-1740,540,1520) if side<0 else (-2120,1520)):
            bx=(-4610 if side<0 else 3618)
            bench('Upper_Window_Bench',bx,y,UPPER,90)
    gallery_wall_courses('Upper_North_Wall',2952,-4715,3718,UPPER,-1)
    gallery_wall_courses('Upper_South_Wall',-2952,-4715,3718,UPPER,1)
    for i,x in enumerate((-3690,-2800,-1780,-770,325,1530,2670)):
        gallery_arch('Upper_Archive_Blind_Arch',x,2947,UPPER)
        if x not in (-3690,-2800,-770):
            wall_panel('North_Archive_Panel',x,2930,732,293,184,'linen' if i%2 else 'wood_dark',270)
    for x,mesh,label,scale,roll in (
        (-3690,'GroundAdze','POLISHED ADZE',.98,62),
        (-2800,'BronzeBowl','BRONZE BOWL',1.16,0),
        (-770,'Brachiopod','BRACHIOPOD VALVE',1.18,0),
    ):
        wall_exhibit('Upper_Wall_'+mesh,mesh,x,2928,731,252,182,label,270,scale,roll)
    for i,x in enumerate((-4060,-3030,-1990,-570,710,1850,3120)):
        gallery_arch('Upper_Visitor_Blind_Arch',x,-2947,UPPER)
        wall_panel('South_Visitor_Panel',x,-2930,731,285,181,'wood_dark' if i%2 else 'linen',90)
    upper_sets=(('SpearPoint','PaintedCup','BladeCore'),('ObsidianMicrolith','CombJar','BoneAwl'),
                ('StoneCelt','NarrowUrn','QuartzCluster'))
    for i,x in enumerate((-3300,-2280,-1130)):
        glass_case('Upper_Study_Vitrine',x,2540,331,103,UPPER)
        for u,mesh,ang,scale in zip((-103,0,104),upper_sets[i],(-38,13,31),(1.09,1.12,.88)):
            display_mesh('Origins_Vitrine_'+mesh,mesh,(x+u,2540,596),ang,scale)
    glass_case('Upper_Entry_Vitrine',-485,-2475,315,111,UPPER)
    display_mesh('Upper_Entry_Tusk','TuskSection',(-554,-2475,606),-24,1.3,70)
    display_mesh('Upper_Entry_Mineral','BandedAgate',(-417,-2477,596),26,1.12)
    for i,(x,y) in enumerate(((-3800,2670),(-3800,-2410),(2870,-2450),(2840,2370))):
        cylinder('Upper_Planter_Foot','bronze',x,y,UPPER+4,63,63,8)
        cylinder('Upper_Planter','pottery',x,y,UPPER+29,66,66,44)
        cylinder('Upper_Planter_Rim','bronze',x,y,UPPER+49,73,73,9,False)
        cylinder('Upper_Planter_Soil','soil',x,y,UPPER+53,62,62,3,False)
        shape('Upper_Planter_Bough','Foliage','frond',(x,y,UPPER+97),(125,125,94),False,i*73)
    box('Upper_Archive_Guide_Back','stone_dark',(-1260,2940,837),(305,24,37),False)
    sign('Upper_Archive_Guide','REFERENCE COLLECTION',(-1260,2928,837),270,293,28)
    box('Upper_Entrance_Guide_Back','stone_dark',(110,-2940,819),(282,24,38),False)
    sign('Upper_Entrance_Guide','VISITOR GALLERY',(110,-2928,819),90,270,29)
    exhibit_case('Upper_Archive_Sample_Case',-710,2780,UPPER,0,220,116,'RIBBED BIVALVE',
                  [('RibbedClam',0,0,14,1.21)],glass_height=72)
    exhibit_case('Upper_Savannah_Sample_Case',-2230,-2705,UPPER,180,248,115,'SAVANNAH STUDIES',
                  [('Horn',-26,0,9,1.17)],glass_height=77)
    for name,x,y,yaw,label in (
        ('Upper_Savannah',-4748,-1665,0,'TRACKS & SAVANNAH'),
        ('Upper_Flight',3748,-2050,180,'FLIGHT COLLECTION'),
    ):
        direction=1 if yaw==0 else -1
        box(name+'_Wall_Marker','stone_dark',(x,y,877),(13,270,42),False)
        sign(name+'_Wall_Direction',label,(x+direction*8,y,877),yaw,248,32)
    # Savannah specimens over the west gallery wing.
    glass_case('Upper_Savannah_Vitrine',-4140,-1010,348,146,UPPER)
    display_mesh('Upper_Savannah_Track','PawCast',(-4226,-1012,596),-15,1.16)
    display_mesh('Upper_Savannah_Tooth','SerratedTooth',(-4026,-1010,596),35,1.23,47)
    bench('Savannah_Hiding_Bench',-4600,-1465,UPPER,90)
    sign('Savannah_Upper_Label','TRACKS AND TEETH',(-4140,-1086,567),270,241,26)
    # Pale flight fossils over the tall east gallery.
    glass_case('Upper_Flight_Vitrine',3550,1000,232,170,UPPER)
    display_mesh('Upper_Flight_Egg','OvoidEgg',(3550,1000,597),-13,1.24)
    case('Upper_Flight_Fragment_Base',3535,-1750,124,240,UPPER,h=78,mat='stone_dark')
    display_mesh('Upper_Flight_Phalanx','WingPhalanx',(3535,-1750,586),23,1.43)
    sign('Upper_Flight_Label','FLIGHT STUDIES',(3550,911,559),270,190,24)
    for x in (3470,3630):
        box('Flight_Hide_Cabinet_Leg','bronze',(x,-1063,526),(13,94,52))
    box('Flight_Hide_Lower_Tray','wood_dark',(3550,-1063,515),(155,90,12))
    box('Flight_Hide_Top','wood_alt',(3550,-1063,560),(177,108,12))
    box('Flight_Hide_Back','wood_dark',(3550,-1020,537),(157,9,36))
    # A partially opened archive crate has a real pocket under its lid.
    box('Archive_Hide_Crate_Base','wood_dark',(-3980,2090,511),(151,117,22))
    box('Archive_Hide_Crate_Back','wood',(-3980,2143,553),(151,11,61))
    for x in (-4050,-3910):
        box('Archive_Hide_Crate_Side','wood',(x,2087,553),(11,101,61))
    box('Archive_Hide_Crate_Front','wood_alt',(-3980,2036,526),(142,8,28))
    box('Archive_Hide_Crate_Half_Lid','wood_alt',(-3942,2090,587),(73,112,11))
    for display in UPPER_SPECIMEN_TABLES:
        specimen_table(*display)
    glass_case('Upper_Visitor_Formation',3488,-2710,268,107,UPPER,h=79)
    display_mesh('Upper_Visitor_Septarian','SeptarianNodule',(3488,-2710,582),25,1.27)
    sign('Upper_Formation_Label','SEPTARIAN NODULE',(3488,-2649,554),90,184,20)
    # Recesses at the outside walls keep visitors clear of the chase loop and open balconies.
    restroom('Entrance_Restroom',-3870,-2952,0,0)
    seat('Entrance_Rest_Bench',-3545,-2854,0,0,upholstery='wood')
    water_station('Entrance_Drinking_Water',-3380,-2872,0,0)
    waste_bin('Entrance_Litter_Bin',-3304,-2872,0,0)
    restroom('Upper_Restroom',3488,2952,UPPER,180)
    seat('Upper_Rest_Bench',3627,2540,UPPER,90,149,upholstery='window_matte')
    water_station('Upper_Drinking_Water',3681,2355,UPPER,90)
    waste_bin('Upper_Litter_Bin',3681,2710,UPPER,90)
    for y in (-1260,-1139):
        seat('Flight_Visitor_Chair',3000,y,0,90,68,'window_matte')
    seat('Origins_Visitor_Bench',-1967,1480,0,180,upholstery='wood')
    seat('Archive_Wall_Bench',880,2853,0,180,upholstery='door')
    seat('Upper_Reading_Alcove',-4601,1300,UPPER,-90,upholstery='door')
    seat('Upper_South_Wall_Bench',935,-2825,UPPER,0,upholstery='wood')
    for name,x,y,z,yaw,power in (
        ('West_South',WEST_WALL+38,-2210,263,-90,185),
        ('West_Middle',WEST_WALL+38,-380,269,-90,0),
        ('West_North',WEST_WALL+38,1835,271,-90,220),
        ('Visitor_Exit',-2870,-2952,268,0,0),
        ('Archive_Shelves',-1455,2952,260,180,0),
        ('Archive_Bench',880,2952,257,180,0),
        ('Upper_Reading',WEST_WALL+38,1300,758,-90,170),
        ('Upper_South_Bench',935,-2952,764,0,0),
        ('Upper_West_Door',-4715,153,782,-90,210),
        ('Upper_East_Door',3715,153,782,90,210),
        ('Portico_West',-352,-3031,385,180,285),
        ('Portico_East',352,-3031,385,180,0),
    ):
        wall_lamp(name+'_Sconce',x,y,z,yaw,power)

    # Most public display lights are switched off. The night circuit covers entrances,
    # aisle turns and stair landings at their physical roof or slab soffit.
    for name,x,y,ceil,power,radius,drop in (
        ('Entry_Information',-440,-2525,DECK_UNDERSIDE,485,820,12),
        ('Entry_West',-2120,-2540,DECK_UNDERSIDE,0,0,0),
        ('East_Entry',885,-2410,DECK_UNDERSIDE,0,0,0),
        ('Entry_Stair_Foot',1285,-2700,DECK_UNDERSIDE,380,685,10),
        ('Entry_Stair_Turn',2430,-2700,1056,420,830,74),
        ('Entry_Stair_Top',2450,-2085,1056,315,725,19),
        ('Archive_Stair_Foot',3435,2615,DECK_UNDERSIDE,425,755,8),
        ('Archive_Stair_Top',1940,2635,1056,360,745,24),
        ('Atrium_South',-90,-1095,1056,640,1250,245),
        ('Atrium_Centre',320,340,1056,0,0,245),
        ('Atrium_North',85,1190,1056,520,1220,245),
        ('Archive_East',520,2320,DECK_UNDERSIDE,0,0,11),
        ('Archive_Rotunda',-870,2510,DECK_UNDERSIDE,0,0,0),
        ('Archive_West',-3250,2280,DECK_UNDERSIDE,280,705,12),
        ('West_Aisle',-4215,-1040,DECK_UNDERSIDE,280,790,13),
        ('West_Passage_East',-1510,-212,DECK_UNDERSIDE,255,680,8),
        ('West_Passage_Centre',-2575,-212,DECK_UNDERSIDE,0,0,0),
        ('West_Passage_West',-3250,-212,DECK_UNDERSIDE,0,0,8),
        ('Savannah_Case',-2560,-1325,1056,0,0,100),
        ('Savannah_Threshold',-1565,-1180,1056,0,0,100),
        ('Origins_Passage',-1595,880,1056,0,0,100),
        ('Origins_Case',-2605,1160,1056,0,0,100),
        ('Flight_North',2370,1270,1056,410,1110,110),
        ('Flight_Case',2350,220,1056,0,0,120),
        ('Flight_South',2370,-1250,1056,0,0,110),
        ('Staff_North',2300,1810,DECK_UNDERSIDE,225,560,9),
        ('Staff_Centre',3400,30,DECK_UNDERSIDE,0,0,0),
        ('Staff_South',2320,-2140,DECK_UNDERSIDE,0,0,0),
        ('Upper_Study',-2100,2350,1056,280,720,25),
        ('Upper_Study_Vitrines',-3460,2515,1056,0,0,32),
        ('Upper_Crosslink',-2580,-212,1056,210,710,29),
        ('Upper_West_Savannah',-4350,-1210,1056,0,0,38),
        ('Upper_West_South',-4130,-2440,1056,260,745,24),
        ('Upper_East_North',3440,1670,1056,0,0,22),
        ('Upper_East_Flight_Case',3420,850,1056,0,0,29),
        ('Upper_East_South',3440,-1690,1056,0,0,34),
        ('Upper_Front',-650,-2440,1056,245,750,22),
        ('Upper_Front_East',850,-2508,1056,0,0,28),
    ):
        ceiling_lamp(name+'_Ceiling_Fixture',x,y,ceil,power,radius,drop)
    for name,p in upper_hide_candidates():
        mark('Hide_Alt_'+name,p,'Prototype.SmallBone.HideCandidate','Prototype.Room.UpperGallery')
    for i,(x,y) in enumerate(PUBLIC_RING[:-1]):
        mark(f'Public_Ring_{i:02d}',(x,y,12),'Prototype.Tyranno.PublicPatrol')
    for i,(x,y) in enumerate(WEST_LINK):
        mark(f'West_Link_{i:02d}',(x,y,12),'Prototype.Tyranno.PublicShortcut')
    model_ids=[item['mesh'] for item in exhibits]
    assert len(model_ids)==len(set(model_ids)),model_ids
    return dict(parts=parts,lights=lights,signs=signs,marks=marks,arch_frames=arch_frames,deck=deck,
                relief_faces=relief_faces,exhibits=exhibits,amenities=amenities,fixtures=fixtures)
