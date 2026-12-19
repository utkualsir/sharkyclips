// 1.2.117 "Video from photos", as somebody over 50 uses it: only clicks, never a drag (slideshow_check.py, golden path step 8).
//   node frontend/scripts/slideshow-check.mjs <app> <folder> <shots dir> <budget s> <language>
// <folder> holds good/ (10 photos), bad/ (one broken .jpg), song/ (one MP3), few/ (3 other photos).
// On every screen: letters of 16 px and more, headings of 22 px and more, buttons of 48 px and more, no technical word.
// Last stdout line: {"id", "few", "titles", "frames", "times", ...} for the checks that need the files.
import { mkdirSync, readdirSync } from "node:fs";
import { createRequire } from "node:module";
import { join } from "node:path";

const { chromium } = createRequire(import.meta.url)("playwright");
const [app, dir, shots, budgetArg, lang = "en"] = process.argv.slice(2);
const budget = Number(budgetArg || 300) * 1000;
const t0 = Date.now();
const say = (m) => console.log(`[slideshow ${((Date.now() - t0) / 1000).toFixed(1)}s] ${m}`);
const fail = (m) => {
  throw new Error(m);
};
const files = (d) => readdirSync(join(dir, d)).sort().map((f) => join(dir, d, f));
mkdirSync(shots, { recursive: true });
const browser = await chromium.launch({ channel: process.env.LAYOUT_CHANNEL || "msedge", headless: true });
const context = await browser.newContext({ viewport: { width: Number(process.env.SLIDES_VIEW?.split("x")[0] || 1366), height: Number(process.env.SLIDES_VIEW?.split("x")[1] || 820) } });
// the computer's own file window can't be clicked by a test: the page uses its normal file field instead, and the
// call it would make (the Pictures folder first) is kept to be checked
await context.addInitScript((l) => {
  if (!localStorage.getItem("cf-lang")) localStorage.setItem("cf-lang", l);
  window.__asked = [];
  window.showOpenFilePicker = (o) => {
    window.__asked.push(o);
    return Promise.reject(new DOMException("test", "NotAllowedError"));
  };
}, lang);
const page = await context.newPage();
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));
const id = (x) => page.locator(`[data-testid="${x}"]`);
const left = () => Math.max(1000, budget - (Date.now() - t0));
const until = async (what, fn, ms = 20000) => {
  const end = Date.now() + Math.min(ms, left());
  for (;;) {
    const v = await fn();
    if (v) return v;
    if (Date.now() > end) {
      await page.screenshot({ path: join(shots, "failed.png"), fullPage: true });
      fail(`${what}: not in time`);
    }
    await page.waitForTimeout(40);
  }
};

