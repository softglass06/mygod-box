"""《神说》像素沙盒 · 浏览器验收（Playwright + Edge，离线、不调用模型）。"""
import sys
import tempfile
from unittest.mock import patch
import time
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

from server import LocalServer

OUT = Path(__file__).resolve().parent / '.qa'
OUT.mkdir(exist_ok=True)
ERR = []


def shot(page, name):
    page.screenshot(path=str(OUT / (name + '.png')))
    print('shot', name, flush=True)


def click_map(page, tx, ty, button='left'):
    box = page.locator('#map').bounding_box()
    x = box['x'] + box['width'] * (tx / 40)
    y = box['y'] + box['height'] * (ty / 24)
    page.mouse.click(x, y,button=button)


def state_of(page):
    return page.evaluate("fetch('/api/state').then(r=>r.json())")


def click_person(page, name):
    st = state_of(page)
    p = next(x for x in st['people'] if x['name'] == name and x['alive'])
    click_map(page, p['x'] + 0.5, p['y'] + 0.55)


def speed_click(page, v):
    page.locator(f'[data-act="speed"][data-v="{v}"]').click()


def advance_until(page, cond, max_iter=400, speed=10):
    """加速时间直到 cond(state) 成立；途中略过大事并恢复加速。"""
    last = None
    for _ in range(max_iter):
        st = state_of(page)
        last = st
        if st.get('danger'):
            page.locator('[data-act=rescue]').first.click()
            continue
        event = page.locator('[data-act=dismissEvent]')
        if event.count():
            event.click()
            page.wait_for_timeout(150)
            continue
        if cond(st):
            return st
        if st['speed'] == 0 and not page.locator('#modalRoot .overlay').count():
            try:
                speed_click(page, speed)
            except Exception:
                pass
        time.sleep(0.12)
    return last


