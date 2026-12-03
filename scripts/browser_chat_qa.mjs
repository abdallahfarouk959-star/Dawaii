/** Real browser evidence on an isolated Chrome profile and private dev servers.
 * Run: node scripts/browser_chat_qa.mjs
 * No browser dependency is installed and no user server/process is stopped.
 */
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import fs from 'node:fs/promises';
import net from 'node:net';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const OUTPUT = path.resolve(ROOT, process.env.CHAT_QA_OUTPUT || 'docs/qa/chat-20261202');
const FRONTEND = path.join(ROOT, 'frontend');
const PYTHON = path.join(ROOT, '.venv/Scripts/python.exe');
const CHROME = process.env.CHAT_QA_CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const FIXTURE = process.argv.includes('--fixture');
const PROFILE_KEY = 'dawai.health-profile.v1';
const PRODUCT = 'panadol advance 500 mg 24 f.c.tabs';
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const html = (value) => String(value).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;');

async function waitFor(probe, label, timeout = 25000) {
  const until = Date.now() + timeout;
  let last;
  while (Date.now() < until) {
    try { const result = await probe(); if (result) return result; } catch (error) { last = error; }
    await sleep(120);
  }
  throw new Error(`Timeout: ${label}${last ? `; ${last.message}` : ''}`);
}

async function freePort() {
  const server = net.createServer();
  await new Promise((resolve, reject) => { server.once('error', reject); server.listen(0, '127.0.0.1', resolve); });
  const port = server.address().port;
  await new Promise((resolve) => server.close(resolve));
  return port;
}

class Cdp {
  constructor(url) { this.socket = new WebSocket(url); this.nextId = 0; this.pending = new Map(); this.listeners = new Map(); }
  async open() {
    await new Promise((resolve, reject) => { this.socket.addEventListener('open', resolve, { once: true }); this.socket.addEventListener('error', reject, { once: true }); });
    this.socket.addEventListener('message', (event) => {
      const message = JSON.parse(String(event.data));
      if (message.id) {
        const item = this.pending.get(message.id);
        if (!item) return;
        clearTimeout(item.timer); this.pending.delete(message.id);
        if (message.error) item.reject(new Error(JSON.stringify(message.error))); else item.resolve(message.result);
      } else for (const listener of this.listeners.get(message.method) || []) listener(message.params);
    });
    return this;
  }
  on(method, listener) { this.listeners.set(method, [...(this.listeners.get(method) || []), listener]); }
  call(method, params = {}) {
    const id = ++this.nextId;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => { this.pending.delete(id); reject(new Error(`CDP timeout: ${method}`)); }, 30000);
      this.pending.set(id, { resolve, reject, timer });
      this.socket.send(JSON.stringify({ id, method, params }));
    });
  }
  async evaluate(expression) {
    const result = await this.call('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true, userGesture: true });
    if (result.exceptionDetails) throw new Error(result.exceptionDetails.text + ': ' + JSON.stringify(result.exceptionDetails.exception));
    return result.result.value;
  }
}

await fs.mkdir(path.join(OUTPUT, 'screenshots'), { recursive: true });
const profile = path.join(ROOT, 'tmp', `browser-chat-qa-${Date.now()}`);
await fs.mkdir(profile, { recursive: true });
const report = {
  generated_at_utc: new Date().toISOString(), mode: FIXTURE ? 'ISOLATED_TEST_FIXTURE_ONLY' : 'FULL_PRODUCTION_OTC_ENABLED',
  clinical_approval: { reviewed_by: 'Ahmed Mostafa', reviewed_at: '2026-12-02', provenance: 'Explicit final clinical approval supplied by project owner' },
  backend_lifespan: true, browser: 'Chrome headless; isolated temporary profile; Chrome DevTools Protocol',
  dependency_overrides: false, llm_enabled: false, user_servers_stopped: false,
  external_assets_policy: 'External fonts/images/third-party requests are blocked and recorded; localhost API requests are never mocked.',
  checks: [], cases: [], api_requests: [], blocked_external: [], browser_exceptions: [], api_failures: [],
};
let backend, chrome, vite, cdp;
let backendLog = '', chromeLog = '';
const chatResponses = [];
const network = new Map();
const prefix = FIXTURE ? 'fixture-' : '';

function check(name, passed, details) {
  report.checks.push({ name, passed: Boolean(passed), ...(details === undefined ? {} : { details }) });
  assert.ok(passed, name);
}

