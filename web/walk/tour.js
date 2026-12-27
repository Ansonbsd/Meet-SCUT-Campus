import {World,angle} from './world.js'
import {loadStudent} from './student.js'
import {preloadSurfaces} from './surfaces.js'
import {atlas,placeAt} from './atlas.js'
import {tours,prepare,route,distance,nearest} from './routes.js'

const highlights=[
 ['wushan',0],['wushan',2],['wushan',3],['wushan',7],
 ['town',0],['town',1],['town',3],
 ['international',0],['international',1],['international',2]
]

// The video call keeps ownership of the audio context, microphone and dialogue.
// A tour has its own cursor and can never advance the existing slideshow.
export function controller(){
 let active=false,world,data,map,goal,phase='ready',chain=false,held='',cursor=0
 let featured=-1
 const lastStop=()=>featured>=0?featured===highlights.length-1:cursor===data.stops.length-1
 let p,heading,path=[],edge=0,remaining=0,total=0,speedIndex=0
 let requestId=0,timer,frame,last,stamp,keys=new Set(),pins=[],moved=[],manual=null
 const rates=[1,4,12,30],sites={wushan:'五山',town:'大学城',international:'广州国际'}
 const running=()=>['walking','speaking','between'].includes(phase)
 const located=()=>data&&distance(p,data.nodes[goal.node])<.35
 const mode=()=>world.mode
 const statusText={ready:'准备出发',walking:'学姐带路中',speaking:'到站讲解',between:'准备前往下一站',paused:'导览已暂停',here:'已到达',finished:'参观完成',manual:'自由行走'}
 const say=text=>{$('rText').textContent=text;$('rText').scrollTop=0}
 const progress=()=>{
  if(!data)return
  const walking=remaining>.3&&!['manual','ready'].includes(phase)
  $('rProgress').textContent=walking?'还剩约 '+Math.ceil(remaining)+' 米 · '+rates[speedIndex]+' 倍速':phase==='ready'?'点击出发，听小华讲解':phase==='manual'?'沿路自由行走 · 拖动转向':located()?'已在观景点 · 拖动环顾四周':'点击继续带路'
  $('rDone').style.width=(walking?100*(1-remaining/total):phase==='manual'?0:100)+'%'
 }
 function update(){
  if(!data)return
  $('roaming').dataset.phase=phase
  const count=featured>=0?'三校 '+(featured+1)+' / '+highlights.length:goal.i<0?'自由探索':String(goal.i+1).padStart(2,'0')+' / '+data.stops.length
  $('rTag').textContent=count+'  ·  '+statusText[phase]
  $('rHighlights').hidden=featured>=0||phase!=='ready'
  $('rGoal').textContent=goal.name
  $('rGo').textContent=running()?'暂停导览':phase==='ready'?'跟学姐出发':phase==='finished'?'再逛一遍':phase==='here'?'继续参观':phase==='manual'?'回到路线':'继续带路'
  $('rSkip').textContent=remaining>.3?'直达本站':'再听一遍'
  $('rSpeed').textContent=rates[speedIndex]+'×'
  $('rPhoto').hidden=!points[goal.photo]
  $('rPrev').disabled=featured>=0?featured===0:cursor===0&&goal.i===0
  $('rNext').disabled=lastStop()&&goal.i===cursor
  for(const el of $('rViews').children)el.classList.toggle('chosen',(mode()==='follow'&&world.zoom<.4?'portrait':mode())===el.dataset.view)
  progress()
 }
 function hold(){
  const was=running()
  if(!data)return false
  clearTimeout(timer)
  if(phase!=='paused'){held=phase;phase='paused'}
  keys.clear();manual=null
  update()
  return was
 }
 function pause(){
  hold();cancel();resumeMic()
 }
 function talk(text,photo){
  const card={id:photo||'campus_walk',text,local:true,tone:'happy'}
  message(text,card);speak(card)
 }
 function arrive(){
  reset()
  p=data.nodes[goal.node].slice()
  heading=angle(p,goal.focus)
  if(distance(p,goal.focus)<1)heading=world.heading
  world.pan=0
  path=[];remaining=0;world.showLine(path)
  phase='speaking';update();talk(goal.text,goal.photo)
 }
 function ended(){
  if(phase!=='speaking')return
  if(!chain||lastStop()){
   phase=chain?'finished':'here';update();return
  }
  phase='between';update()
  const token=requestId
  timer=setTimeout(()=>{
   if(active&&requestId===token&&phase==='between')step(1)
  },950)
 }
 function go(stop,continuing=false,instant=false){
  if(!data||!stop)return
  if(!continuing)featured=-1
  reset();clearTimeout(timer);closeMap();manual=null;keys.clear()
  goal=stop;chain=continuing
  if(stop.i>=0)cursor=stop.i
  world.pan=0
  if(instant||located()){arrive();return}
  if(world.mode==='follow'&&world.zoom<.45)world.resetView()
  // When interrupted between two junctions, resume from an endpoint of the
  // current segment. A visually closer parallel road may be across a wall.
  const segment=path.length&&edge>0&&edge<path.length?[path[edge-1],path[edge]]:null
  const start=nearest(data.nodes,segment?segment[nearest(segment,p)]:p)
  path=route(data,start,goal.node)
  if(distance(p,path[0])>.03)path.unshift(p.slice())
  edge=1
  remaining=total=path.slice(1).reduce((d,q,i)=>d+distance(path[i],q),0)
  if(!total){arrive();return}
  heading=angle(p,path[1])
  phase='walking'
  world.showLine(path);update()
  say('跟着我沿青绿色路线走，下一站是'+goal.name+'。想换个地方，直接告诉我就好。')
  resumeMic()
 }
 function resume(){
  if(!data)return
  const previous=phase==='paused'?held:phase
  if(previous==='finished'){if(featured>=0)startHighlights();else go(data.stops[0],true);return}
  if(previous==='between'||previous==='here'){
   if(!lastStop()){step(1);return}
   if(featured>=0){startHighlights();return}
   go(data.stops[0],true);return
  }
  go(goal,previous==='ready'||previous==='manual'||chain||featured>=0)
 }
 function startHighlights(){
  unlock();speedIndex=2
  change('wushan',0,0).catch(failed)
 }
 function step(delta){
  if(!data)return
  if(featured>=0){
   const pos=featured+delta
   if(!highlights[pos]){pause();toast(delta>0?'已经是最后一站':'已经是第一站');return}
   const [site,index]=highlights[pos]
   if(site!==data.site){change(site,index,pos).catch(failed);return}
   featured=pos
   go(data.stops[index],true)
   return
  }
  const next=data.stops[cursor+delta]
  if(next)go(next,true)
  else{pause();toast(delta>0?'已经是最后一站':'已经是第一站')}
 }
 function walk(dt){
  let stride=dt*1.52*rates[speedIndex]
  if(speedIndex===0&&edge<path.length){
   // Let the guide pivot before stepping away from the visitor. Slow into
   // sharp corners and the final stop, but keep the time-lapse modes fast.
   const direction=angle(p,path[edge])
   const alignment=Math.max(0,Math.cos(direction-world.guide.root.rotation.y))
   stride*=Math.min(.055+.945*alignment,.16+remaining*1.48)
  }
  while(stride>0&&edge<path.length){
   const end=path[edge],d=distance(end,p)
   if(d>.01)heading=angle(p,end)
   remaining=Math.max(0,remaining-Math.min(stride,d))
   if(d<=stride){p=end.slice();edge++;stride-=d}
   else{
    p=p.map((v,i)=>v+(end[i]-v)*stride/d)
    stride=0
   }
  }
  if(edge===path.length)arrive()
 }
 function explore(dt){
  const forward=+keys.has('w')-keys.has('s'),right=+keys.has('d')-keys.has('a')
  if(!forward&&!right)return false
  if(phase!=='manual'){
   clearTimeout(timer);cancel();resumeMic();phase='manual';chain=false;manual=null
   path=[];world.showLine(path);remaining=0
   say('沿路自由探索中。拖动改变方向，按 W 前进。点击回到路线，我会从你的位置继续带路。');update()
  }
  if(!manual){
   const node=nearest(data.nodes,p)
   if(distance(p,data.nodes[node])>.1)manual=data.nodes[node]
   else{
    const dir=world.heading+world.pan-Math.atan2(right,forward)
    const choices=data.links[node].map(i=>data.nodes[i]).sort((a,b)=>Math.cos(dir-angle(p,b))-Math.cos(dir-angle(p,a)))
    if(Math.cos(dir-angle(p,choices[0]))<-.3)return false
    manual=choices[0]
   }
  }
  const d=distance(p,manual),k=Math.min(1,dt*1.52*rates[speedIndex]/Math.max(.001,d))
  p=p.map((v,i)=>v+(manual[i]-v)*k)
  if(k===1)manual=null
  return true
 }
 function setView(m){
  if(!data)return
  if(m==='portrait'){
   if(phase==='walking'||phase==='manual')pause()
   world.resetView('follow');world.zoom=.254
  }else world.resetView(m)
  world.showLine(path)
  update()
 }
 function drawPins(){
  const used=[]
  const show=(pin,focus,h,selected)=>{
   const mark=world.project(focus,h)
   if(!mark)return
   let [x,y]=mark
   if(mode()==='follow'&&pin!==pins[0]&&y>world.h*.32)y=world.h*.30
   if(mode()==='follow'&&pin!==pins[0]){
    const face=world.project(p,1.75)
    if(face&&Math.abs(x-face[0])<124&&y>face[1]-5&&y<face[1]+155)y=face[1]-18
   }
   if(y<78||y>world.h-118||x<50||x>world.w-50)return
   if(used.some(([a,b])=>Math.abs(x-a)<112&&Math.abs(y-b)<48))return
   if(x<260&&y<207||x>world.w-210&&y<316)return
   used.push([x,y]);pin.hidden=false
   pin.style.left=x+'px';pin.style.top=y+'px'
   pin.classList.toggle('selected',selected)
  }
  for(const pin of pins)pin.hidden=true
  if(mode()==='follow'&&world.zoom<.62)return
  const ready=phase==='ready'||phase==='speaking'||phase==='here'||phase==='finished'
  if(mode()!=='follow'||!ready)show(pins[0],p,mode()==='follow'?2.3:6,false)
  const labels=[goal,...data.stops.filter(s=>s!==goal)]
  for(const s of labels){
   if(mode()==='follow'&&(s!==goal||distance(p,s.focus)>140))continue
   let h=4
   const top=world.tops.find(q=>distance(q,s.focus)<21)
   if(top)h=top[2]+1
   else if(data.site==='wushan'&&s.i===0)h=8.2
   const pin=pins[s.i<0?1:s.i+2]
   if(s.i<0)pin.textContent=s.name
   show(pin,s.focus,h,s===goal)
  }
 }
 function tick(now){
  if(!active||!data)return
  const dt=Math.min(.115,Math.max(0,(now-last)/1000));last=now
  const free=explore(dt)
  if(phase==='walking')walk(dt)
  world.update(dt,p,heading,phase==='walking'||free,!!player||phase==='ready'&&world.elapsed<2.45)
  if(now-stamp>80){
   stamp=now;drawPins();progress()
   const trail=remaining?[p,...path.slice(edge)]:[]
   map.draw($('miniMap'),p,trail,goal,true,world.heading+world.pan)
  }
  frame=requestAnimationFrame(tick)
 }
 function list(){
  const list=$('rList'),q=$('rSearch').value.toLowerCase().trim()
  list.replaceChildren()
  const results=[...new Set([...data.stops,...data.places])].filter(s=>s.name.toLowerCase().includes(q))
  for(const s of results){
   const b=btn(list,'',()=>go(s))
   if(s===goal)b.className='current'
   add(b,'span','',s.i>=0?String(s.i+1).padStart(2,'0'):'楼')
   add(b,'b','',s.name)
   add(b,'small','',s.i>=0?'听讲解':'去这里')
  }
  if(!results.length)add(list,'p','','没找到对应地名，试试楼号或直接点地图。')
 }
 function drawMap(){
  if(!data||$('rPanel').hidden)return
  const atlas=$('rAtlas')
  atlas.width=atlas.clientWidth*2;atlas.height=atlas.clientHeight*2
  map.draw(atlas,p,remaining?[p,...path.slice(edge)]:[],goal,false,world.heading+world.pan)
 }
 function openMap(){
  if(!data)return
  pause()
  $('rPanel').hidden=false
  $('rSearch').value=''
  $('rMapName').textContent=sceneNames[data.site]+' · '+data.stops.length+' 个讲解点'
  list();drawMap()
 }
 function closeMap(){$('rPanel').hidden=true}
 function moveHere(id,host){
  const el=$(id),anchor=document.createComment(id)
  el.before(anchor);host.append(el);moved.push([anchor,el])
 }
 function bind(){
  const c=$('world'),touches=new Map()
  let dragged=false,gap=0
  const pinch=()=>distance(...touches.values())
  c.onpointerdown=e=>{
   c.setPointerCapture(e.pointerId)
   touches.set(e.pointerId,[e.clientX,e.clientY]);dragged=touches.size>1
   if(touches.size===2)gap=pinch()
  }
  c.onpointermove=e=>{
   const a=touches.get(e.pointerId)
   if(!a||!data)return
   const b=[e.clientX,e.clientY]
   if(!dragged&&distance(a,b)<4)return
   dragged=true;touches.set(e.pointerId,b)
   if(touches.size===2){const d=pinch();if(d>1&&gap)world.scale(gap/d);gap=d}
   else world.orbit(b[0]-a[0],b[1]-a[1])
  }
  c.onpointerup=e=>{
   touches.delete(e.pointerId)
   if(!data||dragged||e.button!==0)return
   const q=world.pick(e.clientX,e.clientY)
   const s=q&&placeAt(data,q,9)
   if(s)go(s)
   else toast('请点校园内的道路或建筑')
  }
  c.onpointercancel=e=>touches.delete(e.pointerId)
  c.onwheel=e=>{e.preventDefault();world.scale(Math.exp(e.deltaY*.0012));update()}
  c.ondblclick=()=>setView(mode())
  $('rExit').onclick=close
  for(const [key,name] of Object.entries(sites))btn($('rSites'),name,()=>change(key).catch(failed)).dataset.site=key
  for(const el of $('rViews').children)el.onclick=()=>setView(el.dataset.view)
  $('rSkip').onclick=()=>go(goal,chain||featured>=0,true)
  $('rHighlights').onclick=$('rAll').onclick=startHighlights
  $('rGo').onclick=()=>running()?pause():resume()
  $('rPrev').onclick=()=>step(-1);$('rNext').onclick=()=>step(1)
  $('rSpeed').onclick=()=>{speedIndex=(speedIndex+1)%rates.length;update()}
  $('rPhoto').onclick=()=>{pause();showScene(points[goal.photo])}
  $('rSearch').oninput=list
  $('rMap').insertAdjacentHTML('afterbegin',icon('map'))
  $('rMap').onclick=$('rMini').onclick=openMap
  $('rClose').onclick=closeMap
  $('rPanel').onclick=e=>{if(e.target===$('rPanel'))closeMap()}
  $('rAtlas').onclick=e=>{
   const s=map.pick(e.offsetX*2,e.offsetY*2)
   if(s)go(s);else toast('这里离已知道路较远，请在校内选择地点')
  }
  label($('rSend'),'send')
  $('rAsk').onsubmit=e=>{e.preventDefault();const q=$('rQuestion').value;$('rQuestion').value='';$('rQuestion').blur();ask(q)}
 }
 function handle(raw){
  if(!data){resumeMic();return true}
  const q=raw.replace(/[。？！?，,.!\s]/g,'').replace(/^(小华|学姐|麻烦|请|帮我)+/,'')
  hold()
  if(/(三校精华游|逛遍三个校区|带我逛三个校区|带我逛整个校园)/.test(q))startHighlights()
  else if(/^(暂停|等等|等一下|停一下|先停|别走|停下)/.test(q))pause()
  else if(/^(继续|出发|开始导览|开始参观|接着走|恢复导览|开始自动导览|接着逛|回到路线)/.test(q))resume()
  else if(/下一站|下一处|跳过本站/.test(q))step(1)
  else if(/上一站/.test(q))step(-1)
  else if(/^(直接到|直达|快进|再听一遍|重播本站)$/.test(q))go(goal,chain||featured>=0,true)
  else if(/^(退出|结束)(漫游|参观|导览)/.test(q))close()
  else if(/^(打开|看看|查看)?(校园)?地图/.test(q))openMap()
  else if(/^(鸟瞰|俯瞰|看全校|跟随视角)/.test(q)){
   setView(q.includes('全校')?'overview':q.includes('跟随')?'follow':'sky');resumeMic()
  }else if(/(这是哪里|我在哪|这里是|这里叫|这里有什么|眼前是|介绍一下这里|现在在哪)/.test(q)){
   const s=located()?goal:data.stops[nearest(data.stops.map(s=>s.focus),p)]
   talk((located()?'':'我们现在离'+s.name+'约'+Math.round(distance(p,s.focus))+'米。')+s.text,s.photo)
  }else if(/(怎么|如何).*(走到另一|规划路线|找到路|选路|寻路)/.test(q)){
   talk('我把道路交叉口当成节点，用 A 星算法在相连的路段里找一条较短的路线。这里的距离是模型估算值。')
  }else{
   const site=Object.keys(sites).find(k=>q.includes(sites[k]))||(q.includes('国际校区')?'international':data.site)
   const dest=q.replace(/(带我去|我想去|去看看|我想看|直接去|带我到|带我看|带我参观|参观|去|前往|到|看看|一下|吧|广州国际校区|五山校区|大学城校区)/g,'').replace('12号楼','十二号楼').replace('校史馆','人文馆')
   const find=arr=>arr.filter(s=>dest&&(s.name.includes(dest)||dest.includes(s.name))).sort((a,b)=>b.name.length-a.name.length)[0]
   const matches=tours[site].map(([name],i)=>({name:name.replaceAll(' ',''),i}))
   const stop=find(matches)
   const direct=/^(带我|我想|去|前往|到|切换|看看|参观)/.test(q)
   if(!direct&&!stop)return false
   if(site!==data.site&&direct)change(site,stop?.i??0).catch(failed)
   else if(direct&&q.endsWith(sceneNames[site])){featured=-1;go(data.stops[0],true)}
   else if(site===data.site&&stop&&(direct||dest===stop.name||stop.name.includes(q)))go(data.stops[stop.i])
   else if(site===data.site&&direct&&find(data.places))go(find(data.places))
   else return false
  }
  return true
 }
 function failed(e){
  if(!active)return
  console.error(e);close();toast('未能加载三维校园，请刷新后重试')
 }
 async function change(site,index,position=-1){
  const id=++requestId
  featured=position
  phase='loading'
  clearTimeout(timer);cancelAnimationFrame(frame)
  pauseMic();cancel();keys.clear();closeMap()
  $('rLoading').hidden=false
  data=map=null
  const [result,student]=await Promise.all([request('/walk/'+site+'.json'),loadStudent(),preloadSurfaces()])
  if(!active||id!==requestId)return
  data=prepare(result);map=atlas(data)
  world.setCampus(data,student)
  cursor=0;goal=data.stops[0];phase='ready';chain=false;held='';manual=null
  p=data.nodes[goal.node].slice();heading=angle(p,goal.focus)
  world.focus(p,heading)
  remaining=0;path=[]
  for(const el of $('rSites').children)el.classList.toggle('chosen',el.dataset.site===site)
  $('pins').replaceChildren()
  pins=[btn($('pins'),'小华',()=>setView('follow'),'guidePin'),btn($('pins'),'',()=>go(goal,true,true))]
  for(const s of data.stops)pins.push(btn($('pins'),s.name,()=>go(s)))
  say(featured>=0?'我是小华。咱们从五山的中山像出发，去大学城听音乐厅的故事，再到广州国际校区看水岸和双创中心。':'我是小华，今天带你逛'+sceneNames[site]+'。跟我走完整条路线，也可以在地图上自己挑一站。')
  $('rLoading').hidden=true;stamp=-1000;last=performance.now()
  update();resumeMic()
  window.history.replaceState(null,'','?walk='+(featured>=0?'highlights':site))
  if(index!==undefined)go(data.stops[index],featured>=0)
  frame=requestAnimationFrame(tick)
 }
 function resize(){if(active&&data){world.resize();drawMap()}}
 function key(e){
  if(!active||!data||dialog.open||!$('rPanel').hidden||e.target.matches('input')||e.altKey||e.ctrlKey||e.metaKey)return
  const k=({ArrowUp:'w',ArrowDown:'s',ArrowLeft:'a',ArrowRight:'d'})[e.key]||e.key.toLowerCase()
  if(['w','a','s','d'].includes(k)){e.preventDefault();if(e.type==='keydown')keys.add(k);else keys.delete(k)}
  if(k===' '&&e.type==='keydown'&&!e.repeat&&!e.target.closest('button')){e.preventDefault();$('rGo').click()}
 }
 function blur(){keys.clear()}
 async function open(site,photo,depart){
  if(active)return
  if(panorama.active)panorama.close()
  if(video.classList.contains('large'))expand()
  holdTrip();pauseMic();cancel();flip(false);$('ended').hidden=true
  if(!world){
   video.append($('roamUI').content.cloneNode(true))
   try{world=new World($('world'))}catch(e){$('roaming').remove();throw e}
   bind()
  }
  active=true;$('roaming').hidden=false
  document.body.classList.add('inCampus')
  video.classList.add('roaming')
  for(const el of document.querySelectorAll('header,.panel,footer'))el.inert=true
  moveHere('face',$('rPortrait'))
  for(const id of ['sound','mic','interrupt'])moveHere(id,$('rInput'))
  window.addEventListener('resize',resize)
  window.addEventListener('keydown',key);window.addEventListener('keyup',key)
  window.addEventListener('blur',blur)
  $('world').focus()
  const all=site==='highlights'
  speedIndex=all?2:0
  if(all)site='wushan'
  const index=photo?tours[site].findIndex(s=>s[4]===photo):-1
  await change(site,index>=0?index:undefined,all?0:-1)
  if(depart&&active&&data&&index<0)resume()
 }
 function close(){
  active=false;requestId++;clearTimeout(timer);cancelAnimationFrame(frame)
  closeMic();cancel();world.clear()
  data=map=null;keys.clear()
  for(const [anchor,el] of moved)anchor.replaceWith(el.id==='face'?$('face'):el)
  moved=[];$('roaming').hidden=true
  video.classList.remove('roaming');document.body.classList.remove('inCampus')
  for(const el of document.querySelectorAll('header,.panel,footer'))el.inert=false
  window.removeEventListener('resize',resize);window.removeEventListener('keydown',key)
  window.removeEventListener('keyup',key);window.removeEventListener('blur',blur)
  window.history.replaceState(null,'',location.pathname)
  campus(points[placeId],placeId);$('roam').focus()
 }
 function escape(){if(!$('rPanel').hidden)closeMap();else if(running()||player)pause();else close()}
 return {open,close,hold,pause,resume,ended,escape,handle,reply:say,portrait:(src,jaw)=>world.guide?.portrait(src,jaw),
         get active(){return active},get running(){return active&&running()}}
}
