// 1.2.134 (#22): "Only a part of it" on the add-video screens and on a project made from a part.
//   node frontend/scripts/part-check.mjs <app-url> <project-id> [screenshot-dir]
// On the layout fixture server. The import itself is caught here (what is sent is what is checked; the import has its own tests):
// closed = nothing is sent and a dropped video starts at once; open = a dropped video waits, times are checked in plain words,
// keyboard only, phone width, large text, Arabic.
import { createRequire } from "node:module";
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { isolate } from "./fixture-state.mjs";
import { apiHeaders } from "./api-token.mjs";

const { chromium } = createRequire(import.meta.url)("playwright");
const [base0, pid, shotDir] = process.argv.slice(2);
if (!base0 || !pid) {
  console.error("usage: node scripts/part-check.mjs <app-url> <project-id> [screenshot-dir]");
  process.exit(2);
}
const base = base0.replace(/\/$/, "");
if (shotDir) mkdirSync(shotDir, { recursive: true });
const H = await apiHeaders(base);
const fx = await isolate(base, H, { mode: "easy", project: pid });
const failures = [];
const check = (ok, what) => {
  console.log(`${ok ? "ok  " : "FAIL"} ${what}`);
  if (!ok) failures.push(what);
};
const LINK = "https://www.twitch.tv/videos/123456789";
const PART = { start: 5394, end: 7200, asked: [5400, 7200], full: 15128 };
const browser = await chromium.launch({ channel: process.env.LAYOUT_CHANNEL || "msedge", headless: true });

/** A page on which an import never really starts: `sent` = what the app would have sent. */
async function open({ lang = "en", w = 1280, h = 900, big = false, full = 15128, mode = "easy" } = {}) {
  // the server's language wins over the browser's (isolate() puts it back)
  const set = await fetch(`${base}/api/settings`, { method: "PUT", headers: { ...H, "Content-Type": "application/json" }, body: JSON.stringify({ ui_language: lang }) });
  if (!set.ok) throw new Error(`language: HTTP ${set.status}`);
  const ctx = await browser.newContext({ viewport: { width: w, height: h } });
  await ctx.addInitScript(
    ([l, m]) => {
      localStorage.setItem("sc-lang", l);
      localStorage.setItem("sc-ui-mode", m);
      localStorage.setItem("sc-motion", "reduce");
      sessionStorage.setItem("sc-splash-shown", "1");
    },
    [lang, mode],
  );
  const page = await ctx.newPage();
  page.setDefaultTimeout(8000);
  const sent = [];
  const asked = [];
  const refuse = (route) => route.fulfill({ status: 400, json: { error: "caught by the check", hint: null } });
  for (const url of ["**/api/easy/projects", "**/api/projects"])
    await page.route(url, (route) => (route.request().method() === "POST" ? (sent.push(route.request().postDataJSON()), refuse(route)) : route.continue()));
  await page.route("**/api/uploads?*", (route) => (sent.push(Object.fromEntries(new URL(route.request().url()).searchParams)), refuse(route)));
  await page.route("**/api/import/length", (route) => (asked.push(route.request().postDataJSON().source), route.fulfill({ json: { duration: full } })));
  await page.route("**/api/easy/settings", async (route) => {
    const r = await route.fetch();
    await route.fulfill({ response: r, json: { ...(await r.json()), big } });
  });
  await page.goto(`${base}/#/`, { waitUntil: "load" });
  if (mode === "easy") await page.locator('[data-testid="part-toggle"]').waitFor({ timeout: 20000 });
  if (big) await page.locator('html[data-big="on"]').waitFor({ state: "attached" });
  return { ctx, page, sent, asked, say: () => page.locator('[data-testid="part-say"]').innerText() };
}
const drop = (page) => page.locator('.ez-create input[type="file"]').setInputFiles({ name: "stream.mkv", mimeType: "video/x-matroska", buffer: Buffer.from("not a video") });
const until = async (fn, ms = 5000) => {
  for (const end = Date.now() + ms; Date.now() < end; await new Promise((r) => setTimeout(r, 50))) if (await fn()) return true;
  return false;
};
const shot = async (page, name) => shotDir && page.screenshot({ path: join(shotDir, `${name}.png`) });

