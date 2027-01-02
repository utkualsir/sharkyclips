// After 1.2.138: "Report a bug" / "Suggest an idea" = a ready e-mail to us (components/BugReport.tsx).
//   node frontend/scripts/support-mail-check.mjs <app-url> [screenshot-dir]
// On the layout fixture server, in all 12 languages:
//   * the whole e-mail stands in the window (address, subject, text) and is exactly what the mail program and Gmail get;
//     Turkish goes to destek@, every other language to support@; the link is short enough for Windows
//   * the e-mail comes first and is the main button, GitHub second; "Copy the address" / "Copy the text" copy just that
//   * nothing is sent: no request leaves this computer, whatever is pressed (links to the outside are caught here)
//   * no mail program: nothing opens, the window stays, and the other ways are in sight
//   * nothing is cut off or sticks out at 1280x720, 1024x700 and 390x844, large text (Easy mode) too, and axe finds nothing
import { createRequire } from "node:module";
import { mkdirSync } from "node:fs";
import { join } from "node:path";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const axeSource = require("axe-core").source;
const [base0, shotDir] = process.argv.slice(2);
if (!base0) {
  console.error("usage: node scripts/support-mail-check.mjs <app-url> [screenshot-dir]");
  process.exit(2);
}
const base = base0.replace(/\/$/, "");
if (shotDir) mkdirSync(shotDir, { recursive: true });
const failures = [];
const check = (ok, what) => {
  if (!ok) failures.push(what);
  if (!ok) console.log(`FAIL ${what}`);
};
const id = (x) => `[data-testid="${x}"]`;
const LANGS = (process.env.MAIL_LANGS || "en,tr,es,pt,de,fr,hu,ru,ar,zh,ja,pl").split(",");
const browser = await chromium.launch({ channel: process.env.LAYOUT_CHANNEL || "msedge", headless: true });
const ERROR = "Could not open C:\\Users\\Ada Lovelace\\Videos\\my stream.mp4 (ada@example.com)";

