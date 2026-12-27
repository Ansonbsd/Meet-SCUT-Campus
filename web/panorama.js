'use strict'
// Perspective rays sample a complete equirectangular panorama, with matching
// projections for keyboard-accessible HTML hotspots.
const panorama={
  active:false, revision:0, yaw:0, pitch:0, fov:77,
  init(){
    this.ids=Object.keys(points).filter(k=>points[k].panorama)
    const c=$('view')
    this.canvas=c
    let drag
    c.onpointerdown=e=>{
      c.setPointerCapture(e.pointerId)
      drag={x:e.clientX,y:e.clientY,yaw:this.yaw,pitch:this.pitch}
    }
    c.onpointermove=e=>{
      if(!drag)return
      const rad=this.fov*Math.PI/180/c.clientHeight
      this.yaw=drag.yaw-(e.clientX-drag.x)*rad
      this.pitch=drag.pitch+(e.clientY-drag.y)*rad
      this.draw()
    }
    c.onlostpointercapture=()=>{drag=null}
    c.onwheel=e=>{e.preventDefault();this.fov+=Math.sign(e.deltaY)*4;this.draw()}
    c.onkeydown=e=>{
      const d={ArrowLeft:[-.14,0],ArrowRight:[.14,0],ArrowUp:[0,.12],ArrowDown:[0,-.12]}[e.key]
      if(!d)return
      e.preventDefault();this.yaw+=d[0];this.pitch+=d[1];this.draw()
    }
    new ResizeObserver(()=>this.draw()).observe(c)
    $('recenter').onclick=()=>this.reset()
    $('prevView').onclick=()=>this.next(-1)
    $('nextView').onclick=()=>this.next(1)
    $('leaveView').onclick=()=>this.close()
  },
  next(step){
    const i=this.ids.indexOf(this.id)
    this.travel(this.ids[(i+step+this.ids.length)%this.ids.length])
  },
  travel(id){
    this.show(id)
    askById(narrationFor(id))
  },
  reset(){
    this.yaw=0;this.pitch=this.id==='stairs' ? .31 : .09;this.fov=77
    this.draw()
  },
  menu(){
    const p=open('360° 校园漫游')
    add(p,'p','','六处原创三维示意全景。左右拖动环视，滚轮缩放，点击地标听讲解。真实照片可在校园地图查看。')
    const tiles=add(p,'div','mapDetails')
    for(const id of this.ids){
      const item=btn(tiles,'',()=>{dialog.close();this.travel(id)},'thumb')
      imageFor(item,{image:'/panos/'+id+'.jpg'})
      add(item,'span','',points[id].name)
    }
    const file=add(p,'input','file')
    file.type='file';file.accept='image/jpeg,image/png,image/webp';file.hidden=true
    btn(p,'打开自己的 2:1 实拍全景（仅本页查看）',()=>file.click(),'item')
    file.onchange=async()=>{
      const f=file.files[0]
      if(!f)return
      try{
        const img=await createImageBitmap(f)
        if(Math.abs(img.width/img.height-2)>.04||img.width>8192){img.close();throw Error()}
        dialog.close();this.show('custom',img)
      }catch{add(p,'p','','请选择宽高比 2:1、宽度不超过 8192 的全景图片。')}
    }
  },
  close(){
    this.revision++
    if(!this.active)return
    this.active=false;this.id=null
    $('sphere').hidden=true;$('hotspots').replaceChildren()
    this.img?.close?.();this.img=null
    video.classList.remove('immersive')
    flip(false)
    campus(points[placeId],placeId)
  },
  async show(id,bitmap){
    if(this.active&&this.id===id&&this.loaded===id&&!bitmap)return
    const rev=++this.revision
    const pt=points[id]
    this.id=id
    if(pt)placeId=id
    const img=bitmap||new Image()
    if(!bitmap){
      img.src='/panos/'+id+'.jpg'
      try{await img.decode()}catch{if(rev===this.revision)toast('全景加载失败，请检查本地文件');return}
    }
    if(rev!==this.revision){img.close?.();return}
    this.img?.close?.()
    this.img=img;this.active=true;this.loaded=id
    $('sphere').hidden=false;video.classList.add('immersive')
    flip(true);$('scene').hidden=true
    $('where').textContent=pt?pt.caption+' · 示意全景':'本地全景 · 仅在本页显示'
    $('hotspots').replaceChildren()
    this.pins=[]
    if(pt){
      const i=this.ids.indexOf(id)
      for(const [key,yaw,pitch] of [[id,0,id==='stairs' ? .4 : .22],[this.ids[(i+1)%this.ids.length],1.9,.08],[this.ids[(i+this.ids.length-1)%this.ids.length],-1.9,.08]]){
        const pin=btn($('hotspots'),key===id?'听讲解 · '+pt.name:'前往 '+points[key].name+' ↗',()=>this.travel(key))
        this.pins.push({pin,yaw,pitch})
      }
    }
    if(!this.drawImage)this.prepare()
    if(this.gl){
      const g=this.gl
      g.texImage2D(g.TEXTURE_2D,0,g.RGBA,g.RGBA,g.UNSIGNED_BYTE,img)
    }
    this.reset()
    this.canvas.focus({preventScroll:true})
  },
  prepare(){
    const g=this.canvas.getContext('webgl2',{alpha:false,antialias:false})
    if(!g){
      const ctx=this.canvas.getContext('2d')
      this.drawImage=(w,h,scale)=>{
        const size=h*Math.PI/scale
        const x=w/2-((this.yaw/(2*Math.PI)+.5)%1+1)%1*size
        ctx.fillStyle='#668aae';ctx.fillRect(0,0,w,h)
        for(let j=-1;j<=1;j++)ctx.drawImage(this.img,x+size*j,h/2-size*.25+this.pitch*size/(2*Math.PI),size,size*.5)
      }
      return
    }
    this.gl=g
    const program=g.createProgram()
    function stage(type,src){
      const shader=g.createShader(type)
      g.shaderSource(shader,'#version 300 es\n'+src);g.compileShader(shader)
      if(!g.getShaderParameter(shader,g.COMPILE_STATUS))throw Error(g.getShaderInfoLog(shader))
      g.attachShader(program,shader)
    }
    stage(g.VERTEX_SHADER,'out vec2 p;void main(){p=vec2(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.);gl_Position=vec4(p,0.,1.);}')
    stage(g.FRAGMENT_SHADER,'precision highp float;in vec2 p;out vec4 color;uniform sampler2D photo;uniform vec4 view;void main(){vec2 v=p*view.xy; float a=view.w;vec3 r=normalize(vec3(v.x,v.y*cos(a)+sin(a),cos(a)-v.y*sin(a)));color=texture(photo,vec2(.5+(atan(r.x,r.z)+view.z)/6.2831853,.5-asin(clamp(r.y,-1.,1.))/3.14159265));}')
    g.linkProgram(program)
    if(!g.getProgramParameter(program,g.LINK_STATUS))throw Error(g.getProgramInfoLog(program))
    g.useProgram(program)
    const view=g.getUniformLocation(program,'view')
    g.bindTexture(g.TEXTURE_2D,g.createTexture())
    g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MIN_FILTER,g.LINEAR)
    g.texParameteri(g.TEXTURE_2D,g.TEXTURE_WRAP_T,g.CLAMP_TO_EDGE)
    this.drawImage=(w,h,scale)=>{
      g.viewport(0,0,w,h);g.uniform4f(view,scale*w/h,scale,this.yaw,this.pitch)
      g.drawArrays(g.TRIANGLES,0,3)
    }
  },
  draw(){
    if(!this.active||!this.img)return
    const c=this.canvas,d=Math.min(devicePixelRatio,2)
    const w=Math.round(c.clientWidth*d),h=Math.round(c.clientHeight*d)
    if(!w||!h)return
    if(c.width!==w||c.height!==h){c.width=w;c.height=h}
    this.pitch=Math.max(-1.36,Math.min(1.36,this.pitch))
    this.fov=Math.max(38,Math.min(95,this.fov))
    const scale=Math.tan(this.fov*Math.PI/360)
    this.drawImage(w,h,scale)
    for(const {pin,yaw,pitch} of this.pins){
      const angle=yaw-this.yaw
      const z=Math.cos(angle)*Math.cos(pitch),y=Math.sin(pitch)
      const depth=z*Math.cos(this.pitch)+y*Math.sin(this.pitch)
      const left=.5+Math.sin(angle)*Math.cos(pitch)/depth/scale*h/w*.5
      const top=.5-(y*Math.cos(this.pitch)-z*Math.sin(this.pitch))/depth/scale*.5
      pin.hidden=depth<.02||left<.09||left>.91||top<.14||top>.82
      pin.style.left=left*100+'%';pin.style.top=top*100+'%'
    }
  }
}
