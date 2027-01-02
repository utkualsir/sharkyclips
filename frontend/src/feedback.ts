// 1.2.74: "Send feedback / Report a bug". After 1.2.138 the first way is an e-mail to us, written for the person and opened
// in their own mail program (or Gmail); a pre-filled GitHub issue form is the second way.
// Filled in: the app version and a short system label from the server (/api/meta "system"), and for a problem the
// message the person saw and what happened last, masked (backend/sharkyclips/feedback.py, scrub() below).
// The dialog (components/BugReport.tsx) shows exactly that text first, and the app itself never sends anything.
// .github/ISSUE_TEMPLATE/*.yml (field ids). No imports: test_feedback.py runs this file directly in Node.

export const REPO_URL = "https://github.com/utkualsir/sharkyclips";

let info: { version: string; system: string } = { version: "", system: "" };

/** MetaProvider calls this once /api/meta is loaded (the server's version + system label). */
export function setFeedbackInfo(meta: { version?: string; system?: string } | null): void {
  if (!meta) return;
  info = { version: meta.version || "", system: meta.system || "" };
}

function browserSystem(): string {
  const ua = typeof navigator !== "undefined" ? navigator.userAgent : "";
  if (/Windows NT 10/.test(ua)) return "Windows 10 or 11";
  if (/Windows/.test(ua)) return "Windows";
  if (/Mac OS X/.test(ua)) return "macOS";
  if (/Linux/.test(ua)) return "Linux";
  return "";
}

