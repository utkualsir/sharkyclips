// SharkyClips relay: the one sign-in step that needs an app secret, and nothing else.
//
// TikTok and Meta only hand out or renew a sign-in when the request carries the app's secret, and a secret inside a
// desktop app is no secret. So the app sends that one request here, this Worker adds the secret and passes the answer
// back. It keeps nothing (no database, no cache, no log line) and it is no general proxy: five fixed actions, fixed
// addresses, only SharkyClips' own apps. Videos, texts and posts never come here: the app sends them to the platform.
//
//   GET  /                   which apps this relay serves (their public ids), for a check before signing in
//   POST /v1/tiktok/token    { client_key, code, code_verifier, redirect_uri }
//   POST /v1/tiktok/refresh  { client_key, refresh_token }
//   POST /v1/tiktok/revoke   { client_key, token }
//   POST /v1/meta/token      { app_id, code, redirect_uri }
//   POST /v1/meta/check      { app_id }      is the Meta key here right? Only { "from": "relay", "key": "right" | "wrong" | "unreachable" }
//
// Answers of the relay itself: { "from": "relay", "error": <code> }. Answers of the platform: { "from": "platform",
// "status": <its HTTP status>, "data": <only the fields the app needs> }.
//
// Secrets (wrangler secret put): TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET, META_APP_ID, META_APP_SECRET.

const MAX_BODY = 8 * 1024;
const MAX_ANSWER = 64 * 1024;
const TIMEOUT_MS = 15000;
const TIKTOK = "https://open.tiktokapis.com/v2/oauth";
const META = "https://graph.facebook.com/v27.0";

// Meta wants one fixed address (the website's sign-in page); TikTok's is the app's own page on the user's computer.
const META_REDIRECT = "https://utkualsir.github.io/sharkyclips-site/connect/instagram.html";
const TIKTOK_REDIRECT = /^http:\/\/127\.0\.0\.1:([1-9]\d{3,4})\/api\/platforms\/tiktok\/callback$/;

const VERIFIER = /^[A-Za-z0-9._~-]{43,128}$/; // PKCE, RFC 7636
const OPAQUE = /^[\x21-\x7e]{1,2048}$/; // codes and tokens: printable, no spaces

const tiktokRedirect = (v) => {
  const m = TIKTOK_REDIRECT.exec(v);
  return !!m && Number(m[1]) >= 1024 && Number(m[1]) <= 65535;
};

const TOKEN_FIELDS = ["access_token", "refresh_token", "expires_in", "refresh_expires_in", "open_id", "scope", "token_type"];

const ACTIONS = {
  "/v1/tiktok/token": {
    app: "tiktok",
    fields: { code: OPAQUE, code_verifier: VERIFIER, redirect_uri: tiktokRedirect },
    send: (b, k) => form(`${TIKTOK}/token/`, { client_key: k.id, client_secret: k.secret, grant_type: "authorization_code",
      code: b.code, code_verifier: b.code_verifier, redirect_uri: b.redirect_uri }),
    keep: TOKEN_FIELDS,
  },
  "/v1/tiktok/refresh": {
    app: "tiktok",
    fields: { refresh_token: OPAQUE },
    send: (b, k) => form(`${TIKTOK}/token/`, { client_key: k.id, client_secret: k.secret, grant_type: "refresh_token",
      refresh_token: b.refresh_token }),
    keep: TOKEN_FIELDS,
  },
  "/v1/tiktok/revoke": {
    app: "tiktok",
    fields: { token: OPAQUE },
    send: (b, k) => form(`${TIKTOK}/revoke/`, { client_key: k.id, client_secret: k.secret, token: b.token }),
    keep: [],
  },
  "/v1/meta/token": {
    app: "meta",
    fields: { code: OPAQUE, redirect_uri: (v) => v === META_REDIRECT },
    send: (b, k) => query(`${META}/oauth/access_token`, { client_id: k.id, client_secret: k.secret,
      redirect_uri: b.redirect_uri, code: b.code }),
    keep: ["access_token", "token_type", "expires_in"],
  },
  // A made-up sign-in code proves nothing: Meta refuses its form before it looks at the secret. This question needs no code.
  "/v1/meta/check": {
    app: "meta",
    fields: {},
    send: (b, k) => query(`${META}/oauth/access_token`, { client_id: k.id, client_secret: k.secret, grant_type: "client_credentials" }),
    verdict: metaKey,
  },
};
const ID_FIELD = { tiktok: "client_key", meta: "app_id" };

/** One word about the key. The token Meta made for this ends here: it is looked at, never handed on or kept. */
function metaKey(status, d) {
  if (status === 200 && d && !d.error && typeof d.access_token === "string" && d.access_token) return "right";
  const e = d?.error;
  const wrong = e && typeof e === "object" && (Number(e.code) === 101 || /client secret/i.test(String(e.message)));
  return status >= 400 && status < 500 && wrong ? "wrong" : "unreachable"; // anything else says nothing about the key
}

function form(url, fields) {
  return [url, { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams(fields).toString() }];
}

function query(url, fields) {
  return [`${url}?${new URLSearchParams(fields)}`, { method: "GET" }];
}

function answer(status, body, extra = {}) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", ...extra } });
}

const refuse = (status, code, extra) => answer(status, { from: "relay", error: code }, extra);

function keys(env, app) {
  const [id, secret] = app === "tiktok" ? [env.TIKTOK_CLIENT_KEY, env.TIKTOK_CLIENT_SECRET] : [env.META_APP_ID, env.META_APP_SECRET];
  return id && secret ? { id: String(id).trim(), secret: String(secret).trim() } : null;
}

