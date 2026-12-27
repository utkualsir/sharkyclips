// 1.2.102 phase 2: the one simple screen, the ticks, the per-clip slow-motion replay, the stuck-game note.
//   node frontend/scripts/simple-flow-check.mjs <app-url> <project-id> [screenshot-dir]
// On the layout fixture server (layout-fixture.py; its c11 has a 4-kill multikill, not shared):
//   * 1280x800, in all 3 looks (Classic / Ocean / High contrast) and light + dark: the project page shows the
//     title, Share and the first clip cards without scrolling; no Pro switch anywhere; the card has only
//     preview, score, title, tick box and Edit
//   * 1.2.137 (the calm screens have their own check: calm-screens-check.mjs): a card shows only its few controls
//   * the best clips come ticked; "Select none" turns Share off (nothing goes by itself); "Select all" on again;
//     a reload keeps the ticks
//   * Edit: the slow-motion replay switch is off; switched on it is on for THAT clip only and the live preview
//     plays the replay (data-replaying); off again restores it; a clip without a big moment can't switch it on
//   * the stuck-game note shows while a video is worked on (the view is mocked: the server's rule is tested in
//     test_simple_flow.py) and not when it isn't
//   * Settings: the top has accounts, content language, app language, theme, folder; "Advanced" is closed and
//     opens; the full-tools view opens from it and its "Back" button returns to the simple screen
//   * 1.2.127: a video being sent stays visible after a look at another page, and so does its error
//   * 1.2.129: the board's "More" menu works with the arrow keys; in high contrast the focus is a thick outline
//   * every UI language: the board, the Edit sheet and the Advanced section show no missing text keys
// Everything it changes is put back (fixture-state.mjs).
import { createRequire } from "node:module";
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { isolate, restoreDeck } from "./fixture-state.mjs";
import { apiHeaders } from "./api-token.mjs";

const req = createRequire(import.meta.url);
const { chromium } = req("playwright");
const [base0, pid, shotDir] = process.argv.slice(2);
if (!base0 || !pid) {
  console.error("usage: node scripts/simple-flow-check.mjs <app-url> <project-id> [screenshot-dir]");
  process.exit(2);
}
const base = base0.replace(/\/$/, "");
if (shotDir) mkdirSync(shotDir, { recursive: true });
const P = encodeURIComponent(pid);
const H = await apiHeaders(base);
const fx = await isolate(base, H, { mode: "easy", project: pid });
const deck0 = Object.fromEntries(((await (await fetch(`${base}/api/deck/${P}`)).json()).cards || []).filter((c) => c.decision).map((c) => [c.id, c.decision]));
const failures = [];
const check = (ok, what) => {
  console.log(`${ok ? "ok  " : "FAIL"} ${what}`);
  if (!ok) failures.push(what);
};
const LANGS = ["en", "tr", "es", "pt", "de", "fr", "hu", "ru", "ar", "zh", "ja", "pl"];
const browser = await chromium.launch({ channel: process.env.LAYOUT_CHANNEL || "msedge", headless: true });

async function open({ lang = "en", theme = "light", preset = "classic", hash = `#/p/${P}`, w = 1280, h = 800 } = {}) {
  const ctx = await browser.newContext({ viewport: { width: w, height: h } });
  await ctx.addInitScript(([l, t, pr]) => {
    localStorage.setItem("sc-lang", l);
    localStorage.setItem("sc-theme", t);
    localStorage.setItem("sc-ui-mode", "easy");
    localStorage.setItem("sc-personal", JSON.stringify({ p: { v: 1, preset: pr, mode: t, accent: null, titlebar: false, autofix: true, colors: { dark: {}, light: {} }, at: 0 } }));
    localStorage.setItem("sc-motion", "reduce");
    sessionStorage.setItem("sc-splash-shown", "1");
  }, [lang, theme, preset]);
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  await page.goto(`${base}/${hash}`, { waitUntil: "load" });
  return { ctx, page, errors };
}
const missingKeys = (page) =>
  page.evaluate(() => [...document.body.innerText.matchAll(/\b(?:ces|pick|stuck|ss|fx|share|swipe)\.[a-z_]+\b/g)].map((m) => m[0]));

