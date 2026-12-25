/** 1.2.125: what a share really does, platform by platform, read from the server's plan. The confirm lines, the main
 * button, the undo note and the countdown all speak from here, so none of them promises an upload that isn't one:
 *   auto  goes up by itself (YouTube, a connected account, your own Zernio key)
 *   hand  SharkyClips prepares the video and the text, the last step is the user's
 *   draft 1.2.131: the video goes to the TikTok inbox, the user posts it there
 *   wait  YouTube is signed out: it goes up by itself once it is connected again
 * Types only are imported: test_share_truth.py runs this file in Node. */
import type { SharePlan, PlanPlatform } from "./share";
import type { Target } from "./multipost";

export type Way = "auto" | "hand" | "wait" | "draft";
export interface WayGroup {
  way: Way;
  /** clips */
  n: number;
  platforms: Target[];
}

const ORDER: Target[] = ["youtube", "tiktok", "reels", "facebook"];
const WAYS: Way[] = ["auto", "wait", "draft", "hand"];

export function wayOf(x: PlanPlatform, plats: SharePlan["platforms"]): Way {
  if (x.by_hand || x.manual || x.force_manual || x.over === "manual" || x.mode === "semi" || x.mode === "assist") return "hand";
  if (x.draft) return "draft";
  return plats[x.platform]?.waits_reconnect ? "wait" : "auto";
}

/** One group per way and number of clips (3 clips to YouTube, but only 2 of them to TikTok: two lines). */
export function shareGroups(plan: SharePlan | null): WayGroup[] {
  if (!plan) return [];
  const count = new Map<string, number>();
  for (const r of plan.rows) for (const x of r.platforms) count.set(`${wayOf(x, plan.platforms)}/${x.platform}`, (count.get(`${wayOf(x, plan.platforms)}/${x.platform}`) ?? 0) + 1);
  const out: WayGroup[] = [];
  for (const way of WAYS)
    for (const p of ORDER) {
      const n = count.get(`${way}/${p}`);
      if (!n) continue;
      const g = out.find((o) => o.way === way && o.n === n);
      if (g) g.platforms.push(p);
      else out.push({ way, n, platforms: [p] });
    }
  return out;
}

/** The platforms of a share by what happens there: `auto` goes by itself (now or after the reconnect), `draft` goes to the
 * TikTok inbox, `hand` is prepared. */
export function shareWays(plan: SharePlan | null): { auto: Target[]; hand: Target[]; draft: Target[] } {
  const gs = shareGroups(plan);
  const of = (...ways: Way[]) => ORDER.filter((p) => gs.some((g) => ways.includes(g.way) && g.platforms.includes(p)));
  const auto = of("auto", "wait");
  return { auto, hand: of("hand").filter((p) => !auto.includes(p)), draft: of("draft") };
}
