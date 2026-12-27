"""Compile the OSM snapshot into local, metre-scale meshes and walking graphs.

Run at the repository root with Python 3.11+, shapely 2, numpy and networkx 3.
Only the exported JSON files are needed at runtime. See notes/三维校园.md.
"""
import json
import math
from pathlib import Path
import sys

import networkx as nx
import numpy as np
from shapely import LineString, Polygon, Point, unary_union, contains_xy, prepare
from shapely.ops import polygonize

CACHE = Path(sys.argv[1] if len(sys.argv)>1 else '.campus-cache')
OUTPUT = Path('web/walk')
SITES = {775445537:'international', 9087908:'wushan', 13970408:'town'}
WIDTH = {'pedestrian':6, 'service':5.8, 'living_street':6, 'residential':7,
         'footway':2.8, 'cycleway':3, 'path':2.4, 'steps':3, 'unclassified':7}


def read(name):
    return json.loads((CACHE/(name+'.json')).read_text(encoding='utf8'))


def point(p):
    return [round(v, 1) for v in p]


def parts(g, kind='Polygon'):
    if g.is_empty:
        return
    if g.geom_type == kind:
        yield g
    for sub in getattr(g, 'geoms', []):
        yield from parts(sub, kind)


def rings(poly):
    return [[point(p) for p in list(r.coords)[:-1]] for r in [poly.exterior, *poly.interiors]]


def geometry(item, xy):
    if item['type']=='way':
        pts = [xy(g) for g in item['geometry']]
        if len(pts)>3 and pts[0]==pts[-1] and not item.get('tags',{}).get('highway'):
            return Polygon(pts).buffer(0)
        return LineString(pts)
    def union(role):
        lines = [LineString([xy(g) for g in m['geometry']])
                 for m in item['members'] if m.get('geometry') and m.get('role')==role]
        closed = [Polygon(line).buffer(0) for line in lines if line.is_ring]
        open_lines = [line for line in lines if not line.is_ring]
        return unary_union(closed + list(polygonize(open_lines)))
    return union('outer') - union('inner')


def height(tags, name, area, site, key):
    try:
        h = float(tags.get('height','').rstrip('m ')) if 'height' in tags else float(tags['building:levels'])*3.5
        if 2<h<140:
            return round(h,1)
    except (KeyError,ValueError):
        pass
    if '图书馆' in name: return 28 if site!='wushan' else 21
    if '体育馆' in name: return 17
    if name in ('12号楼','1号楼','6号楼（建筑红楼）'): return 13
    if name.startswith('G5') and site=='international': return 52
    if name.startswith('D5') and site=='international': return 25
    if area<160: return 5
    if '宿舍' in name or tags.get('building') in ['dormitory','apartments']: return 21
    return (4 + (site!='wushan') + key%3)*3.5


def graph_of(paths):
    # Split at all crossings before sampling, so a route can turn at a junction.
    network = nx.Graph()
    ids, nodes, edges = {}, [], []
    for line in parts(unary_union([line for line,_ in paths]), 'LineString'):
        last = None
        for x,y in line.segmentize(9).coords:
            coord = tuple(point((x,y)))
            if coord not in ids:
                ids[coord] = len(nodes)
                nodes.append(coord)
            i = ids[coord]
            if last is not None and i!=last:
                network.add_edge(last,i)
            last = i
    groups = sorted(nx.connected_components(network),key=len,reverse=True)
    print('road components',[(len(g),tuple(map(int,np.array([nodes[k] for k in g]).mean(axis=0)))) for g in groups[:6]])
    ids = {node:i for i,node in enumerate(sorted(groups[0]))}
    for i,j in network.subgraph(groups[0]).edges:
        edges.append([ids[i],ids[j]])
    return [nodes[i] for i in ids],edges


def tree_positions(mask, paths, obstacles, seed):
    # Use the actual road reserves and building setbacks, plus a second, looser
    # group on the open lawns. Planting positions are illustrative.
    rng = np.random.default_rng(seed)
    lane = unary_union([p.buffer(w/2+1.35,quad_segs=2) for p,w in paths])
    clear = mask - lane - obstacles.buffer(2.5,quad_segs=3)
    prepare(clear)
    samples = []
    for line,width in paths:
        for dist in np.arange(5,line.length-1,11):
            a,b = line.interpolate(dist-1),line.interpolate(dist+1)
            angle = math.atan2(b.y-a.y,b.x-a.x)
            for sign in [-1,1]:
                d = (width/2+rng.uniform(2,4))*sign
                samples.append([a.x-d*math.sin(angle),a.y+d*math.cos(angle)])
    samples.extend(rng.uniform(mask.bounds[:2],mask.bounds[2:],(int(mask.area/170),2)))
    points = np.array(samples)
    grid = {}
    for x,z in points[contains_xy(clear,*points.T)]:
        i,j = int(x/7),int(z/7)
        if any(math.dist(grid[key],(x,z))<6.5 for u in range(i-1,i+2)
               for v in range(j-1,j+2) if (key:=(u,v)) in grid):
            continue
        grid[i,j] = point([x,z])
    return list(grid.values())