try {
  // ---------------------------------------------------------------- 1. the first view at 1280x800
  for (const preset of ["classic", "ocean", "contrast"]) {
    for (const theme of ["light", "dark"]) {
      const { ctx, page } = await open({ theme, preset });
      await page.waitForSelector(".share-grid .sh-card", { timeout: 30000 });
      await page.waitForTimeout(500);
      const go = await page.locator('[data-testid="share-everywhere"]').boundingBox();
      const first = await page.locator(".share-grid .sh-card").first().boundingBox();
      const tag = `${preset}/${theme}`;
      check(!!go && go.y + go.height <= 800 && go.y >= 0, `${tag}: Share is on the first screen (1280x800)`);
      check(!!first && first.y < 800 - 200, `${tag}: the first clip cards show without scrolling (top ${Math.round(first?.y ?? -1)})`);
      check(!(await page.locator(".pro-switch").count()), `${tag}: no Pro switch`);
      if (preset === "classic" && theme === "light") {
        const card = page.locator(".share-grid .sh-card").first();
        check((await card.locator('[data-testid="sh-edit-open"]').count()) === 1, "a card has one Edit button");
        // 1.2.137: tick, score and play on the picture, bleep switch, Edit and "..."; everything else is inside "..."
        const seen = await card.locator("button, a, input, select").evaluateAll((els) => els.filter((e) => e.checkVisibility()).map((e) => e.dataset.testid || e.getAttribute("role") || e.className));
        check(seen.join() === "sh-tick,sh-score,sh-play,switch,sh-edit-open,sh-card-more", `a card shows only its few controls (${seen.join(", ")})`);
        check(!(await card.locator(".to-wrap, .tlo, [data-testid='sh-manual'], [data-testid='sh-by-self']").count()), "a card has no title options or upload button in the open");
        check(!(await page.locator('[data-testid="swipe-offer"]').count()), "no Quick pick banner on the board (it is in More)");
        if (shotDir) await page.screenshot({ path: join(shotDir, "simple-1280x800.png") });
      }
      await ctx.close();
    }
  }

  // ---------------------------------------------------------------- 2. the ticks
  {
    const { ctx, page, errors } = await open();
    await page.waitForSelector(".share-grid .sh-card");
    // 1.2.112: every wait is for a real state (the screen's ticks, what the server stored), never a fixed pause
    const stored = async (want) => {
      for (let i = 0; i < 150; i++) {
        const cards = (await (await fetch(`${base}/api/deck/${P}`)).json()).cards;
        if (want(cards)) return true;
        await new Promise((f) => setTimeout(f, 100));
      }
      return false;
    };
    const state = () =>
      page.evaluate(() => ({
        all: document.querySelector('[data-testid="share-select-all"]')?.getAttribute("data-all"),
        ticks: [...document.querySelectorAll('[data-testid="sh-tick"]')].map((e) => `${e.closest(".sh-card").dataset.clip}:${Number(e.checked)}`).join(" "),
      }));
    const ticks = () => page.locator('[data-testid="sh-tick"]').evaluateAll((els) => els.filter((e) => e.checked).length);
    check((await ticks()) > 0, "the best clips come ticked");
    const off = async () => (await page.locator('[data-testid="share-go"]').isDisabled()) && (await page.locator('[data-testid="share-everywhere"]').isDisabled());
    check(!(await page.locator('[data-testid="share-go"]').isDisabled()) && !(await page.locator('[data-testid="share-everywhere"]').isDisabled()), "Share is on with ticked clips");
    const all = page.locator('[data-testid="share-select-all"]');
    if ((await all.getAttribute("data-all")) !== "1") await all.click(); // Select all
    await page.waitForSelector('[data-testid="share-select-all"][data-all="1"]');
    check(await stored((c) => c.every((x) => x.decision === "pick")), `Select all: the server has every clip (${JSON.stringify(await state())})`);
    // the board read the server's answer: all are still ticked (the best one used to lose its tick here)
    await Promise.all([
      page.waitForResponse((r) => r.url().endsWith(`/api/share/${P}`) && r.ok()),
      page.evaluate(() => window.dispatchEvent(new CustomEvent("sc-share-changed"))),
    ]);
    check((await state()).all === "1", `still "Select none" after the board was read again (${JSON.stringify(await state())})`);
    await all.click(); // Select none
    await page
      .waitForFunction(() => ![...document.querySelectorAll('[data-testid="sh-tick"]')].some((e) => e.checked), null, { timeout: 10000 })
      .catch(async () => check(false, `Select none left ticks: ${JSON.stringify(await state())}`));
    check(await stored((c) => c.every((x) => x.decision === "skip")), "Select none: the server has it");
    check(await off(), "nothing ticked: Share is off (no 'every new clip')");
    await page.reload({ waitUntil: "load" });
    await page.waitForSelector('[data-testid="share-select-all"][data-all="0"]');
    check((await ticks()) === 0 && (await off()), "after a reload: still nothing ticked, Share still off");
    await page.locator('[data-testid="sh-tick"]').first().check();
    const on = await page.waitForSelector('[data-testid="share-everywhere"]:not([disabled])', { timeout: 10000 }).then(() => true, () => false);
    check(on, "one tick: Share is on again");
    check(!errors.length, `no page errors (${errors.slice(0, 2).join(" | ")})`);
    await ctx.close();
    await restoreDeck(base, H, P, deck0);
  }

  // ---------------------------------------------------------------- 3. Edit: the slow-motion replay switch
  {
    const { ctx, page, errors } = await open();
    await page.waitForSelector(".share-grid .sh-card");
    const live = async (cid) => (await (await fetch(`${base}/api/projects/${P}/candidates/${cid}/live`)).json()).live.replay;
    check((await live("c11")).possible && !(await live("c11")).on, "c11: a big moment, replay off by default");
    await page.locator('.sh-card[data-clip="c11"] [data-testid="sh-edit-open"]').click();
    await page.waitForSelector('[data-testid="clip-edit"] [data-testid="ces-live"][data-live="ready"]', { timeout: 20000 });
    const sw = page.locator('[data-testid="ces-replay"] [role="switch"]');
    check((await sw.getAttribute("aria-checked")) === "false", "the switch is off");
    await sw.click();
    await page.waitForSelector('[data-testid="ces-live"][data-replays="1"]', { timeout: 20000 }).catch(() => {});
    check((await page.locator('[data-testid="ces-live"]').getAttribute("data-replays")) === "1", "switched on: the preview plan has the replay");
    const seen = await page.waitForSelector('[data-testid="ces-live"][data-replaying="1"]', { timeout: 15000 }).then(() => true, () => false);
    check(seen, "the live preview plays the replay (slow motion) at once");
    if (seen && shotDir) await page.screenshot({ path: join(shotDir, "simple-replay.png") });
    check((await live("c11")).on && !(await live("c12")).on, "only c11 has it; c12 stays off");
    await sw.click();
    await page.waitForSelector('[data-testid="ces-live"][data-replays="0"]', { timeout: 20000 }).catch(() => {});
    check(!(await live("c11")).on, "switched off again");
    await fetch(`${base}/api/easy/clips/${P}/c11/edit`, { method: "POST", headers: { ...H, "Content-Type": "application/json" }, body: JSON.stringify({ replay: null }) });
    await page.keyboard.press("Escape");
    // a clip without a big moment: the switch can't be turned on and says why
    await page.locator('.sh-card[data-clip="c12"] [data-testid="sh-edit-open"]').click();
    await page.waitForSelector('[data-testid="clip-edit"][data-clip="c12"] [data-testid="ces-live"][data-live="ready"]', { timeout: 20000 });
    const sw2 = page.locator('[data-testid="ces-replay"] [role="switch"]');
    check(await sw2.isDisabled(), "c12 (no big moment): the switch is off and can't be turned on");
    await page.keyboard.press("Escape");
    check(!errors.length, `no page errors (${errors.slice(0, 2).join(" | ")})`);
    await ctx.close();
  }

  // ---------------------------------------------------------------- 3b. 1.2.125: the title and the captions right in "Edit"
  {
    const { ctx, page, errors } = await open();
    await page.waitForSelector(".share-grid .sh-card");
    const now = async () => (await (await fetch(`${base}/api/share/${P}`, { headers: H })).json()).clips.find((c) => c.id === "c12");
    const saved = async (want) => {
      for (let i = 0; i < 40 && (await now()).title !== want; i++) await page.waitForTimeout(150);
      return (await now()).title === want;
    };
    const first = (await now()).title;
    const field = page.locator('[data-testid="ces-title"]');
    const sheet = page.locator('[data-testid="clip-edit"]');
    const edit = async () => {
      await page.locator('.sh-card[data-clip="c12"] [data-testid="sh-edit-open"]').click();
      await field.waitFor();
    };
    await edit();
    await field.fill("Typed right here");
    await field.press("Enter");
    check(await saved("Typed right here"), "Edit: Enter keeps the typed title");
    await page.locator(".toast button").last().click();
    check(await saved(first), "Edit: Undo puts the old title back");
    await field.fill("Kept by a click outside");
    await page.locator(".modal-backdrop").last().click({ position: { x: 4, y: 4 } });
    check((await saved("Kept by a click outside")) && !(await sheet.count()), "Edit: a click outside closes the window and keeps the title");
    await edit();
    await page.locator('[data-testid="ces-captions"] > summary').click();
    await page.waitForSelector('[data-testid="ces-captions"] .ez-capfix, [data-testid="ces-captions"] p.muted');
    await page.goBack();
    await sheet.waitFor({ state: "detached", timeout: 5000 }).catch(() => {});
    check(!(await sheet.count()) && page.url().includes(`#/p/${P}`), "Edit: Back closes the window, the page stays");
    await fetch(`${base}/api/publish/${P}/c12`, { method: "PUT", headers: { ...H, "Content-Type": "application/json" }, body: JSON.stringify({ drafts: { youtube: { title: null } } }) });
    check((await now()).title === first, "the fixture's title is back");
    // closed and at once on to another page: closing takes a step out of the history, which must not undo that page
    const undone = [];
    for (const ms of [0, 1, 2, 4, 8, 12, 15, 20, 30]) {
      await page.goto(`${base}/#/p/${P}`);
      await edit();
      await page.keyboard.press("Escape");
      if (ms) await page.waitForTimeout(ms);
      await page.goto(`${base}/#/settings`);
      await page.waitForTimeout(600);
      if (!page.url().endsWith("#/settings")) undone.push(ms);
    }
    check(!undone.length, `Edit: closed and on to another page, that page stays (undone after ${undone.join(", ") || "-"} ms)`);
    // 1.2.127: the same on a PC that is busy for a moment right then (the browser tells both steps in another order)
    const late = [];
    for (const ms of [0, 5, 60]) {
      await page.goto(`${base}/#/p/${P}`);
      await edit();
      await page.evaluate(async (ms) => {
        const back = history.back.bind(history);
        const called = new Promise((r) => (history.back = () => (back(), r(true))));
        document.activeElement.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
        const ok = await Promise.race([called, new Promise((r) => setTimeout(() => r(false), 5000))]);
        history.back = back;
        if (!ok) throw new Error("the window did not close");
        location.hash = "#/settings";
        for (const end = performance.now() + ms; performance.now() < end; );
      }, ms);
      await page.waitForTimeout(600);
      if (!page.url().endsWith("#/settings")) late.push(ms);
    }
    check(!late.length, `Edit: the same on a busy PC (undone after ${late.join(", ") || "-"} ms)`);
    check(!errors.length, `no page errors (${errors.slice(0, 2).join(" | ")})`);
    await ctx.close();
  }

  // ---------------------------------------------------------------- 4. the stuck-game note (mocked view)
  for (const working of [true, false]) {
    const { ctx, page } = await open();
    const mock = async (route) => {
      const r = await route.fetch();
      const v = await r.json();
      const steps = working ? [{ key: "transcribe", status: "active", progress: 0.3 }] : v.steps;
      await route.fulfill({ response: r, json: { ...v, state: working ? "working" : v.state, steps, stuck_games: working ? [{ name: "League of Legends", vram_mb: 5700 }] : [] } });
    };
    await page.route(`**/api/easy/projects/${P}`, mock); // the view
    await page.route(`**/api/easy/projects/${P}/prepare`, mock); // the page's first call
    await page.reload({ waitUntil: "load" });
    await page.waitForSelector(".share-grid, .ez-progress", { timeout: 30000 });
    await page.waitForTimeout(800);
    const note = page.locator('[data-testid="stuck-game"]');
    if (working) {
      const txt = (await note.count()) ? await note.innerText() : "";
      check(txt.includes("League of Legends"), `while working: the calm note shows ("${txt.trim().slice(0, 70)}...")`);
      if (shotDir) await page.screenshot({ path: join(shotDir, "simple-stuck-game.png") });
    } else check(!(await note.count()), "not working: no note");
    await ctx.close();
  }

  // ---------------------------------------------------------------- 5. Settings: top + Advanced + all tools
  {
    const { ctx, page } = await open({ hash: "#/settings" });
    await page.waitForSelector('[data-testid="ez-advanced"]');
    await page.waitForSelector("#content-language", { timeout: 15000 }).catch(() => {});
    for (const sel of ["#accounts", "#content-language", "#ez-set-look", "#personalization", "#storage"])
      check((await page.locator(sel).count()) > 0, `Settings top has ${sel}`);
    check(!(await page.locator('[data-testid="ez-advanced"]').evaluate((d) => d.open)), "Advanced starts closed");
    check(!(await page.locator("#ez-set-fx").count()), "effects are not on the top");
    await page.locator('[data-testid="ez-advanced"] > summary').click();
    await page.waitForSelector(".ez-advanced-body #ez-set-fx");
    check(true, "Advanced opens and holds the rest (effects, ...)");
    await page.locator('[data-testid="open-all-tools"]').click();
    await page.waitForSelector('[data-testid="simple-back"]', { timeout: 15000 });
    check(true, "the full-tools view opens from Advanced (old Pro screens kept)");
    await page.locator('[data-testid="simple-back"]').click();
    await page.waitForSelector(".ez-topbar", { timeout: 15000 });
    const gone = await page.locator('[data-testid="simple-back"]').waitFor({ state: "detached", timeout: 5000 }).then(() => true, () => false);
    check(gone, "Back returns to the simple screen");
    for (let i = 0; i < 30 && (await (await fetch(`${base}/api/easy/settings`)).json()).mode !== "easy"; i++) await page.waitForTimeout(300);
    check((await (await fetch(`${base}/api/easy/settings`)).json()).mode === "easy", "the server has the simple screen again");
    // 1.2.129: the save of "open all tools" is slow, "Back" comes at once: the newer choice wins, on the server too
    let saves = 0;
    await page.route("**/api/easy/settings", async (route) => {
      const put = route.request().method() === "PUT";
      if (put && ++saves === 1) await new Promise((r) => setTimeout(r, 1200));
      await route.continue();
    });
    await page.goto(`${base}/#/settings?advanced=1`);
    await page.locator('[data-testid="open-all-tools"]').click();
    await page.locator('[data-testid="simple-back"]').click();
    for (let i = 0; i < 40 && saves < 2; i++) await page.waitForTimeout(100);
    await page.waitForTimeout(1500);
    const kept = (await (await fetch(`${base}/api/easy/settings`)).json()).mode;
    check(saves === 2 && kept === "easy" && !(await page.locator('[data-testid="simple-back"]').count()), `"Back" right after "open all tools" stays (${saves} saves, server: ${kept})`);
    await ctx.close();
  }

  // ---------------------------------------------------------------- 6. every UI language
  for (const lang of LANGS) {
    const { ctx, page } = await open({ lang });
    const okGrid = await page.waitForSelector(".share-grid .sh-card", { timeout: 30000 }).then(() => true, () => false);
    if (!okGrid) {
      if (shotDir) await page.screenshot({ path: join(shotDir, `simple-lang-${lang}-fail.png`) });
      check(false, `${lang}: the board did not show (${page.url()})`);
      await ctx.close();
      continue;
    }
    await page.locator('.sh-card[data-clip="c11"] [data-testid="sh-edit-open"]').click();
    await page.waitForSelector('[data-testid="clip-edit"]');
    await page.waitForTimeout(300);
    const miss1 = await missingKeys(page);
    await page.keyboard.press("Escape");
    await page.goto(`${base}/#/settings?advanced=1`, { waitUntil: "load" });
    await page.waitForSelector(".ez-advanced-body");
    const miss2 = await missingKeys(page);
    check(!miss1.length && !miss2.length, `${lang}: no missing texts (${[...miss1, ...miss2].slice(0, 3).join(", ")})`);
    await ctx.close();
  }

  // ---------------------------------------------------------------- 7. a video being sent while you look elsewhere
  {
    const { ctx, page } = await open({});
    let answer;
    const asked = new Promise((r) => (answer = r));
    await page.route("**/api/uploads?*", async (route) => {
      await asked;
      await route.fulfill({ status: 400, contentType: "application/json", body: JSON.stringify({ error: "Not enough free disk space for this video.", hint: null }) });
    });
    await page.goto(`${base}/#/`, { waitUntil: "load" });
    await page.locator('input[type="file"]').first().setInputFiles({ name: "uzun yayın.mp4", mimeType: "video/mp4", buffer: Buffer.alloc(2000) });
    const bar = page.locator(".ez-upload-bar");
    await bar.waitFor({ timeout: 10000 });
    const away = async (hash) => { await page.evaluate((h) => { location.hash = h; }, hash); await page.waitForTimeout(600); };
    await away("#/settings");
    check(!(await bar.count()), "sending: another page is open");
    await away("#/");
    check(await bar.isVisible().catch(() => false), "sending: back on the start page the video is still shown");
    await away("#/settings");
    answer();
    await page.waitForTimeout(600);
    await away("#/");
    const err = page.locator('main [role="alert"]').first();
    check(await err.waitFor({ timeout: 5000 }).then(() => true, () => false), "sending: an error that came meanwhile is shown when you come back");
    check(!(await bar.count()), "sending: and nothing is being sent any more");
    await ctx.close();
  }

  // ---------------------------------------------------------------- 8. the "More" menu from the keyboard, high contrast
  for (const theme of ["light", "dark"]) {
    const { ctx, page } = await open({ preset: "contrast", theme });
    const more = page.locator('[data-testid="share-more"]');
    await more.waitFor({ timeout: 30000 });
    const now = () => page.evaluate(() => {
      const e = document.activeElement, c = getComputedStyle(e);
      const all = [...document.querySelectorAll('.share-more [role="menuitem"]')];
      return { id: e.dataset.testid, at: all.indexOf(e), n: all.length, line: c.outlineStyle === "none" ? 0 : parseFloat(c.outlineWidth) };
    });
    await page.keyboard.press("Tab"); // the keyboard is in use: focus rings show
    await more.focus();
    check((await now()).line >= 3, `contrast/${theme}: the focused button has a thick outline`);
    await page.keyboard.press("Enter");
    let f = await now();
    check(f.at === 0 && f.n >= 2 && f.line >= 3, `contrast/${theme}: Enter opens the menu on its first line (${JSON.stringify(f)})`);
    await page.keyboard.press("ArrowDown");
    check((await now()).at === 1, `contrast/${theme}: arrow down goes to the next line`);
    await page.keyboard.press("End");
    check((await now()).at === f.n - 1, `contrast/${theme}: End goes to the last line`);
    await page.keyboard.press("ArrowDown");
    check((await now()).at === 0, `contrast/${theme}: and on from there to the first`);
    if (shotDir) await page.screenshot({ path: join(shotDir, `menu-keys-${theme}.png`) });
    await page.keyboard.press("Escape");
    f = await now();
    check(f.id === "share-more" && f.n === 0, `contrast/${theme}: Escape closes it, back on its button`);
    await page.keyboard.press("ArrowDown");
    check((await now()).at === 0, `contrast/${theme}: arrow down opens it too`);
    await page.keyboard.press("Tab");
    check((await now()).n === 0, `contrast/${theme}: Tab leaves and closes it`);
    await more.focus();
    await page.keyboard.press("Enter");
    for (let i = 0; i < f.n + 6 && (await now()).id !== "ce-new"; i++) await page.keyboard.press("ArrowDown");
    check((await now()).id === "ce-new", `contrast/${theme}: the arrows reach "make a clip yourself"`);
    await page.keyboard.press("Enter");
    await page.locator('[role="dialog"]').first().waitFor({ timeout: 20000 });
    await page.keyboard.press("Escape");
    await page.locator('[role="dialog"]').first().waitFor({ state: "detached", timeout: 20000 });
    check((await now()).id === "share-more", `contrast/${theme}: closing the window it opened puts the keyboard back on "More"`);
    await ctx.close();
  }
  {
    const { ctx, page } = await open({}); // Windows' own contrast theme: it draws no shadows
    await page.emulateMedia({ forcedColors: "active" });
    await page.locator('[data-testid="share-more"]').waitFor({ timeout: 30000 });
    await page.keyboard.press("Tab");
    await page.locator('[data-testid="share-more"]').focus();
    const w = await page.evaluate(() => { const c = getComputedStyle(document.activeElement); return c.outlineStyle === "none" ? 0 : parseFloat(c.outlineWidth); });
    check(w >= 3, `Windows contrast theme: the focus has an outline (${w})`);
    await ctx.close();
  }
} catch (e) {
  failures.push(String(e));
  console.error(e);
}
await browser.close();
await restoreDeck(base, H, P, deck0).catch(() => {});
console.log(failures.length ? `SIMPLE FLOW: ${failures.length} problem(s)` : "SIMPLE FLOW OK");
await fx.done(failures.length ? 1 : 0);