try {
  {
    // closed: exactly as before
    const { ctx, page, sent, asked } = await open();
    check((await page.locator('[data-testid="part-toggle"]').getAttribute("aria-expanded")) === "false" && !(await page.locator(".part-box").count()), "it is closed at first");
    await page.locator(".ez-link input").fill(LINK);
    await page.keyboard.press("Enter");
    check((await until(() => sent.length === 1)) && !("part" in sent[0]) && !asked.length, "closed: a link is sent without a part, its length isn't asked");
    await page.locator(".ez-link input").fill("");
    await page.locator('.ez-create [role="alert"]').waitFor();
    await drop(page);
    check((await until(() => sent.length === 2)) && !("part_start" in sent[1]), "closed: a dropped video starts at once, without a part");
    await ctx.close();
  }
  {
    // a link, with the keyboard only
    const { ctx, page, sent, asked, say } = await open();
    await page.locator(".ez-link input").fill(LINK);
    await page.locator('[data-testid="part-toggle"]').focus();
    await page.keyboard.press("Enter");
    check((await until(async () => (await say()).includes("4:12:08"))) && asked.length === 1, "open: the video's length is shown");
    await page.keyboard.press("Tab");
    await page.keyboard.type("1:30:00");
    await page.keyboard.press("Tab");
    await page.keyboard.type("120:00");
    check((await say()).includes("30:00"), "the chosen length is shown");
    await shot(page, "part-link");
    await page.keyboard.press("Enter");
    check((await until(() => sent.length === 1)) && JSON.stringify(sent[0].part) === '{"start":5400,"end":7200}' && sent[0].url === LINK, "Enter starts it with the part");
    // what is wrong, in plain words, before anything is sent
    for (const [a, b, says] of [["2:00:00", "1:00:00", "The end comes before the start"], ["5:00:00", "", "only 4:12:08 long"], ["0:10", "0:50", "shorter than 1 minute"], ["1:75", "", "can't be read"]]) {
      await page.locator('[data-testid="part-start"]').fill(a);
      await page.locator('[data-testid="part-end"]').fill(b);
      await page.locator('[data-testid="part-go"]').click();
      const bad = page.locator('[data-testid="part-bad"]');
      const field = page.locator('.part-box input[aria-invalid="true"]');
      check((await until(() => bad.isVisible())) && (await bad.innerText()).includes(says) && sent.length === 1, `"${a}" to "${b}": ${says}`);
      check((await field.count()) === 1 && (await field.evaluate((el) => el === document.activeElement && !!document.getElementById(el.getAttribute("aria-describedby")))), "  the field to change has the focus and is tied to the message");
    }
    check(!(await page.locator('.part-box button:has-text("Report")').count()), "no Report button");
    await shot(page, "part-wrong");
    await page.locator('[data-testid="part-start"]').fill("");
    await page.locator('[data-testid="part-end"]').fill("");
    await page.locator('[data-testid="part-go"]').click();
    check((await until(() => sent.length === 2)) && !("part" in sent[1]), "both empty = the whole video");
    await ctx.close();
  }
  {
    // a dropped video waits for its times
    const { ctx, page, sent } = await open();
    await page.locator('[data-testid="part-toggle"]').click();
    await drop(page);
    await page.waitForTimeout(600);
    check(!sent.length && (await page.locator(".ez-file").isVisible()), "open: a dropped video waits");
    await page.locator('[data-testid="part-start"]').fill("5400");
    await page.locator('[data-testid="part-go"]').click();
    check((await until(() => sent.length === 1)) && sent[0].part_start === "5400" && !("part_end" in sent[0]), "Find clips sends it with its start");
    await ctx.close();
  }
  {
    // the import started and failed: its times are here again, and "Try again" sends what the fields say now
    const { ctx, page, sent } = await open();
    let failed = false;
    const job = () => ({ id: "part-job", kind: "import", status: failed ? "error" : "queued", project_id: null, progress: null, params: { title: "x", part: { start: 5400, end: 7200 } }, error: failed ? { message: "YouTube asks for a sign-in.", hint: null, code: "yt_bot_check" } : null });
    await page.route("**/api/easy/projects", (route) => (route.request().method() === "POST" ? (sent.push(route.request().postDataJSON()), route.fulfill({ json: job() })) : route.continue()));
    await page.route("**/api/import/youtube", (route) => route.fulfill({ json: { browser: "", file: "", browsers: ["firefox"], tool_version: null } }));
    await page.route("**/api/jobs/part-job", (route) => route.fulfill({ json: job() }));
    await page.locator(".ez-link input").fill(LINK);
    await page.locator('[data-testid="part-toggle"]').click();
    await page.locator('[data-testid="part-start"]').fill("1:30:00");
    await page.locator('[data-testid="part-end"]').fill("2:00:00");
    await page.locator('[data-testid="part-go"]').click();
    await page.locator(".ez-working").waitFor();
    failed = true;
    await page.locator('[data-testid="part-start"]').waitFor({ timeout: 15000 });
    check((await page.locator('[data-testid="part-start"]').inputValue()) === "1:30:00" && (await page.locator('[data-testid="part-end"]').inputValue()) === "2:00:00", "a failed import gives its times back");
    failed = false;
    await page.locator('[data-testid="part-end"]').fill("1:45:00");
    await page.locator('.ez-create [role="alert"] .btn-primary').first().click();
    check((await until(() => sent.length === 2)) && JSON.stringify(sent[1].part) === '{"start":5400,"end":6300}' && sent[1].url === LINK, "Try again sends the times in the fields");
    await ctx.close();
  }
  for (const [name, o] of Object.entries({ "phone-tr": { w: 390, h: 844, lang: "tr" }, "phone-large-de": { w: 390, h: 844, lang: "de", big: true }, "large-tr": { lang: "tr", big: true }, "phone-ar": { w: 390, h: 844, lang: "ar" } })) {
    const { ctx, page, sent } = await open(o);
    await page.locator(".ez-link input").fill(LINK);
    check((await page.evaluate(() => document.documentElement.lang)) === o.lang, `${name}: the page is in "${o.lang}"`);
    await page.locator('[data-testid="part-toggle"]').click();
    await page.locator('[data-testid="part-start"]').fill(o.lang === "ar" ? "١:٣٠:٠٠" : "1:30:00");
    await page.locator('[data-testid="part-end"]').fill("2:00:00");
    await until(async () => (await page.locator('[data-testid="part-say"] b').count()) > 0);
    const m = await page.evaluate(() => {
      const box = document.querySelector('[data-testid="part-pick"]');
      const cut = [...box.querySelectorAll("*")].filter((e) => e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).display !== "inline" && e.tagName !== "INPUT" && !e.closest("svg"));
      const sizes = [...box.querySelectorAll("input, button")].map((e) => e.getBoundingClientRect().height);
      const text = [...box.querySelectorAll("span, b, p, input, button")].filter((e) => e.textContent.trim() || e.tagName === "INPUT").map((e) => parseFloat(getComputedStyle(e).fontSize));
      return { wide: document.documentElement.scrollWidth - innerWidth, cut: cut.map((e) => e.className), low: Math.min(...sizes), small: Math.min(...text) };
    });
    check(m.wide <= 0 && !m.cut.length, `${name}: nothing is cut off, no sideways scroll ${JSON.stringify(m)}`);
    if (o.big) check(m.low >= 48 && m.small >= 16, `${name}: letters >= 16 px, buttons >= 48 px`);
    await page.locator('[data-testid="part-go"]').scrollIntoViewIfNeeded();
    await shot(page, `part-${name}`);
    await page.locator('[data-testid="part-go"]').click();
    check((await until(() => sent.length === 1)) && sent[0].part?.start === 5400, `${name}: it starts with the part`);
    await ctx.close();
  }
  {
    // a project made from a part: where it is in the whole video, on the page and on every card
    const { ctx, page } = await open();
    let first = null;
    await page.route(new RegExp(`/api/share/${pid}(\\?|$)`), async (route) => {
      const r = await route.fetch();
      const d = await r.json();
      first = d.clips[0];
      await route.fulfill({ response: r, json: { ...d, part: PART } });
    });
    await page.route(`**/api/projects/${encodeURIComponent(pid)}/long`, async (route) => {
      const r = await route.fetch();
      await route.fulfill({ response: r, json: { ...(await r.json()), possible: false, raw_part: true, upload: { status: null } } });
    });
    await page.goto(`${base}/#/p/${encodeURIComponent(pid)}`, { waitUntil: "load" });
    await page.locator('[data-testid="sh-orig"]').first().waitFor({ timeout: 20000 });
    const time = (s) => { const x = Math.round(s); return `${Math.floor(x / 3600)}:${String(Math.floor((x % 3600) / 60)).padStart(2, "0")}:${String(x % 60).padStart(2, "0")}`; };
    const card = await page.locator(`.sh-card[data-clip="${first.id}"] [data-testid="sh-orig"]`).innerText();
    check(card.includes(time(PART.start + first.start)) && card.includes(time(PART.start + first.end)), `a card says its time in the full video: ${card}`);
    const line = await page.locator('[data-testid="part-line"]').first().innerText();
    check(line.includes("1:29:54") && line.includes("2:00:00") && line.includes("4:12:08"), `the page says which part it is: ${line.trim()}`);
    check(await until(() => page.locator('[data-testid="lv-part"]').isVisible()), "why there is no full video to upload");
    await shot(page, "part-project");
    await ctx.close();
  }
} finally {
  await browser.close();
}
if (failures.length) console.error(`PART FAILED: ${failures.length}`);
else console.log("PART OK");
await fx.done(failures.length ? 1 : 0);
