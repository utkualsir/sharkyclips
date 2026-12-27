import { useEffect, useId, useRef, useState } from "react";
import { api, pickedStory, setPickedStory, type StoryView } from "../api";
import { useI18n } from "../i18n";
import { useToast } from "../toast";

const MAX = 200;

/** 1.2.125: the box moves from the add-video screen to the video's page by itself: whoever is typing goes on typing. */
let typedAt = 0;
function useStayInside(on = true) {
  const ref = useRef<HTMLInputElement>(null);
  const once = useRef(false);
  return (el: HTMLInputElement | null) => {
    ref.current = el;
    if (!on || !el || once.current) return;
    once.current = true;
    if (Date.now() - typedAt < 4000) {
      el.focus({ preventScroll: true });
      el.setSelectionRange(el.value.length, el.value.length);
    }
  };
}

/** 1.2.123 "What happened in this match?" for a project (clip / long-video texts): optional, one line.
 *  Saved on Enter / leaving the field; the texts use it the next time they are written. Where it disagrees with
 *  the match data, one short line asks instead of guessing.
 *  early (1.2.125): the video is still being read. Saved while typing, so the clips found next already use it. */
export function StoryBox({ pid, early = false }: { pid: string; early?: boolean }) {
  const { t } = useI18n();
  const toast = useToast();
  const id = useId();
  const [v, setV] = useState<StoryView | null>(null);
  const [text, setText] = useState("");
  const saved = useRef<string | null>(null); // what the server has: Enter then blur saves once
  const now = useRef("");
  now.current = text;
  const input = useStayInside(early);
  useEffect(() => {
    let live = true;
    setV(null); // another project: nothing of the old one is shown or saved
    setText("");
    saved.current = null;
    api
      .story(pid)
      .then((x) => {
        if (!live) return;
        setV(x);
        setText(x.text);
        saved.current = x.text;
      })
      .catch(() => {});
    return () => {
      live = false;
      // the box goes away with something typed in it (the video is ready, the window closes): kept
      const last = clean(now.current);
      if (saved.current !== null && last !== saved.current) api.saveStory(pid, last).catch(() => {});
    };
  }, [pid]);
  const saveRef = useRef<(quiet: boolean) => void>(() => {});
  useEffect(() => {
    if (!early || saved.current === null) return;
    const id = window.setTimeout(() => saveRef.current(true), 1200);
    return () => window.clearTimeout(id);
  }, [early, text]);
  const save = async (quiet = false) => {
    const next = clean(text);
    if (saved.current === null || next === saved.current) return;
    const before = saved.current;
    saved.current = next;
    try {
      const x = await api.saveStory(pid, next);
      saved.current = x.text;
      setV(x);
      if (quiet) return; // still typing: the field stays as it is
      setText(x.text);
      toast({ kind: "ok", text: t(x.written ? "story.saved" : "story.used") });
    } catch (e: any) {
      saved.current = before;
      if (quiet) return; // tried again on Enter / leaving the field
      toast({ kind: "err", text: e?.message ?? String(e), hint: e?.hint });
    }
  };
  saveRef.current = (quiet) => void save(quiet);
  if (!v || v.sample) return null;
  return (
    <div className="story-box" data-testid="story-box">
      <label className="field-label" htmlFor={`${id}-in`}>
        {t("story.label")} <span className="muted">{t("story.optional")}</span>
      </label>
      <input
        ref={input}
        id={`${id}-in`}
        className="input"
        dir="auto"
        maxLength={MAX}
        value={text}
        placeholder={t("story.placeholder")}
        aria-describedby={`${id}-hint`}
        data-testid="story-input"
        onChange={(e) => {
          typedAt = Date.now();
          setText(e.target.value);
        }}
        onBlur={() => void save()}
        onKeyDown={(e) => {
          if (e.key === "Enter") {
            e.preventDefault();
            void save();
          }
        }}
      />
      <span className="field-hint" id={`${id}-hint`}>
        {t(v.written ? "story.hint" : "story.used")}
      </span>
      <div aria-live="polite">
        {v.conflicts.map((c) => (
          <p key={c.kind} className="story-ask" role="note" data-testid="story-ask">
            {t(`story.ask_${c.kind}`, { story: t(`story.w_${c.story}`), data: t(`story.w_${c.data}`) })}
          </p>
        ))}
      </div>
    </div>
  );
}

const clean = (s: string) => s.replace(/\s+/g, " ").trim().slice(0, MAX);

/** The same question on the add-video screen (no project yet: sent with the import; 1.2.125: what is typed after the
 *  video was dropped is saved when its project opens, see lateStory; the screen itself empties it when you leave). */
export function StoryPick({ onText }: { onText?: (v: string) => void }) {
  const { t } = useI18n();
  const id = useId();
  const [text, setText] = useState(pickedStory);
  const input = useStayInside();
  return (
    <div className="story-box story-pick" data-testid="import-story">
      <label className="field-label" htmlFor={`${id}-in`}>
        {t("story.label")} <span className="muted">{t("story.optional")}</span>
      </label>
      <input
        id={`${id}-in`}
        className="input"
        dir="auto"
        maxLength={MAX}
        value={text}
        ref={input}
        data-testid="import-story-input"
        placeholder={t("story.placeholder")}
        onChange={(e) => {
          typedAt = Date.now();
          setText(e.target.value);
          setPickedStory(e.target.value);
          onText?.(e.target.value);
        }}
      />
    </div>
  );
}
