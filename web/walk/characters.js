import * as T from './three.js'
import {surface} from './surfaces.js'
import {elevation} from './architecture.js'

function group(parent,x=0,y=0,z=0){
 const node=new T.Group()
 node.position.set(x,y,z);parent.add(node)
 return node
}
function mesh(parent,geo,color,x,y,z){
 const m=new T.Mesh(geo,new T.MeshStandardMaterial({color,roughness:.79}))
 m.position.set(x,y,z);m.castShadow=m.receiveShadow=true
 parent.add(m);return m
}
function ball(p,c,x,y,z,w,h,d){
 const b=mesh(p,new T.SphereGeometry(1,20,14),c,x,y,z)
 b.scale.set(w,h,d);return b
}
function box(p,c,x,y,z,w,h,d){return mesh(p,new T.BoxGeometry(w,h,d),c,x,y,z)}
function tube(p,c,x,y,z,r,s,h){return mesh(p,new T.CylinderGeometry(r,s,h,18),c,x,y,z)}
function sign(parent,title,x,y,z,width,height,angle=0){
 const c=document.createElement('canvas');c.width=1024;c.height=192
 const ctx=c.getContext('2d')
 ctx.fillStyle='#183e48';ctx.fillRect(0,0,1024,192)
 ctx.strokeStyle=ctx.fillStyle='#f8e7ac';ctx.lineWidth=5;ctx.strokeRect(12,12,1000,168)
 ctx.font='bold 110px "Microsoft YaHei", sans-serif';ctx.textAlign='center';ctx.textBaseline='middle'
 ctx.fillText(title,512,96,965)
 const tex=new T.CanvasTexture(c);tex.colorSpace=T.SRGBColorSpace
 const m=new T.Mesh(new T.PlaneGeometry(width,height),new T.MeshBasicMaterial({map:tex,side:T.DoubleSide}))
 m.position.set(x,y,z);m.rotation.y=angle;parent.add(m)
}
function garden(scene,x,z,r){
 const planter=group(scene,x,.1,z)
 tube(planter,'#c1ad93',0,.16,0,r+.24,r+.24,.32)
 tube(planter,'#456332',0,.38,0,r,r,.16)
}
function portico(scene,x,y,z,title,width,rotation=0){
 const hall=group(scene,x,y,z);hall.rotation.y=rotation
 const old=title.includes('十')
 const windowTint=old?'#792d1b':'#243f51'
 box(hall,old?'#ad5837':'#ded3b8',0,4.6,-1,width,9,3.5)
 box(hall,windowTint,0,3.8,.7,width*.78,7.6,.3)
 for(let i=-6;i<=6;i++){
  box(hall,old?'#d7b265':'#a9a6a1',i*width*.065,4.02,.92,.09,7.9,.1)
 }
 for(const h of [4.7,6.3,7.6])box(hall,'#afac9f',0,h,.93,width*.8,.095,.1)
 for(let i=-3;i<=3;i++){
  if(i===0)continue
  const beige=old?'#e8c695':'#ebe4d5'
  tube(hall,beige,i*width/7,4.9,2,.45,.51,9)
  box(hall,beige,i*width/7,9.1,2,1.4,.5,1.4)
  box(hall,beige,i*width/7,1.34,2,1.32,.71,1.32)
 }
 for(let i=0;i<4;i++)box(hall,'#dbccb4',0,.14+i*.23,3-i*.8,width+3-i*.8,.27,8)
 box(hall,old?'#49362b':'#eee7d9',0,9.65,0,width+2,1.2,7)
 box(hall,old?'#273e36':'#bcbdaf',0,10.47,0,width+3,.42,8)
 sign(hall,title,0,9.76,3.61,old?6.8:8,1.35)
}
function tiled(parent,x,y,z,w,d,h,rot){
 const root=group(parent,x,y,z);root.rotation.y=rot
 for(const side of [-1,1]){
  const slope=box(root,'#8caba2',0,h/2,side*d/4,w,.6,Math.hypot(d/2,h))
  const slate=surface('grey_roof_tiles')
  slate.repeat.set(w/3.8,d/7)
  slope.material.map=slate
  slope.rotation.x=side*Math.atan2(h,d/2)
  box(root,'#493f36',0,0,side*d/2,w+.3,.62,.76)
 }
 box(root,'#3c4341',0,h+.2,0,w+1,.86,1)
 for(const side of [-1,1]){
  box(root,'#3c4341',side*w/2,h+.66,0,.58,1.74,1)
  const geom=new T.BufferGeometry()
  geom.setAttribute('position',new T.Float32BufferAttribute([side*w/2,0,-d/2,side*w/2,0,d/2,side*w/2,h,0],3))
  geom.computeVertexNormals()
  mesh(root,geom,'#e9b862',0,0,0).material.side=T.DoubleSide
 }
}
function internationalLibrary(scene){
 const hall=group(scene,711.7,0,705)
 hall.rotation.y=.39
 // The inverted silhouette is modelled inside the projected roof outline.
 box(hall,'#e1d4be',0,1.1,0,99,2.2,86)
 for(let level=0;level<7;level++){
  const half=35+level*2.48
  const glass=box(hall,level%2?'#234552':'#244758',0,4+level*4,0,2*half,4,90)
  glass.material.onBeforeCompile=shader=>{
   shader.uniforms.clouds={value:scene.userData.daylight}
   shader.vertexShader='varying vec3 wall;\n'+shader.vertexShader.replace('#include <begin_vertex>',
      '#include <begin_vertex>\nwall=position;')
   shader.fragmentShader='uniform sampler2D clouds;varying vec3 wall;\n'+shader.fragmentShader.replace('#include <color_fragment>',`
    #include <color_fragment>
    float viewY=-normalize(vViewPosition).y;
    float aperture=fract(wall.x/1.94);
    vec3 light=texture2D(clouds,vec2(.7+wall.x*.004,.51+viewY*.39)).rgb;
    vec3 tint=light/(light+vec3(.72));
    float sky=smoothstep(.016,.29,viewY);
    diffuseColor.rgb+=tint*vec3(.24,.31,.34)*sky;
    diffuseColor.rgb*=.8+.24*fract(17.976*sin(floor(wall.x/1.94)));
    diffuseColor.rgb*=.68+.32*smoothstep(-2.,-1.3,wall.y);
    diffuseColor.rgb*=.78+.22*smoothstep(.4,1.8,abs(wall.y));
    diffuseColor.rgb*=.76+.24*smoothstep(.025,.07,min(aperture,1.-aperture));
   `)
  }
  box(hall,'#a6957f',0,6+level*4,0,2*half+.5,.38,91)
 }
 for(const s of [-1,1]){
  for(let i=0;i<=20;i++){
   for(const face of [-1,1]){
    const beam=box(hall,i%2?'#be5319':'#cb6021',s*(15.2+i*1.88),16.1,face*47,.69,33.2,1.96)
    beam.rotation.z=-s*.534
    if(face===1)box(hall,'#783112',s*(15.2+i*1.88+.46),16.1,47.55,.18,33.2,.66).rotation.z=-s*.534
   }
  }
  const trim=box(hall,'#f2d4a2',s*14,16.1,47.3,.81,33.2,1.45)
  trim.rotation.z=-s*.534
 }
 for(let i=-18;i<=18;i++)box(hall,'#97a69f',i*1.94,16,45.2,.11,27.9,.29)
 for(let i=1;i<=6;i++)box(hall,'#677173',0,2+i*4,45.34,68+i*5,.29,.54)
 for(let i=-3;i<=3;i++)box(hall,'#192f3d',i*1.54,4.55,45.22,.12,4.7,.33)
 box(hall,'#162e36',0,3.9,45.56,11.2,3.8,.38)
 for(let i=-4;i<=4;i++)box(hall,'#a1a8a7',i*1.36,3.9,45.79,.105,3.8,.18)
 box(hall,'#e6e1cf',0,5.95,47.1,12.5,.2,4.5)
 box(hall,'#727870',0,5.7,47.2,12.25,.22,4)
 for(let i=-1;i<=1;i+=2){
  for(let j=0;j<5;j++){
   box(hall,'#747269',i*13.3,.65,58+j*16,.14,1.25,.14)
   box(hall,'#f2ecd4',i*13.3,1.38,58+j*16,.23,.36,.23)
  }
  for(let k=0;k<4;k++)box(hall,'#d1d5d1',i*(4.25+k*.89),1.91,50.5,.072,.066,12).rotation.x=.19
 }
 box(hall,'#af592c',0,30.43,0,125,1.27,97)
 box(hall,'#ede7db',0,30.99,0,123,.42,96)
 for(let i=0;i<9;i++)box(hall,'#ddd0b3',0,2.08-i*.238,46+i*1.25,26,.26,3)
 const walk=box(hall,'#ffffff',0,.108,98,25,.132,88)
 walk.material.map=surface('concrete_pavement');walk.material.map.repeat.set(4,16)
 walk.material.color.setRGB(1.67,1.85,1.93)
 for(const s of [-1,1]){
  box(hall,'#c1b99f',s*12.54,.26,98,.47,.28,88)
  for(let i=0;i<19;i++)box(hall,'#a49682',s*7.45,.197,57+i*4.55,9.7,.05,.21)
 }
 sign(hall,'图 书 馆',0,29.9,48.64,16,2.27)
 const tower=group(scene,640,0,486)
 tower.rotation.y=.39
 box(tower,'#c68668',0,21.5,0,9,43,9)
 box(tower,'#e6d2b6',0,43,0,10,.9,10)
 tiled(tower,0,44,0,10,10,4,0)
 ball(tower,'#f7eec6',0,37,4.52,2.6,2.6,.2)
 box(tower,'#334549',0,37.9,4.78,.23,1.9,.14)
 box(tower,'#334549',.71,37,4.78,1.6,.23,.14)
}
function townLibrary(scene){
 portico(scene,620,0,837,'图 书 馆',22,.92)
 const lobby=group(scene,620,0,837)
 lobby.rotation.y=.92
 box(lobby,'#373938',0,6.8,3.61,20,.51,2.6)
 for(const s of [-1,1]){
  for(let j=0;j<4;j++){
   box(lobby,'#eee2cd',s*(2.9+j*2.11),3.99,4.45,.265,5.68,.44)
  }
  box(lobby,'#b9b7ae',s*10.13,.97,6.39,.53,1.35,8.1).rotation.x=.097
 }
 // Brick end pier, gold lettering and open upper gallery in the reference view.
 const pier=group(scene,612.45,0,877.62)
 pier.rotation.y=1.51
 const stone=box(pier,'#d68678',0,14.6,0,7.45,29.2,4.7)
 stone.material.map=surface('brick_wall_001');stone.material.map.repeat.set(3,15)
 const c=document.createElement('canvas');c.width=192;c.height=576
 const g=c.getContext('2d')
 g.font='bold 168px "Microsoft YaHei",sans-serif';g.textAlign='center'
 g.fillStyle='#ffe496';g.shadowColor='#351a13';g.shadowOffsetX=4;g.shadowOffsetY=7
 ;[...'图书馆'].forEach((v,i)=>g.fillText(v,96,i*185+153,176))
 const gold=new T.CanvasTexture(c);gold.colorSpace=T.SRGBColorSpace
 const name=new T.Mesh(new T.PlaneGeometry(2.1,6.3),new T.MeshBasicMaterial({map:gold,transparent:true}))
 name.position.set(0,22.6,2.37);pier.add(name)
 const arc=[[609.2,881.2],[609.2,867.7],[611.8,852.8],[616.9,838.4],[626.8,824.4],[640.2,813.2],[657.9,804.9]]
 for(let i=1;i<arc.length;i++){
  const [x,z]=arc[i-1],[u,v]=arc[i],span=Math.hypot(u-x,v-z)
  const ledge=group(scene,(x+u)/2,28,(z+v)/2)
  ledge.rotation.y=Math.atan2(z-v,u-x)
  box(ledge,'#9a5540',0,2.55,0,span+.33,.67,2.7)
  box(ledge,'#82412e',0,1.14,0,.66,2.36,1.42)
  box(ledge,'#82412e',-span/2,1.14,0,.66,2.36,1.42)
  for(let k=1;k<7;k++){
   const y=-27.45+3.917*k
   box(ledge,'#c79a87',0,y,.57,span+.06,.115,.46)
   box(ledge,'#764a43',0,y-.22,.45,span+.12,.27,.47)
  }
 }
 const letters=group(scene,660,.21,863)
 letters.rotation.y=.883
 // Low freestanding lawn lettering in front of the library.
 const cream='#fffbeb'
 box(letters,'#b9bab3',0,.14,0,17,.27,.86)
 for(const [x,y,w,h] of [[-7,1.74,.5,3],[-7,3.02,1.4,.42],[-7,.48,1.4,.42],
   [-1,3,2,.46],[-1.8,2.36,.48,1.39],[-1,1.77,2,.45],[-.2,1.12,.48,1.38],[-1,.48,2,.46],
   [1.39,3,1.97,.46],[.61,1.72,.47,2.93],[1.39,.48,1.97,.46],
   [3,1.74,.48,3],[4.54,1.74,.48,3],[3.78,.48,2,.46],[6.3,1.74,.5,3],[6.3,3,2.25,.46]]){
  box(letters,cream,x,y,0,w,h,.48)
 }
 const heart=new T.Shape()
 heart.moveTo(0,0);heart.bezierCurveTo(-4,3.2,-1.25,4,0,2.64)
 heart.bezierCurveTo(1.25,4,4,3.2,0,0)
 mesh(letters,new T.ExtrudeGeometry(heart,{depth:.5,bevelSize:.045,bevelThickness:.05,bevelSegments:3}),'#c72d35',-4.15,.24,-.23)
}

