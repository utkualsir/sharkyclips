# The sign-in relay

TikTok and Meta finish a sign-in only when the request carries the app's **secret**. A secret inside a desktop app is no
secret (TikTok forbids it), so it lives here: a small Cloudflare Worker adds it to exactly five requests and passes the
answer back. Since SharkyClips 1.2.132 no build, no CI secret and no file on a user's computer holds one.

| Request | What happens |
|---|---|
| `GET /` | the public ids of the apps this relay serves |
| `POST /v1/tiktok/token` | sign-in code (with PKCE) -> token |
| `POST /v1/tiktok/refresh` | a new token before the old one ends (TikTok: every 2 hours) |
| `POST /v1/tiktok/revoke` | Disconnect |
| `POST /v1/meta/token` | sign-in code -> token (Instagram, Facebook) |
| `POST /v1/meta/check` | is our own Meta key right? The answer is one word (`right`, `wrong`, `unreachable`); Meta's token for it is dropped at once |

* **It keeps nothing.** No database, no cache, no log line; Cloudflare's own logs are off in `wrangler.toml`.
* **It is no general proxy.** Fixed addresses, only our two app ids, only our redirect addresses, known fields only, at
  most 8 KB, no web pages (`Origin` is refused), 20 requests a minute per address and 600 in all (per Cloudflare location).
* **Videos, texts, posts and everything from YouTube never come here.** The app sends them straight to the platform.
* **Free plan:** 100,000 requests a day; it uses nothing that costs money. Over the limit Cloudflare answers with an error
  and the app treats that like "not there": connected accounts work on while their token lasts, a new Connect says why.
* The app's side is `backend/sharkyclips/relay.py`. A developer app of the user's own never uses the relay.

## Setting it up (the owner, once)

In this folder. Every `secret put` asks for the value with hidden input: it is never shown, and it doesn't go into the
command line or its history. Never put a value into a file here, into GitHub or into a chat.

```
npx --yes wrangler@4 login
npx --yes wrangler@4 secret put TIKTOK_CLIENT_KEY        # TikTok portal > the app > Production (not Sandbox)
npx --yes wrangler@4 secret put TIKTOK_CLIENT_SECRET
npx --yes wrangler@4 secret put META_APP_ID              # Meta dashboard > App settings > Basic
npx --yes wrangler@4 secret put META_APP_SECRET
npx --yes wrangler@4 deploy
```

The first `secret put` asks whether to create the Worker `sharkyclips-relay`: yes.

Then `python scripts/relay_check.py` (from the repo root) compares the live relay with `official.IDS` and tries what it
must refuse. The release workflow runs it too: no release while the relay isn't there, serves other apps or has a wrong
Meta key. A made-up sign-in code can't show a wrong key (Meta and TikTok refuse the code first), so Meta has its own
check; TikTok's key is proven only by a real Connect.

**A new secret** (after a reset at TikTok or Meta): the same `secret put` line again. It counts at once; no release needed.
Then run `relay_check.py`. After a reset Meta may accept the old secret for a while longer: only a check after that proves the new one.

## Tests

`node --test relay/test/worker.test.mjs` (also run by `backend/tests/test_relay.py`). `test/serve.mjs` runs this same
worker on `127.0.0.1` in front of the fake platforms for the app's tests.
