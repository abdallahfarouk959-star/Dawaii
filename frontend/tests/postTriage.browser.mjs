/** Real ChatProvider regression, using Chrome CDP and private Vite/Uvicorn servers.
 * From the repository root: node frontend/tests/postTriage.browser.mjs
 * Requires the existing local catalog, RAG DB, Python venv, and Chrome; no mocks.
 * Optional overrides: CHAT_QA_CHROME, CHAT_QA_OUTPUT.
 */
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import fs from "node:fs/promises";
import net from "node:net";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const FRONTEND = path.join(ROOT, "frontend");
const OUTPUT = path.resolve(ROOT, process.env.CHAT_QA_OUTPUT || "tmp/post-triage-browser");
const CHROME = process.env.CHAT_QA_CHROME || "C:/Program Files/Google/Chrome/Application/chrome.exe";
const PYTHON = path.join(ROOT, process.platform === "win32" ? ".venv/Scripts/python.exe" : ".venv/bin/python");
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
async function waitFor(probe, label) {
  const until = Date.now() + 40000;
  while (Date.now() < until) {
    if (await probe()) return;
    await sleep(100);
  }
  throw new Error("Timeout: " + label);
}
async function freePort() {
  const server = net.createServer();
  await new Promise((resolve, reject) => { server.once("error", reject); server.listen(0, "127.0.0.1", resolve); });
  const port = server.address().port;
  await new Promise((resolve) => server.close(resolve));
  return port;
}
class Cdp {
  constructor(url) { this.socket = new WebSocket(url); this.id = 0; this.pending = new Map(); this.listeners = new Map(); }
  async open() {
    await new Promise((resolve, reject) => { this.socket.addEventListener("open", resolve, { once: true }); this.socket.addEventListener("error", reject, { once: true }); });
    this.socket.addEventListener("message", (event) => {
      const item = JSON.parse(String(event.data));
      if (item.id) {
        const pending = this.pending.get(item.id);
        if (!pending) return;
        this.pending.delete(item.id); clearTimeout(pending.timer);
        if (item.error) pending.reject(new Error(JSON.stringify(item.error))); else pending.resolve(item.result);
      } else for (const listener of this.listeners.get(item.method) || []) listener(item.params);
    });
    return this;
  }
  on(method, listener) { this.listeners.set(method, [...(this.listeners.get(method) || []), listener]); }
  call(method, params = {}) {
    const id = ++this.id;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => { this.pending.delete(id); reject(new Error("CDP timeout: " + method)); }, 30000);
      this.pending.set(id, { resolve, reject, timer });
      this.socket.send(JSON.stringify({ id, method, params }));
    });
  }
  async evaluate(expression) {
    const result = await this.call("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
    if (result.exceptionDetails) throw new Error(JSON.stringify(result.exceptionDetails));
    return result.result.value;
  }
}

await fs.mkdir(OUTPUT, { recursive: true });
const profile = await fs.mkdtemp(path.join(OUTPUT, "chrome-"));
const report = { generated_at_utc: new Date().toISOString(), real_catalog_and_rag: true, mocked_api_requests: false,
  requests: [], responses: [], checks: [], browser_errors: [] };
