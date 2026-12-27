"""Offline 3D integration in Chrome. Only tests/ask.wav enters the virtual mic."""
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

url=sys.argv[1]
assert url.startswith('http://127.0.0.1:')
wav=Path(__file__).with_name('ask.wav').resolve()
errors=[]

def wait(js,timeout=18):
    start=time.monotonic()
    while time.monotonic()-start<timeout:
        if p.evaluate(js):return
        p.wait_for_timeout(90)
    raise AssertionError((js,errors,p.locator('body').inner_text()[-680:]))

def send(q):
    p.fill('#rQuestion',q)
    p.press('#rQuestion','Enter')

def phase(state):
    wait(f"document.getElementById('roaming')?.dataset.phase==='{state}'")

with sync_playwright() as w:
    browser=w.chromium.launch(channel='chrome',args=[
        '--mute-audio','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream',
        '--use-file-for-fake-audio-capture='+str(wav)+'%noloop'])
    p=browser.new_page(viewport=dict(width=1360,height=800))
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.on('response',lambda r:errors.append(r.url) if r.url.startswith(url) and r.status>=400 else None)
    p.on('console',lambda msg:errors.append(msg.text[:400]) if msg.type=='error' and 'shader' in msg.text.lower() else None)
    p.route('https://**/*',lambda r:r.abort())
    p.set_default_timeout(12000)
    p.goto(url+'?walk=wushan',wait_until='domcontentloaded')
    phase('ready')
    assert p.inner_text('#rGoal')=='中山像'
    assert p.inner_text('#rSpeed')=='1×'
    assert p.evaluate("!!$('world').getContext('webgl2')")
    p.click('#rGo')
    wait("!!player && stage==='讲解中'")
    phase('walking')
    assert p.inner_text('#rGoal')=='一号楼'
    p.click('#rGo')
    phase('paused')
    frozen=p.inner_text('#rProgress')
    p.wait_for_timeout(460)
    assert frozen==p.inner_text('#rProgress')
    send('带我去百步梯')
    phase('walking')
    assert p.inner_text('#rGoal')=='百步梯'
    send('百步梯是谁设计的？')
    wait("!!player && $('rText').textContent.includes('杨锡宗')")
    phase('paused')
    send('继续带路')
    phase('walking')
    p.click('#rSkip')
    phase('speaking')
    p.click('#rPhoto')
    assert p.locator('dialog img').count()
    p.click('#close')
    print('Narration, automatic departure, pause, question, resume and photo passed',flush=True)
    p.click('#rNext')
    p.click('#rSpeed')
    p.click('#rSpeed')
    p.click('#rSpeed')
    assert p.inner_text('#rSpeed')=='30×'
    phase('speaking')
    assert p.inner_text('#rGoal')=='十二号楼'
    p.click('#interrupt')
    p.keyboard.down('w')
    phase('manual')
    p.keyboard.up('w')
    p.mouse.move(740,420);p.mouse.down();p.mouse.move(900,450,steps=6);p.mouse.up()
    p.mouse.wheel(0,160)
    for mode in ['sky','overview','follow']:
        p.click('[data-view='+mode+']')
        assert p.locator('[data-view='+mode+']').evaluate("e=>e.classList.contains('chosen')")
    p.click('#rMap')
    p.fill('#rSearch','博学楼')
    p.locator('#rList button').first.click()
    phase('walking')
    assert p.inner_text('#rGoal')=='博学楼'
    print('Stair route, free movement, camera modes, speed and search passed',flush=True)
    p.click('#mic')
    wait("!!stream && !!micNode")
    wait("location.search==='?walk=town' && $('rGoal').textContent==='大学城图书馆' && !!player",28)
    assert p.evaluate("history.some(t=>t.role==='user'&&t.content.includes('大学城'))")
    if p.evaluate("!!stream"):p.click('#mic')
    print('Local speech recognition redirected a walk to University Town',flush=True)
    send('带我去广州国际校区图书馆')
    wait("location.search==='?walk=international' && $('rGoal').textContent==='国际校区图书馆' && !!player")
    p.set_viewport_size(dict(width=390,height=844))
    p.wait_for_timeout(250)
    assert p.evaluate("""Array.from(document.querySelectorAll('#rBottom button:not([hidden]),.rtop button')).every(el=>{
     const r=el.getBoundingClientRect();return r.left>=0 && r.right<=innerWidth+1 && r.top>=0 && r.bottom<=innerHeight
    })""")
    p.click('#rMini')
    p.locator('#rList button').nth(1).click()
    assert p.inner_text('#rGoal')=='中央水系'
    p.click('#rExit')
    wait("!roam.active && !player && !stream && !document.body.classList.contains('inCampus')")
    assert p.locator('.controls #mic').count()==1
    p.click('#roam')
    phase('ready')
    p.click('#rHighlights')
    wait("location.search==='?walk=highlights' && $('rTag').textContent.includes('三校 1 / 10') && !!player")
    assert p.inner_text('#rSpeed')=='12×'
    for index in range(2,11):
        p.click('#rNext')
        wait(f"$('rTag').textContent.includes('三校 {index} / 10')")
        if index in (5,8):
            assert p.locator('#rSites .chosen').inner_text()==('大学城' if index==5 else '广州国际')
    assert p.inner_text('#rGoal')=='E5 双创中心'
    p.click('#rSkip')
    phase('finished')
    print('All ten highlights, two campus transitions and the final narration passed',flush=True)
    p.click('#rExit')
    p.fill('#question','百步梯是谁设计的？')
    p.press('#question','Enter')
    wait("!!player && current.text.includes('杨锡宗')")
    print('Mobile layout, three sites, teardown, re-entry and the original call passed',flush=True)
    browser.close()
assert not errors,errors
