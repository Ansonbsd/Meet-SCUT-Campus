"""Download public OSM geometry for the three campus polygons, not tiles."""
import requests,json,time
from pathlib import Path
base=Path('.campus-cache')
base.mkdir(parents=True,exist_ok=True)
def fetch(name,q):
 path=base/(name+'.json')
 if not path.exists():
  for host in ['overpass-api.de','overpass.kumi.systems']:
   try:
    r=requests.get('https://'+host+'/api/interpreter',params={'data':'[out:json][timeout:65];'+q},timeout=85,headers={'User-Agent':'MeetSCUT-LocalCampusVisualization/1.0'})
    if r.ok and 'elements' in r.json() and 'remark' not in r.json():
     path.write_bytes(r.content);break
    print(name,host,r.status_code,r.text[:90],flush=True)
   except Exception as e:print(str(e)[:100],flush=True)
 return json.loads(path.read_text(encoding='utf8'))['elements']
for b in fetch('bounds','(nwr["name"~"华南理工大学"]["amenity"="university"](22.95,113.30,23.22,113.53););out geom;'):
 name={775445537:'international',9087908:'wushan',13970408:'town'}.get(b['id'])
 if not name:continue
 s,w,n,e=(b['bounds'][k] for k in ('minlat','minlon','maxlat','maxlon'))
 box=f"({s-.0006:.6f},{w-.0006:.6f},{n+.0006:.6f},{e+.0006:.6f})"
 q=f'(way[~"^(building|highway|natural|water|landuse|waterway|leisure|area:highway|amenity|sport|man_made|barrier)$"~"."]{box};relation["type"="multipolygon"]{box};node["name"]{box};);out geom;'
 try:
  els=fetch(name,q);print(name,len(els),sum("building" in e.get("tags",{}) for e in els),flush=True)
 except Exception as err:print(str(err))
 time.sleep(2)
