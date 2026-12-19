// Step 2 of the photo slideshow (1.2.117): watch the video, put the photos in order, make it shorter or longer.
import { useEffect, useState, useRef } from "react";
import { useI18n } from "../i18n";
import type { SlideTransition } from "../slideplay";
import { slideUrls, type SlideChange, type SlideshowView } from "../slideshow";
import { Icon } from "./Icons";
import { ChoosePhotos, SaveText, Switch, type Note } from "./SlideParts";
import { SlidePlayer } from "./SlidePlayer";

type Change = (b: SlideChange) => Promise<unknown>;

export function SlideEdit({
  v,
  setV,
  drag,
  busy,
  add,
  change,
  remove,
  note,
  undo,
  onNext,
}: {
  v: SlideshowView;
  setV: (v: SlideshowView) => void;
  drag: boolean;
  busy: boolean;
  add: (f: File[]) => void;
  change: Change;
  remove: (photo: string) => Promise<unknown>;
  note: (n: Note) => void;
  undo: () => void;
  onNext: () => void;
}) {
  const { t, num } = useI18n();
  const [length, setLength] = useState<number | null>(null);
  const [held, setHeld] = useState<string | null>(null);
  const total = length ?? v.length.total;
  const n = v.photos.length;
  const sent = useRef(v.length.total); // what the server was told last: two quick clicks count twice
  useEffect(() => {
    sent.current = v.length.total;
    setLength(null);
  }, [v]);

  const move = (pid: string, to: number) => {
    const ids = v.photos.map((p) => p.id).filter((x) => x !== pid);
    ids.splice(Math.max(0, Math.min(ids.length, to)), 0, pid);
    setV({ ...v, photos: ids.map((x) => v.photos.find((p) => p.id === x)!) }); // at once; the server follows
    void change({ order: ids });
  };
  const setTo = (s: number) => {
    const x = Math.max(v.length.min, Math.min(v.length.max, Math.round(s * 2) / 2));
    setLength(x);
    if (x === sent.current) return;
    sent.current = x;
    void change({ length: x });
  };
  const limit = total >= v.length.max ? "slideshow.limit_max" : total <= v.length.min ? "slideshow.limit_min" : null;
  const sec = (x: number) => num(x, Number.isInteger(x) ? 0 : 1);

  if (!n)
    return (
      <section className={`sl-choose${drag ? " drag" : ""}`}>
        {!busy && <ChoosePhotos onFiles={add} label={t("slideshow.choose")} primary />}
        <p>{busy ? t("slideshow.soon") : t("slideshow.choose_hint")}</p>
      </section>
    );
  return (
    <>
      <div className="sl-cols">
        <div className="sl-left">
          <SlidePlayer v={v} length={total} song={false} auto />
          <section className="sl-length" aria-labelledby="sl-length-h">
            <h2 id="sl-length-h">{t("slideshow.length")}</h2>
            <p className="sl-seconds" data-testid="sl-length">{t("slideshow.seconds", { s: sec(total) })}</p>
            <input
              type="range"
              className="sl-range"
              min={v.length.min}
              max={v.length.max}
              step={0.5}
              value={total}
              aria-labelledby="sl-length-h"
              aria-valuetext={t("slideshow.seconds", { s: sec(total) })}
              data-testid="sl-length-range"
              onChange={(e) => setLength(Number(e.target.value))}
              onPointerUp={(e) => setTo(Number((e.target as HTMLInputElement).value))}
              onKeyUp={(e) => setTo(Number((e.target as HTMLInputElement).value))}
              onBlur={(e) => length != null && setTo(Number(e.target.value))}
            />
            <div className="sl-two">
              <button type="button" className="btn sl-btn" onClick={() => setTo(total - 2)} data-testid="sl-shorter">
                <Icon name="minus" size={22} /> {t("slideshow.shorter")}
              </button>
              <button type="button" className="btn sl-btn" onClick={() => setTo(total + 2)} data-testid="sl-longer">
                <Icon name="plus" size={22} /> {t("slideshow.longer")}
              </button>
            </div>
            {limit && <p className="sl-limit" role="status" data-testid="sl-limit">{t(limit)}</p>}
          </section>
        </div>

        <section className={`sl-photos${drag ? " drag" : ""}`} aria-labelledby="sl-photos-h">
          <div className="sl-photos-head">
            <h2 id="sl-photos-h">{t("slideshow.photos", { n })}</h2>
            {n < v.limits.max_photos && <ChoosePhotos onFiles={add} label={t("slideshow.add_more")} busy={busy} />}
          </div>
          <p>{t("slideshow.order_hint")}</p>
          <ol className="ss-grid sl-grid">
            {v.photos.map((p, i) => (
              <li
                key={p.id}
                className={held === p.id ? "is-held" : ""}
                draggable
                data-photo={p.id}
                onDragStart={(e) => {
                  setHeld(p.id);
                  e.dataTransfer.effectAllowed = "move";
                  e.dataTransfer.setData("text/plain", p.id);
                }}
                onDragEnd={() => setHeld(null)}
                onDragOver={(e) => held && e.preventDefault()}
                onDrop={(e) => {
                  if (!held) return;
                  e.preventDefault();
                  e.stopPropagation();
                  move(held, i);
                  setHeld(null);
                }}
              >
                <div className="sl-thumb">
                  <img src={slideUrls.thumb(v.id, p.id)} alt={t("slideshow.photo_n", { i: i + 1 })} draggable={false} />
                  <span aria-hidden="true">{num(i + 1)}</span>
                </div>
                {p.low && <p className="sl-low">{t("slideshow.low")}</p>}
                <div className="sl-card-btns">
                  <button type="button" className="btn sl-btn" disabled={i === 0} data-testid="sl-earlier" onClick={() => move(p.id, i - 1)}
                    aria-label={t("slideshow.earlier", { i: i + 1 })} title={t("slideshow.earlier", { i: i + 1 })}>
                    <Icon name="chevron-left" size={26} className="flip-rtl" />
                  </button>
                  <button type="button" className="btn sl-btn" disabled={i === n - 1} data-testid="sl-later" onClick={() => move(p.id, i + 1)}
                    aria-label={t("slideshow.later", { i: i + 1 })} title={t("slideshow.later", { i: i + 1 })}>
                    <Icon name="chevron-right" size={26} className="flip-rtl" />
                  </button>
                  <button
                    type="button"
                    className="btn sl-btn sl-del"
                    data-testid="sl-delete"
                    onClick={() =>
                      remove(p.id).then(
                        () => note({ id: "removed", kind: "info", text: t("slideshow.removed"), action: { label: t("slideshow.bring_back"), run: undo } }),
                        () => {},
                      )
                    }
                  >
                    {t("slideshow.delete")} <span className="sr-only">{t("slideshow.photo_n", { i: i + 1 })}</span>
                  </button>
                </div>
              </li>
            ))}
          </ol>
          <More v={v} change={change} />
        </section>
      </div>
      <div className="sl-foot">
        <button type="button" className="btn btn-primary sl-btn sl-main-btn" disabled={busy} onClick={onNext} data-testid="sl-next">
          {t("slideshow.next")} <Icon name="chevron-right" size={28} className="flip-rtl" />
        </button>
      </div>
    </>
  );
}

