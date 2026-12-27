"""The share sheet says what really happens (1.2.125), end to end with a real browser and played platforms.

    python backend/tests/e2e/share_truth_check.py [--port 8194] [--lang tr] [--shots folder]

Three states on one server: nothing connected, your own Zernio key, mixed (YouTube goes up by itself, TikTok by hand).
In each, frontend/scripts/share-truth-check.mjs reads the confirm lines, the button, the undo note and the countdown,
then presses the button; from here: exactly the platforms promised an upload got one, the others got none. First of all
a clip of 2 seconds that TikTok doesn't take (1.2.126): the button is off, doesn't say "share", and the reason is next to it.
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

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import golden_path as G  # noqa: E402

PID = "layout-check-stream-0001"
#        state     clip   platforms ticked       go up by themselves   prepared for you
STATES = [("cant-go", "c14", ["tiktok"], [], []),
          ("none", "c11", ["youtube", "tiktok", "reels"], [], ["youtube", "tiktok", "reels"]),
          ("own-key", "c12", ["tiktok", "reels"], ["tiktok", "reels"], []),
          ("mixed", "c13", ["youtube", "tiktok"], ["youtube"], ["tiktok"])]


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8194)
    ap.add_argument("--lang", default="tr")
    ap.add_argument("--shots", default=None)
    args = ap.parse_args()
    sys.path.insert(0, str(G.REPO / "scripts"))
    import game_guard  # CLAUDE.md rule 5: never while a game runs

    if game_guard.check("the share truth check (short renders)") != 0:
        return 3
    from fake_services import ZKEY, FakeServices
    from fake_youtube import FakeYouTube
    from safe_delete import safe_rmtree

    root = Path(tempfile.mkdtemp(prefix="sharkyclips-truth-"))
    fx, shots = root / "fx", Path(args.shots) if args.shots else root / "shots"
    shots.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([sys.executable, str(G.REPO / "frontend/scripts/layout-fixture.py"), str(fx)],
                       capture_output=True, text=True, encoding="utf-8", timeout=300)
    if r.returncode != 0:
        print(r.stdout, r.stderr)
        return 2
    home = fx / "home"
    cfg = json.loads((home / "config.json").read_text(encoding="utf-8"))
    cfg.update(easy_swear_strict=False, transcribe_model="small", performance_mode="turbo", publish_auto=True, ui_language=args.lang)
    (home / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
    hl = Path(cfg["workspace_dir"]) / PID / "highlights.json"
    data = json.loads(hl.read_text(encoding="utf-8"))
    for c in data["candidates"]:
        if c["id"] in [s[1] for s in STATES]:
            c["start"] = min(c["start"], 50.0)
            long = 2.0 if c["id"] == "c14" else 5.0
            c.update(end=c["start"] + long, duration=long, peak=c["start"] + 1.0)
    hl.write_text(json.dumps(data), encoding="utf-8")
    fake, tube = FakeServices(), FakeYouTube()
    base, google = fake.start(), tube.start()
    env = {**G.env_for(home, google), "SHARKYCLIPS_LIVE_LOOP": "0", "SHARKYCLIPS_LOL_EVENTS": "0",
           "SHARKYCLIPS_LOL_DEFAULT_PORT": "0", "SHARKYCLIPS_NO_BLEEP_CHECK": "1", "SHARKYCLIPS_NO_CPU_CHECK": "1",
           "SHARKYCLIPS_SHARED_CLIENT": str(root / "none.json"), "SHARKYCLIPS_NO_LAUGH_DOWNLOAD": "1",
           "SHARKYCLIPS_SHORTS_CHECK": "0", "SHARKYCLIPS_ZERNIO_ENDPOINT": f"{base}/v2", "SHARKYCLIPS_UPLOADPOST_ENDPOINT": base,
           "SHARKYCLIPS_STARTUP_DIR": str(root / "startup"), "APPDATA": str(root / "appdata")}
    env.pop("SHARKYCLIPS_NO_GOVERNOR", None)  # it also stops the publish loop
    for d in ("appdata", "startup"):
        (root / d).mkdir()
    proc, ok, server_log = None, False, root / "server.log"
    try:
        out = open(server_log, "w", encoding="utf-8")  # noqa: SIM115 - closed when the process ends
        proc = subprocess.Popen([sys.executable, str(G.BACKEND / "cli.py"), "serve", "--no-browser", "--port", str(args.port)],
                                env=env, cwd=str(G.BACKEND), stdout=out, stderr=subprocess.STDOUT,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        app = f"http://127.0.0.1:{args.port}"
        G.wait_for("server up", lambda: G.get(app, "/api/app").get("version"), 120, 0.5)
        import urllib.request

        with urllib.request.urlopen(app + "/", timeout=10) as res:
            token = res.read().decode("utf-8").split('name="sharkyclips-token" content="', 1)[1].split('"', 1)[0]

        def got() -> dict:
            posts = [p["platforms"][0]["platform"] for p in fake.state["bodies"]]
            long = sum(v["snippet"]["title"].startswith("TOPLAM 55 KILL") for v in tube.videos.values())  # the fixture's long video
            return {"youtube": len(tube.videos) - long, "long video": long, "tiktok": posts.count("tiktok"), "reels": posts.count("instagram")}

        for state, cid, ticked, auto, hand in STATES:
            if state == "own-key":
                G.get(app, "/api/services/zernio/check", token, {"key": ZKEY})
            if state == "mixed":
                G.get(app, "/api/services/zernio", token, method="DELETE")
                c = subprocess.run([sys.executable, str(HERE / "golden_path.py"), "--connect"], env=env, cwd=str(G.BACKEND),
                                   capture_output=True, text=True, encoding="utf-8", timeout=120)
                if c.returncode != 0:
                    raise RuntimeError(f"connecting the fake channel failed:\n{c.stdout}\n{c.stderr}")
            before = got()
            if state == "cant-go":
                assert any(c["id"] == cid for c in data["candidates"]), "the fixture has no such clip"
            goes = auto + (["long video"] if "youtube" in auto else [])  # its card is ticked: it goes with YouTube
            want = {"state": state, "clip": cid, "ticked": ticked, "auto": auto, "hand": hand, "lang": args.lang,
                    "long": "long video" in goes}
            res = subprocess.run(["node", str(G.REPO / "frontend/scripts/share-truth-check.mjs"), app, PID, json.dumps(want), str(shots)],
                                 cwd=str(G.REPO / "frontend"), timeout=300)
            if res.returncode != 0:
                raise RuntimeError(f"share-truth-check.mjs failed in the state {state!r} (see above)")
            should = {p: before[p] + (p in goes) for p in before}
            G.wait_for(f"{state}: the promised uploads", lambda s=should: got() == s, 120, 1)
            time.sleep(6)  # an upload nobody promised would show up now
            assert got() == should, f"{state}: uploads {got()}, promised {should}"
            G.log(f"{state}: promised {goes or 'no upload'}, got exactly that; prepared only: {hand or 'nothing'}")
        ok = True
        G.log(f"share truth OK, pictures in {shots}")
    except Exception as exc:  # noqa: BLE001
        G.log(f"FAILED: {exc}")
    finally:
        if proc is not None:  # our own server, by its PID
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True) if os.name == "nt" else proc.kill()
            proc.wait(20)
            out.close()
        fake.stop()
        tube.stop()
        if not ok:
            print(server_log.read_text(encoding="utf-8", errors="replace")[-6000:])
            print(f"kept for a look: {root}")
        else:
            time.sleep(0.5)
            safe_rmtree(root)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
