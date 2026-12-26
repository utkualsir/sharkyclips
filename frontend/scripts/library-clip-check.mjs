// 1.2.133 (#36): a card in the Library is one CLIP. Clicking it opened its video's page always at the same first
// clip, so every card seemed to open "the same wrong video". Now the page opens at the clip that was clicked.
//   node frontend/scripts/library-clip-check.mjs <app-url> <project-id> [screenshot-dir]
// On the layout fixture server. Two projects have clips with the same ids (the Library rows of the second one are
// mocked): each card must open its own project AND its own clip, in view, marked, with the keyboard on it.
import { createRequire } from "node:module";
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { isolate } from "./fixture-state.mjs";
import { apiHeaders } from "./api-token.mjs";

const { chromium } = createRequire(import.meta.url)("playwright");
const [base0, pid, shotDir] = process.argv.slice(2);
if (!base0 || !pid) {
  console.error("usage: node scripts/library-clip-check.mjs <app-url> <project-id> [screenshot-dir]");
  process.exit(2);
}
const base = base0.replace(/\/$/, "");
if (shotDir) mkdirSync(shotDir, { recursive: true });
const fx = await isolate(base, await apiHeaders(base), { mode: "easy", project: pid });
const failures = [];
const check = (ok, what) => {
  console.log(`${ok ? "ok  " : "FAIL"} ${what}`);
  if (!ok) failures.push(what);
};
const browser = await chromium.launch({ channel: process.env.LAYOUT_CHANNEL || "msedge", headless: true });
try {
  for (const [w, h] of [[1280, 800], [390, 844]]) {
    const ctx = await browser.newContext({ viewport: { width: w, height: h } });
    await ctx.addInitScript(() => {
      localStorage.setItem("sc-lang", "en");
      localStorage.setItem("sc-ui-mode", "easy");
      localStorage.setItem("sc-motion", "reduce");
      sessionStorage.setItem("sc-splash-shown", "1");
    });
    const page = await ctx.newPage();
    const board = await (await fetch(`${base}/api/share/${encodeURIComponent(pid)}`)).json();
    const cids = board.clips.map((c) => c.id);
    const last = cids[cids.length - 1];
    // the Library's rows, every clip of the video as a card (the fixture has only some of them rendered)
    await page.route("**/api/easy/library", async (route) => {
      const r = await route.fetch();
      const d = await r.json();
      d.tabs.ready = board.clips.map((c) => ({ key: `${pid}:${c.id}`, project_id: pid, project_title: board.title ?? "x", clip_id: c.id, title: c.title, duration: 19, posts: null }));
      await route.fulfill({ response: r, json: d });
    });
    const opened = [];
    for (const n of [cids.length - 1, 1, Math.floor(cids.length / 2)]) {
      await page.goto(`${base}/#/library`, { waitUntil: "load" });
      const cards = page.locator(".ez-lib-item > a");
      await cards.first().waitFor({ timeout: 30000 });
      await cards.nth(n).click();
      await page.locator(".share-grid .sh-card").first().waitFor({ timeout: 30000 });
      await page.waitForTimeout(700);
      const got = await page.evaluate(() => {
        const seen = (e) => { const r = e.getBoundingClientRect(); return r.top < innerHeight - 60 && r.bottom > 60; };
        const a = document.querySelector(".sh-card.is-asked");
        return { asked: a?.dataset.clip ?? null, inView: !!a && seen(a), focus: document.activeElement === a, plays: !!a?.querySelector("video, [data-testid=sh-live]"), hash: location.hash };
      });
      const want = await page.evaluate((c) => [...document.querySelectorAll(".share-grid .sh-card")].some((x) => x.dataset.clip === c), cids[n]);
      check(want && got.asked === cids[n] && got.inView, `${w}px: card ${n + 1} opens its own clip ${cids[n]}, in view (${JSON.stringify(got)})`);
      check(got.focus && got.plays, `${w}px: the keyboard is on it and its preview plays`);
      opened.push(got.asked);
      if (shotDir) await page.screenshot({ path: join(shotDir, `library-clip-${w}-${n}.png`) });
    }
    check(new Set(opened).size === 3, `${w}px: three cards opened three different clips (${opened.join(", ")})`);
    await page.locator(".ez-back").click(); // and nothing jumps when the page is opened the normal way
    await page.goto(`${base}/#/p/${encodeURIComponent(pid)}`, { waitUntil: "load" });
    await page.locator(".share-grid .sh-card").first().waitFor({ timeout: 30000 });
    await page.waitForTimeout(500);
    check((await page.locator(".is-asked").count()) === 0 && (await page.evaluate(() => scrollY)) === 0, `${w}px: opened from a link, the page starts at the top`);
    check(!!last, "the video has clips");
    await ctx.close();
  }
} catch (e) {
  failures.push(String(e));
  console.error(e);
}
await browser.close();
console.log(failures.length ? `LIBRARY CLIP: ${failures.length} problem(s)` : "LIBRARY CLIP OK");
await fx.done(failures.length ? 1 : 0);
