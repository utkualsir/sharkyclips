// 1.2.132: TikTok for everybody, in a real browser (backend/tests/e2e/tiktok_connect_check.py starts the server, the real
// sign-in relay and the fake TikTok). Before TikTok's audit: Connect in Settings, every clip goes as a draft, no choice of a
// direct post anywhere, the text to copy next to the result, and plain words when the relay isn't there.
//   node frontend/scripts/tiktok-connect-check.mjs <app-url> <down|connect|share|expired|off> <shot-dir> <language>
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { apiHeaders } from "./api-token.mjs";

const req = createRequire(join(process.cwd(), "index.js"));
const { chromium } = req("playwright");
const AXE = readFileSync(req.resolve("axe-core/axe.min.js"), "utf8");
const [base, step, shots, lang] = process.argv.slice(2);
const PID = "layout-check-stream-0001";
const H = await apiHeaders(base);
const src = readFileSync(join(process.cwd(), `src/i18n/locales/${lang}.ts`), "utf8");
const say = (k) => {
  const m = src.match(new RegExp(`"${k.replaceAll(".", "\\.")}":\\s*("(?:[^"\\\\]|\\\\.)*")`));
  if (!m) throw new Error(`no text ${k}`);
  return JSON.parse(m[1]);
};
const fail = (m) => {
  throw new Error(m);
};
const check = (ok, m) => (ok ? console.log(`[tiktok] ok: ${m}`) : fail(m));

const browser = await chromium.launch({ channel: process.env.LAYOUT_CHANNEL || "msedge", headless: true });
const context = await browser.newContext({ viewport: { width: 1280, height: 900 }, permissions: ["clipboard-read", "clipboard-write"] });
const page = await context.newPage();
page.setDefaultTimeout(30000);
const errors = [];
page.on("pageerror", (e) => errors.push(String(e)));
page.on("dialog", (d) => d.accept());
const id = (x) => page.getByTestId(x);
const shot = (n) => page.screenshot({ path: join(shots, `${lang}-${step}-${n}.png`) });