// ------------------------------------------------------------------ what every screen has to keep
const TECH = /\b(render\w*|bitrate|export\w*|LUFS|codec|encod\w*|fps|MP4|H\.?264|GPU|CPU|Whisper|LLM|Ollama|API|pixels?|piksel|json|server|sunucu|cache|upload ?job)\b/i;
let shotNo = 0;
const times = {};
async function screen(name, root = ".sl-page", scale = true) {
  await page.waitForTimeout(450); // a dialog has finished opening
  const bad = await page.evaluate(
    ([sel, size]) => {
      const out = [];
      const seen = (e) => {
        const r = e.getBoundingClientRect();
        const s = getComputedStyle(e);
        if (r.width < 2 || r.height < 2 || s.visibility === "hidden" || s.display === "none" || Number(s.opacity) === 0 || s.clipPath !== "none") return false;
        return !e.closest(".sr-only") && e.checkVisibility();
      };
      for (const r of document.querySelectorAll(sel)) {
        for (const e of r.querySelectorAll("*")) {
          if (!seen(e)) continue;
          const own = [...e.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent.trim()).join(" ").trim();
          const px = parseFloat(getComputedStyle(e).fontSize);
          if (own && /[\p{L}\p{N}]/u.test(own) && px < 16) out.push(`letters ${px}px: "${own.slice(0, 50)}"`);
          if (/^H[12]$/.test(e.tagName) && px < 22) out.push(`heading ${px}px: "${own}"`);
          if (size && e.matches("button:not(.toggle), a.btn, summary, input:not([type=checkbox]):not([hidden]), textarea") && e.getBoundingClientRect().height < 47.5)
            out.push(`button ${Math.round(e.getBoundingClientRect().height)}px high: "${(e.textContent || e.getAttribute("aria-label") || e.tagName).trim().slice(0, 50)}"`);
          if (own && e.scrollWidth > e.clientWidth + 2 && getComputedStyle(e).overflowX !== "visible" && e.tagName !== "INPUT") out.push(`cut off: "${own.slice(0, 50)}"`);
        }
        const main = [...r.querySelectorAll(".btn-primary")].filter(seen);
        if (main.length > 1) out.push(`${main.length} main buttons: ${main.map((b) => b.textContent.trim()).join(" | ")}`);
      }
      if (document.documentElement.scrollWidth > innerWidth + 1) out.push(`the page scrolls sideways (${document.documentElement.scrollWidth} > ${innerWidth})`);
      return { out, text: [...document.querySelectorAll(sel)].map((r) => r.innerText).join("\n") };
    },
    [root, scale],
  );
  shotNo++;
  await page.screenshot({ path: join(shots, `${String(shotNo).padStart(2, "0")}-${name}.png`), fullPage: root === ".sl-page" });
  // a song's or a photo's own file name may say what it likes
  const word = bad.text.replace(/\S+\.(mp3|mp4|wav|m4a|jpe?g|png|heic|webp|avif)\b/gi, "").replace(/MP3[^.。]*M4A/g, "").match(TECH);
  if (word) bad.out.push(`technical word: "${word[0]}"`);
  if (bad.out.length) fail(`${name}: ${bad.out.slice(0, 8).join("; ")}`);
}
const choose = async (button, list) => {
  const [c] = await Promise.all([page.waitForEvent("filechooser", { timeout: 10000 }), button.click()]);
  const at = Date.now();
  await c.setFiles(list);
  return at;
};
const count = () => page.locator(".sl-grid > li").count();
const order = () => page.locator(".sl-grid > li").evaluateAll((l) => l.map((x) => x.dataset.photo));
const canvas = () => id("sl-canvas").evaluate((c) => c.toDataURL("image/png"));
const seek = async (f) => {
  await id("sl-seek").evaluate((el, v) => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(el, String(v));
    el.dispatchEvent(new Event("input", { bubbles: true }));
  }, f);
  await page.waitForTimeout(60);
};
const note = (n) => id(`sl-note-${n}`);
const server = (pid) => page.evaluate((p) => fetch(`/api/slideshow/${p}`).then((r) => r.json()), pid);
const changed = async (what, before) => {
  const at = Date.now();
  await until(`${what}: the picture changes`, async () => (await canvas()) !== before, 5000);
  times[what] = Date.now() - at;
};
const ready = async (what) => {
  const at = Date.now();
  await until(`${what}: the video is ready`, async () => (await id("sl-share").count()) && (await id("sl-share").isEnabled()), 240000);
  return Date.now() - at;
};

