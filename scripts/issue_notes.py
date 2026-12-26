"""What the commits of a release say about issues (1.2.133).

A commit that fixes an issue says so in a line GitHub understands, "Fixes #N" (also Closes / Resolves; "(#N)" only names it).
A second line can tell the people of that issue more, in plain English:

    Fixes #58
    Issue-Note #58: The sound of these videos wasn't in the format we expected, so joining the parts failed. It is
      converted now. Update, then add the link again.

(one line; indented lines after it belong to it). When the release is out, `tell` writes one comment per fixed issue with the
version, the link and those notes. The note is text and nothing else: it never goes through a shell, it can't mention
anybody and it can't hide anything. Never a second comment for the same issue and version.

    python scripts/issue_notes.py tell --tag v1.2.133 [--dry-run]

Standard library, git and the gh CLI (GH_TOKEN / GH_REPO in the workflow).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys

REPO = os.environ.get("GH_REPO") or "utkualsir/sharkyclips"
FIXES = re.compile(r"\b(?:fix(?:es|ed)?|close[sd]?|resolve[sd]?):? +#(\d+)\b", re.I)
NOTE = re.compile(r"^Issue-Note +#(\d+): *(.*(?:\n[ \t]+\S.*)*)$", re.I | re.M)
NAMED = re.compile(r"(?<![\w/&])#(\d{1,5})\b")
NOTE_MAX = 900


def clean(text: str) -> str:
    """A note as harmless plain text: one paragraph, no control characters, no HTML, no @mentions."""
    text = "".join(c if c.isprintable() else " " for c in text)
    text = " ".join(text.split()).replace("<", "&lt;").replace("@", "@\u200b")
    if len(text) > NOTE_MAX:
        text = text[:NOTE_MAX].rsplit(" ", 1)[0] + " ..."
    return text


def read(messages: list[str]) -> tuple[list[int], dict[int, list[str]], dict[int, int]]:
    """(issues these commits fix, their notes, issues they only name -> index of the first commit that does)."""
    fixed: set[int] = set()
    notes: dict[int, list[str]] = {}
    named: dict[int, int] = {}
    for i, raw in enumerate(messages):
        msg = raw.replace("\r\n", "\n")
        for n, text in NOTE.findall(msg):
            if (t := clean(text)) and t not in notes.setdefault(int(n), []):
                notes[int(n)].append(t)
        rest = NOTE.sub("", msg)
        fixed |= {int(n) for n in FIXES.findall(rest)}
        for n in NAMED.findall(rest):
            named.setdefault(int(n), i)
    for n in notes:
        named.setdefault(n, -1)
    return sorted(fixed), notes, {n: i for n, i in sorted(named.items()) if n not in fixed}


def marker(tag: str) -> str:
    return f"<!-- sharkyclips-release-comment {tag} -->"


def comment(tag: str, notes: list[str], wish: bool = False) -> str:
    url = f"https://github.com/{REPO}/releases/tag/{tag}"
    head = f"This is {'now in' if wish else 'fixed in'} **SharkyClips {tag[1:]}**. Update in the app (Settings → Updates) or download it here: {url}"
    end = "If something about it doesn't work for you, please write here." if wish else \
        "If it still happens after the update, please write here."
    return "\n\n".join([f"{marker(tag)}\n{head}", *notes, end])


def _run(cmd: list[str], data: str | None = None) -> str:
    kw = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
    res = subprocess.run(cmd, input=data, capture_output=True, text=True, encoding="utf-8", **kw)
    if res.returncode:
        raise SystemExit(f"{' '.join(cmd[:3])} failed: {(res.stderr or res.stdout).strip()[:500]}")
    return res.stdout


def messages(tag: str) -> list[str]:
    """The commit messages between the version before `tag` and `tag`."""
    try:
        prev = _run(["git", "describe", "--tags", "--abbrev=0", "--match", "v[0-9]*", f"{tag}^"]).strip()
    except SystemExit:
        prev = ""  # the first release
    return [m for m in _run(["git", "log", "-z", "--format=%B", f"{prev}..{tag}" if prev else tag]).split("\0") if m.strip()]


def tell(tag: str, dry: bool = False, run=_run) -> list[int]:
    if not re.fullmatch(r"v\d+\.\d+\.\d+", tag):
        raise SystemExit("not a version tag")
    fixed, notes, _named = read(messages(tag))
    told, lost = [], []
    for n in fixed:
        try:
            issue = json.loads(run(["gh", "api", f"repos/{REPO}/issues/{n}"]))
            pages = json.loads(run(["gh", "api", "--paginate", "--slurp", f"repos/{REPO}/issues/{n}/comments?per_page=100"]))
        except SystemExit as exc:  # a number that is no issue: the others are still told
            print(f"#{n}: {exc}")
            continue
        if "pull_request" in issue:
            continue
        if any(marker(tag) in (c.get("body") or "") for page in pages for c in page):
            print(f"#{n} already told")
            continue
        labels = {x["name"] for x in issue.get("labels") or []}
        body = comment(tag, notes.get(n, []), wish="enhancement" in labels and "bug" not in labels)
        if dry:
            print(f"--- #{n}\n{body}\n")
        else:
            try:
                run(["gh", "api", "-X", "POST", f"repos/{REPO}/issues/{n}/comments", "--input", "-"], json.dumps({"body": body}))
            except SystemExit as exc:  # (a locked issue): the others still hear about it
                print(f"#{n}: {exc}")
                lost.append(n)
                continue
            print(f"#{n} told")
        told.append(n)
    if lost:
        raise SystemExit("not told: " + ", ".join(f"#{n}" for n in lost))
    return told


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["tell"])
    ap.add_argument("--tag", required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    tell(a.tag, a.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
