import argparse
import json
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import time
import urllib.request
import zipfile


def direct_open(url, timeout=30):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    return opener.open(url, timeout=timeout)


def chrome_driver(chrome):
    version = subprocess.check_output(
        ["powershell", "-NoProfile", "-Command", f"(Get-Item -LiteralPath '{chrome}').VersionInfo.ProductVersion"],
        text=True,
    ).strip()
    cache = pathlib.Path(tempfile.gettempdir()) / "dawaii-prelaunch-driver" / version
    driver = cache / "chromedriver.exe"
    if driver.exists():
        return driver
    with direct_open("https://googlechromelabs.github.io/chrome-for-testing/known-good-versions-with-downloads.json") as response:
        versions = json.load(response)["versions"]
    candidates = [item for item in versions if item["version"] == version]
    if not candidates:
        candidates = [item for item in versions if item["version"].split(".")[:3] == version.split(".")[:3]]
    if not candidates:
        raise RuntimeError(f"No compatible ChromeDriver found for Chrome {version}")
    download = next(item["url"] for item in candidates[-1]["downloads"]["chromedriver"] if item["platform"] == "win64")
    cache.mkdir(parents=True, exist_ok=True)
    archive = cache / "driver.zip"
    with direct_open(download, timeout=60) as response:
        archive.write_bytes(response.read())
    with zipfile.ZipFile(archive) as package:
        member = next(name for name in package.namelist() if name.endswith("/chromedriver.exe"))
        driver.write_bytes(package.read(member))
    archive.unlink()
    return driver


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="https://dawai-ivory.vercel.app")
    parser.add_argument("--output", default="frontend/audit/live-browser-results.json")
    parser.add_argument("--widths", type=int, nargs="+", default=[360, 390, 430])
    parser.add_argument("--routes", nargs="+", default=["/", "/search", "/categories", "/pharmacies", "/scan-rx", "/chat", "/about", "/drugs/1", "/interactions", "/does-not-exist"])
    parser.add_argument("--screenshots", default=str(pathlib.Path(tempfile.gettempdir()) / "dawaii-prelaunch-screenshots"))
    parser.add_argument("--allow-preview-cors", action="store_true")
    args = parser.parse_args()
    for key in list(os.environ):
        if "proxy" in key.lower():
            os.environ.pop(key, None)
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.support.ui import WebDriverWait

    chrome = next((path for path in [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"] if pathlib.Path(path).exists()), None)
    if chrome is None:
        raise RuntimeError("Chrome is unavailable; provide a Chrome installation before running this audit")
    options = Options()
    options.binary_location = chrome
    for argument in ["--headless=new", "--no-proxy-server", "--no-sandbox", "--remote-debugging-pipe", "--disable-gpu", "--disable-dev-shm-usage", "--window-size=430,900", "--disable-search-engine-choice-screen"]:
        options.add_argument(argument)
    profile = tempfile.mkdtemp(prefix="dawaii-audit-") if args.allow_preview_cors else None
    if profile:
        options.add_argument(f"--user-data-dir={profile}")
        options.add_argument("--disable-web-security")
    options.set_capability("goog:loggingPrefs", {"browser": "ALL", "performance": "ALL"})
    browser = webdriver.Chrome(service=Service(str(chrome_driver(chrome))), options=options)
    browser.set_page_load_timeout(25)
    screenshot_dir = pathlib.Path(args.screenshots)
    screenshot_dir.mkdir(parents=True, exist_ok=True)
    report = {"base_url": args.base_url, "checked_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "browser_version": browser.capabilities.get("browserVersion"), "preview_cors_bypass": args.allow_preview_cors, "tap_target_measurement": "Native checkbox and radio inputs use their associated clickable label hitbox", "pages": []}
    try:
        browser.execute_cdp_cmd("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]})
        for width in args.widths:
            browser.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {"width": width, "height": 844, "deviceScaleFactor": 1, "mobile": True})
            for route in args.routes:
                browser.get_log("browser")
                browser.get_log("performance")
                page = {"width": width, "route": route}
                try:
                    browser.get(args.base_url.rstrip("/") + route)
                    WebDriverWait(browser, 15).until(lambda driver: driver.execute_script("return document.readyState === 'complete' && document.getElementById('root')?.children.length > 0"))
                    time.sleep(1.2)
                    page.update(browser.execute_script(r"""
                        const viewport = innerWidth;
                        const visible = element => { const box = element.getBoundingClientRect(); const style = getComputedStyle(element); return box.width > 0 && box.height > 0 && style.visibility !== 'hidden' && style.display !== 'none'; };
                        const concise = element => ({tag:element.tagName, text:(element.innerText || element.getAttribute('aria-label') || element.getAttribute('placeholder') || '').slice(0,100), class:typeof element.className === 'string' ? element.className.slice(0,160) : ''});
                        const controls = [...document.querySelectorAll('button,input:not([type=hidden]),select,textarea,a[role=button],a.btn-primary,a.btn-secondary')].filter(visible);
                        const target = element => element.matches('input[type=checkbox],input[type=radio]') ? (element.labels?.[0] || element.closest('label') || element) : element;
                        return {
                            title: document.title, lang: document.documentElement.lang, dir: document.documentElement.dir,
                            viewport, document_width: document.documentElement.scrollWidth, body_width: document.body.scrollWidth,
                            horizontal_overflow: document.documentElement.scrollWidth > viewport + 1 || document.body.scrollWidth > viewport + 1,
                            headings:[...document.querySelectorAll('h1')].map(element => element.innerText),
                            body_text_excerpt: document.body.innerText.slice(0,450),
                            undersized_controls: controls.map(element => ({...concise(element),height:Math.round(target(element).getBoundingClientRect().height),width:Math.round(target(element).getBoundingClientRect().width)})).filter(element => element.height < 40),
                            small_mobile_text_inputs:[...document.querySelectorAll('input:not([type=hidden]):not([type=checkbox]):not([type=radio]):not([type=file]),textarea,select')].filter(visible).map(element=>({...concise(element),font_size:parseFloat(getComputedStyle(element).fontSize)})).filter(element=>element.font_size<16),
                            dead_links:[...document.querySelectorAll('a')].filter(element => !element.closest('.leaflet-control') && ['','#','javascript:void(0)'].includes(element.getAttribute('href') || '')).map(concise),
                            functional_leaflet_hash_controls:[...document.querySelectorAll('.leaflet-control a[href="#"]')].map(concise),
                            broken_hash_links:[...document.querySelectorAll('a[href*="#"]')].filter(element => {const url=new URL(element.href,location.href);return url.origin===location.origin && url.pathname===location.pathname && url.hash.length>1 && !document.getElementById(decodeURIComponent(url.hash.slice(1)));}).map(element=>element.getAttribute('href')),
                            overflow_elements:[...document.querySelectorAll('body *')].filter(visible).filter(element => {const box=element.getBoundingClientRect();return box.left < -1 || box.right > viewport + 1;}).slice(0,15).map(concise),
                            images:[...document.images].map(image=>({src:image.currentSrc || image.src,loading:image.loading,complete:image.complete,natural_width:image.naturalWidth,alt:image.alt})),
                            internal_links:[...new Set([...document.querySelectorAll('a[href]')].map(element=>element.getAttribute('href')).filter(href=>href.startsWith('/')))],
                            removed_checker_entry_points:[...document.querySelectorAll('a,button')].filter(element=>/التداخلات الدوائية|فحص التداخلات/.test(element.innerText || '') || /(?:^|\/)interactions(?:[/?#]|$)/.test(element.getAttribute('href') || '')).map(concise)
                        };
                    """))
                    assert not page["removed_checker_entry_points"], "Removed checker entry points remain visible"
                    if route in ["/interactions", "/does-not-exist"]:
                        assert page["headings"] == ["الصفحة غير موجودة"], "Expected the existing Arabic 404 page"
                    if route in ["/", "/interactions", "/about"]:
                        screenshot = screenshot_dir / f"{re.sub(r'[^a-zA-Z0-9]+', '-', route).strip('-') or 'landing'}-{width}.png"
                        browser.save_screenshot(str(screenshot))
                        page["screenshot"] = str(screenshot)
                except Exception as error:
                    page["error"] = {"type": type(error).__name__, "message": str(error)[:800]}
                page["console_errors"] = [entry for entry in browser.get_log("browser") if entry.get("level") == "SEVERE"]
                network = []
                for entry in browser.get_log("performance"):
                    message = json.loads(entry["message"])["message"]
                    if message["method"] == "Network.responseReceived":
                        response = message["params"]["response"]
                        if response["status"] >= 400:
                            network.append({"url": response["url"], "status": response["status"]})
                    elif message["method"] == "Network.loadingFailed" and not message["params"].get("canceled"):
                        network.append({"error": message["params"].get("errorText"), "blocked_reason": message["params"].get("blockedReason")})
                page["network_errors"] = network
                report["pages"].append(page)
                print(json.dumps({"route":route,"width":width,"horizontal_overflow":page.get("horizontal_overflow"),"undersized_controls":len(page.get("undersized_controls",[])),"headings":page.get("headings"),"console_errors":len(page["console_errors"]),"network_errors":network,"error":page.get("error")},ensure_ascii=True), flush=True)
    finally:
        browser.quit()
        if profile:
            shutil.rmtree(profile, ignore_errors=True)
        output = pathlib.Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
        print(json.dumps({"report":str(output),"pages":len(report["pages"])}),flush=True)


if __name__ == "__main__":
    main()
