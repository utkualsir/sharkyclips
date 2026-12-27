// 1.2.136: YouTube without a connected account, in a real browser (backend/tests/e2e/youtube_hand_check.py starts the server and
// a status file that says "full"): Settings says it in one sentence and never opens Google, "I was connected before" does,
// Share makes the clip ready and shows the steps, a browser that doesn't open leaves a link, no status file = as before.
// The sentence and the steps are readable in all 12 languages, on a phone width too.
//   node frontend/scripts/youtube-hand-check.mjs <app-url> <shot-dir>
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { apiHeaders } from "./api-token.mjs";

const req = createRequire(join(process.cwd(), "index.js"));
const { chromium } = req("playwright");
const AXE = readFileSync(req.resolve("axe-core/axe.min.js"), "utf8");
const [base, shots] = process.argv.slice(2);
const PID = "layout-check-stream-0001";
const LANGS = ["en", "tr", "es", "pt", "de", "fr", "hu", "ru", "ar", "zh", "ja", "pl"];
const H = await apiHeaders(base);
const say = (lang, k) => JSON.parse(readFileSync(join(process.cwd(), `src/i18n/locales/${lang}.ts`), "utf8").match(new RegExp(`"${k.replaceAll(".", "\\.")}":\\s*("(?:[^"\\\\]|\\\\.)*")`))[1]);
const check = (ok, m) => {
  if (!ok) throw new Error(m);
  console.log(`[yt-hand] ok: ${m}`);
};
const browser = await chromium.launch({ channel: process.env.LAYOUT_CHANNEL || "msedge", headless: true });
const errors = [];
async function open(lang, width = 1280) {
  const ctx = await browser.newContext({ viewport: { width, height: 900 }, permissions: ["clipboard-read", "clipboard-write"] });
  await ctx.addInitScript((l) => {
    if (location.protocol === "about:") return;
    localStorage.setItem("cf-lang", l);
    localStorage.setItem("cf-lang-set", "1");
    localStorage.setItem("sc-motion", "off");
    sessionStorage.setItem("sc-splash-shown", "1");
  }, lang);
  const page = await ctx.newPage();
  page.setDefaultTimeout(30000);
  page.on("pageerror", (e) => errors.push(String(e)));
  return page;
}
async function readable(page, sel, what) {
  const bad = await page.evaluate((s) => {
    const out = [];
    for (const el of document.querySelectorAll(`${s}, ${s} *`)) {
      const b = el.getBoundingClientRect();
      if (!b.width || el.closest("svg, .sr-only, .visually-hidden")) continue;
      if (getComputedStyle(el).overflowX !== "visible" && el.scrollWidth > el.clientWidth + 1 && el.textContent.trim()) out.push(`cut off: ${el.textContent.trim().slice(0, 60)}`);
      if (b.right > innerWidth + 1 || b.left < -1) out.push(`outside the window: ${el.textContent.trim().slice(0, 60)}`);
    }
    return out;
  }, sel);
  check(!bad.length, `${what}: readable ${bad.slice(0, 3).join("; ")}`);
}
async function axe(page, sel, what) {
  await page.evaluate(AXE);
  const v = await page.evaluate((s) => window.axe.run(s, { runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"] }).then((x) => x.violations.map((y) => `${y.id}: ${y.nodes[0].html.slice(0, 140)}`)), sel);
  check(!v.length, `${what}: axe ${v.join(" | ")}`);
}
const id = (page, x) => page.getByTestId(x);
const settings = async (page) => {
  await page.goto(`${base}/#/settings`);
  await id(page, "sacc-note-youtube").waitFor();
};
let page = await open("en");
try {
  // ---- the limit is reached: said before anything is pressed, no Google page
  let asked = [];
  await page.route("**/api/youtube/connect", (r) => {
    asked.push(r.request().postDataJSON());
    return r.fulfill({ status: 400, json: { error: "stop here (test)", hint: null } });
  });
  await settings(page);
  await page.waitForFunction((x) => document.querySelector('[data-testid="sacc-note-youtube"]')?.textContent.includes(x), say("en", "ytc.full"));
  const row = page.locator(".sacc-row").filter({ has: id(page, "sacc-note-youtube") });
  check((await row.getByRole("button", { name: say("en", "acc.simple_connect"), exact: true }).count()) === 0, "full: no Connect button that ends in Google's error");
  await row.screenshot({ path: join(shots, "settings-full.png") });
  await axe(page, ".sacc", "accounts");
  await id(page, "yt-full-before").click();
  const go = page.locator(".modal, .ytc-tip, .ytw").getByRole("button").last();
  await page.waitForTimeout(400);
  if (!asked.length && (await go.count())) await go.click(); // Google's warning is explained first
  await page.waitForFunction(() => true);
  for (let i = 0; i < 20 && !asked.length; i++) await page.waitForTimeout(150);
  check(asked.length === 1 && asked[0].before === true, `"I was connected before" goes on to Google ${JSON.stringify(asked)}`);

  // ---- no status file: as before
  await page.unroute("**/api/youtube/connect");
  const noFile = await open("en");
  await noFile.route("**/api/youtube/door", (r) => r.fulfill({ json: { state: null } }));
  await settings(noFile);
  await noFile.waitForTimeout(500);
  check(!(await id(noFile, "yt-full-before").count()), "no status file: the normal Connect button");
  await noFile.context().close();

  // ---- the words in 12 languages, wide and on a phone
  for (const lang of LANGS) {
    const p = await open(lang, 1280);
    for (const width of [1280, 390]) {
      await p.setViewportSize({ width, height: 900 });
      await settings(p);
      await p.waitForFunction((x) => document.querySelector('[data-testid="sacc-note-youtube"]')?.textContent.includes(x), say(lang, "ytc.full"));
      await readable(p, ".sacc", `accounts ${lang} ${width}`);
    }
    await p.context().close();
  }

  // ---- Share: made ready, the steps, "I shared it"
  const b = await (await fetch(`${base}/api/share/${PID}`, { headers: H })).json();
  check(b.platforms.youtube.usable && b.platforms.youtube.by_hand, "YouTube can be chosen without an account");
  const tick = (clips, on) => fetch(`${base}/api/deck/${PID}/check`, { method: "POST", headers: { ...H, "Content-Type": "application/json" }, body: JSON.stringify({ clips, on }) });
  const openClips = b.clips.filter((c) => c.status.kind === "not_shared").map((c) => c.id);
  const share = async (cid) => {
    await tick(openClips.filter((c) => c !== cid), false);
    await tick([cid], true);
    await page.goto("about:blank");
    await page.goto(`${base}/#/p/${PID}`);
    await page.locator(`.sh-card[data-clip="${cid}"]`).waitFor();
    await id(page, "share-go").first().click();
    await id(page, "shs-go").waitFor();
  };
  await share("c11");
  // 1.2.137: what happens is said once, next to the button
  await page.locator('[data-testid="shs-confirm"] [data-way="hand"]').filter({ hasText: "YouTube" }).waitFor();
  check(await id(page, "shs-yt-connect").isVisible(), "the share window says what happens, and Connect is small next to it");
  await page.screenshot({ path: join(shots, "sheet.png") });
  await id(page, "shs-go").click();
  await page.locator(".shs-undo-btn").waitFor();
  await page.locator(".shs-count-btns .btn-ghost").click();
  await page.waitForFunction(() => document.querySelector('[data-testid="shs-st-youtube"]')?.getAttribute("data-kind") === "hand", null, { timeout: 120000 });
  const post = id(page, "shs-st-youtube").getByRole("button", { name: say("en", "ss.post_it"), exact: true });
  if (await post.count()) await post.click();
  await page.locator(".ho-ready").waitFor();
  const start = page.locator(".ho-go");
  if (await start.count()) await start.click().catch(() => {});
  await id(page, "help-youtube").waitFor();
  const steps = await id(page, "help-youtube").innerText();
  for (const k of ["mu.f_title", "mu.f_description", "help.yt_publish"]) check(steps.includes(say("en", k).split("{")[0]), `the steps have "${k}"`);
  await id(page, "help-youtube").getByRole("button", { name: say("en", "mu.f_description") }).click();
  check((await page.evaluate(() => navigator.clipboard.readText())).length > 3, "Copy puts the description on the clipboard");
  await readable(page, ".ho-ready", "the steps");
  await axe(page, ".ho-ready", "the steps");
  await page.screenshot({ path: join(shots, "steps.png"), fullPage: true });
  await id(page, "help-done-youtube").click();
  await page.waitForFunction(() => document.querySelector('[data-testid="shs-st-youtube"]')?.getAttribute("data-kind") === "out", null, { timeout: 20000 });
  check(true, '"I shared it": the clip counts as shared');

  // ---- closed before it was posted: one press on the card brings the steps back; no browser opens: a link
  await share("c12");
  await id(page, "shs-go").click();
  await page.locator(".shs-undo-btn").waitFor();
  await page.locator(".shs-count-btns .btn-ghost").click();
  await page.waitForFunction(() => document.querySelector('[data-testid="shs-st-youtube"]')?.getAttribute("data-kind") === "hand", null, { timeout: 120000 });
  await page.route("**/help/youtube", async (r) => {
    const res = await r.fetch();
    return r.fulfill({ response: res, json: { ...(await res.json()), opened: false } });
  });
  await page.goto("about:blank");
  await page.goto(`${base}/#/p/${PID}`);
  const again = page.locator('.sh-card[data-clip="c12"]').getByTestId("sh-by-hand");
  await again.waitFor();
  await page.screenshot({ path: join(shots, "card-by-hand.png") });
  await page.context().route("https://www.youtube.com/**", (r) => r.fulfill({ body: "" })); // never the real page
  await again.click();
  await page.locator(".ho-go").click();
  const link = id(page, "help-page-youtube");
  await link.waitFor();
  check((await link.getAttribute("href")) === "https://www.youtube.com/upload", "no browser opened: the page's address is there as a link");
  for (const width of [1280, 390]) {
    await page.setViewportSize({ width, height: 900 });
    await readable(page, ".ho-ready", `the steps in the window ${width}`);
    await page.screenshot({ path: join(shots, `link-${width}.png`) });
  }
  // the steps in every language
  for (const lang of LANGS.slice(1)) {
    const p = await open(lang, 390);
    await p.context().route("https://www.youtube.com/**", (r) => r.fulfill({ body: "" }));
    await p.goto(`${base}/#/p/${PID}`);
    await p.locator('.sh-card[data-clip="c12"]').getByTestId("sh-by-hand").click();
    await p.locator(".ho-go").click();
    await id(p, "help-youtube").waitFor();
    check((await id(p, "help-youtube").innerText()).includes(say(lang, "help.yt_publish")), `the steps in ${lang}`);
    await readable(p, ".ho-ready", `the steps ${lang}`);
    if (["tr", "ar", "de"].includes(lang)) await p.screenshot({ path: join(shots, `steps-${lang}.png`), fullPage: true });
    await p.context().close();
  }
  check(!errors.length, `no page errors ${errors.join(" | ")}`);
} catch (e) {
  await page.screenshot({ path: join(shots, "failed.png") }).catch(() => {});
  console.error(`[yt-hand] FAILED: ${e.message}\n${errors.join("\n")}`);
  process.exitCode = 1;
} finally {
  await browser.close();
}
