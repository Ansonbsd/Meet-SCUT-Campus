"""Chrome integration tests for the local app; no microphone, no external requests."""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

URL = sys.argv[1]
assert URL.startswith('http://127.0.0.1:')
errors = []
with sync_playwright() as w:
    browser = w.chromium.launch(channel='chrome',args=['--mute-audio'])
    p=browser.new_page(viewport=dict(width=1280,height=720))
    p.set_default_timeout(18000)
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.on('response',lambda r:errors.append(r.url) if r.url.startswith(URL) and r.status>=400 else None)
    p.route('https://**/*',lambda r:r.abort())
    p.goto(URL,wait_until='domcontentloaded')
    p.wait_for_selector('.bubble')
    ev=p.evaluate
    def wait(expr):
        for _ in range(150):
            if ev(expr):return
            p.wait_for_timeout(85)
        raise AssertionError((expr,errors,p.inner_text('body')[-650:]))
    def send(text):
        p.fill('#question',text)
        p.press('#question','Enter')
    def click(text):
        p.get_by_text(text, exact=True).last.click()
    def control(key):
        p.click('#'+key)
    def expect(topic):
        wait("current.id==='"+topic+"' && !!player")
    for q,expected in [('我想学化工专业','chemical'),('我想去大学城图书馆，怎么坐地铁','t_metro'),
                       ('五山和大学城食堂有什么区别','w_food')]:
        send(q);expect(expected)
    assert ev("current.evidence.join(',')==='w_food,t_food'")
    print("Typed prompts, multiple sources and playback OK")
    for q,mood in [('我考上华工了','excited'),('我有点紧张','gentle'),('我迷路了','focus')]:
        send(q);wait(f"actor.mood==='{mood}' && !!player")
    control('interrupt')
    control('map')
    for i in range(3):
        p.locator('.tabs button').nth(i).click()
        assert p.locator('.pin').count() in (7,4)
        if ev('info.photos.length===15'):
            wait("Array.from(document.querySelectorAll('.thumb img')).every(img=>img.naturalWidth>0)")
            assert p.locator('.thumb img').count()==p.locator('.pin').count()
    p.locator('.tabs button').first.click()
    p.click('[data-id="stairs"]');expect('stairs')
    wait("!$('campus').hidden")
    assert ev("placeId==='stairs' && $('where').textContent.includes('百步梯')")
    send("我没听懂")
    wait("current.retrieval==='revisit' && actor.mood==='gentle' && !!player")
    control('vr')
    assert p.locator('.thumb').count()==6
    p.locator('.thumb').nth(1).click()
    wait("panorama.active && panorama.loaded==='stairs'")
    for i in range(6):
        old=ev("panorama.loaded")
        p.locator('#view').press('ArrowRight')
        assert ev('panorama.yaw>0')
        control('recenter')
        assert ev('panorama.yaw===0')
        control('nextView')
        wait("panorama.loaded!=='"+old+"'")
    wait("panorama.loaded==='stairs'")
    send("前面这是什么地方")
    expect('stairs')
    control('leaveView')
    control('vr')
    p.locator('.file').set_input_files(Path(__file__).resolve().parents[1]/'web/panos/lakes.jpg')
    wait("panorama.active && panorama.loaded==='custom'")
    control('leaveView')
    print("Emotion, map, all six panoramas and local 2:1 import OK")
    control('plan')
    p.locator('select').nth(0).select_option('考生')
    p.locator('select').nth(1).select_option('计算机')
    p.locator('select').nth(2).select_option('town')
    p.locator('select').nth(3).select_option('15')
    click('开始这条路线')
    wait('auto && !!player')
    assert ev("walk.used<=15 && walk.ids[0]==='t_subjects' && walk.ids.every(k=>['intro','town'].includes(stopName(k)))")
    p.wait_for_timeout(1150)
    send("五山图书馆和大学城图书馆怎么坐地铁去")
    expect('w_metro')
    assert ev("!auto && walk.offset>.45 && walk.index===0")
    send('继续')
    wait("auto && current.id==='t_subjects' && !!player")
    assert ev('ac.currentTime-started>.35')
    send('下一站')
    wait("walk.index===1 && !!player")
    send('上一站')
    wait("walk.index===0 && !!player")
    # A burst of 7x20ms followed by silence is insufficient for final ASR.
    ev("""()=>{window.savedStream=stream;stream={};capture.turn=newTurn();
        for(let i=0;i<32;i++)micFrame(Float32Array.from({length:320},(_,k)=>i<7?.06*Math.sin(k*.3):0))
        stream=savedStream}""")
    wait("auto && walk.index===0 && !!player && !capture.pending")
    send('结束导览')
    p.wait_for_selector('dialog[open]')
    control('close')
    send('我是对人工智能感兴趣的高中生，有半个小时，帮我规划路线')
    wait('auto && !!player')
    assert ev("walk.who==='考生' && walk.ids.includes('robot') && walk.minutes===30")
    send('结束导览');control('close')
    print("Planning, interruption, resume offset, skip and noise recovery OK")
    control('play');click('校园知识挑战')
    for i in range(3):
        wait("practice.mode==='quiz' && !practice.answered")
        send(ev("'ABC'[practice.options.indexOf(practice.correct)]"))
        wait("practice.answered")
        click('下一题' if i<2 else '查看成绩')
    assert ev("practice.finished && practice.answers.every(a=>a.ok)")
    with p.expect_download() as export:
        click('保存学习报告')
    assert '3 / 3' in Path(export.value.path()).read_text('utf8')
    click('退出挑战')
    send('开始寻宝')
    for i in range(3):
        wait("practice.mode==='find' && !practice.answered")
        click('打开地图找一找')
        p.locator('.tabs').get_by_text(ev("sceneNames[points[practice.id].campus]"),exact=True).click()
        p.click('[data-id="'+ev('practice.id')+'"]')
        wait("practice.answered")
        click('下一题' if i<2 else '查看成绩')
    assert ev("practice.finished && practice.answers.every(a=>a.ok)")
    click('退出挑战')
    for width in [360,390,800,1024]:
        p.set_viewport_size(dict(width=width,height=810))
        for key in ['map','plan','vr','play','lab']:
            control(key)
            assert ev("dialog.scrollWidth<=dialog.clientWidth+1 && document.documentElement.scrollWidth<=innerWidth"),(width,key)
            control('close')
    control('clear');click('确认清空')
    assert ev('!walk && !visited.size && !practice.mode && history.length===1 && !panorama.active')
    print("Knowledge quiz, treasure hunt, report, mobile layout and clear OK")
    assert not errors,errors
    browser.close()
