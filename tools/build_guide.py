"""Build Xiaohua's fully clothed, rigged campus model in a fresh offline Blender.
blender --background --factory-startup --python-exit-code 1 --python tools/build_guide.py
Design coordinates are millimetres, Y up, Z towards the viewer. Assets ship in metres.
"""
from pathlib import Path
import bpy
from math import sin, cos, pi, radians, exp, sqrt
from mathutils import Vector
import json, random

root=Path(__file__).resolve().parents[1]
rng=random.Random(318)
# Run in a separate factory-startup process only.
if not bpy.app.background or bpy.data.filepath:
    raise RuntimeError("Run in an empty batch instance of Blender")
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.name='Xiaohua | Campus guide'
scene.unit_settings.system='METRIC'
def xyz(v):
    return (v[0]/1000,-v[2]/1000,v[1]/1000)
def sat(v): return max(0.,min(1.,v))
def mix(a,b,k): return a*(1-k)+b*k
def blend(y,bands):
    for i,(v,name) in enumerate(bands):
        if y<=v:
            if not i:return {name:1}
            lo,other=bands[i-1]
            f=sat((y-lo)/(v-lo))
            return {name:1} if other==name else {other:1-f,name:f}
    return {bands[-1][1]:1}

arm=bpy.data.armatures.new('Xiaohua_Armature')
rig=bpy.data.objects.new('Guide',arm)
scene.collection.objects.link(rig)
bpy.context.view_layer.objects.active=rig
rig.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
def bone(name,a,b,parent=None):
    e=arm.edit_bones.new(name)
    e.head=xyz(a);e.tail=xyz(b)
    if parent:e.parent=arm.edit_bones[parent]

bone('Pelvis',(0,894,0),(0,1005,0))
bone('Spine',(0,1005,0),(0,1170,-9),'Pelvis')
bone('Chest',(0,1170,-9),(0,1370,0),'Spine')
bone('Neck',(0,1370,0),(0,1475,9),'Chest')
bone('Head',(0,1475,9),(0,1660,18),'Neck')
bone('Jaw',(0,1519,13),(0,1464,66),'Head')
bone('Hair',(0,1520,-74),(0,1330,-111),'Head')
bone('Ends',(0,1330,-111),(0,1195,-109),'Hair')
for s,side in [(-1,'R'),(1,'L')]:
    bone('Lock'+side,(s*84,1525,-15),(s*106,1298,32),'Head')
    bone('Clavicle'+side,(0,1340,-8),(s*175,1360,-6),'Chest')
    bone('UpperArm'+side,(s*175,1360,-6),(s*218,1066,-24),'Clavicle'+side)
    bone('Forearm'+side,(s*218,1066,-24),(s*241,827,9),'UpperArm'+side)
    bone('Hand'+side,(s*241,827,9),(s*246,747,10),'Forearm'+side)
    for i,label in enumerate(('Index','Middle','Ring','Little')):
        z=38-18*i
        base=751-[0,1,4,8][i]
        length=[71,78,72,57][i]
        a,b=base-.46*length,base-.76*length
        bone(label+side,(s*246,base,z),(s*245,a,z),'Hand'+side)
        bone(label+'Mid'+side,(s*245,a,z),(s*243,b,z),label+side)
        bone(label+'Tip'+side,(s*243,b,z),(s*242,base-length,z),label+'Mid'+side)
    bone('Thumb'+side,(s*236,800,29),(s*222,765,54),'Hand'+side)
    bone('ThumbTip'+side,(s*222,765,54),(s*219,743,60),'Thumb'+side)
    bone('Thigh'+side,(s*91,894,0),(s*90,475,9),'Pelvis')
    bone('Shin'+side,(s*90,475,9),(s*91,83,0),'Thigh'+side)
    bone('Foot'+side,(s*91,83,0),(s*91,32,124),'Shin'+side)
    bone('Toe'+side,(s*91,32,124),(s*91,30,192),'Foot'+side)
bpy.ops.object.mode_set(mode='OBJECT')

colors={'Skin':'e6b698','Portrait':'ffffff','Linen':'f0eeec','Stripe':'243150',
        'Oxford':'a4bce9','Seam':'c7d4eb','Indigo':'324460','DenimSeam':'586479',
        'Hair':'342623','Chestnut':'493530','Shine':'66483b','Shoe':'f8f6f0',
        'Neck':'e3ba98','Hands':'e9b79e','Parting':'ffffff','Rib':'f1eeea','Fold':'829ac7',
        'Sole':'d8d8d2','Lace':'ffffff','Pearl':'f0e9d7','Gold':'bd8f51',
        'Leather':'815339','Piping':'b07a52','Clasp':'b99a6d','Nail':'dfa58b'}
