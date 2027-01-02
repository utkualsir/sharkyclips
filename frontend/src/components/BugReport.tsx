// "Report a bug" and "Suggest an idea": a ready e-mail to us. The dialog shows all of it (address, subject, text) before
// anything opens; the person's own mail program or Gmail opens with the same text, and only the person sends it. The
// details of a problem are masked on the server (feedback.bug_report: no tokens, e-mails, user names, folders, channel
// links). No mail program = Gmail or the two copy buttons, always in sight. GitHub is the second way (1.2.95's form).
import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import { copyText } from "../extras";
import { feedbackUrl, gmailUrl, mailtoUrl, setFeedbackHost, supportMail, type BugReport, type FeedbackKind } from "../feedback";
import { useI18n } from "../i18n";
import { Icon } from "./Icons";
import { Modal } from "./ui";

function Copy({ text, label, id }: { text: string; label: string; id: string }) {
  const { t } = useI18n();
  const [done, setDone] = useState<boolean | null>(null);
  return (
    <button
      type="button"
      className="btn btn-sm"
      data-testid={id}
      onClick={() => {
        copyText(text).then((ok) => {
          setDone(ok);
          window.setTimeout(() => setDone(null), 2500);
        });
      }}
    >
      <Icon name={done ? "check" : done === false ? "alert" : "copy"} size={14} />
      <span aria-live="polite">{done ? t("common.copied") : done === false ? t("bugrep.copy_failed") : label}</span>
    </button>
  );
}

export function BugReportHost() {
  const { t, lang } = useI18n();
  const [open, setOpen] = useState<{ kind: FeedbackKind; error: string | null } | null>(null);
  const [report, setReport] = useState<BugReport | null>(null);
  const [failed, setFailed] = useState(false);
  const [withLog, setWithLog] = useState(true);

  useEffect(() => {
    let turn = 0; // (an answer that comes after another dialog was opened is not this one's)
    setFeedbackHost((kind, error) => {
      const mine = ++turn;
      setOpen({ kind, error });
      setReport(null);
      setFailed(false);
      if (kind === "bug") {
        api.feedbackReport(error).then((r) => mine === turn && setReport(r)).catch(() => mine === turn && setFailed(true));
      }
    });
    return () => setFeedbackHost(null);
  }, []);

  const bug = open?.kind === "bug";
  const ready = !bug || !!report || failed;
  const mail = useMemo(
    () =>
      open && ready
        ? supportMail(
            open.kind,
            lang,
            { subject: t(bug ? "bugrep.subject_bug" : "bugrep.subject_idea"), ask: t(bug ? "bugrep.ask_bug" : "bugrep.ask_idea"), filled: t("bugrep.filled") },
            open.error,
            report,
            withLog,
          )
        : null,
    [open, ready, bug, lang, t, report, withLog],
  );
  if (!open) return null;
  const close = () => setOpen(null);
  const form = report ? { ...report, log: withLog ? report.log : "" } : null;
  return (
    <Modal
      title={t(bug ? "bugrep.title" : "fb.idea")}
      onClose={close}
      wide
      footer={
        mail && (
          <>
            <a className="btn" href={gmailUrl(mail)} target="_blank" rel="noopener noreferrer" data-testid="bugrep-gmail">
              <Icon name="link" size={14} />
              {t("bugrep.gmail")}
            </a>
            {/* a new tab: a browser whose mail "program" is a web page would else leave the app */}
            <a className="btn btn-primary" href={mailtoUrl(mail)} target="_blank" rel="noopener noreferrer" data-testid="bugrep-mail">
              <Icon name="message" size={14} />
              {t("bugrep.mail")}
            </a>
          </>
        )
      }
    >
      <p className="muted">{t("bugrep.intro")}</p>
      {!ready && <span className="spinner" role="status" aria-label={t("bugrep.loading")} />}
      {failed && <p className="muted small">{t("bugrep.failed")}</p>}
      {mail && (
        <div className="bugrep" data-testid="bugrep-preview">
          <div className="bugrep-line">
            <span className="muted">{t("bugrep.to")}</span>
            <b dir="ltr" data-testid="bugrep-to">{mail.to}</b>
            <Copy text={mail.to} label={t("bugrep.copy_address")} id="bugrep-copy-address" />
          </div>
          <div className="bugrep-line">
            <span className="muted">{t("bugrep.subject")}</span>
            <span dir="auto" data-testid="bugrep-subject">{mail.subject}</span>
          </div>
          <pre dir="auto" tabIndex={0} role="region" aria-label={t("bugrep.text")} className="bugrep-mail" data-testid="bugrep-body">{mail.body}</pre>
          <div className="bugrep-line">
            <Copy text={mail.body} label={t("bugrep.copy_text")} id="bugrep-copy-text" />
            {report && (
              <label className="toggle-line bugrep-log-toggle">
                <input type="checkbox" checked={withLog} onChange={(e) => setWithLog(e.target.checked)} />
                <span>{t("bugrep.with_log")}</span>
              </label>
            )}
          </div>
          <p className="muted small">{t("bugrep.no_mail")}</p>
          {bug && <p className="muted small">{t("bugrep.masked")}</p>}
          <section className="bugrep-github">
            <h3>{t("bugrep.or_github")}</h3>
            <p className="muted small">{t("bugrep.github_note")}</p>
            {form && (
              <details>
                <summary>{t("bugrep.github_gets")}</summary>
                {form.error && <pre dir="ltr" tabIndex={0}>{form.error}</pre>}
                <pre dir="ltr" tabIndex={0}>{form.details}</pre>
                <pre dir="ltr" tabIndex={0}>{form.hardware}</pre>
                {form.log && <pre dir="ltr" tabIndex={0} className="bugrep-log">{form.log}</pre>}
              </details>
            )}
            <a className="btn btn-sm" href={feedbackUrl(open.kind, open.error, form)} target="_blank" rel="noopener noreferrer" data-testid="bugrep-open">
              <Icon name="link" size={14} />
              {t("bugrep.open")}
            </a>
          </section>
        </div>
      )}
    </Modal>
  );
}