try {
  // ---------------------------------------------------------------- the first screen, the help, choosing
  await page.goto(`${app}/#/`);
  await id("sl-home").waitFor({ timeout: 30000 });
  await page.waitForTimeout(3500); // the opening picture has gone
  await page.screenshot({ path: join(shots, "00-home.png") });
  const card = await id("sl-home").boundingBox();
  if (card.height < 90) fail(`the card on the first screen is small (${card.height} px)`);
  await id("sl-home").click();
  await id("sl-guide").waitFor({ timeout: 15000 });
  await screen("start-help");
  await page.locator(".sl-guide input[type=checkbox]").check();
  await id("sl-guide-close").click();
  await page.reload();
  await id("sl-choose").waitFor();
  await page.waitForTimeout(600);
  if (await id("sl-guide").count()) fail("the help is back after 'don't show again'");
  await screen("start");
  const good = files("good");
  let at = await choose(id("sl-choose"), [...good, ...files("bad")]);
  const asked = await page.evaluate(() => window.__asked[0]);
  if (asked?.startIn !== "pictures" || !asked.multiple) fail(`the file window does not start in the Pictures folder: ${JSON.stringify(asked)}`);
  await until("the first preview", async () => (await id("sl-canvas").count()) && (await id("sl-canvas").getAttribute("data-ready")) === "1", 30000);
  times.first_preview = Date.now() - at;
  await until("all photos", async () => (await count()) === 10, 60000);
  times.all_photos = Date.now() - at;
  await note("skipped").waitFor({ timeout: 10000 });
  const pid = decodeURIComponent(page.url().split("/").pop());
  const length = () => id("sl-length").innerText();
  if (!/^\D*20\D*$/.test(await length())) fail(`10 photos are not 20 seconds: ${await length()}`);
  say(`10 photos in ${times.all_photos} ms (first preview ${times.first_preview} ms), the broken one skipped: "${await note("skipped").locator("p").innerText()}"`);
  await page.waitForTimeout(6000);
  if (!(await note("skipped").count())) fail("the message went away by itself");
  await screen("photos");
  await note("skipped").locator("button").last().click();

  // ---------------------------------------------------------------- watch, order, delete, undo
  if (await id("sl-play").innerText() && (await page.locator(".sl-bigplay").count()) === 0) await id("sl-play").click(); // it plays by itself once: stop
  await seek(20);
  const o0 = await order();
  const cardOf = (i) => page.locator(".sl-grid > li").nth(i);
  let pic = await canvas();
  await cardOf(0).locator('[data-testid="sl-later"]').click();
  await changed("order", pic);
  const o1 = await order();
  if (o1[0] !== o0[1] || o1[1] !== o0[0]) fail("the right arrow did not move the photo");
  await cardOf(1).locator('[data-testid="sl-earlier"]').click();
  if (String(await order()) !== String(o0)) fail("the left arrow did not move it back");
  await cardOf(0).locator('[data-testid="sl-later"]').click();
  await until("the order is saved", async () => String((await server(pid)).photos.map((p) => p.id)) === String(o1));
  await cardOf(4).locator('[data-testid="sl-delete"]').click();
  await until("one photo less", async () => (await count()) === 9);
  await note("removed").waitFor();
  await screen("deleted");
  await note("removed").locator("button").first().click();
  await until("the photo is back", async () => String(await order()) === String(o1));

  // ---------------------------------------------------------------- the length and its limit
  await id("sl-longer").click();
  await until("longer", async () => /22/.test(await length()));
  await id("sl-shorter").click();
  await id("sl-shorter").click();
  await until("shorter", async () => /18/.test(await length()));
  pic = await canvas();
  const box = await id("sl-length-range").boundingBox();
  await page.mouse.click(box.x + box.width - 3, box.y + box.height / 2);
  await id("sl-limit").waitFor();
  await changed("length", pic).catch(() => {});
  const max = (await until("the limit is saved", async () => ((await server(pid)).length.total >= 179 ? await server(pid) : null))).length;
  await id("sl-longer").click();
  await page.waitForTimeout(300);
  if ((await server(pid)).length.total > max.max || max.max > 180) fail("the video got longer than the platforms allow");
  await id("sl-limit").scrollIntoViewIfNeeded();
  await screen("limit");
  for (let i = 0; i < 12 && (await server(pid)).length.total !== 20; i++) {
    await id("sl-undo").click();
    await page.waitForTimeout(150);
  }
  if ((await server(pid)).length.total !== 20) fail("undo did not bring the 20 seconds back");
  if (String(await order()) !== String(o1)) fail("undo took more back than the length");
  await page.keyboard.press("Control+y");
  await until("Ctrl+Y", async () => (await server(pid)).length.total !== 20);
  await page.keyboard.press("Control+z");
  await until("Ctrl+Z", async () => (await server(pid)).length.total === 20);

  // ---------------------------------------------------------------- other settings
  await id("sl-more").locator("summary").first().click();
  for (const look of ["slide", "zoom", "dip", "crossfade"]) {
    await seek(70);
    pic = await canvas();
    await id(`sl-look-${look}`).click();
    await until(`look ${look}`, async () => (await server(pid)).settings.transition === look);
    await seek((await server(pid)).timeline.segments[1].start + 6);
    if (look !== "crossfade" && (await canvas()) === pic) fail(`the look ${look} shows nothing`);
  }
  const hook = page.locator(".sl-switch input").first();
  const start = lang === "tr" ? "Güzel bir gün" : "A lovely day";
  await hook.fill(start);
  await hook.press("Enter");
  await until("the text at the start", async () => (await server(pid)).hook_text === start);
  await seek(40);
  await page.waitForTimeout(400);
  await screen("settings");
  await id("sl-more").locator("summary").first().click();

  // ---------------------------------------------------------------- saved by itself: closed and opened again
  const saved = await server(pid);
  await page.goto(`${app}/#/`);
  await id("sl-home").click();
  await id("sl-go-on").waitFor();
  await page.waitForTimeout(400);
  await screen("go-on");
  await id("sl-go-on").click();
  await until("the same photos", async () => (await count()) === 10);
  if (String(await order()) !== String(o1)) fail("the order was lost");
  if ((await server(pid)).hook_text !== saved.hook_text) fail("the text was lost");

  // ---------------------------------------------------------------- step 3: the video, titles, music
  await page.waitForTimeout(800);
  const frames = [];
  const tl = saved.timeline;
  for (const f of [0, 40, tl.segments[2].start + 8, tl.segments[5].start + 40, tl.outro_at - 1, tl.outro_at + 6, tl.frames - 1]) {
    await seek(f);
    await page.waitForTimeout(250);
    await id("sl-canvas").screenshot({ path: join(shots, "x.png") }).catch(() => {});
    frames.push({ frame: f, png: (await canvas()).split(",")[1] });
  }
  await id("sl-next").click();
  at = Date.now();
  await id("sl-cancel").waitFor({ timeout: 15000 });
  await screen("making");
  await id("sl-cancel").click();
  await id("sl-make").waitFor();
  await id("sl-make").click();
  at = Date.now();
  await ready("the first time");
  times.video = Date.now() - at;
  const v = await server(pid);
  if (v.export.duration !== 20) fail(`the video has ${v.export.duration} s`);
  await until("the texts", async () => !(await id("sl-looking").count()), 180000);
  if ((await id("sl-title").count()) < 3) fail("fewer than three titles");
  await ready("with the texts");
  await screen("share");
  const second = await id("sl-title").nth(1).innerText();
  await id("sl-title").nth(1).click();
  await until("the title", async () => (await server(pid)).words.title === second);
  const song = files("song")[0];
  at = await choose(id("sl-music-song"), [song]);
  await id("sl-song").waitFor({ timeout: 60000 });
  await until("the song", async () => (await server(pid)).settings.music === "song");
  await ready("with a song");
  times.with_song = Date.now() - at;
  const withSong = await page.evaluate((p) => fetch(`/api/slideshow/${p}/video.mp4`).then((r) => r.arrayBuffer()).then((b) => b.byteLength), pid);
  await id("sl-play").click();
  await page.waitForTimeout(900);
  const heard = await page.evaluate(() => {
    const a = document.querySelector(".sl-player audio");
    return a && !a.paused && a.currentTime > 0;
  });
  if (!heard) fail("the song can't be heard");
  await id("sl-play").click();
  await screen("song");
  await id("sl-music-self").click();
  await until("music by hand", async () => (await server(pid)).settings.music === "self");
  await ready("without the song");
  await id("sl-share").click();
  await id("sl-ask").waitFor();
  await screen("ask-by-hand", ".modal");
  const handText = await id("sl-ask").innerText();
  if (!/TikTok/.test(handText) || !/Instagram/.test(handText)) fail(`the question doesn't name the last step: ${handText}`);
  await id("sl-no").click();
  await id("sl-music-none").click();
  await until("no music", async () => (await server(pid)).settings.music === "none");
  await page.waitForTimeout(700);
  await ready("without music");

  // ---------------------------------------------------------------- one clear question, then everywhere
  await id("sl-share").click();
  await id("sl-ask").waitFor();
  await screen("ask", ".modal");
  const askText = await id("sl-ask").innerText();
  if (!/YouTube/.test(askText)) fail(`the question doesn't say where: ${askText}`);
  await id("sl-yes").click();
  const kinds = () => page.locator('[data-testid^="shs-st-"]').evaluateAll((els) => Object.fromEntries(els.map((e) => [e.dataset.testid.slice(7), e.dataset.kind])));
  await until("shared", async () => {
    const k = await kinds();
    return k.youtube === "out" && k.reels === "out" && k.facebook === "out" && k.tiktok === "hand";
  }, 120000);
  await screen("result", ".modal");
  say(`shared: ${JSON.stringify(await kinds())}`);
  const link = await page.locator('[data-testid="shs-st-youtube"] a').getAttribute("href");
  await page.locator(".shs-done-btn").click();
  await page.waitForTimeout(500);
  await id("sl-share").click();
  await id("sl-ask").waitFor();
  if (await id("sl-yes").count()) fail("the same video could be shared a second time");
  await screen("already", ".modal");
  await page.locator(".modal-x").click();

  // ---------------------------------------------------------------- the same photos in a new video: not a second time either
  const again = async (list) => {
    await page.goto(`${app}/#/slideshow`);
    await page.reload();
    await choose(id("sl-choose"), list);
    await until("the photos", async () => (await count()) === list.length, 60000);
    const p = decodeURIComponent(page.url().split("/").pop());
    await page.waitForTimeout(500);
    await id("sl-next").click();
    return p;
  };
  await again(good);
  await ready("the twin");
  await id("sl-share").click();
  await id("sl-ask").waitFor();
  const twin = await id("sl-ask").innerText(); // only TikTok, where the first one isn't posted yet
  if (/YouTube|Instagram|Facebook/.test(twin)) fail(`a second video of the same photos could be shared: ${twin}`);
  await page.locator(".modal-x").click();

  // ---------------------------------------------------------------- music by hand: YouTube goes, the others wait for one last step
  const few = await again(files("few"));
  await id("sl-music-self").click();
  await until("music by hand", async () => (await server(few)).settings.music === "self");
  await ready("a few photos");
  await id("sl-share").click();
  await id("sl-yes").click();
  await until("by hand", async () => {
    const k = await kinds();
    return k.youtube === "out" && k.reels === "hand" && k.tiktok === "hand";
  }, 120000);
  await screen("result-by-hand", ".modal");
  await page.locator('[data-testid="shs-st-reels"] button').first().click();
  await id("help-reels").waitFor({ timeout: 20000 });
  await page.waitForTimeout(600);
  await screen("last-step", ".modal");
  if (errors.length) fail(`errors on the page: ${errors.join("; ")}`);
  const words = (await server(pid)).words;
  console.log(JSON.stringify({ id: pid, few, titles: words.titles, title: second, words, language: v.language, frames, times, link, max: max.max, with_song: withSong, order: o1 }));
} catch (e) {
  await page.screenshot({ path: join(shots, "failed.png"), fullPage: true }).catch(() => {});
  console.error(`slideshow check FAILED: ${e.message}${errors.length ? ` (page errors: ${errors.join("; ")})` : ""}`);
  process.exitCode = 1;
} finally {
  await browser.close();
}