materials={}
for name,hex_value in colors.items():
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    shader=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    color=tuple((int(hex_value[i:i+2],16)/255)**2.2 for i in (0,2,4))+(1.,)
    shader.inputs['Base Color'].default_value=color
    shader.inputs['Roughness'].default_value=.82 if name in ['Linen','Oxford','Indigo','Stripe'] else .48
    if name in ['Clasp','Gold']:shader.inputs['Metallic'].default_value=.7
    materials[name]=mat

# Aggregate parts sharing a material without splitting up the skinned surfaces.
chunks={}
def add(mat,verts,faces,weight,uv=None):
    if mat=='Skin' and verts[0][1]<900:mat='Hands'
    V,F,W,U=chunks.setdefault(mat,([],[],[],[]))
    off=len(V)
    for i,v in enumerate(verts):
        V.append(xyz(v))
        W.append(weight(*v) if callable(weight) else {weight:1})
        U.append(uv[i] if uv else (v[0]/70+v[2]/127,v[1]/70))
    F.extend(tuple(k+off for k in f) for f in faces)
def sheet(mat,rows,binding,closed=True,cap=True):
    n=len(rows[0]);verts=sum(rows,[])
    faces=[]
    for i in range(len(rows)-1):
        for j in range(n-(0 if closed else 1)):
            a=i*n+j;b=i*n+(j+1)%n
            faces.append((a,b,b+n,a+n))
    if closed and cap:
        faces.extend([tuple(reversed(range(n))),tuple(range(len(verts)-n,len(verts)))])
    add(mat,verts,faces,binding)
def loft(mat,keys,binding,n=36,fold=None):
    rows=[]
    for y,x,z,a,b in keys:
        row=[]
        for i in range(n):
            t=2*pi*i/n
            f=fold(y,t) if fold else 1
            row.append((x+a*sin(t)*f,y,z+b*cos(t)*f))
        rows.append(row)
    sheet(mat,rows,binding)
def oval(mat,x,y,z,a,b,c,bone,n=16):
    loft(mat,[(y+b*sin(i*pi/16),x,z,a*cos(i*pi/16),c*cos(i*pi/16)) for i in range(-8,9)],bone,n)
def curve(mat,points,r,weights,N=8):
    rows=[]
    for i,p in enumerate(points):
        direction=(Vector(points[min(i+1,len(points)-1)])-Vector(points[max(0,i-1)])).normalized()
        axis=direction.cross(Vector((0,0,1) if abs(direction.z)<.91 else (1,0,0))).normalized()
        normal=direction.cross(axis)
        size=r[i] if isinstance(r,list) else r
        rows.append([tuple(Vector(p)+size*(axis*cos(k*2*pi/N)+normal*sin(k*2*pi/N))) for k in range(N)])
    sheet(mat,rows,weights)
def patch(mat,verts,weights):
    add(mat,verts,[tuple(range(len(verts)))],weights)

def trunk(x,y,z):return blend(y,[(917,'Pelvis'),(1080,'Spine'),(1270,'Chest'),(1395,'Chest'),(1440,'Neck')])
def neck(x,y,z):return blend(y,[(1395,'Chest'),(1440,'Neck'),(1494,'Head')])
def hair(x,y,z):return blend(y,[(1212,'Ends'),(1378,'Hair'),(1510,'Head')])
def face_w(x,y,z):
    f=.68*sat((1492-y)/31)*sat((z-3)/44)
    return {'Jaw':f,'Head':1-f}

# Original on-device identity, triangulated from estimated facial landmarks.
portrait=json.loads((root/'tools/xiaohua_face.json').read_text('utf-8'))
vs,uv=[],[]
for u,v,d in portrait['points']:
    x=(u-257)*.915
    vs.append((x-(1 if x>0 else -1)*max(0,d-39)*.213,1685-(v-21)*.889,79-d*.923))
    uv.append((u/512,1-v/512))
add('Portrait',vs,portrait['indices'],face_w,uv)
# A narrow return around the jawline closes the relief into the ears and neck.
edges={}
for f in portrait['indices']:
    for a,b in zip(f,f[1:]+f[:1]):
        k=tuple(sorted((a,b)))
        edges[k]=edges.get(k,0)+1
for (i,j),count in edges.items():
    if count!=1:continue
    a,b=vs[i],vs[j]
    def shift(p):return (p[0]*.86,p[1]+(12 if p[1]<1500 else 0),min(-5,p[2]-27))
    patch('Hair' if min(a[1],b[1])>1564 else 'Skin',[a,b,shift(b),shift(a)],face_w)
