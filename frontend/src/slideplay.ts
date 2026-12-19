// The live preview of a photo slideshow (1.2.117): every frame is drawn in the browser, so each change shows at once.
// The same numbers as backend/sharkyclips/slideshow.py (timeline, zoom_at) and slideframes.py (moment, Painter.frame):
// change both sides together (test_slideshow.py and frontend/scripts/slideshow-check.mjs compare them).

export type SlideTransition = "crossfade" | "slide" | "zoom" | "dip";

export interface SlideZoom {
  z: number;
  fx: number;
  fy: number;
}

export interface SlideTimeline {
  fps: number;
  frames: number;
  total: number;
  per_photo: number;
  xfade: number;
  segments: { start: number; len: number; tail: number }[];
  outro_at: number | null;
  outro_frames: number;
  outro_xfade: number;
}

export interface SlideOverlay {
  key: string;
  kind: "hook" | "label";
  text: string;
  start: number;
  end: number;
}

export const FPS = 30;
const XFADE_S = 0.6;
const OUTRO_S = 1.5;
const OUTRO_XFADE_S = 0.4;
const FADE = 8;
const ZOOM_OUT = 0.22;

/** Python's round(): a half goes to the even number. */
function round(x: number): number {
  const f = Math.floor(x);
  const d = x - f;
  if (d !== 0.5) return Math.round(x);
  return f % 2 === 0 ? f : f + 1;
}

export function timeline(n: number, total: number, outro: boolean): SlideTimeline {
  const frames = round(total * FPS);
  const logo = outro ? round(OUTRO_S * FPS) : 0;
  const pics = frames - logo;
  const starts = Array.from({ length: n + 1 }, (_, k) => (n ? round((k * pics) / n) : 0));
  const x = n ? round(Math.min(XFADE_S * FPS, pics / n / 3)) : 0;
  const ox = outro ? Math.floor(OUTRO_XFADE_S * FPS) : 0;
  return {
    fps: FPS,
    frames,
    total: frames / FPS,
    per_photo: n ? pics / n / FPS : 0,
    xfade: x,
    segments: Array.from({ length: n }, (_, k) => ({ start: starts[k], len: starts[k + 1] - starts[k], tail: k === n - 1 ? ox : x })),
    outro_at: outro ? pics : null,
    outro_frames: logo,
    outro_xfade: ox,
  };
}

const clamp = (x: number) => Math.min(1, Math.max(0, x));
const smooth = (a: number) => {
  const x = clamp(a);
  return x * x * (3 - 2 * x);
};

export interface SlideScene {
  timeline: SlideTimeline;
  transition: SlideTransition;
  zooms: SlideZoom[];
  photo: (k: number) => CanvasImageSource | null;
  overlays: { start: number; end: number; image: CanvasImageSource | null }[];
  sprite: { image: CanvasImageSource | null; w: number; h: number; cols: number };
}

/** What frame i shows (slideframes.moment). */
export function moment(tl: SlideTimeline, i: number) {
  const segs = tl.segments;
  let k = 0;
  while (k + 1 < segs.length && segs[k + 1].start <= i) k++;
  const at = (j: number) => (i - segs[j].start) / Math.max(1, segs[j].len + segs[j].tail - 1);
  let a = k;
  let b = -1;
  let mix = 0;
  if (k > 0 && i - segs[k].start < tl.xfade) {
    a = k - 1;
    b = k;
    mix = (i - segs[k].start + 1) / (tl.xfade + 1);
  }
  let logo = -1;
  if (tl.outro_at != null && i >= tl.outro_at) {
    logo = i - tl.outro_at;
    mix = Math.min(1, (logo + 1) / (tl.outro_xfade + 1));
    b = -1;
  }
  return { a, ap: segs.length ? at(a) : 0, b, bp: b >= 0 ? at(b) : 0, mix, logo };
}

export function drawFrame(ctx: CanvasRenderingContext2D, s: SlideScene, i: number, W = ctx.canvas.width, H = ctx.canvas.height) {
  const tl = s.timeline;
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = 1;
  if (!tl.segments.length) return ctx.clearRect(0, 0, W, H);
  const photo = (k: number, p: number, alpha: number, extra = 1, dx = 0) => {
    const im = s.photo(k);
    const m = s.zooms[k] ?? { z: 1, fx: 0.5, fy: 0.5 };
    const q = clamp(p);
    const z = 1 + (m.z - 1) * (k % 2 === 0 ? q : 1 - q);
    const fx = m.fx * W;
    const fy = m.fy * H;
    ctx.globalAlpha = alpha;
    ctx.setTransform(z * extra, 0, 0, z * extra, (fx - z * fx) * extra + ((1 - extra) * W) / 2 + dx, (fy - z * fy) * extra + ((1 - extra) * H) / 2);
    if (im) ctx.drawImage(im, 0, 0, W, H);
    else {
      ctx.fillStyle = "#0b1020";
      ctx.fillRect(0, 0, W, H);
    }
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.globalAlpha = 1;
  };
  ctx.imageSmoothingQuality = "high";
  const m = moment(tl, Math.max(0, Math.min(tl.frames - 1, i)));
  const e = smooth(m.mix);
  if (m.logo >= 0) {
    if (e < 1) photo(m.a, m.ap, 1);
    const sp = s.sprite;
    if (sp.image) {
      ctx.globalAlpha = e;
      const f = Math.min(tl.outro_frames - 1, m.logo);
      ctx.drawImage(sp.image, (f % sp.cols) * sp.w, Math.floor(f / sp.cols) * sp.h, sp.w, sp.h, 0, 0, W, H);
      ctx.globalAlpha = 1;
    }
  } else if (m.b < 0) photo(m.a, m.ap, 1);
  else if (s.transition === "slide") {
    const dx = e * W;
    photo(m.a, m.ap, 1, 1, -dx);
    photo(m.b, m.bp, 1, 1, W - dx);
  } else if (s.transition === "dip") {
    ctx.fillStyle = "#000";
    ctx.fillRect(0, 0, W, H);
    if (m.mix < 0.5) photo(m.a, m.ap, Math.abs(1 - 2 * e));
    else photo(m.b, m.bp, Math.abs(1 - 2 * e));
  } else {
    photo(m.a, m.ap, 1, s.transition === "zoom" ? 1 + ZOOM_OUT * e : 1);
    photo(m.b, m.bp, e);
  }
  for (const o of s.overlays) {
    if (i < o.start || i >= o.end || !o.image) continue;
    ctx.globalAlpha = Math.min(1, (i - o.start + 1) / FADE, (o.end - i) / FADE);
    ctx.drawImage(o.image, 0, 0, W, H);
  }
  ctx.globalAlpha = 1;
}

// ------------------------------------------------------------------ pictures, kept while the page is open

const pictures = new Map<string, { image: HTMLImageElement; ready: boolean }>();

/** The picture when it is there, else null (and `onReady` once it is). */
export function picture(url: string, onReady: () => void): HTMLImageElement | null {
  let p = pictures.get(url);
  if (!p) {
    const image = new Image();
    p = { image, ready: false };
    pictures.set(url, p);
    image.src = url;
    if (pictures.size > 200) pictures.delete(pictures.keys().next().value!);
  }
  if (p.ready) return p.image;
  const me = p;
  me.image
    .decode()
    .then(() => {
      me.ready = true;
      onReady();
    })
    .catch(() => {
      pictures.delete(url); // asked again with the next draw
    });
  return null;
}
