'use strict'
// Tone is a response to explicit words and the current task. No biometric inference.
const tones = {
  explain: {rate:1, smile:0, tilt:0, nod:1, brow:0},
  happy: {rate:1.02, smile:.22, tilt:1, nod:1, brow:.1},
  excited: {rate:1.08, smile:.36, tilt:1.3, nod:1.42, brow:.38},
  gentle: {rate:.91, smile:.105, tilt:-2.5, nod:.6, brow:.08},
  focus: {rate:.94, smile:-.03, tilt:.2, nod:.7, brow:.16},
  think: {rate:.96, smile:-.13, tilt:-1.4, nod:.6, brow:0},
  farewell: {rate:.92, smile:.18, tilt:2, nod:1.2, brow:.1}
}
function feeling(q){
  if(/没考上|没被录取|紧张|害怕|担心|焦虑|难过|没听懂|听不懂|没听清|太快|慢点|慢一点/.test(q))return 'gentle'
  if(/迷路|找不到|走错|赶时间|有点急/.test(q))return 'focus'
  if(/我.*(?:考上|被录取|收到.*通知书)|太开心|好激动|真棒/.test(q)&&!/能否|能不能|能考上|能被录取|分数|多少分|想考上|如果/.test(q))return 'excited'
  return ''
}
function moodFor(card,line){
  if(card.tone)return card.tone
  if(card.id==='bye')return 'farewell'
  if(card.id==='unknown')return 'think'
  if(/请.*核|注意|预约|地铁|公告/.test(line))return 'focus'
  if(/欢迎|你好|有趣|开心|喜欢|可爱|美丽|谢谢/.test(line))return 'happy'
  return card.emotion||'explain'
}
function localReply(text,tone='explain',id='notice',extra={}){
  const card={id,text,tone,local:true,suggestions:[],...extra}
  message(text,card)
  speak(card)
}
function respondToFeeling(q,tone){
  if(!tone||q==='换个说法')return false
  if(/^(我|刚才|我刚才|刚刚|刚刚我|有点|不好意思|能)?(没听懂|听不懂|没听清|太快|再慢点|慢点|慢一点)/.test(q)&&lastTopic){
    const card={...lastTopic,tone:'gentle'}
    message(card.text,card)
    speak(card)
    return true
  }
  if(/图书馆|坐车|交通|在哪|校训|校史|地铁|饭堂|食堂|怎么去|怎么走|百步梯|专业|校区|参观|导览|预约/.test(q))return false
  if(tone==='excited')localReply('太棒了，恭喜你！欢迎来华工。要不要一起看看新生常去的地方？',tone,'cheer',{suggestions:['帮我规划新生路线','华工有什么社团？']})
  else if(tone==='focus')localReply('先别着急。你在哪个校区，附近能看到什么建筑？我可以帮你对照校园地标。',tone,'orient',{suggestions:['打开地图','地铁怎么到华工？']})
  else localReply('没关系，我们慢慢来。你想先看一眼校园地图，还是听听五山的故事？',tone,'care',{suggestions:['打开地图','带我去五山校区']})
  return true
}

const measure={
  entries:[], ongoing:null,
  start(turn){
    this.ongoing={end:turn.lastVoice,asrAt:performance.now(),cut:turn.cut}
  },
  heard(text){
    if(!this.ongoing)return
    this.ongoing.heardAt=performance.now()
    this.ongoing.text=text
  },
  attach(){
    const m=this.ongoing
    if(m?.heardAt)m.serial=serial
  },
  firstSound(buffer){
    const m=this.ongoing
    if(!m||m.serial!==serial)return
    const first=buffer.getChannelData(0).findIndex(s=>Math.abs(s)>.01)
    const at=performance.now()+Math.max(0,first)*1000/buffer.sampleRate
    this.entries.push({提问:m.text,断句毫秒:Math.round(m.asrAt-m.end),
      识别毫秒:Math.round(m.heardAt-m.asrAt),首声毫秒:Math.round(at-m.end),
      打断毫秒:m.cut??null,静音:!sound})
    this.ongoing=null
  },
  show(){
    const p=open('语音实测')
    add(p,'p','','请在主界面开启语音，分别试试安静、外放和插话。可说“带我去大学城校区”，播报时说“百步梯有多少级”，再问“华工校训是什么”。')
    add(p,'p','','首声从末次检测到人声，算到浏览器启动播放加上音频开头的静音，不含扬声器硬件延迟。打断从检测到起音算到停止播报。只保存本页的转写和耗时，不保存录音。')
    const times=this.entries.filter(m=>!m.静音).map(m=>m.首声毫秒).sort((a,b)=>a-b)
    if(times.length){
      const n=times.length
      add(p,'h3','',n+' 次有声回答 · 中位数 '+Math.round((times[n>>1]+times[(n-1)>>1])/2)+' ms')
    }
    for(const m of [...this.entries].reverse()){
      add(p,'strong','',m.提问)
      add(p,'p','','断句 '+m.断句毫秒+' · 识别 '+m.识别毫秒+' · 首声 '+m.首声毫秒+(m.打断毫秒!=null?' · 打断 '+m.打断毫秒:'')+' ms'+(m.静音?'（静音）':''))
    }
    if(this.entries.length){
      btn(p,'导出本轮数据',()=>download('遇见华工-语音实测.json',JSON.stringify(this.entries,null,2)),'primary')
      btn(p,'清空实测记录',()=>{this.entries=[];this.show()},'item')
    }
  }
}
function download(name,content){
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([content],{type:'text/plain;charset=utf-8'}))
  a.download=name;a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),5000)
}