loft('Neck',[(1330,0,0,83,68),(1367,0,6,66,59),(1390,0,8,53,53),
             (1410,0,11,47,47),(1438,0,12,44,44),(1462,0,12,43,44),
             (1484,0,10,47,45),(1520,0,4,55,42),(1560,0,1,58,40)],neck,56)
for s in [-1,1]:
    oval('Skin',s*72,1536,10,12,25,16,'Head')
    oval('Gold',s*74,1516,21,3.6,4.4,3.4,'Head')
    oval('Pearl',s*74,1512,22,3.9,4.1,3.8,'Head')

# A continuous crown and nape. The part follows the original portrait. Map just
# the front locks to the neutral photo, keeping the lips/eyes on the live mesh.
def spline(points,t):
    n=len(points)-1
    x=sat(t)*n
    i=min(n-1,int(x));r=x-i
    a,b,c,d=points[max(i-1,0)],points[i],points[i+1],points[min(i+2,n)]
    return tuple(q+.5*r*(v-p+r*(2*p-5*q+4*v-w+r*(-p+3*q-3*v+w))) for p,q,v,w in zip(a,b,c,d))

def ribbon_uv(mat,rows,uvrows,weights):
    w=len(rows[0])
    faces=[(i,i+1,i+1+w,i+w) for j in range(len(rows)-1) for i in range(j*w,j*w+w-1)]
    add(mat,sum(rows,[]),faces,weights,sum(uvrows,[]))

def tress(controls,radius,weight,mat='Hair',div=24,fine=False):
    pts=[spline(controls,j/div) for j in range(div+1)]
    r=[max(.025,spline([(v,) for v in radius],j/div)[0]) for j in range(div+1)]
    curve(mat,pts,r,weight,4 if fine else 9)

# Height, half width, depth, and forward position down the back of the head.
profile=[(1686,2,5,0),(1682,32,35,3),(1668,58,64,5),(1641,83,87,2),
         (1604,95,100,-2),(1563,98,103,-3),(1519,98,101,-6),
         (1476,102,97,-13),(1430,104,97,-19),(1381,113,88,-37),
         (1330,118,78,-54),(1275,114,61,-67),(1200,94,46,-90)]
def mane(t,u):
    y,w,d,z=spline(profile,u)
    k=sat((u-.39)*1.7)
    a=t*(2.025-.93*k)
    wave=(4*sin(9*t+u*12)+2.4*cos(t*21+u*12))*k
    edge=abs(t)**3
    x=(w+wave)*sin(a)+k*5*sin(16*u+6*t)-4*(1-u)
    y+=k*k*(66*t*t+8*cos(17*t)+5*sin(27*t))+8*edge*sin(u*6)
    z+=-(d+wave)*cos(a)+k*3*sin(21*u+8*t)
    return x,y,z
sheet('Hair',[[mane(i/50-1,j/48) for i in range(101)] for j in range(49)],hair,False,False)
# Staggered waves, with individual tapered ends and fine flyaways. Each lock
# retains a common scalp anchor while its tip responds to the second hair bone.
for i in range(59):
    t=(i-29)/29
    u0=rng.uniform(.045,.34)
    shape=rng.uniform(.7,1.5)
    end=rng.uniform(-22,33)
    tone=rng.choices(['Hair','Chestnut','Shine'],[6,4,.4])[0]
    def lock(u,lateral=0,lift=0):
        v=mix(u0,1,u)
        a=t+.027*sin(u*10+3*t)*u+lateral
        x,y,z=mane(a,v)
        off=(3+5.8*sin(u*5+t*11)**2)*shape+lift
        return x+off*sin(t*1.46),y+u**4*end,z-off*cos(t*1.46)
    path=[lock(j/14) for j in range(15)]
    tress(path,[.045,3,4.7,6,6,5,3,.08],hair,tone,27)
    for k in range(3):
        lateral=rng.uniform(-.042,.042)
        f=rng.uniform(4.2,9)
        path=[lock(j/14,lateral+sin(j*.5)*.01,f) for j in range(15)]
        tress(path,[.04,.29,.44,.31,.02],hair,rng.choice(['Hair','Shine','Chestnut']),25,True)

