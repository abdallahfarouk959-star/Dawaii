import assert from "node:assert/strict";
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../", import.meta.url));
const files = (directory) => existsSync(directory) ? readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
  const target = path.join(directory, entry.name);
  return entry.isDirectory() ? files(target) : [target];
}) : [];
const sourceFiles = files(path.join(root, "src")).filter((file) => /\.(?:ts|tsx|css)$/.test(file));
const distFiles = files(path.join(root, "dist"));
const textFiles = [...sourceFiles, path.join(root, "index.html"), ...distFiles.filter((file) => /\.(?:js|html|css|json)$/.test(file))];
let checks = 0;
const check = (name, run) => {
  run();
  checks += 1;
  process.stdout.write(`PASS ${name}\n`);
};
const html = readFileSync(path.join(root, "index.html"), "utf8");
const builtHtml = readFileSync(path.join(root, "dist/index.html"), "utf8");
const readPng = (file) => {
  const data = readFileSync(file);
  assert.ok(data.length >= 33, file);
  assert.equal(data.subarray(0, 8).toString("hex"), "89504e470d0a1a0a", file);
  assert.equal(data.subarray(12, 16).toString("ascii"), "IHDR", file);
  assert.equal(data[25], 6, `Expected an RGBA PNG: ${file}`);
  const width = data.readUInt32BE(16);
  const height = data.readUInt32BE(20);
  assert.ok(width > 0 && height > 0, file);
  return { data, width, height };
};

check("Arabic RTL HTML and requested title", () => {
  for (const value of [html, builtHtml]) {
    assert.match(value, /<html\s+lang="ar"\s+dir="rtl">/);
    assert.match(value, /<title>دوائي — مقارنة دوائية واضحة<\/title>/);
    assert.match(value, /<meta name="description" content="[^"]+"/);
  }
});

check("complete social metadata with absolute HTTPS assets", () => {
  const logo = readPng(path.join(root, "public/logo.png"));
  for (const value of [html, builtHtml]) {
    for (const property of ["og:title", "og:description", "og:type", "og:url", "og:image"]) {
      assert.ok(value.includes(`property="${property}" content="`), property);
    }
    for (const name of ["twitter:card", "twitter:title", "twitter:description", "twitter:image"]) {
      assert.ok(value.includes(`name="${name}" content="`), name);
    }
    assert.match(value, /property="og:image" content="https:\/\/dawai-ivory\.vercel\.app\/logo\.png"/);
    assert.ok(value.includes(`property="og:image:width" content="${logo.width}"`));
    assert.ok(value.includes(`property="og:image:height" content="${logo.height}"`));
    assert.match(value, /property="og:image:type" content="image\/png"/);
    assert.match(value, /property="og:image:alt" content="شعار دوائي"/);
    assert.match(value, /name="twitter:image" content="https:\/\/dawai-ivory\.vercel\.app\/logo\.png"/);
    assert.match(value, /name="twitter:image:alt" content="شعار دوائي"/);
  }
});

check("transparent logo and square mark match public and built PNG assets", () => {
  for (const value of [html, builtHtml]) {
    assert.match(value, /<link\b(?=[^>]*\brel="icon")(?=[^>]*\btype="image\/png")(?=[^>]*\bhref="\/logo-mark\.png")[^>]*>/);
    const touchIcon = value.match(/<link\b(?=[^>]*\brel="apple-touch-icon")(?=[^>]*\bhref="\/logo-mark\.png")[^>]*>/)?.[0];
    assert.ok(touchIcon);
    assert.doesNotMatch(touchIcon, /\btype="(?!image\/png")[^"]+"/);
    assert.doesNotMatch(value, /\/LOGO\.jpeg\b/);
  }
  for (const filename of ["logo.png", "logo-mark.png"]) {
    const source = readPng(path.join(root, "public", filename));
    if (filename === "logo-mark.png") assert.equal(source.width, source.height);
    for (const directory of ["public", "dist"]) {
      const logo = readPng(path.join(root, directory, filename));
      assert.deepEqual(logo.data, source.data);
    }
  }
});

check("robots and sitemap are real files", () => {
  for (const directory of ["public", "dist"]) {
    assert.match(readFileSync(path.join(root, directory, "robots.txt"), "utf8"), /Sitemap: https:\/\/dawai-ivory\.vercel\.app\/sitemap.xml/);
    assert.match(readFileSync(path.join(root, directory, "sitemap.xml"), "utf8"), /<urlset xmlns="http:\/\/www.sitemaps.org\/schemas\/sitemap\/0.9">/);
  }
});