function sportHall(scene){
 const hall=group(scene,481,0,626)
 box(hall,'#ac8264',0,6,0,70,12,98)
 box(hall,'#334a53',0,9,0,71,7,100)
 const steel='#a7afb4'
 for(const side of [-1,1]){
  for(let i=-8;i<=8;i++)box(hall,steel,36*side,6.5,i*6,.78,13,.63)
  for(let i=-6;i<=6;i++)box(hall,steel,i*5.7,6.5,50.6*side,.78,13,.83)
 }
 for(const [w,d,angle] of [[39,53,0],[53,39,Math.PI/2],[39,53,Math.PI],[53,39,Math.PI*1.5]]){
  const panel=group(hall,0,0,0);panel.rotation.y=angle
  const geo=new T.BufferGeometry()
  geo.setAttribute('position',new T.Float32BufferAttribute([-w,13,d,w,13,d,4,31,4,-4,31,4],3))
  geo.setIndex([0,1,2,0,2,3]);geo.computeVertexNormals()
  const roof=mesh(panel,geo,'#9ba4aa',0,0,0)
  roof.material.side=T.DoubleSide
  for(let i=-10;i<=10;i++){
   const a=new T.Vector3(w*i/10,13,d),b=new T.Vector3(4*i/10,31.15,4)
   const bar=tube(panel,'#747e82',0,0,0,.093,.093,a.distanceTo(b))
   bar.position.lerpVectors(a,b,.5)
   bar.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),b.sub(a).normalize())
  }
 }
 box(hall,'#354e54',0,31,0,9,2.1,9)
 box(hall,steel,0,32,0,11,.8,11)
 sign(hall,'体育馆',0,10.8,51.1,13,2.2)
}
export function details(scene,data){
 const {site}=data
 if(site==='wushan'){
  const stone='#c0b4a2',bronze='#58655d'
  // Static monument and plinth in the entrance square.
  const p=group(scene,893,.1,1950)
  for(let i=0;i<3;i++)box(p,stone,0,.19+.37*i,0,7-i,.38,6-i)
  box(p,'#acc3b3',0,2.23,0,3.6,2.38,3.3)
  box(p,stone,0,3.54,0,4.15,.3,3.7)
  for(const s of [-1,1]){
   tube(p,bronze,s*.35,4.51,0,.29,.21,1.64)
   ball(p,bronze,s*.35,3.82,.13,.24,.14,.44)
   ball(p,bronze,s*.66,6.12,0,.19,.73,.23).rotation.z=.13*s
   const arm=ball(p,bronze,s*.76,5.42,.19,.168,.44,.19)
   arm.rotation.x=-.49
   ball(p,bronze,s*.76,5.08,.35,.112,.17,.112)
  }
  tube(p,bronze,0,5.92,0,.72,.65,1.94).scale.z=.62
  tube(p,bronze,0,6.89,0,.19,.245,.42)
  ball(p,bronze,0,7.23,.035,.322,.424,.35)
  ball(p,'#465049',0,7.51,-.036,.321,.189,.344)
  ball(p,bronze,0,7.01,.22,.223,.207,.151)
  for(const s of [-1,1]){
   box(p,'#253d38',s*.21,6.48,.46,.18,.89,.12).rotation.z=-s*.43
   ball(p,'#363c39',s*.121,7.27,.358,.065,.027,.033)
   ball(p,bronze,s*.12,7.323,.363,.12,.034,.035)
   ball(p,bronze,s*.302,7.2,0,.062,.108,.078)
   for(const k of [0,1,2])ball(p,'#203936',s*.08,5.6+k*.22,.47,.045,.045,.025)
   for(const z of [1919,1951,1976]){
    garden(scene,893+s*14,z,3.3)
   }
  }
  ball(p,bronze,0,7.14,.398,.082,.127,.084)
  tube(p,bronze,-.76,4.39,.35,.043,.043,1.55)
  ball(p,'#343f38',0,7.038,.385,.13,.022,.016)
  for(let i=0;i<4;i++)box(p,'#d1d3c2',0,1.26+i*.69,0,3.76,.095,3.42)
  sign(p,'中山先生',0,2.43,1.67,2.7,.75)
  const gate=group(scene,908,.23,2182)
  box(gate,stone,0,1.42,0,16,2.85,2.6)
  sign(gate,'华 南 理 工 大 学',0,1.6,1.33,14,2.16)
  ball(scene,'#9e8977',235,2.7,710,3.5,4.4,2.9)
  portico(scene,889,0,1860,'一 号 楼',24,.069)
  portico(scene,659,13,1886,'十 二 号 楼',20,.066)
  portico(scene,934,0,2054,'图 书 馆',28,-Math.PI/2)
  tiled(scene,659,26.1,1874,52,23,3,.066)
  tiled(scene,659,29,1873,26,30,5.1,.066)
  for(const s of [-1,1])tiled(scene,660+s*30,26.15,1873-s*2,34,17,4,Math.PI/2+.066)
  const dial=group(scene,668,13.15,1922)
  for(let i=0;i<4;i++)tube(dial,'#e8dcc8',0,.2+i*.35,0,5-i,5.3-i,.39)
  tube(dial,'#99602f',0,1.85,0,1.5,1.86,1)
  tube(dial,'#b77c40',0,2.68,0,1.83,1.83,.19).rotation.x=.4
  tube(dial,bronze,0,3.2,.1,.05,.14,1.5).rotation.x=.4
  for(const z of [1906.45,1910.65,1917.52]){
   for(let i=0;i<=28;i++){
    const x=694+i*3,y=elevation(site,x,z)+.32
    const width=i%7?.069:.265
    box(scene,i%7?'#465363':'#a39588',x,y+.537,z,width,1.087,width)
    if(i%7===0){
     box(scene,'#d4c7b5',x,y+1.09,z,.33,.064,.33)
     box(scene,'#b0a295',x,y+.09,z,.342,.235,.342)
     box(scene,'#534c45',x+.138,y+.74,z,.02,.22,.148)
    }
   }
   for(const h of [7.31,7.86])tube(scene,'#485868',736,h,z,.046,.046,85.08).rotation.z=Math.PI/2-.154
  }
 }else if(site==='international'){
  internationalLibrary(scene)
 }else{
  townLibrary(scene)
  for(const x of [-1,1])garden(scene,646+x*10,850-x*11,3)
  sportHall(scene)
 }
}
