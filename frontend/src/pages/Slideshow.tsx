// Photo slideshow (1.2.72, rebuilt in 1.2.117), made for somebody who can copy photos to the computer and nothing more:
// 1 choose the photos, 2 watch the video, 3 share it everywhere. One big button with words on every screen, everything
// works with clicks alone, everything can be undone, and no message goes away before it was read.
import { useCallback, useEffect, useRef, useState, type DragEvent } from "react";
import { ApiError } from "../api";
import { Icon } from "../components/Icons";
import { SlideEdit } from "../components/SlideEdit";
import { ChoosePhotos, Guide, Notes, Steps, type Note } from "../components/SlideParts";
import { SlideShare } from "../components/SlideShare";
import { DeleteDialog, useUndoToast } from "../components/Trash";
import { ProgressBar } from "../components/ui";
import { useI18n } from "../i18n";
import { useJobs } from "../jobs";
import { go, href } from "../router";
import {
  askMixed,
  isPhoto,
  mayBePhotos,
  slideshowApi,
  slideUrls,
  sortDrop,
  startSlideshow,
  takeFiles,
  uploadPhoto,
  type SlideChange,
  type SlideshowRow,
  type SlideshowView,
} from "../slideshow";
import "../slideshow.css";

/** Dropping photos or a folder anywhere on these screens (an extra: every step works with clicks). */
function usePhotoDrop(onPhotos: (f: File[]) => void) {
  const [drag, setDrag] = useState(false);
  return {
    drag,
    on: {
      onDragOver: (e: DragEvent) => {
        if (!e.dataTransfer.types.includes("Files")) return;
        e.preventDefault();
        setDrag(true);
      },
      onDragLeave: (e: DragEvent) => !e.relatedTarget && setDrag(false),
      onDrop: (e: DragEvent) => {
        setDrag(false);
        if (!mayBePhotos(e.dataTransfer)) return; // a video: the app-wide guard takes it
        e.preventDefault();
        void sortDrop(e.dataTransfer).then((d) => (d.videos.length && d.photos.length ? askMixed(d) : onPhotos([...d.photos, ...d.other])));
      },
    },
  };
}

// ------------------------------------------------------------------ step 1: choose the photos

/** #/slideshow */
export function SlideshowList() {
  const { t, num } = useI18n();
  const [rows, setRows] = useState<SlideshowRow[]>([]);
  const [guide, setGuide] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notes, setNotes] = useState<Note[]>([]);
  const [deleting, setDeleting] = useState<string | null>(null);
  const undoDelete = useUndoToast();
  const load = useCallback(() => {
    slideshowApi
      .list()
      .then((r) => {
        setRows(r.rows);
        setGuide(r.guide);
      })
      .catch(() => {});
  }, []);
  useEffect(load, [load]);

  const start = async (files: File[]) => {
    if (busy) return;
    if (!files.some(isPhoto)) {
      setNotes([{ id: "none", kind: "warn", text: t("slideshow.no_photos_in") }]);
      return;
    }
    setBusy(true);
    try {
      go(href.slideshow(await startSlideshow(files)));
    } catch {
      setBusy(false);
      setNotes([{ id: "oops", kind: "warn", text: t("slideshow.try_again_text"), action: { label: t("slideshow.try_again"), run: () => void start(files) } }]);
    }
  };
  const { drag, on } = usePhotoDrop((f) => void start(f));
  const last = rows.find((r) => r.photos > 0 && !["shared", "working", "scheduled"].includes(r.share?.kind ?? ""));
  const others = rows.filter((r) => r.id !== last?.id);

  return (
    <main className="page sl-page" {...on}>
      <Steps at={1} />
      <div className="sl-hero">
        <h1>{t("slideshow.home_title")}</h1>
        <p>{t("slideshow.lede")}</p>
      </div>
      {guide && (
        <Guide
          onClose={(forever) => {
            setGuide(false);
            if (forever) slideshowApi.guide(true).catch(() => {});
          }}
        />
      )}
      <Notes notes={notes} close={() => setNotes([])} />
      <section className={`sl-choose${drag ? " drag" : ""}`}>
        <ChoosePhotos onFiles={start} label={t("slideshow.choose")} primary busy={busy} />
        <p>{t("slideshow.choose_hint")}</p>
      </section>

      {last && (
        <section className="sl-go-on" aria-labelledby="sl-go-on-h">
          {last.first && <img src={slideUrls.thumb(last.id, last.first)} alt="" />}
          <div>
            <h2 id="sl-go-on-h">{t("slideshow.go_on")}</h2>
            <p dir="auto">{last.title}</p>
            <p>{t("slideshow.row_photos", { n: last.photos })}</p>
          </div>
          <a className="btn sl-btn" href={href.slideshow(last.id)} data-testid="sl-go-on">
            {t("slideshow.go_on_btn")}
          </a>
        </section>
      )}

      {others.length > 0 && (
        <details className="sl-more ss-recent">
          <summary>{t("slideshow.recent")}</summary>
          <ul className="sl-rows">
            {others.map((r) => (
              <li key={r.id}>
                <a href={href.slideshow(r.id)}>
                  {r.first ? <img src={slideUrls.thumb(r.id, r.first)} alt="" loading="lazy" /> : <Icon name="image" size={28} />}
                  <span>
                    <b dir="auto">{r.title}</b>
                    <span>
                      {t("slideshow.row_photos", { n: r.photos })}
                      {r.share?.kind === "shared" ? ` · ${t("slideshow.row_shared")}` : r.duration ? ` · ${t("slideshow.seconds", { s: num(Math.round(r.duration)) })}` : ""}
                    </span>
                  </span>
                </a>
                <button type="button" className="btn sl-btn" onClick={() => setDeleting(r.id)} aria-label={t("trash.delete_named", { title: r.title })}>
                  {t("slideshow.delete")}
                </button>
              </li>
            ))}
          </ul>
        </details>
      )}
      {deleting && (
        <DeleteDialog
          projectId={deleting}
          clipIds={null}
          onClose={() => setDeleting(null)}
          onDeleted={(item) => {
            setDeleting(null);
            load();
            undoDelete(item, load);
          }}
        />
      )}
    </main>
  );
}

