'use strict'

// Keep only one unfinished turn in memory. The visible transcript is a
// preview of the local ASR result. Only the final pass enters chat history.
const capture={
 source:null,filter:null,pending:null,preview:null,turn:null,reference:null,
 idle:0,floor:.002,meter:0,failures:0
}

function micHint(text=''){
 const holder=$('micFeedback'),hint=$('partial')
 if(holder)holder.hidden=!text
 if(hint&&hint.textContent!==text)hint.textContent=text
 if(!text&&$('level'))$('level').style.width='0%'
}

function newTurn(){
 return {frames:[],spans:[],active:false,quiet:0,voiced:0,lastPreview:0,draft:'',replied:false}
}

function pauseMic(){
 capture.preview?.abort()
 capture.pending?.abort()
 capture.preview=capture.pending=null
 capture.turn=newTurn()
 capture.idle=0
 if(!stream)micHint()
 else if(!continuous)closeMic()
 else micHint('可以随时插话')
}

function closeMic(){
 conversation++
 clearTimeout(monitor)
 if(micNode){
  if(micNode.port){micNode.port.onmessage=null;micNode.port.close()}
  else micNode.onaudioprocess=null
  micNode.disconnect()
 }
 capture.source?.disconnect()
 capture.filter?.disconnect()
 capture.source=capture.filter=capture.reference=micNode=null
 if(stream)for(const t of stream.getTracks()){t.onended=null;t.stop()}
 if(micCtx&&micCtx.state!=='closed')micCtx.close().catch(()=>{})
 stream=micCtx=null
 pauseMic()
 label($('mic'),'mic','语音对话')
 $('mic').classList.remove('on')
 $('mic').setAttribute('aria-pressed','false')
 $('mic').title='开始语音对话'
 $('mic').disabled=false
 if(stage==='聆听中'||stage==='识别中')status('在线')
}

function resumeMic(){
 // A single-shot turn releases the device before the final ASR result.
 // Stopping that turn must still invalidate its in-flight request.
 pauseMic()
 if(stream){status('聆听中');micHint('正在听，请说话')}
}

function wave(frames){
 // Every frame has already been resampled to 320 samples at 16 kHz.
 const size=frames.length*640,data=new ArrayBuffer(size+44),v=new DataView(data)
 const ascii=(p,t)=>[...t].forEach((c,i)=>v.setUint8(p+i,c.charCodeAt(0)))
 ascii(0,'RIFF');ascii(8,'WAVEfmt ');ascii(36,'data')
 for(const [p,k] of [[4,size+36],[16,16],[24,16000],[28,32000],[40,size]])v.setUint32(p,k,true)
 for(const [p,k] of [[20,1],[22,1],[32,2],[34,16]])v.setUint16(p,k,true)
 let pos=44
 for(const frame of frames)for(const x of frame){
  v.setInt16(pos,Math.max(-1,Math.min(1,x))*32767,true);pos+=2
 }
 return data
}

function micBlock(x){
 if(x.length===320)return x
 const b=new Float32Array(320)
 for(let i=0;i<320;i++){
  const start=Math.floor(i*x.length/320),end=Math.max(start+1,Math.floor((i+1)*x.length/320))
  let sum=0
  for(let j=start;j<end;j++)sum+=x[j]
  b[i]=sum/(end-start)
 }
 return b
}