/** The words are there in full: nothing cut off, nothing wider than the window, axe clean. */
async function readable(sel) {
  const r = await page.evaluate((s) => {
    const out = [];
    for (const el of document.querySelectorAll(`${s} *`)) {
      const b = el.getBoundingClientRect();
      if (!b.width || el.closest("svg, .sr-only, .visually-hidden")) continue;
      const cut = getComputedStyle(el).overflowX !== "visible" && el.scrollWidth > el.clientWidth + 1;
      if (cut && el.textContent.trim()) out.push(`cut off: ${el.textContent.trim().slice(0, 50)}`);
    }
    if (document.documentElement.scrollWidth > innerWidth + 1) out.push("the page scrolls sideways");
    return out;
  }, sel);
  check(!r.length, `${sel}: nothing cut off ${r.join("; ")}`);
  await page.evaluate(AXE);
  const v = await page.evaluate((s) => window.axe.run(s, { runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"] }).then((x) => x.violations.map((y) => `${y.id}: ${y.nodes[0].html.slice(0, 140)}`)), sel);
  check(!v.length, `${sel}: axe ${v.join(" | ")}`);
}
const row = () => page.locator(".sacc-row").filter({ has: page.locator(".sacc-name", { hasText: "TikTok" }) });
const accounts = async () => {
  await page.goto(`${base}/#/settings`);
  await page.locator(".sacc").scrollIntoViewIfNeeded();
  await row().waitFor();
};
// the app opens the platform's page in the computer's browser: here this browser opens it instead
await page.route("**/api/platforms/tiktok/official/connect", async (route) => {
  const r = await route.fetch({ postData: JSON.stringify({ open: false }) });
  return route.fulfill({ response: r });
});
/** The full Settings (all tools): the same promise there, and never "Automatic" while clips only go as drafts. */
async function fullCard(connected) {
  const mode = (m) => fetch(`${base}/api/easy/settings`, { method: "PUT", headers: { ...H, "Content-Type": "application/json" }, body: JSON.stringify({ mode: m }) });
  check((await mode("pro")).ok, "the full tools are on");
  try {
    await page.goto("about:blank");
    await page.goto(`${base}/#/settings`);
    const card = page.locator("article.acc-card.pf-accent-tiktok");
    await card.scrollIntoViewIfNeeded();
    if (connected) {
      const draft = card.getByRole("radio", { name: say("pub.status.draft"), exact: true });
      await draft.waitFor();
      check((await draft.getAttribute("aria-checked")) === "true" && (await card.innerText()).includes(say("mp.tt_draft_only")), "the full card says: as a draft");
      check(!(await card.getByRole("radio", { name: say("tts.auto"), exact: true }).count()), "and never Automatic");
      const [tab] = await Promise.all([context.waitForEvent("page"), card.getByRole("button", { name: say("acc.reconnect"), exact: true }).click()]);
      check(/authorize|callback/.test(await tab.waitForURL(/authorize|callback/).then(() => tab.url())), "Reconnect opens TikTok's page, no developer form");
      await tab.close();
    } else {
      await id("acc-official-tiktok").getByRole("button", { name: say("acc.simple_connect"), exact: true }).waitFor();
      check((await id("acc-official-tiktok").innerText()).includes(say("mp.tt_draft_only")), "the full card has Connect, and says: as a draft");
    }
    for (const width of [390, 1280]) {
      await page.setViewportSize({ width, height: 900 });
      await card.screenshot({ path: join(shots, `${lang}-card-${connected ? "on" : "off"}-${width}.png`) });
      await readable("article.acc-card.pf-accent-tiktok");
    }
  } finally {
    await mode("easy");
    await page.goto("about:blank");
  }
}
const connect = () => row().getByRole("button", { name: say("acc.simple_connect"), exact: true });

try {
  if (step === "down") {
    await accounts();
    check((await id("sacc-draft-note").innerText()).trim() === say("mp.tt_draft_only"), "Settings says that clips go as drafts");
    await connect().click();
    await page.locator(".toast").first().waitFor();
    check(context.pages().length === 1, "no TikTok page opens when the sign-in could not be finished");
    check(/SharkyClips/.test(await page.locator(".toast").first().innerText()), `and it says why: ${(await page.locator(".toast").first().innerText()).replace(/\s+/g, " ")}`);
    check(await connect().isVisible(), "Connect is there for another try");
    await shot("toast");
    await fullCard(false);
  }
  if (step === "connect") {
    await accounts();
    await row().screenshot({ path: join(shots, `${lang}-connect-before.png`) });
    const [tab] = await Promise.all([context.waitForEvent("page"), connect().click()]);
    await tab.waitForURL("**/api/platforms/tiktok/callback**");
    await tab.close();
    await row().getByRole("button", { name: say("acc.disconnect"), exact: true }).waitFor();
    check(await id("sacc-draft-note").isVisible(), "connected, and the draft note stays");
    for (const width of [390, 1280]) {
      await page.setViewportSize({ width, height: 900 });
      await page.locator(".sacc").screenshot({ path: join(shots, `${lang}-accounts-${width}.png`) });
      await readable(".sacc");
    }
    await fullCard(true);
  }
  if (step === "share" || step === "expired") {
    const b = await (await fetch(`${base}/api/share/${PID}`, { headers: H })).json();
    const open = b.clips.filter((c) => c.status.kind === "not_shared").map((c) => c.id);
    const pick = ["c11", "c12"].find((c) => open.includes(c)) ?? open[0];
    const tick = (clips, on) => fetch(`${base}/api/deck/${PID}/check`, { method: "POST", headers: { ...H, "Content-Type": "application/json" }, body: JSON.stringify({ clips, on }) });
    await page.goto(`${base}/#/p/${PID}`);
    await id("share-everywhere").waitFor();
    await tick(open.filter((c) => c !== pick), false);
    check((await tick([pick], true)).ok, `only ${pick} is ticked`);
    await page.reload();
    await page.locator(`.sh-card[data-clip="${pick}"]`).waitFor();
    if (step === "share") {
      // the share window: the draft note, and no way to a direct post
      await id("share-go").first().click();
      await id("tt-draft-only").waitFor();
      check((await id("tt-draft-only").innerText()).includes(say("mp.tt_draft_only")), "the share window says it");
      check(!(await id("tt-draft").count()) && !(await page.locator(".shs [name^=privacy], .shs .mp-tt select").count()), "no direct-post choice is offered");
      await readable('[data-testid="tt-draft-only"]');
      await shot("sheet");
      await id("shs-go").click();
    } else await id("share-everywhere").click();
    await page.locator(".shs-undo-btn").waitFor();
    await shot("countdown");
    await page.locator(".shs-count-btns .btn-ghost").click();
    const want = step === "share" ? "draft" : "hand";
    await page.waitForFunction((k) => document.querySelector('[data-testid="shs-st-tiktok"]')?.getAttribute("data-kind") === k, want, { timeout: 120000 });
    if (step === "share") {
      await id("shs-st-tiktok").getByRole("button", { name: say("ss.copy_text") }).click();
      const text = await page.evaluate(() => navigator.clipboard.readText());
      check(text.length > 10, `the text is on the clipboard (${text.length} characters)`);
    } else {
      await id("shs-why-tiktok").waitFor();
      check((await id("shs-why-tiktok").innerText()).includes(say("svc.why_relay")), "the reason is there in plain words, and the clip is ready by hand");
    }
    await page.waitForTimeout(400);
    await shot("result");
    await readable('[data-testid="shs-result"]');
  }
  if (step === "off") {
    await accounts();
    await row().getByRole("button", { name: say("acc.disconnect"), exact: true }).click();
    await connect().waitFor();
    check(true, "disconnected: Connect is back");
  }
  check(!errors.length, `no page errors ${errors.join(" | ")}`);
} catch (e) {
  await shot("failed").catch(() => {});
  console.error(`[tiktok] FAILED (${step}): ${e.message}\n${errors.join("\n")}`);
  process.exitCode = 1;
} finally {
  await browser.close();
}
