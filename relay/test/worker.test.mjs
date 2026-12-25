import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import worker, { handle } from "../worker.js";

const yes = { limit: async () => ({ success: true }) };
const ENV = { TIKTOK_CLIENT_KEY: "our-key", TIKTOK_CLIENT_SECRET: "TT-SECRET-1", META_APP_ID: "123", META_APP_SECRET: "META-SECRET-1",
  PER_ADDRESS: yes, ALL: yes };
const META_BACK = "https://utkualsir.github.io/sharkyclips-site/connect/instagram.html";
const VERIFIER = "v".repeat(64);
const GOOD = {
  "/v1/tiktok/token": { client_key: "our-key", code: "CODE1", code_verifier: VERIFIER, redirect_uri: "http://127.0.0.1:8000/api/platforms/tiktok/callback" },
  "/v1/tiktok/refresh": { client_key: "our-key", refresh_token: "RT-1!x" },
  "/v1/tiktok/revoke": { client_key: "our-key", token: "AT-1" },
  "/v1/meta/token": { app_id: "123", code: "AQB", redirect_uri: META_BACK },
  "/v1/meta/check": { app_id: "123" },
};

/** One request; `reply` is what the platform says. Returns [status, body, calls to the platform]. */
async function ask(path, body, { reply = { status: 200, json: {} }, env = ENV, method = "POST", headers = {}, raw } = {}) {
  const calls = [];
  const send = async (url, init) => {
    calls.push({ url, ...init });
    if (reply instanceof Error) throw reply;
    return new Response(reply.text ?? JSON.stringify(reply.json), { status: reply.status, headers: reply.headers });
  };
  const r = await handle(new Request(`https://relay.test${path}`, { method, headers: { "Content-Type": "application/json", ...headers },
    body: method === "GET" ? undefined : raw ?? JSON.stringify(body) }), env, send);
  const text = await r.text();
  assert.ok(!/SECRET/.test(text), `a secret in the answer: ${path}`);
  assert.equal(r.headers.get("Cache-Control"), "no-store");
  assert.equal(r.headers.get("Access-Control-Allow-Origin"), null);
  return [r.status, JSON.parse(text), calls];
}

test("TikTok: code -> token, with the secret added here and only the needed fields back", async () => {
  const [status, d, calls] = await ask("/v1/tiktok/token", GOOD["/v1/tiktok/token"], { reply: { status: 200, json: {
    access_token: "AT", refresh_token: "RT", expires_in: 7200, refresh_expires_in: 15552000, open_id: "o", scope: "video.upload", log_id: "x" } } });
  assert.equal(status, 200);
  assert.deepEqual(d, { from: "platform", status: 200, data: { access_token: "AT", refresh_token: "RT", expires_in: 7200,
    refresh_expires_in: 15552000, open_id: "o", scope: "video.upload" } });
  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, "https://open.tiktokapis.com/v2/oauth/token/");
  assert.equal(calls[0].redirect, "manual");
  assert.deepEqual(Object.fromEntries(new URLSearchParams(calls[0].body)), { client_key: "our-key", client_secret: "TT-SECRET-1",
    grant_type: "authorization_code", code: "CODE1", code_verifier: VERIFIER, redirect_uri: GOOD["/v1/tiktok/token"].redirect_uri });
});

test("TikTok: renew and revoke", async () => {
  let [, d, calls] = await ask("/v1/tiktok/refresh", GOOD["/v1/tiktok/refresh"], { reply: { status: 200, json: { access_token: "A2", refresh_token: "R2" } } });
  assert.deepEqual(d.data, { access_token: "A2", refresh_token: "R2" });
  assert.match(calls[0].body, /grant_type=refresh_token/);
  [, d, calls] = await ask("/v1/tiktok/revoke", GOOD["/v1/tiktok/revoke"], { reply: { status: 200, text: "" } });
  assert.deepEqual(d, { from: "platform", status: 200, data: {} });
  assert.equal(calls[0].url, "https://open.tiktokapis.com/v2/oauth/revoke/");
});

