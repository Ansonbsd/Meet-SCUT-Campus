"""Build the local, stylized SCUT panoramas in a fresh background Blender.
blender -b --factory-startup -P tools/campus_panos.py -- 3072 8
Dimensions are in metres. Compositions illustrate landmarks, not surveyed layouts.
"""
import bpy, math, random, sys
from pathlib import Path
from math import pi, sin, cos
from mathutils import Vector

args = sys.argv[sys.argv.index('--')+1:]
width, samples = map(int, args[:2])
out = Path(__file__).resolve().parents[1] / 'web' / 'panos'
out.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.engine = 'CYCLES'
s.cycles.samples = samples
s.cycles.max_bounces = 3
s.cycles.use_denoising = True
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == 'OPTIX'
    if any(d.use for d in prefs.devices):
        s.cycles.device = 'GPU'
except (TypeError, RuntimeError):
    pass
s.render.resolution_x, s.render.resolution_y = width, width//2
s.render.resolution_percentage = 100
s.render.image_settings.file_format = 'JPEG'
s.render.image_settings.quality = 93
s.view_settings.view_transform = 'AgX'
s.view_settings.look = 'AgX - Medium High Contrast'
s.world = bpy.data.worlds.new('Daylight')
s.world.use_nodes = True
tree = s.world.node_tree
sky = tree.nodes.new('ShaderNodeTexSky')
sky.sky_type = 'HOSEK_WILKIE'
sky.sun_direction = (-.5,-.45,.74)
sky.turbidity = 2.4
bg = next(n for n in tree.nodes if n.type == 'BACKGROUND')
tree.links.new(sky.outputs[0],bg.inputs[0])
bg.inputs[1].default_value = 5.5
bpy.ops.object.light_add(type='SUN',rotation=(.48,-.55,-.2))
bpy.context.object.data.energy = 3.4
bpy.context.object.data.angle = .12
bpy.ops.object.camera_add(location=(0,0,1.75),rotation=(pi/2,0,0))
s.camera=bpy.context.object
s.camera.data.type='PANO'
s.camera.data.panorama_type='EQUIRECTANGULAR'
materials={}
primitives={}
def piece(name, kind, color, x,y,z, a,b,c, angle=0):
    if color not in materials:
        mat=bpy.data.materials.new(color)
        mat.use_nodes=True
        bs=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        bs.inputs['Base Color'].default_value=[(v/255)**2.2 for v in bytes.fromhex(color)]+[1]
        bs.inputs['Roughness'].default_value=.21 if color in (blue,water) else .71
        if color==water: bs.inputs['Metallic'].default_value=.29
        materials[color]=mat
    key=(kind,color)
    if key not in primitives:
        if kind=='box': bpy.ops.mesh.primitive_cube_add()
        else: bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=kind)
        ob=bpy.context.object
        ob.data.materials.append(materials[color])
        primitives[key]=ob.data
    else:
        ob=bpy.data.objects.new(name,primitives[key])
        s.collection.objects.link(ob)
    ob.name=name
    ob.location=(x,y,z)
    ob.scale=(a/2,b/2,c/2)
    ob.rotation_euler.z=angle
    return ob
