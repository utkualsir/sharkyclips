// Checks that every locale has the same keys as en.ts and that the code only uses
// keys that exist.  Run: node scripts/check-i18n.mjs
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../src/", import.meta.url));
const PLURAL = /_(zero|one|two|few|many|other)$/;
const keysOf = (file) =>
  new Set([...readFileSync(join(root, "i18n/locales", file), "utf8").matchAll(/^\s*"([^"]+)":/gm)].map((m) =>
    m[1].replace(PLURAL, ""),
  ));

const en = keysOf("en.ts");
let bad = 0;

// 1.2.98: every UI language (i18n/index.tsx UI_LANGUAGES, 12 with Polish) has its file, and no file
// exists for a language the app doesn't offer.
const ui = [...readFileSync(join(root, "i18n/index.tsx"), "utf8")
  .split("export const UI_LANGUAGES")[1].split("];")[0].matchAll(/code:\s*"([a-z-]+)"/g)].map((m) => m[1]);
const files = readdirSync(join(root, "i18n/locales")).filter((f) => f.endsWith(".ts")).map((f) => f.slice(0, -3));
const noFile = ui.filter((c) => !files.includes(c));
const noLang = files.filter((c) => !ui.includes(c));
if (ui.length < 12 || noFile.length || noLang.length) {
  bad++;
  console.log(`languages: ${ui.length} in UI_LANGUAGES | without a file: ${noFile.join(", ") || "-"} | file without a language: ${noLang.join(", ") || "-"}`);
}

// Values: a sentence left in English, and {placeholders} the English text doesn't have (they would show raw).
const PLURAL_RE = /_(zero|one|two|few|many|other)$/;
const valuesOf = (file) => {
  const m = new Map();
  for (const x of readFileSync(join(root, "i18n/locales", file), "utf8").matchAll(/^\s*"([^"]+)":\s*("(?:[^"\\]|\\.)*")/gm)) {
    m.set(x[1], JSON.parse(x[2]));
  }
  return m;
};
// the same in English on purpose: game terms, file types, examples, official names
const SAME_OK = [/^reason\.lol_/, /^tl\.multi_/, /^new\.drop_types$/, /^easy\.link_placeholder$/,
  /^settings\.glossary_placeholder$/, /^pub\.verify\.oauth_body$/, /^pub\.cat\.1$/, /^share\.sum_day_(one|other)$/];
const enValues = valuesOf("en.ts");
const placeholders = (text) => new Set([...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]));
const enPh = new Map();
for (const [k, v] of enValues) {
  const base = k.replace(PLURAL_RE, "");
  enPh.set(base, new Set([...(enPh.get(base) || []), ...placeholders(v)]));
}
for (const f of files.filter((c) => c !== "en").map((c) => `${c}.ts`)) {
  const vals = valuesOf(f);
  const english = [];
  const unknown = [];
  for (const [k, v] of vals) {
    const e = enValues.get(k);
    if (e != null && v === e && /[a-z]{3,}.*\s+[a-z]{3,}/i.test(e) && !SAME_OK.some((r) => r.test(k))) english.push(k);
    const known = enPh.get(k.replace(PLURAL_RE, "")) || new Set();
    const extra = [...placeholders(v)].filter((p) => !known.has(p));
    if (extra.length) unknown.push(`${k} {${extra.join("}, {")}}`);
  }
  if (english.length || unknown.length) {
    bad++;
    if (english.length) console.log(`${f}: still in English: ${english.join(", ")}`);
    if (unknown.length) console.log(`${f}: placeholders English doesn't have: ${unknown.join("; ")}`);
  }
}

for (const f of readdirSync(join(root, "i18n/locales"))) {
  if (f === "en.ts") continue;
  const ks = keysOf(f);
  const missing = [...en].filter((k) => !ks.has(k));
  const extra = [...ks].filter((k) => !en.has(k));
  if (missing.length || extra.length) {
    bad++;
    console.log(`${f}: missing ${missing.join(", ") || "-"} | extra ${extra.join(", ") || "-"}`);
  }
}

const srcFiles = [];
const walk = (d) => {
  for (const n of readdirSync(d)) {
    const p = join(d, n);
    if (statSync(p).isDirectory()) walk(p);
    else if (/\.tsx?$/.test(n) && !p.includes("locales")) srcFiles.push(p);
  }
};
walk(root);
const used = new Set();
for (const f of srcFiles) for (const m of readFileSync(f, "utf8").matchAll(/\bt\("([a-z_]+\.[a-z_.]+)"/g)) used.add(m[1]);
const undef = [...used].filter((k) => !en.has(k));
if (undef.length) {
  bad++;
  console.log("used but not defined:", undef.join(", "));
}
console.log(bad ? "i18n check FAILED" : `i18n OK: ${ui.length} languages, ${en.size} keys, ${used.size} used literally`);
process.exit(bad ? 1 : 0);
