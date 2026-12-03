import json
import os
import pathlib
import subprocess
import tempfile
import time
import urllib.request

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait


ROOT = pathlib.Path(__file__).resolve().parents[3]
OUTPUT = pathlib.Path(__file__).resolve().parent
BASE_URL = "http://127.0.0.1:5187"
INSTRUMENT = r"""
(() => {
  const audit = window.__introAudit = {frames: [], milestones: [1200, 2500], paused: false, pending: [], offset: 0, rafTime: 0, origin: null};
  const nativeRaf = window.requestAnimationFrame.bind(window);
  window.requestAnimationFrame = callback => nativeRaf(timestamp => {
    if (audit.paused) { audit.pending.push(callback); return; }
    audit.rafTime = timestamp - audit.offset;
    callback(audit.rafTime);
  });
  audit.resume = () => {
    if (!audit.paused) return;
    audit.offset += performance.now() - audit.pauseWall;
    audit.paused = false;
    const pending = audit.pending.splice(0);
    pending.forEach(callback => window.requestAnimationFrame(callback));
  };
  const originalDrawImage = CanvasRenderingContext2D.prototype.drawImage;
  CanvasRenderingContext2D.prototype.drawImage = function(...args) {
    const result = originalDrawImage.apply(this, args);
    const canvas = this.canvas;
    if (!canvas.isConnected || !canvas.matches('canvas.block.h-full.w-full') || !canvas.parentElement?.classList.contains('fixed')) return result;
    const latestRect = canvas.getBoundingClientRect();
    const latestMatrix = this.getTransform();
    const latestDpr = canvas.width/latestRect.width;
    audit.lastDraw = {width:latestRect.width,height:latestRect.height,bitmapWidth:canvas.width,bitmapHeight:canvas.height,centerX:(960*latestMatrix.a+latestMatrix.e)/latestDpr,centerY:(437.5*latestMatrix.d+latestMatrix.f)/latestDpr};
    if (audit.origin === null) audit.origin = audit.rafTime;
    const elapsed = audit.rafTime - audit.origin;
    const target = audit.milestones[audit.frames.length];
    if (target === undefined || elapsed < target) return result;
    const rect = canvas.getBoundingClientRect();
    const dpr = canvas.width / rect.width;
    const pixels = this.getImageData(0, 0, canvas.width, canvas.height).data;
    let minX = canvas.width, minY = canvas.height, maxX = -1, maxY = -1, count = 0;
    for (let y = 0; y < canvas.height; y++) {
      for (let x = 0; x < canvas.width; x++) {
        const index = (y * canvas.width + x) * 4;
        const r = pixels[index], g = pixels[index+1], b = pixels[index+2];
        if (r < 190 && g - r > 8 && g - b > 8) {
          minX = Math.min(minX, x); maxX = Math.max(maxX, x);
          minY = Math.min(minY, y); maxY = Math.max(maxY, y); count++;
        }
      }
    }
    const matrix = this.getTransform();
    const bounds = count ? {left:minX/dpr, top:minY/dpr, right:(maxX+1)/dpr, bottom:(maxY+1)/dpr} : null;
    audit.frames.push({
      target, elapsed, viewport: {width:innerWidth, height:innerHeight},
      canvas: {left:rect.left, top:rect.top, width:rect.width, height:rect.height, bitmapWidth:canvas.width, bitmapHeight:canvas.height},
      direction:getComputedStyle(canvas.parentElement).direction,
      transform:{a:matrix.a,b:matrix.b,c:matrix.c,d:matrix.d,e:matrix.e,f:matrix.f},
      mappedCenter: {x:(960*matrix.a+matrix.e)/dpr, y:(437.5*matrix.d+matrix.f)/dpr},
      bounds, pixelCount:count, cairoLoaded:document.fonts.check('900 120px Cairo', '\u062f\u0648\u0627\u0626\u064a'),
      overflow:document.body.style.overflow,
      overlayChildren:canvas.parentElement.children.length,
      overlayText:canvas.parentElement.innerText,
      appHidden:document.querySelector('#root > div[aria-hidden]')?.getAttribute('aria-hidden')
    });
    audit.paused = true;
    audit.pauseWall = performance.now();
    return result;
  };
})();
"""