for s,side in [(-1,'R'),(1,'L')]:
    # Each key is an inner hairline point and a point on the outer silhouette,
    # both using the portrait's 512-unit coordinate space and depth in mm.
    keys=([(230,76,98,227,32,17),(210,89,91,198,41,14),(190,109,76,172,69,13),
           (179,139,54,156,109,11),(173,166,38,150,150,4),(169,185,19,149,178,-3)]
          if s<0 else
          [(230,76,98,227,32,17),(269,80,103,261,24,26),(296,106,91,307,39,20),
           (312,139,79,344,77,14),(330,163,53,360,128,9),(355,181,18,369,166,0)])
    front=[];uvrows=[]
    for j in range(42):
        t=j/41
        x1,y1,z1,x2,y2,z2=spline(keys,t)
        row=[];uv=[]
        for i in range(23):
            q=i/22;f=sin(pi*q/2)
            u=mix(x1,x2,f);v=mix(y1,y2,f)
            x=(u-257)*.915
            y=1685-(v-21)*.889
            z=z2+(z1-z2)*cos(pi*q/2)+5*sin(q*pi)*(1+sin(t*10)*.34)
            row.append((x,y,z))
            # Stay inside the photographed hair contour, away from the trees.
            uv.append((mix(u,x1,.16*f)/512,1-mix(v,y1,.17*f)/512))
        # The return at the temples meets the rear cap.
        row.extend([(x*.98,y-3,z-18),(x*.86,y-12,z-38)])
        uv.extend([uv[-2],uv[-4]])
        front.append(row);uvrows.append(uv)
    ribbon_uv('Parting',front,uvrows,'Head')
    for j in range(13):
        p=rng.uniform(.27,.96)
        path=[]
        for i in range(34):
            x,y,z=front[i][int(p*21)]
            path.append((x+s*.28,y+rng.uniform(.1,.48)+sin(i*.141)*1.1,z+.7))
        tress(path,[.02,.10,.16,.04],'Head',rng.choice(['Shine','Chestnut','Hair']),28,True)
    # Lock tucked behind the ear, with a softer loose curl falling onto one shoulder.
    def side_w(x,y,z):
        return blend(y,[(1374,'Lock'+side),(1518,'Head')])
    for i in range(14):
        u=i/13
        controls=[(s*(81+7*u),1594,49-23*u),(s*(81+14*u),1552,17-21*u),
                  (s*(86+9*u),1500,-9-27*u),(s*(86+12*u),1459,-25-15*u),
                  (s*(92+23*u),1424,-50-19*u),(s*(123+7*u),1375,-76-17*u),
                  (s*(125-19*u),1305,-94),(s*(118-25*u),1268+u*22,-100)]
        tress(controls,[2,6,7,8,9,8,6,.15],hair,rng.choice(['Hair','Hair','Chestnut']))
    for i in range(12 if s>0 else 5):
        u=rng.random()
        controls=[(s*(79+7*u),1590,53-7*u),(s*(84+4*u),1558,36+4*u),
                  (s*(81+7*u),1514,21+7*u),(s*(73+14*u),1472,19+8*u),
                  (s*(70+13*u),1432,48+13*u),(s*(82+17*u),1399,74+8*u),
                  (s*(106+9*u),1364,90+5*u),(s*(105+16*u),1324+u*19,99),
                  (s*(96+12*u),1281+u*29,110)]
        if s<0:controls=controls[:3]+[(s*84,1491,-4),(s*91,1453,-38)]
        tress(controls,[2.8,4,4,5,4,2,.04],side_w,rng.choice(['Hair','Chestnut']),28)
        for k in range(3):
            strand=[(x+rng.uniform(-3,3),y+rng.uniform(-3,3),z+rng.uniform(4,7)) for x,y,z in controls]
            tress(strand,[.08,.21,.24,.19,.012],side_w,rng.choice(['Hair','Shine','Chestnut']),30,True)

# Blouse, fitted V-neck knitted vest, ribbed hem, folded collar and button placket.
def knit(y,t):
    waist=exp(-((y-983)/92)**2)
    seam=abs(sin(t))**3
    return (1+.009*cos(9*t+.04*y)+.009*sin(13*t-.006*y)+.011*sin(5*t+.024*y)
            +waist*.025*cos(.082*y+3*sin(2*t))+.021*seam*sin(16*t+y*.025))
torso=[(876,0,-5,164,114),(895,0,-5,170,113),(923,0,-4,168,107),
       (940,0,-4,162,103),(954,0,-3,166,107),(981,0,-6,159,103),
       (1011,0,-5,154,98),(1051,0,-6,147,94),(1083,0,-4,144,93),
       (1115,0,-5,145,92),(1160,0,-4,151,99),(1210,0,2,160,108),
       (1245,0,5,165,112),(1274,0,2,167,108),(1305,0,1,169,101),
       (1342,0,0,177,92),(1366,0,-2,184,76),(1382,0,-6,158,71),
       (1395,0,-4,104,65),(1404,0,-2,70,58)]
loft('Linen',torso,trunk,56,knit)
loft('Linen',[(876,0,-4,165,115),(885,0,-4,170,116),(907,0,-5,172,114),(920,0,-5,171,110)],trunk,60)
loft('Stripe',[(887,0,-4,171,117),(892,0,-4,172,117)],trunk,60)
def chest_z(x,y):
    for i,(h,c,z,a,b) in enumerate(torso[1:]):
        if y<=h:
            prev=torso[i];k=sat((y-prev[0])/(h-prev[0]))
            w=mix(prev[3],a,k)
            return mix(prev[2],z,k)+mix(prev[4],b,k)*sqrt(max(0,1-(x/w)**2))+3
    return 56
