import * as T from './three.js'
import {pave,surface,facadeMaterial,lakeReflection} from './surfaces.js'
import {center,distance} from './routes.js'

const white=new T.Color('#ffffff')
const clamp=n=>Math.min(1,Math.max(0,n))
export function elevation(site,x,z){
 if(site!=='wushan')return 0
 // Schematic hill at the steps. The rest of the terrain is at datum.
 return 13*clamp((778-x)/84)*clamp((x-550)/80)*clamp((120-Math.abs(z-1912))/80)
}

export class Batch {
 vertices=[];rgb=[];uv=[]
 tri(a,b,c,color=white,u=[0,0],v=[1,0],w=[1,1]){
  this.vertices.push(...a,...b,...c)
  this.uv.push(...u,...v,...w)
  for(let i=0;i<3;i++)this.rgb.push(color.r,color.g,color.b)
 }
 quad(a,b,c,d,color=white,x=1,y=1){
  this.tri(a,b,c,color,[0,0],[x,0],[x,y])
  this.tri(a,c,d,color,[0,0],[x,y],[0,y])
 }
 surface(rings,height,color){
  const loops=rings.map(r=>r.map(([x,z])=>new T.Vector2(x,z)))
  const faces=T.ShapeUtils.triangulateShape(loops[0],loops.slice(1))
  const xyz=loops.flat().map(({x,y})=>[x,typeof height==='function'?height(x,y):height,y])
  for(const [a,b,c] of faces)this.tri(xyz[c],xyz[b],xyz[a],color)
 }
 build(scene,material,cast=false){
  if(!this.vertices.length)return
  const g=new T.BufferGeometry()
  g.setAttribute('position',new T.Float32BufferAttribute(this.vertices,3))
  g.setAttribute('color',new T.Float32BufferAttribute(this.rgb,3))
  g.setAttribute('uv',new T.Float32BufferAttribute(this.uv,2))
  g.computeVertexNormals()
  material.side=T.DoubleSide
  material.vertexColors=true
  const mesh=new T.Mesh(g,material)
  mesh.castShadow=cast
  mesh.receiveShadow=true
  scene.add(mesh)
  return mesh
 }
}