// ------------------------------------------------------------------ one slideshow: steps 2 and 3

/** #/slideshow/<id> */
export function SlideshowEditor({ id }: { id: string }) {
  const { t, num } = useI18n();
  const { jobs, finishedTick } = useJobs();
  const [v, setV] = useState<SlideshowView | null>(null);
  const [gone, setGone] = useState(false);
  const [adding, setAdding] = useState<{ done: number; total: number } | null>(null);
  const [notes, setNotes] = useState<Note[]>([]);
  const [mode, setMode] = useState<"edit" | "share" | null>(null);
  const asked = useRef(0);
  const note = useCallback((n: Note) => setNotes((x) => [...x.filter((y) => y.id !== n.id), n]), []);

  // answers may come back in another order: an older one never replaces a newer one
  // and questions go out one after the other, so two quick clicks arrive in their order
  const last = useRef<Promise<unknown>>(Promise.resolve());
  const show = useCallback((ask: () => Promise<SlideshowView>) => {
    const mine = ++asked.current;
    const run = last.current.then(ask);
    last.current = run.catch(() => {});
    return run.then((nv) => {
      if (mine === asked.current) setV(nv);
      return nv;
    });
  }, []);
  const oops = useCallback(
    (again?: () => void) =>
      note({ id: "oops", kind: "warn", text: t("slideshow.try_again_text"), action: again && { label: t("slideshow.try_again"), run: again } }),
    [note, t],
  );
  const load = useCallback(() => {
    show(() => slideshowApi.get(id)).catch((e) => (e instanceof ApiError && e.status === 404 ? setGone(true) : oops(load)));
  }, [id, show, oops]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(load, [load, finishedTick]);
  useEffect(() => {
    if (v && !mode) setMode(v.photos.length ? v.settings.step : "edit"); // where the user left it
  }, [v, mode]);

  const change = useCallback((body: SlideChange) => show(() => slideshowApi.update(id, body)).catch(() => oops()), [id, show, oops]);

  // ---------------------------------------------------------------- adding photos, four at a time
  const add = useCallback(
    async (files: File[], twice = false) => {
      const good = files.filter(isPhoto);
      const skipped = files.filter((f) => !isPhoto(f)).map((f) => f.name);
      setAdding({ done: 0, total: good.length || 1 });
      const now = await slideshowApi.get(id).catch(() => null);
      const max = now?.limits.max_photos ?? 30;
      const room = Math.max(0, max - (now?.photos.length ?? 0));
      const todo = good.slice(0, room);
      const out = good.slice(room);
      const same: File[] = [];
      const lost: File[] = [];
      const batch = `${Date.now()}`;
      const total = todo.length;
      let done = 0;
      let added = 0;
      let refresh = 0;
      setAdding({ done, total: total || 1 });
      const next = async (): Promise<void> => {
        const f = todo.shift();
        if (!f) return;
        try {
          await uploadPhoto(id, f, batch, twice);
          added++;
          if (!refresh)
            refresh = window.setTimeout(() => {
              refresh = 0;
              show(() => slideshowApi.get(id)).catch(() => {});
            }, 80);
        } catch (e) {
          const code = (e as ApiError).code;
          if (code === "photo_twice") same.push(f);
          else if (code === "photo_full") out.push(f);
          else if (code === "offline") lost.push(f);
          else skipped.push(f.name);
        }
        done++;
        setAdding({ done, total });
        return next();
      };
      await Promise.all([next(), next(), next(), next()]);
      window.clearTimeout(refresh);
      const nv = await show(() => slideshowApi.get(id)).catch(() => null);
      setAdding(null);
      const left = nv?.photos.length ?? added;
      if (skipped.length) {
        const what =
          skipped.length === 1
            ? t("slideshow.skipped_1", { name: skipped[0] })
            : t("slideshow.skipped_n", { count: num(skipped.length), names: skipped.slice(0, 5).join(", ") });
        note({ id: "skipped", kind: "warn", text: `${what} ${left ? t("slideshow.going_on", { n: left }) : t("slideshow.other_photos")}` });
      }
      if (out.length) note({ id: "full", kind: "info", text: t("slideshow.full", { max: num(max), count: num(out.length) }) });
      if (same.length)
        note({
          id: "twice",
          kind: "info",
          text: same.length === 1 ? t("slideshow.twice_1", { name: same[0].name }) : t("slideshow.twice_n", { count: num(same.length) }),
          action: { label: t("slideshow.twice_add"), run: () => void add(same, true) },
        });
      if (lost.length) oops(() => void add(lost, twice));
      if (added) slideshowApi.words(id).catch(() => {}); // it looks at the photos while the video is being watched
    },
    [id, show, note, oops, t, num],
  );
  const addRef = useRef(add);
  addRef.current = add;
  useEffect(() => {
    const files = takeFiles(id);
    if (files.length) void addRef.current(files);
  }, [id]);
  const { drag, on } = usePhotoDrop((f) => void add(f));

  const back = useCallback((redo: boolean) => void show(() => (redo ? slideshowApi.redo(id) : slideshowApi.undo(id))).catch(() => oops()), [id, show, oops]);
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement | null;
      if (!(e.ctrlKey || e.metaKey) || e.altKey || document.querySelector('[aria-modal="true"]')) return;
      if (el?.matches?.("input:not([type=range]):not([type=checkbox]), textarea")) return; // the letters of a text: the browser's own undo
      const k = e.key.toLowerCase();
      if (k !== "z" && k !== "y") return;
      e.preventDefault();
      back(k === "y" || e.shiftKey);
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [back]);

  const step = (s: "edit" | "share") => {
    setMode(s);
    setNotes([]);
    void change({ step: s });
    window.scrollTo({ top: 0 });
  };

  if (gone)
    return (
      <main className="page sl-page">
        <Notes notes={[{ id: "gone", kind: "warn", text: t("slideshow.gone") }]} close={() => go(href.slideshows)} />
      </main>
    );
  if (!v || !mode)
    return (
      <main className="page sl-page">
        <Notes notes={notes} close={() => setNotes([])} />
        <p className="sl-wait">
          <span className="spinner" /> {t("common.loading")}
        </p>
      </main>
    );

  const job = (kind: "slideshow_texts" | "slideshow_export") =>
    jobs.filter((j) => j.project_id === id && j.kind === kind).sort((a, b) => b.created - a.created)[0] ?? v.jobs[kind];
  return (
    <main className="page sl-page" {...on}>
      <Steps at={mode === "edit" ? 2 : 3} />
      <div className="sl-bar">
        <button type="button" className="btn sl-btn" onClick={() => (mode === "edit" ? go(href.slideshows) : step("edit"))} data-testid="sl-back">
          <Icon name="chevron-left" size={20} className="flip-rtl" /> {t("slideshow.back")}
        </button>
        <h1>{t(mode === "edit" ? "slideshow.edit_title" : "slideshow.share_title")}</h1>
        <div className="sl-undo">
          <button type="button" className="btn sl-btn" disabled={!v.undo} onClick={() => back(false)} data-testid="sl-undo">
            <Icon name="undo" size={22} /> {t("slideshow.undo")}
          </button>
          <button type="button" className="btn sl-btn" disabled={!v.redo} onClick={() => back(true)} data-testid="sl-redo">
            <Icon name="undo" size={22} className="sl-mirror" /> {t("slideshow.redo")}
          </button>
        </div>
      </div>
      <Notes notes={notes} close={(x) => setNotes((l) => l.filter((y) => y.id !== x))} />
      {adding && (
        <div className="sl-adding" role="status">
          <p>{t("slideshow.adding", { i: num(adding.done), total: num(adding.total) })}</p>
          <ProgressBar value={adding.done / adding.total} label={t("slideshow.adding", { i: num(adding.done), total: num(adding.total) })} />
        </div>
      )}
      {mode === "edit" || !v.photos.length ? (
        <SlideEdit
          v={v}
          setV={setV}
          drag={drag}
          busy={!!adding}
          add={(f) => void add(f)}
          change={change}
          remove={(p) =>
            show(() => slideshowApi.remove(id, p)).catch((e) => {
              oops();
              throw e;
            })
          }
          note={note}
          undo={() => back(false)}
          onNext={() => step("share")}
        />
      ) : (
        <SlideShare v={v} show={show} change={change} note={note} oops={oops} words={job("slideshow_texts")} video={job("slideshow_export")} />
      )}
    </main>
  );
}