// Supplement device AEC with a normalized correlation test against a short
// window of the actual outgoing waveform. Use 4 kHz only for matching. ASR
// and partial transcripts always keep the full 16 kHz microphone signal.
function playbackEcho(block,tail){
 if(!sound||!Number.isFinite(started))return false
 const refPlayer=player||tail?.source
 if(!refPlayer?.buffer)return false
 const ratio=refPlayer.playbackRate.value,buffer=refPlayer.buffer
 let ref=capture.reference
 if(!ref||ref.buffer!==buffer||ref.ratio!==ratio){
  const pcm=buffer.getChannelData(0),stride=buffer.sampleRate*ratio/16000
  const fine=new Float32Array(Math.floor(pcm.length/stride)),samples=new Float32Array(Math.floor(fine.length/4))
  // Match the microphone's 85 Hz biquad so low vowels do not bias the delay estimate.
  const w=2*Math.PI*85/16000,alpha=Math.sin(w)/1.4
  const b=(1+Math.cos(w))*.5/(1+alpha),a1=-2*Math.cos(w)/(1+alpha),a2=(1-alpha)/(1+alpha)
  let j=0,x1=0,x2=0,y1=0,y2=0
  for(let i=0;i<fine.length;i++){
   const start=j,end=Math.floor((i+1)*stride)
   let total=0
   for(;j<end;j++)total+=pcm[j]
   const x=total/(end-start||1)
   fine[i]=b*(x-2*x1+x2)-a1*y1-a2*y2
   x2=x1;x1=x;y2=y1;y1=fine[i]
   samples[i>>2]+=fine[i]*.25
  }
  ref=capture.reference={samples,fine,ratio,buffer}
 }
 const y=ref.samples,now=Math.trunc((ac.currentTime-started)*4000)
 const end=player?y.length:Math.floor((tail.stop-started)*4000)
 const first=Math.max(0,now-1520),last=Math.min(end-80,y.length-80,now+80)
 if(last<first)return false
 const x=new Float32Array(80)
 let energy=0,a=0
 for(let i=0;i<80;i++){
  const j=4*i
  x[i]=(block[j]+block[j+1]+block[j+2]+block[j+3])*.25
  energy+=x[i]*x[i];a+=y[first+i]*y[first+i]
 }
 if(energy<1e-5)return false
 let peak=0,position=0
 for(let i=first;i<=last;i++){
  if(a>.0001){
   let dot=0
   for(let j=0;j<80;j++)dot+=x[j]*y[i+j]
   const score=dot*dot/(energy*a)
   if(score>peak){peak=score;position=4*i}
  }
  if(i<last)a+=y[i+80]**2-y[i]**2
 }
 if(peak<.36)return false
 // Refine the delay at 16 kHz. Do not mute the local speaker just because
 // their voice overlaps a loud, still-correlated syllable from the avatar.
 const fine=ref.fine
 let best=0,power=0,offset=0,gain=0
 for(let i=0;i<320;i++)power+=block[i]*block[i]
 for(let k=Math.max(0,position-4);k<=Math.min(position+4,fine.length-320);k++){
  let dot=0,p=0
  for(let i=0;i<320;i++){dot+=fine[k+i]*block[i];p+=fine[k+i]**2}
  const score=dot*dot/(p*power||1)
  if(score>best){best=score;offset=k;gain=dot/p}
 }
 if(best>.80||peak>.82)return true
 if(best>.36&&Math.sqrt((1-best)*power/320)>.022){
  for(let i=0;i<320;i++)block[i]-=gain*fine[offset+i]
  return false
 }
 return true
}

async function hear(turn,final){
 if(final){
  measure.start(turn)
  turn.replied=true
  capture.preview?.abort()
  if(!continuous)closeMic()
  status('识别中')
  micHint(turn.draft||'正在识别…')
 }
 const key=final?'pending':'preview',controller=new AbortController()
 capture[key]=controller
 const call=conversation,stamp=serial
 const timer=setTimeout(()=>controller.abort(),final?12000:1800)
 let text='',failed=false
 try{
  const res=await fetch('/api/hear',{method:'POST',body:wave(turn.frames),signal:controller.signal,
   headers:{'Content-Type':'audio/wav','X-ASR-Pass':final?'final':'preview'}})
  if(!res.ok)throw Error('HTTP '+res.status)
  text=(await res.json()).text?.trim()||''
 }catch{failed=true}
 finally{clearTimeout(timer)}
 if(capture[key]!==controller||conversation!==call)return
 capture[key]=null
 if(serial!==stamp){
  if(final&&stream&&stage==='识别中')resumeMic()
  return
 }
 if(!final){
  if(!turn.replied&&text){turn.draft=text;micHint(text)}
  return
 }
 capture.failures=failed?capture.failures+1:0
 if(text){
  micHint(stream?'可以随时插话':'')
  measure.heard(text)
  ask(text,undefined,false,true)
  return
 }
 if(capture.failures>=3){
  closeMic();toast('语音服务多次未响应，已关闭麦克风。请检查启动窗口后重试')
  return
 }
 toast(failed?'识别服务暂时不可用，请重试或输入文字':'没听清，请再说一次')
 measure.ongoing=null
 status('在线');micHint()
 if(turn.roaming&&roam?.active)roam.resume()
 else if(turn.walking&&walk)goToStop(walk.index,true)
 else resumeMic()
}

