"""《神说》入世（era='oath'）阶段 1 浏览器验收：Playwright + Edge，临时存档、临时端口、不联网。"""
import tempfile
import time
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

from server import LocalServer

OUT = Path(__file__).resolve().parent / '.qa'
OUT.mkdir(exist_ok=True)
ERR = []
T, CW, CH = 32, 1280, 768


def shot(page, name):
    page.screenshot(path=str(OUT / (name + '.png')))
    print('shot', name, flush=True)


def state_of(page):
    return page.evaluate("fetch('/api/state').then(r=>r.json())")


def click_map(page, tx, ty, button='left'):
    box = page.locator('#map').bounding_box()
    cam = page.evaluate("({x:cam.x,y:cam.y,z:cam.z})")
    fx = (tx * T - cam['x']) * cam['z'] / CW
    fy = (ty * T - cam['y']) * cam['z'] / CH
    x = box['x'] + box['width'] * fx
    y = box['y'] + box['height'] * fy
    page.mouse.click(x, y, button=button)


def click_person(page, name):
    st = state_of(page)
    p = next(x for x in st['people'] if x['name'] == name and x['alive'])
    click_map(page, p['x'] + 0.5, p['y'] + 0.55)


def run(browser, url):
    page = browser.new_page(viewport={'width': 1366, 'height': 860}, reduced_motion='reduce')
    page.set_default_timeout(8000)
    page.on('pageerror', lambda e: ERR.append('pageerror: ' + str(e)))
    page.on('console', lambda m: ERR.append('console: ' + m.text) if m.type == 'error' else None)
    page.goto(url)
    page.wait_for_selector('.mode-card')
    shot(page, '40-oath-entry')
    page.locator('.mode-card[data-v="faith"]').click()
    page.wait_for_selector('.preset-card')
    shot(page, '41-oath-preset')
    page.locator('[data-act="quickStart"]').click()
    page.wait_for_selector('#game:not([hidden])')
    page.wait_for_timeout(500)
    page.locator('[data-act="speed"][data-v="0"]').click()
    page.wait_for_timeout(250)
    st = state_of(page)
    assert st['era'] == 'oath', st.get('era')
    assert 30.0 <= st['faith'] < 30.6, st['faith']
    assert [p['name'] for p in st['people']] == ['江照', '叶蘅', '闻舟', '苏砚']
    assert page.locator('.hud-btn[data-act="descend"]').is_visible(), '入世 HUD 应有下凡入口'
    hud = page.locator('#hud').inner_text()
    assert '祈愿' in hud and '神迹簿' in hud and '众生' in hud and '大事' in hud and '下凡' in hud, hud
    assert '关注' not in hud
    shot(page, '42-oath-world')
    # 右键空地：入世没有神力菜单
    click_map(page, 15.5, 18.5, 'right')
    page.wait_for_timeout(150)
    assert page.locator('#ctxmenu').is_hidden(), '入世右键空地不应弹出神力菜单'
    # 人物卡脱敏
    click_person(page, '闻舟')
    page.wait_for_selector('#card:not([hidden])')
    card = page.locator('#card').inner_text()
    assert '闻舟' in card
    assert '心语' not in card and '聆听心声' not in card and '信仰' not in card, card[:300]
    assert page.locator('#card [data-act="monologue"]').count() == 0
    shot(page, '43-oath-card')
    page.locator('#card [data-act="closeCard"]').click()
    # 右键人物：只有查看与眷顾
    click_map(page, *[next(p for p in st['people'] if p['name'] == '苏砚')['x'] + 0.5,
                      next(p for p in st['people'] if p['name'] == '苏砚')['y'] + 0.55], button='right')
    page.wait_for_selector('#ctxmenu:not([hidden])')
    menu = page.locator('#ctxmenu').inner_text()
    assert '查看' in menu and '眷顾' in menu and '扭曲' not in menu and '赐福' not in menu, menu
    shot(page, '44-oath-ctxmenu')
    page.keyboard.press('Escape')

    # 推进到第 9 日，闻舟求爱：新祈愿自动停顿并弹出祈愿卡
    page.locator('[data-act="speed"][data-v="3"]').click()
    page.wait_for_selector('.modal .oath-opt', timeout=30000)
    page.wait_for_timeout(250)
    st = state_of(page)
    pr = next(x for x in st['prayers'] if x['name'] == '闻舟')
    assert pr['kind'] == 'love' and '叶蘅' in pr['summary'], pr
    assert st['speed'] == 0
    text = page.locator('.modal').inner_text()
    for label in ('成全（动心）', '成全（夺走）', '扭曲（移情）', '扭曲（绝情）', '不回应'):
        assert label in text, label
    shot(page, '46-oath-prayer-card')
    # 关掉自动弹出的卡 → 祈愿列表仍能看到同一份祈愿
    page.locator('.modal [data-act="closeModal"]').first.click()
    page.wait_for_timeout(200)
    page.locator('[data-act="prayers"]').click()
    page.wait_for_selector('.prayer-list-item')
    shot(page, '45-oath-prayers')
    page.locator('.prayer-list-item').first.click()
    page.wait_for_selector('.modal .oath-opt')
    faith_before = st['faith']
    page.locator('.oath-opt').filter(has_text='成全（夺走）').click()
    page.wait_for_selector('[data-act="prayConfirm"]')
    confirm = page.locator('.modal').inner_text()
    assert '8' in confirm and '信仰' in confirm, confirm
    shot(page, '47-oath-confirm')
    page.locator('[data-act="prayConfirm"]').click()
    page.wait_for_selector('.receipt-lines')
    receipt = page.locator('.modal').inner_text()
    assert '叶蘅' in receipt and '闻舟' in receipt, receipt
    shot(page, '48-oath-receipt')
    st2 = state_of(page)
    assert abs((faith_before - st2['faith']) - 8) < 0.05, (faith_before, st2['faith'])
    ye = next(p for p in st2['people'] if p['name'] == '叶蘅')
    jiang = next(p for p in st2['people'] if p['name'] == '江照')
    assert ye['partner'] is None and jiang['partner'] is None
    assert any(e['kind'] == 'couple_split' for e in st2['oath']['worldEvents'])
    assert st2['oath']['ledger'] and st2['oath']['ledger'][-1]['authority'] == '牵缘'
    for p in st2['people']:
        for hidden in ('god', 'rel', 'thought', 'faith', 'divine_plot', 'ai_plan', 'avatar_branches'):
            assert hidden not in p, (p['name'], hidden)
    page.locator('[data-act="closeModal"]').last.click()
    # 神迹簿与大事
    page.wait_for_timeout(200)
    page.locator('[data-act="oathLedger"]').click()
    page.wait_for_selector('.auth-grid')
    ledger_text = page.locator('.modal').inner_text()
    assert '牵缘' in ledger_text and '灾劫' in ledger_text and '叶蘅' in ledger_text, ledger_text[:400]
    assert '二阶' in ledger_text or '一阶' in ledger_text
    assert '生死' not in ledger_text
    shot(page, '49-oath-ledger')
    page.locator('.modal [data-act="closeModal"]').first.click()
    # 人物卡：入世版显示观察
    click_person(page, '江照')
    page.wait_for_selector('#card:not([hidden])')
    card = page.locator('#card').inner_text()
    assert '近来可见' in card and '叶蘅' in card, card[:400]
    shot(page, '50-oath-person-after')
    page.locator('#card [data-act="closeCard"]').click()
    page.locator('[data-act="chronicle"]').click()
    page.wait_for_selector('.modal .missive')
    assert '江照与叶蘅分开了' in page.locator('.modal').inner_text()
    shot(page, '51-oath-chronicle')
    page.locator('.modal [data-act="closeModal"]').first.click()
    # 下凡：入口 → 化身 → 相遇卡（只有选项，无输入框）→ 交谈/表明身份 → 离开
    page.locator('.hud-btn[data-act="descend"]').click()
    page.wait_for_selector('[data-act="vessel"][data-id="new"]')
    page.locator('[data-act="vessel"][data-id="new"]').click()
    page.wait_for_selector('#vname')
    page.locator('[data-act="incarnate"]').click()
    page.wait_for_function("S && S.visit && S.people && S.people.some(p=>p.id===S.visit.id)", timeout=8000)
    page.wait_for_timeout(300)
    vh = page.locator('#hud').inner_text()
    assert '凡间' in vh and '信仰' in vh and '离开凡间' in vh, vh
    shot(page, '52-oath-visit')
    # 走到最近的凡人身边（服务端只能一格一格走）
    for _ in range(40):
        st = state_of(page)
        me = next((p for p in st['people'] if p['id'] == st['visit']['id']), None)
        others = [p for p in st['people'] if p['alive'] and p['id'] != st['visit']['id'] and p.get('known', True)]
        if not me or not others:
            break
        tgt = min(others, key=lambda p: max(abs(p['x'] - me['x']), abs(p['y'] - me['y'])))
        if max(abs(tgt['x'] - me['x']), abs(tgt['y'] - me['y'])) <= 2:
            break
        page.evaluate("(xy)=>post('walk',{x:xy[0],y:xy[1]}).then(applyState).catch(()=>{})", [int(round(tgt['x'])), int(round(tgt['y']))])
        page.wait_for_timeout(120)
    page.locator('[data-act="near"]').click()
    page.wait_for_selector('[data-act="meet"]')
    page.locator('[data-act="meet"]').first.click()
    page.wait_for_selector('.modal .oath-opt')
    assert page.locator('.modal input, .modal textarea, #chatForm').count() == 0, '相遇卡不应有输入框'
    shot(page, '53-oath-meet')
    page.locator('.oath-opt').filter(has_text='打个招呼').click()
    page.wait_for_function("document.querySelector('.modal') && document.querySelector('.modal').innerText.includes('表明身份')", timeout=8000)
    meet_text = page.locator('.modal').inner_text()
    assert '表明身份' in meet_text, meet_text[:300]
    # 分层菜单：点「表明身份」→ 子菜单 →「我就是神。」
    page.locator('.oath-opt').filter(has_text='表明身份').click()
    page.wait_for_function("document.querySelector('.modal') && document.querySelector('.modal').innerText.includes('我就是神')", timeout=8000)
    page.locator('.oath-opt').filter(has_text='我就是神').click()
    page.wait_for_timeout(600)
    after_reveal = page.locator('.modal').inner_text()
    assert '我就是神' in after_reveal, after_reveal[:300]
    shot(page, '54-oath-reveal')
    page.locator('[data-act="closeMeet"]').click()
    page.wait_for_timeout(200)
    page.locator('[data-act="depart"]').click()
    page.wait_for_selector('[data-act="fate"][data-id="independent"]')
    page.locator('[data-act="fate"][data-id="independent"]').click()
    page.wait_for_function("!S.visit", timeout=8000)
    page.wait_for_timeout(300)
    assert state_of(page)['era'] == 'oath'
    shot(page, '55-oath-back')
    # 刷新后保持
    page.reload()
    page.wait_for_selector('#game:not([hidden])')
    page.wait_for_timeout(400)
    st3 = state_of(page)
    assert st3['era'] == 'oath' and not st3['prayers']
    assert page.locator('[data-act="oathLedger"]').count() == 1
    assert not ERR, ERR
    page.close()
    print('PASS oath desktop', flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='msedge', headless=True)
        with tempfile.TemporaryDirectory() as tmp:
            srv = LocalServer(0, tmp)
            srv.game.ai.key = ''
            srv.game.ai.enabled = False
            worker = Thread(target=srv.serve_forever, daemon=True)
            worker.start()
            try:
                run(browser, 'http://' + srv.addr)
            except Exception:
                print('FAILED; errors:', ERR[-10:], flush=True)
                raise
            finally:
                srv.shutdown()
                worker.join(2)
                srv.server_close()
        browser.close()
