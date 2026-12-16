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
            for j in range(9):
                a=start+j*pi/16
                pts.append((cx+.18*cos(a),cz+.19*sin(a)))
        return pts

    def relief_inlay():
        # Cover the frame opening with a small overlap beneath the inner bevel.
        plate('Recessed field',[(.80*x,.80*z) for x,z in panel_outline()],-.5,.5,'FanGlass')

    def relief_frame():
        outline=panel_outline()
        # A closed profile keeps the reveal continuous from both sides of a doorway.
        front=[(.998,0),(.988,.23),(.953,.41),(.918,.42),(.890,.31),(.868,.17),
               (.838,.16),(.814,.26),(.79,.44),(.763,.48),(.732,.39),(.707,.21),(.699,0)]
        profile=front+[(s,-y) for s,y in reversed(front[1:-1])]
        n=len(outline)
        verts=[(s*x,y,s*z) for s,y in profile for x,z in outline]
        faces=[]
        for j in range(len(profile)):
            k=(j+1)%len(profile)
            for i in range(n):
                q=(i+1)%n
                faces.append((j*n+i,j*n+q,k*n+q,k*n+i))
        data=mesh('Rounded double moulding',verts,faces,'Limestone',True).data
        data.materials.append(materials['Reveal'])
        for face in data.polygons:
            if face.index//n in (5,len(profile)-6):
                face.material_index=1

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

    def outcrop():
        # Broad bedding planes with a broken, offset crown. Origin stays at the bounds centre.
        n=11
        verts=[]
        faces=[]
        for z,r,dx,dy in ((-.5,.43,0,0),(-.3,.5,-.02,0),(.08,.46,.01,.02),
                          (.15,.42,0,.01),(.33,.37,-.025,.04),(.46,.24,-.07,.02)):
            for i in range(n):
                a=tau*i/n+.08*sin(i*3.7+z)
                radius=r*(.96+.07*sin(i*4.7)+.07*cos(i*2.2+z*3))
                verts.append((dx+radius*cos(a),dy+radius*sin(a),z if z==-.5 else z+.045*sin(i*2.3+z)))
        for i in range(len(verts)-n):
            j=i-i%n+(i+1)%n
            faces.extend(((i,j,i+n),(i+n,j,j+n)))
        faces.extend((tuple(reversed(range(n))),tuple(range(len(verts)-n,len(verts)))))
        mesh('Weathered limestone',verts,faces,'StoneGrey')

    def foliage():
        # Fold each blade along a central rib and curl the older, outer leaves down.
        for i in range(21):
            angle=i*2.4
            reach=.49-.016*i
            lift=.41+.028*i
            verts=[]
            faces=[]
            for j in range(9):
                t=j/8
                width=.003+(.085-.0015*i)*sin(pi*t)**.78
                a=angle+.26*t
                r=reach*(.1+.90*t)
                z=lift*t+(.9-.035*i)*t*(1-t)-.5
                for side,h in ((-1,0),(0,.47),(1,0),(0,.26)):
                    verts.append((r*cos(a)-side*width*sin(a),r*sin(a)+side*width*cos(a),z+h*width))
                if j:
                    for k in range(4):
                        a0=(j-1)*4+k
                        a1=(j-1)*4+(k+1)%4
                        faces.append((a0,a1,a1+4,a0+4))
            faces.extend(((0,3,2,1),(32,33,34,35)))
            mesh('Curved leaf',verts,faces,'Copper')

    return {'ReliefFrame':relief_frame,'ReliefInlay':relief_inlay,'Fanlight':fanlight,'FlutedPier':fluted_pier,
            'ShellCrest':shell_crest,'Outcrop':outcrop,'Foliage':foliage}
