'use strict'
const pointAlias={steps:'stairs',sports:'gym',t_subjects:'town',building:'wushan'}
const narrationFor=id=>id==='wushan'?'building':id
const defaultTrip=['intro','wushan','stairs','town','t_library','international','i_library']
const audience={
  游客:['statue','stairs','lakes','t_library','i_library','access','visit'],
  新生:['w_library','w_food','t_library','t_food','i_life','i_food','clubs','help'],
  考生:['subjects','t_subjects','i_subjects','robot','apply','town','i_library'],
  家长:['visit','w_metro','w_food','access','i_life','t_food','transit'],
  校友:['history','wushan','statue','lakes','museum','stone','rename'],
  国际学生:['transit','town','international','i_life','college','t_library','food']
}
const interests={
  综合:[],
  校史建筑:['history','museum','stairs','stone','wushan','statue','emblem','w_library','t_library','i_library'],
  摄影风景:['lakes','statue','stairs','wushan','t_library','music','international','i_library'],
  人工智能:['i_subjects','robot','international','t_subjects','town','i_library'],
  计算机:['t_subjects','town','t_library','i_subjects','robot','subjects'],
  化工:['chemical','subjects','apply','w_library','history'],
  校园生活:['w_food','t_food','i_life','clubs','life','i_food','college','sports','lakes'],
  运动艺术:['gym','music','sports','clubs','i_life','lakes']
}
let points, walk=null, visited=new Set(), placeId='wushan', lastTopic=null
const pointOf=id=>points[id]?id:pointAlias[id]
const titleOf=id=>points[id]?.name||info.catalog.find(v=>v.id===id)?.q||id
const stopName=id=>info.catalog.find(v=>v.id===id)?.scene
const campusName=c=>sceneNames[c]||'全校'
function planFor(who,interest,campus,minutes,skip){
  const special=interests[interest]
  const byRole=audience[who]
  const pool=[...new Set([...special,...byRole,...Object.keys(points),...defaultTrip])]
  const rank=(ids,id)=>ids.includes(id)?1-ids.indexOf(id)/ids.length:0
  const score=id=>rank(special,id)*6+rank(byRole,id)*4+(pointOf(id)?1:0)
  const allowed=pool.filter(id=>(!campus||stopName(id)===campus||stopName(id)==='intro')&&(!skip||(!visited.has(id)&&!visited.has(pointOf(id)))))
  allowed.sort((a,b)=>score(b)-score(a))
  const chosen=[]
  let used=0
  for(const id of allowed){
    const minutesHere=pointOf(id)?5:3
    if(used+minutesHere>minutes||chosen.length>=10)continue
    if(chosen.some(k=>pointOf(k)&&pointOf(k)===pointOf(id)))continue
    chosen.push(id);used+=minutesHere
  }
  // Keep the highest priority campus first and avoid zigzagging across campuses.
  const groups=[...new Set(chosen.map(stopName))]
  const ids=groups.flatMap(c=>chosen.filter(id=>stopName(id)===c))
  return {ids,who,interest,minutes,used,campus,skip}
}
function preferences(text){
  const match=(patterns,otherwise)=>Object.entries(patterns).find(([,p])=>p.test(text))?.[0]||otherwise
  const who=match({考生:/报考|考生|高中|高三|志愿/,家长:/父母|家长/,校友:/校友|毕业生/,国际学生:/留学|国际学生/,新生:/新生|报到|大一/},walk?.who||'游客')
  const interest=match({人工智能:/人工智能|机器人|新工科|AI/i,计算机:/计算机|软件/,化工:/化工专业|化学/,摄影风景:/拍照|摄影|风景|打卡/,运动艺术:/运动|体育|音乐|艺术/,校史建筑:/历史|校史|建筑/,校园生活:/生活|吃饭|美食|社团/},walk?.interest||'综合')
  const campus=match({wushan:/五山/,town:/大学城/,international:/国际校区/},/改成|换一条/.test(text)?walk?.campus||'':'')
  const num=text.match(/(\d+|[一二三四五六七八九十两]+)\s*分钟?/)
  let minutes=/改成|换一条/.test(text)?walk?.minutes||30:30
  if(num){
    const digit=c=>c==='两'?2:'零一二三四五六七八九'.indexOf(c)
    const [a,b]=num[1].split('十')
    minutes=Number(num[1])||(b===undefined?digit(a):(a?digit(a):1)*10+(b?digit(b):0))
  }else if(/一小时|一个小时/.test(text))minutes=60
  return {who,interest,campus,minutes:Math.max(5,Math.min(60,minutes)),skip:/跳过|没去过|去过的|换一条/.test(text)}
}
function planner(prefs=walk||preferences('')){
  const p=open('定制我的路线')
  const opts={...prefs}
  function update(){
    const trip=planFor(opts.who,opts.interest,opts.campus,opts.minutes,opts.skip)
    stops.replaceChildren()
    add(stops,'p','',trip.ids.length?trip.ids.length+' 站 · 建议体验 '+trip.used+' 分钟，含自由观察和提问，不含实地通勤。':'没有符合条件的站点，请调整校区或取消跳过。')
    for(const id of trip.ids) add(stops,'li','',campusName(stopName(id))+' · '+titleOf(id))
    go.disabled=!trip.ids.length
    go.onclick=()=>{dialog.close();startTrip(trip)}
  }
  for(const [key,name,choices] of [
    ['who','来访身份',Object.keys(audience)],['interest','感兴趣的主题',Object.keys(interests)],
    ['campus','校区',['',...Object.keys(sceneNames)]],
    ['minutes','体验预算（分钟）',[...new Set([5,10,15,20,30,45,60,opts.minutes])].sort((a,b)=>a-b)],
    ['skip','已听过的内容',[false,true]]
  ])selectOption(p,name,choices.map(k=>[k,key==='campus'?campusName(k):key==='skip'?(k?'跳过':'保留'):k]),opts[key],v=>{opts[key]=key==='minutes'?+v:key==='skip'?v==='true':v;update()})
  const stops=add(p,'ol','preview')
  const go=btn(p,'开始这条路线',null,'primary')
  update()
}
function showMap(campus=points[placeId].campus){
  const p=open('校园地图')
  dialog.className='atlas'
  const tabs=add(p,'div','tabs')
  const board=add(p,'div','board')
  const legend=add(p,'p')
  const details=add(p,'div','mapDetails')
  function paint(c){
    tabs.replaceChildren();board.replaceChildren();details.replaceChildren()
    for(const [key,name] of Object.entries(sceneNames))btn(tabs,name,()=>paint(key),key===c?'selected':'')
    board.className='board '+c
    const ids=Object.keys(points).filter(id=>points[id].campus===c)
    const order=walk?walk.ids.map(pointOf).filter(id=>ids.includes(id)):ids
    const positions=order.map(k=>points[k].x+','+points[k].y).join(' ')
    board.innerHTML='<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path class="lake" d="M-5 64Q17 83 27 59T63 54T105 22V38Q73 83 53 66T20 80T-5 76Z"/><path class="street" d="M10 0L38 29L72 44L93 107M-4 70L27 38L52 38L94 10M6 100L70 20L65 -3M-3 24L103 80"/><polyline points="'+positions+'"/></svg>'
    const lake=board.querySelector('.lake'),street=board.querySelector('.street')
    if(c==='town'){
      lake.setAttribute('d','M-5 2L7 0Q39 22 53 8T104 8V16Q67 6 52 19T-5 11Z M38 41Q59 27 64 56Q43 71 38 41Z')
      street.setAttribute('d','M-5 33L85 20L92 85L8 79L6 12 M21 0L30 110 M-5 65L104 51 M54 12L71 105')
    }else if(c==='international'){
      lake.setAttribute('d','M2 86Q4 45 27 44T54 61Q64 83 34 69T2 86Z M85 85L83 -6L96 0V84Z')
      street.setAttribute('d','M10 0L6 39L78 24L88 102 M-5 15L88 9 M58 -3L67 100 M-3 98L104 73')
    }
    for(const id of ids){
      const point=points[id],number=order.indexOf(id)
      const pin=btn(board,point.name,()=>visit(id),'pin'+(placeId===id?' selected':''))
      Object.assign(pin.style,{left:point.x+'%',top:point.y+'%'})
      pin.dataset.id=id
      pin.prepend(add(document.createDocumentFragment(),'i','',visited.has(id)?'✓':number<0?'•':number+1))
      const item=btn(details,'',()=>visit(id),'thumb')
      imageFor(item,point)
      add(item,'span','',point.name)
      if(point.panorama)add(item,'small','','360°')
    }
    legend.textContent=(walk?'虚线按当前路线连接本校区地标。':'虚线为建议游览顺序。')+(practice.mode==='find'?' 点击地标提交答案。':' 点击地标听讲解，✓ 表示已看过。')+'位置仅示意。'
  }
  function visit(id){
    dialog.close()
    if(practice.mode==='find'&&!practice.finished){practice.choose(id);return}
    panorama.close();scenic=true;askById(narrationFor(id))
  }
  paint(campus)
}
function imageFor(parent,point){
  const im=add(parent,'img')
  im.alt=''
  im.onerror=()=>{im.remove();parent.classList.add('no-photo')}
  im.src=point.image
  return im
}
function startTrip(plan){
  if(!plan.ids.length)return
  practice.quit()
  walk={...plan,index:0,offset:0,heard:[]}
  goToStop(0)
}
function goToStop(i,resume=false){
  if(!walk)return
  if(practice.mode)practice.quit()
  if(i>=walk.ids.length){finishTrip();return}
  unlock();pauseMic();$('ended').hidden=true
  walk.index=Math.max(i,0)
  if(!resume)walk.offset=0
  auto=true
  tripBar()
  const id=walk.ids[walk.index]
  askById(walk.ids===defaultTrip?id:narrationFor(id),true)
}
function holdTrip(){
  if(auto&&walk){
    if(player)walk.offset=Math.max(0,(ac.currentTime-started)*speechRate-.35)
    auto=false
    tripBar()
  }
}
function finishTrip(){
  if(!walk)return
  const summary=walk.heard.map(titleOf)
  walk=null;auto=false;tripBar()
  cancel();resumeMic()
  const p=open('本次导览回顾')
  add(p,'p','',summary.length?'听完了 '+summary.length+' 站。可以从这些内容里挑选知识挑战。':'还没有听完一个站点。')
  for(const label of summary)add(p,'div','item',label)
  btn(p,'挑战一下',()=>{dialog.close();practice.start('quiz',summary)},'primary')
  btn(p,'保存游览记录',()=>download('遇见华工-导览记录.txt',summary.join('\n')),'item')
}
function tripBar(){
  const el=$('trip')
  el.replaceChildren()
  el.hidden=!walk
  label($('tour'),auto?'stop':'play',auto?'暂停导览':walk?'继续导览':'自动导览')
  if(!walk)return
  const n=walk.index
  const title=add(el,'div','tripTitle',(auto?'正在导览':'已暂停')+' · '+(n+1)+' / '+walk.ids.length+'　'+titleOf(walk.ids[n]))
  title.title=walk.ids.map(titleOf).join(' → ')
  btn(el,'上一站',()=>goToStop(n-1)).disabled=n===0
  btn(el,auto?'暂停':'继续',toggleTrip)
  btn(el,'下一站',()=>goToStop(n+1)).disabled=n===walk.ids.length-1
  btn(el,'结束',finishTrip)
}
function toggleTrip(){
  if(auto){stop();return}
  if(walk){practice.quit();goToStop(walk.index,true)}
  else startTrip({...preferences(''),ids:defaultTrip})
}
function command(text){
  const q=text.replace(/[。？！?，,.!\s]/g,'')
  if(/(三校精华游|逛遍三个校区|带我逛三个校区|带我逛整个校园)/.test(q)){
    openRoam('highlights',null,true);return true
  }
  if(/(三维|3[Dd]|立体)(校园|漫游|导览)/.test(q)){
    const c=q.includes('大学城')?'town':q.includes('国际')?'international':q.includes('五山')?'wushan':points[placeId]?.campus
    openRoam(c||'wushan',null,true);return true
  }
  if(practice.handle(q))return true
  if(walk){
    if(/^(请|好|好的|小华)*(继续|继续讲|接着讲|接着逛|恢复导览|继续导览|继续参观|回到刚才的路线|继续刚才的路线|回到原路线)(吧|啊)?$/.test(q)){goToStop(walk.index,true);return true}
    if(/^(去|到|请|前往)?(下一站|下一处|跳过|跳过本站)$/.test(q)){goToStop(walk.index+1);return true}
    if(/^(回到|去)?上一站$/.test(q)){goToStop(walk.index-1);return true}
    if(/^(暂停|暂停导览|等等|停一下)$/.test(q)){resumeMic();return true}
    if(/^(结束|停止|退出)导览$/.test(q)){finishTrip();return true}
    if(/^(再听一遍|重播本站|重新讲这一站)$/.test(q)){goToStop(walk.index);return true}
  }
  if(/^(开始|开启)?自动导览$/.test(q)){startTrip({...preferences(''),ids:defaultTrip});return true}
  if(/^(打开|查看|看看)?(校园)?地图$/.test(q)){showMap();resumeMic();return true}
  if(/^(打开|进入|看看)?(360度?)?全景$/.test(q)){panorama.menu();resumeMic();return true}
  if(/^(前面|眼前|这里|这|那|面前|现在看到的).*(是什么|是哪里|是啥|叫什么|哪栋楼|什么地方)/.test(q)&&video.classList.contains('show-scene')&&panorama.id!=='custom'){
    askById(narrationFor(placeId));return true
  }
  if(/规划|定制|安排.*(路线|参观)|换一条路线|带我(逛|游览|参观).*(分钟|小时)|(?:分钟|小时).*(带我|逛|参观|导览)|改成.*(路线|主题)/.test(q)){
    const prefs=preferences(q)
    const plan=planFor(prefs.who,prefs.interest,prefs.campus,prefs.minutes,prefs.skip)
    if(!plan.ids.length){planner(prefs);resumeMic();return true}
    const text='为你安排了'+plan.ids.length+'站，主题是'+plan.interest+'。'+plan.ids.map(titleOf).join(' → ')
    message(text,{id:'itinerary',text,local:true,suggestions:[]})
    startTrip(plan)
    return true
  }
  return false
}
function setupExplore(){
  $('tour').onclick=toggleTrip
  $('map').onclick=()=>showMap()
  $('plan').onclick=()=>planner()
  $('vr').onclick=()=>panorama.menu()
  $('where').onclick=()=>showMap()
  $('play').onclick=()=>practice.menu()
  $('lab').onclick=()=>measure.show()
  panorama.init()
}
