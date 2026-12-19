// The live preview of the photo slideshow (1.2.117): a canvas, one big play button with a word on it, and a line to jump.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { fmtTime } from "../format";
import { useI18n } from "../i18n";
import { useMotion } from "../motion";
import { drawFrame, FPS, moment, picture, timeline, type SlideScene, type SlideTransition } from "../slideplay";
import { slideUrls, type SlideshowView } from "../slideshow";
import { Icon } from "./Icons";

export function SlidePlayer({ v, length, transition, song, auto = false }: { v: SlideshowView; length: number; transition?: SlideTransition; song: boolean; auto?: boolean }) {
  const { t } = useI18n();
  const calm = useMotion() !== "full";
  const canvas = useRef<HTMLCanvasElement>(null);
  const audio = useRef<HTMLAudioElement>(null);
  const frame = useRef(0);
  const [shown, setShown] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [, redraw] = useState(0);
  const n = v.photos.length;
  const same = length === v.length.total && n === v.timeline.segments.length;
  const tl = useMemo(() => (same ? v.timeline : timeline(n, length, v.settings.outro)), [same, v.timeline, n, length, v.settings.outro]);
  const again = useCallback(() => redraw((x) => x + 1), []);

  // texts follow a length that is still being dragged, roughly; the exact places come with the answer
  const k = tl.frames / Math.max(1, v.timeline.frames);
  const scene: SlideScene = {
    timeline: tl,
    transition: transition ?? v.settings.transition,
    zooms: v.photos.map((p) => p.zoom),
    photo: (i) => (v.photos[i] ? picture(slideUrls.view(v.id, v.photos[i].id), again) : null),
    overlays: v.overlays.map((o) => ({
      start: same || o.kind === "hook" ? o.start : Math.round(o.start * k),
      end: same || o.kind === "hook" ? o.end : Math.round(o.end * k),
      image: picture(slideUrls.text(v.id, o.key), again),
    })),
    sprite: { image: v.settings.outro ? picture(slideUrls.outro(v.id), again) : null, ...v.sprite },
  };
  const now = useRef(scene);
  now.current = scene;
  const draw = useCallback(() => {
    const ctx = canvas.current?.getContext("2d", { alpha: false });
    if (ctx) drawFrame(ctx, now.current, Math.floor(frame.current));
  }, []);

  useEffect(() => {
    frame.current = Math.min(frame.current, tl.frames - 1);
    draw();
  }); // every change of the slideshow shows at once

  useEffect(() => {
    v.photos.forEach((p) => picture(slideUrls.view(v.id, p.id), again)); // all of them, before they are needed
  }, [v.photos, v.id, again]);

  useEffect(() => {
    if (!playing) {
      audio.current?.pause();
      return;
    }
    let last = performance.now();
    let tick = 0;
    let raf = 0;
    const a = song ? audio.current : null;
    if (a) {
      a.currentTime = Math.min(frame.current / FPS, Math.max(0, (a.duration || 1e9) - 0.05));
      a.play().catch(() => {});
    }
    const step = (at: number) => {
      // the song leads (never out of step with it); without one, the clock does
      if (a && !a.paused && !a.ended && a.readyState >= 2) frame.current = a.currentTime * FPS;
      else frame.current += (Math.min(250, at - last) / 1000) * FPS;
      last = at;
      if (frame.current >= now.current.timeline.frames) {
        frame.current = 0;
        setPlaying(false);
        setShown(0);
        draw();
        return;
      }
      draw();
      if (++tick % 6 === 0) setShown(Math.floor(frame.current));
      raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => {
      cancelAnimationFrame(raf);
      a?.pause();
    };
  }, [playing, song, draw]);

  // the first photos are there: it plays by itself once (not for somebody who asked for less motion)
  const first = scene.photo(0) != null;
  const began = useRef(false);
  useEffect(() => {
    if (began.current || !auto || !first || calm) return;
    began.current = true;
    setPlaying(true);
  }, [auto, first, calm]);

  const seek = (f: number) => {
    frame.current = f;
    setShown(f);
    if (audio.current) audio.current.currentTime = f / FPS;
    draw();
  };
  const which = n ? moment(tl, shown).a + 1 : 0;
  return (
    <div className="sl-player">
      <button type="button" className="sl-screen" onClick={() => setPlaying((p) => !p)} aria-label={playing ? t("slideshow.stop") : t("slideshow.watch")}>
        <canvas ref={canvas} width={720} height={1280} data-testid="sl-canvas" data-ready={first ? "1" : "0"} data-frames={tl.frames} />
        {!playing && (
          <span className="sl-bigplay" aria-hidden="true">
            <Icon name="play" size={44} />
          </span>
        )}
      </button>
      <div className="sl-controls">
        <button type="button" className="btn sl-btn" onClick={() => setPlaying((p) => !p)} data-testid="sl-play">
          <Icon name={playing ? "pause" : "play"} size={22} /> {playing ? t("slideshow.stop") : t("slideshow.watch")}
        </button>
        <span className="sl-time">
          {fmtTime(Math.floor(shown / FPS))} / {fmtTime(Math.round(tl.total))}
        </span>
      </div>
      <input
        type="range"
        className="sl-range sl-seek"
        min={0}
        max={Math.max(0, tl.frames - 1)}
        step={1}
        value={Math.min(shown, tl.frames - 1)}
        aria-label={t("slideshow.seek")}
        aria-valuetext={t("slideshow.photo_of", { i: which, total: n })}
        data-testid="sl-seek"
        onChange={(e) => {
          setPlaying(false);
          seek(Number(e.target.value));
        }}
      />
      {song && v.song && <audio ref={audio} src={slideUrls.song(v.id, v.song.digest, v.length.total)} preload="auto" />}
    </div>
  );
}
