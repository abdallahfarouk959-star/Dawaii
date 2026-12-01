import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";
import ts from "typescript";

const source = readFileSync(new URL("../src/services/dawaiApi.ts", import.meta.url), "utf8");
let assertions = 0;

function api(fetcher, env = {}, accelerateTimers = false) {
  const compiled = ts.transpileModule(source.replaceAll("import.meta.env", JSON.stringify(env)), {
    compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS },
  }).outputText;
  const exports = {};
  vm.runInNewContext(compiled, {
    exports,
    fetch: fetcher,
    AbortController,
    DOMException,
    Headers,
    URLSearchParams,
    FormData,
    setTimeout: accelerateTimers ? (callback) => setTimeout(callback, 1) : setTimeout,
    clearTimeout,
  });
  return exports;
}

function ok(data) {
  return new Response(JSON.stringify({ success: true, data }), { status: 200 });
}

async function check(name, run) {
  await run();
  assertions += 1;
  process.stdout.write(`PASS ${name}\n`);
}

await check("primary API variable and trailing slashes", async () => {
  let requested;
  const client = api(async (url) => { requested = url; return ok({ items: [] }); }, {
    VITE_API_BASE_URL: " https://primary.example/api/v1/// ",
    VITE_API_BASEURL: "https://legacy.example/api/v1/",
  });
  await client.searchDrugs("دواء");
  assert.equal(requested, "https://primary.example/api/v1/drugs/search?q=%D8%AF%D9%88%D8%A7%D8%A1&limit=10");
});

await check("legacy API variable and blank primary", async () => {
  let requested;
  const client = api(async (url) => { requested = url; return ok({}); }, {
    VITE_API_BASE_URL: " ", VITE_API_BASEURL: " https://legacy.example/api/v1/ ",
  });
  await client.getProduct(1);
  assert.equal(requested, "https://legacy.example/api/v1/drugs/1");
});

await check("missing API variables default to HTTPS Azure", async () => {
  let requested;
  const client = api(async (url) => { requested = url; return ok({}); });
  await client.getProduct(1);
  assert.equal(requested, "https://dawai-api.azurewebsites.net/api/v1/drugs/1");
});

await check("barcode URL is encoded", async () => {
  let requested;
  const client = api(async (url) => { requested = url; return ok({}); });
  await client.getDrugByBarcode("123/456?test");
  assert.ok(requested.endsWith("/drugs/by-barcode/123%2F456%3Ftest"));
});

for (const status of [404, 422, 429, 501, 503]) {
  await check(`HTTP ${status} errors are Arabic and keep status`, async () => {
    const client = api(async () => new Response(JSON.stringify({
      success: false, error: { code: "UPSTREAM_ERROR", message: "Internal English message", details: [] },
    }), { status }));
    await assert.rejects(client.searchDrugs("test"), (error) => {
      assert.equal(error.statusCode, status);
      assert.match(error.message, /[\u0600-\u06ff]/);
      assert.doesNotMatch(error.message, /Internal English/);
      return true;
    });
  });
}

await check("plain-text HTTP errors remain recoverable", async () => {
  const client = api(async () => new Response("upstream unavailable", { status: 503 }));
  await assert.rejects(client.searchDrugs("test"), (error) => error.statusCode === 503 && error.retryable);
});

await check("network errors use Arabic without raw exception", async () => {
  const client = api(async () => { throw new TypeError("sensitive upstream hostname"); });
  await assert.rejects(client.searchDrugs("test"), (error) => {
    assert.equal(error.code, "NETWORK_ERROR");
    assert.match(error.message, /[\u0600-\u06ff]/);
    assert.doesNotMatch(error.message, /sensitive/);
    return true;
  });
});

await check("malformed response and null payload do not masquerade as success", async () => {
  for (const response of [new Response("not json"), ok(null), new Response(JSON.stringify({ data: {} }))]) {
    const client = api(async () => response);
    await assert.rejects(client.searchDrugs("test"), (error) => error.code === "INVALID_RESPONSE");
  }
});

await check("caller cancellation stays distinct from transport failure", async () => {
  let calls = 0;
  const client = api(async () => { calls += 1; return ok({}); });
  const controller = new AbortController();
  controller.abort();
  await assert.rejects(client.searchDrugs("test", 10, controller.signal), (error) => error.name === "AbortError");
  assert.equal(calls, 0);
});

await check("timeout works without AbortSignal.any or AbortSignal.timeout", async () => {
  const client = api(async (_, init) => new Promise((_, reject) => {
    init.signal.addEventListener("abort", () => reject(new DOMException("timeout", "AbortError")), { once: true });
  }), {}, true);
  await assert.rejects(client.searchDrugs("test"), (error) => error.code === "TIMEOUT" && error.retryable);
});

await check("timeout also covers stalled JSON body", async () => {
  const client = api(async (_, init) => ({
    status: 200,
    ok: true,
    json: () => new Promise((_, reject) => {
      init.signal.addEventListener("abort", () => reject(new DOMException("timeout", "AbortError")), { once: true });
    }),
  }), {}, true);
  await assert.rejects(client.searchDrugs("test"), (error) => error.code === "TIMEOUT");
});

for (const status of [501, 503]) {
  await check(`chat HTTP ${status} uses explicit limited fallback`, async () => {
    const client = api(async () => new Response("unavailable", { status }));
    const result = await client.sendChatMessage({ message: "test", state: null });
    assert.equal(client.isDemoMode(), true);
    assert.match(result.answer, /[\u0600-\u06ff]/);
    assert.equal(result.drug_ids.length, 0);
    assert.match(result.disclaimer.message_ar, /الطبيب/);
  });
}

await check("invalid drug IDs fail locally", async () => {
  let requests = 0;
  const client = api(async () => { requests += 1; return ok({}); });
  for (const id of [0, -1, 1.5, NaN, Number.MAX_SAFE_INTEGER + 1]) {
    assert.throws(() => client.getProduct(id), (error) => error.statusCode === 404);
  }
  assert.equal(requests, 0);
});

process.stdout.write(`${assertions} API audit checks passed.\n`);