/** At most `max` bytes, counted while they arrive (a Content-Length can be missing or wrong); null = too big. */
async function read(stream, max) {
  if (!stream) return "";
  const reader = stream.getReader();
  const parts = [];
  let n = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    n += value.byteLength;
    if (n > max) {
      await reader.cancel().catch(() => {});
      return null;
    }
    parts.push(value);
  }
  const all = new Uint8Array(n);
  let at = 0;
  for (const p of parts) {
    all.set(p, at);
    at += p.byteLength;
  }
  return new TextDecoder().decode(all);
}

function parse(text) {
  try {
    const d = JSON.parse(text);
    return d && typeof d === "object" && !Array.isArray(d) ? d : null;
  } catch {
    return null;
  }
}

/** The platform's own error, without anything it may repeat from the request. */
function platformError(d) {
  const e = d.error;
  const text = (v) => (v == null ? undefined : String(v).slice(0, 300));
  if (e && typeof e === "object") return { code: e.code, error_subcode: e.error_subcode, message: text(e.message) };
  return { code: text(e), message: text(d.error_description) };
}

const failed = (d) => !!d.error && !(typeof d.error === "object" && d.error.code === "ok");

/** One person has a whole IPv6 /64: the first four groups count, not the full address. */
function person(ip) {
  if (!ip.includes(":")) return ip;
  const [head, tail] = ip.toLowerCase().split("::");
  const a = head ? head.split(":") : [];
  const b = tail ? tail.split(":") : [];
  const all = tail === undefined ? a : [...a, ...Array(Math.max(0, 8 - a.length - b.length)).fill("0"), ...b];
  return all.slice(0, 4).map((x) => x.replace(/^0+(?=.)/, "")).join(":");
}

async function allowed(env, request) {
  // no limiter = not set up as it should be: closed, never open to everybody
  if (!env.PER_ADDRESS || !env.ALL) return "not_set_up";
  const who = person(request.headers.get("CF-Connecting-IP") || "unknown");
  const [one, all] = await Promise.all([env.PER_ADDRESS.limit({ key: who }), env.ALL.limit({ key: "all" })]);
  return one.success && all.success ? null : "too_many";
}

export async function handle(request, env, send = fetch) {
  const url = new URL(request.url);
  if (request.headers.has("Origin")) return refuse(403, "no_browsers"); // the app is no web page: no page may use this
  if (url.pathname === "/" && request.method === "GET") {
    const out = { service: "sharkyclips-relay", version: 1 };
    for (const app of ["tiktok", "meta"]) out[app] = keys(env, app)?.id ?? null; // public ids, never the secrets
    return answer(200, out);
  }
  const action = Object.hasOwn(ACTIONS, url.pathname) ? ACTIONS[url.pathname] : null;
  if (!action || url.search) return refuse(404, "not_found");
  if (request.method !== "POST") return refuse(405, "post_only", { Allow: "POST" });
  const limited = await allowed(env, request);
  if (limited) return refuse(limited === "too_many" ? 429 : 503, limited, limited === "too_many" ? { "Retry-After": "60" } : {});
  if (!/^application\/json\b/i.test(request.headers.get("Content-Type") || "")) return refuse(415, "json_only");
  if (Number(request.headers.get("Content-Length") || 0) > MAX_BODY) return refuse(413, "too_big");
  const raw = await read(request.body, MAX_BODY);
  if (raw === null) return refuse(413, "too_big");
  const body = parse(raw);
  if (!body) return refuse(400, "bad_request");
  const app = keys(env, action.app);
  if (!app) return refuse(503, "not_set_up");
  const idField = ID_FIELD[action.app];
  const want = [idField, ...Object.keys(action.fields)];
  if (Object.keys(body).length !== want.length || !want.every((f) => Object.hasOwn(body, f) && typeof body[f] === "string")) {
    return refuse(400, "bad_request");
  }
  if (body[idField] !== app.id) return refuse(403, "unknown_app");
  for (const [f, rule] of Object.entries(action.fields)) {
    if (!(rule instanceof RegExp ? rule.test(body[f]) : rule(body[f]))) return refuse(400, `bad_${f}`);
  }
  const verdict = (word) => answer(200, { from: "relay", key: word });
  let status, data;
  try {
    const [to, init] = action.send(body, app);
    const r = await send(to, { ...init, redirect: "manual", signal: AbortSignal.timeout(TIMEOUT_MS) });
    status = r.status;
    const text = await read(r.body, MAX_ANSWER);
    data = text === "" ? {} : text === null ? null : parse(text);
  } catch {
    if (action.verdict) return verdict("unreachable");
    return refuse(504, "platform_unreachable"); // the error itself may hold the address, the secret with it
  }
  if (action.verdict) return verdict(action.verdict(status, data));
  if (status >= 300 && status < 400) return refuse(502, "platform_unreachable");
  if (!data) {
    if (status < 400 && action.keep.length > 0) return refuse(502, "platform_unreachable");
    data = {};
  }
  if (status >= 400 || failed(data)) {
    const said = JSON.stringify({ from: "platform", status: status >= 400 ? status : 400, error: platformError(data) });
    if (said.includes(app.secret)) return refuse(502, "platform_unreachable");
    return answer(200, JSON.parse(said));
  }
  const kept = Object.fromEntries(action.keep.filter((f) => data[f] != null).map((f) => [f, data[f]]));
  return answer(200, { from: "platform", status: 200, data: kept });
}

export default {
  async fetch(request, env) {
    try {
      return await handle(request, env);
    } catch {
      return refuse(500, "relay_error");
    }
  },
};
