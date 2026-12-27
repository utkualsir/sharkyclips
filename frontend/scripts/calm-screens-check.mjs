// 1.2.137: the calm start page, clip screen and share window.
//   node frontend/scripts/calm-screens-check.mjs <app-url> <project-id> [screenshot-dir]
// On the layout fixture server, in all 12 languages (normal and large text), measured in the page:
//   * start page at 1280x720: the title, the video box and the line under it need no scrolling, "Video from photos" is
//     in sight too; gold only on the video box; "Options" is closed and says what is set inside; the sample shows only to
//     somebody without a video
//   * clip screen: the number on Share = the ticked clips = the number above; the long video is named in words of its
//     own; Share can be pressed after scrolling to the very end; a card's "..." menu opens inside the window
//   * share window: the Share button can be pressed at once, and still after the list was scrolled to its end;
//     with several clips their little pictures are in sight above it
//   * after 1.2.137: "Share only this clip" sends that clip and nothing else, also when it is the only ticked one and
//     the long video is ticked; when only the long video goes there are 10 seconds of Undo too, on all three ways
//     (the big button with clips that can't go, the big button with no clip ticked, the long video's own button)
import { createRequire } from "node:module";
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { isolate } from "./fixture-state.mjs";
import { apiHeaders } from "./api-token.mjs";

const { chromium } = createRequire(import.meta.url)("playwright");
const [base0, pid, shotDir] = process.argv.slice(2);
if (!base0 || !pid) {
  console.error("usage: node scripts/calm-screens-check.mjs <app-url> <project-id> [screenshot-dir]");
  process.exit(2);
}
const base = base0.replace(/\/$/, "");
if (shotDir) mkdirSync(shotDir, { recursive: true });
const P = encodeURIComponent(pid);
const H = await apiHeaders(base);
const fx = await isolate(base, H, { mode: "easy", project: pid });
const failures = [];
const check = (ok, what) => {
  console.log(`${ok ? "ok  " : "FAIL"} ${what}`);
  if (!ok) failures.push(what);
};
const id = (x) => `[data-testid="${x}"]`;
const LANGS = (process.env.CALM_LANGS || "en,tr,es,pt,de,fr,hu,ru,ar,zh,ja,pl").split(",");
{
  // the ticks once, before anything is looked at (isolate() puts them back)
  const cards = (await (await fetch(`${base}/api/deck/${P}`)).json()).cards.map((c) => c.id);
  const r = await fetch(`${base}/api/deck/${P}/check`, { method: "POST", headers: { ...H, "Content-Type": "application/json" }, body: JSON.stringify({ clips: cards.slice(0, 3), on: true }) });
  if (!r.ok) throw new Error(`ticks: HTTP ${r.status}`);
}
const browser = await chromium.launch({ channel: process.env.LAYOUT_CHANNEL || "msedge", headless: true });

