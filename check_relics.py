from check_ui import LocalServer, sync_playwright, Thread, tempfile, speed_click
import incarnation as I
import wild

with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    srv=LocalServer(0,tmp)
    Thread(target=srv.serve_forever,daemon=True).start()
    try:
        browser=pw.chromium.launch(channel="msedge",headless=True)
        page=browser.new_page()
        page.set_default_timeout(5000)
        page.on("pageerror",lambda e: print(e))
        page.goto("http://"+srv.addr)
        page.locator(".mode-card").filter(has_text="入世").click()
        page.locator("[data-act=entryStart]").click()
        page.wait_for_selector("#game:not([hidden])")
        speed_click(page,0)
        with srv.game.lock:
            w=srv.game.world
            z=wild.init(w)
            k=next(iter(z["spirits"]))
            a=next(a for a in z["animals"] if a["id"]==k)
            z["animals"].remove(a)
            I.death(w,a)
            I.seal(w,k)
            srv.game.rev+=1
        page.locator("[data-act=moreWorld]").click()
        page.locator("[data-act=relics]").click()
        page.locator("[data-act=relicPolicy]").click()
        page.get_by_text("一律封存",exact=False).wait_for()
        page.locator("[data-act=relicOpen]").click()
        page.get_by_text("尚无遗匣",exact=False).wait_for()
        assert z["spirits"][k] in [p["id"] for p in w["people"]]
        print("PASS")
        browser.close()
    finally:
        srv.shutdown()
        srv.server_close()