async function run(lang, { big, w, h, report = true }) {
  const where = `${lang} ${w}x${h}${big ? " large" : ""}${report ? "" : " no details"}`;
  const ctx = await browser.newContext({ viewport: { width: w, height: h }, permissions: ["clipboard-read", "clipboard-write"] });
  await ctx.addInitScript((l) => {
    localStorage.setItem("sc-lang", l);
    localStorage.setItem("sc-ui-mode", "easy");
    localStorage.setItem("sc-motion", "reduce");
    sessionStorage.setItem("sc-splash-shown", "1");
    // the two links out: noted, never followed (there is no mail program here)
    window.__out = [];
    addEventListener("click", (e) => {
      const a = e.target instanceof Element ? e.target.closest("a[target=_blank]") : null;
      if (a) {
        e.preventDefault();
        window.__out.push(a.href);
      }
    }, true);
  }, lang);
  const page = await ctx.newPage();
  page.setDefaultTimeout(15000);
  const errors = [];
  const away = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("request", (r) => !r.url().startsWith(base) && !/^(data|blob):/.test(r.url()) && away.push(r.url()));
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
  // the button in Settings has no error of its own: one with a name, a folder and an address is given to the real server
  await page.route("**/api/feedback/report", (route) => (report ? route.continue({ postData: JSON.stringify({ error: ERROR }) }) : route.abort()));
  await page.goto(`${base}/#/settings?advanced=1`, { waitUntil: "load" });
  await page.locator(`html[lang="${lang}"]`).waitFor({ state: "attached" });
  if (big) await page.locator('html[data-big="on"]').waitFor({ state: "attached" });

  for (const kind of ["bug", "idea"]) {
    const at = `${where} ${kind}`;
    await page.locator(id(`feedback-${kind}`)).first().click();
    await page.locator(id("bugrep-mail")).waitFor();
    const got = await page.evaluate(() => {
      const el = (x) => document.querySelector(`[data-testid="${x}"]`);
      const modal = document.querySelector('[role="dialog"]');
      const body = modal.querySelector(".modal-body");
      const seen = (x) => {
        const r = el(x).getBoundingClientRect();
        const top = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
        return r.width > 0 && r.left >= 0 && r.right <= innerWidth + 0.5 && r.bottom <= innerHeight + 0.5 && !!top && (top === el(x) || el(x).contains(top));
      };
      const cut = [...modal.querySelectorAll(".btn, h2, h3, p, summary, .bugrep-line > *")]
        .filter((x) => x.getClientRects().length && (x.scrollWidth > x.clientWidth + 1 && getComputedStyle(x).display !== "inline" || x.getBoundingClientRect().right > innerWidth + 0.5 || x.getBoundingClientRect().left < -0.5))
        .map((x) => x.textContent.slice(0, 40));
      const small = [...modal.querySelectorAll("a.btn, button")].filter((x) => x.getClientRects().length && x.getBoundingClientRect().height < 47.5).map((x) => x.textContent.slice(0, 30));
      return {
        to: el("bugrep-to").textContent, subject: el("bugrep-subject").textContent, body: el("bugrep-body").textContent,
        mail: el("bugrep-mail").href, gmail: el("bugrep-gmail").href, primary: el("bugrep-mail").classList.contains("btn-primary"),
        seen: seen("bugrep-mail") && seen("bugrep-gmail"), cut, small,
        side: body.scrollWidth > body.clientWidth + 1 || document.documentElement.scrollWidth > innerWidth + 1,
        after: !!(el("bugrep-body").compareDocumentPosition(el("bugrep-open")) & Node.DOCUMENT_POSITION_FOLLOWING),
        missing: /\b(?:bugrep|fb|common)\.[a-z_]+/.test(modal.textContent),
      };
    });
    const m = new URL(got.mail);
    const g = new URL(got.gmail).searchParams;
    const lf = (s) => (s || "").replace(/\r\n/g, "\n");
    check(got.to === (lang === "tr" ? "destek@sharkyclips.com" : "support@sharkyclips.com"), `${at}: goes to ${got.to}`);
    check(m.protocol === "mailto:" && m.pathname === got.to && m.searchParams.get("subject") === got.subject && lf(m.searchParams.get("body")) === got.body, `${at}: the mail program gets what the window shows`);
    check(g.get("to") === got.to && g.get("su") === got.subject && lf(g.get("body")) === got.body, `${at}: Gmail gets what the window shows`);
    check(got.mail.length <= 1900, `${at}: link of ${got.mail.length} characters`);
    check(/SharkyClips \d+\.\d+\.\d+/.test(got.body) && got.body.includes("System: "), `${at}: version and system`);
    if (kind === "bug" && report) check(got.body.includes("Error: Could not open <path> (<e"), `${at}: the error, hidden: ${got.body.match(/Error:.*/)?.[0]}`);
    check(!/Ada|Lovelace|my stream|example\.com/i.test(got.body + got.subject + got.mail + got.gmail), `${at}: nothing personal`);
    check(got.primary && got.seen && got.after, `${at}: the e-mail is the main way, in sight, GitHub after it`);
    check(!got.cut.length && !got.side, `${at}: nothing cut off (${got.cut.join(" | ")}${got.side ? " sideways" : ""})`);
    check(!got.missing, `${at}: every text is there`);
    if (big) check(!got.small.length, `${at}: buttons of 48 px (${got.small.join(" | ")})`);
    await page.locator(id("bugrep-copy-address")).click();
    await page.waitForFunction((t) => navigator.clipboard.readText().then((x) => x === t), got.to);
    await page.locator(id("bugrep-copy-text")).click();
    await page.waitForFunction((t) => navigator.clipboard.readText().then((x) => x.replace(/\r\n/g, "\n") === t), got.body);
    for (const x of ["bugrep-mail", "bugrep-gmail", "bugrep-open"]) await page.locator(id(x)).click();
    const out = await page.evaluate(() => window.__out.splice(0));
    check(out.length === 3 && out[0] === got.mail && out[1] === got.gmail && out[2].startsWith("https://github.com/utkualsir/sharkyclips/issues/new?"), `${at}: three ways out`);
    check(await page.locator(id("bugrep-body")).isVisible(), `${at}: the window stays when no program opens`);
    if (w === 1280) {
      await page.evaluate(axeSource);
      const bad = await page.evaluate(() => window.axe.run(document.querySelector('[role="dialog"]'), { runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"] }).then((r) => r.violations.map((v) => `${v.id}: ${v.nodes[0].html.slice(0, 120)}`)));
      check(!bad.length, `${at}: axe ${bad.join("; ")}`);
    }
    if (shotDir && (["en", "tr", "ar"].includes(lang) || failures.length)) await page.screenshot({ path: join(shotDir, `mail-${lang}-${w}${big ? "-large" : ""}${report ? "" : "-nodetails"}-${kind}.png`) });
    await page.keyboard.press("Escape");
    await page.locator(id("bugrep-mail")).waitFor({ state: "detached" });
  }
  check(!away.length, `${where}: nothing leaves this computer (${away[0] || ""})`);
  check(!errors.length, `${where}: no page error (${errors[0] || ""})`);
  await ctx.close();
}

const cases = [];
for (const lang of LANGS) {
  cases.push([lang, { big: false, w: 1280, h: 720 }], [lang, { big: true, w: 1280, h: 720 }], [lang, { big: true, w: 390, h: 844 }], [lang, { big: false, w: 1024, h: 700 }]);
  cases.push([lang, { big: false, w: 1280, h: 720, report: false }]);
}
// four windows at a time
await Promise.all([0, 1, 2, 3].map(async () => {
  for (let c = cases.shift(); c; c = cases.shift()) {
    await run(...c).catch((e) => check(false, `${c[0]} ${JSON.stringify(c[1])}: ${String(e).split("\n")[0]}`));
  }
}));
await browser.close();
if (failures.length) {
  console.log(`${failures.length} problems`);
  process.exit(1);
}
console.log(`SUPPORT MAIL OK: ${LANGS.length} languages`);