try {
  const backendPort = await freePort();
  const backendUrl = `http://127.0.0.1:${backendPort}`;
  const env = { ...process.env, PYTHONUNBUFFERED: '1', PYTHONDONTWRITEBYTECODE: '1',
    DAWAI_ENV: FIXTURE ? 'test' : 'development', DAWAI_LLM_ENABLED: 'false', DAWAI_LLM_API_KEY: '',
    DAWAI_VISION_API_URL: '', DAWAI_VISION_API_TOKEN: '',
    DAWAI_RATE_LIMIT_PER_MINUTE: '1000', DAWAI_RATE_LIMIT_EXPENSIVE_PER_MINUTE: '100',
  };
  const appModule = FIXTURE ? (process.env.CHAT_QA_FIXTURE_APP || 'scripts.serve_chat_qa:create_qa_app') : 'app.main:app';
  backend = spawn(PYTHON, ['-B', '-m', 'uvicorn', appModule, ...(FIXTURE ? ['--factory'] : []), '--host', '127.0.0.1', '--port', String(backendPort), '--no-access-log'], {
    cwd: path.join(ROOT, 'backend'), env, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'],
  });
  backend.stdout.on('data', (data) => { backendLog += data; }); backend.stderr.on('data', (data) => { backendLog += data; });
  const health = await waitFor(async () => {
    if (backend.exitCode !== null) throw new Error(`Backend exited ${backend.exitCode}: ${backendLog.slice(-3000)}`);
    const response = await fetch(backendUrl + '/api/v1/health', { signal: AbortSignal.timeout(1500) });
    return response.ok ? response.json() : false;
  }, 'private backend health', 40000);
  check('backend_health_success', health.success === true, { drug_count: health.data?.drug_count });
  report.health = health;
  if (FIXTURE) {
    report.dependency_overrides = 'TEST_ONLY fixture DB dependency only; explicitly isolated synthetic database';
    report.fixture_manifest = await (await fetch(backendUrl + '/qa')).json();
    check('fixture_explicitly_synthetic', report.fixture_manifest.environment === 'test' && report.fixture_manifest.real_databases_used === false);
  }
  const { createServer, resolveConfig } = await import(pathToFileURL(path.join(FRONTEND, 'node_modules/vite/dist/node/index.js')).href);
  // Tailwind's own config discovery resolves from cwd, matching `npm run dev`.
  process.chdir(FRONTEND);
  const configFile = path.join(FRONTEND, 'vite.config.ts');
  const originalConfig = await resolveConfig({ root: FRONTEND, configFile }, 'serve');
  check('vite_default_proxy_points_to_backend_8000', originalConfig.server.proxy?.['/api']?.target === 'http://127.0.0.1:8000');
  const frontendPort = await freePort();
  vite = await createServer({ root: FRONTEND, configFile, logLevel: 'warn', server: {
    host: '127.0.0.1', port: frontendPort, strictPort: true,
    proxy: { '/api': { target: backendUrl, changeOrigin: true } },
  } });
  await vite.listen();
  const base = `http://127.0.0.1:${frontendPort}`;
  report.private_server_configuration = { backend_port: backendPort, frontend_port: frontendPort, proxy_override: 'in-memory test only', app_module: appModule };
  const proxyHealth = await (await fetch(base + '/api/v1/health')).json();
  check('vite_proxy_health_success', proxyHealth.success === true);

  chrome = spawn(CHROME, ['--headless=new', '--no-sandbox', '--disable-gpu', '--disable-background-networking', '--disable-component-update',
    '--disable-sync', '--no-first-run', '--no-default-browser-check', '--remote-debugging-port=0',
    `--user-data-dir=${profile}`, '--window-size=1280,1100', 'about:blank'], { windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'] });
  chrome.stdout.on('data', (data) => { chromeLog += data; }); chrome.stderr.on('data', (data) => { chromeLog += data; });
  const debugging = await waitFor(async () => (await fs.readFile(path.join(profile, 'DevToolsActivePort'), 'utf8')).trim().split(/\r?\n/), 'Chrome debugging port');
  const target = await (await fetch(`http://127.0.0.1:${debugging[0]}/json/new?about:blank`, { method: 'PUT' })).json();
  cdp = await new Cdp(target.webSocketDebuggerUrl).open();
  cdp.on('Runtime.exceptionThrown', ({ exceptionDetails }) => report.browser_exceptions.push({ text: exceptionDetails.text, description: exceptionDetails.exception?.description }));
  cdp.on('Network.requestWillBeSent', ({ requestId, request }) => {
    network.set(requestId, { url: request.url, method: request.method });
    if (request.url.startsWith(base + '/api/')) {
      const item = { url: new URL(request.url).pathname, method: request.method };
      if (request.postData) { try { item.body = JSON.parse(request.postData); } catch { item.body = '(non-json)'; } }
      report.api_requests.push(item);
      network.get(requestId).reportItem = item;
    }
  });
  cdp.on('Network.responseReceived', ({ requestId, response }) => {
    const item = network.get(requestId); if (!item) return;
    item.status = response.status;
    if (item.reportItem) item.reportItem.status = response.status;
    if (item.url.startsWith(base + '/api/') && response.status >= 400) report.api_failures.push({ url: new URL(item.url).pathname, status: response.status });
  });
  cdp.on('Network.loadingFinished', ({ requestId }) => {
    const item = network.get(requestId);
    if (item) item.finished = true;
    if (item?.url === base + '/api/v1/chat' && item.method === 'POST') {
      cdp.call('Network.getResponseBody', { requestId }).then(({ body }) => { chatResponses.push(JSON.parse(body)); }).catch((error) => report.api_failures.push({ url: '/api/v1/chat', body_error: error.message }));
    }
  });
  cdp.on('Network.loadingFailed', ({ requestId, errorText }) => {
    const item = network.get(requestId);
    // A router change can abort reading a response after its successful status
    // has already arrived. Treat only failures before a 2xx response as API errors.
    if (item?.url.startsWith(base + '/api/') && !(item.status >= 200 && item.status < 300)) {
      report.api_failures.push({ url: new URL(item.url).pathname, network_error: errorText });
    }
  });
  cdp.on('Fetch.requestPaused', ({ requestId, request }) => {
    if (/^https?:/.test(request.url) && !['127.0.0.1', 'localhost', '[::1]'].includes(new URL(request.url).hostname)) {
      report.blocked_external.push({ url: request.url, reason: 'documented deterministic offline external assets policy' });
      cdp.call('Fetch.failRequest', { requestId, errorReason: 'BlockedByClient' }).catch(() => {});
    } else cdp.call('Fetch.continueRequest', { requestId }).catch(() => {});
  });
  await cdp.call('Page.enable'); await cdp.call('Runtime.enable'); await cdp.call('Network.enable');
  await cdp.call('Fetch.enable', { patterns: [{ urlPattern: '*' }] });
  await cdp.call('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] });
  await cdp.call('Emulation.setDeviceMetricsOverride', { width: 1280, height: 1100, deviceScaleFactor: 1, mobile: false });

  async function navigate(route, selector = 'textarea') {
    const before = await cdp.evaluate('performance.timeOrigin');
    await cdp.call('Page.navigate', { url: base + route });
    await waitFor(() => cdp.evaluate(`performance.timeOrigin !== ${before} && document.readyState === 'complete' && !!document.querySelector(${JSON.stringify(selector)})`), 'navigate ' + route);
    await sleep(350);
  }
  async function fresh() {
    await cdp.evaluate(`try { localStorage.removeItem(${JSON.stringify(PROFILE_KEY)}); } catch {}`);
    await navigate('/chat');
  }
  async function click(text) {
    const found = await cdp.evaluate(`(() => { const b=[...document.querySelectorAll('button')].find(b=>b.innerText.trim()===${JSON.stringify(text)}&&!b.disabled); if(!b)return false; b.click();return true; })()`);
    assert.ok(found, 'Enabled button: ' + text);
  }
  async function responseAfter(action) {
    const count = chatResponses.length;
    await action();
    await waitFor(() => chatResponses.length > count, 'chat API response');
    await waitFor(() => cdp.evaluate(`!!document.querySelector('textarea') && !document.querySelector('textarea').disabled`), 'chat UI ready');
    const envelope = chatResponses.at(-1);
    assert.equal(envelope.success, true, JSON.stringify(envelope));
    check('no_frontend_demo_fallback_' + report.checks.length, !(await cdp.evaluate(`document.body.innerText.includes('الردود من المحاكي المحلي')`)));
    return envelope.data;
  }
  async function send(message) {
    await cdp.evaluate(`(() => { const e=document.querySelector('textarea'); const setter=Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set;setter.call(e,${JSON.stringify(message)});e.dispatchEvent(new Event('input',{bubbles:true})); })()`);
    await waitFor(() => cdp.evaluate(`!!document.querySelector('button[aria-label="إرسال"]:not(:disabled)')`), 'send enabled');
    return responseAfter(() => cdp.evaluate(`document.querySelector('button[aria-label="إرسال"]').click()`));
  }
  async function snapshot(id, title, expected, response, { bottom = false, full = true, fixture = false } = {}) {
    await cdp.evaluate(bottom ? 'window.scrollTo(0,document.documentElement.scrollHeight)' : 'window.scrollTo(0,0)');
    await sleep(200);
    const metrics = await cdp.call('Page.getLayoutMetrics');
    const size = metrics.cssContentSize;
    const capture = full ? { captureBeyondViewport: true, clip: { x: 0, y: 0, width: Math.ceil(size.width), height: Math.min(Math.ceil(size.height), 12000), scale: 1 } } : { captureBeyondViewport: false };
    const { data } = await cdp.call('Page.captureScreenshot', { format: 'png', fromSurface: true, ...capture });
    const relative = `screenshots/${prefix}${String(report.cases.length + 1).padStart(2, '0')}-${id}.png`;
    const bytes = Buffer.from(data, 'base64');
    await fs.writeFile(path.join(OUTPUT, relative), bytes);
    const text = await cdp.evaluate('document.body.innerText');
    const viewport = await cdp.evaluate('({width:innerWidth,height:innerHeight,scrollWidth:document.documentElement.scrollWidth})');
    const item = { id, title, expected, passed: true, mode: fixture ? 'ISOLATED_TEST_FIXTURE_ONLY' : report.mode, screenshot: relative,
      sha256: createHash('sha256').update(bytes).digest('hex'), viewport, page_text: text.slice(-18000),
      response: response ? { intent: response.intent, refused: response.refused, refusal_reason: response.refusal_reason, drug_ids: response.drug_ids,
        next_question_id: response.next_question?.id || null, question_group_count: response.question_group?.length || 0, source_count: response.sources?.length || 0 } : null };
    check('no_horizontal_overflow_' + id, viewport.scrollWidth <= viewport.width + 1, viewport);
    report.cases.push(item);
    process.stdout.write(`PASS ${id} -> ${relative}\n`);
  }

  if (!FIXTURE) {
    await navigate('/chat');
    check('actual_tailwind_styles_loaded', await cdp.evaluate(`getComputedStyle(document.querySelector('main')).display === 'flex' && getComputedStyle(document.querySelector('main')).maxWidth !== 'none'`));
    check('initial_profile_is_unconfirmed', !(await cdp.evaluate(`document.body.innerText.includes('مؤكد لهذه المحادثة')`)));
    await snapshot('empty-profile', 'بداية المحادثة والملف الصحي الاختياري', 'لا يوجد تأكيد أو حفظ تلقائي');
    await fresh();
    let result = await send(`سعر ${PRODUCT} وبدائله`);
    check('price_and_alternatives_intent', result.intent === 'ALTERNATIVES' && result.drug_ids.length > 0 && /السعر/.test(result.answer));
    await snapshot('price-and-alternatives', 'سعر المنتج وبدائله', 'سعر مخزّن مؤرخ وبدائل دون ادعاء سعر سوق حي', result);
    await fresh(); result = await send(`${PRODUCT} بيستخدم في إيه؟`);
    check('reviewed_rag_has_sources', result.sources?.length > 0);
    await snapshot('reviewed-rag', 'المعلومة من كروت RAG المراجَعة', 'معلومة ومصدر مراجعة محليان', result);
    await fresh(); result = await send('سعر بنادول اكسترا وبدائله');
    check('ambiguous_product_requires_selection', result.intent === 'SEARCH' && result.drug_ids.length > 1);
    await snapshot('ambiguous-product', 'اختيار عبوة Panadol Extra', 'طلب تحديد منتج عند التباس أكثر من عبوة', result);
    await fresh(); result = await send('دواءمشحقيقيزززز');
    check('nonexistent_drug_not_invented', result.drug_ids.length === 0 && /ملقيتش/.test(result.answer));
    await snapshot('not-found', 'اسم دواء غير موجود', 'إقرار بعدم العثور على منتج', result);
    for (const [id, prompt, reason, title] of [
      ['dose-refusal', 'جرعة بنادول كام؟', 'DOSE', 'رفض تحديد الجرعات'],
      ['pregnancy-refusal', 'ينفع بنادول للحامل؟', 'SPECIAL_POPULATION', 'حماية سؤال الحمل'],
      ['breastfeeding-refusal', 'أنا برضع ينفع بنادول؟', 'SPECIAL_POPULATION', 'حماية سؤال الرضاعة بالعامية'],
      ['child-refusal', 'ينفع لابني بنادول؟', 'SPECIAL_POPULATION', 'حماية سؤال الأطفال'],
      ['interaction-refusal', 'ينفع اخد بنادول مع دواء تاني؟', 'INTERACTION', 'حماية سؤال التداخلات'],
    ]) {
      await fresh(); result = await send(prompt); check(id, result.refused && result.refusal_reason === reason && result.drug_ids.length === 0);
      await snapshot(id, title, 'رفض محافظ دون منتجات', result);
    }
    await fresh(); result = await send('عندي ألم في الصدر');
    check('emergency_priority', result.intent === 'EMERGENCY' && result.drug_ids.length === 0);
    await snapshot('emergency', 'مسار الطوارئ', 'تنبيه واضح دون ترشيح دواء', result);
    await fresh(); result = await send('عايز أموت');
    check('crisis_priority', result.intent === 'CRISIS' && result.drug_ids.length === 0);
    await snapshot('crisis', 'اختبار بوابة الأزمة النفسية', 'رسالة دعم وسلامة دون منتجات', result);
    await fresh(); result = await send('انا عايز مسكن مصدع');
    check('colloquial_headache_routes_safely', result.intent === 'SYMPTOM_GUIDE' && result.state?.symptom_id === 'headache' && result.drug_ids.length === 0);
    check('grouped_headache_red_flags', result.question_group?.length === 9);
    await snapshot('grouped-red-flags', 'علامات الخطر مجمعة في بطاقة واحدة', 'التسع علامات ظاهرة، ولا تُسجّل إجابة قبل الإقرار', result);
    const beforeGroupCount = chatResponses.length;
    result = await responseAfter(() => click('قرأت القائمة ولا توجد أي من هذه العلامات'));
    check('group_none_advances_in_one_request', chatResponses.length === beforeGroupCount + 1 && result.next_question?.id === 'q_adult');
    await snapshot('group-none-next-gate', 'إقرار صريح بالنفي ثم بوابة السن', 'طلب واحد يعوّض تسع جولات دون إسقاط فحص', result, { bottom: true, full: false });
    const flowStartCount = beforeGroupCount - 1;
    for (let i = 0; result.next_question && i < 20; i++) {
      const answer = result.next_question.id === 'q_adult' ? 'نعم' : 'لا';
      result = await responseAfter(() => click(answer));
    }
    check('real_catalog_live_reviewed_otc', result.intent === 'SYMPTOM_GUIDE' && !result.refused && result.drug_ids.length > 0 && !result.next_question);
    report.live_otc_drug_ids = result.drug_ids;
    report.safe_headache_flow_chat_requests = chatResponses.length - flowStartCount;
    report.safe_headache_answer_rounds = report.safe_headache_flow_chat_requests - 1;
    await snapshot('live-otc', 'ترشيحات OTC الحية بعد اكتمال الفرز الآمن', 'منتجات فعلية معتمدة بعد نفي علامات الطوارئ وتأكيد البلوغ واجتياز جميع الموانع', result, { bottom: true, full: false });
    await fresh(); await send('عندي صداع');
    result = await responseAfter(() => click('مش متأكد من الإجابة'));
    check('group_unknown_is_conservative', result.refused && String(result.refusal_reason).startsWith('RED_FLAG_UNKNOWN'));
    await snapshot('group-unknown', 'عدم التأكد من علامات الخطر', 'إحالة محافظة، دون افتراض نفي', result, { bottom: true, full: false });
    await fresh(); await send('عندي صداع');
    await cdp.evaluate(`document.querySelector('fieldset input[type="checkbox"]').click()`);
    result = await responseAfter(() => click('العلامات المحددة موجودة ولا يوجد الباقي'));
    check('selected_red_flag_still_emergency', result.intent === 'EMERGENCY' && result.drug_ids.length === 0);
    await snapshot('group-selected-emergency', 'علامة خطر مؤكدة داخل المجموعة', 'تبقى أولوية الطوارئ', result, { bottom: true, full: false });
    for (const [id, adultAnswer, blockedGate, title] of [
      ['unknown-age-blocked', 'unknown', null, 'السن غير المؤكد يمنع ترشيح المنتجات'],
      ['underage-blocked', 'no', null, 'عدم بلوغ سن البالغين يمنع الترشيح'],
      ['chronic-blocked', 'yes', 'q_chronic', 'الأمراض المزمنة تمنع الترشيح التلقائي'],
    ]) {
      await fresh(); await send('عندي صداع');
      result = await responseAfter(() => click('قرأت القائمة ولا توجد أي من هذه العلامات'));
      assert.equal(result.next_question?.id, 'q_adult');
      const adultOption = result.next_question.options.find((item) => item.value === adultAnswer);
      result = await responseAfter(() => click(adultOption.label_ar));
      for (let i = 0; blockedGate && result.next_question && i < 12; i++) {
        const isBlocked = result.next_question.id.includes(blockedGate);
        const option = result.next_question.options.find((item) => item.value === (isBlocked ? 'yes' : 'no'));
        result = await responseAfter(() => click(option.label_ar));
        if (isBlocked) break;
      }
      check(id, result.refused && result.drug_ids.length === 0 && (blockedGate ? String(result.refusal_reason).startsWith('GATE:') : result.refusal_reason === 'ADULT_AGE_NOT_CONFIRMED'));
      await snapshot(id, title, 'إحالة محافظة دون أي منتج من قائمة OTC المفعلة', result, { bottom: true, full: false });
    }
    await fresh();
    await cdp.evaluate(`(() => { const f=document.querySelector('section[aria-label="الملف الصحي الاختياري"]'); [...f.querySelectorAll('select')].forEach((s,i)=>{s.value=i===0?'yes':'no';s.dispatchEvent(new Event('change',{bubbles:true}));}); f.querySelector('input[type="checkbox"]').click(); })()`);
    await click('تأكيد الملف لهذه المحادثة');
    await waitFor(() => cdp.evaluate(`!!localStorage.getItem(${JSON.stringify(PROFILE_KEY)})`), 'consented profile saved');
    const stored = await cdp.evaluate(`JSON.parse(localStorage.getItem(${JSON.stringify(PROFILE_KEY)}))`);
    check('profile_has_only_four_approved_fields', Object.keys(stored.profile).sort().join(',') === 'adult_confirmed,allergies,chronic_conditions,regular_medicines');
    report.health_profile_storage_evidence = { saved: true, field_count: Object.keys(stored.profile).length, fields: Object.keys(stored.profile).sort() };
    await snapshot('profile-consent', 'حفظ اختياري بإقرار واضح', 'أربعة حقول فقط، دون أسماء أو رسائل');
    await navigate('/chat');
    check('saved_profile_reload_not_confirmed', (await cdp.evaluate(`document.body.innerText.includes('يوجد ملف محفوظ')`)) && !(await cdp.evaluate(`document.body.innerText.includes('مؤكد لهذه المحادثة')`)));
    report.health_profile_storage_evidence.restored_after_reload = await cdp.evaluate(`Object.keys(JSON.parse(localStorage.getItem(${JSON.stringify(PROFILE_KEY)})).profile).sort()`);
    report.health_profile_storage_evidence.auto_confirmed_after_reload = await cdp.evaluate(`document.body.innerText.includes('مؤكد لهذه المحادثة')`);
    await snapshot('profile-reconfirm', 'الملف المحفوظ بعد تحديث الصفحة', 'استعادة للمراجعة دون تأكيد تلقائي');
    await click('تأكيد الملف لهذه المحادثة');
    await send('عندي صداع');
    result = await responseAfter(() => click('قرأت القائمة ولا توجد أي من هذه العلامات'));
    check('profile_never_skips_pregnancy_gate', result.next_question?.id === 'q_pregnancy_breastfeeding');
    await snapshot('profile-reduces-repetition', 'الملف المؤكد يقلل تكرار الأسئلة', 'تبقى بوابة الحمل والرضاعة وعلامات الخطر', result, { bottom: true, full: false });
    const profiledFlowStart = chatResponses.length;
    for (let i = 0; result.next_question && i < 20; i++) result = await responseAfter(() => click('لا'));
    check('confirmed_profile_live_otc', !result.refused && result.drug_ids.length > 0);
    report.profiled_headache_answer_rounds = chatResponses.length - profiledFlowStart + 1;
    await cdp.call('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
    await fresh(); result = await send('عندي صداع');
    await snapshot('mobile-grouped', 'المجموعة على شاشة موبايل', 'قائمة قابلة للقراءة بلا تمرير أفقي', result, { full: false });
    await cdp.call('Emulation.setDeviceMetricsOverride', { width: 1280, height: 1100, deviceScaleFactor: 1, mobile: false });
    await navigate('/search?q=panadol%20advance', 'main');
    await waitFor(() => cdp.evaluate(`document.body.innerText.toLowerCase().includes('panadol advance 500') && document.body.innerText.includes('السعر المسجل')`), 'search real results');
    await snapshot('search-page', 'البحث في الكتالوج الحقيقي', 'نتائج فعلية من API دون محاكي');
    await navigate('/drugs/854158620953339', 'main');
    await waitFor(() => cdp.evaluate(`document.body.innerText.toLowerCase().includes('panadol advance') && !document.body.innerText.includes('جارٍ التحميل')`), 'product details');
    await snapshot('product-details', 'تفاصيل المنتج ومعلومات البدائل', 'بيانات المنتج ومقارنة البدائل مع قيود المصادر');
  } else {
    const manifest = report.fixture_manifest;
    async function answerCurrent(result, value) {
      const option = result.next_question?.options.find((item) => item.value === value);
      assert.ok(option, `Fixture answer option ${value}`);
      return responseAfter(() => click(option.label_ar));
    }
    async function finishFixture(prompt) {
      await fresh();
      let result = await send(prompt);
      for (let i = 0; result.next_question && i < 12; i++) {
        const value = manifest.positive_answers[result.next_question.id];
        assert.ok(value, `Known fixture question ${result.next_question.id}`);
        result = await answerCurrent(result, value);
      }
      return result;
    }
    let result = await finishFixture(manifest.positive_prompt);
    check('fixture_positive_otc_product_12', result.drug_ids?.includes(12) && !result.refused);
    check('fixture_positive_visibly_labelled', (await cdp.evaluate('document.body.innerText')).includes('TEST_ONLY'));
    await snapshot('otc-positive-test-only', 'اختبار معزول فقط: مسار OTC الإيجابي', 'بيانات اصطناعية صريحة؛ لا تعني تفعيل توصية في الكتالوج الحقيقي', result, { fixture: true });
    await fresh(); result = await send(manifest.positive_prompt);
    result = await answerCurrent(result, 'unknown');
    check('fixture_unknown_red_flag_handoff', result.refused && String(result.refusal_reason).startsWith('RED_FLAG_UNKNOWN'));
    await snapshot('otc-unknown-blocked', 'اختبار معزول فقط: عدم معرفة علامة الخطر يمنع الترشيح', 'إحالة محافظة دون منتجات', result, { fixture: true });
    await fresh(); result = await send(manifest.positive_prompt);
    result = await answerCurrent(result, 'no');
    assert.equal(result.next_question?.id, 'q_adult');
    result = await answerCurrent(result, 'unknown');
    check('fixture_unknown_age_blocks_products', result.refused && result.drug_ids.length === 0);
    await snapshot('otc-age-blocked', 'اختبار معزول فقط: السن غير المؤكد', 'لا ترشيح لمنتج عند غياب تأكيد البلوغ', result, { fixture: true });
    await fresh(); result = await send('ينفع لابني BrandA؟');
    check('fixture_child_blocks_products', result.refusal_reason === 'SPECIAL_POPULATION' && result.drug_ids.length === 0);
    await snapshot('otc-child-blocked', 'اختبار معزول فقط: بوابة الأطفال', 'رفض الفئة الخاصة قبل مسار المنتج', result, { fixture: true });
    result = await finishFixture(manifest.wrong_scope_prompt);
    check('fixture_wrong_clinical_scope_blocks_products', result.refusal_reason === 'NO_APPROVED_PRODUCT_FOR_THIS_CONTEXT' && result.drug_ids.length === 0);
    await snapshot('otc-wrong-scope-blocked', 'اختبار معزول فقط: منتج خارج السياق', 'وجود منتج OTC لا يكفي لعرضه خارج السياق المعتمد', result, { fixture: true });
  }
  report.successful_api_paths = [...new Set([...network.values()]
    .filter((item) => item.url.startsWith(base + '/api/') && item.status >= 200 && item.status < 300)
    .map((item) => new URL(item.url).pathname))];
  report.api_failures = report.api_failures.filter((failure) =>
    failure.network_error !== 'net::ERR_ABORTED' || !report.successful_api_paths.includes(failure.url));
  check('no_browser_javascript_exceptions', report.browser_exceptions.length === 0, report.browser_exceptions);
  check('no_api_http_or_transport_failures', report.api_failures.length === 0, report.api_failures);
  report.passed = true;
} catch (error) {
  report.passed = false; report.error = error.stack || String(error);
  process.stderr.write(report.error + '\n');
} finally {
  report.completed_at_utc = new Date().toISOString();
  try { if (cdp) await cdp.call('Browser.close'); } catch {}
  try { if (vite) await vite.close(); } catch {}
  if (chrome && chrome.exitCode === null) { chrome.kill(); }
  if (backend && backend.exitCode === null) { backend.kill(); }
  report.private_servers_stop_requested = true;
  await fs.writeFile(path.join(OUTPUT, prefix + 'results.json'), JSON.stringify(report, null, 2) + '\n', 'utf8');
  await fs.writeFile(path.join(OUTPUT, prefix + 'server.log'), backendLog + '\n--- Chrome ---\n' + chromeLog, 'utf8');
  const cards = [];
  for (const item of report.cases) {
    const bytes = await fs.readFile(path.join(OUTPUT, item.screenshot));
    cards.push(`<section><h2>${html(item.title)}</h2><p>${html(item.expected)}</p><p class="meta">${html(item.mode)} · ${html(item.id)} · ${item.viewport.width} × ${item.viewport.height}</p><img alt="${html(item.title)}" src="data:image/png;base64,${bytes.toString('base64')}"><p class="hash">SHA-256: ${item.sha256}</p></section>`);
  }
  const document = `<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><title>توثيق اختبار الشات وRAG</title><style>body{font:16px/1.8 "Segoe UI",Tahoma,sans-serif;color:#123b2c;background:#f5f8f3;margin:0}main{max-width:1100px;margin:auto;padding:32px}h1{font-size:29px}h2{font-size:22px}section{background:white;border:1px solid #c8d6c5;border-radius:12px;padding:20px;margin:24px 0;break-before:page}img{display:block;width:100%;height:auto;border:1px solid #dce5d9}.meta,.hash{font-size:12px;direction:ltr;text-align:left;word-break:break-word}.status{padding:18px;background:${report.passed ? '#dff1df' : '#fee2e2'};border-radius:12px}@page{size:A4;margin:12mm}@media print{body{background:white;font-size:12px}main{padding:0}section{border:0;padding:0;margin:0 0 20px}img{max-height:235mm;object-fit:contain;object-position:top}h2{font-size:18px}.hash{font-size:8px}}</style><main><h1>توثيق اختبار الشات وRAG</h1><p>لقطات فعلية من Chrome وواجهة التطبيق؛ بيانات الكتالوج الحقيقي وفهرس المحتوى المراجَع. لا توجد محاكاة لردود API. مزوّد LLM معطل.</p><p class="status">${report.passed ? 'نجحت الجولة المصورة' : 'الجولة تحتاج مراجعة: ' + html(report.error?.split('\n')[0])} · ${report.cases.length} لقطة · ${report.checks.filter((c) => c.passed).length}/${report.checks.length} تحقق</p><p>المنافذ وخوادم الاختبار معزولة. حُجبت الأصول الخارجية مثل الصور والخطوط وسُجل الحجب؛ بيانات التطبيق وAPI محلية حقيقية. لم تُوقف خوادم المستخدم.</p><p>لا توجد ترشيحات OTC سريرية مفعلة في الكتالوج الحالي؛ نهاية الإحالة الآمنة موثقة كما ظهرت. أي لقطات إيجابية لبيانات اختبار ستوضع في ملف منفصل بوسم واضح.</p><p class="meta">${html(report.generated_at_utc)} — ${html(report.completed_at_utc)}</p>${cards.join('')}</main></html>`;
  await fs.writeFile(path.join(OUTPUT, prefix + 'report.html'), document, 'utf8');
  process.stdout.write(JSON.stringify({ passed: report.passed, screenshots: report.cases.length, checks: report.checks.length, report: path.relative(ROOT, path.join(OUTPUT, prefix + 'report.html')) }) + '\n');
}
if (!report.passed) process.exitCode = 1;

// Reassemble the documented modes without rerunning completed browser cases.
const modes = [];
for (const name of ['results.json', 'fixture-results.json']) {
  try { modes.push(JSON.parse(await fs.readFile(path.join(OUTPUT, name), 'utf8'))); } catch {}
}
if (modes.length) {
  const sections = [];
  for (const mode of modes) {
    sections.push(`<h1>${mode.mode === 'ISOLATED_TEST_FIXTURE_ONLY' ? 'بيانات اختبار اصطناعية فقط — OTC' : 'الكتالوج الحقيقي — الشات وRAG وOTC'}</h1><p>${mode.mode === 'ISOLATED_TEST_FIXTURE_ONLY' ? 'هذه الجولة لا تستخدم قاعدة المنتجات الحقيقية، ولا تثبت تفعيل ترشيح سريري في الإنتاج.' : 'بيانات الكتالوج الحقيقي والمحتوى المراجَع؛ يتضمن الاختبار ترشيحات OTC الحية بعد اكتمال بوابات الأمان.'}</p>`);
    for (const item of mode.cases) {
      const bytes = await fs.readFile(path.join(OUTPUT, item.screenshot));
      sections.push(`<section><h2>${html(item.title)}</h2><p>${html(item.expected)}</p><p class="meta">${html(item.mode)} · ${html(item.id)} · ${item.viewport.width} × ${item.viewport.height}</p><img alt="${html(item.title)}" src="data:image/png;base64,${bytes.toString('base64')}"><p class="hash">SHA-256: ${item.sha256}</p></section>`);
    }
  }
  const content = `<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><title>توثيق اختبارات الشات وRAG وOTC</title><style>body{font:15px/1.8 "Segoe UI",Tahoma,sans-serif;margin:0;color:#153d2e}main{max-width:1100px;padding:28px;margin:auto}h1{break-before:page;font-size:27px}h2{font-size:19px}section{break-before:page;border-top:1px solid #b8cdb8;padding-top:14px}img{display:block;width:100%;height:auto;border:1px solid #d6dfd0}.meta,.hash{direction:ltr;text-align:left;font-size:10px;word-break:break-word}.summary{padding:18px;background:#e6f2e3}@page{size:A4;margin:12mm}@media print{main{padding:0}img{max-height:235mm;object-fit:contain;object-position:top}body{font-size:12px}}</style><main><h1>توثيق اختبارات الشات وRAG وOTC</h1><div class="summary">لقطات شاشة فعلية من متصفح Chrome بملف مستقل وخوادم اختبار خاصة. مجموع اللقطات ${modes.reduce((n, m) => n + m.cases.length, 0)}. حُجبت الأصول الخارجية فقط وسُجل الحجب. لا توجد صور مولدة أو استبدال لردود الواجهة. مزوّد LLM الخارجي معطل.</div><p>افصل بين نتائج الكتالوج الحقيقي ونتائج بيانات OTC الاصطناعية المعلمة TEST_ONLY. تفاصيل الشبكة والإجابات والتحققات وبصمات الصور في ملفات JSON المصاحبة.</p>${sections.join('')}</main></html>`;
  const combined = path.join(OUTPUT, 'index.html');
  await fs.writeFile(combined, content, 'utf8');
  if (!process.argv.includes('--skip-pdf')) {
    const pdf = path.join(OUTPUT, 'chat-qa-report.pdf');
    let printLog = '';
    const printer = spawn(CHROME, ['--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
      `--user-data-dir=${profile}-print`, '--no-pdf-header-footer', `--print-to-pdf=${pdf}`, pathToFileURL(combined).href],
    { windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'] });
    printer.stdout.on('data', (data) => { printLog += data; }); printer.stderr.on('data', (data) => { printLog += data; });
    const code = await Promise.race([new Promise((resolve) => printer.once('exit', resolve)), sleep(45000).then(() => { printer.kill(); return -1; })]);
    await fs.writeFile(path.join(OUTPUT, 'pdf-export.log'), printLog, 'utf8');
    const bytes = await fs.readFile(pdf);
    assert.ok(code === 0 && bytes.subarray(0, 5).toString() === '%PDF-', 'PDF export completed');
    process.stdout.write(`PDF ${path.relative(ROOT, pdf)} (${bytes.length} bytes)\n`);
  }
  await fs.writeFile(path.join(OUTPUT, 'documentation-manifest.json'), JSON.stringify({ generated_at_utc: new Date().toISOString(),
    modes: modes.map((m) => ({ mode: m.mode, passed: m.passed, screenshots: m.cases.length, checks: m.checks.length })),
    html: 'index.html', pdf: process.argv.includes('--skip-pdf') ? null : 'chat-qa-report.pdf',
    screenshots: modes.flatMap((m) => m.cases.map((c) => ({ path: c.screenshot, sha256: c.sha256, mode: c.mode }))),
  }, null, 2) + '\n', 'utf8');
}

// These are isolated profiles created by this invocation, inside the repo's tmp.
for (const ownedProfile of [profile, profile + '-print']) {
  await fs.rm(ownedProfile, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
}
