"""Sectioned stone mouldings and decorative museum wall modules."""
import math

import bpy
import bmesh


def modules(materials):
    sin,cos,pi,tau=math.sin,math.cos,math.pi,math.tau

    def mesh(name, vertices, faces, color, smooth=False):
        data=bpy.data.meshes.new(name)
        data.from_pydata(vertices,[],faces)
        data.update()
        data.materials.append(materials[color])
        if smooth:
            for f in data.polygons:
                f.use_smooth=True
        bm=bmesh.new()
        bm.from_mesh(data)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        bm.to_mesh(data)
        bm.free()
        obj=bpy.data.objects.new(name,data)
        bpy.context.collection.objects.link(obj)
        return obj

    def plate(name, outline, back, front, color):
        n=len(outline)
        verts=[(x,y,z) for y in (back,front) for x,z in outline]
        faces=[tuple(reversed(range(n))),tuple(range(n,n*2))]
        faces.extend((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))
        mesh(name,verts,faces,color)

    def loops(name, contours, color, smooth=False):
        n=len(contours[0])
        verts=[p for row in contours for p in row]
        faces=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i)
               for j in range(len(contours)-1) for i in range(n)]
        mesh(name,verts,faces,color,smooth)

    def panel_outline():
        pts=[]
        for cx,cz,start in ((.32,-.31,-pi/2),(.32,.24,0),(-.32,.24,pi/2),(-.32,-.31,pi)):
            for j in range(6):
                a=start+j*pi/10
                lift=.065*sin(2*a) if cz>0 else 0.
                pts.append((cx+.18*cos(a),cz+.19*sin(a)+lift))
        return pts

    def relief_frame():
        outline=panel_outline()
        # Back lip, convex torus, shadow gap, concave reveal and bevel into the panel.
        sections=[
            [(.995,-.47),(.998,-.22),(.988,.02),(.968,.23),(.944,.31),(.918,.27),(.896,.08)],
            [(.897,.069),(.850,.045),(.823,.14)],
            [(.827,.138),(.812,.32),(.790,.47),(.764,.48),(.743,.36),(.718,.13),(.699,-.12)]
        ]
        for i,segment in enumerate(sections):
            loops('Convex and concave frame', [[(x*s,y,z*s) for x,z in outline] for s,y in segment],
                  ('Limestone','Reveal','Limestone')[i],True)

    def fanlight():
        n=32
        shape=[(.50*cos(pi*i/n),-.495+.987*sin(pi*i/n)) for i in range(n+1)]
        def arc(s,depth):
            return [(x*s,depth,(z+.495)*s-.495) for x,z in shape]
        for index,(a,b,color) in enumerate(((.998,.92,'Limestone'),(.918,.842,'Reveal'),
                                             (.84,.76,'Limestone'))):
            rings=[arc(a,-.24+index*.02),arc(a-.027,.25+index*.05),arc((a+b)/2,.40+index*.043),
                   arc(b,.31),arc(b,-.06)]
            verts=[p for ring in rings for p in ring]; span=n+1
            faces=[(j*span+i,j*span+i+1,(j+1)*span+i+1,(j+1)*span+i)
                   for j in range(len(rings)-1) for i in range(n)]
            mesh('Rounded archivolt',verts,faces,color,True)
        for i in range(6):
            lo=(i*pi/6)+.034; hi=((i+1)*pi/6)-.034
            outline=[(.365*cos(lo+(hi-lo)*j/7),-.45+.70*sin(lo+(hi-lo)*j/7)) for j in range(8)]
            outline.extend([(.098*cos(hi-(hi-lo)*j/6),-.45+.166*sin(hi-(hi-lo)*j/6)) for j in range(7)])
            plate('Recessed fanlight glass',outline,-.38,-.16,'FanGlass')
            a=hi+.034
            if i<5:
                dx,dz=.365*cos(a),.70*sin(a)
                points=[(.091*cos(a)-.010*sin(a),-.449+.165*sin(a)+.015*cos(a)),
                        (dx-.012*sin(a),-.449+dz+.015*cos(a)),
                        (dx+.012*sin(a),-.449+dz-.015*cos(a)),
                        (.091*cos(a)+.010*sin(a),-.449+.165*sin(a)-.015*cos(a))]
                plate('Stone fanlight spoke',points,-.21,.03,'Limestone')
        sill=[(-.499,-.495),(.499,-.495),(.474,-.41),(-.474,-.41)]
        plate('Outturned springer sill',sill,-.42,.42,'Limestone')
        plate('Carved fan hub',[(.119*cos(pi*i/12),-.407+.212*sin(pi*i/12)) for i in range(13)],
              -.18,.22,'Limestone')

    def fluted_pier():
        n=44
        courses=[
            (-.5,.50),(-.468,.50),(-.436,.455),(-.414,.447),(-.390,.46),
            (-.354,.47),(-.322,.454),(-.294,.408),(-.26,.382),
            (-.12,.38),(.20,.322),(.325,.308),(.351,.343),(.385,.389),
            (.415,.414),(.429,.471),(.468,.496),(.50,.487)
        ]
        contours=[]
        for z,r in courses:
            pts=[]
            # Subtle flutes fade before the base and cap.
            amount=.061 if -.26<=z<=.325 else 0.
            a=0.
            for i in range(n):
                a=tau*i/n
                g=1.-amount*(1+cos(11*a))
                pts.append((r*g*cos(a),.5*g*sin(a)*(r/.50),z))
            contours.append(pts)
        loops('Fluted shaft with torus and scotia base',contours,'Limestone',True)

    def shell_crest():
        n=48
        for leaf in (-1,0,1):
            wide=.19 if leaf else .215
            pts=[]
            for i in range(n):
                a=tau*i/n
                pts.append((leaf*.23+wide*cos(a),.30*sin(a)-abs(leaf)*.12))
            layers=[[(x*s,y*(1+.23*cos(tau*i/8)),z*s) for i,(x,z) in enumerate(pts)]
                    for s,y in ((1,-.41),(1,-.20),(.82,.19),(.57,.38),(.26,.47),(.05,.48))]
            loops('Ridged acanthus and shell crest',layers,'Limestone',True)

    return {'ReliefFrame':relief_frame,'Fanlight':fanlight,'FlutedPier':fluted_pier,'ShellCrest':shell_crest}