/** Removes what could identify a person from an error text (it stays editable on GitHub anyway). */
export function scrub(text: string): string {
  return String(text || "")
    .replace(/https?:\/\/[^\s"'<>)]+/gi, (u) => {
      try {
        const x = new URL(u);
        return x.hostname === "127.0.0.1" || x.hostname === "localhost" ? "<local address>" : `${x.origin}/…`;
      } catch {
        return "<link>";
      }
    })
    // a whole path, folders and file names with spaces too (the same rule as feedback._PATH on the server)
    .replace(
      /(?:\b[A-Za-z]:|\\\\[^\s\\/:*?"<>|]+|(?<![\w~])~|(?<![\w~/])(?=\/(?:Users|home|mnt|media|private|var|tmp|Volumes)\/))[\\/](?:[^\\/:*?"<>|\r\n]{1,120}[\\/])*(?:[^\\/:*?"'<>|\r\n]{1,120}?\.[A-Za-z0-9]{2,5}\b|[^\s"'<>|):]*)/g,
      "<path>",
    )
    .replace(/[\w.+-]+@[\w-]+(?:\.[\w-]+)+/g, "<email>")
    .replace(/\b[A-Za-z0-9_\-]{28,}\b/g, "<id>")
    .replace(/\s+/g, " ")
    .trim()
    .slice(0, 600);
}

export type FeedbackKind = "bug" | "idea";

/** 1.2.95: what the server fills in by itself (GET /api/feedback/report, masked there), shown first. */
export interface BugReport {
  details: string;
  log: string;
  hardware: string;
  /** the message the person saw, masked on the server (which also knows the user name) */
  error?: string;
}

// ---------------------------------------------------------------- the e-mail

/** Where the e-mail goes: the same mailbox, the Turkish address for Turkish. */
export function supportAddress(lang: string): string {
  return /^tr\b/i.test(lang) ? "destek@sharkyclips.com" : "support@sharkyclips.com";
}

/** The few words of the e-mail in the person's language (the facts under them are for us, in English). */
export interface MailWords {
  subject: string;
  ask: string;
  filled: string;
}

export interface Mail {
  to: string;
  subject: string;
  body: string;
}

/** Windows opens no longer address than about 2,000 characters in a mail program. */
export const MAIL_URL_MAX = 1900;

/** Without half characters (encodeURIComponent throws on them), ends of line as one kind. */
const clean = (s: string) => String(s || "").replace(/\r\n?/g, "\n").replace(/\p{Surrogate}/gu, "");
const encode = (s: string) => encodeURIComponent(s.replace(/\n/g, "\r\n"));

/** As much of a text as fits into `room` characters of an address, with "…" where it was cut. */
function fit(text: string, room: number): string {
  if (encode(text).length <= room) return text;
  let out = "";
  let left = room - 9; // "…"
  for (const c of text) {
    left -= encode(c).length;
    if (left < 0) break;
    out += c;
  }
  return out.trim() ? `${out.trimEnd()}…` : "";
}

export function mailtoUrl(m: Mail): string {
  return `mailto:${m.to}?subject=${encode(m.subject)}&body=${encode(m.body)}`;
}

export function gmailUrl(m: Mail): string {
  return `https://mail.google.com/mail/?view=cm&fs=1&to=${encodeURIComponent(m.to)}&su=${encode(m.subject)}&body=${encode(m.body)}`;
}

/** The whole e-mail, short enough to open: the person's own part first, then the version, the system and (for a problem)
 * the masked error and what happened last; the newest lines of the log fill what room is left. */
export function supportMail(kind: FeedbackKind, lang: string, words: MailWords, error?: string | null, report?: BugReport | null, withLog = true): Mail {
  const msg = clean(kind === "bug" ? report?.error || (error ? scrub(error) : "") : "").replace(/\s+/g, " ").trim();
  const app = `SharkyClips${info.version ? ` ${info.version}` : ""}`;
  const m: Mail = { to: supportAddress(lang), subject: fit(clean(`${app}: ${words.subject}${msg ? `: ${msg.slice(0, 60)}` : ""}`), 320), body: "" };
  const room = () => MAIL_URL_MAX - mailtoUrl(m).length - 9;
  const add = (line: string, most = Infinity) => {
    const t = fit(clean(line), Math.min(most, room()));
    if (t) m.body += `\n${t}`;
    return t === clean(line);
  };
  m.body = `${clean(words.ask)}\n\n\n\n---\n${clean(words.filled)}`;
  add(app);
  add(`System: ${info.system || browserSystem() || "?"}`);
  if (kind === "idea") return m;
  if (msg) add(`Error: ${msg}`, 600);
  if (!report) return m;
  if (report.hardware) add(report.hardware, 260);
  for (const line of clean(report.details).split("\n")) {
    if (line.trim() && !(msg && line.startsWith("Error: ")) && !add(line)) break;
  }
  if (withLog && report.log) {
    const rows: string[] = [];
    let left = room() - encode("\nLog:").length;
    for (const line of clean(report.log).split("\n").reverse()) {
      const row = fit(line.trim(), 240);
      if (!row) continue;
      left -= encode(`\n${row}`).length;
      if (left < 0) break;
      rows.unshift(row);
    }
    if (rows.length) m.body += `\nLog:\n${rows.join("\n")}`;
  }
  return m;
}

// ---------------------------------------------------------------- the GitHub form

export function feedbackUrl(kind: FeedbackKind, error?: string | null, report?: BugReport | null): string {
  const p = new URLSearchParams();
  if (kind === "idea") {
    p.set("template", "feature_request.yml");
    p.set("labels", "enhancement");
    p.set("source", "app");
    return `${REPO_URL}/issues/new?${p.toString()}`;
  }
  p.set("template", "bug_report.yml");
  p.set("labels", "bug");
  if (info.version) p.set("version", info.version);
  p.set("os", info.system || browserSystem());
  p.set("source", "app");
  const msg = report?.error || (error ? scrub(error) : "");
  if (msg) p.set("title", `Error: ${msg.slice(0, 80)}`);
  // 1.2.95: "What I was doing" used to stay empty; the last step is filled in now (it stays editable)
  const doing = report?.details ? `What I was doing when it happened (filled in by SharkyClips):\n\n${report.details}\n\n` : "";
  if (msg) p.set("what", `The app showed this error:\n\n> ${msg}\n\n${doing || "What I was doing when it happened:\n\n"}`);
  else if (doing) p.set("what", doing);
  if (report?.hardware) p.set("hardware", report.hardware.slice(0, 200));
  if (report?.log) p.set("logs", report.log.slice(-2500));
  return `${REPO_URL}/issues/new?${p.toString()}`;
}

type FeedbackHost = (kind: FeedbackKind, error: string | null) => void;
let host: FeedbackHost | null = null;

/** 1.2.95: the dialog (components/BugReport.tsx) registers itself here: it shows the whole text before anything opens. */
export function setFeedbackHost(h: FeedbackHost | null): void {
  host = h;
}

export function openFeedback(kind: FeedbackKind, error?: string | null): void {
  host?.(kind, error ?? null);
}
