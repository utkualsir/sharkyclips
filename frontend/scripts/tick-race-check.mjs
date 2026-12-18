// 1.2.112: the Share board's ticks with a slow, out-of-order server. "Select all" -> "Select none" failed now and
// then on slow CI runners: an older board answer that arrived late replaced a newer one, the ticks looked undone and
// the next click on the same button did the opposite. Here every board answer is held back for a random time (seeded),
// so late answers arrive in the wrong order on purpose; what you clicked last must always win.
//   node frontend/scripts/tick-race-check.mjs <app-url> <project-id> [rounds=12] [seed=1]
import { createRequire } from "node:module";
import { isolate, restoreDeck } from "./fixture-state.mjs";
import { apiHeaders } from "./api-token.mjs";

const { chromium } = createRequire(import.meta.url)("playwright");
const [base0, pid, rounds0 = "12", seed0 = "1"] = process.argv.slice(2);
if (!base0 || !pid) {
  console.error("usage: node scripts/tick-race-check.mjs <app-url> <project-id> [rounds] [seed]");
  process.exit(2);
}
const base = base0.replace(/\/$/, "");
const P = encodeURIComponent(pid);
const H = await apiHeaders(base);
const fx = await isolate(base, H, { mode: "easy", project: pid });
const deck0 = Object.fromEntries(((await (await fetch(`${base}/api/deck/${P}`)).json()).cards || []).filter((c) => c.decision).map((c) => [c.id, c.decision]));
let s = Number(seed0) >>> 0 || 1;
const rnd = () => ((s = (s * 1664525 + 1013904223) >>> 0), s / 2 ** 32);
const browser = await chromium.launch({ channel: process.env.LAYOUT_CHANNEL || "msedge", headless: true });
const bad = [];
try {
  for (let i = 1; i <= Number(rounds0); i++) {
    await restoreDeck(base, H, P, {}); // the best clips ticked, the others not: both directions happen
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    await ctx.addInitScript(() => {
      localStorage.setItem("sc-lang", "en");
      localStorage.setItem("sc-ui-mode", "easy");
      sessionStorage.setItem("sc-splash-shown", "1");
    });
    const page = await ctx.newPage();
    await page.goto(`${base}/#/p/${P}`, { waitUntil: "load" });
    await page.waitForSelector(".share-grid .sh-card");
    // from here every answer of the board comes late, each by another amount
    let held = 0;
    await page.route(`**/api/share/${P}`, async (route) => {
      held++;
      const r = await route.fetch().catch(() => null);
      if (!r) return route.abort().catch(() => {});
      await new Promise((f) => setTimeout(f, rnd() * 900));
      await route.fulfill({ response: r }).catch(() => {});
    });
    const nudge = () => page.evaluate(() => window.dispatchEvent(new CustomEvent("sc-share-changed"))); // as a finished job does
    const all = page.locator('[data-testid="share-select-all"]');
    const state = () => page.evaluate(() => [...document.querySelectorAll('[data-testid="sh-tick"]')].map((e) => e.checked));
    const steps = [];
    let want = null;
    for (let k = 0; k < 4; k++) {
      await nudge();
      const on = (await all.getAttribute("data-all")) !== "1";
      if (want !== null && on === want) steps.push(`click ${k}: the button flipped by itself`);
      await all.click();
      want = on;
      await page.waitForTimeout(rnd() * 500);
      await nudge();
      const now = await state();
      if (!now.every((x) => x === want)) steps.push(`after click ${k} (${want ? "all" : "none"}): ${now.map(Number).join("")}`);
      await page.waitForTimeout(rnd() * 700);
    }
    await page.waitForTimeout(1500); // every held answer is in
    const end = await state();
    if (!end.every((x) => x === want)) steps.push(`at the end (${want ? "all" : "none"}): ${end.map(Number).join("")}`);
    if (held < 6) steps.push(`only ${held} board answers were held back: the check proves nothing`);
    const server = (await (await fetch(`${base}/api/deck/${P}`)).json()).cards.map((c) => c.decision);
    if (!server.every((d) => d === (want ? "pick" : "skip"))) steps.push(`the server kept ${server.join(",")}`);
    console.log(`${steps.length ? "FAIL" : "ok  "} round ${i}${steps.length ? `: ${steps.join("; ")}` : ""}`);
    if (steps.length) bad.push(i);
    await ctx.close();
  }
} catch (e) {
  bad.push(String(e));
  console.error(e);
}
await browser.close();
await restoreDeck(base, H, P, deck0).catch(() => {});
console.log(bad.length ? `TICK RACE: ${bad.length} round(s) failed` : "TICK RACE OK");
await fx.done(bad.length ? 1 : 0);
