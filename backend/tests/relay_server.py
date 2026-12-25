"""The real sign-in relay (relay/worker.js) on this computer for the tests: node runs it, its platform addresses lead to
the fake platforms. `down()` / `up()` take it away and bring it back."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from sharkyclips import procs

ROOT = Path(__file__).resolve().parents[2]


class RelayServer:
    def __init__(self, platforms_url: str = "", keys: Path | None = None):
        """keys: the owner's own test keys with the real platforms (record_real.py only); the file is read by the relay."""
        self.proc = subprocess.Popen(["node", str(ROOT / "relay" / "test" / "serve.mjs"),
                                      *(["--keys", str(keys)] if keys else [platforms_url])],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8",
                                     **procs.no_window())
        self.url = self.proc.stdout.readline().strip()
        if not self.url.startswith("http://127.0.0.1:"):
            self.close()
            raise RuntimeError("the relay didn't start (is node installed?)")

    @staticmethod
    def ids(path: Path, **only) -> Path:
        """An ids file for SHARKYCLIPS_OFFICIAL_APPS (public ids, no secret) that fits this relay's made-up keys."""
        ids = {"tiktok": {"client_key": "sc-official-ck"}, "reels": {"app_id": "sc-official-ig"}}
        path.write_text(json.dumps(only or ids), encoding="utf-8")
        return path

    def _say(self, word: str) -> None:
        self.proc.stdin.write(word + "\n")
        self.proc.stdin.flush()
        assert self.proc.stdout.readline().strip() == word

    def down(self) -> None:
        self._say("down")

    def up(self) -> None:
        self._say("up")

    def close(self) -> None:
        self.proc.stdin.close()  # it stops by itself then
        try:
            self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        self.proc.stdout.close()