/** `rows` = the start page's list of videos ([] = somebody new). The fixture's bar "a post waits for its last step" stays. */
async function open({ lang = "en", big = false, w = 1280, h = 720, hash = "#/", ready = id("home-row"), rows } = {}) {
  const ctx = await browser.newContext({ viewport: { width: w, height: h } });
  await ctx.addInitScript((l) => {
    localStorage.setItem("sc-lang", l);
    localStorage.setItem("sc-ui-mode", "easy");
    localStorage.setItem("sc-motion", "reduce");
    sessionStorage.setItem("sc-splash-shown", "1");
  }, lang);
  const page = await ctx.newPage();
  page.setDefaultTimeout(15000);
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  // the server's language wins over the browser's: answered here, so nothing has to be put back
  await page.route("**/api/settings", async (route) => {
    if (route.request().method() !== "GET") return route.continue();
    const r = await route.fetch();
    await route.fulfill({ response: r, json: { ...(await r.json()), ui_language: lang } });
  });
  await page.route("**/api/easy/settings", async (route) => {
    if (route.request().method() !== "GET") return route.continue();
    const r = await route.fetch();
    await route.fulfill({ response: r, json: { ...(await r.json()), big } });
  });
  // YouTube connected, as far as the long video is concerned: only then it can be ticked
  let picked = false;
  await page.route(/\/long(\/pick)?$/, async (route) => {
    const post = route.request().method() !== "GET";
    if (post) picked = !!route.request().postDataJSON().on;
    const r = await route.fetch(post ? { url: route.request().url().replace(/\/pick$/, ""), method: "GET", postData: undefined } : {});
    await route.fulfill({ response: r, json: { ...(await r.json()), connected: true, picked } });
  });
  if (rows) await page.route("**/api/easy/projects", (route) => (route.request().method() === "GET" ? route.fulfill({ json: rows }) : route.continue()));
  await page.goto(`${base}/${hash}`, { waitUntil: "load" });
  await page.locator(ready).first().waitFor();
  await page.waitForTimeout(400);
  if (big) await page.locator('html[data-big="on"]').waitFor({ state: "attached" });
  return { ctx, page, errors };
}
const shot = (page, name) => shotDir && page.screenshot({ path: join(shotDir, `${name}.png`) });
/** Really there for a mouse: inside the window, nothing on top of it (its middle and both ends). */
const pressable = (page, sel) =>
  page.locator(sel).first().evaluate((e) => {
    const r = e.getBoundingClientRect();
    if (r.width < 4 || r.top < 0 || r.left < 0 || r.bottom > innerHeight + 0.5 || r.right > innerWidth + 0.5) return `outside the window: ${Math.round(r.top)}-${Math.round(r.bottom)} of ${innerHeight}`;
    for (const x of [r.left + 6, r.left + r.width / 2, r.right - 6]) {
      const at = document.elementFromPoint(x, r.top + r.height / 2);
      if (!at || !(e === at || e.contains(at))) return `covered by ${at?.className || at?.tagName}`;
    }
    return "";
  });
const numbers = (s) => (s.match(/\p{Nd}+/gu) || []).map((n) => Number([...n].map((c) => "٠١٢٣٤٥٦٧٨٩".indexOf(c)).every((x) => x >= 0) ? [...n].map((c) => "٠١٢٣٤٥٦٧٨٩".indexOf(c)).join("") : n));

