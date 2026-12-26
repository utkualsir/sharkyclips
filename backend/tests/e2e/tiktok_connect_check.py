"""TikTok for everybody, before its audit (1.2.132), end to end: frontend/scripts/tiktok-connect-check.mjs on a real server,
with the real sign-in relay (relay/worker.js, run by node) in front of a fake TikTok. Nothing leaves this computer.

    python backend/tests/e2e/tiktok_connect_check.py [--port 8203] [--lang tr] [--shots folder]
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("SHARKYCLIPS_VOD_COOKIES", "none")  # never this computer's browser cookies (CLAUDE.md rule 7)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import golden_path as G  # noqa: E402


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8203)
    ap.add_argument("--lang", default="en")
    ap.add_argument("--shots", default=None)
    ap.add_argument("--timeout", type=float, default=300.0)
    args = ap.parse_args()
    sys.path.insert(0, str(G.REPO / "scripts"))
    import game_guard  # CLAUDE.md rule 5: never while a game runs

    if game_guard.check("the TikTok connect check (short renders)") != 0:
        return 3
    from fake_platforms import FakePlatforms
    from relay_server import RelayServer
    from safe_delete import safe_rmtree

    root = Path(tempfile.mkdtemp(prefix="sharkyclips-tiktok-"))
    fx, shots = root / "fx", Path(args.shots) if args.shots else root / "shots"
    shots.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([sys.executable, str(G.REPO / "frontend/scripts/layout-fixture.py"), str(fx)],
                       capture_output=True, text=True, encoding="utf-8", timeout=300)
    if r.returncode != 0:
        print(r.stdout, r.stderr)
        return 2
    home = fx / "home"
    cfg = json.loads((home / "config.json").read_text(encoding="utf-8"))
    cfg.update(easy_swear_strict=False, performance_mode="turbo", ui_language=args.lang, publish_targets=["tiktok"])
    (home / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
    hl = Path(cfg["workspace_dir"]) / "layout-check-stream-0001" / "highlights.json"  # two clips long enough for TikTok
    data = json.loads(hl.read_text(encoding="utf-8"))
    for c in data["candidates"]:
        if c["id"] in ("c11", "c12"):
            c["start"] = min(c["start"], 50.0)
            c.update(end=c["start"] + 5.0, duration=5.0, peak=c["start"] + 2.0)
    hl.write_text(json.dumps(data), encoding="utf-8")
    fake = FakePlatforms()
    fake.state["tt_audited"] = False
    relay = RelayServer(fake.url)
    env = {**G.env_for(home, "http://127.0.0.1:9", fake.url, relay.url), "SHARKYCLIPS_LIVE_LOOP": "0",
           "SHARKYCLIPS_LOL_EVENTS": "0", "SHARKYCLIPS_LOL_DEFAULT_PORT": "0", "SHARKYCLIPS_NO_BLEEP_CHECK": "1",
           "SHARKYCLIPS_NO_CPU_CHECK": "1", "SHARKYCLIPS_SHARED_CLIENT": str(root / "none.json"),
           "SHARKYCLIPS_NO_LAUGH_DOWNLOAD": "1", "APPDATA": str(root / "appdata")}
    (root / "appdata").mkdir()
    proc, ok, server_log = None, False, root / "server.log"
    try:
        out = open(server_log, "w", encoding="utf-8")  # noqa: SIM115 - closed when the process ends
        proc = subprocess.Popen([sys.executable, str(G.BACKEND / "cli.py"), "serve", "--no-browser", "--port", str(args.port)],
                                env=env, cwd=str(G.BACKEND), stdout=out, stderr=subprocess.STDOUT,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        app = f"http://127.0.0.1:{args.port}"
        G.wait_for("server up", lambda: G.get(app, "/api/app").get("version"), 120, 0.5)

        def step(name: str) -> None:
            G.log(f"tiktok: {name}")
            res = subprocess.run(["node", str(G.REPO / "frontend/scripts/tiktok-connect-check.mjs"), app, name, str(shots), args.lang],
                                 cwd=str(G.REPO / "frontend"), timeout=args.timeout)
            if res.returncode != 0:
                raise RuntimeError(f"tiktok-connect-check.mjs failed at {name!r} (see above)")

        def drafts() -> int:
            return len(fake.state.get("tt_drafts", []))

        relay.down()
        step("down")
        relay.up()
        step("connect")
        step("share")
        assert drafts() == 1 and set(fake.state["tt_drafts"][0]) == {"id", "source_info"}, fake.state.get("tt_drafts")
        # the sign-in runs out while the relay is away: nothing is sent, the clip is prepared for the upload page
        env_child = {**env, "PYTHONPATH": str(G.BACKEND)}
        subprocess.run([sys.executable, "-c", "from sharkyclips import platforms as P; t = P.load_token('tiktok'); "
                        "P.save_token('tiktok', {**t, 'expires_at': 1.0})"], env=env_child, cwd=str(G.BACKEND), check=True, timeout=60)
        relay.down()
        step("expired")
        assert drafts() == 1, "nothing may be sent while the sign-in can't be renewed"
        relay.up()
        step("off")
        assert fake.state.get("tt_revoked"), "Disconnect ends the access at TikTok"
        # whatever happened: no direct post, not even a question about one
        asked = [p for m, p in fake.state["calls"] if p in ("/v2/post/publish/video/init/", "/v2/post/publish/creator_info/query/")]
        assert not fake.state["tiktok_posts"] and not asked, (fake.state["tiktok_posts"], asked)
        secret = [p for p in [server_log, *home.rglob("*")] if p.is_file() and p.stat().st_size < 20_000_000
                  and any(x in p.read_bytes() for x in (b"sc-official-cs", b"sc-official-igs"))]
        assert not secret, f"the app's secret is on this computer: {secret}"
        ok = True
        G.log(f"TikTok connect OK, pictures in {shots}")
    except Exception as exc:  # noqa: BLE001
        G.log(f"FAILED: {exc}")
    finally:
        if proc is not None:  # our own server, by its PID
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True) if os.name == "nt" else proc.kill()
            proc.wait(20)
            out.close()
        relay.close()
        fake.close()
        if not ok:
            print(server_log.read_text(encoding="utf-8", errors="replace")[-6000:])
            print(f"kept for a look: {root}")
        elif not args.shots:
            time.sleep(0.5)
            safe_rmtree(root)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
