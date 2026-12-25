// The real worker.js on 127.0.0.1 for the app's tests, with the platforms' addresses turned to a fake server.
//   node relay/test/serve.mjs <http://127.0.0.1:port of the fake platforms> [port]      prints its own address
// The keys are made up; a line "down" / "up" on stdin takes the relay away and brings it back.
//   node relay/test/serve.mjs --keys <official_apps.json> [port]     the owner's own test keys and the real platforms
//                                                                    (docs/platform-approval/record_real.py only)
import http from "node:http";
import { readFileSync } from "node:fs";
import { handle } from "../worker.js";

const real = process.argv[2] === "--keys";
const own = real ? JSON.parse(readFileSync(process.argv[3], "utf8")) : {};
const fake = real ? null : new URL(process.argv[2]);
if (fake && fake.hostname !== "127.0.0.1") throw new Error("only this computer");
const env = {
  TIKTOK_CLIENT_KEY: real ? own.tiktok?.client_key : "sc-official-ck",
  TIKTOK_CLIENT_SECRET: real ? own.tiktok?.client_secret : "sc-official-cs",
  META_APP_ID: real ? own.reels?.app_id : "sc-official-ig",
  META_APP_SECRET: real ? own.reels?.app_secret : "sc-official-igs",
  PER_ADDRESS: { limit: async () => ({ success: true }) },
  ALL: { limit: async () => ({ success: true }) },
};
const HOSTS = ["open.tiktokapis.com", "graph.facebook.com"];
const send = (url, init) => {
  const u = new URL(url);
  if (!HOSTS.includes(u.hostname) || u.protocol !== "https:") throw new Error("not a platform address");
  return fetch(real ? u : new URL(u.pathname + u.search, fake), init);
};
let down = false;
let buf = "";
process.stdin.on("data", (d) => {
  buf += d;
  for (let i; (i = buf.indexOf("\n")) >= 0; buf = buf.slice(i + 1)) {
    down = buf.slice(0, i).trim() === "down";
    process.stdout.write(`${down ? "down" : "up"}\n`);
  }
});
process.stdin.on("end", () => process.exit(0)); // the test is gone
const server = http.createServer(async (req, res) => {
  if (down) return req.socket.destroy();
  const parts = [];
  for await (const p of req) parts.push(p);
  const headers = new Headers();
  for (const [k, v] of Object.entries(req.headers)) if (k !== "content-length" && k !== "connection") headers.set(k, String(v));
  const body = req.method === "GET" || req.method === "HEAD" ? undefined : Buffer.concat(parts);
  const request = new Request(`https://relay.test${req.url}`, { method: req.method, headers, body });
  const r = await handle(request, env, send);
  res.writeHead(r.status, Object.fromEntries(r.headers));
  res.end(Buffer.from(await r.arrayBuffer()));
});
server.listen(Number(process.argv[real ? 4 : 3] || 0), "127.0.0.1", () => process.stdout.write(`http://127.0.0.1:${server.address().port}\n`));
