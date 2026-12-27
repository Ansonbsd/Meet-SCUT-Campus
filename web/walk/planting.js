import * as T from './three.js'
import {elevation} from './architecture.js'
import {distance} from './routes.js'
import {surface} from './surfaces.js'

function generator(seed){
 return ()=>((seed=Math.imul(1664525,seed)+1013904223>>>0)/4294967296)
}

// One transparent branch atlas shared by the canopy cards. Layers of individual
// leaflets create the gaps that let light through to the avenue below.
function foliage(blooms=false){
 const c=document.createElement('canvas');c.width=c.height=512
 const g=c.getContext('2d'),random=generator(blooms?139:81)
 const dot=(x,y,a,r,w,tint)=>{
  g.fillStyle=tint;g.beginPath();g.ellipse(x,y,r,w,a,0,Math.PI*2);g.fill()
 }
 function twig(x,y,l,a,n){
  const X=x+l*Math.sin(a),Y=y-l*Math.cos(a)
  g.strokeStyle=n>2?'#645843':'#726542'
  g.lineWidth=n*n*.35
  g.beginPath();g.moveTo(x,y);g.lineTo(X,Y);g.stroke()
  if(n===0){
   for(let j=0;j<21;j++){
    const angle=random()*6.28,r=random()*32,tx=X+r*Math.cos(angle),ty=Y+r*Math.sin(angle)
    const bright=Math.floor(116+122*random()+34*(.5-ty/512))
    const warm=random()>.73
    dot(tx,ty,angle+.6,3.8+random()*6,1.7+random()*3,'rgb('+Math.floor(bright*(warm?1.07:.91))+','+bright+','+Math.floor(bright*(warm?.58:.84))+')')
    if(blooms&&j===0)dot(tx,ty,0,4,4,'#fff9e9')
   }
  }else{
   for(const k of [-1,0,1])twig(X,Y,l*(.58+.14*random()),a+k*(.46+.37*random())+.45*(random()-.5),n-1)
  }
 }
 for(let i=0;i<7;i++)twig(256,316,77+random()*28,(i-3)*.76,4)
 const tex=new T.CanvasTexture(c);tex.colorSpace=T.SRGBColorSpace;tex.anisotropy=3
 return tex
}

function cluster(random,layers,shrub=false){
 const vertices=[],uv=[],rgb=[]
 function panel(x,y,z,size,angle,pitch){
  const d=Math.sin(angle),a=Math.cos(angle)
  const corners=[[-1,-1],[1,-1],[1,1],[-1,1]]
  const light=(shrub?.99:.89)+random()*.43
  for(const k of [0,1,2,0,2,3]){
   const [u,v]=corners[k],w=size*(shrub?.73:.58)
   vertices.push(x+w*(a*u+v*d*Math.sin(pitch)),y+v*size*.51*Math.cos(pitch),z+w*(d*u-v*a*Math.sin(pitch)))
   uv.push((u+1)*.5,(v+1)*.5)
   const f=light*(v>0?1.44:.46)
   rgb.push(f*(v>0?1.08:.87),f,f*(v>0?.95:1.12))
  }
 }
 for(let i=0;i<layers;i++){
  const a=i*2.399+.43*random()
  const r=i<3?0:.18+random()*.27
  const h=i<3?.14:random()*.39-.12
  panel(r*Math.cos(a),h,r*Math.sin(a),i<3?1.12:.39+random()*.45,a,i===2?1.25:(i%2?1:-1)*(.21+random()*.57))
 }
 const g=new T.BufferGeometry()
 g.setAttribute('position',new T.Float32BufferAttribute(vertices,3))
 g.setAttribute('uv',new T.Float32BufferAttribute(uv,2))
 g.setAttribute('color',new T.Float32BufferAttribute(rgb,3))
 g.computeVertexNormals()
 return g
}

