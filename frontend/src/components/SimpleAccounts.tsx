// 1.2.103 (phase 3) Settings > Accounts in the simple view: per platform only "Connected" /
// "Not connected" and one button. Connect once ("Connect" -> the platform's own page -> "Allow"),
// then Share posts everywhere by itself. No keys, no forms, no technical words; the full account
// tools stay in Settings > Advanced (the full-tools view).
import { useCallback, useEffect, useRef, useState } from "react";
import { api, type YoutubeStatus } from "../api";
import { useI18n } from "../i18n";
import { useMeta } from "../meta";
import { accountsApi, TARGET_NAME, type SimpleAccount, type SimpleAccounts as Simple, type Social, type Target } from "../multipost";
import { plainError } from "../plainerror";
import { useToast } from "../toast";
import { AccountPicture, accountsChanged } from "./Accounts";
import { OwnKeys } from "./OwnKeys";
import { PlatformIcon } from "./PlatformIcons";
import { ConnectYoutube, setTipSeen, useYoutubeConnect, WarningTip } from "./YoutubeConnect";

const noteText = (n: { message: string | null; hint: string | null }) => {
  const e = plainError(n.message, n.hint);
  return [e.message, e.hint].filter(Boolean).join(" ");
};

const ORDER: Target[] = ["youtube", "reels", "facebook", "tiktok"];

function Pill({ on }: { on: boolean }) {
  const { t } = useI18n();
  return (
    <span className={`acc-pill acc-pill-${on ? "ok" : "signed_out"}`}>
      <span className="acc-dot" aria-hidden="true" />
      {t(on ? "acc.pill_ok" : "acc.pill_not_connected")}
    </span>
  );
}

function YoutubeButton({ a, full, onFull, onDone }: { a: SimpleAccount; /** Google takes no new accounts (1.2.136) */ full: boolean; onFull: () => void; onDone: () => void }) {
  const { t } = useI18n();
  const meta = useMeta();
  const [yt, setYt] = useState<YoutubeStatus | null>(null);
  useEffect(() => {
    api.youtube().then(setYt).catch(() => {});
  }, [a.connected]);
  const c = useYoutubeConnect(yt, (s) => {
    setYt(s);
    accountsChanged();
    onDone();
  });
  useEffect(() => {
    if (c.phase === "full") onFull();
  }, [c.phase]); // eslint-disable-line react-hooks/exhaustive-deps
  if (a.connected || meta?.is_local === false) return null;
  // no Google sign-in in this build: the existing guided way in (rare; kept as it was)
  if (yt && !yt.ready) return <ConnectYoutube yt={yt} onStatus={(s) => (setYt(s), onDone())} />;
  return (
    <>
      {c.phase === "waiting" ? (
        <span className="sacc-wait" role="status">
          <span className="spinner" aria-hidden="true" /> {t("acc.simple_waiting")}
          <button type="button" className="link-btn" onClick={c.cancel}>
            {t("common.cancel")}
          </button>
        </span>
      ) : full || c.phase === "full" ? (
        <button type="button" className="btn btn-sm" disabled={!yt} onClick={c.startBefore} data-testid="yt-full-before">
          {t("ytc.full_before")}
        </button>
      ) : (
        <button type="button" className="btn btn-sm btn-primary" disabled={!yt || c.phase === "checking"} onClick={c.start}>
          {t(a.reconnect ? "acc.simple_reconnect" : "acc.simple_connect")}
        </button>
      )}
      {c.phase === "tip" && (
        <WarningTip
          onClose={c.closeTip}
          onGo={(remember) => {
            if (remember) setTipSeen();
            c.open();
          }}
        />
      )}
    </>
  );
}

function SocialButton({ a, onDone }: { a: SimpleAccount; onDone: () => void }) {
  const { t } = useI18n();
  const toast = useToast();
  const [waiting, setWaiting] = useState(false);
  const p = a.platform as Social;
  // Meta's own "you can't use this app" page never comes back here: Cancel (or 10 minutes) ends the wait
  const giveUp = () => {
    setWaiting(false);
    accountsApi.officialGiveUp(p).catch(() => {}).finally(onDone);
  };
  useEffect(() => {
    if (!waiting) return;
    const iv = window.setInterval(async () => {
      const x = await accountsApi.simple().catch(() => null);
      if (x?.[p].connected) {
        setWaiting(false);
        toast({ kind: "ok", text: t("acc.simple_connected", { name: TARGET_NAME[p] }) });
        accountsChanged();
        onDone();
      } else if (x?.[p].note) {
        setWaiting(false); // Meta said no: the row says what happens instead
        onDone();
      }
    }, 2000);
    const stop = window.setTimeout(giveUp, 10 * 60 * 1000);
    return () => {
      window.clearInterval(iv);
      window.clearTimeout(stop);
    };
  }, [waiting]); // eslint-disable-line react-hooks/exhaustive-deps
  if (a.connected || !a.can_connect) return null;
  if (waiting)
    return (
      <span className="sacc-wait" role="status">
        <span className="spinner" aria-hidden="true" /> {t("acc.simple_waiting")}
        <button type="button" className="link-btn" onClick={giveUp}>
          {t("common.cancel")}
        </button>
      </span>
    );
  return (
    <button
      type="button"
      className="btn btn-sm btn-primary"
      onClick={async () => {
        try {
          const r = await accountsApi.officialConnect(p);
          if (!r.opened) window.open(r.url, "_blank", "noopener");
          setWaiting(true);
        } catch (e: any) {
          toast({ kind: "err", text: e.message, hint: e.hint });
        }
      }}
    >
      {t(a.reconnect ? "acc.simple_reconnect" : "acc.simple_connect")}
    </button>
  );
}

