"""Run against an already-running local service with Chrome and Python Playwright.

python tests/mic_turns.py http://127.0.0.1:17422/
Only the project WAV fixture and a controlled virtual audio loop are used.
"""
from pathlib import Path
from base64 import b64encode
from time import monotonic
import sys
from playwright.sync_api import sync_playwright

url=sys.argv[1]
wav=Path(__file__).with_name('ask.wav').resolve()
assert url.startswith('http://127.0.0.1:')
errors=[]

def page_for(browser):
    p=browser.new_page(viewport={'width':1250,'height':820})
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.route('https://**/*',lambda route:route.abort())
    p.goto(url,wait_until='domcontentloaded')
    p.wait_for_selector('.bubble')
    p.set_default_timeout(13000)
    return p

def wait(p,expr):
    try:
        end=monotonic()+28
        while monotonic()<end:
            if p.evaluate(expr):return
            p.wait_for_timeout(75)
        raise AssertionError(expr)
    except Exception:
        print('Waiting for',expr,p.locator('body').inner_text()[:650],errors,flush=True)
        raise

def inject_question(p,echo=False):
    # Inject the next turn only once playback is under way. Model latency and
    # the first generated sentence length can both vary from one run to another.
    p.evaluate("""async ({data,echo})=>{
       const ctx=echo?ac:micCtx
       const pcm=Uint8Array.from(atob(data),c=>c.charCodeAt(0))
       const src=ctx.createBufferSource()
       src.buffer=await ctx.decodeAudioData(pcm.buffer)
       src.connect(echo?loopback:capture.filter)
       const first=src.buffer.getChannelData(0).findIndex(x=>Math.abs(x)>.01)
       const offset=Math.max(0,first/src.buffer.sampleRate-.16)
       const firstSound=ctx.currentTime+first/src.buffer.sampleRate-offset
       const signal=voiceAbort.signal
       window.interruption=null
       signal.addEventListener('abort',()=>{
         window.interruption={
           elapsed:ac.currentTime-started,
           duration:player?.buffer.duration,
           fromVoiceMs:1000*(ctx.currentTime-firstSound)
         }
       },{once:true})
       src.start(0,offset)
    }""",dict(data=b64encode(wav.read_bytes()).decode(),echo=echo))
    wait(p,"!!interruption && !player && stage==='聆听中' && capture.turn.active")
    metrics=p.evaluate('interruption')
    assert 0<metrics['elapsed']<metrics['duration'] and metrics['fromVoiceMs']>0,metrics
    print('Voice cut (s), playing segment (s), first signal to cancel (ms):',
          *(round(metrics[k],3) for k in ('elapsed','duration','fromVoiceMs')),flush=True)

def check_turns(browser):
    p=page_for(browser)
    p.evaluate("""() => {
      window.previews=[];
      window.peak=0;
      new MutationObserver(() => {
        const text=$('partial').textContent
        if(stage==='聆听中' && /大学|带我/.test(text))previews.push(text)
        peak=Math.max(peak,parseFloat($('level').style.width)||0)
      }).observe($('micFeedback'),{childList:true,characterData:true,subtree:true,attributes:true})
    }""")
    p.click('#mic')
    wait(p,"stage==='聆听中' && !!micNode")
    pipeline=p.evaluate("micNode.constructor.name")
    assert pipeline in ('AudioWorkletNode','ScriptProcessorNode'),pipeline
    if '--require-worklet' in sys.argv:assert pipeline=='AudioWorkletNode'
    wait(p,"stage==='讲解中' && !!player && current.id==='town'")
    assert p.evaluate("peak>8 && previews.length>0")
    print(pipeline,'partial feedback:',p.evaluate("Array.from(new Set(previews))"),flush=True)
    print('First turn latency:',p.evaluate("measure.entries[0]"),flush=True)
    print('First answer from',p.evaluate("current.generated?'local Qwen':'source card'"),flush=True)
    p.wait_for_timeout(420)
    inject_question(p)
    wait(p,"document.querySelectorAll('.mine').length===2 && current.id==='town' && stage==='讲解中'")
    print('Interrupted playback and accepted the next question.',flush=True)
    p.click('#interrupt')
    wait(p,"stage==='聆听中'")
    p.evaluate("window.tr=stream.getTracks()[0]")
    p.click('#mic')
    wait(p,"!stream && !micCtx && !micNode && stage==='在线' && tr.readyState==='ended' && $('micFeedback').hidden")
    p.close()

