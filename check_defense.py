"""验证右键、缩放亮度、对白与村庄防守。"""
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
    page.wait_for_function("S.started")
    click('speed')
    page.wait_for_function('S.speed===0')
    assert page.locator('#divine button').count()==1
    assert page.locator('#divine button').inner_text()=='降临'
    page.locator('#map').click(button='right',position={'x':50,'y':260})
    page.wait_for_selector('#ctxmenu [data-act=letters]')
    assert page.locator('#ctxmenu [data-act=land]').is_visible()
    shot(page,'45-right')
    click('closeCtx')
    assert page.evaluate("""()=>{
      const p={id:'qa'},s={kind:'伐木',text:'退后',until:4};
      return [4,4,5,6].map(n=>speechLevel(p,{...s,until:n})).join(',')==='0,0,1,2'
    }""")
    for season in ['春','秋','冬']:
        levels=page.evaluate("""season=>{
          S.legacy.season=season;
          S.map.tiles=S.map.tiles.map(row=>row.map(()=>0));
          return [.295,.305].map(z=>{
            cam={x:0,y:0,z};drawWorld(1000);
            const d=ctx.getImageData(650,200,420,380).data;
            let n=0;
            for(let i=0;i<d.length;i+=4)n+=d[i]*.21+d[i+1]*.72+d[i+2]*.07;
            return n*4/d.length
          })
        }""",season)
        print(season,levels)
        assert abs(levels[0]-levels[1])<6
    import defense
    with srv.game.lock:
        w=srv.game.world
        w.update(stockpile=100,wood=6)
        z=w['wild']
        a=next(b for b in z['animals'] if b.get('species') and not b['flying'])
        a.update(x=23,y=12)
        z.update(raiders=[a['id']],bows=True)
        w['people'][-1].update(born_day=-120,parents=[w['people'][0]['id']])
        defense.mobilize(w,w['day'])
        srv.game.rev+=1
    page.wait_for_function("S.wild.defending")
    click('home')
    page.wait_for_timeout(120)
    shot(page,'46-defense')
    assert not errors,errors
    print('PASS defense UI')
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
