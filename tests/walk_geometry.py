"""Geometry checks on the shipped data. Requires shapely 2, no network."""
import json
from pathlib import Path
from shapely import LineString, Polygon, unary_union

root=Path(__file__).resolve().parents[1]/'web'/'walk'
for site in ('wushan','town','international'):
    data=json.loads((root/(site+'.json')).read_text(encoding='utf8'))
    nodes=data['nodes']
    net=unary_union([LineString([nodes[i],nodes[j]]) for i,j in data['edges']])
    buildings=unary_union([Polygon(p[0],p[1:]).buffer(0) for p,h,name in data['buildings']])
    water=unary_union([Polygon(p[0],p[1:]).buffer(0) for p in data['water']])
    decks=unary_union([LineString(p).buffer(width/2+.4) for width,p in data['decks']])
    roads=unary_union([LineString(p) for width,p in data['roads']])
    assert net.difference(roads.buffer(.21)).length<.1,site
    through=net.intersection(buildings).length
    uncovered=net.intersection(water).difference(decks).length
    print(site, 'through buildings:',round(through,2),'m, uncovered water:',round(uncovered,2),'m')
    assert through<.01 and uncovered<.01,site
