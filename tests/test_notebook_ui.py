"""Offline WebKit check of the Colab controls with a simulated kernel bridge."""

from pathlib import Path

import pytest


def test_disconnect_static_retry_and_clear():
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as driver:
        if not Path(driver.webkit.executable_path).exists():
            pytest.skip("Install Playwright WebKit for notebook UI checks")
        browser = driver.webkit.launch()
        page = browser.new_page(viewport={"width": 1024, "height": 768}, offline=True)
        page.set_default_timeout(12000)
        page.on("dialog", lambda dialog: dialog.accept())
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        template = Path(__file__).parents[1] / "whatsapp_wrapped/templates/notebook.html"
        page.set_content(
            """<script>
        let attempt=0, checks=0, jobs=0, setup=0;
        const ready={status:"ready",stages:[]};
        window.google={colab:{kernel:{async invokeFunction(_, [action]){
          let value=null;
          if(action==='options')value={existing:[],revision:'test',browser:ready};
          if(action==='load')value={filename:'Alex.txt',times:{},years:[
            {year:2026,title:'Alex 2026',members:[['Alex',2]],records:2,
             empty:0,start:'2026-01-01',end:'2026-02-02'}]};
          if(action==='analyze'){
            if(!attempt++)return undefined;
            value={cached:false}
          }
          if(action==='browser')value=setup++?ready:{status:'running',stages:[],elapsed:1,detail:'Installing'};
          if(action==='static'){jobs++;value='running'}
          if(action==='static_status'){
            if(!checks++)return undefined;
            value=jobs===1?'failed':'ready'
          }
          if(action==='result'){
            const files={desktop:{size:123}};
            if(jobs===2)Object.assign(files,{static:{size:456},zip:{size:300}});
            value={title:'Chat 2026',times:{},files,messages:2,people:1,words:5,daily:2}
          }
          if(action==='clear')value={existing:[],revision:'test',browser:ready};
          return {data:{'application/json':{value}}}
        }}}};
        </script>"""
            + template.read_text(encoding="utf8")
        )
        page.locator("#file").set_input_files(
            {"name": "Alex.txt", "mimeType": "text/plain", "buffer": b"test"}
        )
        page.locator("#configure").wait_for()
        assert page.locator("#file").evaluate("el=>el.files.length") == 0
        page.get_by_text("Names, merging and minimum activity").click()
        page.locator("#anon").check()
        assert page.locator("#title").input_value() == "Chat 2026"
        page.locator("#generate").click()
        page.locator("#problem").wait_for()
        assert "Reconnect" in page.locator("#problem").inner_text()
        page.locator("#generate").click()
        page.get_by_text("Waiting for static browser setup…", exact=True).wait_for()
        assert not page.locator("#done").is_visible()
        page.get_by_text("Generating static report…", exact=True).wait_for()
        assert not page.locator("#done").is_visible()
        page.locator("#retryStatic").wait_for()
        assert page.locator("#files button").count() == 1
        page.locator("#retryStatic").click()
        page.get_by_text("Generating static report…", exact=True).wait_for()
        assert not page.locator("#done").is_visible()
        page.locator("#done").wait_for()
        assert page.locator("#files button").count() == 3
        assert page.evaluate("jobs") == 2
        page.locator("#clean").click()
        page.locator("#import").wait_for()
        assert page.locator("#title").input_value() == ""
        assert not errors
        browser.close()
