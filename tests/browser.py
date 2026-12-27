"""UI smoke test. Development only: pip install playwright, Chrome installed.
Usage: python tests/browser.py http://127.0.0.1:PORT/ input.wav
input.wav contains '带我去大学城校区' padded with 2 s silence before and 3 s after.
"""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright
url=sys.argv[1]
wav=str(Path(sys.argv[2]).resolve())
errors=[]
with sync_playwright() as w:
    browser=w.chromium.launch(channel="chrome",headless=True,args=['--mute-audio','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream','--use-file-for-fake-audio-capture='+wav])
    page=browser.new_page(viewport={'width':1280,'height':720})
    def wait(expr,timeout=10000):
        for _ in range(timeout//100):
            if page.evaluate(expr):return
            page.wait_for_timeout(100)
        raise AssertionError((expr,page.inner_text('body')[:400]))
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.on("response",lambda r:errors.append(r.url) if r.status>=400 and r.url.startswith(url) else None)
    page.goto(url,wait_until="domcontentloaded")
    page.wait_for_selector('.bubble')
    page.click('#settings')
    page.locator('select').nth(2).select_option('false')
    page.click('#close')
    page.click('#mic')
    page.wait_for_selector('.mine',timeout=18000)
    print("Mic:",page.locator('.mine').last.inner_text(),flush=True)
    page.wait_for_selector('[data-scene=town].active')
    wait("document.getElementById('status').textContent==='讲解中'")
    page.click('#scene')
    page.wait_for_selector('.show-scene')
    page.click('#scene')
    page.click('#interrupt')
    assert page.inner_text('#status')=='在线'
    page.fill('input','那边图书馆呢？')
    page.press('input','Enter')
    wait("current.id==='t_library'")
    page.click('#sound')
    page.click('#expand')
    page.keyboard.press('Escape')
    assert not page.locator('.large').count()
    page.click('#settings')
    page.locator('select').nth(0).select_option('1.3')
    page.click('#close')
    page.click('#catalog')
    page.get_by_text('华工校训是什么？',exact=True).first.click()
    wait("current.id==='motto'")
    page.click('#interrupt')
    with page.expect_download() as download:
        page.click('#export')
    assert '图书馆' in Path(download.value.path()).read_text(encoding='utf8')
    page.click('#clear')
    page.get_by_text('确认清空').click()
    assert page.locator('.bubble').count()==1
    page.click('#interrupt')
    page.wait_for_selector('#ended')
    page.click('#ended button')
    wait('player!==null')
    page.click('#tour')
    wait("current.id==='wushan'&&auto",timeout=20000)
    page.click('#tour')
    assert not page.evaluate('auto')
    print('Passed turn taking, stop, campus, follow-up, export, settings, guide, reconnect, automatic tour.',flush=True)
    page.route("https://**/*.jpg",lambda r:r.abort())
    page.reload(wait_until="domcontentloaded")
    page.click('[data-scene=international]')
    wait("current.id==='international' && player!==null")
    if page.evaluate("info.photos.includes('international')"):
        page.wait_for_selector('#scene')
        assert page.evaluate("$('campus').src.endsWith('/photos/international.jpg') && $('campus').naturalWidth>0")
    else:
        assert not page.is_visible('#scene')
    page.set_viewport_size({'width':375,'height':812})
    assert page.evaluate('document.documentElement.scrollWidth')<=375
    print("Passed offline campus fallback, mobile width.",flush=True)
    page.wait_for_timeout(2500)
    wait("actor.frames>30")
    print("Runtime",page.evaluate("[actor.mode,actor.fps,info.local]"))
    assert page.evaluate("actor.renderer!==null && info.local.semantic && !!info.local.model")
    assert page.evaluate("frames.every(a=>a.length===0)")
    assert not errors,(len(errors),errors[:4])
    page.click('#interrupt')
    page.click('#settings')
    page.locator('select').nth(2).select_option('true')
    page.click('#close')
    page.click('#mic')
    wait("stage==='讲解中' && current.id==='town'",timeout=18000)
    page.click('#interrupt')
    wait("stage==='聆听中'")
    page.click('#mic')
    wait("stream===null && stage==='在线'")
    print('Passed continuous capture, stop and mic release.',flush=True)
    page.evaluate("actor.fallback()")
    wait('frames.every((a,i)=>a.filter(Boolean).length===(i?48:144))',timeout=25000)
    print('Passed WebGL loss fallback')
    browser.close()