def box(*args): return piece(args[0],'box',*args[1:])
def bulb(*args):return piece(args[0],2,*args[1:])
cream='f7e7c4';blue='376575';brick='bd5e42';slate='375950';wood='875035';water='47b3be'
def tree_at(x,y,k=1,z=0):
    box('Trunk',wood,x,y,z+1.8*k,.32*k,.32*k,3.6*k,.34)
    hue=random.choice([('357b54','459957','75b95e'),('678834','94b536','b2d352'),('247065','358c67','69b663'),('be5361','e47f78','f5a992')])
    for i in range(8):
        t=i*pi*.75
        r=1.14 if i<6 else .4
        bulb('Canopy',hue[i//3],x+r*k*cos(t),y+r*k*sin(t),z+(3.5+i*.22)*k,2.9*k,2.5*k,2.7*k,t)
def wing(x,y,w,h,z=0,style=0):
    box('Brick facade',brick,x,y,z+h/2,w,6,h)
    for j in range(1,round(h/3)+1):
        for i in range(-int(w/3.5),int(w/3.5)+1):
            a=x+1.6*i
            box('Lintel',cream,a,y-3.01,z+j*3-1.6,1.25,.16,2)
            box('Shaded glass',blue,a,y-3.1,z+j*3-1.6,1.06,.12,1.79)
            box('Frame',cream,a,y-3.19,z+j*3-1.6,.06,.1,1.8)
    box('Cornice',cream,x,y,z+h,w+.8,6.6,.38)
    if style==0:
        for j in range(7):box('Green tiled hip roof',slate,x,y,z+h+.38+j*.24,w+2-j*.72,8-j*1.08,.3)
        for side in [-1,1]:
            for i in range(3):
                box('Turned eaves',slate,x+side*(w*.5+.6+i*.22),y,z+h+.49+i*.14,.6,7.9-i,.2)
def pavilion(x,y,z):
    for i in [-1,1]:
        for j in [-1,1]:box('Red pillar','a33f2a',x+1.7*i,y+1.7*j,z+1.8,.23,.23,3.6)
    for j in range(9):box('Pavilion tiles',slate,x,y,z+3.5+j*.22,5.9-j*.64,5.9-j*.64,.24)
    box('Stone base',cream,x,y,z,5,5,.25)
def bench(x,y,rot):
    for i in range(4):
        box('Bench plank','b56736',x+.15*i*cos(rot),y+.15*i*sin(rot),.53,.13,2,.08,rot)
    for t in [-.75,.75]:
        box('Bench leg',slate,x+.2*cos(rot)-t*sin(rot),y+.2*sin(rot)+t*cos(rot),.25,.4,.12,.52,rot)
def build(name):
    random.seed(52)
    lake=name in ('lakes','international')
    box('Green', '8fbd68',0,0,-.3,330,330,.5)
    for i in range(36):
        t=i*pi/18
        bulb('Hills',random.choice(['679e81','598b70','528673']),109*sin(t),109*cos(t),0,50,47,random.uniform(18,43),t)
        if i%3==0:
            for j in range(6):bulb('Cloud','fffefa',95*sin(t)+j*4,95*cos(t),random.uniform(21,43) if j==0 else 27,18,12,random.uniform(4,10))
        if cos(t)<(.15 if lake else .88):
            tree_at(23*sin(t),23*cos(t),random.uniform(1,2))
    for i in range(-5,5 if name in ('wushan','stairs') else 6):
        box('Paving','d2c8af' if i%2 else 'e4dabe',0,i*1.44,-.023,7,1.43,.055)
    box('Campus promenade','e2d8c0',0,-2,-.029,110,4,.05)
    box('Walkway','decdb4',0,-28,-.03,6,44,.04)
    for sign in (-1,1):
        bench(sign*3.9,2,0)
        wing(sign*11,-36,18,9,style=1)
        for j in range(7):tree_at(sign*(5+j*1.4),-5-j*3,random.uniform(.83,1.28))
        for j in range(3):
            x=sign*(6+j*9)
            box('Lamp post',slate,x,.2,1.65,.15,.15,3.3)
            bulb('Opal globe','fff1c9',x,.2,3.45,.58,.58,.6)
        for j in range(28):
            x=sign*random.uniform(3.8,11)
            y=random.uniform(3.8,7)
            bulb('Hedge',random.choice(['4c9653','79a540','468357']),x,y,.36,1.7,1.4,1.1)
            for k in range(4):
                bulb('Blossom',random.choice(['fffadf','ff9367','ffc345','fc6f87']),x+random.random()-.5,y-.49,.65+k*.075,.16,.16,.2)
    if lake:
        box('Lake',water,0,24,.01,65,33,.1)
        for i in range(-13,14):
            box('Baluster',cream,i*2,7,.57,.19,.19,1.17)
            box('Cap',cream,i*2,7,1.19,.27,.27,.14)
        for z in [.4,.94]:box('Parapet',wood,0,7,z,52,.12,.12)
        for j in range(180):
            box('Water glints','9de2da',random.uniform(-26,26),random.uniform(8,38),.067,random.uniform(.3,1.7),.06,.01)
        if name=='lakes':
            pavilion(-3,18,.6)
            box('Jetty',wood,-12,18,.46,17,2,.25)
            wing(10,47,24,9)
            for j in range(24):tree_at(j*2-25,41,1.25)
            tree_at(-6,5,1.8)
        else:
            wing(0,47,39,15,style=1)
            box('Clock tower',brick,0,42,11,4,4,22)
            box('Bell opening',blue,0,39.96,18,2.5,.13,5)
            for x in [-2,2]:box('Tower trim',cream,x,39.9,12,.18,.2,23)
            for i in [-1,1]:wing(i*27,43,15,12,style=1)
    elif name in ('stairs','wushan'):
        count=100 if name=='stairs' else 8
        for i in range(count):
            y=5+i*.32; z=(i+1)*.155
            box('Stair tread','cfc4af',0,y,z*.5,7,.326,z)
            for side in [-1,1]:
                box('Grassy bank','63923b',side*8,y,z*.5,9,.33,z)
                if i%8==0:tree_at(side*5.7,y,random.uniform(1,1.54),z)
                if i%4==0:box('Rail post',slate,side*3.4,y,z+.48,.08,.08,1)
                box('Handrail',slate,side*3.4,y,z+.96,.1,.38,.175)
        box('Upper court','dacfb5',0,y+10,z/2,50,20,z)
        wing(0,y+9,19,6,z)
        wing(0,y+7,8,9,z)
        for side in [-1,1]:
            wing(side*15,y+5,10,6,z)
            for x in (1.4,3):box('Entrance pillar',cream,side*x,y+3.56,z+3,.36,.55,6)
        box('Portal',wood,0,y+3.72,z+2.5,2.5,.32,5)
        box('Plaque','e5bb51',0,y+3.3,z+6.3,4,.28,.8)
    else:
        box('Plaza','d6d1c9',0,19,-.027,57,29,.065)
        for j in range(8):box('Library steps','bfb6a7',0,14+j*.38,j*.09,26,.4,.22+j*.16)
        for i in [-1,1]:
            for j in range(4):tree_at(i*14,7+j*5,1.38)
        if name=='t_library':
            for i in range(-7,8):
                x=2.7*i; y=24-.13*i*i
                box('Library wing',brick,x,y,7.5,2.82,9,15)
                for k in range(5):
                    box('Window',blue,x,y-4.55,k*2.74+2.26,2.55,.3,1.9)
                    box('Pier',cream,x,y-4.73,k*2.74+2.26,.14,.18,2.1)
                box('Coping',cream,x,y,15.4,2.88,11,.9)
            box('Front door',blue,0,18.6,2.8,8,1,4)
        else:
            box('Library core',blue,0,25,7,18,14,14)
            for i in range(-5,6):
                box('Louvre',cream,i*1.4,17.8,8,.18,.18,13)
            for sign in [-1,1]:
                for j in range(16):
                    x=sign*(8+j*.92);h=14.5-j*.67
                    box('Mortarboard',brick,x,23,15-h/2,1,15,h)
                    box('Brise soleil','ffab69',x,15.45,15-h/2,.18,.48,h)
            box('Roof',slate,0,23,15.3,46,17,.6)
for name in args[2:] or ['stairs','wushan','lakes','t_library','i_library','international']:
    build(name)
    s.render.filepath=str(out/(name+'.jpg'))
    print('Rendering',name,len(s.objects))
    bpy.ops.render.render(write_still=True)
    for obj in list(s.objects):
        if obj.type=='MESH':bpy.data.objects.remove(obj,do_unlink=True)