def fastener(x,y,z,w=4):
    oval('Pearl',x,y,z,w,w,1.5,'Chest')
    for u in [-.8,.8]:
        for v in [-.8,.8]:
            oval('Fold',x+u,y+v,z+1.49,.38,.38,.22,'Chest',6)

# Tucked Oxford shirt with a raised button placket and rolled collar.
for s in [-1,1]:
    panel=[]
    for i in range(38):
        f=i/37;y=1241+162*f
        row=[]
        for j in range(22):
            u=j/21
            x=s*(f**.81)*(88-26*f**6)*u
            z=chest_z(x,y)+4+sin(13*u-3*f)*1.35+(1-u)**2*3
            row.append((x,y,z))
        panel.append(row)
    sheet('Oxford',panel,trunk,False,False)
    seam=[r[-1] for r in panel]
    curve('Rib',seam,[8.5-6*sat((y-1360)/39) for x,y,z in seam],trunk,14)
    curve('Stripe',[(x,y,z+7.35) for x,y,z in seam if y<1371],2.18,trunk,10)
    # The collar runs around the nape and curls toward a sewn-down tip.
    start=[(4,1386,80),(20,1401,69),(40,1418,49),(53,1422,21),
           (55,1420,-6),(43,1415,-32),(26,1415,-42),(0,1415,-47)]
    finish=[(4,1386,88),(45,1333,114),(71,1378,87),(73,1395,40),
            (76,1393,-6),(58,1391,-39),(33,1393,-58),(0,1394,-61)]
    lapel=[]
    for i in range(36):
        t=i/35
        a=spline(start,t);b=spline(finish,t)
        row=[]
        for j in range(14):
            u=j/13;v=sin(pi*u);x,y,z=[mix(m,n,u) for m,n in zip(a,b)]
            row.append((s*(x+3*v*sin(pi*t)), y+4.5*v,z+6*v*cos(pi*t)+4*sat(1-4*t)))
        lapel.append(row)
    sheet('Oxford',lapel,trunk,False,False)
    curve('Seam',[r[1] for r in lapel],.67,trunk)
    curve('Fold',[r[-1] for r in lapel],1.45,trunk)
    curve('Seam',[r[-2] for r in lapel],.7,trunk)
    fastener(s*45,1344,112,3.35)
    # Raised armhole rib follows the actual shoulder instead of a drawn line.
    anchors=[(s*161,1210,20),(s*153,1250,53),(s*148,1302,56),(s*142,1336,59),
             (s*139,1363,53),(s*132,1378,42),(s*129,1386,14),(s*132,1381,-41),
             (s*144,1368,-57),(s*154,1307,-52),(s*157,1250,-36)]
    binding=[spline(anchors,i/44) for i in range(45)]
    curve('Rib',binding,7,trunk,14)
    curve('Stripe',[(x-s*1.5,y+2,z+(6 if z>0 else -6)) for x,y,z in binding],1.85,trunk)
    curve('Seam',[(s*9,y,chest_z(9,y)+10.2) for y in range(1270,1392,4)],.62,trunk,7)
