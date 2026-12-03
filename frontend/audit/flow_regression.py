import argparse
import base64
import json
import os
import pathlib
import tempfile
import time

from browser_audit import chrome_driver


MOCK = r"""(() => {
  const original = window.fetch.bind(window);
  const medicine = {
    id: 101, name_ar: 'دواء اختبار التدفقات', name_en: 'Audit Drug Extended Release 500 mg',
    active_ingredients: ['Audit ingredient 500 mg'], strength_display: '500 mg', dosage_form: 'TABLET',
    release_type: 'IMMEDIATE', price_egp: 20, price_updated_at: null, price_stale: false,
    manufacturer: 'Audit fixture', in_core: true, image_url: null, category: null,
    category_name_ar: null, pharmacology_en: null, usage_ar: null, unavailable: false,
    barcode: '6221234567890', match_score: 100, matched_on: 'name_en'
  };
  const disclaimer = {message_ar: 'بيانات اختبار فقط. راجع الطبيب أو الصيدلي.', message_en: 'Test fixture only.'};
  window.__audit = {modes: __CONFIG__, requests: [], complete: {}, aborted: []};
  navigator.geolocation.getCurrentPosition = (_, failure) => failure({code: 1});
  const response = (data, status = 200) => new Response(JSON.stringify(status === 200
    ? {success: true, data}
    : {success: false, error: {code: status === 501 ? 'NOT_IMPLEMENTED' : 'HTTP_ERROR', message: 'Private upstream diagnostic', details: []}}),
    {status, headers: {'Content-Type': 'application/json'}});
  window.fetch = (input, init = {}) => {
    const url = new URL(typeof input === 'string' ? input : input.url, location.href);
    if (!url.pathname.includes('/api/v1/')) return original(input, init);
    let kind;
    let data;
    if (url.pathname.endsWith('/drugs/search')) {
      kind = 'search';
      const query = url.searchParams.get('q');
      data = {query, normalized_query: query, did_you_mean: null, total: 1,
        items: [{...medicine, matched_on: /^\d+$/.test(query) ? 'barcode' : 'name_en'}]};
    } else if (url.pathname.endsWith('/alternatives')) {
      kind = 'alternatives';
      data = {drug: medicine, safety_flags: [], equivalents: [], related_options: [], therapeutic_alternatives: [],
        equivalents_note: null, insufficient_reason: null, disclaimer};
    } else if (/\/drugs\/\d+$/.test(url.pathname)) {
      kind = 'product'; data = medicine;
    } else if (url.pathname.endsWith('/pharmacies/areas')) {
      kind = 'area'; data = [{id: 'audit-area', display_name: 'منطقة اختبار القاهرة', lat: 30.0444, lon: 31.2357}];
    } else if (url.pathname.endsWith('/pharmacies/nearby')) {
      kind = 'nearby'; data = {lat: 30.0444, lon: 31.2357, radius: 3000, total: 0, items: []};
    } else if (url.pathname.endsWith('/rx/extract')) {
      kind = 'rx'; data = {items: [], lab_tests: [], warnings: []};
    } else if (url.pathname.endsWith('/chat')) {
      kind = 'chat'; data = {intent: 'SEARCH', answer: 'رد اختبار فقط', drug_ids: [], refused: false,
        refusal_reason: null, next_question: null, state: null, sources: [], disclaimer};
    } else {
      return Promise.resolve(response(null, 404));
    }
    const mode = window.__audit.modes[kind] || 'success';
    window.__audit.requests.push({kind, url: url.href, method: init.method || 'GET',
      upload_field: init.body instanceof FormData ? [...init.body.keys()] : null});
    if (mode === 'network') return Promise.reject(new TypeError('Private upstream diagnostic'));
    if (/^\d+$/.test(mode)) return Promise.resolve(response(null, Number(mode)));
    if (mode === 'empty') {
      if (kind === 'search') data = {...data, total: 0, items: []};
      if (kind === 'area') data = [];
    }
    if (mode === 'pending' || mode === 'timeout') return new Promise((resolve, reject) => {
      window.__audit.complete[kind] = () => resolve(response(data));
      const cancel = () => {window.__audit.aborted.push(kind); reject(new DOMException('Aborted', 'AbortError'));};
      if (init.signal?.aborted) cancel();
      else init.signal?.addEventListener('abort', cancel, {once: true});
    });
    return Promise.resolve(response(data));
  };
})();"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--base-url', default='http://127.0.0.1:4173')
    parser.add_argument('--output', default='audit/flow-regression-results.json')
    parser.add_argument('--only')
    args = parser.parse_args()
    for key in list(os.environ):
        if 'proxy' in key.lower():
            os.environ.pop(key, None)
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import Select, WebDriverWait

    chrome = next(str(path) for path in [pathlib.Path(r'C:\Program Files\Google\Chrome\Application\chrome.exe'), pathlib.Path(r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe')] if path.exists())
    options = Options()
    options.binary_location = chrome
    for argument in ['--headless=new', '--no-proxy-server', '--disable-gpu', '--window-size=430,900', '--disable-search-engine-choice-screen']:
        options.add_argument(argument)
    options.set_capability('goog:loggingPrefs', {'browser': 'ALL'})
    browser = webdriver.Chrome(service=Service(str(chrome_driver(chrome))), options=options)
    browser.set_page_load_timeout(25)
    browser.execute_cdp_cmd('Emulation.setEmulatedMedia', {'features': [{'name': 'prefers-reduced-motion', 'value': 'reduce'}]})
    browser.execute_cdp_cmd('Emulation.setDeviceMetricsOverride', {'width': 360, 'height': 844, 'deviceScaleFactor': 1, 'mobile': True})
    wait = WebDriverWait(browser, 14)
    report = {'base_url': args.base_url, 'scope': 'Local production build, 360px mobile Chrome, synthetic intercepted API fixtures. Not live API proof.',
        'checked_at_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'checks': []}
    output = pathlib.Path(args.output)
    if args.only and output.exists():
        report['checks'] = json.loads(output.read_text(encoding='utf-8')).get('checks', [])
    script_id = None
    temporary = tempfile.TemporaryDirectory(prefix='dawaii-flow-fixtures-')
    fixture = pathlib.Path(temporary.name)
    image = fixture / 'audit-prescription.png'
    image.write_bytes(base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a5+0AAAAASUVORK5CYII='))
    invalid = fixture / 'audit-invalid.txt'
    invalid.write_text('Synthetic audit fixture, not a prescription.', encoding='utf-8')
    empty = fixture / 'audit-empty.png'
    empty.write_bytes(b'')

    def load(route, modes=None):
        nonlocal script_id
        if script_id:
            browser.execute_cdp_cmd('Page.removeScriptToEvaluateOnNewDocument', {'identifier': script_id})
        script_id = browser.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {'source': MOCK.replace('__CONFIG__', json.dumps(modes or {}))})['identifier']
        browser.get(args.base_url.rstrip('/') + route)
        wait.until(lambda driver: len(driver.find_elements(By.TAG_NAME, 'main')) == 1)
        browser.get_log('browser')

    def text():
        return browser.find_element(By.TAG_NAME, 'main').text

    def contains(value):
        return wait.until(lambda _: value in text())

    def click_label(value):
        button = next(element for element in browser.find_elements(By.CSS_SELECTOR, 'main button') if value in element.text)
        browser.execute_script('arguments[0].scrollIntoView({block:"center",behavior:"instant"})', button)
        button.click()

    def alert():
        return wait.until(lambda driver: next((element.text for element in driver.find_elements(By.CSS_SELECTOR, 'main [role=alert]') if element.text), False))

    def search(query='audit'):
        field = browser.find_element(By.CSS_SELECTOR, 'input[aria-label="البحث عن دواء"]')
        field.clear()
        field.send_keys(query)
        browser.find_element(By.CSS_SELECTOR, 'form[role=search] button[type=submit]').click()

    def requests(kind=None):
        rows = browser.execute_script('return window.__audit.requests')
        return [row for row in rows if kind is None or row['kind'] == kind]

    def check(name, action):
        if args.only and args.only != name:
            return
        start = time.monotonic()
        try:
            evidence = action()
            errors = [entry['message'][:400] for entry in browser.get_log('browser') if entry.get('level') == 'SEVERE' and ('Uncaught' in entry['message'] or 'Minified React error' in entry['message'])]
            assert not errors, errors
            assert browser.execute_script('return document.documentElement.scrollWidth <= innerWidth + 1'), 'Horizontal overflow'
            row = {'name': name, 'status': 'PASS', 'evidence': evidence, 'uncaught_console_errors': errors}
        except Exception as error:
            row = {'name': name, 'status': 'FAIL', 'error': f'{type(error).__name__}: {str(error)[:650]}'}
            row['context'] = browser.execute_script('return {url: location.href, main: document.querySelector("main")?.textContent?.slice(-2500), requests: window.__audit?.requests, alerts: [...document.querySelectorAll("main [role=alert]")].map(e => ({text:e.textContent, rect:e.getBoundingClientRect().toJSON()}))}')
        row['seconds'] = round(time.monotonic() - start, 2)
        report['checks'] = [old for old in report['checks'] if old['name'] != name] + [row]
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps(row, ensure_ascii=True), flush=True)

    try:
        def search_loading():
            load('/search', {'search': 'pending'})
            search()
            contains('جارٍ البحث')
            assert browser.find_element(By.TAG_NAME, 'main').get_attribute('aria-busy') == 'true'
            browser.execute_script('window.__audit.complete.search()')
            contains('دواء اختبار التدفقات')
            return {'loading_announced': True, 'form_submitted': True, 'requests': requests('search')}
        check('Drug search submission and loading', search_loading)

        def search_empty():
            load('/search', {'search': 'empty'})
            search()
            contains('لم يتم العثور على نتائج')
            return {'empty_state_visible': True}
        check('Drug search empty state', search_empty)

        for code in ['404', '501', '503', 'network', 'timeout']:
            def search_error(code=code):
                load('/search', {'search': code})
                search()
                message = alert()
                assert 'Private upstream' not in message
                assert any('\u0600' <= character <= '\u06ff' for character in message)
                browser.execute_script('window.__audit.modes.search = "success"')
                click_label('إعادة المحاولة')
                contains('دواء اختبار التدفقات')
                return {'arabic_error': message, 'retry_succeeded': True}
            check(f'Drug search {code} error and retry', search_error)

        def barcode():
            load('/search')
            search('6221234567890')
            contains('تم العثور على المنتج المطابق للباركود')
            rows = requests('search')
            click_label('عرض التفاصيل والبدائل')
            wait.until(lambda _: '/drugs/101' in browser.current_url)
            contains('Audit Drug Extended Release 500 mg')
            return {'numeric_query_hits_catalog_search': rows, 'details_route': '/drugs/101'}
        check('Barcode search result and drug navigation', barcode)

        def alternatives_empty():
            load('/drugs/101')
            contains('لم يتم العثور على بدائل مطابقة')
            return {'empty_arrays_without_note_have_visible_message': True}
        check('Alternatives empty state', alternatives_empty)

        for code in ['404', '501', '503']:
            def alternatives_error(code=code):
                load('/drugs/101', {'alternatives': code})
                message = alert()
                assert 'Private upstream' not in message
                assert 'دواء اختبار التدفقات' in text()
                browser.execute_script('window.__audit.modes.alternatives = "success"')
                click_label('إعادة المحاولة')
                contains('لم يتم العثور على بدائل مطابقة')
                return {'arabic_error': message, 'product_remains_visible': True, 'retry_succeeded': True}
            check(f'Alternatives {code} error and retry', alternatives_error)

        def pharmacies_location():
            load('/pharmacies')
            click_label('تحديد موقعي الحالي')
            contains('لم يُسمح بالوصول إلى موقعك')
            Select(browser.find_element(By.TAG_NAME, 'select')).select_by_value('cairo')
            contains('لم نعثر على صيدليات مسجّلة')
            return {'denied_geolocation_has_manual_city_fallback': True, 'empty_result_visible': True}
        check('Nearby pharmacies denied geolocation and city empty state', pharmacies_location)

        def area_search():
            load('/pharmacies', {'area': 'pending'})
            field = browser.find_element(By.ID, 'pharmacy-area-search')
            field.send_keys('القاهرة')
            browser.find_element(By.CSS_SELECTOR, 'main form button[type=submit]').click()
            contains('جارٍ البحث عن المنطقة')
            browser.execute_script('window.__audit.complete.area()')
            contains('منطقة اختبار القاهرة')
            click_label('منطقة اختبار القاهرة')
            contains('لم نعثر على صيدليات مسجّلة')
            return {'loading_announced': True, 'selected_area_searched': True, 'requests': requests('nearby')}
        check('Nearby pharmacy area search loading and selection', area_search)

        for kind in ['area', 'nearby']:
            def pharmacy_error(kind=kind):
                load('/pharmacies', {kind: '503'})
                if kind == 'area':
                    browser.find_element(By.ID, 'pharmacy-area-search').send_keys('audit')
                    browser.find_element(By.CSS_SELECTOR, 'main form button[type=submit]').click()
                else:
                    Select(browser.find_element(By.TAG_NAME, 'select')).select_by_value('cairo')
                message = alert()
                assert 'Private upstream' not in message
                browser.execute_script('window.__audit.modes[arguments[0]] = "empty"', kind)
                if kind == 'area':
                    browser.find_element(By.CSS_SELECTOR, 'main form button[type=submit]').click()
                    contains('لم نعثر على منطقة بهذا الاسم')
                else:
                    click_label('إعادة المحاولة')
                    contains('لم نعثر على صيدليات مسجّلة')
                return {'arabic_error': message, 'retry_reached_empty_state': True}
            check(f'Nearby pharmacy {kind} API error and retry', pharmacy_error)

        for kind, path, expected in [('invalid type', invalid, 'يُرجى اختيار صورة ثابتة'), ('empty file', empty, 'ملف الصورة فارغ')]:
            def invalid_upload(path=path, expected=expected):
                load('/scan-rx')
                browser.find_element(By.CSS_SELECTOR, 'input[type=file]').send_keys(str(path))
                contains(expected)
                assert not requests('rx')
                return {'validation_before_network_request': True}
            check(f'Prescription {kind} validation', invalid_upload)

        for code in ['501', '503']:
            def upload_error(code=code):
                load('/scan-rx', {'rx': code})
                browser.find_element(By.CSS_SELECTOR, 'input[type=file]').send_keys(str(image))
                message = alert()
                assert 'Private upstream' not in message
                assert requests('rx')[0]['upload_field'] == ['image']
                browser.execute_script('window.__audit.modes.rx = "success"')
                click_label('إعادة المحاولة')
                contains('لم تُستخرج أسماء أدوية')
                return {'arabic_error': message, 'multipart_field': 'image', 'retry_reached_empty_state': True}
            check(f'Prescription upload {code} error and retry', upload_error)

        def cancel_upload():
            load('/scan-rx', {'rx': 'pending'})
            browser.find_element(By.CSS_SELECTOR, 'input[type=file]').send_keys(str(image))
            contains('جارٍ تحليل الروشتة')
            click_label('إلغاء الرفع')
            wait.until(lambda _: browser.execute_script('return window.__audit.aborted.includes("rx")'))
            assert 'جارٍ تحليل الروشتة' not in text()
            assert not browser.find_elements(By.CSS_SELECTOR, 'main [role=alert]')
            assert not browser.find_element(By.CSS_SELECTOR, 'input[type=file]').get_attribute('disabled')
            return {'request_aborted': True, 'no_error_for_user_cancel': True, 'uploader_reenabled': True}
        check('Prescription upload cancellation', cancel_upload)

        for code in ['501', '503', 'network', '404']:
            def chat(code=code):
                load('/chat', {'chat': code, 'search': 'empty'})
                field = browser.find_element(By.CSS_SELECTOR, 'textarea[aria-label="رسالتك إلى دوائي"]')
                field.send_keys('audit')
                submit = browser.find_element(By.CSS_SELECTOR, 'main form button[type=submit]')
                browser.execute_script('arguments[0].scrollIntoView({block:"center",behavior:"instant"})', submit)
                submit.click()
                if code == '404':
                    message = alert()
                    assert field.get_attribute('value') == 'audit'
                    assert 'إرشادات محلية محدودة' not in text()
                    assert len(requests('chat')) == 1
                    visible_alert = browser.find_element(By.CSS_SELECTOR, 'main [role=alert]')
                    browser.execute_script('arguments[0].scrollIntoView({block:"center",behavior:"instant"})', visible_alert)
                    screenshot = output.parent / 'chat-404-error.png'
                    browser.save_screenshot(str(screenshot))
                    dom = browser.execute_script('return {alert: document.querySelector("main [role=alert]").textContent, restored_input: document.querySelector("main textarea").value, send_disabled: document.querySelector("main form button[type=submit]").disabled, entry_assets: [...document.scripts].map(script=>script.src).filter(Boolean), viewport: innerWidth, body_width: document.body.scrollWidth}')
                    return {'arabic_error': message, 'input_restored_for_retry': True, 'requests': requests('chat'), 'screenshot': str(screenshot), 'rendered_dom': dom}
                contains('إرشادات محلية محدودة')
                contains('جرب البحث باسم الدواء')
                assert 'لا تغني عن استشارة الطبيب أو الصيدلي' in text()
                return {'limited_fallback_banner': True, 'medical_disclaimer': True, 'does_not_invent_drug_ids': True}
            check(f'Chat {code} fallback or error', chat)

    finally:
        browser.quit()
        temporary.cleanup()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps({'report': str(output), 'checks': len(report['checks']), 'failed': sum(row['status'] == 'FAIL' for row in report['checks'])}), flush=True)


if __name__ == '__main__':
    main()