test("Meta: code -> token", async () => {
  const [, d, calls] = await ask("/v1/meta/token", GOOD["/v1/meta/token"], { reply: { status: 200, json: { access_token: "EAA", expires_in: 5 } } });
  assert.deepEqual(d.data, { access_token: "EAA", expires_in: 5 });
  assert.ok(calls[0].url.startsWith("https://graph.facebook.com/v27.0/oauth/access_token?"));
});

test("is the Meta key right: one word, and never Meta's answer or token", async () => {
  const path = "/v1/meta/check";
  const err = (code, message, status = 400) => ({ status, json: { error: { code, message, type: "OAuthException", fbtrace_id: "TRACE" } } });
  for (const [reply, word] of [
    [{ status: 200, json: { access_token: "123|APP-TOKEN", token_type: "bearer" } }, "right"],
    [err(1, "Error validating client secret."), "wrong"], // Meta's real words (2026-12-26)
    [err(101, "Invalid Client ID"), "wrong"],
    [err(100, "Invalid verification code format."), "unreachable"], // says nothing about the key: the old check's mistake
    [err(1, "An unknown error occurred"), "unreachable"],
    [err(4, "Application request limit reached"), "unreachable"],
    [err(2, "Service temporarily unavailable", 503), "unreachable"],
    [err(1, "Error validating client secret.", 500), "unreachable"],
    [{ status: 200, json: {} }, "unreachable"],
    [{ status: 200, json: { access_token: "" } }, "unreachable"],
    [{ status: 200, text: "<html>" }, "unreachable"],
    [{ status: 200, text: "x".repeat(70000) }, "unreachable"],
    [{ status: 302, text: "", headers: { Location: "https://evil.example" } }, "unreachable"],
    [new Error("connect https://x?client_secret=META-SECRET-1"), "unreachable"],
  ]) {
    const [status, d, calls] = await ask(path, GOOD[path], { reply });
    assert.deepEqual([status, d], [200, { from: "relay", key: word }], JSON.stringify(reply).slice(0, 90));
    assert.equal(calls.length, 1);
    const to = new URL(calls[0].url);
    assert.equal(to.origin + to.pathname, "https://graph.facebook.com/v27.0/oauth/access_token");
    assert.deepEqual(Object.fromEntries(to.searchParams), { client_id: "123", client_secret: "META-SECRET-1", grant_type: "client_credentials" });
    assert.equal(calls[0].redirect, "manual");
  }
});

test("the key check has the same limits and the same closed doors", async () => {
  const path = "/v1/meta/check";
  const no = { limit: async () => ({ success: false }) };
  for (const [body, opt, want] of [
    [{ app_id: "123" }, { headers: { Origin: "https://a.example" } }, 403], [{ app_id: "123" }, { method: "GET" }, 405],
    [{ app_id: "123" }, { env: { ...ENV, PER_ADDRESS: no } }, 429], [{ app_id: "123" }, { env: { ...ENV, ALL: no } }, 429],
    [{ app_id: "123" }, { env: { ...ENV, ALL: undefined } }, 503], [{ app_id: "123" }, { env: { ...ENV, META_APP_SECRET: "" } }, 503],
    [{ app_id: "123" }, { headers: { "Content-Type": "text/plain" } }, 415], [{ app_id: "123" }, { raw: "x".repeat(9000) }, 413],
    [{ app_id: "999" }, {}, 403], [{}, {}, 400], [{ app_id: "123", client_secret: "guess" }, {}, 400], [{ app_id: "123", app_secret: "guess" }, {}, 400]]) {
    const [status, d, calls] = await ask(path, body, opt);
    assert.deepEqual([status, d.from, calls.length, "key" in d], [want, "relay", 0, false], JSON.stringify([body, opt]).slice(0, 90));
  }
  assert.equal((await ask("/v1/tiktok/check", { client_key: "our-key" }))[0], 404);
});

