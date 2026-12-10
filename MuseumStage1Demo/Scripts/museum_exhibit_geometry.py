"""Original low-poly natural-history and archaeology display models."""
import math
from functools import partial
from math import cos, sin, pi, tau

import bpy
import bmesh
from mathutils import Vector


def collection(mats):
    def surface(name, verts, faces, colors=('Bone',), slots=(), smooth=False):
        data=bpy.data.meshes.new(name)
        data.from_pydata(verts,[],faces)
        data.update()
        for color in colors:
            data.materials.append(mats[color])
        for f in data.polygons:
            f.material_index=slots[f.index] if f.index<len(slots) else 0
            f.use_smooth=smooth
        bm=bmesh.new()
        bm.from_mesh(data)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        bm.to_mesh(data)
        bm.free()
        obj=bpy.data.objects.new(name,data)
        bpy.context.collection.objects.link(obj)
        return obj

    def loft(name, rings, colors=('Bone',), bands=(), smooth=False, cap=True):
        n=len(rings[0])
        m=len(rings)
        faces=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i)
               for j in range(m-1) for i in range(n)]
        slots=[(bands[j] if j<len(bands) else 0) for j in range(m-1) for _ in range(n)]
        if cap:
            faces.extend([tuple(reversed(range(n))),tuple(range((m-1)*n,m*n))])
        return surface(name,[v for ring in rings for v in ring],faces,colors,slots,smooth)

    def tube(name, points, radii, color, n=9, flat=1., smooth=True):
        pts=list(map(Vector,points))
        rings=[]
        for i,point in enumerate(pts):
            tangent=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
            axis=tangent.cross(Vector((0,0,1)))
            if axis.length_squared<.001:
                axis=tangent.cross(Vector((1,0,0)))
            axis.normalize()
            up=tangent.cross(axis)
            rings.append([point+radii[i]*(axis*cos(j*tau/n)+up*sin(j*tau/n)*flat) for j in range(n)])
        return loft(name,rings,(color,),smooth=smooth)

    def profile(name, outline, colors, bands=(), n=16, oval=1., shift=0., textured=False):
        rings=[]
        for i,(radius,z) in enumerate(outline):
            rings.append([(shift*z+radius*cos(a*tau/n),oval*radius*sin(a*tau/n),z+
                           ((.006*sin(a*2.9+i*.9)) if textured else 0)) for a in range(n)])
        return loft(name,rings,colors,bands,smooth=True)

    def chipped(name, outline, height, colors=('Matrix','Flint','Band'), phase=0, offset=(0,0,0)):
        ox,oy,oz=offset
        rings=[[(ox+x*s,oy+y*s,oz+h+(.009*sin(i*5+phase) if h>0 else 0))
                for i,(x,y) in enumerate(outline)] for s,h in ((.86,0),(1,height*.47),(.84,height))]
        n=len(outline)
        obj=loft(name,rings,colors)
        for f in obj.data.polygons:
            f.material_index=(1+(f.index+phase)%2 if (f.index+phase)%7 in (0,1) else 0)%len(colors)
        return obj

    def stone_base(name,w,d,h,color='Matrix',phase=0):
        return chipped(name,[(-w*.48,-d*.38),(-w*.28,-d*.51),(w*.31,-d*.49),(w*.50,-d*.20),
            (w*.44,d*.37),(w*.18,d*.50),(-w*.47,d*.46),(-w*.52,d*.12)],h,
            (color,'Ochre','Flint'),phase)

    def ceramic(name, outline, main='Clay', handle='none', phase=0, oval=1.):
        # Exterior, real rim, and an interior clay wall, with the vessel floor sealed.
        h=outline[-1][1]
        r=outline[-1][0]
        rings=list(outline)+[(r*.79,h+.005),(r*.71,h-.045),
                            (max(r*.56,.028),max(h*.37,.045)),(.025,max(h*.25,.034))]
        bands=[1 if i in (1+phase%2,len(outline)-3) else 2 if i==len(outline)-2 else 0
               for i in range(len(rings)-1)]
        profile(name,rings,(main,'Band','Shell'),bands,n=16+4*(phase%2),oval=oval)
        if handle in ('one','pair','wide'):
            for side in ((1,) if handle=='one' else (-1,1)):
                bulge=max(x for x,_ in outline)
                pts=[(side*bulge*.54,0,h*.84),(side*bulge*1.15,0,h*.97),
                     (side*bulge*1.46,0,h*.78),(side*bulge*1.47,0,h*.62),
                     (side*bulge*.97,0,h*.49)]
                tube(name+' strap',pts,[.021,.023,.026,.023,.021],main,n=6,flat=1.62)
        if handle=='spout':
            pts=[(r*.58,0,h*.69),(r*1.05,0,h*.75),(r*1.41,0,h*.81)]
            tube(name+' lip',pts,[.042,.037,.026],main,n=7)
        if handle=='lid':
            profile(name+' lid',[(r*.99,h+.003),(r*.94,h+.031),(r*.68,h+.055),
                                 (.038,h+.075),(.035,h+.11),(.021,h+.135)],
                    (main,'Band'),[0,1,0,0,0])
        if handle=='pierced':
            # Only an early-rim fragment survives, with chipped and incised surfaces.
            tube('incised shoulder',[(-.112,.10,h*.35),(-.06,.14,h*.46),(0,.15,h*.43),
                 (.06,.14,h*.47),(.107,.10,h*.36)],[.006]*5,'Shell',n=5)

    ceramics={
        'Hydria':('Clay','pair',[(.10,0),(.115,.06),(.19,.16),(.22,.31),(.18,.44),(.081,.51),(.083,.60),(.13,.64)]),
        'SpoutedLamp':('Ochre','spout',[(.085,0),(.13,.018),(.20,.07),(.223,.115),(.184,.158),(.073,.172)]),
        'Kylix':('Band','wide',[(.105,0),(.12,.025),(.045,.055),(.038,.16),(.116,.195),(.204,.27),(.236,.31)]),
        'PerfumeFlask':('Ochre','none',[(.064,0),(.078,.038),(.111,.11),(.106,.29),(.073,.34),(.039,.39),(.059,.435)]),
        'IncisedBowl':('Flint','pierced',[(.077,0),(.107,.018),(.148,.051),(.192,.094),(.216,.161),(.212,.19)]),
        'LiddedPyxis':('Shell','lid',[(.105,0),(.135,.028),(.14,.055),(.137,.169),(.151,.188)]),
        'OilJug':('Clay','one',[(.083,0),(.143,.06),(.17,.17),(.151,.311),(.075,.39),(.076,.48),(.113,.51)]),
        'Amphora':('Band','pair',[(.043,0),(.071,.055),(.142,.14),(.179,.27),(.17,.408),(.082,.503),(.088,.626)]),
        'StoragePithos':('Clay','none',[(.105,0),(.142,.055),(.208,.13),(.25,.29),(.238,.405),(.173,.493),(.19,.528)]),
        'FootedBeaker':('Ochre','none',[(.078,0),(.105,.032),(.062,.065),(.064,.128),(.124,.196),(.152,.315),(.169,.331)]),
        'CombJar':('Shell','pierced',[(.081,0),(.115,.024),(.145,.101),(.153,.206),(.128,.273),(.115,.30),(.123,.335)]),
        'PaintedCup':('Band','one',[(.073,0),(.085,.041),(.107,.072),(.128,.161),(.157,.193),(.151,.211)]),
        'NarrowUrn':('Clay','lid',[(.077,0),(.101,.036),(.127,.13),(.143,.24),(.12,.342),(.092,.391)]),
        'BronzeBowl':('Copper','none',[(.079,0),(.10,.022),(.136,.051),(.179,.102),(.208,.143),(.214,.162)]),
    }

    def shell_valve(name, ribs, width, length, height, fan=False, color='Shell', tilt=0.):
        # Radial ribs continue onto a scalloped lip and return under the valve.
        n=72
        outline=[]
        for i in range(n):
            a=tau*i/n
            outline.append((width*cos(a)*(1+.16*sin(a)),
                            length*sin(a)*(1.+(.25*cos(a) if fan else .04*cos(2*a)))))
        levels=(.045,.12,.25,.38,.52,.66,.79,.91,1,.96,.73,.30)
        rings=[]
        for j,t in enumerate(levels):
            ring=[]
            for i,(x,y) in enumerate(outline):
                a=tau*i/n
                rib=cos(a*ribs)+.31*cos(a*(ribs+4))
                rise=height*(1-t**1.52)+.013+.036*t*rib
                if j>8:
                    rise=.011+.036*(1-t)
                ring.append((t*x,t*y+.16*(1-t),max(.009,rise+t*x*tilt)))
            rings.append(ring)
        loft(name,rings,(color,'Bone','Ivory'),[0,0,0,0,1,0,0,2,1,1,1],True)

    def ammonite():
        pts=[]; radii=[]
        for i in range(136):
            t=i/135
            a=t*2.42*tau-1.65
            r=.024+.635*t**2.12
            rib=.016*(.5+.5*cos(t*72*pi))
            pts.append((r*cos(a),r*sin(a),.11+.11*t))
            radii.append(.032+.166*t**2+rib)
        tube('Ribbed ammonite whorls',pts,radii,'Shell',n=10,flat=.71)
        stone_base('Ammonite shale matrix',1.53,1.35,.09,'Flint')

    def nautiloid():
        # Dark lines trace the chambers within a sectioned shell.
        rings=[]
        n=70
        t_values=(.25,.31,.66,.85,.97,1.0)
        for t in t_values:
            rings.append([(t*(.45+.08*sin(a)) * cos(a),t*(.425+.07*cos(a))*sin(a),
                .023+.05*(1-t)) for a in (tau*i/n for i in range(n))])
        loft('Polished shell section',rings,('Shell','Ochre','Bone'),[1,1,0,1,2],True)
        prev=None
        for i in range(102):
            t=i/101
            a=t*2.20*tau-1.8
            pos=((.024+.39*t*t)*cos(a),(.021+.36*t*t)*sin(a),.075-.008*t)
            if i%7==0 and prev:
                ux,uy=cos(a+.82),sin(a+.82)
                tube('Shell chamber',[pos,(pos[0]+ux*.038,pos[1]+uy*.037,.080),
                    (pos[0]+ux*(.034+t*.071),pos[1]+uy*(.034+t*.071),.071)],[.011,.009,.007],'Band',7,.85)
            prev=pos
        tube('Nautiloid coil', [((.02+.385*(i/85)**2)*cos(i/85*2.2*tau-1.8),
            (.02+.358*(i/85)**2)*sin(i/85*2.2*tau-1.8),.080) for i in range(86)],
            [.009+.008*i/85 for i in range(86)],'Band',7)

    def gastropod():
        pts=[]; radii=[]
        for i in range(95):
            t=i/94
            a=t*3.22*tau
            r=.021+.28*t**1.43
            pts.append((r*cos(a),r*sin(a),.098+.33*(1-t)**1.43))
            radii.append(.018+.105*t**1.67+.009*cos(t*41*pi))
        tube('Whorled gastropod',pts,radii,'Ochre',n=10,flat=.86)

    def trilobite():
        stone_base('Trilobite matrix',.65,.76,.058,'Flint',3)
        for i in range(12):
            t=i/11
            y=-.28+.55*t
            w=.093+.145*sin(pi*(.10+.83*t))
            height=.059+.045*sin(pi*t)
            tube('Pleural segment',[(-w,y-.009,.075),(-w*.5,y,.096),(0,y,height+.045),
                 (w*.51,y,.098),(w,y-.009,.075)], [.018,.025,.032,.025,.016],'Shell',7,.74)
        tube('Cephalon',[(-.164,-.29,.08),(-.087,-.337,.119),(0,-.343,.141),(.086,-.337,.119),(.165,-.29,.08)],
             [.021,.049,.062,.049,.021],'Bone',8)
        for x in (-.087,.087):
            tube('Compound eye',[(x,-.327,.150),(x*1.16,-.298,.162),(x*1.24,-.261,.142)],
                 [.014,.019,.009],'Band',7)

    def crinoid():
        stone_base('Crinoid limestone',.74,.85,.07,'Matrix',4)
        tube('Crinoid stalk',[(-.19,-.37,.101),(-.15,-.22,.11),(-.07,-.06,.117),(0,.10,.10)],
             [.020,.022,.025,.030],'Ochre',8)
        for i in range(9):
            a=(i-4)*.39
            pts=[(0,.09,.103),(sin(a)*.095,.13+cos(a)*.08,.131),
                 (sin(a)*.22,.11+cos(a)*.20,.102),(sin(a+.33)*.30,.10+cos(a+.33)*.27,.092)]
            tube('Branching crinoid arm',pts,[.020,.017,.014,.006],'Shell',7)

    def fern():
        stone_base('Fern shale slab',.79,.86,.069,'Flint',5)
        tube('Fern rachis',[(-.18,-.35,.09),(-.08,-.15,.093),(0,.03,.09),(.14,.24,.09),(.245,.36,.087)],
             [.021,.017,.012,.008,.003],'Ochre',7)
        verts=[];faces=[]
        for i in range(12):
            t=i/12
            x=-.155+t*.36; y=-.30+t*.62
            s=.18*(.34+.66*sin(pi*t))*(1-.48*t)
            for side in (-1,1):
                ix=len(verts)
                verts.extend([(x,y,.078),(x+s*side*.45,y+.018,.101),
                             (x+s*side,y+.078,.09),(x+s*side*.44,y+.084,.091)])
                faces.append(tuple(range(ix,ix+4)))
        surface('Fern pinnae',verts,faces,('Shell',),smooth=True)

    tool_shapes={
        'Handaxe':([(-.135,-.20),(-.185,-.08),(-.126,.072),(-.029,.279),(.024,.307),(.149,.012),
                    (.16,-.083),(.091,-.214),(-.029,-.222)],.10,'Flint'),
        'EndScraper':([(-.14,-.11),(-.17,.014),(-.115,.14),(-.025,.185),(.104,.171),(.148,.078),
                       (.111,-.018),(.085,-.155),(-.037,-.18)],.066,'Bone'),
        'ObsidianBlade':([(-.072,-.25),(-.09,-.12),(-.047,.11),(.012,.273),(.057,.21),(.061,-.055),
                         (.042,-.245),(-.018,-.285)],.062,'Flint'),
        'Burin':([(-.092,-.165),(-.108,.045),(-.020,.22),(.035,.18),(.152,.125),(.113,.02),
                   (.044,-.163),(-.019,-.202)],.082,'Ochre'),
        'SpearPoint':([(-.055,-.19),(-.068,-.096),(-.105,-.058),(-.069,.085),(0,.297),(.074,.078),
                       (.096,-.049),(.048,-.092),(.066,-.194)],.053,'Bone'),
        'GroundAdze':([(-.112,-.248),(-.125,-.13),(-.083,.233),(.071,.253),(.136,.178),(.108,-.235)],
                     .094,'Copper'),
        'BladeCore':([(-.136,-.109),(-.187,.034),(-.10,.159),(.07,.18),(.163,.081),(.109,-.127),(-.014,-.174)],
                     .22,'Flint'),
        'ObsidianMicrolith':([(-.105,-.133),(-.13,-.005),(-.034,.126),(.116,.181),(.102,.06),(.02,-.112)],
                             .064,'Matrix'),
        'BoneAwl':([(-.092,-.237),(-.098,-.106),(-.042,.122),(-.005,.293),(.037,.084),(.068,-.173),(.017,-.244)],
                    .054,'Ivory'),
        'StoneCelt':([(-.111,-.203),(-.149,-.115),(-.084,.211),(.087,.238),(.134,.11),(.103,-.176)],
                    .115,'StoneGrey'),
    }

    def lithic(name, outline, depth, color):
        verts=[(x,y,.024+.009*sin(i*2.4)) for i,(x,y) in enumerate(outline)]
        faces=[]
        for i,(x,y) in enumerate(outline):
            verts.append((x*.59,y*.61,depth*(.72+.15*cos(i*3.02))))
        n=len(outline); verts.extend([(-.025,0.,depth),(.022,.031,.004)])
        for i in range(n):
            j=(i+1)%n
            faces.extend([(i,j,n+i),(j,n+j,n+i),(n+i,n+j,2*n),(j,i,2*n+1)])
        surface(name,verts,faces,(color,'Shell','Matrix'),[(1 if i%13==7 else 2 if i%7==1 else 0)
                    for i in range(len(faces))])

    def tracks(kind):
        stone_base(kind+' cast',.86,.64,.077,'Ochre' if kind=='HoofTrack' else 'StoneGrey',7)
        if kind=='ThreeToeTrack':
            shapes=[[(0,-.22),(-.11,-.14),(-.08,-.01),(-.24,.14),(-.22,.20),(-.058,.064),
                (-.009,.253),(.032,.267),(.065,.061),(.248,.171),(.258,.122),(.10,-.048),(.097,-.153)]]
        elif kind=='HoofTrack':
            shapes=[[(s*.017,-.19),(s*.124,-.16),(s*.173,-.023),(s*.142,.19),(s*.064,.202),(s*.017,.153)]
                    for s in (-1,1)]
        else:
            shapes=[[(-.15,-.151),(-.094,-.071),(-.013,-.087),(.065,-.055),(.145,-.107),
                     (.159,-.186),(.071,-.212),(-.113,-.209)]]
            for i,x in enumerate((-.19,-.074,.073,.182)):
                y=.091+.024*(1-abs(x)*5)
                shapes.append([(x-.046,y-.059),(x-.055,y+.018),(x-.017,y+.076),
                    (x+.036,y+.065),(x+.050,y+.002),(x+.031,y-.053)])
        for outline in shapes:
            chipped('Track cast edge',outline,.026,('Band','Flint'),2,offset=(0,0,.078))

    def tooth(name, height, curve, base, color):
        pts=[(-curve*.16,0,.06),(-curve*.09,0,height*.27),(0,0,height*.55),
             (curve*.38,0,height*.82),(curve,0,height)]
        tube(name,pts,[base,base*.99,base*.71,base*.37,.004],color,n=9,flat=.68)
        tube(name+' root',[(-curve*.25,.003,0),pts[0]],[base*.65,base*.96],'Bone',n=8,flat=.71)

    def horn(name, spiral=False):
        pts=[]
        for j in range(26):
            t=j/25
            a=(.37+1.53*t)*pi if spiral else t*1.14
            pts.append((.37*cos(a)-.17 if spiral else -.28+.6*t,
                .16*sin(a)+.093*sin(t*t*2.4),.14+.25*t if spiral else .115+.35*t*t))
        tube(name,pts,[.102*(1-i/26)**1.23*(1+.14*sin(i*2.1))+.001 for i in range(26)],
             'Bone' if spiral else 'Ochre',n=10,flat=.84)

    def jaw():
        pts=[(-.38,-.12,.10),(-.29,-.035,.12),(-.03,0,.112),
             (.23,-.035,.083),(.37,-.15,.077)]
        tube('Mandible fragment',pts,[.036,.076,.088,.060,.034],'Bone',n=9,flat=.67)
        for i,x in enumerate((-.24,-.15,-.054,.048,.14,.22)):
            tube('Embedded tooth',[(x,-.034,.125),(x+.016,-.005,.207-.007*i),
                  (x+.027,.007,.237-.011*i)],[.037,.027,.010],'Ivory',n=7)

    def egg(name, broken=False, width=.19, height=.37):
        n=23
        rings=[]
        for i in range(13 if not broken else 9):
            t=(i+.025)/12.05
            r=max(.006,width*sin(pi*t)**.72*(1.15-.37*t))
            rings.append([(r*cos(a)*(1+.028*sin(a*5+i)),r*sin(a)*.86,
                t*height+(.037*sin(a*4) if broken and i==8 else 0)) for a in (tau*j/n for j in range(n))])
        if broken:
            rim=rings[-1]
            rings.extend([[(x*.87,y*.87,z-.007) for x,y,z in rim],
                          [(x*.65,y*.65,z*.44+.015) for x,y,z in rim],
                          [(x*.24,y*.24,.068) for x,y,z in rim]])
        loft(name,rings,('Shell','Ivory','Ochre'),[2,0,0,0,0,0,0,1,2,0,2],True)
        if broken:
            chipped('Broken eggshell flake',[(.15,-.12),(.23,-.15),(.25,-.04),(.199,-.025)],
                    .034,('Ivory','Shell'),8)

    def nest():
        stone_base('Nest matrix',.90,.68,.064,'Matrix',4)
        for i,(ox,oy,scale,angle) in enumerate(((-.22,.063,.81,-.36),(.061,.112,.87,.23),(.21,-.125,.70,.53))):
            existing=set(bpy.context.scene.objects)
            egg(f'Nest egg {i+1}',width=.144,height=.297)
            for obj in set(bpy.context.scene.objects)-existing:
                obj.scale=(scale,scale,scale)
                obj.location=(ox,oy,.069)
                obj.rotation_euler[1]=angle
        for i in range(18):
            a=i*tau/18
            d=.4+.045*sin(i*2.3)
            tube('Nest mineral ribs',[(d*cos(a),d*.74*sin(a),.085),
                  ((d-.082)*cos(a-.11),(d-.082)*.74*sin(a-.11),.11)],
                 [.023,.010],'Ochre',6)

    def feather_imprint(name, single=True):
        stone_base('Feather shale',.76,.72,.059,'Matrix',5 if single else 4)
        for k in range(1 if single else 3):
            off=(-.19+k*.18) if not single else 0.
            verts=[];faces=[];slots=[]
            for i in range(17):
                t=i/16
                x=off+.11*t*t
                y=-.30+.61*t-k*.05
                w=(.126 if single else .082)*sin(pi*t)**.7
                verts.extend([(x-w*.9,y-.024,.062),(x,y,.084),(x+w,y-.038,.068)])
                if i:
                    for side in (0,1):
                        k0=(i-1)*3+side
                        faces.append((k0,k0+1,k0+4,k0+3))
                        slots.append(int((i+side)%4==0))
            surface(name,verts,faces,('Ochre','Shell'),slots)
            tube('Feather shaft',[(off,-.31,.083),(off+.012,-.12,.086),
                (off+.048,.145-k*.05,.088),(off+.113,.315-k*.05,.081)],[.012,.011,.008,.002],'Ivory',7)

    def wing_joint():
        for name, pts, radius in (
            ('Radius',[(-.26,-.23,.046),(-.154,-.132,.094),(.076,.066,.109),(.27,.145,.077)],.038),
            ('Ulna',[(-.24,-.166,.053),(-.19,-.03,.125),(-.015,.14,.148),(.22,.211,.098)],.067),
            ('Hinge',[(-.275,-.249,.066),(-.283,-.183,.092),(-.216,-.133,.123)],.066)):
            tube(name,pts,[radius*1.07,radius*.78,*([radius*.69] if len(pts)==4 else []),radius], 'Ivory',10)

    def wing_tip():
        pts=[(-.22,-.44,.043),(-.10,-.29,.071),(.038,-.096,.101),(.02,.21,.097),(.12,.42,.045)]
        tube('Distal wing phalanx',pts,[.049,.037,.052,.027,.009],'Bone',11)
        tube('Supporting splint',[(-.19,-.26,.04),(-.12,.062,.025),(.04,.22,.034)],[.011,.011,.011],'Band',7)

    def mineral(name, kind):
        stone_base(name+' matrix',.56,.48,.086,'Matrix',6)
        if kind=='SeptarianNodule':
            for i in range(9):
                a=tau*i/9
                tube('Mineral vein',[(.019,0,.174),(.13*cos(a+.16),.13*sin(a+.16),.143),
                    (.254*cos(a),.21*sin(a),.086)],[.017,.014,.006],'Ochre',5)
                outline=[(.047*cos(a),.047*sin(a)),(.221*cos(a-.13),.197*sin(a-.13)),
                         (.222*cos(a+.26),.199*sin(a+.26))]
                chipped('Angular nodule septum',outline,.122,('StoneGrey','Flint'),i,offset=(0,0,.045))
        elif kind=='QuartzCluster':
            for i,(x,y,h,r) in enumerate(((-.14,-.06,.24,.085),(.014,-.04,.39,.094),(.11,.074,.27,.075),
                    (-.082,.135,.23,.065),(.174,-.09,.15,.051))):
                rings=[[(x+c+t*r*cos(a),y+t*r*sin(a),z) for a in (tau*j/6 for j in range(6))]
                    for c,t,z in ((0,1,.063),(.033,.89,h-.04),(.052,.03,h))]
                loft('Quartz termination',rings,('Ivory','Shell','StoneGrey'),[0,1])
        else:
            for i in range(7):
                r=.235-i*.022
                a=tau*i/9
                profile('Banded agate',[(r*.87,.082+i*.015),(r,.091+i*.015),(r*.94,.102+i*.015)],
                    (('Ochre','Shell','Copper')[i%3],),n=11,oval=.79,shift=.17,textured=True)

    recipes={name:partial(ceramic,name,outline,main,handle,i) for i,(name,(main,handle,outline)) in
             enumerate(ceramics.items())}
    recipes.update({name:partial(lithic,name,*args) for name,args in tool_shapes.items()})
    recipes.update({
        'GiantScallop': partial(shell_valve,'Scallop valve',17,.49,.37,.21,True),
        'RibbedClam': partial(shell_valve,'Clam valve',23,.36,.24,.132,False,'Ochre',.10),
        'Brachiopod': partial(shell_valve,'Brachiopod valve',14,.25,.19,.15,False,'Ivory',-.12),
        'RibbedAmmonite':ammonite,'NautiloidSection':nautiloid,'Gastropod':gastropod,
        'Trilobite':trilobite,'Crinoid':crinoid,'FernFossil':fern,
        'ThreeToeTrack':partial(tracks,'ThreeToeTrack'),'PawCast':partial(tracks,'PawCast'),
        'HoofTrack':partial(tracks,'HoofTrack'),
        'Canine':partial(tooth,'Canine',.36,.15,.061,'Ivory'),
        'SerratedTooth':partial(tooth,'Serrated tooth',.28,.095,.092,'Ochre'),
        'TuskSection':partial(tooth,'Tapered tusk',.355,.21,.07,'Shell'),
        'BovidHorn':partial(horn,'Bovid horn'),'SpiralHorn':partial(horn,'Spiral horn',True),
        'Mandible':jaw,'ShellBreak':partial(egg,'Cracked shell',True),
        'EggNest':nest,'OvoidEgg':partial(egg,'Elongated shell',False,.125,.41),
        'FeatherCarbon':partial(feather_imprint,'Carbon feather'),
        'FeatherFan':partial(feather_imprint,'Feather fan',False),
        'WingJoint':wing_joint,'WingPhalanx':wing_tip,
        'SeptarianNodule':partial(mineral,'Septarian nodule','SeptarianNodule'),
        'QuartzCluster':partial(mineral,'Quartz cluster','QuartzCluster'),
        'BandedAgate':partial(mineral,'Banded agate','BandedAgate'),
    })
    return recipes
