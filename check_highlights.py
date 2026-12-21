"""验证人物浮签、史书和兽群界面。"""
from check_ui import LocalServer, Thread, tempfile, sync_playwright, shot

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
    import souls
    with srv.game.lock:
        w=srv.game.world
        w['speed']=1
        souls.spotlight(w,w['people'][0],'首创','改进了播种法。')
        srv.game.rev+=1
    page.wait_for_selector('[data-act=readHighlight]')
    start=page.evaluate('S.day')
    page.wait_for_timeout(1400)
    assert page.evaluate('S.day')>start
    shot(page,'40-omens')
    page.wait_for_selector('[data-act=readHighlight]',state='detached',timeout=35000)
    click('archive')
    page.wait_for_selector('.missive')
    assert '改进了播种法' in page.locator('.modal').inner_text()
    assert page.evaluate('S.speed')==0
    click('observe')
    page.wait_for_function('S.people[0].watched')
    click('closeCard')
    click('moreWorld')
    click('packs')
    assert '共疗' in page.locator('.modal').inner_text()
    shot(page,'41-clans')
    click('closeModal')
    with srv.game.lock:
        w['speed']=3
        souls.spotlight(w,w['people'][1],'首创','试种成功')
        srv.game.rev+=1
    click('readHighlight')
    page.wait_for_function('S.speed===0')
    click('dismissEvent')
    assert not errors,errors
    print('PASS highlights, archive, clans')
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