function micFrame(input){
 if(!stream||capture.pending)return
 const turn=capture.turn
 if(!turn||turn.replied)return
 const block=micBlock(input)
 let energy=0,delta=0
 for(let i=1;i<block.length;i++){energy+=block[i]**2;delta+=(block[i]-block[i-1])**2}
 const rms=Math.sqrt(energy/320)
 const speaking=!!player&&sound
 const threshold=Math.max(speaking ? .014 : .0065,capture.floor*(speaking?4:2.7))
 const signal=rms>threshold&&delta/energy>.0004&&delta/energy<2.6
 // The loudspeaker tail can outlive player.stop() by a few frames. Keep
 // comparing against actually played samples during the first part of barge-in.
 if(turn.tail&&ac.currentTime-turn.tail.stop>.38)turn.tail=null
 const echo=(speaking||turn.tail)&&signal&&playbackEcho(block,turn.tail)
 const voice=signal&&!echo
 if(voice){
  turn.lastVoice=performance.now()
  if(!turn.active&&!turn.spans.includes(1))turn.firstVoice=turn.lastVoice
 }
 capture.meter=Math.max(Math.min(1,rms*8)**.65,capture.meter*.82)
 if($('level'))$('level').style.width=Math.round(capture.meter*100)+'%'
 if(!turn.active&&!speaking&&!signal)capture.floor=.97*capture.floor+.03*Math.min(rms,.012)
 // A limited pre-roll preserves the first consonant and never grows during idle time.
 turn.frames.push(echo?new Float32Array(320):block)
 if(!turn.active){
  if(turn.frames.length>17)turn.frames.shift()
  turn.spans.push(voice?1:0)
  if(turn.spans.length>11)turn.spans.shift()
  turn.voiced=turn.spans.reduce((a,b)=>a+b,0)
  if(turn.voiced<(speaking?7:4)){
   if(!player&&!auto&&stage==='聆听中'&&++capture.idle>=3750){
    closeMic();toast('长时间未检测到说话，麦克风已关闭')
   }
   return
  }
  capture.idle=0;turn.active=true
  if(player||auto||roam?.running||stage!=='聆听中'){
   if(roam?.active)turn.roaming=roam.hold()
   turn.walking=auto
   if(player){
    turn.cut=Math.round(performance.now()-turn.firstVoice)
    turn.tail={source:player,stop:ac.currentTime}
   }
   holdTrip();cancel();status('聆听中')
  }
  motion(1);micHint('正在听…')
 }else if(voice)turn.voiced++
 turn.quiet=voice?0:turn.quiet+1
 const endpoint=turn.draft&&/^(带我去)?(五山|大学城|广州国际|国际)校区$|^(继续|下一站|暂停|再见)$/.test(turn.draft)?18:25
 if(turn.quiet>=endpoint||turn.frames.length>=1250){
  if(turn.voiced<8){resumeMicIfNoise();return}
  // Leave a brief trailing pause in the final clip for decoding.
  if(turn.quiet>9)turn.frames.splice(turn.frames.length-turn.quiet+9)
  hear(turn,true)
 }else if(!capture.preview&&turn.frames.length>=34&&turn.frames.length-turn.lastPreview>=Math.max(25,Math.ceil(turn.frames.length/6))&&turn.quiet<9){
  turn.lastPreview=turn.frames.length
  hear(turn,false)
 }
}
function resumeMicIfNoise(){
 capture.preview?.abort();capture.preview=null
 const restart=capture.turn?.walking
 const walking3D=capture.turn?.roaming
 capture.turn=newTurn()
 micHint('正在听，请说话')
 if(walking3D&&roam?.active)roam.resume()
 else if(restart&&walk)goToStop(walk.index,true)
}