let backend, chrome, vite, cdp;
let serverLog = "";
function check(name, value) { report.checks.push({ name, passed: Boolean(value) }); assert.ok(value, name); }
try {
  const port = await freePort();
  const backendUrl = `http://127.0.0.1:${port}`;
  backend = spawn(PYTHON, ["-B", "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", String(port), "--no-access-log"], {
    cwd: path.join(ROOT, "backend"), windowsHide: true, stdio: ["ignore", "pipe", "pipe"], env: {
      ...process.env, PYTHONDONTWRITEBYTECODE: "1", DAWAI_ENV: "development", DAWAI_LLM_ENABLED: "false", DAWAI_LLM_API_KEY: "",
      DAWAI_DATABASE_URL: "sqlite:///" + path.join(ROOT, "data/dawai.db").replaceAll("\\", "/"),
      DAWAI_RAG_DB_PATH: path.join(ROOT, "backend/rag.db"), DAWAI_RAG_ENABLED: "true", DAWAI_RAG_EMBEDDER: "hash",
      DAWAI_VISION_API_URL: "", DAWAI_VISION_API_TOKEN: "", DAWAI_ALLOW_UNREVIEWED_RULES: "false",
      DAWAI_RATE_LIMIT_PER_MINUTE: "1000", DAWAI_RATE_LIMIT_EXPENSIVE_PER_MINUTE: "100",
    },
  });
  backend.stdout.on("data", (data) => { serverLog += data; });
  backend.stderr.on("data", (data) => { serverLog += data; });
  await waitFor(async () => {
    if (backend.exitCode !== null) throw new Error("Backend exited: " + serverLog);
    try { return (await fetch(backendUrl + "/api/v1/health")).ok; } catch { return false; }
  }, "backend health");
  const { createServer } = await import(pathToFileURL(path.join(FRONTEND, "node_modules/vite/dist/node/index.js")).href);
  process.chdir(FRONTEND);
  vite = await createServer({ root: FRONTEND, configFile: path.join(FRONTEND, "vite.config.ts"), logLevel: "warn", server: {
    host: "127.0.0.1", port: await freePort(), strictPort: true, proxy: { "/api": { target: backendUrl, changeOrigin: true } },
  } });
  await vite.listen();
  const base = `http://127.0.0.1:${vite.httpServer.address().port}`;
  chrome = spawn(CHROME, ["--headless=new", "--no-sandbox", "--disable-gpu", "--disable-background-networking", "--no-first-run",
    "--no-default-browser-check", "--remote-debugging-port=0", `--user-data-dir=${profile}`, "--window-size=1280,1100", "about:blank"],
  { windowsHide: true, stdio: ["ignore", "ignore", "pipe"] });
  chrome.stderr.on("data", (data) => { serverLog += data; });
  let debug;
  await waitFor(async () => { try { debug = (await fs.readFile(path.join(profile, "DevToolsActivePort"), "utf8")).trim().split(/\r?\n/)[0]; return debug; } catch { return false; } }, "Chrome CDP");
  const target = await (await fetch(`http://127.0.0.1:${debug}/json/new?about:blank`, { method: "PUT" })).json();
  cdp = await new Cdp(target.webSocketDebuggerUrl).open();
  const pendingChat = new Map();
  cdp.on("Runtime.exceptionThrown", (event) => report.browser_errors.push(event.exceptionDetails));
  cdp.on("Network.requestWillBeSent", ({ requestId, request }) => {
    if (request.url === base + "/api/v1/chat" && request.method === "POST") {
      const payload = JSON.parse(request.postData);
      report.requests.push(payload); pendingChat.set(requestId, report.requests.length - 1);
    }
  });
  cdp.on("Network.loadingFinished", ({ requestId }) => {
    if (!pendingChat.has(requestId)) return;
    const requestIndex = pendingChat.get(requestId); pendingChat.delete(requestId);
    cdp.call("Network.getResponseBody", { requestId }).then(({ body }) => {
      report.responses.push({ request_index: requestIndex, ...JSON.parse(body) });
    }).catch((error) => report.browser_errors.push({ response_error: error.message }));
  });
  cdp.on("Fetch.requestPaused", ({ requestId, request }) => {
    const remote = /^https?:/.test(request.url) && !["127.0.0.1", "localhost"].includes(new URL(request.url).hostname);
    cdp.call(remote ? "Fetch.failRequest" : "Fetch.continueRequest", remote ? { requestId, errorReason: "BlockedByClient" } : { requestId }).catch(() => {});
  });
  await cdp.call("Runtime.enable"); await cdp.call("Network.enable"); await cdp.call("Page.enable");
  await cdp.call("Fetch.enable", { patterns: [{ urlPattern: "*" }] });
  await cdp.call("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "reduce" }] });
  async function fresh() {
    const before = await cdp.evaluate("performance.timeOrigin");
    await cdp.call("Page.navigate", { url: base + "/chat" });
    await waitFor(() => cdp.evaluate(`performance.timeOrigin !== ${before} && !!document.querySelector('textarea')`), "chat page");
  }
  async function click(label) {
    await waitFor(() => cdp.evaluate(`(() => { const b=[...document.querySelectorAll('button')].find(b=>b.innerText.trim()===${JSON.stringify(label)}&&!b.disabled);if(!b)return false;b.click();return true;})()`), "Enabled button: " + label);
  }
  async function responseAfter(action) {
    const count = report.responses.length;
    await action();
    await waitFor(() => report.responses.length > count, "chat response");
    await waitFor(() => cdp.evaluate("!!document.querySelector('textarea') && !document.querySelector('textarea').disabled"), "rendered response");
    const envelope = report.responses.at(-1);
    assert.equal(envelope.success, true, JSON.stringify(envelope));
    const visibleText = envelope.data.next_question?.text_ar || envelope.data.answer;
    if (visibleText) await waitFor(() => cdp.evaluate(`document.body.textContent.includes(${JSON.stringify(visibleText)})`), "response text rendered");
    return envelope.data;
  }
  async function send(message) {
    await cdp.evaluate(`(() => {const e=document.querySelector('textarea');Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set.call(e,${JSON.stringify(message)});e.dispatchEvent(new Event('input',{bubbles:true}));})()`);
    await waitFor(() => cdp.evaluate(`!!document.querySelector('button[aria-label="إرسال"]:not(:disabled)')`), "send enabled");
    return responseAfter(() => cdp.evaluate(`document.querySelector('button[aria-label="إرسال"]').click()`));
  }
  async function finishHeadache() {
    let result = await send("أنا عايز مسكن مصدع");
    check("headache_starts_with_empty_answers", result.state?.symptom_id === "headache" && Object.keys(result.state.answers).length === 0);
    for (let i = 0; result.next_question && i < 50; i++) {
      const label = result.question_group?.length > 1 ? "قرأت القائمة ولا توجد أي من هذه العلامات" :
        result.next_question.options.find((option) => option.value === (result.next_question.id === "q_adult" ? "yes" : "no")).label_ar;
      result = await responseAfter(() => click(label));
    }
    check("headache_completed_with_multiple_products", result.next_question === null && !result.refused && result.drug_ids.length > 1);
    check("recommendation_is_real_panadol", result.answer.toLowerCase().includes("panadol advance"));
    return result;
  }
  function checkClearedRequest(label) {
    const req = report.requests.at(-1);
    check(label + "_state_cleared", req.state === null);
    check(label + "_context_has_only_product_ids", Array.isArray(req.recommended_drug_ids) && req.recommended_drug_ids.length > 1 &&
      !Object.hasOwn(req, "answers") && !Object.hasOwn(req, "symptom_id"));
  }
  async function screenshot(name) {
    await cdp.evaluate(`(() => { const group=[...document.querySelectorAll('fieldset:not([disabled])')].find(f=>f.querySelector('legend')?.textContent.includes('فحص علامات الخطر')); const answer=[...document.querySelectorAll('p.whitespace-pre-line')].at(-1); (group || answer)?.scrollIntoView({block:'center',behavior:'instant'}); })()`);
    await sleep(150);
    const { data } = await cdp.call("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
    await fs.writeFile(path.join(OUTPUT, name + ".png"), Buffer.from(data, "base64"));
  }

  await fresh();
  const outcome = await finishHeadache();
  await screenshot("headache-outcome");
  let response = await send("الأعراض الجانبية لـ ibuprofen");
  checkClearedRequest("named_followup");
  check("ibuprofen_uses_reviewed_rag", response.intent === "DRUG_INFO" && response.sources.length > 0 &&
    response.answer.includes("ibuprofen") && response.answer.includes("حرقان أو ألم في المعدة وغثيان وعسر هضم"));
  check("ibuprofen_never_repeats_recommendation", response.state === null && !response.answer.includes("منتجات متاحة بدون روشتة"));
  await screenshot("ibuprofen-side-effects");
  response = await send("طب وعندي حموضة دلوقتي");
  check("reflux_request_cleared", report.requests.at(-1).state === null);
  check("reflux_starts_fresh_screening", response.intent === "SYMPTOM_GUIDE" && response.next_question !== null &&
    response.state?.symptom_id === "reflux" && Object.keys(response.state.answers).length === 0 && response.drug_ids.length === 0);
  await screenshot("fresh-reflux");

  // A second conversation exercises the ambiguous-pronoun branch in the UI.
  await fresh();
  await finishHeadache();
  response = await send("طيب إيه هي الأعراض الجانبية بتاعته؟");
  checkClearedRequest("pronoun_followup");
  check("multiple_products_require_drug_name", response.intent === "SEARCH" && response.state === null &&
    response.drug_ids.length === 0 && response.sources.length === 0 && response.answer.includes("اسم الدواء"));
  await screenshot("ambiguous-pronoun");
  response = await send("الأعراض الجانبية لـ ibuprofen");
  check("name_after_clarification_reaches_rag", response.intent === "DRUG_INFO" && response.sources.length > 0 && response.answer.includes("ibuprofen"));

  // Exercise an old client directly against the same real local backend.
  const legacy = await (await fetch(backendUrl + "/api/v1/chat", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message: "طب وعندي حموضة دلوقتي", state: outcome.state }) })).json();
  check("legacy_completed_state_resets", legacy.success && legacy.data.state?.symptom_id === "reflux" &&
    Object.keys(legacy.data.state.answers).length === 0 && legacy.data.drug_ids.length === 0);
  check("no_browser_exceptions", report.browser_errors.length === 0);
  report.passed = true;
} catch (error) {
  report.passed = false; report.error = error.stack || String(error);
  process.stderr.write(report.error + "\n");
} finally {
  report.completed_at_utc = new Date().toISOString();
  try { if (cdp) await cdp.call("Browser.close"); } catch {}
  try { if (vite) await vite.close(); } catch {}
  if (chrome && chrome.exitCode === null) chrome.kill();
  if (backend && backend.exitCode === null) backend.kill();
  await fs.writeFile(path.join(OUTPUT, "results.json"), JSON.stringify(report, null, 2) + "\n");
  await fs.writeFile(path.join(OUTPUT, "server.log"), serverLog);
}
process.stdout.write(JSON.stringify({ passed: report.passed, checks: report.checks.length, browser_chat_requests: report.requests.length,
  report: path.join(OUTPUT, "results.json") }) + "\n");
if (!report.passed) process.exitCode = 1;
