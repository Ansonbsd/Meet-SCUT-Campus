import {distance,nearest} from './routes.js'

function contains([x,y],ring){
 let inside=false
 for(let i=0,j=ring.length-1;i<ring.length;j=i++){
  const [a,b]=ring[i],[c,d]=ring[j]
  if((b>y)!==(d>y)&&x<(c-a)*(y-b)/(d-b)+a)inside=!inside
 }
 return inside
}
export function placeAt(data,p,threshold=25){
 const stop=data.stops.find(s=>distance(s.focus,p)<threshold)
 if(stop)return stop
 const idx=data.buildings.findIndex(([rings])=>contains(p,rings[0])&&!rings.slice(1).some(r=>contains(p,r)))
 if(idx>=0)return data.places[idx]
 const node=nearest(data.nodes,p)
 if(distance(data.nodes[node],p)>140)return null
 return {name:'自选地点',node,focus:p,i:-1,text:'到达你选的地点附近了。拖动画面看看四周，也可以点选另一栋楼继续走。'}
}
export function atlas(data){
 const base=document.createElement('canvas')
 const k=1.6
 base.width=data.size[0]*k;base.height=data.size[1]*k
 const ctx=base.getContext('2d')
 ctx.scale(k,k)
 const poly=(rings,fill)=>{
  ctx.beginPath()
  for(const r of rings){
   ctx.moveTo(...r[0]);for(const p of r.slice(1))ctx.lineTo(...p)
   ctx.closePath()
  }
  ctx.fillStyle=fill;ctx.fill('evenodd')
 }
 const line=(c,p,w,color)=>{
  if(!p.length)return
  c.lineJoin=c.lineCap='round';c.strokeStyle=color;c.lineWidth=w
  c.beginPath();c.moveTo(...p[0]);for(const q of p.slice(1))c.lineTo(...q);c.stroke()
 }
 for(const r of data.boundary)poly(r,'#c3deb9')
 for(const r of data.green)poly(r,'#a4cf9a')
 for(const r of data.water)poly(r,'#72c5dd')
 for(const [r] of data.sports)poly(r,'#f0ad7d')
 for(const [w,p] of data.roads)line(ctx,p,w+4,'#fffdf5')
 for(const [r] of data.buildings)poly(r,'#839cab')
 let invert
 return {
  pick(x,y){return placeAt(data,invert(x,y),30)},
  draw(canvas,p,path,goal,small,heading){
   const c=canvas.getContext('2d')
   const w=canvas.width,h=canvas.height
   const scale=small?w/390:Math.min((w-48)/data.size[0],(h-48)/data.size[1])
   const [x,z]=small?p:data.size.map(n=>n/2)
   const left=w/2-x*scale,top=h/2-z*scale
   c.fillStyle='#edf3e9';c.fillRect(0,0,w,h)
   c.save();c.translate(left,top);c.scale(scale,scale)
   c.drawImage(base,0,0,...data.size)
   line(c,path,13/scale,'#fff');line(c,path,8/scale,'#007b75')
   c.restore()
   if(!small)invert=(a,b)=>[(a-left)/scale,(b-top)/scale]
   const dot=([x,z],r,tint,text)=>{
    const a=x*scale+left,b=z*scale+top
    c.strokeStyle='white';c.lineWidth=3;c.fillStyle=tint
    c.beginPath();c.arc(a,b,r,0,2*Math.PI);c.fill();c.stroke()
    if(text){c.font='bold 20px sans-serif';c.textAlign='center';c.textBaseline='middle';c.fillStyle='white';c.fillText(text,a,b)}
   }
   if(!small)for(const s of data.stops)dot(s.focus,s===goal?22:17,s===goal?'#ee753a':'#185169',String(s.i+1))
   else dot(goal.focus,13,'#e67a3f')
   const [a,b]=[p[0]*scale+left,p[1]*scale+top]
   c.save();c.translate(a,b);c.rotate(-heading)
   c.beginPath();c.moveTo(0,0);c.lineTo(-24,42);c.lineTo(24,42);c.fillStyle='#007f9b55';c.fill();c.restore()
   dot(p,small?13:10,'#008d82')
  }
 }
}