loft('Oxford',[(1381,0,4,61,66),(1393,0,5,56,61),(1403,0,6,52,55)],trunk,48)
fastener(0,1303,chest_z(0,1303)+12,4.7)
fastener(0,1362,chest_z(0,1362)+11,4.1)
for s,side in [(-1,'R'),(1,'L')]:
    def arm_w(x,y,z):
        return blend(y,[(803,'Hand'+side),(849,'Forearm'+side),(1026,'Forearm'+side),
                        (1107,'UpperArm'+side),(1327,'UpperArm'+side),(1394,'Clavicle'+side)])
    def sleeve(y,t):
        wrinkle=.016+.069*exp(-((y-1054)/68)**2)+.052*exp(-((y-904)/40)**2)
        return 1+.042*sin(5*t+.014*y)+.029*cos(9*t-.027*y)+wrinkle*sin(3*t+.17*y+sin(t)*2)
    sections=[(849,238,8,26,31),(872,237,4,35,40),(883,235,4,44,48),
              (895,237,3,40,47),(905,236,0,44,50),(922,234,-2,42,49),
              (963,228,-10,45,50),(1014,224,-16,45,51),(1031,221,-20,43,49),
              (1045,220,-22,46,53),(1055,219,-22,43,50),(1074,217,-23,47,51),
              (1091,211,-24,44,49),(1126,206,-20,45,52),(1173,201,-14,48,55),
              (1233,194,-10,51,59),(1287,189,-5,53,61),(1329,180,-4,57,65),
              (1353,171,-5,54,58),(1370,165,-6,44,51),(1380,157,-6,25,30),(1385,148,-9,6,8)]
    fabric=[spline(sections,j/72) for j in range(73)]
    loft('Oxford',[(y,x*s,z,a*.93,b*.965) for y,x,z,a,b in fabric],arm_w,40,sleeve)
    loft('Oxford',[(818,241*s,9,32,37),(825,241*s,9,33,37),(863,238*s,7,36,41),(869,238*s,7,37,41)],arm_w)
    loft('Seam',[(822,s*241,9,33,37),(824,s*241,9,34,38)],arm_w)
    oval('Pearl',s*272,841,16,2,4.4,4.4,'Forearm'+side)
    # Asymmetric palm, thumb pad and graduated finger lengths. Weight each
    # interphalangeal crease across the two neighbouring bones.
    loft('Skin',[(738,s*245,9,7,21),(744,s*245,9,12,32),(752,s*245,10,14,37),
                 (765,s*244,11,14.7,38),(782,s*242,12,15.8,35),(797,s*241,12,15.9,31),
                 (815,s*240,10,16,27),(836,s*240,9,19,29)],arm_w,32)
    oval('Skin',s*236,782,28,12.5,24,16,'Hand'+side,20)
    oval('Skin',s*231,781,39,11,17,13,'Hand'+side,18)
    for i,label in enumerate(('Index','Middle','Ring','Little')):
        base=751-[0,1,4,8][i]
        length=[71,78,72,57][i]
        z=38-18*i
        def digit_w(x,y,z):
            def h(k):return base-k*length
            return blend(y,[(h(.86),label+'Tip'+side),(h(.66),label+'Mid'+side),
                            (h(.56),label+'Mid'+side),(h(.35),label+side),
                            (base-7,label+side),(base+8,'Hand'+side)])
        r=[9.1,9.45,8.68,7.78][i]
        f=[(1,.16),(.983,.46),(.95,.72),(.90,.79),(.83,.77),(.76,.83),
           (.686,.78),(.56,.85),(.46,.96),(.38,.91),(.23,.98),(.04,1.08),(-.13,1.12)]
        def finger(k):
            return (base-length*k,s*(246-5*k*k+1.55*sin(k*3.14)),z+(1.35-i)*3*k)
        loft('Skin',[(*finger(k),r*w,r*.96*w) for k,w in f],digit_w,16)
        y,x,z1=finger(.868)
        nail=label+'Tip'+side
        oval('Nail',x+s*r*.686,y,z1,1.4,6.6-i*.34,4.8-i*.34,nail,14)
        oval('Skin',s*255,base+5,z,5.2,7,6.7,'Hand'+side,12)
    def thumb_w(x,y,z):
        return blend(y,[(755,'ThumbTip'+side),(772,'Thumb'+side),(785,'Thumb'+side),(804,'Hand'+side)])
    tress([(s*241,795,26),(s*234,784,37),(s*225,773,47),(s*221,761,53),
           (s*218,750,57),(s*218,741,60)],[13,13,10.7,10.2,9,8,.5],thumb_w,'Skin',18)
    oval('Nail',s*220,751,64,4.9,5.7,1.4,'ThumbTip'+side)
    def leg_w(x,y,z):
        return blend(y,[(54,'Foot'+side),(114,'Shin'+side),(409,'Shin'+side),
                       (527,'Thigh'+side),(811,'Thigh'+side),(926,'Pelvis')])
    def jeans(y,t):
        return 1+.014*cos(7*t+.015*y)+.018*sin(4*t-.004*y)+(.013+.017*exp(-((y-433)/74)**2))*cos(2*t+.089*y)
    leg=[(98,92,2,49,55),(115,92,2,51,56),(126,92,0,49,55),(138,92,0,50,57),
         (186,91,-3,51,60),(240,91,-7,54,64),(309,90,-10,59,70),(360,90,-7,60,69),
         (395,90,-2,58,67),(414,90,2,58,68),(437,90,4,62,69),(453,90,8,59,68),
         (473,90,10,61,70),(497,90,9,63,71),(523,90,4,66,74),(590,90,1,71,81),
         (652,89,-2,78,90),(720,87,-4,84,96),(781,85,-5,88,102),(816,82,-7,88,102),
         (844,69,-5,76,81),(865,47,-4,58,59),(888,35,-3,44,47)]
    # Join each trouser leg to half of the waistband without an overlapping
    # sphere at the hips. The two curved centre seams share the pelvis weight.
    jeans_rows=[]
    for y,x,z,a,b in leg[:-3]+[(847,78,-6,88,106),(875,78,-5,85,102),(912,73,-4,81,97)]:
        k=sat((y-758)/86)
        row=[]
        for j in range(49):
            t=j*pi/24
            f=jeans(y,t-pi*.5)
            X=mix(max(0,x-a*cos(t)*f),(a+x)*sin(t*.5),k)
            Z=mix(b*sin(t)*f,b*cos(t*.5),k)
            row.append((s*X,y,z+Z))
        jeans_rows.append(row if s>0 else row[::-1])
    def trousers(x,y,z):
        if y>745 and abs(x)<30:
            k=sat((y-745)/96)*sat((30-abs(x))/22)
            return {'Thigh'+side:1-k,'Pelvis':k}
        return leg_w(x,y,z)
    sheet('Indigo',jeans_rows,trousers,False,False)
    curve('DenimSeam',[(s*(x+a),y,z) for y,x,z,a,b in leg[:-3]],1.25,leg_w,5)
    loft('DenimSeam',[(98,s*92,2,50,55),(104,s*92,2,51,56)],leg_w)
    loft('Shoe',[(45,s*91,0,31,37),(131,s*91,0,32,40)],leg_w)
    def shoe_w(x,y,z):return blend(z,[(98,'Foot'+side),(160,'Toe'+side)])
    def shoe(y,t):return 1+.056*sin(t*s*2)-.04*cos(t*4)
    loft('Sole',[(2,s*91,57,43,117),(5,s*91,57,49,128),(21,s*91,57,51,130),(27,s*91,57,49,129)],shoe_w,40,shoe)
    loft('Shoe',[(21,s*91,57,49,129),(35,s*91,56,47,126),(47,s*91,52,46,120),
                 (55,s*91,47,45,103),(68,s*91,21,43,80),(79,s*91,10,41,69),
                 (94,s*91,0,39,57),(97,s*91,-2,37,47)],shoe_w,36,shoe)
    for k in range(5):
        z=63+k*11;y=87-7*k
        curve('Lace',[(s*91-22,y-4,z),(s*91,y+4,z+4),(s*91+22,y-4,z+7)],2.3,shoe_w,7)
    curve('Stripe',[(s*130,58,-24),(s*137,36,30),(s*138,47,63)],3.4,shoe_w)
