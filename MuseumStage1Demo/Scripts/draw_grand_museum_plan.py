"""Draw the actual layout and route tests as a readable two-floor review image."""
from pathlib import Path
import math
import sys

from PIL import Image, ImageDraw, ImageFont

from grand_museum_layout import BONE_SPOTS, BOUNDS, DEMO_BONE, DEMO_RETURN, ENTRY_MID, EXHIBIT, PLAYER, PUBLIC_RING, REFUGES, ROOMS, SCRAPE_ENTRY, SHORTCUT, STAIRS, UPPER_SPECIMEN_TABLES, layout, stair_end, stair_rect, upper_hide_candidates

plan = layout()
out = Path(sys.argv[1])
out.parent.mkdir(parents=True, exist_ok=True)
im = Image.new('RGB',(1944,1106),'#111a20')
d = ImageDraw.Draw(im)
windows = Path('C:/Windows/Fonts')


def font(size,bold=False):
    return ImageFont.truetype(str(windows/('malgunbd.ttf' if bold else 'malgun.ttf')),size)


def label(x,y,value,size=21,color='#eef1e9',anchor='mm',bold=False):
    d.text((x,y),value,font=font(size,bold),fill=color,anchor=anchor)


label(52,46,'자연사 박물관 · 발표용 로비',41,anchor='la',bold=True)
label(55,109,'86 × 60 m    /    2개 층    /    북쪽  ↑',20,'#9eb2ba',anchor='la')
label(1200,111,'STAGE 01   ·   공간 및 추격 동선 검토',17,'#9eb2ba',anchor='la')

SCALE=.095
OFFSET=(55,1015)
Y0=219


def xy(p,f=0):
    return OFFSET[f]+(p[0]-BOUNDS[0])*SCALE, Y0+(3000-p[1])*SCALE


def rect(bounds,f,color,outline=None):
    x0,x1,y0,y1=bounds
    a,b=xy((x0,y1),f),xy((x1,y0),f)
    d.rectangle((a,b),fill=color,outline=outline)


def dot(p,f,fill,r=5):
    x,y=xy(p,f)
    d.ellipse((x-r,y-r,x+r,y+r),fill=fill)


def place(p,f,text,size=20,color='#eef1e9',bold=True):
    label(*xy(p,f),text,size,color,bold=bold)


def line(path,f,color,weight=4,dashed=False):
    points=[xy(p,f) for p in path]
    for a,b in zip(points,points[1:]):
        total=math.dist(a,b)
        if total<1:
            continue
        ux,uy=(b[0]-a[0])/total,(b[1]-a[1])/total
        for at in range(0,math.ceil(total),18 if dashed else math.ceil(total)):
            stop=min(at+(11 if dashed else total),total)
            d.line((a[0]+ux*at,a[1]+uy*at,b[0] if stop==total else a[0]+ux*stop,
                b[1] if stop==total else a[1]+uy*stop),fill=color,width=weight)
    a,b=points[-2:]
    theta=math.atan2(b[1]-a[1],b[0]-a[0])
    wings=[(b[0]+13*math.cos(theta+s*2.52),b[1]+13*math.sin(theta+s*2.52)) for s in (-1,1)]
    d.polygon([b,*wings],fill=color)


for f in (0,1):
    label(OFFSET[f],174,'1F   전시실과 추격 동선' if f==0 else '2F   관람 회랑과 교차 통로',26,
        '#f0dfbc',anchor='la',bold=True)
    rect(BOUNDS,f,'#283742' if f==0 else '#172530','#9db2bc')

colors={title:color for title,_,color in ROOMS}
for title,bounds,color in ROOMS[3:]:
    rect(bounds,0,color)
for title,points in REFUGES:
    d.polygon([xy(p) for p in points],fill=colors[title])

for rect_ in ((3098,3752,-2320,2060),(1460,3098,1580,2060),(1460,3098,-2320,-1970)):
    rect(rect_,0,'#272a2f','#505754')
for rect_ in ((-749,-612,1644,1746),(612,749,1644,1746)):
    rect(rect_,0,'#b1bcb0')

for poly in plan['deck']['spans']:
    d.polygon([xy(p,1) for p in poly],fill='#566570')

wall_names=('Exterior','West_Nave','West_Outer','West_Passage','West_Front_Return','West_Back_Return',
    'South_West_','North_West_','South_East_','East_Nave','Staff_','Visitor_Doors')
for part in plan['parts']:
    if not part['solid'] or part['mesh']!='Cube' or part['r'][0] or part['r'][2]:
        continue
    x,y,z=part['p']
    w,l,h=part['size']
    if 0<z<310 and part['name'].startswith(wall_names) and h>140:
        yaw=math.radians(part['r'][1])
        c,s=math.cos(yaw),math.sin(yaw)
        d.polygon([xy((x+a*c-b*s,y+a*s+b*c)) for a,b in
            ((-w/2,-l/2),(w/2,-l/2),(w/2,l/2),(-w/2,l/2))],fill='#a2aaa0')
    if part['name'].startswith(('Tyranno_Exhibit','Closure')):
        rect((x-w/2,x+w/2,y-l/2,y+l/2),0,'#a99776')
    if part['name'].startswith(('Astronomy_Upper_Door','Art_Upper_Door')):
        rect((x-w/2,x+w/2,y-l/2,y+l/2),1,'#f7db9c')

