// 1.2.125: the share sheet promises exactly what happens (backend/tests/e2e/share_truth_check.py starts the server,
// sets the state and counts the uploads afterwards).
//   node frontend/scripts/share-truth-check.mjs <app-url> <project-id> <{state,clip,ticked,auto,hand,lang}> <shot-dir>
import { createRequire } from "node:module";
import { join } from "node:path";
import { apiHeaders } from "./api-token.mjs";

const { chromium } = createRequire(join(process.cwd(), "index.js"))("playwright");
const [app, pid, wantJson, shots] = process.argv.slice(2);
const want = JSON.parse(wantJson);
const NAME = { youtube: "YouTube", tiktok: "TikTok", reels: "Instagram", facebook: "Facebook" };
// the sentence that promises an upload / the one that says "we prepare it, the last step is yours"
const SAYS = {
  tr: { auto: /yüklenecek/, hand: /hazırlanacak, son adım sizde/, share: /paylaş/i, prepare: /hazırla/i, nothing: /Siz paylaşmadan hiçbir şey yayınlanmaz/ },
  en: { auto: /will be uploaded/, hand: /will be prepared, the last step is yours/, share: /share/i, prepare: /prepare/i, nothing: /until you post it/ },
}[want.lang];
const H = await apiHeaders(app);
const id = (x) => `[data-testid="${x}"]`;
const fail = (m) => {
  throw new Error(`${want.state}: ${m}`);
};
const browser = await chromium.launch({ channel: process.env.LAYOUT_CHANNEL || "msedge", headless: true });
const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
await page.addInitScript((l) => {
  localStorage.setItem("cf-lang", l);
  localStorage.setItem("cf-lang-set", "1");
  sessionStorage.setItem("sc-splash-shown", "1");
}, want.lang);
page.setDefaultTimeout(10000);
const shot = (n) => page.screenshot({ path: join(shots, `${want.state}-${n}.png`) });
/** 1.2.127: the app was closed before a share started: the window says so in your language, and "Try again" goes back
 * to what you picked. (It used to send the clip to every connected platform at once.) */