# A slim, stitched leather strap hugs the shoulder and sits flat on the vest.
centres=[(-132,1373,-52),(-120,1389,-3),(-109,1388,44),(-84,1356,85),(-56,1305,115),
         (-18,1246,132),(33,1171,104),(77,1110,86),(121,1042,63),
         (153,986,38),(174,929,-8),(173,902,-59)]
back=[centres[0],(-105,1322,-83),(-44,1251,-114),(26,1158,-111),
      (86,1062,-94),(133,981,-82),(162,909,-78)]
for path,dir in [(centres,1),(back,-1)]:
    rows=[]
    for j in range(61):
        x,y,z=spline(path,j/60)
        rows.append([(x+u,y+u*.59,z+dir*(2.2-abs(u)*.21)) for u in (-10,-6,0,6,10)])
    sheet('Leather',rows,trunk,False,False)
    for edge in [-1,0]:
        curve('Piping',[r[edge] for r in rows],1.06,trunk,7)
loft('Leather',[(724,119,-99,18,33),(734,122,-96,42,72),(749,127,-92,49,83),
                (869,132,-83,50,85),(914,137,-81,40,72),(924,139,-81,36,60)],'Pelvis',32)
loft('Leather',[(811,144,-81,45,79),(830,143,-81,49,85),(900,143,-81,42,79),
               (925,142,-81,36,67)],'Pelvis',32)
loft('Piping',[(814,144,-81,47,81),(817,144,-81,48,81)],'Pelvis',32)
oval('Clasp',193,837,-76,4,11,10,'Pelvis')
def sculpt_hands():
    # Fuse the pads, palms and digits into a single smooth skin. Only the
    # temporary mesh made here is remeshed. Transfer the articulated weights
    # back by inverse distance to neighbours on the original hand surfaces.
    import bmesh
    from mathutils.kdtree import KDTree
    pts,tris,joints,_=chunks['Hands']
    lookup=KDTree(len(pts))
    for i,p in enumerate(pts):lookup.insert(p,i)
    lookup.balance()
    tmp=bpy.data.meshes.new('Palm volume')
    tmp.from_pydata(pts,[],tris)
    tmp.remesh_voxel_size=.00182
    obj=bpy.data.objects.new('Hand surface',tmp)
    scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True)
    bpy.ops.object.voxel_remesh()
    bm=bmesh.new();bm.from_mesh(obj.data)
    for _ in range(7):
        bmesh.ops.smooth_vert(bm,verts=bm.verts[:],factor=.64,use_axis_x=True,use_axis_y=True,use_axis_z=True)
    bm.to_mesh(obj.data);bm.free()
    out=[];skin=[]
    for vertex in obj.data.vertices:
        p=vertex.co;influence={}
        out.append(tuple(p))
        for _,n,r in lookup.find_n(p,7):
            for label,w in joints[n].items():
                influence[label]=influence.get(label,0)+w/(r*r+.000002)
        strongest=sorted(influence.items(),key=lambda v:-v[1])[:4]
        total=sum(w for _,w in strongest)
        skin.append({k:w/total for k,w in strongest})
    faces=[tuple(p.vertices) for p in obj.data.polygons]
    assert len(out)>6000
    chunks['Hands']=out,faces,skin,[(0,0)]*len(out)
    bpy.data.objects.remove(obj,do_unlink=True)
    bpy.context.view_layer.objects.active=rig

