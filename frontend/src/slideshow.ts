// Photo slideshow (1.2.72, rebuilt in 1.2.117): photos -> one 9:16 video (backend/sharkyclips/slideshow.py).
import { ApiError, req, type Job } from "./api";
import type { SlideOverlay, SlideTimeline, SlideTransition, SlideZoom } from "./slideplay";

export interface SlidePhoto {
  id: string;
  name: string | null;
  width: number | null;
  height: number | null;
  taken_at: string | null;
  /** the user's own text ("" = none) */
  text: string;
  /** the Before / Progress / Result word for this place */
  label: string;
  /** small photo: may look soft */
  low: boolean;
  zoom: SlideZoom;
}

export type SlideMusic = "none" | "self" | "song";

export interface SlideSettings {
  transition: SlideTransition;
  labels: boolean;
  outro: boolean;
  hook: boolean;
  order_mode: "date" | "manual";
  subject: string;
  music: SlideMusic;
  step: "edit" | "share";
}

export interface SlideWords {
  titles: string[];
  title: string;
  description: string;
  hashtags: string[];
  tags: string[];
  /** place of the cover photo */
  cover: number;
  /** written from the photos by the local AI (not the plain ones) */
  ai: boolean;
  fresh: boolean;
}

export interface SlideshowView {
  id: string;
  title: string;
  created_at: string | null;
  language: string;
  settings: SlideSettings;
  hook_text: string;
  photos: SlidePhoto[];
  timeline: SlideTimeline;
  overlays: SlideOverlay[];
  length: { total: number; auto: number; own: boolean; min: number; max: number; per_photo: number };
  limits: { min_photos: number; max_photos: number; text_max: number; hook_max: number; max_bytes: number };
  transitions: SlideTransition[];
  labels_words: [string, string, string];
  undo: number;
  redo: number;
  sprite: { w: number; h: number; cols: number };
  words: SlideWords;
  song: { name: string; seconds: number; digest: string } | null;
  export: { stamp: number | null; size_bytes: number; duration: number; fresh: boolean; folder: string | null } | null;
  share: { kind: string; shared: { platform: string; url: string | null }[] } | null;
  jobs: Partial<Record<"slideshow_texts" | "slideshow_export", Job>>;
}

export interface SlideshowRow {
  id: string;
  title: string;
  created_at: string | null;
  photos: number;
  first: string | null;
  duration: number;
  exported: boolean;
  share: { kind: string } | null;
}

export type SlideChange = Partial<SlideSettings> & {
  order?: string[];
  sort?: "date";
  length?: number | null;
  per_photo?: number;
  hook_text?: string | null;
  title?: string;
  texts?: Record<string, string>;
  cover?: string;
  pick?: string;
  own?: { title?: string | null; description?: string | null; hashtags?: string[] | null; tags?: string[] | null };
};

const base = (id: string) => `/api/slideshow/${encodeURIComponent(id)}`;

export const slideshowApi = {
  list: () => req<{ rows: SlideshowRow[]; guide: boolean }>("GET", "/api/slideshow"),
  guide: (hidden: boolean) => req<{ guide: boolean }>("POST", "/api/slideshow/guide", { hidden }),
  create: () => req<SlideshowView>("POST", "/api/slideshow", {}),
  get: (id: string) => req<SlideshowView>("GET", base(id)),
  update: (id: string, body: SlideChange) => req<SlideshowView>("PUT", base(id), body),
  remove: (id: string, photo: string) => req<SlideshowView>("POST", `${base(id)}/photos/${photo}/remove`),
  undo: (id: string) => req<SlideshowView>("POST", `${base(id)}/undo`),
  redo: (id: string) => req<SlideshowView>("POST", `${base(id)}/redo`),
  words: (id: string, again = false) => req<{ job: Job | null; view: SlideshowView }>("POST", `${base(id)}/words`, { again }),
  export: (id: string) => req<Job>("POST", `${base(id)}/export`),
  save: (id: string) => req<{ folder: string; files: string[] }>("POST", `${base(id)}/save`),
  openFolder: (id: string) => req<{ folder: string; opened: boolean }>("POST", `${base(id)}/open-folder`),
};

export const slideUrls = {
  thumb: (id: string, photo: string) => `${base(id)}/photos/${photo}/thumb`,
  view: (id: string, photo: string) => `${base(id)}/photos/${photo}/view`,
  text: (id: string, key: string) => `${base(id)}/text/${key}.png`,
  outro: (id: string) => `${base(id)}/outro.jpg`,
  song: (id: string, digest: string, total: number) => `${base(id)}/song.m4a?v=${digest}-${total}`,
};

