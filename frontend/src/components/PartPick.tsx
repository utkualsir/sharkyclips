// 1.2.134 (#22) "Only a part of it": closed by default (then nothing is different); open, two times and what they mean.
import { useEffect, useId, useRef, useState } from "react";
import { desktopPathFor, importApi, inDesktopWindow } from "../api";
import { fmtTime } from "../format";
import { useI18n } from "../i18n";
import { checkPart, type PartAsk, type PartCheck, type VideoPart } from "../part";
import { Icon } from "./Icons";

export interface PartChoice {
  /** ties the button to its box, wherever the two stand */
  id: string;
  open: boolean;
  setOpen: (v: boolean) => void;
  start: string;
  end: string;
  set: (k: "start" | "end", v: string) => void;
  /** the video's length, when it is known before the import */
  full: number | null;
  looking: boolean;
  check: PartCheck;
  /** the start button was pressed: what is wrong is shown now, also in a field nobody has left yet */
  asked: boolean;
  /** true = it can start; false = the problem is shown and its field has the focus */
  ready: () => boolean;
  part: PartAsk | null;
  focus: React.RefObject<HTMLDivElement | null>;
  reset: () => void;
  /** the import failed: its times are here again */
  restore: (p: PartAsk) => void;
}

/** The length of a file as the browser reads it (null: a kind of video it can't open). */
function lengthOf(file: File): Promise<number | null> {
  return new Promise((done) => {
    const url = URL.createObjectURL(file);
    const v = document.createElement("video");
    const end = (n: number | null) => {
      window.clearTimeout(timer);
      v.removeAttribute("src");
      URL.revokeObjectURL(url);
      done(n);
    };
    const timer = window.setTimeout(() => end(null), 15000);
    v.preload = "metadata";
    v.onloadedmetadata = () => end(isFinite(v.duration) && v.duration > 0 ? v.duration : null);
    v.onerror = () => end(null);
    v.src = url;
  });
}

export function usePart(file: File | null, link: string): PartChoice {
  const [open, setOpen] = useState(false);
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [full, setFull] = useState<number | null>(null);
  const [looking, setLooking] = useState(false);
  const [asked, setAsked] = useState(false);
  const focus = useRef<HTMLDivElement>(null);
  const id = useId();
  const source = link.trim();
  // only while it is open: closed, nothing is asked and nothing is read
  useEffect(() => {
    setFull(null);
    setLooking(false);
    if (!open || (!file && source.length < 4)) return;
    let live = true;
    const wait = window.setTimeout(
      async () => {
        setLooking(true);
        let n: number | null = null;
        try {
          if (file) {
            n = await lengthOf(file);
            const path = n == null && inDesktopWindow() ? await desktopPathFor(file) : null;
            if (path) n = (await importApi.length(path)).duration;
          } else n = (await importApi.length(source)).duration;
        } catch {
          /* not known: the import says what is wrong with the link */
        }
        if (!live) return;
        setFull(n);
        setLooking(false);
      },
      file ? 0 : 700,
    );
    return () => {
      live = false;
      window.clearTimeout(wait);
    };
  }, [open, file, source]);
  const check = checkPart(start, end, full);
  return {
    id,
    open,
    setOpen: (v) => (setOpen(v), setAsked(false)),
    start,
    end,
    set: (k, v) => (k === "start" ? setStart(v) : setEnd(v), setAsked(false)),
    full,
    looking,
    check,
    asked,
    ready: () => {
      if (!open || !check.problem) return true;
      setAsked(true);
      focus.current?.querySelector<HTMLInputElement>(`[data-part="${check.field}"]`)?.focus();
      return false;
    },
    part: open ? check.part : null,
    focus,
    reset: () => (setOpen(false), setStart(""), setEnd(""), setAsked(false)),
    restore: (x) => (setOpen(true), setStart(x.start ? fmtTime(x.start) : ""), setEnd(x.end != null ? fmtTime(x.end) : ""), setAsked(false)),
  };
}