def check_recovery(browser):
    p=page_for(browser)
    failures=[]
    def first_failure(route):
        if route.request.headers.get('x-asr-pass')=='final' and not failures:
            failures.append(True)
            route.fulfill(status=503,body='{}')
        else:route.continue_()
    p.route('**/api/hear',first_failure)
    p.click('#mic')
    wait(p,"!$('toast').hidden && $('toast').textContent.includes('识别服务') && stage==='聆听中'")
    assert p.locator('.mine').count()==0
    wait(p,"stage==='讲解中' && current.id==='town'")
    assert failures and p.locator('.mine').count()==1
    p.click('#mic')
    wait(p,"!stream && !!player")
    print('Recovered from one failed final ASR request without sending a partial.',flush=True)
    p.close()

def check_generated(browser):
    # A continuous silent stream plus a controlled spoken question, to avoid
    # races between model warm-up and automatic microphone-file playback.
    p=page_for(browser)
    p.evaluate("""() => navigator.mediaDevices.getUserMedia=async ()=>{
       window.loopback=ac.createMediaStreamDestination()
       const mute=ac.createGain()
       mute.gain.value=0
       volume.connect(mute);mute.connect(loopback)
       return loopback.stream
    }""")
    p.click('#mic')
    wait(p,"stage==='聆听中'")
    for text,topic in [('我想先看看五山','wushan'),('华工的三个校区分别叫什么','campuses'),('华工的校训是什么意思呢','motto')]:
        p.fill('#question',text)
        p.press('#question','Enter')
        wait(p,f"stage==='讲解中' && !!player && current.id==='{topic}'")
        if p.evaluate("!!current.generated"):break
        p.click('#interrupt')
    else:raise AssertionError('No generated turn to interrupt. Check the local model.')
    count=p.locator('.mine').count()
    p.wait_for_timeout(420)
    inject_question(p,echo=True)
    wait(p,f"document.querySelectorAll('.mine').length==={count+1} && current.id==='town' && stage==='讲解中'")
    print('Local Qwen playback interrupted and switched to University Town.',flush=True)
    p.close()

def check_single(browser):
    p=page_for(browser)
    p.evaluate("""() => {
        Worklet.prototype.addModule=async ()=>{throw new Error('Simulated worklet load error')}
    }""")
    p.click('#settings')
    p.locator('select').filter(has=p.locator('option[value="false"]',has_text='单次')).select_option('false')
    p.click('#close')
    p.click('#mic')
    wait(p,"micNode && !micNode.port")
    wait(p,"stage==='讲解中' && current.id==='town'")
    assert p.evaluate("!stream && !micNode && !micCtx && $('micFeedback').hidden")
    print('Fallback capture and single question mode release input.',flush=True)
    p.close()

def check_cancel(browser):
    p=page_for(browser)
    p.click('#settings')
    p.locator('select').filter(has=p.locator('option[value="false"]',has_text='单次')).select_option('false')
    p.click('#close')
    withheld=[]
    def stall_final(route):
        if route.request.headers.get('x-asr-pass')=='final':
            withheld.append(route)
        else:route.continue_()
    p.route('**/api/hear',stall_final)
    p.click('#mic')
    wait(p,"stage==='识别中' && !stream")
    p.click('#interrupt')
    wait(p,"stage==='在线' && !capture.pending && $('micFeedback').hidden")
    assert withheld
    withheld[0].fulfill(status=200,content_type='application/json',body='{"text":"带我去大学城校区"}')
    p.wait_for_timeout(300)
    assert p.locator('.mine').count()==0 and p.evaluate("!player && stage==='在线'")
    p.close()
    print('Canceling recognition never submits an unfinished question.',flush=True)

