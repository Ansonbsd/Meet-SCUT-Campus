'use strict'
// Each quiz references a guide card. The correct choice is shuffled with the
// distractors; answers are evaluated locally, independent of the language model.
const challenges=[
 ['history','华工的办学源头可追溯到哪一年？','1918年|1934年|1952年','1918 年对应办学源头，1952 年是华南工学院正式组建的年份。'],
 ['stairs','沿百步梯上行，会通向哪一栋楼？','十二号楼|一号楼|六号楼','百步梯沿山通往十二号楼，另有“石梯砺步”的美称。'],
 ['steps','档案馆怎么描述百步梯的台阶数量？','一百多级|正好一百级|五十级','档案馆的介绍没有给出确切级数。'],
 ['town','大学城校区在哪一年正式启用？','2004年|1952年|2019年','大学城校区于 2004 年 8 月启用。'],
 ['t_library','大学城图书馆面向哪条江？','珠江|长江|黄河','面向珠江、张开双臂，寓意拥抱知识与智慧。'],
 ['gym','大学城体育馆承办过哪个项目？','柔道|跳水|赛艇','2010 年广州亚运会和亚残运会期间，这里承办过柔道、摔跤等项目。'],
 ['international','三个校区中，哪一个主打新工科？','广州国际校区|大学城校区|五山校区','广州国际校区以新工科与国际化教育为特色。'],
 ['i_library','广州国际校区图书馆像什么？','博士帽|帆船|展开的双臂','这顶博士帽寓意“知识之冠”。'],
 ['statue','五山中山像位于哪里？','一号楼前|人文馆里|图书馆内','从五山南门向前走，一号楼前就是中山像。'],
 ['motto','华工校训出自哪部典籍？','中庸|论语|孟子','博学慎思，明辨笃行，源自《礼记·中庸》。'],
 ['w_library','哪座图书馆由新老馆相连而成？','五山图书馆|大学城图书馆|国际校区图书馆','五山校区正门东侧的图书馆保留了新老馆相连的格局。'],
 ['lakes','金银岛和湖中亭属于哪个校区的游览线索？','五山校区|大学城校区|广州国际校区','在五山可以沿着湖滨路寻找这两处景点。']
]
const clues=[
 ['stairs','我沿山向上，通往十二号楼。名字里有个数字。'],
 ['t_library','我把双臂伸向珠江，迎接寻找知识的人。'],
 ['i_library','我戴着一顶大大的博士帽，连接着生活区和教学区。'],
 ['statue','在五山南门往前走，我就在一号楼前迎接你。'],
 ['gym','我曾经迎接亚运会的柔道和摔跤选手。'],
 ['stone','我是一块花岗岩，在木兰山路上，身上刻着十五个字。'],
 ['museum','我是五山校史馆所在的建筑。']
]
function shuffled(a){
  const b=[...a]
  for(let i=b.length-1;i>0;i--){
    const j=Math.floor(Math.random()*(i+1))
    ;[b[i],b[j]]=[b[j],b[i]]
  }
  return b
}
const practice={
  mode:null,finished:false,
  menu(){
    const p=open('探索挑战')
    add(p,'p','','小华会优先考你刚听过的内容。可点选、打字，或打开语音直接回答。')
    for(const [key,name,desc] of [['quiz','校园知识挑战','三道选择题 · 答错后可以听解析'],['find','地图寻宝','根据线索在三个校区里找地标']]){
      const b=btn(p,'',()=>{dialog.close();this.start(key)},'activity')
      add(b,'strong','',name);add(b,'span','',desc)
    }
  },
  start(mode,preferred=[]){
    reset()
    this.mode=mode;this.finished=false
    this.tasks=shuffled(mode==='quiz'?challenges:clues)
    const rank=t=>preferred.includes(titleOf(t[0]))?2:visited.has(t[0])?1:0
    this.tasks.sort((a,b)=>rank(b)-rank(a))
    this.tasks=this.tasks.slice(0,3)
    this.answers=[]
    this.next()
  },
  quit(){
    this.mode=null
    $('exercise').hidden=true
    document.querySelector('.explore').hidden=false
  },
  panel(title){
    const p=$('exercise')
    p.hidden=false;p.replaceChildren()
    document.querySelector('.explore').hidden=true
    const row=add(p,'div','row')
    add(row,'strong','',title);add(row,'span','flex')
    btn(row,'退出挑战',()=>{reset();this.quit();resumeMic()})
    return p
  },
  next(){
    reset()
    this.answered=false
    const i=this.answers.length
    if(i===this.tasks.length){this.report();return}
    const [id,q,options]=this.tasks[i]
    this.id=id
    const p=this.panel((this.mode==='quiz'?'校园知识':'地图寻宝')+'　'+(i+1)+' / '+this.tasks.length)
    add(p,'h3','',q)
    const choices=add(p,'div','answers')
    let prompt=q
    if(this.mode==='quiz'){
      this.correct=options.split('|')[0]
      this.options=shuffled(options.split('|'))
      this.options.forEach((s,j)=>btn(choices,'ABC'[j]+'　'+s,()=>this.choose(s)))
      prompt+=' 选项依次是，'+this.options.join('，')+'。'
    }else{
      this.correct=id
      btn(choices,'打开地图找一找',()=>showMap())
      btn(choices,'提示校区',()=>{reset();localReply('试试看，去'+campusName(points[id].campus)+'找一找。','gentle')})
    }
    localReply(prompt,'happy','challenge')
  },
  choose(value){
    if(!this.mode||this.answered||this.finished)return
    reset();this.answered=true
    const ok=value===this.correct
    const solution=this.mode==='find'?points[this.id].name:this.correct
    const [id,q,,why]=this.tasks[this.answers.length]
    this.answers.push({id,q,solution,ok})
    const p=this.panel(ok?'答对了':'一起看看答案')
    add(p,'h3','',solution)
    const feedback=(ok?'答对了！':'正确答案是'+solution+'。')+(why||'这个地标在'+campusName(points[id].campus)+'。')
    add(p,'p','',why||q)
    const row=add(p,'div','answers')
    btn(row,'听相关讲解',()=>askById(id))
    btn(row,this.answers.length===this.tasks.length?'查看成绩':'下一题',()=>this.next(),'primary')
    localReply(feedback,ok?'excited':'gentle','feedback')
  },
  report(){
    this.finished=true
    const score=this.answers.filter(a=>a.ok).length
    const badge=['初访华园','校园观察员','地标达人','华园领航员'][score]
    const title=badge+' · '+score+' / 3'
    const p=this.panel('挑战完成')
    add(p,'h3','',title)
    const lines=this.answers.map(a=>(a.ok?'✓ ':'× ')+a.q+'　'+a.solution)
    const row=add(p,'div','answers')
    btn(row,'保存学习报告',()=>download('遇见华工-学习报告.txt',[title,...lines].join('\n')))
    btn(row,'再来一次',()=>this.start(this.mode))
    localReply('挑战完成，答对了'+score+'题。获得称号，'+badge+'！',score>=2?'excited':'gentle')
    for(const a of this.answers){
      btn(p,(a.ok?'✓ ':'× ')+a.solution+' · 复习',()=>askById(a.id),'review')
    }
  },
  handle(q){
    if(/^(开始|玩|我要玩)?(地图)?寻宝$/.test(q)){this.start('find');return true}
    if(/^(开始|玩|我要玩)?(校园)?(知识挑战|答题)$/.test(q)){this.start('quiz');return true}
    if(!this.mode)return false
    if(/^(退出|结束)(挑战|答题|寻宝)$/.test(q)){this.quit();resumeMic();return true}
    if(this.finished)return false
    if(this.answered){
      if(/下一题|继续答题|看成绩|查看成绩/.test(q)){this.next();return true}
      return false
    }
    if(this.mode==='find'){
      const alias=q.replace('广州国际校区','国际校区').replace('大学城校区','大学城')
      const id=Object.keys(points).find(key=>alias.includes(points[key].name))
      if(id){this.choose(id);return true}
    }else{
      const pick=q.toUpperCase().replace(/^(我选|选|答案是|我觉得是|第)/,'').replace(/(个|项|吧|啊)$/,'')
      const keys=['A','B','C','一','二','三','1','2','3','诶','比','西','甲','乙','丙']
      const mapped=keys.indexOf(pick)
      const normalized=pick.replace(/[零〇一二三四五六七八九]/g,v=>v==='零'?0:'〇一二三四五六七八九'.indexOf(v))
      const choice=mapped<0?this.options.find(v=>pick.includes(v)||normalized.includes(v)||v===normalized+'年'):this.options[mapped%3]
      if(choice){this.choose(choice);return true}
    }
    return false
  }
}