async function cutOff() {
  let sent = 0;
  const row = { clip_id: want.clip, title: "x", when: "now", state: "failed", platforms: want.ticked, results: {}, error: null };
  const why = { code: "failed", message: "SharkyClips was closed before this was shared.", hint: "Share it again." };
  const batch = { id: "cut", state: "stopped", go_at: null, finished_at: null, skipped: [], rows: [{ ...row, left: Object.fromEntries(want.ticked.map((p) => [p, why])) }] };
  await page.route("**/api/share/*/publish", async (route) => {
    sent++;
    const plan = await (await fetch(`${app}/api/share/${pid}/plan`, { method: "POST", headers: { ...H, "Content-Type": "application/json" }, body: route.request().postData() })).json();
    await route.fulfill({ json: { batch, plan } });
  });
  const board = (u) => u.pathname.endsWith(`/api/share/${pid}`);
  await page.route(board, async (route) => {
    const res = await route.fetch();
    await route.fulfill({ response: res, json: { ...(await res.json()), ...(sent ? { batch } : {}) } });
  });
  await page.locator(id("shs-go")).click();
  const line = page.locator(`${id(`shs-st-${want.ticked[0]}`)}[data-kind="left"]`);
  await line.waitFor();
  const says = (await line.textContent()).trim();
  await shot("cut-off");
  if (want.lang !== "en" && /closed before/.test(says)) fail(`the reason is in English: "${says}"`);
  await line.locator("button").first().click();
  await page.locator(id("shs-go")).waitFor();
  await page.waitForTimeout(1200);
  const on = [];
  for (const tile of await page.locator(".shs-tile").all()) if ((await tile.getAttribute("aria-pressed")) === "true") on.push(await tile.textContent());
  console.log(`[truth] ${want.state}: cut off "${says}" -> try again: ${JSON.stringify(on.map((x) => x.trim()))}, sent ${sent}`);
  if (sent !== 1) fail(`"Try again" shared by itself (${sent - 1} more)`);
  if (on.length !== want.ticked.length || !want.ticked.every((p) => on.some((x) => x.includes(NAME[p])))) fail(`"Try again" changed what you picked: ${on}`);
  await page.unroute("**/api/share/*/publish");
  await page.unroute(board);
}
try {
  const b = await (await fetch(`${app}/api/share/${pid}`, { headers: H })).json();
  const post = (body) => fetch(`${app}/api/deck/${pid}/check`, { method: "POST", headers: { ...H, "Content-Type": "application/json" }, body: JSON.stringify(body) });
  await post({ clips: b.clips.filter((c) => c.status.kind === "not_shared").map((c) => c.id), on: false });
  await post({ clips: [want.clip], on: true });
  await page.goto(`${app}/#/p/${pid}`);
  await page.locator(id("share-go")).click();
  await page.locator(id("shs-go")).waitFor();
  for (const tile of await page.locator(".shs-tile").all()) {
    const name = (await tile.textContent()) || "";
    const on = (await tile.getAttribute("aria-pressed")) === "true";
    if (want.ticked.some((p) => name.includes(NAME[p])) !== on) await tile.click();
  }
  if (want.state === "cant-go") {
    // 1.2.126: a clip no picked platform takes: the button is off, promises nothing, and its reason stands next to it
    await page.waitForFunction(() => document.querySelector('[data-testid="shs-why"]')?.textContent.includes("TikTok"));
    const btn = page.locator(id("shs-go"));
    const says = (await btn.textContent()).trim();
    const why = (await page.locator(id("shs-why")).textContent()).trim();
    console.log(`[truth] cant-go: button "${says}" (off: ${await btn.isDisabled()}) | ${why}`);
    await btn.scrollIntoViewIfNeeded();
    await shot("off");
    if (!(await btn.isDisabled())) fail("the button is on");
    if (SAYS.share.test(says) || SAYS.prepare.test(says)) fail(`the button says "${says}"`);
    if ((await btn.getAttribute("aria-describedby")) !== "shs-why") fail("the button doesn't name its reason");
    if (await page.locator(id("shs-confirm")).count()) fail("a confirm line promises something");
    const [a, z] = [await page.locator(id("shs-why")).boundingBox(), await btn.boundingBox()];
    if (z.y - (a.y + a.height) > 200) fail(`the reason is ${Math.round(z.y - a.y - a.height)} px away`);
    // the same clip already out on another picked platform (the server then says "already"): still the real reason
    let mixed = 0;
    await page.route("**/api/share/*/plan", async (route) => {
      const res = await route.fetch();
      const plan = await res.json();
      for (const r of plan.rows) if (r.skipped === "cant" && r.dropped?.length) mixed += ((r.skipped = "already"), 1);
      await route.fulfill({ response: res, json: plan });
    });
    const tile = page.locator(".shs-tile", { hasText: "TikTok" });
    await tile.click();
    await tile.click();
    for (let i = 0; i < 40 && !mixed; i++) await page.waitForTimeout(150);
    await page.waitForTimeout(500);
    const now = [(await btn.textContent()).trim(), (await page.locator(id("shs-why")).textContent()).trim()];
    if (!mixed || now[0] !== says || now[1] !== why) fail(`shared elsewhere already, the reason got lost: ${JSON.stringify(now)} (${mixed})`);
    await browser.close();
    process.exit(0);
  }
  await page.waitForFunction(
    ([names, others]) => {
      const t = document.querySelector('[data-testid="shs-confirm"]')?.textContent || "";
      return names.every((n) => t.includes(n)) && !others.some((n) => t.includes(n));
    },
    [want.ticked.map((p) => NAME[p]), Object.keys(NAME).filter((p) => !want.ticked.includes(p)).map((p) => NAME[p])],
  );
  const lines = await page.locator(`${id("shs-confirm")} p`).evaluateAll((ps) => ps.map((p) => ({ way: p.dataset.way, text: p.textContent.trim() })));
  const go = (await page.locator(id("shs-go")).textContent()).trim();
  const note = (await page.locator(".shs-reassure").textContent()).trim();
  console.log(`[truth] ${want.state}: ${JSON.stringify(lines)} | button "${go}" | ${note}`);
  await page.locator(id("shs-confirm")).scrollIntoViewIfNeeded();
  await shot("confirm");
  for (const [way, ps] of [["auto", want.auto], ["hand", want.hand]]) {
    const l = lines.filter((x) => x.way === way);
    if (l.length !== (ps.length ? 1 : 0)) fail(`${l.length} lines for ${way}`);
    if (!ps.length) continue;
    for (const p of want.ticked) if (l[0].text.includes(NAME[p]) !== ps.includes(p)) fail(`"${l[0].text}" and ${p}`);
    if (!SAYS[way].test(l[0].text) || SAYS[way === "auto" ? "hand" : "auto"].test(l[0].text)) fail(`the ${way} line says "${l[0].text}"`);
  }
  if (SAYS.share.test(go) !== !!want.auto.length || SAYS.prepare.test(go) !== !!want.hand.length) fail(`the button says "${go}"`);
  if (SAYS.nothing.test(note) !== !want.auto.length) fail(`the undo note says "${note}"`);
  // the long video on its own card goes to YouTube with the same button: its own line says so
  const long = await page.locator(id("shs-long")).allTextContents();
  console.log(`[truth] ${want.state}: long video ${JSON.stringify(long)}`);
  if ((long.length === 1 && long[0].includes("YouTube")) !== want.long) fail(`the long video's line: ${JSON.stringify(long)}`);
  if (!want.long && want.ticked.length < 4) await cutOff();
  await page.locator(id("shs-go")).click();
  await page.locator(".shs-count-btns").waitFor();
  const titles = await page.locator(".shs-count-title").allTextContents();
  await shot("undo");
  console.log(`[truth] ${want.state}: countdown ${JSON.stringify(titles)}`);
  if (titles.length !== (want.auto.length ? 1 : 0) + (want.hand.length ? 1 : 0)) fail(`the countdown says ${JSON.stringify(titles)}`);
  await page.locator(".shs-count-btns .btn-ghost").click();
  // the prepared ones end with "ready, the last step is yours", the others as out
  for (const [kind, ps] of [["out", want.auto], ["hand", want.hand]])
    for (const p of ps) await page.locator(`${id(`shs-st-${p}`)}[data-kind="${kind}"]`).waitFor({ timeout: 90000 });
  await shot("result");
} catch (e) {
  await shot("fail");
  console.error("[truth] FAIL", e.message);
  process.exitCode = 1;
} finally {
  await browser.close();
}
