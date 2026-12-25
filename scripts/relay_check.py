"""1.2.132: is the live sign-in relay (relay/) there, and does it serve the apps this build names? Exit 0 = yes.

    python scripts/relay_check.py            the live relay against official.IDS
    python scripts/relay_check.py --ids      only print the public ids the live relay serves

The release workflow runs it before anything is built: a release whose Connect can't work is never made. It sends nothing
but made-up values, and needs only Python's standard library.
"""

from __future__ import annotations

import ast
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend" / "sharkyclips"


def constant(file: str, name: str, known: dict | None = None):
    """A constant of the app, read without importing it."""
    for node in ast.parse((BACKEND / file).read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            text = ast.unparse(node.value)
            for k, v in (known or {}).items():
                text = re.sub(rf"\b{k}\b", repr(v), text)
            return ast.literal_eval(text)
    raise SystemExit(f"{file} has no {name}")


def call(url: str, body: dict | None = None, headers: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers={"User-Agent": "sharkyclips-relay-check",
                                                          **({"Content-Type": "application/json"} if data else {}), **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:  # noqa: S310 - our own https address
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read())
        except ValueError:
            return exc.code, {}


def main(argv: list[str]) -> int:
    base = constant("relay.py", "URL")
    if not base.startswith("https://"):
        print("relay.URL is empty")
        return 1
    try:
        status, front = call(base + "/")
    except (OSError, ValueError) as exc:
        print(f"{base} doesn't answer: {type(exc).__name__}")
        return 1
    if "--ids" in argv:
        print(json.dumps({"tiktok": front.get("tiktok"), "meta": front.get("meta")}))
        return 0
    ids = constant("official.py", "IDS", {"REELS_CONFIG": constant("official.py", "REELS_CONFIG")})
    tk, meta = ids["tiktok"].get("client_key"), ids["reels"].get("app_id")
    good = "http://127.0.0.1:8000/api/platforms/tiktok/callback"
    made_up = {"client_key": tk, "code": "relay-check-made-up", "code_verifier": "a" * 64, "redirect_uri": good}
    s1, a1 = call(base + "/v1/tiktok/token", {**made_up, "client_key": "somebody-elses-app"})
    s2, a2 = call(base + "/v1/tiktok/token", {**made_up, "redirect_uri": "https://example.com/"})
    s3, _ = call(base + "/v1/tiktok/token", made_up, {"Origin": "https://example.com"})
    s4, _ = call(base + "/v1/anything", {})
    s5, a5 = call(base + "/v1/tiktok/token", made_up)
    _, a6 = call(base + "/v1/meta/check", {"app_id": meta})
    key = a6.get("key") if a6.get("from") == "relay" else None
    checks = [
        ("it answers", status == 200 and front.get("service") == "sharkyclips-relay"),
        ("this build names a TikTok and a Meta app", bool(tk) and bool(meta)),
        ("the relay serves the same TikTok app", bool(tk) and front.get("tiktok") == tk),
        ("the relay serves the same Meta app", bool(meta) and front.get("meta") == meta),
        ("another app is refused", s1 == 403 and a1.get("error") == "unknown_app"),
        ("another redirect address is refused", s2 == 400 and a2.get("error") == "bad_redirect_uri"),
        ("a web page is refused", s3 == 403),
        ("there is no other way in", s4 == 404),
        # TikTok refuses a made-up code before it looks at the secret: this can't show a wrong secret, only a real Connect can
        ("TikTok answers through the relay (its secret is not checked here)", s5 == 200 and a5.get("from") == "platform"
         and "client" not in str((a5.get("error") or {}).get("code") or "client").lower()),
        # the relay asks Meta a question that needs no code, only the key, and says one word
        ("Meta says the key at the relay is right" if key == "right" else "Meta says the key at the relay is WRONG" if key == "wrong"
         else "Meta could not be asked about the key: try again later" if key == "unreachable" else "the relay can check Meta's key", key == "right"),
    ]
    for what, ok in checks:
        print(("ok   " if ok else "FAIL ") + what)
    return 0 if all(ok for _, ok in checks) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