/** "Other settings": nobody needs them, so they are folded away. */
function More({ v, change }: { v: SlideshowView; change: Change }) {
  const { t, num } = useI18n();
  const [per, setPer] = useState<number | null>(null);
  const now = per ?? Math.round(v.length.per_photo * 2) / 2;
  useEffect(() => setPer(null), [v.length.per_photo]);
  const savePer = (e: { target: EventTarget }) => change({ per_photo: Number((e.target as HTMLInputElement).value) });
  return (
    <details className="sl-more" data-testid="sl-more">
      <summary>{t("slideshow.more")}</summary>
      <div className="sl-field">
        <label htmlFor="sl-per">{t("slideshow.per_photo", { s: num(now, Number.isInteger(now) ? 0 : 1) })}</label>
        <input id="sl-per" type="range" className="sl-range" min={1} max={10} step={0.5} value={Math.min(10, now)}
          onChange={(e) => setPer(Number(e.target.value))} onPointerUp={savePer} onKeyUp={savePer} />
        {v.length.own && (
          <button type="button" className="btn sl-btn" onClick={() => change({ length: null })}>
            {t("slideshow.length_auto", { s: num(v.length.auto) })}
          </button>
        )}
      </div>
      <fieldset className="sl-field">
        <legend>{t("slideshow.transition")}</legend>
        <div className="sl-looks">
          {v.transitions.map((x) => (
            <button key={x} type="button" className="sl-look" aria-pressed={v.settings.transition === x} onClick={() => change({ transition: x })} data-testid={`sl-look-${x}`}>
              <LookDemo kind={x} v={v} />
              <b>{t(`slideshow.tr_${x}`)}</b>
            </button>
          ))}
        </div>
      </fieldset>
      <Switch on={v.settings.hook} set={(x) => change({ hook: x })} name={t("slideshow.hook")} hint={t("slideshow.hook_hint")}>
        {v.settings.hook && <SaveText value={v.hook_text} max={v.limits.hook_max} label={t("slideshow.hook_label")} onSave={(x) => change({ hook_text: x })} />}
      </Switch>
      <Switch on={v.settings.outro} set={(x) => change({ outro: x })} name={t("slideshow.outro")} hint={t("slideshow.outro_hint")} />
      <Switch on={v.settings.labels} set={(x) => change({ labels: x })} name={t("slideshow.labels")} hint={v.labels_words.join(" → ")} />
      <details className="sl-inner">
        <summary>{t("slideshow.texts")}</summary>
        <ul className="sl-texts">
          {v.photos.map((p, i) => (
            <li key={p.id}>
              <img src={slideUrls.thumb(v.id, p.id)} alt="" loading="lazy" />
              <SaveText value={p.text} max={v.limits.text_max} label={t("slideshow.text_label", { i: i + 1 })} onSave={(x) => change({ texts: { [p.id]: x } })} />
            </li>
          ))}
        </ul>
      </details>
      {v.settings.order_mode !== "date" && (
        <button type="button" className="btn sl-btn" onClick={() => change({ sort: "date" })}>
          <Icon name="calendar" size={20} /> {t("slideshow.sort_date")}
        </button>
      )}
    </details>
  );
}

/** How a change between two photos looks: two of the user's own photos, again and again. */
function LookDemo({ kind, v }: { kind: SlideTransition; v: SlideshowView }) {
  const a = v.photos[0];
  const b = v.photos[1] ?? a;
  return (
    <span className={`sl-demo sl-demo-${kind}`} aria-hidden="true">
      <img src={slideUrls.view(v.id, b.id)} alt="" className="sl-demo-b" />
      <img src={slideUrls.view(v.id, a.id)} alt="" className="sl-demo-a" />
    </span>
  );
}
