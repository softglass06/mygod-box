"""验证兽族开智、议事和史书。"""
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
    import world
    page.wait_for_function('S.started')
    with srv.game.lock:
        w=srv.game.world
        w['speed']=0
        for i in range(135):world.advance_day(w)
        import chronicles
        z=w['wild']
        c=next(c for c in z['clans'].values() if c.get('name'))
        e=chronicles.remember(w,c,w['people'][0],'抢粮','村民取走四份肉。','为村人救荒。','来客强夺粮食。',-1,-2)
        for d in range(360,1801,60):chronicles.retell(w,c,d,w['people'][1:],z['animals'])
        srv.game.rev+=1
    page.wait_for_function("S.day>=135")
    while page.locator('[data-act=dismissEvent]').count():
        click('dismissEvent')
        page.wait_for_timeout(250)
    shot(page,'42-beastfolk')
    click('moreWorld')
    click('packs')
    page.locator('.council summary').first.click()
    assert '主持者' in page.locator('.council').first.inner_text()
    shot(page,'43-council')
    click('closeModal')
    click('archive')
    page.wait_for_selector('.them')
    assert '开智' in page.locator('.modal').inner_text()
    page.locator('.records>summary').click()
    page.locator('.parallel summary').first.click()
    assert '兽族传述' in page.locator('.parallel').first.inner_text()
    shot(page,'44-accounts')
    assert not errors,errors
    print('PASS beastfolk')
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
