// Checks the built website (docs/site) the way a visitor sees it:
//   every page of every language, dark and light: axe-core (WCAG 2.1 A/AA + best practices),
//   no sideways scroll at 360 px, no console errors, every internal link and image resolves,
//   canonical / Open Graph / alternate links all name the site's own address.
//
//   cd frontend && node ../docs/sitegen/check-site.mjs ../docs/site
//   cd frontend && node ../docs/sitegen/check-site.mjs <folder of --site web> https://sharkyclips.com/
//   cd frontend && node ../docs/sitegen/check-site.mjs https://sharkyclips.com/          (the live site)
//
// A folder is served by this script itself (Python's http.server refuses connections when several pages load at once).
// The second address is the one the pages must name (default: the old website's; for a live site: the same
// as the first). Exits 1 on any problem. Microsoft Edge headless (CHECK_CHANNEL=chromium for Playwright's
// Chromium), CHECK_WORKERS pages at a time (default 4).
import { readFileSync } from "node:fs";
import { createServer } from "node:http";
import { createRequire } from "node:module";
import { extname, join } from "node:path";

const req = createRequire(join(process.cwd(), "index.js"));
const { chromium } = req("playwright");
const AXE = readFileSync(req.resolve("axe-core/axe.min.js"), "utf8");
const target = process.argv[2] || "../docs/site";
const TYPES = { ".html": "text/html; charset=utf-8", ".css": "text/css", ".svg": "image/svg+xml", ".webp": "image/webp", ".png": "image/png", ".ico": "image/x-icon",
  ".mp4": "video/mp4", ".vtt": "text/vtt", ".woff2": "font/woff2", ".json": "application/json", ".xml": "text/xml", ".txt": "text/plain" };

/** Serves a built folder on a free port of this computer. */
async function serve(folder) {
  const server = createServer((q, a) => {
    const path = decodeURIComponent(new URL(q.url, "http://x").pathname);
    try {
      const body = readFileSync(join(folder, path.endsWith("/") ? `${path}index.html` : path));
      a.writeHead(200, { "content-type": TYPES[extname(path)] || TYPES[".html"] }).end(q.method === "HEAD" ? undefined : body);
    } catch {
      a.writeHead(404).end();
    }
  });
  await new Promise((ok) => server.listen(0, "127.0.0.1", ok));
  return server;
}
const server = /^https?:/.test(target) ? null : await serve(target);
const base = (server ? `http://127.0.0.1:${server.address().port}` : target).replace(/\/$/, "");
const own = process.argv[3] || (base.startsWith("https://") ? `${base}/` : "https://utkualsir.github.io/sharkyclips-site/");
const LANGS = ["", "tr/", "es/", "pt/", "de/", "fr/", "hu/", "pl/", "ru/", "ar/", "zh/", "ja/"];
const PAGES = ["", "features.html", "download.html", "faq.html", "updates.html", "contact.html", "privacy.html", "terms.html"];
const browser = await chromium.launch({ channel: process.env.CHECK_CHANNEL || "msedge" });
const problems = [];
const seen = new Set();
const internal = new Set();

/** Runs work(item) for every item, a few at a time. */
async function pool(items, work, n = Number(process.env.CHECK_WORKERS || 4)) {
  const queue = [...items];
  await Promise.all(Array.from({ length: n }, async () => {
    while (queue.length) await work(queue.shift());
  }));
}

async function check(ctx, phone, theme, l, p) {
  const url = `${base}/${l}${p}`;
  const page = await ctx.newPage();
  const errs = [];
  page.on("pageerror", (e) => errs.push(String(e)));
  page.on("console", (m) => m.type() === "error" && errs.push(m.text()));
  const res = await page.goto(url);
  if (!res || res.status() !== 200) problems.push(`${url}: HTTP ${res && res.status()}`);
  // 1.2.137: the new address opens its home pages with a short picture (intro-check.mjs): the page behind it is checked
  await page.waitForFunction(() => !document.documentElement.classList.contains("intro"), null, { timeout: 5000 }).catch(() => problems.push(`${url}: the opening stays`));
  await page.addScriptTag({ content: AXE });
  // open every FAQ / details so their content is checked too
  await page.evaluate(() => document.querySelectorAll("main details").forEach((d) => (d.open = true)));
  const r = await page.evaluate(async () => {
    // eslint-disable-next-line no-undef
    const out = await axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"] } });
    return out.violations.map((v) => `${v.id} (${v.nodes.length}): ${v.nodes[0].target.join(" ")}`);
  });
  for (const v of r) problems.push(`${l}${p || "index"} [${theme}] axe ${v}`);
  if (errs.length) problems.push(`${url} [${theme}] console: ${errs.join(" | ")}`);
  if (theme === "dark") {
    const got = await page.evaluate(() => ({
      links: [...document.querySelectorAll("a[href], img[src], link[href], source[src], video[poster]")]
        .map((e) => e.href || e.src || e.poster).filter(Boolean),
      canonical: document.querySelector('link[rel="canonical"]')?.href,
      named: [...document.querySelectorAll('link[rel="alternate"], meta[property="og:url"], meta[property="og:image"]')].map((e) => e.href || e.content),
    }));
    for (const h of got.links) if (h.startsWith(`${base}/`)) internal.add(h.split("#")[0]);
    if (got.canonical !== `${own}${l}${p}`) problems.push(`${url}: canonical is ${got.canonical}`);
    const odd = got.named.filter((h) => !h.startsWith(own));
    if (got.named.length < 15 || odd.length) problems.push(`${url}: ${got.named.length} addresses, not on ${own}: ${odd.slice(0, 3).join(" ")}`);
  }
  await page.close();
  const ph = await phone.newPage();
  await ph.goto(url);
  if (await ph.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1)) problems.push(`${url} [${theme}] scrolls sideways at 360 px`);
  await ph.close();
  seen.add(url);
}

for (const theme of ["dark", "light"]) {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, colorScheme: theme, bypassCSP: true });
  const phone = await browser.newContext({ viewport: { width: 360, height: 780 }, colorScheme: theme });
  await pool(LANGS.flatMap((l) => PAGES.map((p) => [l, p])), ([l, p]) => check(ctx, phone, theme, l, p));
  await ctx.close();
  await phone.close();
}
const rq = await browser.newContext();
await pool(internal, async (u) => {
  const r = await rq.request.head(u).catch(() => null);
  if (!r || r.status() !== 200) problems.push(`broken link: ${u} (${r ? r.status() : "no answer"})`);
});
await rq.close();
await browser.close();
server?.close();
console.log(`${seen.size} pages x 2 themes, ${internal.size} internal links/files checked`);
if (problems.length) {
  console.log(problems.join("\n"));
  process.exit(1);
}
console.log("site check OK");