def check_permission(browser):
    p=page_for(browser)
    p.evaluate("""() => {
      const old=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices)
      navigator.mediaDevices.getUserMedia=async ()=>{
        navigator.mediaDevices.getUserMedia=old
        throw new DOMException('Denied','NotAllowedError')
      }
    }""")
    p.click('#mic')
    wait(p,"$('toast').textContent.includes('未获授权') && !stream && !$('mic').disabled")
    p.click('#mic')
    wait(p,"stage==='聆听中'")
    p.evaluate("stream.getAudioTracks()[0].dispatchEvent(new Event('ended'))")
    wait(p,"!stream && !micCtx && !micNode && stage==='在线' && $('micFeedback').hidden")
    p.close()
    print('Permission denial, retry and device disconnection recovered.',flush=True)

def check_echo(browser):
    # This path deliberately bypasses browser acoustic processing to exercise
    # our second line of defense. It never accesses a real microphone.
    p=page_for(browser)
    p.evaluate("""() => navigator.mediaDevices.getUserMedia=async ()=>{
       window.loopback=ac.createMediaStreamDestination()
       const gain=ac.createGain(),delay=ac.createDelay()
       delay.delayTime.value=.115;gain.gain.value=.45
       volume.connect(gain);gain.connect(delay);delay.connect(loopback)
       return loopback.stream
    }""")
    p.click('#mic')
    wait(p,"stage==='聆听中'")
    p.click('[data-scene=town]')
    wait(p,"stage==='讲解中'")
    p.wait_for_timeout(2800)
    assert p.evaluate("!!player && !capture.turn.active && document.querySelectorAll('.mine').length===1")
    inject_question(p,echo=True)
    wait(p,"document.querySelectorAll('.mine').length===2 && current.id==='town' && stage==='讲解中'")
    print('Rejected delayed loudspeaker signal, accepted a second voice over it.',flush=True)
    p.close()

def check_tour(browser):
    p=page_for(browser)
    p.evaluate("""()=>navigator.mediaDevices.getUserMedia=async()=>{
        window.loopback=ac.createMediaStreamDestination()
        return loopback.stream
    }""")
    p.click('#mic')
    wait(p,"stage==='聆听中'")
    p.click('#tour')
    wait(p,"auto && current.id==='intro' && !!player")
    p.wait_for_timeout(950)
    inject_question(p,echo=True)
    wait(p,"current.id==='town' && !!player && !auto")
    assert p.evaluate("walk.offset>.45 && walk.index===0 && measure.entries.at(-1).打断毫秒>0")
    print('Interrupted tour latency:',p.evaluate('measure.entries.at(-1)'),flush=True)
    p.click('#tour')
    wait(p,"auto && current.id==='intro' && !!player")
    assert p.evaluate("ac.currentTime-started>.35 && walk.ids[1]==='wushan'")
    p.close()
    print('Resumed the interrupted guide at its original audio position.',flush=True)

if __name__=='__main__':
    with sync_playwright() as w:
        browser=w.chromium.launch(channel='chrome',headless=True,args=[
            '--mute-audio','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream',
            '--use-file-for-fake-audio-capture='+str(wav)+'%noloop'])
        for fn in [check_turns,check_echo,check_generated,check_tour,check_single,check_recovery,check_cancel,check_permission]:
            if not any(s.startswith('check_') for s in sys.argv[2:]) or fn.__name__ in sys.argv[2:]:
                if fn==check_recovery:
                    replay=w.chromium.launch(channel='chrome',headless=True,args=[
                        '--mute-audio','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream',
                        '--use-file-for-fake-audio-capture='+str(wav)])
                    fn(replay)
                    replay.close()
                else:
                    fn(browser)
        browser.close()
    assert not errors,errors