/** The button that opens it. */
export function PartToggle({ p, disabled }: { p: PartChoice; disabled?: boolean }) {
  const { t } = useI18n();
  return (
    <button type="button" className="part-toggle" aria-expanded={p.open} aria-controls={`${p.id}-box`} onClick={() => p.setOpen(!p.open)} disabled={disabled} data-testid="part-toggle">
      <Icon name="scissors" size={16} /> <span>{t("part.title")}</span>
      <Icon name="chevron-down" size={16} className="part-arrow" />
    </button>
  );
}

/** `action`: the start button of a screen where a video otherwise starts by itself. `apart`: the button that opens it
 * (PartToggle) stands somewhere else (the home screen has it in the video box). */
export function PartPick({ p, disabled, action, apart }: { p: PartChoice; disabled?: boolean; action?: React.ReactNode; apart?: boolean }) {
  const { t } = useI18n();
  const id = p.id;
  const [left, setLeft] = useState<{ start?: boolean; end?: boolean }>({});
  const { problem, field, length, part } = p.check;
  // a problem shows when its field was left (an end can be half typed: "1:3"), or when you want to start
  const show = problem && (p.asked || (field && left[field] && (field === "end" || problem !== "part_order"))) ? problem : null;
  const box = (k: "start" | "end") => (
    <label className="part-field">
      <span className="field-label">{t(`part.${k}`)}</span>
      <input
        className="input mono"
        dir="ltr"
        data-part={k}
        data-testid={`part-${k}`}
        value={p[k]}
        maxLength={12}
        autoComplete="off"
        placeholder={k === "start" ? "0:00" : p.full ? fmtTime(p.full) : "1:30:00"}
        disabled={disabled}
        aria-invalid={!!show && field === k}
        aria-describedby={show && field === k ? `${id}-bad` : `${id}-${k}`}
        onChange={(e) => (p.set(k, e.target.value), setLeft((l) => ({ ...l, [k]: false })))}
        onBlur={(e) => e.target.value && setLeft((l) => ({ ...l, [k]: true }))}
      />
      <span className="field-hint" id={`${id}-${k}`}>
        {t(`part.${k}_empty`)}
      </span>
    </label>
  );
  if (apart && !p.open) return null;
  return (
    <div className={`part-pick${p.open ? " is-open" : ""}`} data-testid="part-pick">
      {!apart && <PartToggle p={p} disabled={disabled} />}
      {p.open && (
        <div className="part-box" id={`${id}-box`} ref={p.focus} role="group" aria-label={t("part.title")}>
          <div className="part-fields">
            {box("start")}
            {box("end")}
          </div>
          <p className="field-hint part-how">{t("part.how")}</p>
          <div aria-live="polite" className="part-say" data-testid="part-say">
            {p.looking ? (
              <span className="muted">
                <span className="spinner" /> {t("part.looking")}
              </span>
            ) : p.full ? (
              <span className="muted">{t("part.full", { t: fmtTime(p.full) })}</span>
            ) : null}
            {!problem && part && (
              <b>
                {length != null
                  ? t("part.chosen", { t: fmtTime(length) })
                  : t("part.chosen_open", { t: fmtTime(part.start) })}
              </b>
            )}
          </div>
          {/* the message comes after the button: it can appear while the button is being pressed, and must not push it away */}
          {action}
          {show && (
            <p className="part-bad" id={`${id}-bad`} role="alert" data-testid="part-bad">
              <Icon name="alert" size={16} />
              <span>
                {show === "part_past_end" && p.full ? t("part.past_end", { t: fmtTime(p.full) }) : t(`errcode.${show}`)} {t(`errcode.${show}_hint`)}
              </span>
            </p>
          )}
        </div>
      )}
    </div>
  );
}

/** On a project's page: which part of the video this is. */
export function PartLine({ part, className = "" }: { part?: VideoPart | null; className?: string }) {
  const { t } = useI18n();
  if (!part) return null;
  const at = { from: fmtTime(part.start), to: fmtTime(part.end) };
  return (
    <p className={`part-line muted ${className}`} data-testid="part-line">
      <Icon name="scissors" size={14} />{" "}
      <span>
        {part.full ? t("part.this", { ...at, full: fmtTime(part.full) }) : t("part.this_short", at)}
        {part.whole && ` ${t("part.whole")}`}
      </span>
    </p>
  );
}