test("the platform's refusal comes back as what it is", async () => {
  let [status, d] = await ask("/v1/tiktok/refresh", GOOD["/v1/tiktok/refresh"], { reply: { status: 400, json: { error: "invalid_grant", error_description: "gone" } } });
  assert.deepEqual([status, d], [200, { from: "platform", status: 400, error: { code: "invalid_grant", message: "gone" } }]);
  [, d] = await ask("/v1/tiktok/token", GOOD["/v1/tiktok/token"], { reply: { status: 200, json: { error: "invalid_request", error_description: "x" } } });
  assert.equal(d.status, 400); // TikTok says some errors with HTTP 200
  [, d] = await ask("/v1/meta/token", GOOD["/v1/meta/token"], { reply: { status: 400, json: { error: { code: 190, error_subcode: 459, message: "no", fbtrace_id: "z" } } } });
  assert.deepEqual(d.error, { code: 190, error_subcode: 459, message: "no" });
  [status, d] = await ask("/v1/meta/token", GOOD["/v1/meta/token"], { reply: { status: 400, json: { error: { code: 1, message: "bad META-SECRET-1" } } } });
  assert.deepEqual([status, d.error], [502, "platform_unreachable"]);
});

test("the platform is down, slow, answers nonsense or sends us elsewhere", async () => {
  for (const reply of [new Error("connect https://x?client_secret=TT-SECRET-1"), { status: 200, text: "<html>" },
    { status: 302, text: "", headers: { Location: "https://evil.example" } }, { status: 200, text: "x".repeat(70000) }]) {
    const [status, d, calls] = await ask("/v1/tiktok/refresh", GOOD["/v1/tiktok/refresh"], { reply });
    assert.ok(status >= 502 && d.from === "relay" && d.error === "platform_unreachable");
    assert.equal(calls.length, 1);
  }
});

test("only our own apps, our own addresses, PKCE, exactly the known fields", async () => {
  const bad = [
    ["/v1/tiktok/token", { client_key: "somebody-else" }, 403],
    ["/v1/meta/token", { app_id: "999" }, 403],
    ["/v1/tiktok/token", { redirect_uri: "https://evil.example/api/platforms/tiktok/callback" }, 400],
    ["/v1/tiktok/token", { redirect_uri: "http://127.0.0.1:8000/api/platforms/tiktok/callback?x=1" }, 400],
    ["/v1/tiktok/token", { redirect_uri: "http://127.0.0.1:80/api/platforms/tiktok/callback" }, 400],
    ["/v1/tiktok/token", { redirect_uri: "http://127.0.0.1:99999/api/platforms/tiktok/callback" }, 400],
    ["/v1/tiktok/token", { redirect_uri: "http://127.0.0.1:8000@evil.example/api/platforms/tiktok/callback" }, 400],
    ["/v1/tiktok/token", { code_verifier: "short" }, 400],
    ["/v1/tiktok/token", { code_verifier: undefined }, 400],
    ["/v1/tiktok/token", { grant_type: "client_credentials" }, 400],
    ["/v1/tiktok/token", { client_secret: "mine" }, 400],
    ["/v1/tiktok/refresh", { refresh_token: "a b c d e" }, 400],
    ["/v1/tiktok/refresh", { refresh_token: ["x"] }, 400],
    ["/v1/tiktok/refresh", { refresh_token: "x".repeat(3000) }, 400],
    ["/v1/meta/token", { redirect_uri: META_BACK + "?x=1" }, 400],
    ["/v1/meta/token", { redirect_uri: "https://utkualsir.github.io/other/" }, 400],
  ];
  for (const [path, change, want] of bad) {
    const [status, d, calls] = await ask(path, { ...GOOD[path], ...change });
    assert.equal(status, want, JSON.stringify(change));
    assert.equal(d.from, "relay");
    assert.equal(calls.length, 0, `${JSON.stringify(change)} reached the platform`);
  }
});