check("no image asset exceeds 500 KB", () => {
  const images = [...files(path.join(root, "public")), ...files(path.join(root, "src/assets"))].filter((file) => /\.(?:png|jpe?g|webp|gif|avif|svg|ico)$/i.test(file));
  const oversized = images.filter((file) => statSync(file).size > 500_000);
  assert.deepEqual(oversized.map((file) => path.relative(root, file)), []);
});

check("drug image component has lazy loading, decode and error fallback", () => {
  const slot = readFileSync(path.join(root, "src/components/DrugImageSlot.tsx"), "utf8");
  for (const value of ['loading="lazy"', 'decoding="async"', "onError=", "hasError"]) assert.ok(slot.includes(value), value);
});

check("no debug console.log or dead literal hash links in application source", () => {
  for (const file of sourceFiles) {
    const value = readFileSync(file, "utf8");
    assert.doesNotMatch(value, /console\.log\s*\(/, path.relative(root, file));
    assert.doesNotMatch(value, /(?:href|to)\s*=\s*["'](?:#|javascript:[^"']*)["']/, path.relative(root, file));
  }
});

check("no common credential or private-key signatures in source or bundle", () => {
  const patterns = [
    /-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----/,
    /\b(?:AKIA|ASIA)[A-Z0-9]{16}\b/,
    /\bsk_(?:live|test)_[A-Za-z0-9]{16,}\b/,
    /\bsk-(?:proj-)?[A-Za-z0-9_-]{24,}\b/,
    /\bgh[pousr]_[A-Za-z0-9]{30,}\b/,
    /\bgithub_pat_[A-Za-z0-9_]{40,}\b/,
    /\beyJ[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}\b/,
    /AccountKey=[A-Za-z0-9+/]{40,}={0,2}/,
    /(?:api[_-]?key|client[_-]?secret|access[_-]?token)\s*[:=]\s*["'][A-Za-z0-9+/=_-]{20,}["']/i,
  ];
  for (const file of textFiles) {
    const value = readFileSync(file, "utf8");
    for (const pattern of patterns) assert.ok(!pattern.test(value), `Credential signature detected in ${path.relative(root, file)}`);
  }
});

check("production bundle has HTTPS API and no loopback API endpoints", () => {
  const scripts = distFiles.filter((file) => file.endsWith(".js")).map((file) => readFileSync(file, "utf8")).join("\n");
  assert.ok(scripts.includes(process.env.VITE_API_BASE_URL?.trim().replace(/\/+$/, "") || "https://dawai-api.azurewebsites.net/api/v1"));
  assert.doesNotMatch(scripts, /127\.0\.0\.1|https?:\/\/localhost(?::\d+)?\/api/i);
});

check("all emitted JavaScript chunks remain below 500 KB", () => {
  const oversized = distFiles.filter((file) => file.endsWith(".js") && statSync(file).size > 500_000);
  assert.deepEqual(oversized.map((file) => path.relative(root, file)), []);
});

check("removed checker has no page, source references or public entry points", () => {
  assert.equal(existsSync(path.join(root, "src/pages/InteractionsPage.tsx")), false);
  for (const file of [...sourceFiles, path.join(root, "index.html"), path.join(root, "public/sitemap.xml")]) {
    assert.doesNotMatch(readFileSync(file, "utf8"), /\/interactions\b|InteractionsPage|checkInteractions|InteractionCheckResponse|InteractionItem|InteractionSeverity|التداخلات الدوائية|فحص التداخلات/, path.relative(root, file));
  }
  for (const file of distFiles.filter((file) => /\.(?:js|html|xml)$/.test(file))) {
    assert.doesNotMatch(readFileSync(file, "utf8"), /\/interactions\b|التداخلات الدوائية|فحص التداخلات/, path.relative(root, file));
  }
});

check("Arabic fallback route and security headers", () => {
  const app = readFileSync(path.join(root, "src/App.tsx"), "utf8");
  assert.match(app, /<Route\s+path="\*"\s+element=\{<NotFoundPage\s*\/>\}\s*\/>/);
  const config = JSON.parse(readFileSync(path.join(root, "vercel.json"), "utf8"));
  assert.ok(config.rewrites.some((item) => item.destination === "/index.html"));
  const headers = config.headers.flatMap((item) => item.headers);
  for (const name of ["X-Content-Type-Options", "X-Frame-Options", "Referrer-Policy", "Permissions-Policy"]) assert.ok(headers.some((item) => item.key === name));
});

process.stdout.write(`${checks} static audit checks passed. Credential scanning covers common signatures, not a proof against every possible secret.\n`);