def main():
    for key in list(os.environ):
        if "proxy" in key.lower():
            os.environ.pop(key, None)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    log = (OUTPUT / "vite-check.log").open("w", encoding="utf-8")
    server = subprocess.Popen(
        ["node", "node_modules/vite/bin/vite.js", "--host", "127.0.0.1", "--port", "5187", "--strictPort"],
        cwd=ROOT / "frontend", stdout=log, stderr=subprocess.STDOUT,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    browser = None
    try:
        for attempt in range(100):
            if server.poll() is not None:
                raise RuntimeError("Vite failed: " + (OUTPUT / "vite-check.log").read_text(encoding="utf-8"))
            try:
                with urllib.request.urlopen(BASE_URL, timeout=1) as response:
                    if response.status == 200:
                        break
            except Exception:
                time.sleep(0.2)
        else:
            raise RuntimeError("Vite did not become ready")
        options = Options()
        options.page_load_strategy = "none"
        options.binary_location = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
        for argument in ["--headless=new", "--no-proxy-server", "--disable-gpu", "--remote-debugging-pipe", "--disable-search-engine-choice-screen", "--window-size=1440,900"]:
            options.add_argument(argument)
        options.set_capability("goog:loggingPrefs", {"browser":"ALL"})
        driver = pathlib.Path(tempfile.gettempdir()) / "dawaii-prelaunch-driver" / "158.0.8127.37" / "chromedriver.exe"
        browser = webdriver.Chrome(service=Service(str(driver), creation_flags=subprocess.CREATE_NO_WINDOW), options=options)
        print("Headless Chrome ready", flush=True)
        browser.set_page_load_timeout(30)
        browser.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source":INSTRUMENT})
        report = {"url":BASE_URL,"browser":browser.capabilities.get("browserVersion"),"captures":[]}
        for width,height in [(375,812),(1440,900)]:
            browser.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {"width":width,"height":height,"deviceScaleFactor":2,"mobile":width<640})
            browser.execute_cdp_cmd("Emulation.setEmulatedMedia", {"features":[{"name":"prefers-reduced-motion","value":"no-preference"}]})
            browser.get(BASE_URL)
            print(f"Navigated to {width}x{height}", flush=True)
            for index,target in enumerate([1200,2500]):
                WebDriverWait(browser, 25).until(lambda driver: driver.execute_script("return window.__introAudit?.frames.length || 0") > index)
                name = f"splash-{width}x{height}-{target}ms.png"
                browser.save_screenshot(str(OUTPUT / name))
                frame = browser.execute_script("return window.__introAudit.frames[arguments[0]]",index)
                frame["screenshot"] = str(OUTPUT / name)
                frame["browserErrors"] = [entry for entry in browser.get_log("browser") if entry["level"] == "SEVERE"]
                bounds = frame["bounds"]
                frame["unclipped"] = bool(bounds and bounds["left"] > 0 and bounds["top"] > 0 and bounds["right"] < width and bounds["bottom"] < height)
                frame["centerTransformCorrect"] = abs(frame["mappedCenter"]["x"]-width/2)<0.05 and abs(frame["mappedCenter"]["y"]-height/2)<0.05
                frame["pixelCenterOffsetX"] = (bounds["left"]+bounds["right"])/2-width/2
                frame["earlyEmblemCentered"] = target != 1200 or abs(frame["pixelCenterOffsetX"]) <= 2
                report["captures"].append(frame)
                print(json.dumps(frame), flush=True)
                if index == 1:
                    resized_width,resized_height = (430,740) if width<640 else (1024,768)
                    browser.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {"width":resized_width,"height":resized_height,"deviceScaleFactor":2,"mobile":width<640})
                    WebDriverWait(browser, 6).until(lambda driver: driver.execute_script("return window.__introAudit.lastDraw?.width") == resized_width)
                    resize = browser.execute_script("return window.__introAudit.lastDraw")
                    resize["correct"] = resize["bitmapWidth"] == resized_width*2 and resize["bitmapHeight"] == resized_height*2 and abs(resize["centerX"]-resized_width/2)<0.05 and abs(resize["centerY"]-resized_height/2)<0.05
                    report.setdefault("resize", []).append(resize)
                    print(json.dumps({"resize":resize}),flush=True)
                    browser.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {"width":width,"height":height,"deviceScaleFactor":2,"mobile":width<640})
                    WebDriverWait(browser, 6).until(lambda driver: driver.execute_script("return window.__introAudit.lastDraw?.width") == width)
                browser.execute_script("window.__introAudit.resume()")
            WebDriverWait(browser, 10).until(lambda driver: driver.execute_script("return !document.querySelector('canvas.block.h-full.w-full')"))
            completed = browser.execute_script("return {overflow:document.body.style.overflow, appHidden:document.querySelector('#root > div[aria-hidden]')?.getAttribute('aria-hidden')}")
            report.setdefault("completion", []).append({"width":width,"height":height,**completed})
            print(json.dumps({"completion":completed,"width":width,"height":height}),flush=True)
        (OUTPUT / "results.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
        if not all(frame["unclipped"] and frame["centerTransformCorrect"] and frame["earlyEmblemCentered"] for frame in report["captures"]) or not all(resize["correct"] for resize in report.get("resize",[])):
            raise RuntimeError("A viewport centering or clipping assertion failed")
    finally:
        if browser is not None:
            browser.quit()
        server.terminate()
        try:
            server.wait(timeout=8)
        except subprocess.TimeoutExpired:
            server.kill()
        log.close()


if __name__ == "__main__":
    main()
