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
        page.select_option('#region',label='东海')
        click('entryStart')
        page.wait_for_selector('[data-act=skip]')
        page.locator('[data-act=speed][data-v="0"]').click()
        page.wait_for_function('S.speed===0')
        assert page.evaluate('S.map.origin')=='东海'
        point=page.evaluate('''()=>{
          const a=S.wild.animals.find(b=>b.species&&!personAt(b.x*T+16,b.y*T+16));
          cam.x=a.x*T-CW/2;cam.y=a.y*T-CH/2;follow();
          const rect=cv.getBoundingClientRect();
          return [rect.left+(a.x*T+16-cam.x)*rect.width/CW,rect.top+(a.y*T+(a.flying?2:16)-cam.y)*rect.height/CH]
        }''')
        page.mouse.click(*point)
        page.wait_for_selector('#card img')
        assert '偏好栖息地' in page.locator('#card').inner_text()
        print(page.locator('#card').inner_text()[:120])
        click('closeCard')
        page.evaluate('zoom(.1)')
        page.wait_for_timeout(400)
        assert not errors,errors
        print('PASS regions')
    finally:
        print(errors,page.locator('body').inner_text()[-180:])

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
