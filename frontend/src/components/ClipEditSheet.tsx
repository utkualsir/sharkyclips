// 1.2.102 "Edit" on a clip card: everything about ONE clip in one calm sheet, so the card itself stays
// simple (preview, score, title, tick box, Edit). Inside: the live preview (what will be shared, drawn
// from the video, no render), the 3 title options, the slow-motion replay switch (this clip only, big
// moments only), "Why this score?", and the tools that were on the card or in its "..." menu: lengthen /
// shorten on the timeline, share only this clip, upload by hand.
// 1.2.125: the title is typed right here (it wins everywhere: the cover, every platform's text), a wrong caption
// word is corrected here too (the same CaptionFixer as in the share window), and Back closes this window first.
import { useEffect, useRef, useState } from "react";
import { easyApi } from "../api";
import { useBackCloses } from "../backclose";
import { fmtTime } from "../format";
import { useI18n } from "../i18n";
import { publishApi } from "../multipost";
import { shareChanged, type ShareCard } from "../share";
import { useToast } from "../toast";
import { CaptionFixer } from "./EasyCut";
import { Icon } from "./Icons";
import LiveClip, { useLiveView } from "./LiveClip";
import { ScoreBadge } from "./ScoreWhy";
import { QuestionEdit } from "./QuestionEdit";
import { BleepSwitch } from "./BleepSwitch";
import { StoryBox } from "./StoryBox";
import { TitleOptions } from "./TitleOptions";
import { Modal, Toggle } from "./ui";
import "../clipedit.css";

export function ClipEditSheet({
  pid,
  card,
  onClose,
  onTrim,
  onShare,
  onManual,
  onChanged,
  sample = false,
}: {
  pid: string;
  card: ShareCard;
  onClose: () => void;
  /** lengthen / shorten on the timeline (null: no full video to cut from) */
  onTrim: (() => void) | null;
  onShare: (() => void) | null;
  onManual: (() => void) | null;
  onChanged: () => void;
  /** 1.2.125: the sample project writes no texts, so "What happened in this match?" would promise nothing true */
  sample?: boolean;
}) {
  const { t } = useI18n();
  const toast = useToast();
  const [rev, setRev] = useState(0);
  const [playing, setPlaying] = useState(true);
  const [sound, setSound] = useState(false);
  const [busy, setBusy] = useState(false);
  const [seek, setSeek] = useState<{ t: number; n: number } | null>(null);
  const [fixing, setFixing] = useState(false);
  useBackCloses(onClose);
  const { view } = useLiveView(pid, card.id, true, rev);
  const rp = view?.live.replay;
  const [wantSeek, setWantSeek] = useState<"replay" | "question" | null>(null);

  // switched on: jump to just before the replay / the question, so it shows at once
  useEffect(() => {
    const q = view?.live.question;
    const at = wantSeek === "replay" ? view?.replays?.[0]?.at : wantSeek === "question" && q?.text ? q.from : null;
    if (!view || at == null) return;
    setWantSeek(null);
    setSeek((s) => ({ t: Math.max(view.start, at - 1.5), n: (s?.n ?? 0) + 1 }));
    setPlaying(true);
  }, [wantSeek, view]);

  const setReplay = async (on: boolean) => {
    setBusy(true);
    try {
      await easyApi.edit(pid, card.id, { replay: on });
      setRev((r) => r + 1);
      if (on) setWantSeek("replay");
      shareChanged();
      onChanged();
    } catch (e) {
      const err = e as { message?: string; hint?: string };
      toast({ kind: "err", text: err.message ?? String(e), hint: err.hint });
    } finally {
      setBusy(false);
    }
  };

  const canEdit = card.status.kind === "not_shared" || card.status.kind === "failed";
  return (
    <Modal title={t("ces.title")} onClose={onClose} wide>
      <div className="ces" data-testid="clip-edit" data-clip={card.id}>
        <div className="ces-media">
          {card.video.kind === "none" ? (
            <div className="ces-nofile">
              <Icon name="film" size={26} />
              <span>{t("space.files_freed")}</span>
            </div>
          ) : (
            <LiveClip
              pid={pid}
              cid={card.id}
              start={card.start}
              end={card.end}
              playing={playing}
              muted={!sound}
              title={card.title}
              rev={rev}
              seek={seek}
              testid="ces-live"
            />
          )}
          {card.video.kind !== "none" && (
            <div className="ces-play">
              <button
                type="button"
                className="btn btn-sm"
                data-autofocus
                onClick={() => setPlaying((p) => !p)}
                aria-label={playing ? t("share.pause") : t("share.play", { title: card.title })}
              >
                <Icon name={playing ? "pause" : "play"} size={14} />
              </button>
              <button type="button" className="btn btn-sm" aria-pressed={sound} onClick={() => setSound((s) => !s)}>
                <Icon name={sound ? "volume" : "volume-x"} size={14} /> {sound ? t("ces.sound_on") : t("ces.sound_off")}
              </button>
              <span className="muted mono ces-dur">{fmtTime(card.duration)}</span>
            </div>
          )}
        </div>

        <div className="ces-side">
          <section className="ces-sec">
            {canEdit ? (
              <TitleEdit pid={pid} card={card} onChanged={onChanged} />
            ) : (
              <>
                <h3 className="ces-h">{t("ces.title_h")}</h3>
                <p className="ces-name" dir="auto">
                  {card.title || t("mc.untitled", { from: fmtTime(card.start), to: fmtTime(card.end) })}
                </p>
              </>
            )}
            {canEdit && <TitleOptions pid={pid} cid={card.id} choice={card.title_choice} onChanged={onChanged} />}
            {canEdit && !sample && <StoryBox pid={pid} />}
          </section>

          {canEdit && card.video.kind !== "none" && (
            <details className="ces-sec ces-fix" data-testid="ces-captions" onToggle={(e) => e.currentTarget.open && setFixing(true)}>
              <summary>{t("easy2.cap_title")}</summary>
              {fixing && (
                <>
                  <p className="field-hint">{t("easy2.cap_hint")}</p>
                  <CaptionFixer
                    pid={pid}
                    cid={card.id}
                    onChanged={() => {
                      setRev((r) => r + 1);
                      shareChanged();
                      onChanged();
                    }}
                  />
                </>
              )}
            </details>
          )}

          <section className="ces-sec">
            <div className="toggle-line">
              <span>
                <b>{t("ces.replay")}</b>
                <span className="muted ez-hint" data-testid="ces-replay-hint">
                  {!rp
                    ? t("ces.replay_hint")
                    : !rp.possible
                      ? t("ces.replay_none")
                      : rp.no_room
                        ? t("ces.replay_no_room")
                        : t("ces.replay_hint")}
                </span>
              </span>
              <span data-testid="ces-replay">
                <Toggle
                  checked={!!rp?.on}
                  onChange={setReplay}
                  label={t("ces.replay")}
                  disabled={busy || !rp || (!rp.possible && !rp.on) || !canEdit}
                />
              </span>
            </div>
          </section>

          {card.video.kind !== "none" && (
            <section className="ces-sec">
              <BleepSwitch
                pid={pid}
                cid={card.id}
                on={card.bleep !== false}
                shared={card.status.shared.length > 0}
                disabled={card.status.kind === "working"}
                onChanged={() => {
                  setRev((r) => r + 1);
                  onChanged();
                }}
              />
            </section>
          )}

          <QuestionEdit
            pid={pid}
            cid={card.id}
            info={view?.live.question}
            disabled={!canEdit}
            onChanged={(show) => {
              setRev((r) => r + 1);
              if (show) setWantSeek("question");
              shareChanged();
              onChanged();
            }}
          />

          {(card.viral_score != null || (card.manual && !card.scored)) && (
          <section className="ces-sec ces-score-line">
            <ScoreBadge
              pid={pid}
              cid={card.id}
              score={card.viral_score}
              manual={card.manual}
              scored={card.scored}
              className="ces-score mono"
              testid="ces-score"
              onChanged={onChanged}
            />
            <span className="muted">{t("ces.score_hint")}</span>
          </section>
          )}

          <section className="ces-sec ces-tools" aria-label={t("ces.tools")}>
            {onTrim && (
              <button type="button" className="btn" data-testid="sh-edit" onClick={onTrim}>
                <Icon name="scissors" /> {t("ce.edit_btn")}
              </button>
            )}
            {onShare && (
              <button type="button" className="btn" data-testid="ces-share" onClick={onShare}>
                <Icon name="upload" /> {t("ces.share_this")}
              </button>
            )}
            {onManual && (
              <button type="button" className="btn btn-ghost" data-testid="sh-manual" onClick={onManual}>
                <Icon name="download" /> {t("share.manual")}
              </button>
            )}
          </section>
        </div>
      </div>
    </Modal>
  );
}