export function ribbon(batch,pts,width,height,hex,joins=true,hill=false){
 const r=width/2, col=new T.Color(hex)
 const at=(x,z)=>[x,height(x,z),z]
 // A wide junction can straddle the foot of the hill. Split its triangles
 // exactly at the grade break, or the road floats above the landing.
 const face=points=>{
  if(hill&&points.some(p=>p[0]<778)&&points.some(p=>p[0]>778)){
   for(const s of [-1,1]){
    const poly=[]
    points.forEach((a,i)=>{
     const b=points[(i+1)%points.length]
     if((a[0]-778)*s>=0)poly.push(a)
     if((a[0]-778)*(b[0]-778)<0){
      const u=(778-a[0])/(b[0]-a[0])
      poly.push(at(778,a[2]+u*(b[2]-a[2])))
     }
    })
    for(let j=2;j<poly.length;j++)batch.tri(poly[0],poly[j-1],poly[j],col)
   }
  }else if(points.length===4)batch.quad(...points,col)
  else batch.tri(...points,col)
 }
 for(let i=1;i<pts.length;i++){
  const [x,z]=pts[i-1],[u,v]=pts[i],l=Math.hypot(x-u,z-v)
  if(l<.01)continue
  const a=(z-v)*r/l,b=(u-x)*r/l
  face([at(x-a,z-b),at(x+a,z+b),at(u+a,v+b),at(u-a,v-b)])
 }
 if(joins)for(const [x,z] of pts){
  const mid=at(x,z)
  let p=at(x+r,z)
  for(let i=1;i<=10;i++){
   const t=i*.2*Math.PI,next=at(x+Math.cos(t)*r,z+Math.sin(t)*r)
   face([mid,next,p]);p=next
  }
 }
}
export function landscape(scene,data){
 const {site,size}=data,ground=new Batch(),paving=new Batch(),roof=new Batch()
 const lawn=new Batch(),roadway=new Batch(),pavers=new Batch(),sidewalk=new Batch(),slate=new Batch(),water=new Batch(),brickCaps=new Batch()
 const walls=[new Batch(),new Batch(),new Batch()],adj=(x,z)=>elevation(site,x,z)
 const at=y=>(x,z)=>y+adj(x,z)
 const color=hex=>new T.Color(hex)
 const stone=color('#f4ebd9')
 const [cx,cz]=size.map(n=>n/2)
 const floor=new T.PlaneGeometry(13000,13000).rotateX(-Math.PI/2)
 const mesh=new T.Mesh(floor,new T.MeshLambertMaterial({color:'#a5c994'}))
 mesh.position.set(cx,-.14,cz);mesh.name='surroundings';scene.add(mesh)
 for(const p of data.boundary)lawn.surface(p,0,color('#f3ffee'))
 for(const p of data.green)lawn.surface(p,.012,color('#b3d397'))
 for(const p of data.water){
  ground.surface(p,.06,color('#518e81'))
  water.surface(p,.077,color('#ffffff'))
  ribbon(paving,[...p[0],p[0][0]],1.7,()=>.08,'#e6d8ae')
 }
 if(site==='wushan'){
  for(let x=550;x<778;x+=4)for(let z=1792;z<2032;z+=4){
   const f=(i,j)=>[i,adj(i,j)+.01,j]
   lawn.quad(f(x,z),f(x,z+4),f(x+4,z+4),f(x+4,z),color('#eaf5d4'))
  }
  pavers.surface([[[851,1886],[925,1886],[930,1987],[856,1987]]],.16,color('#edece9'))
  for(const x of [878,908]){
   for(const z of [1935,1965]){
    lawn.surface([[[x-6,z-11],[x+6,z-11],[x+6,z+11],[x-6,z+11]]],.177,color('#b6df95'))
   }
  }
 }
 if(site==='town'){
  const ring=Array.from({length:64},(_,i)=>[673+23*Math.cos(i*Math.PI/32),874+23*Math.sin(i*Math.PI/32)])
  lawn.surface([ring],.156,color('#d3efac'))
  ribbon(sidewalk,[...ring,ring[0]],1.73,()=>.159,'#f9f7f6',false)
  ribbon(paving,[...ring,ring[0]],.16,()=>.167,'#dfd4bd',false)
 }
 for(const [p,kind] of data.sports){
  const r=p[0],minX=Math.min(...r.map(q=>q[0])),maxX=Math.max(...r.map(q=>q[0]))
  const minZ=Math.min(...r.map(q=>q[1])),maxZ=Math.max(...r.map(q=>q[1]))
  const big=kind==='soccer'||maxZ-minZ>100
  ground.surface(p,.07,color(big?'#c77857':kind==='basketball'?'#ca9277':'#4fb19c'))
  const [x,z]=center(p)
  let scale=big?.79:.89
  const line=r.map(([a,b])=>[x+(a-x)*scale,z+(b-z)*scale])
  if(big)ground.surface([line],.08,color('#6fb36a'))
  ribbon(paving,[...line,line[0]],.45,()=>.09,'#fff9d8')
  const rad=Math.min(maxX-minX,maxZ-minZ)*.11
  const circle=Array.from({length:33},(_,i)=>[x+rad*Math.sin(i*Math.PI/16),z+rad*Math.cos(i*Math.PI/16)])
  ribbon(paving,circle,.45,()=>.09,'#fffce5',false)
 }
 for(const [w,poly] of data.roads){
  const line=[poly[0]]
  for(let i=1;i<poly.length;i++){
   const p=poly[i-1],q=poly[i]
   const n=Math.ceil(distance(p,q)/(site==='wushan'&&Math.abs(p[1]-1912)<245?4:14))
   for(let k=1;k<=n;k++)line.push([p[0]+(q[0]-p[0])*k/n,p[1]+(q[1]-p[1])*k/n])
  }
  const asphalt=w>=5.8&&w<11
  const hill=site==='wushan'&&line.some(([x,z])=>Math.abs(x-778)<18&&Math.abs(z-1912)<140)
  ribbon(sidewalk,line,w+(asphalt?3.5:1.1),at(.12),'#f4f6f9',true,hill)
  ribbon(asphalt?roadway:pavers,line,w,at(asphalt?.15:.144),'#f5f6f5',true,hill)
  if(w>=5.8&&w<11){
   for(const side of [-1,1]){
    const sideLine=line.map(([x,z],i)=>{
     const a=line[Math.max(0,i-1)],b=line[Math.min(line.length-1,i+1)],m=(w/2-.19)*side/(distance(a,b)||1)
     return [x+(b[1]-a[1])*m,z-(b[0]-a[0])*m]
    })
    ribbon(paving,sideLine,.093,at(.162),'#e4e1ca',false)
    for(let i=1;i<sideLine.length;i++){
     const a=sideLine[i-1],b=sideLine[i]
     if(hill&&Math.abs(a[0]-778)<6&&Math.abs(a[1]-1912)<7)continue
     const len=distance(a,b)||1,dx=(b[1]-a[1])*side/len,dz=(a[0]-b[0])*side/len
     const edge=(p,s,y)=>[p[0]+dx*s,adj(...p)+y,p[1]+dz*s]
     const curb=color('#b2ae9e')
     paving.quad(edge(a,.21,.14),edge(b,.21,.14),edge(b,.21,.254),edge(a,.21,.254),curb)
     paving.quad(edge(a,.21,.254),edge(b,.21,.254),edge(b,.42,.254),edge(a,.42,.254),stone)
     paving.quad(edge(a,.42,.254),edge(b,.42,.254),edge(b,.42,.12),edge(a,.42,.12),curb)
    }
   }
   let step=0
   for(let i=1;i<line.length;i++){
    const [x,z]=line[i-1],[u,v]=line[i],len=distance(line[i-1],line[i])
    for(;step<len;step+=6){
     const p=s=>[x+(u-x)*s/len,z+(v-z)*s/len]
     ribbon(paving,[p(step),p(Math.min(step+2,len))],.11,at(.167),'#efe9cb',false)
    }
    step-=len
   }
  }
 }
 if(site==='wushan'){
  // Transition from the approach pavement to the tread at the foot of the hill.
  sidewalk.quad([778,.32,1906.5],[778,.32,1917.5],[781,.151,1917.5],[781,.151,1906.5],color('#d5dadd'))
  for(let i=0;i<108;i++){
   const x=778-i*84/108,y=.32+adj(x,1912),a=x-84/108
   sidewalk.quad([x,y,1906.5],[a,y,1906.5],[a,y,1917.5],[x,y,1917.5],i%9?color('#d5dadd'):color('#a2a6a5'))
   roof.quad([x,y-.16,1906.5],[x,y,1906.5],[x,y,1917.5],[x,y-.16,1917.5],color('#818080'))
   paving.quad([x,y+.003,1906.5],[x-.08,y+.003,1906.5],[x-.08,y+.003,1917.5],[x,y+.003,1917.5],color('#c4c6c4'))
   for(let j=1;j<=6;j++){
    const z=1906.5+j*1.56
    paving.quad([x,y+.005,z],[a,y+.005,z],[a,y+.005,z+.019],[x,y+.005,z+.019],color('#545759'))
   }
  }
 }
 for(const [width,pts] of data.decks){
  ribbon(paving,pts,width+1.2,at(.17),'#e9d4b0',false)
  for(let i=1;i<pts.length;i++){
   const [x,z]=pts[i-1],[a,b]=pts[i],len=distance(pts[i-1],pts[i])
   if(len<.01)continue
   for(const side of [-1,1]){
    const dx=side*(b-z)*(width+.64)/len/2,dz=side*(x-a)*(width+.64)/len/2
    const v=(u,y)=>[x+(a-x)*u+dx,y,z+(b-z)*u+dz]
    for(let j=0;j<Math.ceil(len/2);j++){
     const f=j/Math.ceil(len/2)
     roof.quad(v(f,.15),v(f,1.17),v(f+.16/len,1.17),v(f+.16/len,.15),stone)
    }
    roof.quad(v(0,1.03),v(0,1.21),v(1,1.21),v(1,1.03),stone)
   }
  }
 }
 const palette=site==='wushan'?['#eadcb9','#ead8ae','#c99875','#e9ddc8','#d9c5a5']:
   site==='town'?['#c9805f','#b4654b','#ba7158','#c88266']:['#b56e54','#a86048','#be725e','#c48367']
 const labelHeights=[]
 data.buildings.forEach(([poly,h,name],i)=>{
  const [x,z]=center(poly)
  if(name==='E3图书馆'&&site==='international'||site==='town'&&name==='体育馆'){
   labelHeights.push([x,z,33])
   return
  }
  const classic=site==='wushan'&&(/^(1|12|6|7|8|9|2|3|4|5)号楼/.test(name)||i%4===0)
  const brick=name.includes('红楼')||name==='12号楼'||name.startsWith('T3')
  const top=h+adj(x,z),tint=color(name.startsWith('T3')?'#a2655e':brick?'#b25d40':palette[i%palette.length])
  const wall=walls[brick?1:site==='international'?2:site==='town'?1:0]
  const cap=color(classic?'#8dc4a4':i%5===0?'#91b7be':'#b6b5a8')
  for(const r of poly){
   for(let j=0;j<r.length;j++){
    const a=r[j],b=r[(j+1)%r.length],len=distance(a,b)
    const p=(v,y)=>[v[0],y,v[1]]
    const base=top-h
    const floors=Math.max(1,Math.round(h/3.9)),bays=Math.max(1,Math.round(len/(name.startsWith('T3')?2.55:site==='international'?4.6:3.55)))
    wall.quad(p(a,base+.55),p(b,base+.55),p(b,top),p(a,top),tint,bays,floors)
    roof.quad(p(a,base-13),p(b,base-13),p(b,base+.55),p(a,base+.55),color('#958d80'))
    roof.quad(p(a,top-.8),p(b,top-.8),p(b,top+.15),p(a,top+.15),stone)
    if(len>5){
     // Recesses, horizontal slabs and brick piers catch real directional shadows.
     const u=(b[0]-a[0])/len,v=(b[1]-a[1])/len
     const V=(along,d,y)=>[a[0]+along*u-d*v,y,a[1]+along*v+d*u]
     for(let floor=1;floor<=floors;floor++){
      const y=base+.55+floor*(h-.55)/floors
      const r=floor===floors?.64:site==='wushan'?.24:.37
      roof.quad(V(0,-r,y),V(len,-r,y),V(len,r,y),V(0,r,y),stone)
      for(const d of [-r,r])roof.quad(V(0,d,y-.16),V(len,d,y-.16),V(len,d,y),V(0,d,y),floor===floors?stone:tint)
     }
     if(brick||site==='international'||name==='1号楼'){
      const post=site==='international'?.52:name.startsWith('T3')?.21:.32
      for(let k=0;k<=bays;k++){
       const t=k*len/bays
       for(const dir of [-1,1]){
        brickCaps.quad(V(t-post,dir*.46,base),V(t+post,dir*.46,base),V(t+post,dir*.46,top),V(t-post,dir*.46,top),tint,.36,h/1.7)
        roof.quad(V(t+dir*post,-.46,base),V(t+dir*post,.46,base),V(t+dir*post,.46,top),V(t+dir*post,-.46,top),tint)
       }
      }
     }
    }
    if(classic&&r===poly[0]&&poly.length===1&&name!=='12号楼'){
     const rise=v=>[x*.27+v[0]*.73,top+3,z*.27+v[1]*.73]
     slate.quad(p(a,top+.15),p(b,top+.15),rise(b),rise(a),cap,len/4,2)
    }
   }
  }
  if(classic&&poly.length===1&&name!=='12号楼')roof.surface([poly[0].map(([u,v])=>[x*.27+u*.73,z*.27+v*.73])],top+3,cap)
  else roof.surface(poly,top+.15,cap)
  labelHeights.push([x,z,top+3])
 })
 const solid=()=>new T.MeshLambertMaterial()
 const grass=pave(scene,lawn,'grass_ground',7,[.92,1.82,.94])
 if(grass)grass.material.onBeforeCompile=shader=>{
  shader.fragmentShader=shader.fragmentShader.replace('#include <color_fragment>',`
   #include <color_fragment>
   vec3 scatter=texture2D(map,mat2(.25,.09,-.09,.25)*vMapUv).rgb;
   diffuseColor.rgb*=clamp(vec3(.71,.8,.74)+scatter*1.74,.71,1.29);
   diffuseColor.rgb*=.97+.042*sin(vMapUv.x*5.+vMapUv.y*1.5);
  `)
 }
 pave(scene,pavers,'granite_tile_02',3.02,[3.68,5.46,8.92])
 pave(scene,sidewalk,'concrete_pavement',4.8,[1.31,1.42,1.53])
 pave(scene,roadway,'asphalt_01',5,[1.18,1.39,1.67])
 slate.build(scene,new T.MeshLambertMaterial({map:surface('grey_roof_tiles'),color:new T.Color().setRGB(1.13,1.64,2.05)}),true)
 brickCaps.build(scene,new T.MeshLambertMaterial({map:surface('brick_wall_001'),color:new T.Color().setRGB(4.3,6.2,8.1)}),true)
 scene.userData.water=lakeReflection(scene,water)
 ground.build(scene,solid())
 const pathMesh=paving.build(scene,solid())
 // Draw elevated ribbons over the ground, with stable depth at campus scale.
 pathMesh.material.polygonOffset=true
 pathMesh.material.polygonOffsetFactor=-1
 pathMesh.material.polygonOffsetUnits=-2
 roof.build(scene,solid(),true)
 walls.forEach((batch,i)=>{if(batch.vertices.length)batch.build(scene,facadeMaterial(i,scene.userData.daylight),true)})
 return labelHeights
}

