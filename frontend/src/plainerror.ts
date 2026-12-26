/** 1.2.119 Plain error messages. The server's errors are written in English, some with technical words. Here each one
 * finds its situation ("plainerr.*", 12 languages): what happened, and what to do now. English keeps the server's own
 * sentence (it is more exact) unless it is technical. A sentence nobody knows gets a general answer; the
 * original goes only into the report ("Report" always sends it), never on the screen (1.2.125). */
import { langNow, tNow } from "./i18n";

const RULES: [RegExp, string][] = [
  [/speech model couldn't be downloaded/i, "model_net"], // 1.2.135 (#64): models.py's four answers
  [/free space on the drive for the speech model/i, "model_disk"],
  [/speech model can't be opened/i, "model_blocked"],
  [/speech model's file arrived damaged/i, "model_wrong"],
  [/this is the sample project/i, "sample"],
  [/drafts are already waiting in your tiktok/i, "tt_drafts"],
  [/only connected when sharkyclips may send drafts/i, "tt_allow"],
  [/was closed before this was shared/i, "cutoff"],
  [/look at your (\w+ )?account first|may already be there/i, "look"],
  [/closed several times while working on this video/i, "stopped"],
  [/failed to fetch|networkerror when|^load failed/i, "app"],
  [/rate limited|uploads are used up|that day is full|today is full|fit in today|20 channels at most/i, "limit"],
  [/only (the|this) computer|on the (computer|pc) (running )?sharkyclips|local file paths|at the pc sharkyclips/i, "host"],
  [/free (disk )?space|disk is almost full|no space left/i, "disk"],
  [/in use|being used by another/i, "busy_file"],
  [/no microphone|plays what the pc plays|recording is empty/i, "mic"],
  [/(photo|picture|image file|logo file).*(can't be|empty|too big|supported|can read|is missing|isn't installed)/i, "photo"],
  [/live right now/i, "live"],
  [/signed-in account|subscribers? only|subscriber-only|age-restricted|without an account|confirm you're not a bot|sign-in from/i, "private"],
  [/has no channel|didn't show that channel|channel not found|isn't a .*channel|channel link|channel name/i, "channel"],
  [/isn't connected|not connected|connect .*first|log in to tiktok|sign-?in (expired|isn't)|didn't send a (token|sign-in)/i, "connect"],
  [/already (on|out|shared|being uploaded|planned)/i, "already"],
  [/(source|original) video.*(missing|deleted)|has no audio\.wav|project has no video|video was deleted/i, "source"],
  [/\bllm\b|ollama|local ai|free ai|the ai (?!covers)|whisper|speech recognition|image tool/i, "ai"],
  [/update|installer|github|\bgit\b|release tag/i, "update"],
  [/can't be found|no (vod|video|clip) with that link|only http|links? with|points at this computer|playlist\/channel|not a video|vod link|paste a video|kick deleted|couldn't find .* on the internet/i, "link"],
  [/(download|model).*(fail|interrupt|incomplete|damaged|corrupt|cancel|isn't downloaded|missing|loaded)|(could not|couldn't) (download|read the model)|changed something/i, "download"],
  [/(?<!taking |took )too long|can be at most .* long|takes videos up to/i, "long"],
  [/too short|needs at least [\d.]+ seconds/i, "short"],
  [/(couldn't|could not|can't) (publish|process|plan)|refused the upload|stopped the upload|upload address|connection dropped|didn't answer, and/i, "upload"],
  [/isn't answering|doesn't answer|can't be reached|couldn't reach|taking too long|took too long|internet|http \d{3}|unexpected answer|network/i, "net"],
  [/unsupported file|file type|valid video|valid audio|can't be read|no audio track|no sound|file is empty|music file|no video (picture|file)/i, "file"],
  [/still (finding|being|running)|isn't (ready|here|rendered|finished) yet|is already being|not ready|wait until|no .* yet\b|being (prepared|made|moved)|not rendered/i, "wait"],
  [/any more|no such|unknown (trash|account|speaker|api)|doesn't exist|file not found|is gone|isn't (known|planned|scheduled|in this)|no clip|changed meanwhile|has moved/i, "gone"],
  [/release time|\bdate\b|minutes (of|from|ahead)|hour ahead|pick a (day|time)|planned time/i, "time"],
  [/(pick|choose|accept|tick|switch on|select|add) (at least|one|a |the|both|what)/i, "pick"],
  [/needs a (title|name)|^type |^write |^enter |^paste |must be|doesn't look (right|like)|invalid|send the|unknown/i, "input"],
  [/ffmpeg|ffprobe|render|encode|could(n't| not) (make|be made|save|put|add|read|extract|export)|came out wrong|h\.264/i, "make"],
];
/** technical words: these sentences are replaced in English too */
const TECH = /python cli|python -m|ffmpeg|ffprobe|http \d{3}|ollama|\bllm\b|checksum|hash mismatch|\bpip\b|\bgit\b|playwright|failed to fetch|api path|encoder|pypi|\.wav|whisper|no such|network error/i;
/** does it look like one of the server's English sentences? (texts the app already wrote in your language stay) */
const ENGLISH = /\b(the|this|that|isn't|aren't|can't|couldn't|could not|doesn't|didn't|hasn't|your|yet|pick|choose|unknown|failed|only|such|needs|first|again|download|there|nothing|must|too|and|with|is|today's|at most|at least|not found|was found|not a|said|found in|a number|another|use one|incomplete|^cancelled|can be|switch on|tick both|between|invalid|disconnect|(use|type|paste|add) a)\b/i;
/** names in quotes (a clip's title, a file) don't make a sentence English */
const bare = (s: string) => s.replace(/"[^"]*"|“[^”]*”|„[^“”]*[“”]|«[^»]*»|「[^」]*」/g, " ");

const raws = new Map<string, string>();
/** The server's own sentence behind a plain one (for "Report" and for matching). */
export const rawError = (text: string) => raws.get(text) ?? text;

export function plainError(message: string | null | undefined, hint?: string | null, code?: string | null): { message: string; hint: string | null } {
  const m = message ?? "";
  const all = `${m} ${hint ?? ""}`;
  const same = { message: m, hint: hint ?? null };
  if (!m || m === "aborted" || raws.has(m)) return same;
  const hungarian = langNow() === "hu" && /[áéíóöőúüű]/i.test(bare(all)); // "is" is a Hungarian word too
  if (!TECH.test(all) && (langNow() === "en" || hungarian || !ENGLISH.test(bare(all)))) return same;
  const kind = code === "sample" || code === "stopped" ? code : (RULES.find(([re]) => re.test(m)) ?? RULES.find(([re]) => re.test(all)))?.[1];
  const text = tNow(`plainerr.${kind ?? "other"}`);
  const todo = tNow(`plainerr.${kind ?? "other"}_do`);
  if (raws.size > 300) raws.delete(raws.keys().next().value as string);
  raws.set(text, hint ? `${m} - ${hint}` : m);
  return { message: text, hint: todo };
}