/** The clip's title, typed right here: Enter or a click anywhere else keeps it (also when that click closes the window),
 * Escape puts it back, and the message has an Undo. It is the title of the card, the cover and every platform's text. */
function TitleEdit({ pid, card, onChanged }: { pid: string; card: ShareCard; onChanged: () => void }) {
  const { t } = useI18n();
  const toast = useToast();
  const [v, setV] = useState(card.title);
  const kept = useRef(card.title); // what the server has (Enter, then the blur: saved once)
  const now = useRef(v);
  now.current = v;
  useEffect(() => {
    if (now.current.trim() === kept.current) setV(card.title); // a tapped option, a new title: shown, unless you are typing
    kept.current = card.title;
  }, [card.title]);

  const put = async (title: string | null) => {
    await publishApi.save(pid, card.id, { drafts: { youtube: { title } } });
    shareChanged();
    onChanged();
  };
  const save = async () => {
    const title = now.current.replace(/\s+/g, " ").trim();
    const before = kept.current;
    if (!title || title === before) return setV(before);
    kept.current = title;
    setV(title);
    const err = (e: { message?: string; hint?: string }) => toast({ kind: "err", text: e.message ?? String(e), hint: e.hint });
    try {
      await put(title);
      toast({
        kind: "ok",
        text: t("ces.title_saved"),
        ms: 10000,
        // back to exactly what was there: your last typed title, or the written one
        action: { label: t("share.undo"), run: () => void put(card.title_typed ? before : null).catch(err) },
      });
    } catch (e) {
      kept.current = before;
      err(e as { message?: string; hint?: string });
    }
  };
  const last = useRef(save);
  last.current = save;
  useEffect(() => () => void last.current(), []); // the window closed while the field was still open

  return (
    <label className="field">
      <span className="ces-h">{t("ces.title_h")}</span>
      <input
        className="input ces-title"
        dir="auto"
        value={v}
        maxLength={100}
        placeholder={t("mc.untitled", { from: fmtTime(card.start), to: fmtTime(card.end) })}
        data-testid="ces-title"
        onChange={(e) => setV(e.target.value)}
        onBlur={() => void save()}
        onKeyDown={(e) => {
          if (e.key === "Enter") {
            e.preventDefault();
            e.currentTarget.blur();
          } else if (e.key === "Escape" && v !== kept.current) {
            e.preventDefault(); // (the first Escape is for the text, the next one closes the window)
            now.current = kept.current;
            setV(kept.current);
          }
        }}
      />
      <span className="field-hint">{t("ces.title_edit")}</span>
    </label>
  );
}