function instances(scene,geo,material,items,cast=true){
 if(!items.length)return
 const m=new T.InstancedMesh(geo,material,items.length)
 const node=new T.Object3D()
 for(let i=0;i<items.length;i++){
  const [x,y,z,sx,sy,sz,angle,color,roll]=items[i]
  node.position.set(x,y,z);node.scale.set(sx,sy,sz);node.rotation.set(0,angle||0,roll||0)
  node.updateMatrix();m.setMatrixAt(i,node.matrix)
  if(color)m.setColorAt(i,new T.Color(color))
 }
 m.castShadow=cast;m.receiveShadow=true
 m.computeBoundingSphere()
 scene.add(m);return m
}

export function groves(scene,data){
 const random=generator(602),site=data.site,tiles=new Map()
 const trees=data.trees.filter(p=>!data.stops.some(s=>distance(p,data.nodes[s.node])<7))
 const shrubs=[],flowers=[],posts=[],lenses=[],bench=[],shade=[]
 const heights=(x,z)=>elevation(site,x,z)
 const green=['#729347','#69994b','#66914f','#859f51','#93b65c','#88b460','#588e58','#85a44b','#569355']
 function groundShade(x,z,r){
  const stair=site==='wushan'&&x>=550&&x<=779&&Math.abs(z-1912)<117
  if(!stair)shade.push([x,.183,z,r,1,r*.88,random()*6])
 }
 function hedge(x,z,y=0,h=.83){
  shrubs.push([x,heights(x,z)+h*.35+y,z,h*1.6,h,h*1.6,random()*6,green[Math.floor(random()*green.length)]])
  groundShade(x,z,h*2.1)
 }
 function lamp(x,z,angle){
  const y=heights(x,z)
  posts.push([x,y+2.32,z,.085,4.64,.085,0])
  posts.push([x,y+.33,z,.17,.66,.17,0])
  posts.push([x,y+4.7,z,.34,.11,.34,0])
  posts.push([x,y+5.18,z,.38,.11,.38,0])
  lenses.push([x,y+4.93,z,.235,.39,.235,angle])
 }
 function seat(x,z,a){
  const y=heights(x,z)
  for(let k=-2;k<=2;k++){
   bench.push([x+.111*k*Math.sin(a),y+.49,z+.111*k*Math.cos(a),1.98,.05,.105,a,'#926442'])
  }
  for(const k of [-1,1]){
   const X=x+.76*k*Math.cos(a),Z=z-.76*k*Math.sin(a)
   bench.push([X,y+.24,Z,.085,.48,.47,a,'#394043'])
   bench.push([X-.23*Math.sin(a),y+.63,Z-.23*Math.cos(a),.06,.64,.065,a,'#394043'])
  }
  for(const h of [.72,.875])bench.push([x-.22*Math.sin(a),y+h,z-.22*Math.cos(a),1.98,.145,.048,a,'#926442'])
 }
 function flowerBed(x,z,r){
  for(let i=0;i<32;i++){
   const a=i*2.4,R=r*Math.sqrt((i+.5)/32)
   flowers.push([x+R*Math.cos(a),heights(x,z)+.65+.27*(1-R/r),z+R*Math.sin(a),1.19,.71,1.24,a,i%5?'#ffcd37':'#eb6630'])
  }
 }
 if(site==='wushan'){
  for(const s of [-1,1]){
   for(let i=0;i<12;i++){
    const z=1886+i*8.35
    trees.push([893+s*(20.7+random()*3.4),z,1.28+random()*.23])
    if(i%3===0)lamp(893+s*17.8,z,0)
    if(i%4===1)seat(893+s*19.3,z+1,s*Math.PI/2)
   }
   for(let j=0;j<6;j++)trees.push([893+s*(12+j*8.7),1881+random()*3,1.17])
   for(let j=0;j<10;j++)trees.push([697+j*8.4,1912+s*8,1.32])
   for(let j=0;j<62;j++){
    const z=1923+j*.93
    if(z>1946&&z<1956)continue
    hedge(893+s*10.1,z,.1,.8)
    if(j%2===0)hedge(893+s*16.7,z,.1,1.26)
   }
   for(const z of [1919,1951,1976])flowerBed(893+s*14,z,3.14)
   for(let i=0;i<11;i++)hedge(893+s*(4.7+1.12*i),1956,.04,.82)
   for(let j=0;j<6;j++)trees.push([660+s*(19+j*5),1894+random()*4,1.15])
   for(let j=0;j<21;j++)hedge(696+j*3.9,1912+s*7.28,.1,1.17)
   for(let j=0;j<12;j++){
    const x=695+j*6.94+random()*1.5,z=1912+s*(6.9+random()*2.3)
    trees.push([x,z,1.22+random()*.38])
    for(let k=0;k<6;k++)hedge(x+k*.93,z+s*1.39,.05,1.16+random()*.95)
   }
   for(let j=0;j<19;j++){
    const x=893+s*(4.8+j*.83)
    const z=1954+Math.sin(j*.18)*2
    hedge(x,z,.17,1.09+random()*.46)
    for(let k=0;k<2;k++)flowers.push([x+.32*k,.78+random()*.28,z+1.2,.87,.54,.95,j,j%7?'#ffd840':'#f28736'])
   }
   for(let j=0;j<7;j++)trees.push([893+s*(11+j*2.4),1940-4*Math.sin(j),.95+random()*.39])
   for(let j=0;j<11;j++){
    const a=.36+j*.226
    hedge(668+s*7.5*Math.sin(a),1922+7.5*Math.cos(a),.13,1.12)
   }
  }
 }else if(site==='town'){
  for(let i=0;i<20;i++){
   const a=i*.095+.14
   const r=50+random()*2
   if(i>2&&i<10)continue
   trees.push([673-r*Math.cos(a),874-r*Math.sin(a),1.04])
  }
  for(const s of [-1,1])flowerBed(646+s*10,850-s*11,2.96)
  for(let j=0;j<46;j++){
   const a=.03+Math.PI*j/46
   const x=672-28*Math.cos(a),z=874-28*Math.sin(a)
   if(Math.abs((x-672)*.65-(z-874)*.76)>12)hedge(x,z,.09,.96)
  }
 }else{
  for(let i=0;i<9;i++)for(const s of [-1,1]){
   const a=712+(62+i*9)*.38,b=705+(62+i*9)*.925
   trees.push([a+s*36,b-s*14,1.1])
   if(i%3===1)lamp(a+s*19,b-s*8,0)
   for(let j=0;j<7;j++)hedge(a+s*14+j*.4,b-s*5+j,.02,.64)
  }
  for(const s of [-1,1])for(let j=0;j<47;j++){
   const offset=17+j*.32
   const x=712+132*.38+s*offset*.925,z=705+132*.925-s*offset*.38
   shrubs.push([x,.44,z,1.4,.87,1.4,j,j%3?'#ac423f':'#833439'])
   if(j%11===0)trees.push([x-2,z-5,.68+random()*.24])
  }
 }
 for(const [x,z,emphasis] of trees){
  const key=Math.floor(x/210)+Math.floor(z/210)*100
  if(!tiles.has(key))tiles.set(key,{wood:[],crown:[]})
  const {wood,crown}=tiles.get(key)
  const y=heights(x,z),h=(4.75+random()*3.25)*(emphasis||1)
  const d=h*(.82+random()*.41),rot=random()*twoPI
  groundShade(x,z,d*1.17)
  wood.push([x,y+h*.36,z,h*.031,h*.74,h*.031,rot])
  wood.push([x,y+h*.075,z,h*.04,h*.15,h*.04,rot])
  for(let i=0;i<3;i++){
   const a=rot+i*twoPI/3
   const branch=.093*h,tilt=.41+random()*.31
   wood.push([x-branch*Math.cos(a),y+h*.645,z+branch*Math.sin(a),h*.017,h*.45,h*.017,a,null,tilt])
   if(emphasis){
    const b=a+.61
    wood.push([x-branch*2.13*Math.cos(a),y+h*.81,z+branch*2.13*Math.sin(a),h*.011,h*.34,h*.011,b,null,.96])
    const size=.44+random()*.24
    crown.push([x-d*.295*Math.cos(a),y+h*(.73+random()*.21),z+d*.295*Math.sin(a),d*size,d*size*.72,d*size,a,green[Math.floor(random()*green.length)]])
   }
  }
  crown.push([x,y+h*.96,z,d,d*(.71+random()*.26),d,rot,green[Math.floor(random()*green.length)]])
  if(emphasis||random()<.146)hedge(x+.3,z+.2,0,.8+random()*.83)
 }
 const bark=surface('chinese_hackberry_bark');bark.repeat.set(1,2)
 const wood=new T.MeshLambertMaterial({color:'#968b78',map:bark})
 const leaf=new T.MeshLambertMaterial({map:foliage(),vertexColors:true,side:T.DoubleSide,alphaTest:.36,alphaToCoverage:true,emissive:'#0c1405'})
 const petal=new T.MeshLambertMaterial({map:foliage(true),vertexColors:true,side:T.DoubleSide,alphaTest:.36})
 const geo=new T.CylinderGeometry(.62,1,1,8)
 const detailed=cluster(random,15),coarse=cluster(random,3)
 const patches=[]
 for(const {wood:logs,crown} of tiles.values()){
  const trunk=instances(scene,geo,wood,logs)
  const near=instances(scene,detailed,leaf,crown)
  const far=instances(scene,coarse,leaf,crown,false)
  const {center}=near.boundingSphere
  patches.push({trunk,near,far,center})
 }
 scene.userData.forest=patches
 const c=document.createElement('canvas');c.width=c.height=96
 const g=c.getContext('2d'),falloff=g.createRadialGradient(48,48,0,48,48,48)
 falloff.addColorStop(0,'#071206c8');falloff.addColorStop(.56,'#18350e46');falloff.addColorStop(1,'#19351200')
 g.fillStyle=falloff;g.fillRect(0,0,96,96)
 instances(scene,new T.PlaneGeometry(1,1).rotateX(-Math.PI/2),
  new T.MeshBasicMaterial({map:new T.CanvasTexture(c),transparent:true,depthWrite:false,opacity:.72}),shade,false)
 const geometry=cluster(random,5,true)
 instances(scene,geometry,leaf,shrubs)
 instances(scene,geometry,petal,flowers)
 // Street furniture follows mapped road edges. Avoid gates, named stops and
 // the centre of the footway at junctions.
 for(const [width,path] of data.roads){
  if(width<5.8||width>10)continue
  let step=19
  for(let j=1;j<path.length;j++){
   const [x,z]=path[j-1],[u,v]=path[j],l=distance(path[j-1],path[j])
   if(l<.01)continue
   for(;step<l;step+=36){
    const d=width*.5+1.13
    const X=x+((u-x)*step+(v-z)*d)/l,Z=z+((v-z)*step-(u-x)*d)/l
    if(data.stops.some(s=>distance([X,Z],data.nodes[s.node])<8))continue
    if(site==='wushan'&&X>848&&X<938&&Z>1881&&Z<1995)continue
    lamp(X,Z,0)
    if(random()<.14)seat(X+(u-x)*2/l,Z+(v-z)*2/l,-Math.atan2(v-z,u-x))
   }
   step-=l
  }
 }
 instances(scene,new T.CylinderGeometry(.92,1,1,8),new T.MeshLambertMaterial({color:'#343e41'}),posts)
 instances(scene,new T.CylinderGeometry(1,.82,1,8),new T.MeshLambertMaterial({color:'#ffedc1',emissive:'#7c602c'}),lenses)
 instances(scene,new T.BoxGeometry(1,1,1),new T.MeshLambertMaterial(),bench)
}
const twoPI=2*Math.PI