for f in (0,1):
    rect(ENTRY_MID,f,'#838b87','#dcd8ca')
    for stair in STAIRS:
        _,(x,y),(dx,dy),n,t,w,_,_=stair
        end=stair_end(stair)
        rect(stair_rect(stair),f,'#838b87','#dcd8ca')
        for j in range(1,n,3):
            a,b=x+j*t*dx,y+j*t*dy
            u,v=-dy*w/2,dx*w/2
            d.line((*xy((a-u,b-v),f),*xy((a+u,b+v),f)),fill='#abb4ac',width=1)
        line([(x,y),end],f,'#ffe0aa',3)
    place((2550,2280),f,'뒤쪽 가로 계단',15,'#fff1c9')
    place((2840,-2650),f,'입구 ㄱ자 계단',15,'#fff1c9')

cyan='#78e2df'
amber='#f7aa6f'
line([(-1030,2500),(-1050,1410),(-1040,930),(-1880,930),(-2700,960),(-3440,960),
      (-3440,1540),(-2970,1880),(-2450,2220)],0,cyan,4,True)
line([(830,-1410),(1030,-1190),(1800,-1200),(1845,-1040),(1845,795),(1660,795),(1040,796)],0,cyan,4,True)
line([(-1290,-1180),(-2050,-1150),(-2308,-890),(-2308,-477),(-2308,435)],0,cyan,4,True)
line(PUBLIC_RING,0,amber,4)
line(SHORTCUT,0,amber,4,True)
dot(SCRAPE_ENTRY,0,'#ffb45e',5)
line([(2440,-2100),(-1275,-2030),(-1275,-235),(-3450,-235),(-3450,1880),
      (-2680,1960),(1200,1960),(1760,2420),(2020,2635)],1,cyan,4,True)
line([(-900,-1510),(1280,-1510),(1280,-970),(1280,1720),(3370,1720),(3420,920),(3420,-1510),
      (3280,-2110),(1960,-2110)],1,cyan,4,True)

for name,p,zone in BONE_SPOTS:
    dot(p,1 if p[2]>500 else 0,'#f2da8f',6)
for _,x,y,yaw,_,_ in UPPER_SPECIMEN_TABLES:
    width,depth=(62,103) if yaw % 180 else (103,62)
    rect((x-width,x+width,y-depth,y+depth),1,'#304952','#acd4d0')
for part in plan['parts']:
    if part['name'].endswith('_Glass_Lid'):
        x,y,z=part['p']
        w,l,_=part['size']
        rotation=math.radians(part['r'][1])
        c,s=math.cos(rotation),math.sin(rotation)
        points=[xy((x+a*c-b*s,y+a*s+b*c),int(z>500))
                for a,b in ((-w/2,-l/2),(w/2,-l/2),(w/2,l/2),(-w/2,l/2))]
        d.polygon(points,fill='#304952',outline='#acd4d0')
for name,p in upper_hide_candidates():
    dot(p,1,'#f2da8f',4)
dot(PLAYER,0,'#c4edb2',7)
dot(EXHIBIT,0,'#f9d491',16)
dot(DEMO_BONE,int(DEMO_BONE[2]>500),'#f9efe1',8)
dot(DEMO_RETURN,0,'#deffce',5)
for amenity in plan['amenities']:
    if amenity['kind']=='restroom':
        x,y,z=amenity['approach']
        dot((x,y),int(z>0),'#8ed9cf',7)
        lx,ly=xy((x,y),int(z>0))
        label(lx+(13 if z==0 else -6),ly-(18 if z else 0),'화장실 · 휴게',13,'#c4f1e8',anchor='lm' if z==0 else 'rm',
              bold=True)
place((EXHIBIT[0],EXHIBIT[1]+303),0,'티라노 전시대',20)
place((20,-525),0,'화석 홀',26)
place((164,-1050),0,'넓은 회전 구간',16,amber)
place((-3950,1350),0,'서쪽 공개 회랑',16,'#f3deb5')
place((-2230,-35),0,'티라노 교대 순회로',15,amber)
place((-2260,705),0,'고대인 전시실',22)
place((-2295,-1510),0,'사자 전시실',22)
place((2300,235),0,'익룡 전시실',22)
place((2300,-160),0,'날개 화석 진열장',15,'#c9dfea')
place((-1870,2600),0,'화석 기록실',23)
place((-159, -2444),0,'입구 · 안내 데스크',19)
place((2850,1840),0,'관계자 복도',18,'#c3beb0')
place((-2170,740),1,'전시실 상부 개방',19,'#8da8b1')
place((-2260,-1015),1,'전시실 상부 개방',19,'#8da8b1')
place((2350,400),1,'전시실 상부 개방',19,'#8da8b1')
place((0,183),1,'중앙 화석 홀',25,'#92adb7')
place((0,-104),1,'아래층 조망',17,'#9eb2ba')
place((-4450,190),1,'천문관 문',16,'#ffdda6')
place((3290,190),1,'미술관 문',16,'#ffdda6')
place((-2290,-70),1,'서쪽 연결 다리',15,cyan)
place((-2100,2190),1,'북쪽 회랑',17)
place((1650,-2510),1,'입구 쪽 회랑',17)

for f in (0,1):
    x,y=xy((BOUNDS[0],-3430),f)
    d.line((x,y,x+1000*SCALE,y),fill='#93a9b3',width=3)
    for dx in (0,500*SCALE,1000*SCALE):
        d.line((x+dx,y-4,x+dx,y+5),fill='#93a9b3',width=2)
    label(x+120,y,'10 m',15,'#a8bac1',anchor='lm')

d.line((54,977,1890,977),fill='#45555f',width=1)
for at,fill,caption in [(62,cyan,'플레이어 순환·지름길'),(410,amber,'티라노 순회·연결로'),
                        (996,'#f2da8f','뼈 은닉 후보'),(1260,'#838b87','계단'),(1512,'#c4edb2','시작 위치'),(1712,'#f9efe1','작은 뼈')]:
    d.rounded_rectangle((at,1012,at+24,1036),radius=4,fill=fill)
    label(at+37,1024,caption,19,anchor='lm')
im.save(out)
