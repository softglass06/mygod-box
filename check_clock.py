from check_ui import LocalServer, Thread, sync_playwright, tempfile

def run(page,url,server=None):
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.set_default_timeout(3000)
    page.goto(url)
    def click(name):
        page.locator('[data-act='+name+']').first.click()
    try:
        click('chooseMode')
        click('entryStart')
        page.wait_for_selector('[data-act=skip]')
        click('descend')
        page.locator('[data-act=vessel][data-id=new]').click()
        click('incarnate')
        click('near')
        visit=page.request.get(url.rstrip('/')+'/api/state').json()
        assert -1 in visit['map']['tiles'][0]
        assert all('memory' not in p for p in visit['people'])
        click('meet')
        page.locator('[data-topic="0"]').click()
        page.locator('[data-choice=introduce]').click()
        page.wait_for_selector('#lines .them')
        for key in ['life','doubt','apology']:
            page.locator('[data-choice='+key+']').click()
        page.locator('[data-topic="1"]').click()
        for key in ['hint','detail']:
            page.locator('[data-choice='+key+']').click()
        page.wait_for_selector('[data-choice="0"]')
        for i in range(4):
            page.locator('[data-choice="'+str(i)+'"]').click()
            page.wait_for_selector('[data-choice="'+str(i)+'"]',state='detached')
            if page.locator('[data-choice=calm]').count():
                page.locator('[data-choice=calm]').click()
                page.locator('[data-topic="1"]').click()
            if page.locator('[data-choice=recall]').count():break
        page.wait_for_selector('[data-choice=recall]')
        page.keyboard.press('Escape')
        if server:
            with server.game.lock:
                w=server.game.world
                a=next(i for i in w['wild']['animals'] if i.get('species'))
                a['x'],a['y']=w['map']['camp']
                server.game.rev+=1
            page.evaluate('async()=>applyState(await (await fetch("/api/state")).json())')
            click('near')
            page.locator('[data-act=meet][data-id="'+a['id']+'"]').click()
            page.locator('[data-topic="1"]').click()
            for key in ['habitat','kin','respect','welcome']:
                page.locator('[data-choice='+key+']').click()
            page.wait_for_selector('[data-topic="0"]')
            page.keyboard.press('Escape')
        click('depart')
        page.locator('[data-act=fate][data-id=sleep]').click()
        page.wait_for_selector('[data-act=skip]')
        assert page.locator('[data-act=skip]').inner_text()=='跨年'
        page.locator('[data-act=speed][data-v="10"]').click()
        page.wait_for_function('S.day>110',timeout=18000)
        pause=page.locator('[data-act=speed][data-v="0"]')
        pause.hover()
        page.mouse.down()
        page.wait_for_timeout(500)
        page.mouse.up()
        page.wait_for_function('S.speed===0')
        day=page.evaluate('S.day')
        page.locator('[data-act=speed][data-v="3"]').click()
        page.wait_for_function('S.day>'+str(day+3))
        click('moreWorld')
        assert page.locator('#modalRoot .realm button').count()==6
        page.keyboard.press('Escape')
        click('skip')
        page.locator('[data-act=away][data-id="100"]').click()
        page.wait_for_function('S.journey && S.day>S.journey.begin')
        click('skip')
        page.wait_for_function('!S.journey && S.speed===0 && S.returnNews')
        assert page.evaluate('S.returnNews.days')<6000
        assert not errors,errors
        print('PASS clock and conversations',day)
    finally:
        print(errors,page.locator('body').inner_text()[-180:])

if __name__=='__main__':
    with sync_playwright() as pw,tempfile.TemporaryDirectory() as tmp:
        browser=pw.chromium.launch(channel='msedge',headless=True)
        srv=LocalServer(0,tmp)
        Thread(target=srv.serve_forever,daemon=True).start()
        try:run(browser.new_page(),'http://'+srv.addr,srv)
        finally:
            srv.shutdown()
            srv.server_close()
            browser.close()