def run(browser, url):
    page = browser.new_page(viewport={'width': 1440, 'height': 900}, reduced_motion='reduce')
    page.set_default_timeout(8000)
    page.on('pageerror', lambda e: ERR.append('pageerror: ' + str(e)))
    page.on('console', lambda m: ERR.append('console: ' + m.text) if m.type == 'error' else None)

    page.goto(url)
    page.wait_for_selector('.mode-card')
    shot(page, '01-entry')
    page.locator('.mode-card').filter(has_text='入世').click()
    page.wait_for_selector('.name-input')
    shot(page, '02-naming')
    page.locator('[data-act="entryStart"]').click()
    page.wait_for_selector('#game:not([hidden])')
    page.wait_for_timeout(400)
    speed_click(page, 0)
    page.wait_for_timeout(250)
    shot(page, '03-world')

    # 点击b（先暂停，按当前坐标点）
    click_person(page, 'b')
    page.wait_for_selector('#card:not([hidden])')
    assert 'b' in page.locator('#card h2').inner_text()
    shot(page, '04-card')

    # 关注 → 听心声（离线走本地独白）
    page.locator('#card [data-act="watch"]').first.click()
    page.locator('[data-act="observe"]').first.click()
    page.wait_for_selector('#card .thought-box')
    page.locator('#card [data-act="monologue"]').click()
    page.wait_for_function("document.querySelector('#card .thought-box p').innerText.length > 3")
    shot(page, '05-watched')

    # 卡片按钮：扭曲情感 → 选c → 情感层 → 预览 → 落言
    page.locator('#card [data-act="actTwist"]').click()
    page.wait_for_selector('.pick-banner')
    page.locator('#card .rel-row').filter(has_text='c').click()
    page.wait_for_selector('.q-opt')
    shot(page, '06-layer')
    page.locator('.q-opt').filter(has_text='扭曲情感').click()
    page.wait_for_selector('[data-act="confirmDecree"]')
    page.wait_for_timeout(200)
    shot(page, '07-preview')
    page.locator('[data-act="confirmDecree"]').click()
    page.wait_for_selector('#modalRoot .overlay', state='detached')
    page.wait_for_timeout(400)
    shot(page, '08-after-twist')
    assert '扭曲' in page.locator('#card').inner_text()

    # 神谕输入：让d爱上a → 追问层次 → 信仰不足被拦下
    page.locator('#map').click(button='right',position={'x':60,'y':240})
    page.locator('[data-act="letters"]').click()
    page.locator('#decreeInput').fill('让d爱上a')
    page.locator('#decreeInput').press('Enter')
    page.wait_for_selector('.q-opt')
    shot(page, '09-decree-question')
    page.locator('.q-opt').filter(has_text='扭曲认知').click()
    page.wait_for_selector('[data-act="confirmDecree"]')
    assert page.locator('[data-act="confirmDecree"]').is_disabled(), '信仰不足时确认按钮应禁用'
    assert '信仰值不足' in page.locator('.pv-cost').inner_text()
    page.locator('[data-act="flowCancel"]').last.click()
    page.wait_for_selector('#modalRoot .overlay', state='detached')

    speed_click(page, 1)
    page.wait_for_function("S.prayers.length > 0",timeout=30000)
    page.wait_for_timeout(600)
    assert state_of(page)['speed']==1, '普通祈祷不应暂停'
    page.locator('[data-act="prayers"]').click()
    page.wait_for_selector('.prayer-list-item')
    shot(page, '11-prayers')
    prayer_text = page.locator('.modal').inner_text()
    assert '求缘' in prayer_text or '索还本心' in prayer_text or '求食' in prayer_text, prayer_text[:300]
    page.locator('.prayer-list-item').first.click()
    page.wait_for_selector('#card:not([hidden])')
    page.wait_for_timeout(300)
    card_text = page.locator('#card').inner_text()
    assert '正在祈祷' in card_text, card_text[:300]
    shot(page, '12-prayer-person')
    page.locator('#card [data-act="closeCard"]').click()

    # 点击空地点出地图菜单 → 建祭坛
    click_map(page, 18.5, 10.5,'right')
    page.wait_for_selector('#ctxmenu:not([hidden])')
    shot(page, '13-ctxmenu')
    page.locator('[data-act="ctxAltar"]').click()
    page.wait_for_selector('[data-act="confirmDecree"]')
    if page.locator('[data-act="confirmDecree"]').is_disabled():
        page.locator('[data-act="flowCancel"]').last.click()
        page.wait_for_selector('#modalRoot .overlay', state='detached')
        time.sleep(0.5)
        click_map(page, 18.5, 10.5,'right')
        page.wait_for_selector('#ctxmenu:not([hidden])')
        page.locator('[data-act="ctxAltar"]').click()
        page.wait_for_selector('[data-act="confirmDecree"]')
    page.locator('[data-act="confirmDecree"]').click()
    page.wait_for_selector('#modalRoot .overlay', state='detached')
    page.wait_for_timeout(250)

    # 继续攒信仰（中途处理事件）
    st = advance_until(page, lambda s: s['faith'] >= 72 and s['day'] >= 30, max_iter=600)
    speed_click(page, 0)
    time.sleep(0.25)
    st = state_of(page)
    print('progress: day', st['day'], 'faith', st['faith'], 'inventions', [x['name'] for x in st['steam']['inventions']], flush=True)
    assert st['faith'] >= 60, st['faith']

    # 天灾：降下天灾 → 追问哪一种 → 瘟疫 → 落言
    page.locator('#map').click(button='right',position={'x':60,'y':240})
    page.locator('[data-act="letters"]').click()
    page.locator('#decreeInput').fill('降下天灾')
    page.locator('#decreeInput').press('Enter')
    page.wait_for_selector('.q-opt')
    shot(page, '14-disaster-question')
    page.locator('.q-opt').filter(has_text='瘟疫').click()
    page.wait_for_selector('[data-act="confirmDecree"]')
    assert not page.locator('[data-act="confirmDecree"]').is_disabled()
    shot(page, '15-plague-preview')
    page.locator('[data-act="confirmDecree"]').click()
    page.wait_for_selector('#modalRoot .overlay', state='detached')
    page.wait_for_timeout(500)
    st = state_of(page)
    sick = [p['name'] for p in st['people'] if p['sick']]
    print('sick after plague:', sick, flush=True)
    assert len(sick) >= 1
    shot(page, '16-plague')

    # 赐医术给一位染病者：治愈所有染病者
    healer = sick[0]
    page.locator('#map').click(button='right',position={'x':60,'y':240})
    page.locator('[data-act="letters"]').click()
    page.locator('#decreeInput').fill('赐' + healer + '医术')
    page.locator('#decreeInput').press('Enter')
    page.wait_for_selector('[data-act="confirmDecree"]')
    page.locator('[data-act="confirmDecree"]').click()
    page.wait_for_selector('#modalRoot .overlay', state='detached')
    page.wait_for_timeout(400)
    st = state_of(page)
    assert not any(p['sick'] for p in st['people']), '医术应治愈所有染病者'
    assert any(p['name'] == healer and '医术' in p['abilities'] for p in st['people'])

    # 地图菜单 → 改天换地 → 拔山 → 预览（3×3 高亮）→ 落言
    click_map(page, 17.5, 9.5,'right')
    page.wait_for_selector('#ctxmenu:not([hidden])')
    shot(page, '17-ctxmenu-full')
    page.locator('[data-act="ctxTerraform"]').click()
    page.wait_for_selector('.q-opt')
    shot(page, '18-shape')
    page.locator('.q-opt').filter(has_text='拔山').click()
    page.wait_for_selector('[data-act="confirmDecree"]')
    page.wait_for_timeout(250)
    shot(page, '19-terraform-preview')
    page.locator('[data-act="confirmDecree"]').click()
    page.wait_for_selector('#modalRoot .overlay', state='detached')
    page.wait_for_timeout(500)
    st = state_of(page)
    mountains = sum(row.count(9) for row in st['map']['tiles'])
    print('mountains:', mountains, 'inventions:', [x['name'] for x in st['steam']['inventions']], flush=True)
    assert mountains >= 5
    shot(page, '20-terraform')

    # 文明面板可在发明前后打开。随机世界可能一直没有发明。
    if not st['steam']['inventions']:
        st = advance_until(page, lambda s: len(s['steam']['inventions']) > 0, max_iter=30)
        page.evaluate("post('speed',{value:0}).then(applyState)")
        page.wait_for_timeout(300)
        for _ in range(10):
            if page.locator('[data-act=dismissEvent]').count():
                page.locator('[data-act=dismissEvent]').click()
            elif page.locator('[data-act=rescue]').count():
                page.locator('[data-act=rescue]').first.click()
            else:break
            page.wait_for_timeout(200)
        shot(page, '21-steam-world')
    page.locator('[data-act=moreWorld]').click()
    page.locator('[data-act="civ"]').click()
    page.wait_for_selector('.civ-row')
    shot(page, '22-civ')
    civ_text = page.locator('.modal').inner_text()
    assert '蒸汽' in civ_text and '职业' in civ_text
    page.locator('[data-act="closeModal"]').first.click()

    # 众生列表
    page.locator('[data-act=moreWorld]').click()
    page.locator('[data-act="roster"]').click()
    page.wait_for_selector('.list-row')
    shot(page, '23-roster')
    page.locator('[data-act="closeModal"]').first.click()

    # 设置面板
    page.locator('[data-act=moreWorld]').click()
    page.locator('[data-act="settings"]').click()
    page.wait_for_selector('#aiBase')
    shot(page, '24-settings')
    page.locator('[data-act="closeModal"]').first.click()

    # 未识别神谕
    page.locator('#map').click(button='right',position={'x':60,'y':240})
    page.locator('[data-act="letters"]').click()
    page.locator('#decreeInput').fill('让河水倒流')
    page.locator('#decreeInput').press('Enter')
    page.wait_for_selector('.reply-text')
    shot(page, '25-unknown')
    page.locator('[data-act="closeModal"]').last.click()

    assert not ERR, ERR
    page.close()
    print('PASS desktop', flush=True)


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
                with patch('game.secrets.randbits',return_value=31):
                    run(browser, 'http://' + srv.addr)
            except Exception:
                print('FAILED; errors:', ERR[-10:], flush=True)
                raise
            finally:
                srv.shutdown()
                worker.join(2)
                srv.server_close()
        browser.close()
