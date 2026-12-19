// Step 3 of the photo slideshow (1.2.117): the title, the music, and one button that shares the video everywhere.
import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, type Job } from "../api";
import { useI18n } from "../i18n";
import { useMeta } from "../meta";
import { TARGET_NAME, type Target } from "../multipost";
import { shareApi, type SharePlan } from "../share";
import { slideshowApi, slideUrls, SONG_ACCEPT, uploadSong, type SlideChange, type SlideMusic, type SlideshowView } from "../slideshow";
import { useToast } from "../toast";
import { ConnectDialog } from "./Accounts";
import { Icon } from "./Icons";
import { ShareSheet, whereText } from "./ShareSheet";
import { SaveText, type Note } from "./SlideParts";
import { SlidePlayer } from "./SlidePlayer";
import { Modal, ProgressBar } from "./ui";

const CID = "c01"; // the slideshow's one video
const CONNECT: Target[] = ["youtube", "reels", "tiktok"];
const live = (j?: { status: string } | null) => j?.status === "queued" || j?.status === "running";

export function SlideShare({
  v,
  show,
  change,
  note,
  oops,
  words,
  video,
}: {
  v: SlideshowView;
  show: (ask: () => Promise<SlideshowView>) => Promise<SlideshowView>;
  change: (b: SlideChange) => Promise<unknown>;
  note: (n: Note) => void;
  oops: (again?: () => void) => void;
  words?: Job;
  video?: Job;
}) {
  const { t, num, lang } = useI18n();
  const toast = useToast();
  const meta = useMeta();
  const [stopped, setStopped] = useState(false);
  const [asked, setAsked] = useState<number | null>(null); // the export this page started (until the job list knows it)
  const [plan, setPlan] = useState<SharePlan | null>(null);
  const [sharing, setSharing] = useState(false);
  const [connect, setConnect] = useState<Target | null>(null);
  const [songBusy, setSongBusy] = useState(false);
  const song = useRef<HTMLInputElement>(null);
  const music = v.settings.music;
  const hands: Target[] = music === "self" ? ["reels", "tiktok"] : [];

  const fresh = !!v.export?.fresh;
  const making = live(video) || (asked != null && !fresh && (video?.created ?? 0) < asked && !stopped);
  const looking = live(words);
  const failed = !fresh && !making && video?.status === "error";

  // the texts for these photos, and the video itself, start without being asked
  const wanted = v.words.fresh;
  useEffect(() => {
    if (!wanted) slideshowApi.words(v.id).catch(() => {});
  }, [v.id, wanted]);
  const make = useCallback(() => {
    setStopped(false);
    slideshowApi
      .export(v.id)
      .then((j) => setAsked(j.created))
      .catch(() => oops(make));
  }, [v.id, oops]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (fresh || making || stopped || failed || songBusy) return;
    const tm = window.setTimeout(make, 500);
    return () => window.clearTimeout(tm);
  }, [fresh, making, stopped, failed, songBusy, make]);

  const pct = video?.status === "running" && video.stage === "slideshow_rendering" && video.progress != null ? Math.round(video.progress * 100) : null;

  const pickSong = async (f?: File) => {
    if (!f) return;
    setSongBusy(true);
    try {
      await show(() => uploadSong(v.id, f));
    } catch (e) {
      note({ id: "song", kind: "warn", text: (e as ApiError).code === "song_bad" ? t("slideshow.song_bad", { name: f.name }) : t("slideshow.try_again_text") });
    } finally {
      setSongBusy(false);
    }
  };
  const pickMusic = (m: SlideMusic) => {
    if (m === "song" && !v.song) song.current?.click();
    else void change({ music: m });
  };

  const ask = () =>
    shareApi
      .plan(v.id, { clips: [CID], platforms: [], everywhere: true, overflow: "tomorrow", by_hand: hands })
      .then(setPlan)
      .catch(() => oops(ask));
  const row = plan?.rows[0];
  const auto = (row?.platforms ?? []).filter((p) => !p.by_hand).map((p) => TARGET_NAME[p.platform]);
  const mine = (row?.platforms ?? []).filter((p) => p.by_hand).map((p) => TARGET_NAME[p.platform]);
  const out = row?.already ?? [];
  const going = auto.length + mine.length > 0;
  const titles = v.words.titles.includes(v.words.title) ? v.words.titles : [v.words.title, ...v.words.titles];

  const save = (open: boolean) =>
    (open ? slideshowApi.openFolder(v.id) : slideshowApi.save(v.id))
      .then((r) => toast({ kind: "ok", text: t("slideshow.saved"), hint: r.folder }))
      .catch(() => oops());
  const own = (body: SlideChange["own"]) => change({ own: body });

  return (
    <>
      <div className="sl-cols">
        <div className="sl-left">
          <SlidePlayer v={v} length={v.length.total} song={music === "song" && !!v.song} />
        </div>
        <div className="sl-right">
          <section aria-labelledby="sl-titles-h">
            <h2 id="sl-titles-h">{t("slideshow.titles")}</h2>
            {looking && (
              <p className="sl-wait" role="status" data-testid="sl-looking">
                <span className="spinner" />{" "}
                {words?.stage === "slideshow_model"
                  ? t("slideshow.looking_model", { p: num(Math.round((words.progress ?? 0) * 100)) })
                  : t("slideshow.looking")}
              </p>
            )}
            <div className="sl-cards" role="radiogroup" aria-labelledby="sl-titles-h">
              {titles.map((x) => (
                <button key={x} type="button" role="radio" aria-checked={x === v.words.title} className="sl-card" dir="auto" data-testid="sl-title" onClick={() => change({ pick: x })}>
                  <span className="sl-dot" aria-hidden="true" /> <span>{x}</span>
                </button>
              ))}
            </div>
            <button
              type="button"
              className="btn sl-btn"
              disabled={looking}
              data-testid="sl-other"
              onClick={() => show(() => slideshowApi.words(v.id, true).then((r) => r.view)).catch(() => oops())}
            >
              <Icon name="refresh" size={20} /> {t("slideshow.other_titles")}
            </button>
          </section>

          <section aria-labelledby="sl-music-h">
            <h2 id="sl-music-h">{t("slideshow.music")}</h2>
            <p>{t("slideshow.music_why")}</p>
            <div className="sl-cards" role="radiogroup" aria-labelledby="sl-music-h">
              {(["none", "self", "song"] as const).map((m) => (
                <button key={m} type="button" role="radio" aria-checked={music === m} className="sl-card" disabled={songBusy} data-testid={`sl-music-${m}`} onClick={() => pickMusic(m)}>
                  <span className="sl-dot" aria-hidden="true" />
                  <span>
                    <b>{t(`slideshow.music_${m}`)}</b>
                    <span>{t(`slideshow.music_${m}_hint`)}</span>
                  </span>
                </button>
              ))}
            </div>
            <input
              ref={song}
              type="file"
              accept={SONG_ACCEPT}
              hidden
              data-testid="sl-song-file"
              onChange={(e) => {
                void pickSong(e.target.files?.[0]);
                e.target.value = "";
              }}
            />
            {songBusy && (
              <p className="sl-wait" role="status">
                <span className="spinner" /> {t("slideshow.song_busy")}
              </p>
            )}
            {music === "song" && v.song && !songBusy && (
              <div className="sl-song" data-testid="sl-song">
                <p>
                  <Icon name="music" size={22} /> <b dir="auto">{v.song.name}</b>
                </p>
                <p>{t("slideshow.song_listen")}</p>
                <p>{t("slideshow.song_rights")}</p>
                <button type="button" className="btn sl-btn" onClick={() => song.current?.click()}>
                  {t("slideshow.song_change")}
                </button>
              </div>
            )}
          </section>

          <details className="sl-more" data-testid="sl-share-more">
            <summary>{t("slideshow.more")}</summary>
            <SaveText label={t("slideshow.subject")} value={v.settings.subject} max={60} onSave={(x) => change({ subject: x }).then(() => slideshowApi.words(v.id)).catch(() => {})} />
            <SaveText label={t("slideshow.own_title")} value={v.words.title} max={100} onSave={(x) => own({ title: x })} />
            <SaveText label={t("slideshow.description")} value={v.words.description} max={2000} rows={3} onSave={(x) => own({ description: x })} />
            <SaveText label={t("slideshow.hashtags")} value={v.words.hashtags.join(" ")} max={300} onSave={(x) => own({ hashtags: x.split(/[\s,]+/).filter(Boolean) })} />
            <SaveText label={t("slideshow.tags")} value={v.words.tags.join(", ")} max={480} onSave={(x) => own({ tags: x.split(",").map((y) => y.trim()).filter(Boolean) })} />
            <fieldset className="sl-field">
              <legend>{t("slideshow.cover")}</legend>
              <div className="sl-covers">
                {v.photos.map((p, i) => (
                  <button key={p.id} type="button" aria-pressed={i === v.words.cover} aria-label={t("slideshow.photo_n", { i: i + 1 })} onClick={() => change({ cover: p.id })}>
                    <img src={slideUrls.view(v.id, p.id)} alt="" loading="lazy" />
                  </button>
                ))}
              </div>
            </fieldset>
            <div className="sl-two">
              <button type="button" className="btn sl-btn" disabled={!fresh} onClick={() => save(false)}>
                <Icon name="download" size={20} /> {t("slideshow.save")}
              </button>
              {meta?.is_local !== false && (
                <button type="button" className="btn sl-btn" disabled={!fresh} onClick={() => save(true)}>
                  <Icon name="file" size={20} /> {t("slideshow.open_folder")}
                </button>
              )}
            </div>
          </details>
        </div>
      </div>

      <div className="sl-foot">
        {making ? (
          <div className="sl-making" role="status">
            <p data-testid="sl-making">
              {video?.stage === "slideshow_looking" ? t("slideshow.looking") : pct != null ? t("slideshow.making_pct", { p: num(pct) }) : t("slideshow.making")}
            </p>
            <ProgressBar value={pct != null ? pct / 100 : null} label={t("slideshow.making")} />
            <button
              type="button"
              className="btn sl-btn"
              data-testid="sl-cancel"
              onClick={() => {
                setStopped(true);
                if (video && live(video)) api.cancelJob(video.id).catch(() => {});
              }}
            >
              {t("slideshow.cancel")}
            </button>
          </div>
        ) : !fresh && (stopped || failed) ? (
          <>
            {failed && <p className="sl-limit" role="status">{t("slideshow.make_failed")}</p>}
            <button type="button" className="btn btn-primary sl-btn sl-main-btn" onClick={make} data-testid="sl-make">
              <Icon name="film" size={26} /> {t("slideshow.make")}
            </button>
          </>
        ) : (
          <button type="button" className="btn btn-primary sl-btn sl-main-btn" disabled={!fresh} onClick={ask} data-testid="sl-share">
            <Icon name="upload" size={28} /> {t("slideshow.share")}
          </button>
        )}
      </div>

      {plan && (
        <Modal title={t(going ? "slideshow.ask_title" : out.length ? "slideshow.already_title" : "slideshow.nowhere_title")} onClose={() => setPlan(null)}>
          <div className="sl-ask" data-testid="sl-ask">
            {auto.length > 0 && <p>{t("slideshow.ask", { where: whereText(auto, lang) })}</p>}
            {mine.length > 0 && <p>{t(auto.length ? "slideshow.ask_hand" : "slideshow.ask_hand_only", { where: whereText(mine, lang) })}</p>}
            {!going && <p>{t(out.length ? "slideshow.already" : "slideshow.nowhere")}</p>}
            {!going &&
              out
                .filter((x) => x.url)
                .map((x) => (
                  <a key={x.platform} className="btn sl-btn" href={x.url!} target="_blank" rel="noreferrer">
                    {TARGET_NAME[x.platform]}: {t("slideshow.see")}
                  </a>
                ))}
            {!going &&
              !out.length &&
              CONNECT.map((p) => (
                <button
                  key={p}
                  type="button"
                  className="btn sl-btn"
                  onClick={() => {
                    setPlan(null);
                    setConnect(p);
                  }}
                >
                  {t("slideshow.connect", { name: TARGET_NAME[p] })}
                </button>
              ))}
            {going && (
              <div className="sl-ask-btns">
                <button type="button" className="btn sl-btn" onClick={() => setPlan(null)} data-testid="sl-no">
                  {t("slideshow.ask_no")}
                </button>
                <button
                  type="button"
                  className="btn btn-primary sl-btn sl-main-btn"
                  data-testid="sl-yes"
                  onClick={() => {
                    setPlan(null);
                    setSharing(true);
                  }}
                >
                  {t("slideshow.ask_yes")}
                </button>
              </div>
            )}
          </div>
        </Modal>
      )}
      {connect && <ConnectDialog p={connect} onClose={() => setConnect(null)} />}
      {sharing && (
        <ShareSheet
          pid={v.id}
          clipIds={[CID]}
          everywhere
          calm
          byHand={hands}
          onClose={() => {
            setSharing(false);
            show(() => slideshowApi.get(v.id)).catch(() => {});
          }}
        />
      )}
    </>
  );
}
