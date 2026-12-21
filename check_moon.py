from check_ui import LocalServer, Thread, tempfile, sync_playwright, state_of, shot
from http.server import BaseHTTPRequestHandler,HTTPServer
import json,ai
class Mock(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def do_POST(self):
        obj=json.loads(self.rfile.read(int(self.headers['content-length'])))
        assert self.path=='/v1/chat/completions'
        if self.headers.get('Authorization')!='Bearer sk-local-test':
            self.send_error(401)
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({'choices':[{'message':{'content':'{"ok":true}'}}]}).encode())

with sync_playwright() as pw,tempfile.TemporaryDirectory() as tmp:
    browser=pw.chromium.launch(channel='msedge',headless=True)
    srv=LocalServer(0,tmp)
    srv.game.ai.key=''
    mock=HTTPServer(('127.0.0.1',0),Mock)
    for s in (srv,mock):Thread(target=s.serve_forever,daemon=True).start()
    page=browser.new_page(viewport={'width':1366,'height':768})
    page.set_default_timeout(5500)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    def click(act):page.locator('[data-act="'+act+'"]:visible').first.click()
    try:
        page.goto('http://'+srv.addr)
        page.wait_for_selector('#orb')
        page.wait_for_timeout(750)
        shot(page,'30-orb')
        click('moreWorld')
        click('settings')
        page.fill('#aiBase','http://127.0.0.1:'+str(mock.server_port)+'/v1')
        page.fill('#aiKey','wrong')
        click('probe')
        page.wait_for_selector('.set-status:has-text("401")')
        page.fill('#aiKey','sk-local-test')
        click('probe')
        page.wait_for_selector('.set-status:has-text("连接成功")')
        assert ai.AI(srv.game.ai.path).key=='sk-local-test'
        assert 'sk-local-test' not in str(state_of(page))
        page.uncheck('#aiEnabled')
        click('saveConfig')
        click('chooseMode')
        click('entryStart')
        page.locator('[data-act=speed][data-v="10"]').click()
        page.wait_for_selector('[data-act=dismiss]')
        page.wait_for_function('S.speed===0')
        assert '（c祈祷让b爱上c）' in page.inner_text('#noticeStack')
        click('prayers')
        assert '（c祈祷让b爱上c）' in page.inner_text('.modal')
        page.wait_for_timeout(450)
        shot(page,'33-prayer-summary')
        click('closeModal')
        click('dismiss')
        page.wait_for_function('S.speed===10')
        click('prayers')
        click('silent')
        page.wait_for_function('S.silent===true')
        page.locator('[data-act=speed][data-v="10"]').click()
        page.wait_for_function('S.day>65')
        assert state_of(page)['speed']==10
        click('prayers')
        shot(page,'31-silence')
        click('silent')
        page.wait_for_function('S.silent===false')
        assert not errors,errors
        print('PASS moon')
    finally:
        print(errors)
        browser.close()
        srv.shutdown()
        mock.shutdown()
        srv.game.close()
