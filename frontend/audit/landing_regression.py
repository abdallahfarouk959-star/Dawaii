import argparse
import base64
import json
import os
import pathlib
import tempfile
import time

from browser_audit import chrome_driver


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:4173")
    parser.add_argument("--output", default="frontend/audit/landing-regression-results.json")
    args = parser.parse_args()
    for key in list(os.environ):
        if "proxy" in key.lower():
            os.environ.pop(key, None)
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.support.ui import WebDriverWait

    chrome = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    options = Options()
    options.binary_location = chrome
    for argument in ["--headless=new", "--no-proxy-server", "--no-sandbox", "--remote-debugging-pipe", "--disable-gpu", "--window-size=430,900"]:
        options.add_argument(argument)
    options.set_capability("goog:loggingPrefs", {"browser": "ALL"})
    browser = webdriver.Chrome(service=Service(str(chrome_driver(chrome))), options=options)
    browser.set_page_load_timeout(25)
    wait = WebDriverWait(browser, 12)
    report = {"base_url": args.base_url, "checked_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "checks": []}
    try:
        for width in [360, 390, 430]:
            browser.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {"width": width, "height": 844, "deviceScaleFactor": 1, "mobile": True})
            for motion in ["no-preference", "reduce"]:
                browser.execute_cdp_cmd("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": motion}]})
                browser.get(args.base_url.rstrip("/") + "/")
                wait.until(lambda driver: driver.find_elements(By.CSS_SELECTOR, "#how-it-works button"))
                time.sleep(0.8)
                row = {"width": width, "motion": motion, "status": "PASS"}
                try:
                    toggle = browser.find_element(By.CSS_SELECTOR, "button[aria-controls='mobile-navigation']")
                    toggle.click()
                    wait.until(lambda driver: driver.find_elements(By.ID, "mobile-navigation"))
                    row["menu"] = browser.execute_script("""
                        const menu=document.getElementById('mobile-navigation');const box=menu.getBoundingClientRect();
                        return {links:menu.querySelectorAll('a').length,height:box.height,bottom:box.bottom,viewport_height:innerHeight,min_link_height:Math.min(...[...menu.querySelectorAll('a')].map(link=>link.getBoundingClientRect().height)),document_width:document.documentElement.scrollWidth};
                    """)
                    assert row["menu"]["links"] == 7
                    assert row["menu"]["min_link_height"] >= 40
                    assert row["menu"]["bottom"] <= 845
                    assert row["menu"]["document_width"] <= width
                    browser.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
                    wait.until(lambda driver: not driver.find_elements(By.ID, "mobile-navigation"))
                    assert browser.execute_script("return document.activeElement.getAttribute('aria-controls') === 'mobile-navigation'")
                    row["menu"]["escape_closes_and_restores_focus"] = True
                    evidence = browser.execute_script("""
                        const section=document.getElementById('safety');
                        const articles=[...section.querySelectorAll('article')];
                        const tracks=[...new Set(articles.map(article=>article.parentElement))];
                        const cards=articles.map(article=>{
                            const box=article.getBoundingClientRect(),style=getComputedStyle(article);
                            return {
                                title:article.querySelector('h3').innerText,width:box.width,height:box.height,
                                direction:style.direction,flex_shrink:style.flexShrink,
                                selectable:article.matches('[aria-pressed],[aria-controls],[tabindex]') || !!article.querySelector('button'),
                                ltr_tokens:[...article.querySelectorAll('bdi')].map(token=>({text:token.innerText,direction:getComputedStyle(token).direction}))
                            };
                        });
                        const rows=tracks.map(track=>{
                            const viewport=track.parentElement,style=getComputedStyle(track),viewportStyle=getComputedStyle(viewport);
                            const box=track.getBoundingClientRect(),viewportBox=viewport.getBoundingClientRect();
                            const items=[...track.children],boxes=items.map(item=>item.getBoundingClientRect());
                            const offset=style.transform==='none'?0:new DOMMatrixReadOnly(style.transform).m41;
                            const canScroll=box.width>viewportBox.width;
                            const centeredOffset=Math.round((viewportBox.width-box.width)/2);
                            return {
                                cards:items.length,direct_articles:items.every(item=>item.tagName==='ARTICLE'),
                                horizontal:boxes.every(item=>Math.abs(item.top-boxes[0].top)<1),
                                rtl_order:boxes.every((item,index)=>index===0 || item.left<boxes[index-1].left),
                                display:style.display,flex_direction:style.flexDirection,gap:parseFloat(style.columnGap),
                                padding_left:parseFloat(style.paddingLeft),padding_right:parseFloat(style.paddingRight),
                                viewport_direction:viewportStyle.direction,overflow_x:viewportStyle.overflowX,
                                viewport_left:viewportBox.left,viewport_right:viewportBox.right,
                                track_width:box.width,viewport_width:viewportBox.width,offset,
                                can_scroll:canScroll,cursor:viewportStyle.cursor,
                                minimum:canScroll?viewportBox.width-box.width:centeredOffset,
                                maximum:canScroll?0:centeredOffset,
                                centering_error:Math.abs((box.left+box.right)-(viewportBox.left+viewportBox.right))/2,
                                transform:style.transform,scroll_width:viewport.scrollWidth,scroll_left:viewport.scrollLeft
                            };
                        });
                        return {
                            cards,rows,preview_present:!!document.getElementById('selected-safety-rule'),
                            controls:section.querySelectorAll('button').length,
                            document_width:document.documentElement.scrollWidth
                        };
                    """)
                    row["safety_rules"] = evidence["cards"]
                    row["safety_rows"] = evidence["rows"]
                    assert len(evidence["cards"]) == 7
                    assert [track["cards"] for track in evidence["rows"]] == [4, 3]
                    assert not evidence["preview_present"] and evidence["controls"] == 1
                    assert evidence["document_width"] <= width
                    expected_width = 250 if width < 640 else 290 if width < 768 else 330
                    for card in evidence["cards"]:
                        assert abs(card["width"] - expected_width) < 1 and card["height"] >= 40
                        assert card["direction"] == "rtl" and card["flex_shrink"] == "0"
                        assert not card["selectable"]
                        assert all(token["direction"] == "ltr" for token in card["ltr_tokens"])
                    for track in evidence["rows"]:
                        assert track["direct_articles"] and track["horizontal"] and track["rtl_order"]
                        assert track["display"] == "flex" and track["flex_direction"] == "row-reverse"
                        assert track["gap"] == 16 and track["padding_left"] == track["padding_right"] == 4
                        assert track["viewport_direction"] == "ltr"
                        assert track["viewport_left"] >= -1 and track["viewport_right"] <= width + 1
                        if not track["can_scroll"]:
                            assert track["centering_error"] <= 0.6
                            assert track["cursor"] == "default"
                        if motion == "reduce":
                            assert track["overflow_x"] == "auto"
                            assert abs(track["offset"]) <= 0.5
                            if track["can_scroll"]:
                                assert track["scroll_width"] > track["viewport_width"]
                            else:
                                assert abs(track["scroll_left"]) <= 0.5
                        else:
                            assert track["overflow_x"] == "hidden"
                            assert track["minimum"] - 0.5 <= track["offset"] <= track["maximum"] + 0.5
                    chapters = browser.find_elements(By.CSS_SELECTOR, "#how-it-works [aria-label='مراحل المقارنة'] button")
                    assert len(chapters) == 4
                    row["chapters"] = []
                    for index in range(4):
                        browser.execute_script("arguments[0].click()", chapters[index])
                        wait.until(lambda driver, value=index: driver.find_element(By.CSS_SELECTOR, "#how-it-works [role=progressbar]").get_attribute("aria-valuenow") == str(value+1))
                        time.sleep(0.65 if motion == "no-preference" else 0.1)
                        evidence = browser.execute_script("return {step:arguments[0].textContent,active:arguments[0].getAttribute('aria-current'),document_width:document.documentElement.scrollWidth,title:arguments[0].getAttribute('aria-label'),visible_titles:[...document.querySelectorAll('#how-it-works h3')].map(element=>element.innerText)}", chapters[index])
                        assert evidence["active"] == "step" and evidence["document_width"] <= width
                        assert evidence["title"] in evidence["visible_titles"]
                        row["chapters"].append(evidence)
                    if width == 360 and motion == "reduce":
                        metrics = browser.execute_cdp_cmd("Page.getLayoutMetrics", {})["cssContentSize"]
                        screenshot = browser.execute_cdp_cmd("Page.captureScreenshot", {"format":"png","captureBeyondViewport":True,"clip":{"x":0,"y":0,"width":width,"height":metrics["height"],"scale":1}})
                        path = pathlib.Path(tempfile.gettempdir()) / "dawaii-prelaunch-screenshots" / "landing-full-360.png"
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_bytes(base64.b64decode(screenshot["data"]))
                        row["full_page_screenshot"] = str(path)
                except Exception as error:
                    row["status"] = "FAIL"
                    row["error"] = f"{type(error).__name__}: {str(error)[:1000]}"
                row["console_errors"] = [entry for entry in browser.get_log("browser") if entry.get("level") == "SEVERE"]
                if row["console_errors"]:
                    row["status"] = "FAIL"
                report["checks"].append(row)
                print(json.dumps({"width":width,"motion":motion,"status":row["status"],"error":row.get("error"),"rules":len(row.get("safety_rules",[])),"chapters":len(row.get("chapters",[])),"console_errors":len(row["console_errors"])},ensure_ascii=True),flush=True)
    finally:
        browser.quit()
        path = pathlib.Path(args.output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
