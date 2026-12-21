"""临时世界，离线验证 0.6。"""
from check_ui import LocalServer, Thread, tempfile, sync_playwright, shot
import world as W

def run(browser,srv):
    page=browser.new_page(viewport={'width':1366,'height':768})
    page.set_default_timeout(5000)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto('http://'+srv.addr)
    def click(act,index=0):
        page.locator('[data-act="'+act+'"]').nth(index).click()
    click('chooseMode')
    page.select_option('#destiny','custom')
    page.select_option('#worldSize','160')
    page.locator('.profile input[placeholder="职业"]').first.fill('矿工')
    click('entryStart')
    click('speed')
    page.evaluate("selectPerson('p1')")
    page.locator('.ancestry summary').click()
    assert '家产' in page.locator('.ancestry').inner_text()
    page.locator('.ancestry summary').click()
    click('watch')
    click('observe',1)
    page.wait_for_selector('.bust')
    click('focusList')
    click('mandate')
    click('grantRight')
    page.wait_for_function("S.people[0].mandate==='赈粮'")
    click('closeModal')
    import souls
    with srv.game.lock:
        w=srv.game.world
        souls.event(w,w['people'][0],'问','我该继续探矿，还是留下照顾家人？')
        souls.spotlight(w,w['people'][1],'首创','发现了一种新作物。')
        srv.game.rev+=1
    page.wait_for_selector('[data-act=readHighlight]')
    click('readHighlight')
    page.wait_for_selector('[data-act=dismissEvent]')
    click('dismissEvent')
    page.wait_for_selector('.overlay',state='hidden')
    click('prayers')
    page.wait_for_selector('.missive')
    page.wait_for_timeout(350)
    shot(page,'38-letters')
    page.locator('[data-pick=B]').click()
    page.wait_for_function("!S.letters.some(e=>e.kind==='问')")
    click('closeModal')
    click('idea')
    page.select_option('#trigger','记忆')
    page.fill('#words','他在雨里等过我。')
    click('plant')
    page.wait_for_selector('[data-act=forget]')
    shot(page,'34-soul')
    with srv.game.lock:
        w=srv.game.world
        assert w['people'][0]['awareWatch']
        W.kill(w,w['people'][0],w['day'],'意外离世')
        srv.game.rev+=1
    page.wait_for_selector('#crisis')
    page.keyboard.press('Escape')
    click('rescue')
    page.wait_for_selector('#crisis',state='hidden')
    assert not w['speed'] and w['people'][0]['shield']
    with srv.game.lock:
        for _ in range(6):W.advance_day(w)
        srv.game.rev+=1
    page.wait_for_function("S.letters.some(x=>x.kind==='谢')")
    click('closeCard')
    click('focusList')
    page.wait_for_selector('.earth .bust')
    click('closeModal')
    click('ledger')
    assert page.locator('.stockline').count()==6
    assert '余粮可食' in page.locator('.modal').inner_text()
    shot(page,'37-season')
    click('closeModal')
    click('moreWorld')
    click('town')
    click('wonder',2)
    page.wait_for_selector('#room')
    shot(page,'35-chapel')
    click('book')
    page.wait_for_selector('.page')
    click('closeModal')
    page.evaluate('zoom(0.01)')
    page.wait_for_function("document.querySelector('#scale').textContent==='25%'")
    shot(page,'36-atlas')
    assert not errors,errors
    click('moreWorld')
    click('away')
    page.wait_for_function("S.returnNews && S.returnNews.days>0",timeout=16000)
    assert not errors,errors
    print('PASS souls')
    page.close()

if __name__=='__main__':
    with sync_playwright() as pw,tempfile.TemporaryDirectory() as tmp:
        browser=pw.chromium.launch(channel='msedge',headless=True)
        srv=LocalServer(0,tmp)
        srv.game.ai.enabled=False
        srv.game.ai.key=''
        Thread(target=srv.serve_forever,daemon=True).start()
        try: run(browser,srv)
        finally:
            browser.close()
            srv.shutdown()
            srv.game.close()