sculpt_hands()
for name,(verts,faces,weights,uv) in chunks.items():
    geo=bpy.data.meshes.new(name)
    geo.from_pydata(verts,[],faces)
    geo.update()
    obj=bpy.data.objects.new('Xiaohua_'+name,geo)
    scene.collection.objects.link(obj)
    obj.parent=rig
    obj.data.materials.append(materials[name])
    groups={}
    for i,d in enumerate(weights):
        for joint,w in d.items():
            if w<.00001:continue
            if joint not in groups:groups[joint]=obj.vertex_groups.new(name=joint)
            groups[joint].add([i],w,'REPLACE')
    uvmap=geo.uv_layers.new(name='PortraitUV' if name=='Portrait' else 'WeaveUV')
    for face in geo.polygons:face.use_smooth=True
    for loop in geo.loops:uvmap.data[loop.index].uv=uv[loop.vertex_index]
    obj.modifiers.new('Weighted anatomical rig','ARMATURE').object=rig
    obj.select_set(True)

# Bake short-range occlusion into the neutral pose. Ambient contact at hems,
# knuckles, collar and under the jaw remains readable without a per-frame
# screen-space pass. Use the coarse hair shell as an occluder, not every fibre.
from mathutils.bvhtree import BVHTree
verts,faces=[],[]
for name,(V,F,W,U) in chunks.items():
    if name in ('Chestnut','Shine'):continue
    offset=len(verts)
    verts.extend(V)
    faces.extend(tuple(offset+i for i in f) for f in F if name!='Hair' or max(f)<4949)
tree=BVHTree.FromPolygons(verts,faces)
def hemi(i,n):
    a=i*2.39996323;r=sqrt((i+.5)/n)
    return Vector((r*cos(a),r*sin(a),sqrt(1-r*r)))
rays=[hemi(i,24) for i in range(24)]
up=Vector((0,0,1))
for obj in scene.objects:
    if obj.type!='MESH':continue
    geo=obj.data
    if geo.name in ('Portrait','Parting','Hair','Chestnut','Shine'):continue
    tint=geo.color_attributes.new(name='Contact',type='FLOAT_COLOR',domain='POINT')
    geo.color_attributes.active_color=tint
    for v in geo.vertices:
        n=v.normal
        if n.length<.5:
            tint.data[v.index].color=(1,1,1,1)
            continue
        q=up.rotation_difference(n)
        start=v.co+n*.001
        reach=.028 if geo.name in ('Skin','Hands','Nail') else .075
        occ=0
        for r in rays:
            dist=tree.ray_cast(start,q@r,reach)[3]
            if dist is not None:occ+=1-dist/reach
        shade=max(.56,1-.64*occ/len(rays))
        tint.data[v.index].color=(shade,shade,shade,1)

# Avoid decoding a duplicate portrait in the web app, which supplies the live face.
bpy.ops.export_scene.gltf(filepath=str(root/'web/walk/xiaohua.glb'),export_format='GLB',
                         use_selection=True,use_active_scene=True,export_animations=False,export_yup=True,
                         export_skins=True,export_materials='EXPORT',export_vertex_color='ACTIVE')
# Keep a packed neutral portrait for editing the model in Blender.
portrait_image=bpy.data.images.load(str(root/'web/xiaohua.png'))
portrait_image.pack()
for mat in (materials['Portrait'],materials['Parting']):
    node=mat.node_tree.nodes.new('ShaderNodeTexImage')
    node.image=portrait_image
    bsdf=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    mat.node_tree.links.new(node.outputs['Color'],bsdf.inputs['Base Color'])
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Results/Xiaohua-Rig.blend'),compress=True)
print('GUIDE',len(arm.bones),'bones',sum(len(a[0]) for a in chunks.values()),'vertices')
