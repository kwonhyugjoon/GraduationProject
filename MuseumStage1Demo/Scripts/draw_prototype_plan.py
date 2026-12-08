"""Draw a review map from the actual authored coordinates."""
import math
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont

from prototype_layout import (EARLY_HUMANS, LION, PTEROSAUR, SPAWN, TURN_ROUTES,
                              WARDROBE, prototype_layout, turn_pose)

OUTPUT = Path(sys.argv[1])
W, H = 1480, 950
im = Image.new('RGB', (W, H), '#141b22')
d = ImageDraw.Draw(im)
font_path = Path(r'C:\Windows\Fonts')


def font(size, bold=False):
    return ImageFont.truetype(str(font_path / ('malgunbd.ttf' if bold else 'malgun.ttf')), size)


def text(x, y, label, size=19, color='#e5ddd0', bold=False, anchor=None):
    d.text((x, y), label, font=font(size, bold), fill=color, anchor=anchor)


left, top, scale = 62, 163, .164


def xy(x, y):
    return left + (x + 3000) * scale, top + (1800 - y) * scale


def rect(bounds, fill, outline='#6c716e', width=2):
    a, b, c, e = bounds
    d.rectangle((*xy(a,e),*xy(b,c)), fill=fill, outline=outline,width=width)


def pin(x,y, label, color='#eac166', radius=11):
    sx,sy=xy(x,y)
    d.ellipse((sx-radius,sy-radius,sx+radius,sy+radius),fill=color,outline='#141b22',width=2)
    text(sx,sy,label,12,'#13181d',True,'mm')


def dashed(points, fill, width=3):
    for a,b in zip(points[::2],points[1::2]):
        d.line([a,b], fill=fill, width=width)


text(60,31,'NIGHT MUSEUM  /  PROTOTYPE',17,'#e1b66f',True)
text(60,64,'1스테이지 동선과 전시 구역',37,'#f4e7d4',True)
text(60,121,'1층 기준 배치도   /   화살표는 티라노 충돌 검사 경로',17,'#a5b4bd')
rect((-3000,2500,-1800,1800),'#25343e','#9a8d78',3)
for x in range(-2500,2501,500):
    d.line([xy(x,-1800),xy(x,1800)], fill='#2d3e47')
for y in range(-1500,1501,500):
    d.line([xy(-3000,y),xy(2500,y)], fill='#2d3e47')
# Staff corridor lies under the right mezzanine and remains locked.
for bounds in ((2110,2470,-1736,1744),(335,2470,1440,1744),(960,2470,-1744,-1440)):
    rect(bounds,'#20272e','#51565c')
for bounds, fill, title in (
    (PTEROSAUR,'#294754','익룡 전시실'), (LION,'#4b3a35','사자 전시실'),
    (EARLY_HUMANS,'#454137','고대인 전시실')):
    rect(bounds,fill,'#a28b6d',2)
    x=(bounds[0]+bounds[1])/2
    y=bounds[3]-125
    text(*xy(x,y),title,17,'#f2e1c7',True,'mm')
for x,y,r in [(-940,802.5,160),(-940,-802.5,160),(1190,0,160),(-2155,802.5,67.5),(-2155,-802.5,67.5)]:
    d.line([xy(x,y-r),xy(x,y+r)], fill='#7caeae', width=6)
rect((-300,300,650,1750),'#59626a','#819099')
for y in range(700,1750,70):
    d.line([xy(-297,y),xy(298,y)],fill='#707b83')
text(*xy(0,1190),'2층 계단',16,'#efe4d0',True,'mm')
pill=xy(-380,330)
d.ellipse((pill[0]-42,pill[1]-36,pill[0]+42,pill[1]+36),fill='#343c42',outline='#d4b179',width=2)
text(*pill,'티라노\n복귀대',13,'#e6d9c2',True,'mm')
rect((-2943,-2257,1522,1578),'#80463d','#d8755c',2)
text(*xy(-2530,1640),'충돌 벽',13,'#eda58e',True,'mm')
for name, route in TURN_ROUTES.items():
    points=[]
    for i in range(31):
        p,_=turn_pose(route,i/30,0)
        points.append(xy(-p[0],p[1]))
    color='#67c6ab' if name=='ClearTurn' else '#f09172'
    if name=='ClearTurn':
        d.line(points,fill=color,width=5)
        end=points[-1]
        d.polygon([end,(end[0]+16,end[1]-8),(end[0]+16,end[1]+8)],fill=color)
        text(*xy(-320,-710),'넓은 회전',15,color,True,'mm')
    else:
        d.line(points[:10],fill=color,width=5)
        dashed(points[9:],'#b97f75')
        text(*xy(-2610,540),'충돌 코너',15,color,True,'mm')

layout = prototype_layout()['prototype']
for i,bone in enumerate(layout['bone_locations'][:3],1):
    p=bone['p']
    pin(-p[0],p[1],str(i))
pin(-1885,-564,'M','#dd9db9')
pin(-1932,1065,'S','#91bfc5')
pin(1750,-493,'R','#91bfc5')
pin(-1550,790,'L','#eac166')
pin(SPAWN[0],SPAWN[1],'입','#c2d5e5')
pin(WARDROBE[0],WARDROBE[1],'C','#c2d5e5')

sx=1010
d.rounded_rectangle((990,163,1424,753),radius=14,fill='#202a34',outline='#354451',width=2)
text(sx+7,184,'스테이지 1  /  로비',22,'#f0dcc0',True)
for idx,(tag,title,sub,color) in enumerate([
    ('L','익룡 큰 뼈 보상 자리','익룡 착지 공간 안에 배치','#eac166'),
    ('S','거북이 방패','익룡실에 분리 전시','#91bfc5'),
    ('R','밧줄 창','고대인실에 분리 전시','#91bfc5'),
    ('M','빈 원숭이 전시대','사자실 · 2스테이지 천문관과 연결 예정','#dd9db9'),
    ('1–4','작은 뼈','세 전시실에 하나씩 · 4번은 2층 벤치 밑','#eac166'),
    ('C','색상 선택','입구 마네킹에서 피부·상의·하의·신발 확인','#c2d5e5'),
]):
    y=239+77*idx
    d.rounded_rectangle((sx+7,y,sx+51,y+31),radius=5,fill=color)
    text(sx+29,y+15,tag,14,'#182028',True,'mm')
    text(sx+65,y-3,title,18,'#ede1cf',True)
    text(sx+65,y+24,sub,14,'#a9b9c3')
d.line((62,790,1424,790),fill='#445361',width=2)
text(63,814,'충돌 기준',17,'#e1b66f',True)
text(169,813,'몸체 8.56 × 3.0 × 3.5 m  ·  달리기 회전 반경 6 m',18)
text(63,856,'전시관 구성',17,'#e1b66f',True)
text(169,855,'로비 → 천문관 → 미술관 → 로마관 → 이집트관',18)
text(63,909,'도면의 색과 번호는 팀 검토용이며 게임 맵에서는 보이지 않습니다.',13,'#8c9aa3')
im.save(OUTPUT)