function put<R>(url: string, file: File): Promise<R> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("PUT", url);
    xhr.setRequestHeader("Content-Type", "application/octet-stream");
    xhr.onload = () => {
      let data: any = null;
      try {
        data = JSON.parse(xhr.responseText);
      } catch {
        /* not JSON */
      }
      if (xhr.status >= 200 && xhr.status < 300) resolve(data as R);
      else reject(new ApiError(data?.error || xhr.statusText, data?.hint || null, xhr.status, data?.code ?? null));
    };
    xhr.onerror = () => reject(new ApiError("Network error", null, 0, "offline"));
    xhr.send(file);
  });
}

/** One photo, raw body (the file's own date travels along: used when the photo has none). */
export const uploadPhoto = (id: string, file: File, batch: string, twice = false) =>
  put<{ photo: string }>(
    `${base(id)}/photos?${new URLSearchParams({ filename: file.name, modified: String(file.lastModified || 0), batch, ...(twice ? { twice: "true" } : {}) })}`,
    file,
  );

export const uploadSong = (id: string, file: File) => put<SlideshowView>(`${base(id)}/song?${new URLSearchParams({ filename: file.name })}`, file);

// ------------------------------------------------------------------ choosing files

const PHOTO_EXT = [".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp", ".avif"];
export const PHOTO_ACCEPT = ["image/*", ...PHOTO_EXT].join(",");
export const SONG_ACCEPT = ".mp3,.wav,.m4a,audio/mpeg,audio/wav,audio/mp4";
const VIDEO_EXT = /\.(mp4|mov|mkv|avi|webm|flv|ts|m4v|wmv|mpe?g)$/i;

export const isPhoto = (f: File) => /\.(jpe?g|png|webp|hei[cf]|avif)$/i.test(f.name) || /^image\/(jpeg|png|webp|hei[cf]|avif)$/.test(f.type);
export const isVideo = (f: File) => VIDEO_EXT.test(f.name) || f.type.startsWith("video/");

/** The file window of the computer, opened in the Pictures folder. null = this browser has no such window (use the <input>). */
export async function openPhotos(): Promise<File[] | null> {
  const open = (window as any).showOpenFilePicker as ((o: unknown) => Promise<{ getFile(): Promise<File> }[]>) | undefined;
  if (!open) return null;
  try {
    const picked = await open({ id: "sharkyclips-photos", startIn: "pictures", multiple: true, types: [{ accept: { "image/*": PHOTO_EXT } }] });
    return await Promise.all(picked.map((h) => h.getFile()));
  } catch (e) {
    return (e as Error)?.name === "AbortError" ? [] : null;
  }
}

async function walk(entry: any, out: File[]): Promise<void> {
  if (!entry || out.length > 500) return;
  if (entry.isFile) {
    const f = await new Promise<File | null>((ok) => entry.file(ok, () => ok(null)));
    if (f) out.push(f);
  } else if (entry.isDirectory) {
    const reader = entry.createReader();
    for (;;) {
      const some = await new Promise<any[]>((ok) => reader.readEntries(ok, () => ok([])));
      if (!some.length) break;
      for (const e of some) await walk(e, out);
    }
  }
}

export interface Dropped {
  photos: File[];
  videos: File[];
  other: File[];
}

/** What was dropped, folders opened. Call it inside the drop event (the list is gone afterwards). */
export function sortDrop(dt: DataTransfer): Promise<Dropped> {
  const entries = Array.from(dt.items || []).map((i) => (i.kind === "file" ? (i as any).webkitGetAsEntry?.() : null));
  const plain = Array.from(dt.files || []);
  const split = (files: File[]): Dropped => ({
    photos: files.filter(isPhoto),
    videos: files.filter((f) => !isPhoto(f) && isVideo(f)),
    other: files.filter((f) => !isPhoto(f) && !isVideo(f) && !/^(\.|desktop\.ini$|thumbs\.db$)/i.test(f.name)),
  });
  if (!entries.some((e) => e?.isDirectory)) return Promise.resolve(split(plain));
  return (async () => {
    const out: File[] = [];
    for (const e of entries) await walk(e, out);
    return split(out);
  })();
}

/** Is there anything for a slideshow in this drop (a photo or a folder)? Cheap and at once. */
export function mayBePhotos(dt: DataTransfer): boolean {
  return (
    Array.from(dt.files || []).some(isPhoto) ||
    Array.from(dt.items || []).some((i) => i.kind === "file" && (i as any).webkitGetAsEntry?.()?.isDirectory)
  );
}

/** Files chosen on another screen: the new slideshow's page picks them up and adds them. */
let handoff: { id: string; files: File[] } | null = null;
export async function startSlideshow(files: File[]): Promise<string> {
  const v = await slideshowApi.create();
  handoff = { id: v.id, files };
  return v.id;
}
export function takeFiles(id: string): File[] {
  if (!handoff || handoff.id !== id) return [];
  const f = handoff.files;
  handoff = null;
  return f;
}

/** Photos and a video in one drop: CoreFlowGuard asks one question. */
export const MIXED = "sc-mixed-drop";
export const askMixed = (d: Dropped) => window.dispatchEvent(new CustomEvent<Dropped>(MIXED, { detail: d }));
