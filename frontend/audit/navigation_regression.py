import argparse
import json
import os
import pathlib
import time

from browser_audit import chrome_driver


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--base-url', default='http://127.0.0.1:4173')
    parser.add_argument('--output', default='frontend/audit/navigation-regression-results.json')
    parser.add_argument('--only')
    args = parser.parse_args()
    for key in list(os.environ):
        if 'proxy' in key.lower():
            os.environ.pop(key, None)
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait

    chrome = next(str(path) for path in [pathlib.Path(r'C:\Program Files\Google\Chrome\Application\chrome.exe'), pathlib.Path(r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe')] if path.exists())
    options = Options()
    options.binary_location = chrome
    for argument in ['--headless=new', '--no-proxy-server', '--no-sandbox', '--remote-debugging-pipe', '--disable-gpu', '--window-size=430,900', '--disable-search-engine-choice-screen']:
        options.add_argument(argument)
    options.set_capability('goog:loggingPrefs', {'browser': 'ALL'})
    browser = webdriver.Chrome(service=Service(str(chrome_driver(chrome))), options=options)
    browser.set_page_load_timeout(25)
    browser.execute_cdp_cmd('Emulation.setEmulatedMedia', {'features': [{'name': 'prefers-reduced-motion', 'value': 'reduce'}]})
    browser.execute_cdp_cmd('Emulation.setDeviceMetricsOverride', {'width': 360, 'height': 844, 'deviceScaleFactor': 1, 'mobile': True})
    wait = WebDriverWait(browser, 15)
    report = {'base_url': args.base_url, 'scope': 'Local footer and cross-route fragment navigation', 'checked_at_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'checks': []}
    output = pathlib.Path(args.output)
    if args.only and output.exists():
        report['checks'] = json.loads(output.read_text(encoding='utf-8')).get('checks', [])

    def check(name, action):
        if args.only and args.only != name:
            return
        start = time.monotonic()
        try:
            evidence = action()
            row = {'name': name, 'status': 'PASS', 'evidence': evidence}
        except Exception as error:
            row = {'name': name, 'status': 'FAIL', 'error': f'{type(error).__name__}: {str(error)[:900]}'}
        row['seconds'] = round(time.monotonic() - start, 2)
        report['checks'] = [previous for previous in report['checks'] if previous['name'] != name] + [row]
        print(json.dumps(row, ensure_ascii=True), flush=True)

    try:
        def fragments():
            browser.get(args.base_url.rstrip('/') + '/search')
            wait.until(lambda driver: len(driver.find_elements(By.CSS_SELECTOR, 'footer a[href="/about#privacy"]')) == 1)
            browser.find_element(By.CSS_SELECTOR, 'footer a[href="/about#privacy"]').click()
            wait.until(lambda driver: driver.execute_script('const e=document.getElementById("privacy");return e && Math.abs(e.getBoundingClientRect().top-80)<5'))
            privacy_top = browser.execute_script('return document.getElementById("privacy").getBoundingClientRect().top')
            browser.get(args.base_url.rstrip('/') + '/about#contact')
            wait.until(lambda driver: driver.execute_script('const e=document.getElementById("contact");return e && Math.abs(e.getBoundingClientRect().top-80)<5'))
            contact_top = browser.execute_script('return document.getElementById("contact").getBoundingClientRect().top')
            browser.find_element(By.CSS_SELECTOR, 'footer a[href="/#how-it-works"]').click()
            wait.until(lambda driver: driver.execute_script('const e=document.getElementById("how-it-works");return e && Math.abs(e.getBoundingClientRect().top-80)<5'))
            return {'privacy_top': privacy_top, 'contact_top': contact_top, 'cross_route_landing_hash': True}
        check('Footer and direct cross-route fragment navigation', fragments)
    finally:
        report['console_errors_at_end'] = [entry for entry in browser.get_log('browser') if entry.get('level') == 'SEVERE']
        browser.quit()
        output = pathlib.Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps({'report': str(output), 'passed': sum(row['status'] == 'PASS' for row in report['checks']), 'failed': sum(row['status'] == 'FAIL' for row in report['checks'])}), flush=True)


if __name__ == '__main__':
    main()
