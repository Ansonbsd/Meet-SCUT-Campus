import * as T from './three.js'
import {landscape,elevation,Batch,ribbon} from './architecture.js'
import {groves} from './planting.js'
import {details} from './characters.js'
import {student} from './student.js'
import {skyLight} from './surfaces.js'
import {distance} from './routes.js'

export function angle(a,b){return Math.atan2(b[0]-a[0],b[1]-a[1])}
const delta=(a,b)=>Math.atan2(Math.sin(b-a),Math.cos(b-a))
const between=(v,a,b)=>Math.max(a,Math.min(b,v))
const bearing=(theta,r)=>[Math.sin(theta)*r,Math.cos(theta)*r]
const day='#c5e4ed'

function dispose(node){
 const used=new Set()
 node.traverse(m=>{
  if(m.isInstancedMesh)m.dispose()
  if(m.isLight)m.dispose?.()
  if(m.isReflector||m.getRenderTarget)m.dispose()
  if(m.skeleton&&!used.has(m.skeleton)){m.skeleton.dispose();used.add(m.skeleton)}
  for(const resource of [m.geometry,m.material,m.material?.map])
   if(resource&&!used.has(resource)){resource.dispose();used.add(resource)}
 })
 node.removeFromParent()
}

export class World {
 constructor(canvas){
  this.renderer=new T.WebGLRenderer({canvas,antialias:true,alpha:false,powerPreference:'high-performance'})
  this.renderer.shadowMap.enabled=true
  this.renderer.shadowMap.type=T.PCFSoftShadowMap
  this.renderer.shadowMap.autoUpdate=false
  this.camera=new T.PerspectiveCamera(55,1,.12,11000)
  this.ray=new T.Raycaster()
 }
 setCampus(data,model){
  this.clear()
  const scene=this.scene=new T.Scene()
  this.data=data
  this.y=(x,z)=>elevation(data.site,x,z)
  this.elapsed=0
  this.framing=1
  scene.background=new T.Color(day)
  scene.fog=new T.FogExp2(day,.0028)
  const fill=new T.HemisphereLight('#f0f6ff','#e9d9c5',1.92)
  scene.add(fill)
  const sun=this.sun=new T.DirectionalLight('#fff1da',2.33)
  fill.layers.enable(1);sun.layers.enable(1)
  sun.castShadow=true;sun.shadow.mapSize.set(2048,2048)
  sun.shadow.normalBias=.055;sun.shadow.bias=-.00028
  Object.assign(sun.shadow.camera,{left:-76,right:76,top:76,bottom:-76,near:2,far:380})
  sun.shadow.camera.updateProjectionMatrix()
  scene.add(sun,sun.target)
  const [w,h]=data.size
  const daylight=scene.userData.daylight=skyLight()
  const sky=new T.Mesh(new T.SphereGeometry(7400,40,32),new T.ShaderMaterial({
   side:T.BackSide,depthWrite:false,uniforms:{clouds:{value:daylight}},
   vertexShader:'varying vec3 dir;void main(){dir=position/7400.;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
   fragmentShader:`
    varying vec3 dir;uniform sampler2D clouds;
    void main(){
     vec3 d=normalize(dir);
     vec2 st=vec2(atan(d.z,d.x)*.159155+.5,asin(clamp(d.y,-1.,1.))*.31831+.5);
     vec3 light=texture2D(clouds,st).rgb;
     vec3 sky=light/(light+vec3(.65,.4,.22));
     sky=mix(vec3(.72,.84,.91),sky,smoothstep(-.02,.22,d.y));
     gl_FragColor=vec4(sky,1.);
     #include <colorspace_fragment>
    }`
  }))
  scene.add(sky);this.sky=sky
  for(let i=0;i<45;i++){
   const a=2*Math.PI*i/45,r=Math.max(w,h)*.65+520
   const m=new T.Mesh(new T.IcosahedronGeometry(1,1),new T.MeshLambertMaterial({color:'#86bb96'}))
   m.position.set(w/2+Math.cos(a)*r,-75,h/2+Math.sin(a)*r)
   m.scale.set(600,140+(i*521%251),550);m.name='hill';scene.add(m)
  }
  this.tops=landscape(scene,data)
  details(scene,data)
  this.facades=scene.children.filter(m=>m.castShadow||m.isGroup)
  this.waterPoints=data.water.flatMap(p=>p[0])
  groves(scene,data)
  this.guide=student(scene,model)
  this.guide.root.traverse(node=>node.layers.enable(1))
  this.mark=new T.Mesh(new T.RingGeometry(1.24,1.5,48),new T.MeshBasicMaterial({color:'#ffca55',side:T.DoubleSide}))
  this.mark.rotation.x=-Math.PI/2;this.mark.visible=false;scene.add(this.mark)
  this.pan=0;this.lift=0;this.zoom=1;this.mode='follow'
  this.resize();this.lightAt=null
 }
 resize(){
  const c=this.renderer.domElement
  this.w=c.clientWidth;this.h=c.clientHeight
  if(!this.w||!this.h)return
  this.renderer.setPixelRatio(Math.min(devicePixelRatio,1.45,Math.sqrt(2200000/(this.w*this.h))))
  this.renderer.setSize(this.w,this.h,false)
  this.camera.aspect=this.w/this.h
  this.camera.updateProjectionMatrix()
 }
 showLine(path){
  if(this.line){dispose(this.line);this.line=null}
  this.mark.visible=path.length>=2
  if(!this.mark.visible)return
  const batch=new Batch()
  const w=this.mode==='overview'?11:this.mode==='sky'?3:.112
  const pathY=(x,z)=>this.y(x,z)+(this.data.site==='wushan'&&x>=693&&x<=781&&Math.abs(z-1912)<6?
    .174+.184*between((781-x)/3,0,1):.174)
  ribbon(batch,path,w+(w<1?.06:.23),pathY,'#f3fff8')
  ribbon(batch,path,w,(x,z)=>pathY(x,z)+.006,'#0a978f')
  const arrow=new T.Color('#ffffff')
  for(let i=1;i<path.length;i++){
   const a=path[i-1],b=path[i],l=distance(a,b)
   if(l<3||w>1)continue
   const v=(step,offset)=>{
    const x=a[0]+((b[0]-a[0])*step-(b[1]-a[1])*offset)/l
    const z=a[1]+((b[1]-a[1])*step+(b[0]-a[0])*offset)/l
    return [x,pathY(x,z)+.012,z]
   }
   for(const sign of [-1,1])batch.quad(v(2,0),v(1.61,sign*.26),v(1.5,sign*.26),v(1.89,0),arrow)
  }
  this.line=batch.build(this.scene,new T.MeshBasicMaterial({transparent:true,opacity:.8,depthWrite:false}))
  const dest=path.at(-1)
  this.mark.position.set(dest[0],pathY(...dest)+.015,dest[1])
 }
 resetView(mode='follow'){
  this.mode=mode
  this.zoom=1;this.lift=this.pan=0
 }
 orbit(dx,dy){
  this.pan+=dx/this.w*5
  this.lift=between(this.lift+dy/this.h*1.65,-.35,1.24)
 }
 scale(factor){this.zoom=between(this.zoom*factor,this.mode==='follow'?.145:.44,this.mode==='follow'?16:2.25)}
 focus(p,direction){
  this.heading=direction
  this.guide.root.rotation.y=direction+Math.PI
  this.guide.root.position.set(p[0],this.y(...p)+.22,p[1])
 }
 update(dt,p,heading,moving,talking){
  this.elapsed+=dt
  const {scene,guide,camera,mode,data,sun}=this
  const [x,z]=p,y=this.y(x,z)
  const wide=mode==='overview',sky=mode==='sky'
  const water=scene.userData.water
  if(water){
   water.visible=!wide&&!sky&&this.waterPoints.some(([u,v])=>(x-u)**2+(z-v)**2<125**2)
   water.material.uniforms.clock.value=this.elapsed
  }
  this.heading+=delta(this.heading,heading)*(1-Math.exp(-dt*(moving?5:3.2)))
  const a=(wide?Math.PI+.22:this.heading)+this.pan
  const [w,h]=data.size
  const mid=wide?[w/2,h/2]:p
  const pitch=between((wide?1.12:sky?.74:.09)+this.lift,-.075,1.55)
  const dist=this.zoom*(wide?Math.max(h*1.25,w*1.26/camera.aspect):sky?165:this.w<700?3.92:3.52)
  const offset=bearing(a,dist*Math.cos(pitch))
  this.framing+=((moving?0:1)-this.framing)*(1-Math.exp(-dt*3.1))
  const lateral=sky||wide?0:this.framing*Math.min(.84,this.w/1450)*
   (between((this.zoom-.45)/.55,0,1)+.154*between((.44-this.zoom)/.2,0,1))
  const target=new T.Vector3(mid[0]-lateral*Math.cos(a),wide?0:y+(sky?1:1.714-Math.min(1,this.zoom)*.46),mid[1]+lateral*Math.sin(a))
  camera.position.set(target.x-offset[0],Math.max(wide?8:y+.96,target.y+dist*Math.sin(pitch)),target.z-offset[1])
  if(!sky&&!wide){
   // A tight turn near a building must not push the camera through its wall.
   const dir=camera.position.clone().sub(target)
   this.ray.set(target,dir.normalize());this.ray.far=dist
   const hit=this.ray.intersectObjects(this.facades,false)[0]
   if(hit)camera.position.copy(target).addScaledVector(dir,Math.max(.7,hit.distance-.33))
   camera.position.y=Math.max(camera.position.y,this.y(camera.position.x,camera.position.z)+1)
  }
  camera.near=wide?4:sky?.9:.095
  camera.fov=this.w<650?64:54
  camera.updateProjectionMatrix()
  camera.lookAt(target)
  for(const {center,near,far,trunk} of scene.userData.forest){
   const d=camera.position.distanceTo(center)
   near.visible=!wide&&d<283
   trunk.visible=near.visible||(!wide&&d<420)
   far.visible=!near.visible&&(wide||sky||d<685)
  }
  this.sky.position.copy(camera.position)
  scene.fog.density=wide?.000065:sky?.00094:.00225/Math.sqrt(Math.max(1,this.zoom))
  const stair=data.site==='wushan'&&x>=694&&x<=781&&Math.abs(z-1912)<5.5
  const footHeight=stair ? (x>778 ? .151+.169*(781-x)/3 : .291+.029*between((x-777),0,1)) :
   data.site==='wushan'&&x>851&&x<930&&z>1886&&z<1987?.162:.151
  const dx=x-guide.root.position.x,dz=z-guide.root.position.z
  const travel=Math.hypot(dx,dz)
  guide.root.position.set(x,y+footHeight,z)
  const facing=moving?(travel>.001?Math.atan2(dx,dz):heading):this.heading+Math.PI+(talking?.035:0)+Math.atan2(lateral,dist)*.62
  const correction=delta(guide.root.rotation.y,facing)*(1-Math.exp(-dt*7))
  guide.root.rotation.y+=between(correction,-6.6*dt,6.6*dt)
  const turn=between(delta(guide.root.rotation.y,facing),-.68,.68)
  const slope=this.y(x+Math.sin(facing),z+Math.cos(facing))-y
  guide.pose(this.elapsed,dt,moving,talking,travel,slope/.16,turn,this.pan-(talking?.04:0)+Math.atan2(lateral,dist)*.38,!sky&&!wide)
  if(!this.lightAt||distance(p,this.lightAt)>18||this.lastMode!==mode){
   for(const object of scene.children)if(object.name==='hill')object.visible=!wide
   scene.getObjectByName('surroundings').material.color.set(wide?'#619597':'#a5c994')
   this.lightAt=p.slice();this.lastMode=mode
   const radius=wide?Math.max(h,w)*.8:sky?245:76
   const sunCam=sun.shadow.camera
   Object.assign(sunCam,{left:-radius,right:radius,top:radius,bottom:-radius,far:radius*5})
   sunCam.updateProjectionMatrix()
   sun.shadow.normalBias=wide?.92:sky?.15:.045
   sun.target.position.set(mid[0],0,mid[1])
   sun.position.set(mid[0]-radius,radius*1.62,mid[1]+radius*.83)
   this.renderer.shadowMap.needsUpdate=true
  }
  if(!wide&&!sky&&this.zoom<.44)this.renderPortrait()
  else this.renderer.render(scene,camera)
 }
 // Photograph the environment into a half-resolution target. Keep strands
 // and fingers on a separate, full-resolution layer so no blur crosses them.
 renderPortrait(){
  const {renderer,scene,camera,guide}=this
  if(!this.plate){
   this.plate=new T.WebGLRenderTarget(4,4)
   const mat=new T.ShaderMaterial({
    depthWrite:false,depthTest:false,
    uniforms:{image:{value:this.plate.texture},lens:{value:new T.Vector2()}},
    vertexShader:'varying vec2 p;void main(){p=uv;gl_Position=vec4(position.xy,0.,1.);}',
    fragmentShader:`
     varying vec2 p;uniform sampler2D image;uniform vec2 lens;
     void main(){
      vec3 c=texture2D(image,p).rgb;
      for(int i=1;i<=24;i++){
       float angle=float(i)*2.39996;
       vec2 d=vec2(cos(angle),sin(angle))*sqrt(float(i)/24.);
       c+=texture2D(image,p+d*lens).rgb;
      }
      gl_FragColor=vec4(c/25.,1.);
      #include <colorspace_fragment>
     }`
   })
   this.bokeh=new T.Mesh(new T.PlaneGeometry(2,2),mat)
   this.bokeh.frustumCulled=false;this.bokeh.renderOrder=-100
   this.bokeh.layers.set(1);scene.add(this.bokeh)
  }
  const r=between((.44-this.zoom)/.20,0,1)*this.h*.0069
  this.bokeh.material.uniforms.lens.value.set(r/this.w,r/this.h)
  this.plate.setSize(Math.ceil(this.w*.56),Math.ceil(this.h*.56))
  guide.root.visible=false
  renderer.setRenderTarget(this.plate)
  renderer.render(scene,camera)
  renderer.setRenderTarget(null)
  guide.root.visible=true
  camera.layers.set(1)
  renderer.render(scene,camera)
  camera.layers.set(0)
 }
 project(p,h){
  const v=new T.Vector3(p[0],this.y(...p)+h,p[1]).project(this.camera)
  if(v.z>1||v.z< -1||Math.abs(v.x)>1||Math.abs(v.y)>1)return null
  return [(1+v.x)*this.w/2,(1-v.y)*this.h/2]
 }
 pick(x,y){
  this.ray.far=12000
  this.ray.setFromCamera({x:x*2/this.w-1,y:1-y*2/this.h},this.camera)
  const hit=this.ray.intersectObjects(this.facades,false)[0]
  if(hit)return [hit.point.x,hit.point.z]
  const p=this.ray.ray.intersectPlane(new T.Plane(upVector,0),new T.Vector3())
  return p?[p.x,p.z]:null
 }
 clear(){
  this.plate?.dispose()
  this.plate=this.bokeh=null
  this.scene?.userData.daylight?.dispose()
  if(this.scene)dispose(this.scene)
  this.line=this.scene=this.guide=this.facades=this.sun=this.mark=this.data=this.sky=this.tops=null
  this.renderer.renderLists.dispose()
 }
}
const upVector=new T.Vector3(0,1,0)