def compile_site(bound):
    site = SITES[bound['id']]
    print(site)
    origin = bound['bounds']
    def xy(g):
        return ((g['lon']-origin['minlon'])*102400,(origin['maxlat']-g['lat'])*110800)
    mask = geometry(bound,xy)
    data = read(site)
    buildings,greens,water,sports,roads = [],[],[],[],[]
    blocks,fields,lakes = [],[],[]
    for item in data['elements']:
        t = item.get('tags',{})
        if item['type']=='node': continue
        name = t.get('name:zh',t.get('name',''))
        road = t.get('highway')
        if road in WIDTH and t.get('access') not in ['private','no'] and t.get('foot')!='no' and t.get('area')!='yes':
            line = geometry(item,xy)
            width = 11 if name=='百步梯' else WIDTH[road]
            # University Town has two separate polygons linked by two footbridges.
            if site=='town' and t.get('bridge')=='yes' and line.intersects(mask):
                roads.append((line,width))
            else:
                for seg in parts(line.intersection(mask.buffer(1)), 'LineString'):
                    roads.append((seg,width))
            continue
        gym = (site=='town' and t.get('leisure')=='sports_centre' and not t.get('sport'))
        if t.get('building') not in [None,'no','roof','construction'] or name=='华南理工大学图书馆' or gym:
            kind = 'building'
        elif t.get('natural')=='water' or t.get('leisure')=='swimming_pool':
            kind = 'water'
        elif t.get('leisure')=='pitch':
            kind = 'sport'
        elif t.get('natural') in ['wood','grassland'] or t.get('leisure') in ['park','garden'] or t.get('landuse') in ['forest','grass']:
            kind = 'green'
        else: continue
        shape = geometry(item,xy)
        if shape.is_empty or not shape.intersects(mask): continue
        if kind=='building' and not mask.covers(shape.centroid): continue
        if kind!='building': shape = shape.intersection(mask)
        for poly in parts(shape.simplify(.35)):
            if poly.area<12: continue
            if kind=='building':
                if any(p.intersection(poly).area>.9*min(p.area,poly.area) for p in blocks if poly.intersects(p)): continue
                if gym: name='体育馆'
                h = height(t,name,poly.area,site,item['id'])
                buildings.append([rings(poly),h,name])
                blocks.append(poly)
            elif kind=='water':
                water.append(rings(poly))
                lakes.append(poly)
            elif kind=='sport':
                sports.append([rings(poly),t.get('sport','')])
                fields.append(poly)
            else: greens.append(rings(poly))
    if site=='wushan':
        # Short inferred paths inside the mapped pedestrian plaza. Extend the
        # endpoints slightly across the road centre lines for stable noding.
        steps = next(seg for seg,w in roads if w==11)
        top = min(steps.coords)
        roads += [(LineString([top,(681,1916)]),5),
                  (LineString([(647,1913),(669,1902),(686,1902),top]),4),
                  (LineString([(864,1989),(888,1950),(889,1913),(895,1889)]),5),
                  (LineString([(888,1950),(894,1989)]),5),
                  (LineString([(830,1912),(830,1908),(894,1908)]),4)]
    solid = unary_union(blocks)
    obstacles = solid.buffer(.85)
    lake = unary_union(lakes)
    paths = []
    for line,width in roads:
        for seg in parts(line.difference(obstacles),'LineString'):
            if seg.length>.25:
                paths.append((seg,width))
    nodes,edges = graph_of(paths)
    # All mapped water crossings get an explicit deck in the illustration.
    # Neither elevation nor the construction type is surveyed.
    decks = [[width, [point(p) for p in segment.coords]]
             for line,width in paths
             for segment in parts(line.intersection(lake.buffer(.5)), 'LineString')
             if segment.length>1]
    if site=='wushan':
        fields += [Polygon([(850,1880),(934,1880),(938,1986),(856,1986)]),
                   Polygon([(648,1890),(700,1890),(700,1934),(648,1934)])]
    elif site=='town':
        fields.append(LineString([(615,831),(696,897)]).buffer(24))
    else:
        fields.append(LineString([(710,705),(775,855)]).buffer(36))
    trees = tree_positions(mask,paths,unary_union([solid,lake,*fields]),bound['id'])
    result = dict(source='© OpenStreetMap contributors · ODbL 1.0', date=data['osm3s']['timestamp_osm_base'],
                  site=site, size=point(mask.bounds[2:]), boundary=[rings(p) for p in parts(mask)],
                  buildings=buildings,green=greens,water=water,sports=sports,
                  roads=[[width,[point(p) for p in line.coords]] for line,width in paths],
                  nodes=nodes,edges=edges,trees=trees,decks=decks)
    print(len(buildings),'buildings',len(paths),'roads',len(trees),'trees',len(water),'water')
    (OUTPUT/(site+'.json')).write_text(json.dumps(result,ensure_ascii=False,separators=(',',':')),encoding='utf8')


if __name__=='__main__':
    for b in read('bounds')['elements']:
        if b['id'] in SITES:
            compile_site(b)