/** 1.2.132: SharkyClips' own connection on the cards of the full Settings and the connect window; nothing when it can't be used. */
export function OfficialConnect({ p, onDone }: { p: Social; onDone: () => void }) {
  const { t } = useI18n();
  const [a, setA] = useState<SimpleAccount | null>(null);
  const load = useCallback(() => {
    accountsApi
      .simple()
      .then((x) => setA(x[p]))
      .catch(() => {});
  }, [p]);
  useEffect(() => {
    load();
    window.addEventListener("sc-accounts", load);
    return () => window.removeEventListener("sc-accounts", load);
  }, [load]);
  if (!a || a.connected || !a.can_connect) return null;
  return (
    <div className="acc-official" data-testid={`acc-official-${p}`}>
      {(a.note?.message || a.drafts_only) && <p className="acc-note">{a.note?.message ? noteText(a.note) : t("mp.tt_draft_only")}</p>}
      <div className="acc-actions">
        <SocialButton a={a} onDone={() => (load(), onDone())} />
      </div>
      <p className="acc-note">{t("acc.relay_note")}</p>
    </div>
  );
}

function Disconnect({ p, onDone }: { p: Target; onDone: () => void }) {
  const { t } = useI18n();
  const toast = useToast();
  return (
    <button
      type="button"
      className="btn btn-sm btn-ghost"
      onClick={async () => {
        if (!window.confirm(p === "youtube" ? t("acc.disconnect_yt_q") : t("acc.simple_disconnect_q", { name: TARGET_NAME[p] }))) return;
        try {
          if (p === "youtube") await api.youtubeDisconnect();
          else await accountsApi.disconnect(p);
          accountsChanged();
          onDone();
        } catch (e: any) {
          toast({ kind: "err", text: e.message, hint: e.hint });
        }
      }}
    >
      {t("acc.disconnect")}
    </button>
  );
}

export function SimpleAccounts() {
  const { t } = useI18n();
  const [a, setA] = useState<Simple | null>(null);
  const [full, setFull] = useState(false);
  const alive = useRef(true);
  const load = useCallback(() => {
    accountsApi
      .simple()
      .then((x) => alive.current && setA(x))
      .catch(() => {});
  }, []);
  useEffect(() => {
    alive.current = true;
    load();
    window.addEventListener("sc-accounts", load);
    return () => {
      alive.current = false;
      window.removeEventListener("sc-accounts", load);
    };
  }, [load]);
  const newHere = !!a && !a.youtube.connected && !a.youtube.reconnect;
  useEffect(() => {
    setFull(false);
    if (newHere)
      api
        .youtubeDoor()
        .then((d) => alive.current && setFull(d.state === "full"))
        .catch(() => {});
  }, [newHere]);
  return (
    <div className="sacc">
      <p className="muted sacc-lede">{t("acc.simple_lede")}</p>
      <ul className="sacc-list">
        {ORDER.map((p) => {
          const x = a?.[p];
          return (
            <li key={p} className="sacc-row">
              <PlatformIcon p={p} size={22} />
              <div className="sacc-text">
                <span className="sacc-name">{TARGET_NAME[p]}</span>
                {x?.connected && x.account && (
                  <span className="sacc-who" data-testid={`sacc-who-${p}`}>
                    <AccountPicture platform={p} name={x.account} has={x.avatar} stamp={x.connected_at} small />
                    <bdi>{x.account}</bdi>
                  </span>
                )}
                {x?.service && (
                  <span className="sacc-note" data-testid={`sacc-service-${p}`}>
                    <bdi>{x.service_account}</bdi> · {t("svc.via", { service: x.service })}
                  </span>
                )}
                {/* 1.2.136: without a connection YouTube goes the ready-made way too */}
                {x && p === "youtube" && newHere && (
                  <span className="muted sacc-note" data-testid="sacc-note-youtube">
                    {t(full ? "ytc.full" : "acc.simple_helped")}
                  </span>
                )}
                {/* 1.2.132: what a connected TikTok does (drafts, until TikTok's audit), before and after Connect */}
                {x?.drafts_only && !x.note?.message && (
                  <span className="muted sacc-note" data-testid="sacc-draft-note">
                    {t("mp.tt_draft_only")}
                  </span>
                )}
                {x && !x.connected && !x.service && p !== "youtube" && (!x.drafts_only || x.note?.message) && (
                  <span className="muted sacc-note" data-testid={`sacc-note-${p}`}>
                    {x.note?.message ? noteText(x.note) : t(x.filled_page ? "acc.simple_filled" : "acc.simple_helped")}
                  </span>
                )}
              </div>
              {x ? <Pill on={x.connected || !!x.service} /> : <span className="sacc-pill-ph" aria-hidden="true" />}
              {x && (p === "youtube" ? <YoutubeButton a={x} full={full} onFull={() => setFull(true)} onDone={load} /> : <SocialButton a={x} onDone={load} />)}
              {x?.connected && <Disconnect p={p} onDone={load} />}
            </li>
          );
        })}
      </ul>
      {/* 1.2.132: said where you press Connect, not only in the privacy policy */}
      <p className="muted sacc-relay" data-testid="sacc-relay">
        {t("acc.relay_note")}
      </p>
      <OwnKeys />
    </div>
  );
}
