import * as T from './three.js'
import {Reflector} from './reflector.js'
import {RGBELoader} from './rgbeloader.js'

const names=['grass_ground','asphalt_01','granite_tile_02','concrete_pavement',
 'brick_wall_001','grey_roof_tiles','chinese_hackberry_bark']
const decoded=new Map()
let clouds
export async function preloadSurfaces(){
 if(!clouds)clouds=await new RGBELoader().loadAsync('/walk/surfaces/clouds.hdr')
 return Promise.all(names.map(async name=>{
  if(decoded.has(name))return
  const image=new Image()
  image.src='/walk/surfaces/'+name+'.jpg'
  await image.decode()
  decoded.set(name,image)
 }))
}
export function skyLight(){
 const t=clouds.clone()
 t.wrapS=T.RepeatWrapping;t.needsUpdate=true
 return t
}
export function surface(name){
 const tex=new T.Texture(decoded.get(name))
 tex.colorSpace=T.SRGBColorSpace
 tex.wrapS=tex.wrapT=T.RepeatWrapping
 tex.anisotropy=8;tex.needsUpdate=true
 return tex
}

// Continuous, metre-based surface mapping. Shared junctions have matching paving.
export function pave(scene,batch,name,repeat,tint,cast=false){
 const mesh=batch.build(scene,new T.MeshLambertMaterial({map:surface(name)}),cast)
 if(!mesh)return
 const {uv,position,color}=mesh.geometry.attributes
 for(let i=0;i<position.count;i++){
  uv.setXY(i,position.getX(i)/repeat,position.getZ(i)/repeat)
  color.setXYZ(i,color.getX(i)*tint[0],color.getY(i)*tint[1],color.getZ(i)*tint[2])
 }
 return mesh
}

export function facadeMaterial(style,sky){
 // The glass, frame reveals, sun shades, mullions and lower sills are separate
 // from the masonry colour, including on the curved lecture/library blocks.
 const mat=new T.MeshLambertMaterial({map:surface('brick_wall_001')})
 const brick=style!==0,modern=style===2
 mat.customProgramCacheKey=()=>String(style)
 mat.onBeforeCompile=shader=>{
  shader.vertexShader='varying vec3 buildingPos;\n'+shader.vertexShader.replace('#include <begin_vertex>',
   '#include <begin_vertex>\n buildingPos=position;')
  shader.uniforms.outdoor={value:sky}
  shader.fragmentShader='uniform sampler2D outdoor; varying vec3 buildingPos;\n'+shader.fragmentShader.replace('#include <color_fragment>',`
   vec2 tile=vMapUv;
   vec2 f=fract(tile);
   float hash=fract(sin(dot(floor(tile+0.00001),vec2(13.3,49.1))+floor(buildingPos.x*.05))*4167.31);
   vec3 brick=texture2D(map,tile*vec2(2.52,2.1)).rgb;
   float grain=dot(brick,vec3(.23,.65,.12));
   vec3 wall=vColor.rgb*${brick?'(.59+grain*3.3)':'(.92+grain*.55)'};
   vec2 bounds=vec2(${modern?'.38,.348':brick?'.30,.322':'.307,.301'});
   vec2 d=bounds-abs(f-vec2(.5,.524));
   float a=clamp(max(fwidth(tile.x),fwidth(tile.y)),.002,.19);
   float mask=smoothstep(-a,a,min(d.x,d.y));
   float k=clamp(-normalize(vViewPosition).y*1.6+f.y*.44+.4,0.,1.);
   vec3 n=normalize(cross(dFdx(buildingPos),dFdy(buildingPos)));
   vec3 reflected=reflect(normalize(buildingPos-cameraPosition),n);
   vec2 ray=vec2(atan(reflected.z,reflected.x)/6.28318+.5,asin(clamp(reflected.y,-1.,1.))/3.14159+.5);
   vec3 daylight=texture2D(outdoor,ray+vec2(.003*hash,.002*hash)).rgb;
   vec3 tint=daylight/(daylight+vec3(.7));
   vec3 glass=(vec3(.018,.042,.057)+tint*vec3(.16,.26,.34)*(.45+.55*k))*(.49+.78*hash);
   float floorLine=abs(fract(f.y*2.5-.22)-.5);
   glass*=.63+.37*smoothstep(.0,.065,floorLine);
   float treeLine=.24+.09*sin(8.*ray.x*6.283)+.035*sin(ray.x*253.)+.015*sin(614.*ray.x);
   glass=mix(glass*.44+vec3(.008,.024,.009),glass,smoothstep(treeLine-.015,treeLine+.02,ray.y-.31));
   if(hash<.18)glass*=.6+.24*smoothstep(.26,.36,f.x);
   if(hash>.72)glass=mix(glass,vec3(.43,.4,.31),smoothstep(.36,.38,f.y)*.59);
   float frame=min(min(d.x,d.y),min(abs(f.x-.5)*1.55,abs(f.y-.66)*1.5));
   glass=mix(vec3(${modern||brick?'.077,.086,.097':'.44,.425,.387'}),glass,smoothstep(.009-a,.017+a,frame));
   if(hash>.81&&f.x>.51&&f.y<.65)glass*=.43;
   glass*=.60+.40*smoothstep(.0,.079,d.y);
   wall*=mix(.55,1.,smoothstep(.009,.13,1.-f.y));
   if(f.y>.93)wall=mix(wall,vec3(.65,.612,.535),.56);
   if(d.x>-.04&&f.y>.524-bounds.y-.039&&f.y<.524-bounds.y)wall=vec3(.66,.627,.55);
   diffuseColor.rgb=mix(wall,glass,mask);
   float mortar=clamp(1.-abs(f.x-.5)*2.,0.,1.);
   diffuseColor.rgb*=(.52+.48*smoothstep(0.,3.8,buildingPos.y))*(.83+.17*smoothstep(.0,.32,mortar));
  `)
 }
 return mat
}

export function lakeReflection(scene,water){
 if(!water.vertices.length)return
 const g=new T.BufferGeometry()
 g.setAttribute('position',new T.Float32BufferAttribute(water.vertices,3))
 g.rotateX(Math.PI/2)
 const base=Reflector.ReflectorShader
 const shader={
  ...base,uniforms:{...base.uniforms,clock:{value:0}},
  vertexShader:'varying vec2 surfaceXY;\n'+base.vertexShader.replace('void main() {','void main() {surfaceXY=position.xy;'),
  fragmentShader:'varying vec2 surfaceXY; uniform float clock;\n'+base.fragmentShader
    .replace('vec4 base = texture2DProj( tDiffuse, vUv );',`
     vec2 p=surfaceXY;
     float wave=sin(p.x*3.2+p.y*12.9+clock*.9)+.56*sin(p.x*7.2-p.y*31.7-clock*1.4);
     float small=sin(p.x*14.+p.y*82.+clock*1.93);
     vec2 uv=vUv.xy/vUv.w+vec2(small*.001,wave*.005);
     vec4 base=texture2D(tDiffuse,uv);
    `).replace('blendOverlay( base.rgb, color )',
       'mix(vec3(.046,.134,.109),base.rgb*.74, .51+wave*.025)+.008*small')
 }
 const waterPlane=new Reflector(g,{textureWidth:800,textureHeight:480,clipBias:.002,shader})
 waterPlane.rotation.x=-Math.PI/2
 waterPlane.material.side=T.DoubleSide
 waterPlane.visible=false
 scene.add(waterPlane)
 return waterPlane
}