test("no general proxy: other paths, methods, sizes, kinds of body", async () => {
  const path = "/v1/tiktok/refresh";
  for (const [p, opt, want] of [
    ["/v2/post/publish/inbox/video/init/", {}, 404], ["/v1/tiktok/refresh/", {}, 404], ["/v1/tiktok/refresh?url=x", {}, 404],
    ["/constructor", {}, 404], ["/https://evil.example", {}, 404], [path, { method: "GET" }, 405], [path, { method: "PUT" }, 405],
    [path, { raw: "x".repeat(9000) }, 413], [path, { raw: "[]" }, 400], [path, { raw: "nope" }, 400], [path, { raw: '{"__proto__":{}}' }, 400],
    [path, { headers: { "Content-Type": "text/plain" } }, 415], [path, { headers: { Origin: "https://a.example" } }, 403]]) {
    const [status, , calls] = await ask(p, GOOD[path], opt);
    assert.deepEqual([status, calls.length], [want, 0], `${p} ${JSON.stringify(opt).slice(0, 60)}`);
  }
});

test("request limits, and closed when they or the secrets are missing", async () => {
  const no = { limit: async () => ({ success: false }) };
  const path = "/v1/tiktok/refresh";
  const seen = [];
  const count = { limit: async ({ key }) => (seen.push(key), { success: true }) };
  assert.equal((await ask(path, GOOD[path], { env: { ...ENV, PER_ADDRESS: no } }))[0], 429);
  assert.equal((await ask(path, GOOD[path], { env: { ...ENV, ALL: no } }))[0], 429);
  assert.equal((await ask(path, GOOD[path], { env: { ...ENV, ALL: undefined } }))[0], 503);
  assert.equal((await ask(path, GOOD[path], { env: { ...ENV, TIKTOK_CLIENT_SECRET: "" } }))[0], 503);
  await ask(path, GOOD[path], { env: { ...ENV, PER_ADDRESS: count }, headers: { "CF-Connecting-IP": "192.0.2.7" } });
  assert.deepEqual(seen, ["192.0.2.7"]);
});

test("the front page names the public ids only", async () => {
  const [status, d] = await ask("/", null, { method: "GET" });
  assert.deepEqual([status, d], [200, { service: "sharkyclips-relay", version: 1, tiktok: "our-key", meta: "123" }]);
  const [, half] = await ask("/", null, { method: "GET", env: { ...ENV, META_APP_SECRET: undefined } });
  assert.equal(half.meta, null);
});

test("nothing is kept or written down, and no secret is in these files", async () => {
  const code = readFileSync(new URL("../worker.js", import.meta.url), "utf8").replace(/^\s*\/\/.*$/gm, "");
  for (const word of ["console.", "caches", "waitUntil", ".put(", "KV", "D1", "cacheTtl"]) assert.ok(!code.includes(word), word);
  const conf = readFileSync(new URL("../wrangler.toml", import.meta.url), "utf8");
  assert.match(conf, /\[observability\]\s+enabled = false/);
  assert.match(conf, /invocation_logs = false/);
  assert.ok(!/^\s*(\[vars\]|kv_|\[\[(kv|d1|r2|queues|analytics|durable))/m.test(conf));
  assert.ok(!/^\s*(TIKTOK|META)_/m.test(conf));
  const r = await worker.fetch(new Request("https://relay.test/v1/x", { method: "POST" }), {});
  assert.equal(r.status, 404);
});

test("one IPv6 household counts as one, other people don't", async () => {
  const seen = [];
  const env = { ...ENV, PER_ADDRESS: { limit: async ({ key }) => (seen.push(key), { success: true }) } };
  for (const ip of ["2001:db8:1:2:aaaa::1", "2001:0db8:0001:0002:ffff:1:2:3", "2001:db8:1:3::1", "2001:db8::1", "203.0.113.7"]) {
    await ask("/v1/tiktok/revoke", GOOD["/v1/tiktok/revoke"], { env, headers: { "CF-Connecting-IP": ip } });
  }
  assert.deepEqual(seen, ["2001:db8:1:2", "2001:db8:1:2", "2001:db8:1:3", "2001:db8:0:0", "203.0.113.7"]);
});

test("a broken page of the platform is an error, never a success", async () => {
  for (const status of [400, 500, 503]) {
    const [http, body] = await ask("/v1/tiktok/refresh", GOOD["/v1/tiktok/refresh"], { reply: { status, text: "<html>oops</html>" } });
    assert.equal(http, 200);
    assert.ok(body.from === "platform" && body.status === status && "error" in body, JSON.stringify(body));
  }
});