async function listen(id){
 const ctx=micCtx,src=capture.source=ctx.createMediaStreamSource(stream)
 const high=capture.filter=ctx.createBiquadFilter()
 high.type='highpass';high.frequency.value=85;high.Q.value=.7
 src.connect(high)
 let node,timer
 try{
  // Some browsers leave addModule pending indefinitely even on loopback.
  // A late module load cannot attach a second capture node.
  await Promise.race([
   ctx.audioWorklet.addModule('/worklet.js'),
   new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('worklet timeout')),650)})
  ])
  if(id!==conversation)return
  node=new AudioWorkletNode(ctx,'campus-mic',{numberOfInputs:1,numberOfOutputs:1,outputChannelCount:[1]})
  node.port.onmessage=e=>{if(id===conversation)micFrame(e.data)}
  node.onprocessorerror=()=>{if(id===conversation){closeMic();toast('录音异常，请重新开启麦克风')}}
 }catch{
  if(id!==conversation)return
  // Compatibility path for older WebViews lacking AudioWorklet.
  node=ctx.createScriptProcessor(1024,1,1)
  const slice=new Float32Array(Math.round(ctx.sampleRate/50))
  let n=0
  node.onaudioprocess=e=>{
   if(id!==conversation)return
   for(const x of e.inputBuffer.getChannelData(0)){
    slice[n++]=x
    if(n===slice.length){micFrame(slice.slice());n=0}
   }
  }
 }finally{clearTimeout(timer)}
 micNode=node
 high.connect(node);node.connect(ctx.destination)
}

async function microphone(){
 if(stream){closeMic();return}
 if(auto||roam?.active){unlock();$('ended').hidden=true}
 else reset()
 const id=++conversation,stamp=serial
 $('mic').disabled=true
 try{
  const input=await navigator.mediaDevices.getUserMedia({video:false,audio:{
   channelCount:1,echoCancellation:true,noiseSuppression:true,autoGainControl:true
  }})
  if(id!==conversation||stamp!==serial){input.getTracks().forEach(t=>t.stop());return}
  stream=input
  input.getAudioTracks()[0].onended=()=>{
   if(id===conversation){closeMic();toast('麦克风连接已断开，请重新选择录音设备')}
  }
  micCtx=new AudioContext({latencyHint:'interactive'})
  await micCtx.resume()
  if(id!==conversation)return
  if(stamp!==serial){closeMic();return}
  capture.floor=.002;capture.meter=capture.failures=0;capture.turn=newTurn()
  await listen(id)
  if(id!==conversation)return
  if(stamp!==serial){closeMic();return}
  const text=continuous?'退出语音':'取消聆听'
  label($('mic'),'mic',text)
  $('mic').classList.add('on');$('mic').title=text
  $('mic').setAttribute('aria-pressed','true')
  if(!player)status('聆听中')
  motion(1);micHint(player?'可以随时插话':'正在听，请说话')
 }catch(e){
  if(id!==conversation)return
  closeMic()
  toast(e.name==='NotFoundError'?'未找到麦克风，请连接设备或输入文字':
   e.name==='NotAllowedError'?'麦克风未获授权，请允许录音或输入文字':'无法启动麦克风，请检查设备后重试')
 }finally{if(id===conversation)$('mic').disabled=false}
}