try {
  // four pages at a time: they only look at the server's data, nothing is changed
  const looks = LANGS.flatMap((lang) => [false, true].map((big) => ({ lang, big })));
  const one = async ({ lang, big }) => {
      const tag = `${lang}${big ? ", large text" : ""}`;
      // ------------------------------------------------------------ the start page
      const { ctx, page, errors } = await open({ lang, big });
      const at = await page.evaluate(() => {
        const b = (s) => document.querySelector(s)?.getBoundingClientRect();
        const row = [...document.querySelector('[data-testid="home-row"]').children].filter((e) => e.checkVisibility()).map((e) => e.getBoundingClientRect());
        const h1 = b("main h1"), end = b('[data-testid="home-row"]'), photos = b('[data-testid="sl-home"]');
        return {
          top: h1.top, bottom: end.bottom, photos: photos.bottom, high: photos.height, view: innerHeight,
          lines: new Set(row.map((r) => Math.round(r.top + r.height / 2))).size,
          wide: document.documentElement.scrollWidth - innerWidth, sample: !!document.querySelector('[data-tour="sample"]'),
        };
      });
      check(at.top >= 0 && at.bottom <= at.view, `${tag}: title, box and line fit 1280x720 (${Math.round(at.top)}-${Math.round(at.bottom)})`);
      check(at.photos <= at.view && at.high >= 40, `${tag}: "Video from photos" is in sight (${Math.round(at.photos)})`);
      check(at.lines === 1, `${tag}: language, bleep and Options stand in one line (${at.lines})`);
      check(at.wide <= 1, `${tag}: nothing is wider than the window`);
      check(!at.sample, `${tag}: no sample video for somebody who has videos`);
      if (lang === "tr" || lang === "ar") await shot(page, `calm-home-${lang}${big ? "-big" : ""}`);
      // ------------------------------------------------------------ the clip screen and the share window
      await page.goto(`${base}/#/p/${P}`);
      await page.locator(".share-grid .sh-card").first().waitFor();
      await page.waitForTimeout(300);
      const says = await page.evaluate(() => {
        const q = (s) => document.querySelector(`[data-testid="${s}"]`)?.innerText ?? "";
        return { above: q("share-picked"), button: q("share-everywhere"), ticked: document.querySelectorAll('[data-testid="sh-tick"]:checked').length };
      });
      const n = numbers(says.button);
      // one clip: some languages write "this clip" / a word instead of a number
      check((n.length ? n[0] : 1) === says.ticked && numbers(says.above).includes(says.ticked), `${tag}: the numbers agree (${says.ticked} ticked, "${says.above}", "${says.button.trim()}")`);
      await page.evaluate(() => scrollTo(0, document.documentElement.scrollHeight));
      await page.waitForTimeout(250);
      const down = await pressable(page, id("share-everywhere"));
      check(!down, `${tag}: Share can be pressed at the very end of the page${down ? ` (${down})` : ""}`);
      await page.locator(id("share-go")).click();
      await page.locator(id("shs-go")).waitFor();
      await page.waitForTimeout(350);
      const now = await pressable(page, id("shs-go"));
      await page.evaluate(() => document.querySelectorAll(".shs, .shs *").forEach((e) => (e.scrollTop = 99999)));
      const end = await pressable(page, id("shs-go"));
      check(!now && !end, `${tag}: the share window's button is always in sight (${now || end || "yes"})`);
      check(await page.locator(id("shs-confirm")).first().waitFor({ timeout: 8000 }).then(() => true, () => false), `${tag}: what will happen stands next to it`);
      const strip = await page.evaluate(() => {
        document.querySelectorAll(".shs, .shs *").forEach((e) => (e.scrollTop = 0));
        const x = document.querySelector(".shs-strip-x").getBoundingClientRect();
        return { room: Math.round(document.querySelector(".shs-foot").getBoundingClientRect().top - document.querySelector(".shs-strip").getBoundingClientRect().bottom), round: Math.abs(x.width - x.height) < 1 };
      });
      check(strip.room >= 0 && strip.round, `${tag}: the clips' little pictures stand above the Share line, their x is round (${strip.room} px, ${strip.round})`);
      if (lang === "tr" || lang === "de") await shot(page, `calm-sheet-${lang}${big ? "-big" : ""}`);
      check(!errors.length, `${tag}: no page errors (${errors.slice(0, 2).join(" | ")})`);
      await ctx.close();
  };
  await Promise.all(Array.from({ length: 4 }, async () => {
    for (let x; (x = looks.shift()); ) await one(x);
  }));

  // -------------------------------------------------------------- Options, gold, the sample
  {
    const { ctx, page } = await open({});
    const options = page.locator(id("home-options"));
    check((await options.getAttribute("aria-expanded")) === "false" && !(await page.locator("#ez-options").count()), "Options is closed at first");
    check(!(await page.locator(id("home-options-set")).count()), "and says nothing while nothing is set");
    await options.click();
    const inside = await page.locator("#ez-options").evaluate((e) => e.getBoundingClientRect().bottom - innerHeight);
    check(inside <= 0, `opened, all of it is in sight (${Math.round(inside)})`);
    await page.locator("#ez-options input").first().fill("Ace with Jett");
    await options.click();
    check((await page.locator(id("home-options-set")).innerText()).includes("Ace with Jett"), "closed again, it says what you wrote");
    const gold = await page.evaluate(() => {
      const probe = document.body.appendChild(document.createElement("i"));
      probe.style.color = "var(--gold)";
      const want = getComputedStyle(probe).color;
      probe.remove();
      return [...document.querySelectorAll("main *")].filter((e) => e.checkVisibility() && !e.closest(".ez-drop") && [getComputedStyle(e).backgroundColor, getComputedStyle(e).borderTopColor].includes(want) && getComputedStyle(e).borderTopWidth !== "0px").map((e) => e.className);
    });
    check(!gold.length, `gold is only on the video box (${gold.slice(0, 3).join(", ")})`);
    await ctx.close();
    const fresh = await open({ rows: [] });
    check((await fresh.page.locator(".ez-sample button").count()) === 1, "somebody without a video gets the sample");
    const y = await fresh.page.locator(id("home-row")).evaluate((e) => e.getBoundingClientRect().bottom);
    check(y <= 720, `and the first screen still fits (${Math.round(y)})`);
    await shot(fresh.page, "calm-home-new");
    await fresh.ctx.close();
  }

  // -------------------------------------------------------------- the long video next to the clips, a card's menu
  {
    const { ctx, page } = await open({ hash: `#/p/${P}`, ready: ".share-grid .sh-card" });
    const rows = await page.evaluate(() => {
      const at = {};
      for (const c of document.querySelectorAll(".share-grid .sh-card")) (at[Math.round(c.getBoundingClientRect().top)] ||= []).push(Math.round(c.querySelector('[data-testid="sh-bleep"]')?.getBoundingClientRect().bottom ?? -1));
      return Object.values(at).map((r) => r.filter((y) => y >= 0)).filter((r) => Math.max(...r) - Math.min(...r) > 1);
    });
    check(!rows.length, `the bleep switches of a row stand on one line ${JSON.stringify(rows)}`);
    const tick = page.locator(id("lv-tick"));
    {
      await tick.check();
      await page.locator(id("share-long")).waitFor();
      const [n, ticked] = [numbers(await page.locator(id("share-everywhere")).innerText())[0], await page.locator(`${id("sh-tick")}:checked`).count()];
      check(n === ticked, `with the long video ticked the button still counts the clips (${n} of ${ticked})`);
      await shot(page, "calm-board-long");
      await tick.setChecked(false);
      await page.locator(id("share-long")).waitFor({ state: "detached" });
      check(true, "without its tick the long video's line is gone");
    }
    // the main button's "no question" is its own: "Share only this clip" right after it opens the window again
    await page.route("**/publish", (route) => route.fulfill({ status: 400, json: { error: "caught by the check", hint: null } }));
    await page.locator(id("share-everywhere")).click();
    await page.locator(".shs").waitFor({ state: "detached" });
    await page.locator(".share-grid .sh-card").nth(1).locator(id("sh-edit-open")).click();
    await page.locator(id("ces-share")).click();
    check(await page.locator(id("shs-go")).waitFor({ timeout: 8000 }).then(() => true, () => false), "after the main button, Edit > Share only this clip still asks first");
    await page.keyboard.press("Escape");
    await page.locator(id("shs-go")).waitFor({ state: "detached" });
    check((await page.locator(`${id("share-to")} svg`).count()) === 4 && /YouTube.*TikTok|TikTok.*YouTube/.test(await page.locator("#share-to").textContent()), "next to the main button stands where it goes");
    // with the keyboard, upwards: what has the focus is never behind the Share line
    await page.evaluate(() => scrollTo(0, document.documentElement.scrollHeight));
    await page.locator(".share-grid .sh-card").nth(7).locator(id("sh-edit-open")).focus();
    const under = [];
    for (let i = 0; i < 24; i++) {
      await page.keyboard.press("Shift+Tab");
      const y = await page.evaluate(() => {
        const e = document.activeElement;
        return e.closest(".share-grid") ? Math.round(e.getBoundingClientRect().top - document.querySelector(".share-act").getBoundingClientRect().bottom) : 0;
      });
      if (y < 0) under.push(y);
    }
    check(!under.length, `Shift+Tab: the focus stays in sight below the Share line (${under.join(", ") || "yes"})`);
    for (const at of [0, 3]) {
      const card = page.locator(".share-grid .sh-card").nth(at);
      await card.locator(id("sh-card-more")).click();
      const lines = card.locator('[role="menuitem"]');
      check((await lines.count()) >= 2, `card ${at + 1}: "..." holds the rest (${(await lines.allInnerTexts()).map((x) => x.trim()).join(", ")})`);
      for (const i of [0, (await lines.count()) - 1]) {
        await lines.nth(i).evaluate((e) => (e.dataset.testid ||= "line"));
        const hidden = await lines.nth(i).evaluate((e) => {
          const r = e.getBoundingClientRect(), hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
          return !(hit && (e === hit || e.contains(hit)));
        });
        check(!hidden, `card ${at + 1}: line ${i + 1} is not cut off or covered`);
      }
      await page.keyboard.press("Escape");
    }
    await ctx.close();
  }

  // -------------------------------------------------------------- one clip alone, the long video alone (nothing is really sent)
  {
    const cards = (await (await fetch(`${base}/api/deck/${P}`)).json()).cards.map((c) => c.id);
    const ticks = async (clips, on) => {
      if (!clips.length) return;
      const r = await fetch(`${base}/api/deck/${P}/check`, { method: "POST", headers: { ...H, "Content-Type": "application/json" }, body: JSON.stringify({ clips, on }) });
      if (!r.ok) throw new Error(`ticks: HTTP ${r.status}`);
    };
    /** The clip screen with the long video ticked. `none`: no clip can go anywhere. `sent` = what the page asked the server for. */
    const board = async ({ clips, none = false }) => {
      await ticks(cards, false);
      await ticks(clips, true);
      const o = await open({ hash: `#/p/${P}`, ready: ".share-grid .sh-card" });
      const { page } = o;
      const sent = [];
      let plan = null;
      let sharing = false;
      const viewOf = async (route) => {
        const r = await route.fetch({ url: `${base}/api/projects/${P}/long`, method: "GET", postData: undefined });
        const v = await r.json();
        return { response: r, json: { ...v, connected: true, picked: !sharing, upload: { ...v.upload, status: "review", share: sharing } } };
      };
      await page.route(/\/long$/, async (route) => route.fulfill(await viewOf(route)));
      await page.route(/\/long\/(share|unshare)$/, async (route) => {
        sharing = route.request().url().endsWith("/share");
        sent.push(`long ${sharing ? `share ${route.request().postDataJSON().undo_s}` : "unshare"}`);
        await route.fulfill(await viewOf(route));
      });
      await page.route(/\/api\/share\/[^/]+\/plan$/, async (route) => {
        const r = await route.fetch();
        plan = await r.json();
        if (none) plan = { ...plan, count: 0, rows: plan.rows.map((x) => ({ ...x, platforms: [], problems: [], left: {} })) };
        await route.fulfill({ response: r, json: plan });
      });
      await page.route(/\/api\/share\/[^/]+\/publish$/, (route) => {
        sent.push(`clips ${route.request().postDataJSON().clips.join("+")}`);
        return route.fulfill({ json: { batch: { id: "b1", state: "waiting", go_at: Date.now() / 1000 + 10, rows: [] }, plan } });
      });
      await page.route(/\/batch\/(undo|go)$/, (route) => route.fulfill({ json: { batch: null } }));
      await page.reload();
      await page.locator(".share-grid .sh-card").first().waitFor();
      await page.locator(`${id("lv-tick")}:checked`).waitFor();
      // (an answer still on its way when the window closes would fail the whole check)
      const bye = () => page.unrouteAll({ behavior: "ignoreErrors" }).then(() => o.ctx.close());
      return { page, sent, bye };
    };
    const undo = ".shs-undo-btn";
    const seen = (page, sel, ms = 8000) => page.locator(sel).first().waitFor({ timeout: ms }).then(() => true, () => false);
    const one = cards[0];

    // the only ticked clip, from its Edit window
    {
      const { page, sent, bye } = await board({ clips: [one] });
      await page.locator(`.sh-card[data-clip="${one}"]`).locator(id("sh-edit-open")).click();
      await page.locator(id("ces-share")).click();
      await page.locator(`${id("shs-go")}:not([disabled])`).waitFor();
      check(!(await page.locator(id("shs-long")).count()), "Share only this clip: the window doesn't add the long video");
      await shot(page, "calm-only-this-clip");
      await page.locator(id("shs-go")).click();
      check(await seen(page, undo), "Share only this clip: the 10 seconds start");
      await page.locator(undo).click();
      await page.locator(id("shs-go")).waitFor();
      check(sent.join(", ") === `clips ${one}`, `Share only this clip sends that clip alone (${sent.join(", ")})`);
      await bye();
    }
    // the same clip by the board's own way: the long video is ticked, so it goes along, and Undo takes both back
    {
      const { page, sent, bye } = await board({ clips: [one] });
      await page.locator(id("share-go")).click();
      await page.locator(`${id("shs-go")}:not([disabled])`).waitFor();
      check((await page.locator(id("shs-long")).count()) === 1, "Check first: the ticked long video goes along, and the window says so");
      await page.locator(id("shs-go")).click();
      await page.locator(undo).click();
      await page.locator(id("shs-go")).waitFor();
      check(sent.join(", ") === `clips ${one}, long share 10, long unshare`, `Check first, then Undo: both are taken back (${sent.join(", ")})`);
      await bye();
    }
    // the big button, no clip can go anywhere: only the long video goes
    for (const press of ["undo", "now"]) {
      const { page, sent, bye } = await board({ clips: [one], none: true });
      await page.locator(id("share-everywhere")).click();
      const there = await seen(page, undo);
      check(there, `only the long video goes: Undo is there (${press})`);
      if (there) {
        await shot(page, "calm-long-undo");
        const says = await page.locator(".shs-count").innerText();
        const head = await page.locator("#shs-title").innerText();
        check(/long video/i.test(says) && /long video/i.test(head), `and the window says what goes ("${head}": "${says.split("\n").find((x) => /[a-z]{4}/i.test(x))}")`);
        await page.locator(press === "undo" ? undo : ".shs-count-btns .btn-ghost").click();
        if (press === "undo") await page.locator(".modal-share").waitFor({ state: "detached" });
        else await page.locator(id("shs-result")).waitFor();
      }
      const want = press === "undo" ? "long share 10, long unshare" : "long share 10, long share 0";
      check(sent.join(", ") === want, `only the long video goes, ${press}: ${sent.join(", ")}`);
      await bye();
    }
    // no clip ticked: the big button, and the long video's own button (which asks first)
    for (const way of ["button", "card"]) {
      const { page, sent, bye } = await board({ clips: [] });
      if (way === "button") await page.locator(id("share-everywhere")).click();
      else {
        await page.locator(id("lv-share")).click();
        await page.locator(id("lv-ask-yes")).click();
      }
      const back = page.locator(".toasts button", { hasText: "Undo" });
      const there = await back.waitFor({ timeout: 8000 }).then(() => true, () => false);
      check(there, `the long video alone (${way}): Undo is there`);
      if (there) await back.click();
      await page.waitForTimeout(300);
      check(sent.join(", ") === "long share 10, long unshare", `the long video alone (${way}), then Undo: ${sent.join(", ")}`);
      await bye();
    }
  }
} catch (e) {
  failures.push(String(e));
  console.error(e);
}
await browser.close();
console.log(failures.length ? `CALM SCREENS: ${failures.length} problem(s)` : "CALM SCREENS OK");
await fx.done(failures.length ? 1 : 0);
