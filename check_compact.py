from check_ui import LocalServer, Thread, sync_playwright, tempfile

def run(page,url):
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
        page.evaluate("pauseWorld()")
        page.wait_for_timeout(350)
        def right_click(target):
            point=page.evaluate('''id=>{
                const p=id?(pos[id]||citizen(id)):{x:CAMP[0]-7,y:CAMP[1]-4};
                const b=cv.getBoundingClientRect();
                return [b.left+((p.x+.5)*T-cam.x)*cam.z*b.width/CW,
                        b.top+((p.y+.5)*T-cam.y)*cam.z*b.height/CH]
            }''',target)
            page.mouse.click(*point,button='right')
        right_click(None)
        assert page.locator('#ctxmenu details').count()==4
        page.locator('#ctxmenu summary').first.hover()
        assert page.locator('[data-act=shapeHere]').first.is_visible()
        page.keyboard.press('Escape')
        for action in ['relics','ledger','settings','packs','civ','roster']:
            click('moreWorld')
            page.locator('#modalRoot [data-act='+action+']').click()
            page.evaluate('closeModal()')
        right_click('p1')
        click('actTwist')
        page.locator('[data-act=pickTarget][data-id=p2]').click()
        page.locator('[data-v=恐惧]').click()
        page.wait_for_function("S.people[0].twists.length>0")
        for tab in ['能力','家族','生平','关系']:
            page.locator('[data-act=bioTab][data-v='+tab+']').click()
        page.evaluate("ACTIONS.actBless({dataset:{id:'p1'}})")
        page.locator('[data-v=神使]').click()
        page.wait_for_function("S.people[0].mandate==='神使'")
        click('skip')
        assert '100' in page.locator('#modalRoot').inner_text()
        assert not errors,errors
        print('PASS')
    finally:
        print(errors,page.locator('body').inner_text()[:280])

if __name__=='__main__':
    with sync_playwright() as pw,tempfile.TemporaryDirectory() as tmp:
        browser=pw.chromium.launch(channel='msedge',headless=True)
        srv=LocalServer(0,tmp)
        Thread(target=srv.serve_forever,daemon=True).start()
        try:run(browser.new_page(),'http://'+srv.addr)
        finally:
            srv.shutdown()
            srv.server_close()
            browser.close()
