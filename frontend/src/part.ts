// 1.2.134 (#22): only a part of a video. The same rules as backend/sharkyclips/part.py (parse_time, check): change both together.
import { fmtTime } from "./format";

/** Where a project's own 0:00 is in the original video (null = a project of a whole video). */
export interface VideoPart {
  start: number;
  end: number;
  asked?: [number, number | null];
  full: number | null;
  /** the site gave the whole video only: it was downloaded first */
  whole?: boolean;
}
export interface PartAsk {
  start: number;
  end: number | null;
}
export type PartProblem = "part_format" | "part_order" | "part_past_end" | "part_short";

const MIN_S = 60;

/** Arabic keyboards type their own digits */
const latin = (s: string) => s.replace(/[\u0660-\u0669]/g, (d) => String(d.charCodeAt(0) - 0x660)).replace(/[\u06f0-\u06f9]/g, (d) => String(d.charCodeAt(0) - 0x6f0)).replace(/\uff1a/g, ":");

/** "1:30:00", "90:00" or "5400" in seconds; empty = null; undefined = can't be read */
export function parseTime(text: string): number | null | undefined {
  const s = latin(text).trim();
  if (!s) return null;
  const m = /^(?:(?:(\d{1,3}):([0-5]?\d)|(\d{1,4})):([0-5]?\d)|(\d{1,6}))$/.exec(s);
  if (!m) return undefined;
  return m[5] ? Number(m[5]) : Number(m[1] ?? 0) * 3600 + Number(m[2] ?? m[3] ?? 0) * 60 + Number(m[4]);
}

export interface PartCheck {
  /** null = the whole video */
  part: PartAsk | null;
  problem: PartProblem | null;
  /** which field has to change */
  field: "start" | "end" | null;
  /** seconds, when it can be known */
  length: number | null;
}

/** What was typed, inside a video of `full` seconds (null: not known yet; the import checks it again). */
export function checkPart(startText: string, endText: string, full: number | null): PartCheck {
  const bad = (problem: PartProblem, field: "start" | "end"): PartCheck => ({ part: null, problem, field, length: null });
  const a = parseTime(startText);
  const b = parseTime(endText);
  if (a === undefined) return bad("part_format", "start");
  if (b === undefined) return bad("part_format", "end");
  const start = a ?? 0;
  let end = b;
  if (end != null && end <= start) return bad("part_order", "end");
  if (full) {
    if (start >= full) return bad("part_past_end", "start");
    if (end != null && end > full + 1) return bad("part_past_end", "end");
    if (end != null && end >= full - 0.5) end = null;
  }
  const last = end ?? full;
  if (last != null && last - start < MIN_S - 0.5) return bad("part_short", end != null ? "end" : "start");
  return { part: start === 0 && end == null ? null : { start, end }, problem: null, field: null, length: last == null ? null : last - start };
}

/** "1:30:00 – 2:00:00": a time of this project in the original video */
export function inFull(p: VideoPart, a: number, b: number): { from: string; to: string } {
  return { from: fmtTime(p.start + a), to: fmtTime(p.start + b) };
}
