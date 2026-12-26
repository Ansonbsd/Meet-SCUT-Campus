'use strict'

// No playback in this node. Transfer a mono block every 20 ms, even when
// the rendering thread receives a different Web Audio quantum size.
class CampusMic extends AudioWorkletProcessor {
 constructor(){
  super()
  this.size=Math.round(sampleRate/50)
  this.block=new Float32Array(this.size)
  this.used=0
 }
 process(inputs){
  const x=inputs[0][0]
  if(!x)return true
  for(let i=0;i<x.length;i++){
   this.block[this.used++]=x[i]
   if(this.used===this.size){
    this.port.postMessage(this.block,[this.block.buffer])
    this.block=new Float32Array(this.size)
    this.used=0
   }
  }
  return true
 }
}
registerProcessor('campus-mic',CampusMic)
