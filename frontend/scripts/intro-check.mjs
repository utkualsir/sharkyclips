// 1.2.137: the opening of https://sharkyclips.com/ (docs/sitegen/intro.py), in a real browser.
//   python docs/sitegen/build.py --site web --out <web>
//   node frontend/scripts/intro-check.mjs <web> [<the old site's folder>=docs/site]
//   * over in 1.6 s, once per visit, on the home pages only (12 languages); the logo and the name land on the header's
//     own (<= 1 px, left to right, right to left, phone); nothing moves the page (layout shift 0)
//   * a click, a key, the wheel or a touch ends it at once, and that click presses nothing underneath
//   * never: "#..." in the address, reduce motion, no JavaScript, no session storage, the other pages, the old site
//   * a script that breaks: gone after 2.5 s all the same, and the header's logo is there
//   * the page is whole in the HTML; only transform and opacity move; <= 15 KB; nothing is loaded for it
//   * a slow computer (6 x slower): still over in time and no jump at the end
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { createServer } from "node:http";
import { createRequire } from "node:module";
import { dirname, extname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const { chromium } = createRequire(import.meta.url)("playwright");
const [web, old = join(here, "../../docs/site")] = process.argv.slice(2);
if (!web || !existsSync(join(web, "index.html"))) throw new Error("usage: node intro-check.mjs <folder of build.py --site web> [old site]");
const TYPES = { ".html": "text/html; charset=utf-8", ".css": "text/css", ".svg": "image/svg+xml", ".webp": "image/webp", ".png": "image/png", ".woff2": "font/woff2", ".mp4": "video/mp4", ".vtt": "text/vtt" };
const serve = (folder) =>
  new Promise((ok) => {
    const s = createServer((q, a) => {
      const p = decodeURIComponent(new URL(q.url, "http://x").pathname);
      try {
        const body = readFileSync(join(folder, p.endsWith("/") ? `${p}index.html` : p));
        a.writeHead(200, { "content-type": TYPES[extname(p.endsWith("/") ? "x.html" : p)] || "application/octet-stream" }).end(body);
      } catch {
        a.writeHead(404).end();
      }
    });
    s.listen(0, "127.0.0.1", () => ok(s));
  });
const [sw, so] = await Promise.all([serve(web), serve(old)]);
const W = `http://127.0.0.1:${sw.address().port}/`;
const O = `http://127.0.0.1:${so.address().port}/`;
const failures = [];
const check = (ok, what) => {
  console.log(`${ok ? "ok  " : "FAIL"} ${what}`);
  if (!ok) failures.push(what);
};
// a CI machine has no graphics card: its frames come late, so what was planned is checked to the millisecond there too
const CI = !!process.env.CI;
const LIMIT = CI ? 2500 : 1600;
const browser = await chromium.launch({ channel: process.env.CHECK_CHANNEL || "msedge", headless: true });

// in the page, before anything else: when it came and went, what moved, where the flying pair was in its last frames
const watch = () => {
  const w = (window.__i = { from: 0, to: 0, shift: 0, last: null, ran: false, clicks: 0 });
  new PerformanceObserver((l) => l.getEntries().forEach((e) => {
    // (not the page: Edge itself lifts the demo video's caption over its buttons; a part of the player has no node here)
    if (e.sources.some((s) => s.node)) w.shift += e.value;
  })).observe({ type: "layout-shift", buffered: true });
  addEventListener("click", () => w.clicks++, true);
  const box = (e) => {
    const r = e.getBoundingClientRect();
    return [r.left, r.top, r.width, r.height];
  };
  const tick = () => {
    const o = document.getElementById("intro");
    const on = !!o && getComputedStyle(o).display !== "none" && getComputedStyle(o).visibility !== "hidden";
    if (on) {
      w.ran = true;
      w.from ||= performance.now();
      const b = document.querySelector(".brand");
      if (b) {
        const r = document.createRange();
        r.selectNodeContents(b.lastChild);
        const [mark, word] = [o.querySelector(".in-mark"), o.querySelector(".in-word")];
        const see = () => ({ mark: box(mark), word: box(word), logo: box([...b.querySelectorAll("img")].find((x) => x.offsetWidth)), name: box(r) });
        w.last = see();
        const fly = [mark, word].flatMap((e) => e.getAnimations());
        if (fly.length && !w.land) {
          // where the flight ends, and when everything is over: read from the animations themselves
          const at = fly.map((a) => a.currentTime);
          fly.forEach((a) => (a.currentTime = 480 - 0.001));
          w.land = see();
          fly.forEach((a, i) => (a.currentTime = at[i]));
          w.plan = o.querySelector(".in-clock").getAnimations().concat(document.getAnimations().filter((a) => a.animationName === "in-show" && a.effect.target.className === "in-clock"))[0]?.effect.getComputedTiming().endTime + Math.max(...b.getAnimations().map((a) => a.effect.getComputedTiming().endTime));
        }
      }
    } else if (w.from && !w.to) w.to = performance.now();
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
};
async function open(path = "", { base = W, view = { width: 1280, height: 720 }, theme = "dark", slow = 1, init, ...more } = {}) {
  const ctx = await browser.newContext({ viewport: view, colorScheme: theme, reducedMotion: "no-preference", ...more });
  const page = await ctx.newPage();
  const errors = [];
  const loaded = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("request", (r) => loaded.push(r.url()));
  if (slow > 1) await (await ctx.newCDPSession(page)).send("Emulation.setCPUThrottlingRate", { rate: slow });
  if (more.javaScriptEnabled !== false) await page.addInitScript(watch);
  if (init) await page.addInitScript(init);
  await page.goto(base + path, { waitUntil: "commit" });
  return { ctx, page, errors, loaded };
}
const over = async (page) => {
  await page.waitForFunction(() => window.__i.to || (document.readyState === "complete" && performance.now() > 1200 && !window.__i.from), null, { timeout: 9000 });
  return page.evaluate(() => ({ ...window.__i, left: !!document.getElementById("intro"), cls: document.documentElement.className, brand: getComputedStyle(document.querySelector(".brand")).opacity }));
};
const off = (l) => Math.max(...l.mark.map((x, i) => Math.abs(x - l.logo[i])), ...l.word.map((x, i) => Math.abs(x - l.name[i])));

try {
  // ------------------------------------------------------------------ what is in the files
  const LANGS = ["", "tr/", "es/", "pt/", "de/", "fr/", "hu/", "pl/", "ru/", "ar/", "zh/", "ja/"];
  for (const l of LANGS) {
    const html = readFileSync(join(web, l, "index.html"), "utf8");
    const was = readFileSync(join(old, l, "index.html"), "utf8");
    if (!html.includes('id="intro"') || was.includes("intro")) check(false, `/${l}: the opening is on the new home page and not on the old one`);
    if (!/<main id="main">[\s\S]*<h1>[^<]{8,}<\/h1>/.test(html)) check(false, `/${l}: the page itself is whole in the HTML`);
    for (const f of readdirSync(join(web, l)).filter((f) => f.endsWith(".html") && f !== "index.html"))
      if (/id="intro"|sc-intro/.test(readFileSync(join(web, l, f), "utf8"))) check(false, `/${l}${f} has no opening`);
  }
  const home = readFileSync(join(web, "index.html"), "utf8");
  const cut = (a, b) => home.slice(home.indexOf(a), home.indexOf(b, home.indexOf(a)) + b.length);
  const parts = [cut('<script>try{if(!location.hash', "</script>"), cut("<style>.intro-box", "</style>"), cut('<div class="intro-box"', '<i class="in-clock"></i></div>'), cut('<script>(function(){var d=document.documentElement,o=', "</script>")];
  const size = parts.reduce((n, p) => n + Buffer.byteLength(p), 0);
  check(parts.every((p) => p.length > 100) && size <= 15 * 1024, `the opening is ${(size / 1024).toFixed(1)} KB in all (at most 15)`);
  const moved = [...parts[1].matchAll(/@keyframes [\w-]+\{((?:[^{}]*\{[^{}]*\})*)\}/g)].flatMap((m) => [...m[1].matchAll(/([a-z-]+):/g)].map((x) => x[1]));
  check(moved.length > 10 && moved.every((p) => ["transform", "opacity", "visibility"].includes(p)), `only transform and opacity move (${[...new Set(moved)].join(", ")})`);
  const css = (folder) => readFileSync(join(folder, "site.css"), "utf8").trim();
  check(css(web).startsWith(css(old)) && !/intro-box|in-clock/.test(css(web)), "the shared stylesheet is the same on both sites (web.css comes after it), nothing of the opening in it");

  // ------------------------------------------------------------------ it plays: times, landing, layout shift
  const plays = [
    ["1280x720, dark", "", {}],
    ["1920x1080, light", "", { view: { width: 1920, height: 1080 }, theme: "light" }],
    ["Arabic, right to left", "ar/", { locale: "ar" }],
    ["Arabic, phone", "ar/", { locale: "ar", view: { width: 390, height: 844 }, theme: "light", isMobile: true, hasTouch: true }],
    ["German, phone", "de/", { view: { width: 360, height: 740 }, isMobile: true, hasTouch: true }],
    ["a visitor with another language (the bar on top)", "", { locale: "tr-TR" }],
  ];
  for (const [name, path, o] of plays) {
    const { ctx, page, errors } = await open(path, o);
    const r = await over(page);
    const ms = Math.round(r.to - r.from);
    check(r.ran && ms >= 1200 && ms <= LIMIT && r.plan <= 1600, `${name}: plays and is over after ${ms} ms (planned: ${r.plan})`);
    check(off(r.land) <= 0.5 && (CI || off(r.last) <= 1.5), `${name}: the logo and the name land on the header's (${off(r.land).toFixed(2)} px beside, ${off(r.last).toFixed(2)} in the last frame seen)`);
    check(r.shift === 0 && !r.left && !r.cls && r.brand === "1" && !errors.length, `${name}: no layout shift (${r.shift}), nothing left behind ${errors.join(" ")}`);
    await ctx.close();
  }
  {
    const { ctx, page, loaded } = await open("", { theme: "light" });
    await over(page);
    check(loaded.every((u) => u.startsWith(W)), "nothing is loaded from anywhere else");
    await page.reload();
    check(!(await over(page)).ran, "a reload in the same visit: not again");
    await page.goto(`${W}tr/`);
    check(!(await over(page)).ran, "another language in the same visit: not again");
    await ctx.close();
  }

  // ------------------------------------------------------------------ ended by hand
  const ends = {
    click: (p) => p.mouse.click(300, 560), // over the download button of the page below
    key: (p) => p.keyboard.press("Shift"),
    wheel: (p) => p.mouse.wheel(0, 300),
    touch: (p) => p.touchscreen.tap(200, 500),
  };
  for (const at of [300, 1200])
    for (const [name, act] of Object.entries(ends)) {
      const { ctx, page } = await open("", { hasTouch: true });
      await page.waitForFunction((at) => window.__i.from && performance.now() - window.__i.from > at, at);
      const t0 = await page.evaluate(() => performance.now());
      await act(page);
      const r = await over(page);
      check(r.to - t0 < (CI ? 900 : 330) && r.brand === "1" && !r.cls && !r.left, `${name} at ${at} ms: gone ${Math.round(r.to - t0)} ms later`);
      if (at === 300) check(new URL(page.url()).pathname === "/", `${name}: it pressed nothing underneath`);
      await ctx.close();
    }

  // a phone decides what was tapped only after the finger has gone up: the tap that skips must not open the link there
  {
    const { ctx, page } = await open("", { view: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
    await page.waitForFunction(() => window.__i.from && performance.now() - window.__i.from > 250);
    const at = await page.locator('nav.links a[href="download.html"]').boundingBox();
    await page.touchscreen.tap(at.x + at.width / 2, at.y + at.height / 2);
    await over(page);
    await page.waitForTimeout(400);
    check(new URL(page.url()).pathname === "/", "phone: the tap that skips opens nothing");
    await page.waitForTimeout(400);
    await page.touchscreen.tap(at.x + at.width / 2, at.y + at.height / 2);
    check(await page.waitForURL("**/download.html", { timeout: 3000 }).then(() => true, () => false), "phone: the next tap works as always");
    await ctx.close();
  }
  // left for another tab for a moment and back after its end: it doesn't start again
  {
    const { ctx, page } = await open("", { init: () => document.addEventListener("animationend", (e) => { if (e.target.className === "in-clock" && !window.__late) { window.__late = 1; e.stopImmediatePropagation(); setTimeout(() => e.target.dispatchEvent(new Event("animationend")), 1700); } }, true) });
    await page.waitForFunction(() => window.__late && !document.getElementById("intro"), null, { timeout: 6000 }).catch(() => {});
    check((await page.evaluate(() => getComputedStyle(document.querySelector(".brand")).opacity)) === "1" && !(await page.locator("#intro").count()), "back after its end: the logo stays, nothing plays");
    await ctx.close();
  }

  // ------------------------------------------------------------------ never
  const never = [
    ["#youtube in the address", "#youtube", {}],
    ["reduce motion", "", { reducedMotion: "reduce" }],
    ["no session storage", "", { init: () => Object.defineProperty(window, "sessionStorage", { get() { throw new Error("blocked"); } }) }],
    ["privacy", "privacy.html", {}],
    ["terms", "tr/terms.html", {}],
    ["download", "download.html", {}],
    ["the old site", "", { base: O }],
  ];
  for (const [name, path, o] of never) {
    const { ctx, page, errors } = await open(path, o);
    const r = await over(page);
    check(!r.ran && r.brand === "1" && !errors.length, `${name}: no opening`);
    await ctx.close();
  }
  {
    const { ctx, page } = await open("", { javaScriptEnabled: false });
    await page.waitForLoadState();
    check(!(await page.locator("#intro").isVisible()) && (await page.locator("h1").isVisible()), "no JavaScript: the page at once");
    await ctx.close();
  }
  for (const [name, init] of [
    ["its script never runs", () => { const g = document.getElementById.bind(document); document.getElementById = (x) => { if (x === "intro") { if (!window.__boom) { window.__boom = 1; return null; } } return g(x); }; }],
    ["the flight breaks", () => { Element.prototype.animate = () => { throw new Error("no animations"); }; }],
  ]) {
    const { ctx, page } = await open("", { init });
    const r = await page.waitForFunction(() => window.__i.to && window.__i, null, { timeout: 9000 }).then((h) => h.jsonValue());
    await page.waitForTimeout(150);
    const brand = await page.evaluate(() => getComputedStyle(document.querySelector(".brand")).opacity);
    const hit = await page.evaluate(() => !document.elementFromPoint(300, 300)?.closest("#intro"));
    check(r.to - r.from <= (CI ? 3500 : 2500) && brand === "1" && hit, `${name}: gone after ${Math.round(r.to - r.from)} ms, the page can be used`);
    await ctx.close();
  }

  // ------------------------------------------------------------------ a slow computer
  {
    const { ctx, page } = await open("", { slow: 6 });
    const r = await over(page);
    check(r.ran && r.to - r.from <= (CI ? 5000 : 2500) && r.shift === 0, `6 x slower: over after ${Math.round(r.to - r.from)} ms, layout shift ${r.shift}`);
    await ctx.close();
  }
} catch (e) {
  failures.push(String(e));
  console.error(e);
}
await browser.close();
sw.close();
so.close();
console.log(failures.length ? `INTRO: ${failures.length} problem(s)` : "INTRO OK");
process.exit(failures.length ? 1 : 0);
