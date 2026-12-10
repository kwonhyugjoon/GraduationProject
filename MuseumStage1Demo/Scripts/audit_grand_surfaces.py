"""Check for intersecting coplanar top surfaces in the generated architecture."""
from collections import defaultdict
from itertools import combinations
import json
import math
from pathlib import Path
import sys

from grand_museum_layout import DECK_UNDERSIDE, REFUGES, UPPER, layout, upper_hide_candidates

plan=layout()

planes = defaultdict(list)
for piece in plan['parts']:
    pitch,yaw,roll = piece['r']
    if piece['mesh'] not in ('Cube','SoftBlock') or pitch or roll or yaw % 90:
        continue
    x,y,z = piece['p']
    width,depth,height = piece['size']
    if yaw % 180:
        width,depth = depth,width
    planes[round(z+height/2,4)].append(
        (piece['name'],(x-width/2,x+width/2,y-depth/2,y+depth/2)))

overlaps = []
for z,parts in sorted(planes.items()):
    for (name,a),(other,b) in combinations(parts,2):
        x = min(a[1],b[1])-max(a[0],b[0])
        y = min(a[3],b[3])-max(a[2],b[2])
        if x > .04 and y > .04:
            overlaps.append(dict(height_cm=z,pieces=[name,other],surface_cm2=round(x*y,3)))
def has_floor(x,y):
    return any(all((b[0]-a[0])*(y-a[1])-(b[1]-a[1])*(x-a[0])>=-1.e-6
                   for a,b in zip(poly,poly[1:]+poly[:1])) for poly in plan['deck']['spans'])


join_failures=[]
wall_checks=0
for name,poly in REFUGES:
    for a,b in zip(poly,poly[1:]+poly[:1]):
        length=math.dist(a,b)
        nx,ny=-(b[1]-a[1])/length,(b[0]-a[0])/length
        for t in (.22,.5,.78):
            x,y=(a[i]+(b[i]-a[i])*t for i in (0,1))
            wall_checks+=1
            if has_floor(x+nx*12,y+ny*12) or not has_floor(x-nx*12,y-ny*12):
                join_failures.append([name,a,b,t])

capital_failures=[]
capital_checks=0
for p in plan['parts']:
    if p['name'] not in ('Nave_Column_Capital','Archive_Arcade_Capital'):
        continue
    x,y,z=p['p']
    w,d,h=p['size']
    capital_checks+=1
    if not DECK_UNDERSIDE<=z+h/2<UPPER or not all(has_floor(x+a*w/2,y+b*d/2)
                                                 for a in (-1,1) for b in (-1,1)):
        capital_failures.append(p['p'])

out=Path(sys.argv[1])
out.parent.mkdir(parents=True,exist_ok=True)
relief_layers=defaultdict(set)
for piece in plan['parts']:
    if piece['name'].startswith('Relief_'):
        relief_layers[piece['name'].rsplit('_',1)[0]].add(piece['size'][1])
flat_faces=[name for name in plan['relief_faces'] if len(relief_layers[name])<4]
hides_without_floor=[name for name,(x,y,_) in upper_hide_candidates() if not has_floor(x,y)]
# Check signs against the depth of every new moulding in the sign's own plane.
ornament_types={'ReliefFrame','Fanlight','FlutedPier','ShellCrest'}
ornaments=[piece for piece in plan['parts'] if piece['mesh'] in ornament_types]
occluded_signs=[]
for sign in plan['signs']:
    sx,sy,sz=sign['p']
    angle=math.radians(sign['yaw'])
    nx,ny=math.cos(angle),math.sin(angle)
    for piece in ornaments:
        x,y,z=piece['p']
        w,d,h=piece['size']
        if abs(z-sz)>(sign['h']+h)/2:
            continue
        direction=math.radians(piece['r'][1])-angle
        c,k=abs(math.cos(direction)),abs(math.sin(direction))
        normal=(x-sx)*nx+(y-sy)*ny
        tangent=-(x-sx)*ny+(y-sy)*nx
        depth=(c*w+k*d)/2
        span=(k*w+c*d)/2
        if -depth+4<normal<depth+65 and abs(tangent)<span+sign['w']/2:
            occluded_signs.append((sign['name'],piece['name']))
passed=not (overlaps or join_failures or capital_failures or flat_faces or hides_without_floor or occluded_signs)
out.write_text(json.dumps(dict(passed=passed,axis_aligned_box_tops=sum(map(len,planes.values())),
    overlapping_top_faces=overlaps,wall_edge_samples=wall_checks,misaligned_wall_edges=join_failures,
    column_capitals=capital_checks,exposed_capitals=capital_failures,relief_faces=len(plan['relief_faces']),
    flat_faces=flat_faces,upper_hide_candidates=len(upper_hide_candidates()),
    decoration_sign_checks=len(plan['signs']),occluded_signs=occluded_signs),
    indent=2),encoding='utf-8')
assert passed,(overlaps,join_failures,capital_failures,flat_faces,hides_without_floor,occluded_signs)
