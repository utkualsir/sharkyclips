"""The release steps (1.2.130). A version is public only when every one of its files is there and checked.

1.2.129 was published first and built afterwards: the build stopped, and for hours the download button and the release
page offered an installer that did not exist. Now installer.yml ("Release") does it the other way round:

    gate      CI is green for exactly this commit (a job that never got a machine is asked for once more, nothing else is)
    draft     a DRAFT release: nobody sees it, there is no tag, the app offers nothing
    (jobs)    installer + smoke test, install.sh, the website: attached to the draft
    publish   every file is there, its SHA-256 is right, the website fits: only then public + "latest" (this makes the tag)
    live      the public download link really gives the checked installer

and by hand afterwards, on the owner's PC:

    readme    the 12 READMEs offer the new version; refuses while the public link doesn't give the right file

    python scripts/release.py gate|draft|attach|publish|live|readme [files] [--sha SHA]

Standard library + the gh CLI (GH_TOKEN / GH_REPO in the workflow).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import issue_notes  # noqa: E402

REPO = os.environ.get("GH_REPO") or "utkualsir/sharkyclips"
SITES = json.loads((ROOT / "docs" / "sitegen" / "sites.json").read_text(encoding="utf-8"))
README_FILES = ["README.md", *(f"README.{x}.md" for x in ("tr", "es", "pt", "de", "fr", "hu", "pl", "ru", "ar", "zh", "ja"))]
MIN_SETUP = 200_000_000  # the installer is about 390 MB: a cut-off file never goes out


def version(root: Path = ROOT) -> str:
    return (root / "VERSION").read_text(encoding="utf-8").strip()


def names(v: str) -> list[str]:
    """Every file a release must have."""
    setup = f"SharkyClips-Setup-{v}.exe"
    return [setup, f"{setup}.sha256", "install.sh", "install.sh.sha256", *websites(v)]


def websites(v: str) -> list[str]:
    """The website, built for each of its addresses (docs/sitegen/sites.json)."""
    return [f"{s['zip']}-{v}.zip" for s in SITES.values()]


def gh(*args: str) -> str:
    kw = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
    res = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8", **kw)
    if res.returncode:
        raise SystemExit(f"gh {' '.join(args[:3])} failed: {(res.stderr or res.stdout).strip()[:500]}")
    return res.stdout


def notes(v: str, root: Path = ROOT) -> str:
    m = re.search(rf"(?ms)^## \[{re.escape(v)}\][^\n]*\n(.*?)(?=^## \[|\Z)", (root / "CHANGELOG.md").read_text(encoding="utf-8"))
    if not m or not m.group(1).strip():
        raise SystemExit(f"CHANGELOG.md has no entry for {v}")
    return m.group(1).strip() + "\n"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while block := f.read(1 << 20):
            h.update(block)
    return h.hexdigest()


# ------------------------------------------------------------------ gate


def never_started(job: dict) -> bool:
    """GitHub had no machine for this job (macOS, "not acquired by Runner"): not one step ran, nothing was tested."""
    return job.get("conclusion") in ("cancelled", "failure") and not job.get("runner_name") and not job.get("steps")


def verdict(run: dict | None, jobs: list[dict], asked: set[str]) -> tuple[str, list[dict]]:
    """("green" | "wait" | "again" | "red", the jobs it is about)."""
    if run is None or run.get("status") != "completed":
        return "wait", []
    if run.get("conclusion") == "success":
        return "green", []
    bad = [j for j in jobs if j.get("conclusion") not in ("success", "skipped", "neutral")]
    lost = [j for j in bad if never_started(j)]
    if bad and len(lost) == len(bad) and not any(j["name"] in asked for j in lost):
        return "again", lost
    return "red", bad


def unclosed(sha: str, api) -> list[int]:
    """1.2.133: open bug issues that a commit of this release names without "Fixes #N": they would be fixed and nobody would
    tell the people who wrote them (#57, #58 and #61 stood open like that). A warning, never a reason to stop."""
    try:
        last = api(f"repos/{REPO}/releases/latest")["tag_name"]
        commits = api(f"repos/{REPO}/compare/{last}...{sha}")["commits"]
        _fixed, _notes, named = issue_notes.read([c["commit"]["message"] for c in commits])
    except (Exception, SystemExit) as exc:  # noqa: BLE001 - only a hint
        print(f"(couldn't look for issues without \"Fixes\": {type(exc).__name__})")
        return []
    out = []
    for n, i in named.items():
        try:
            issue = api(f"repos/{REPO}/issues/{n}")
        except (Exception, SystemExit):  # noqa: BLE001 - "#3" of a list is no issue
            continue
        if issue.get("state") != "open" or "pull_request" in issue or "bug" not in {x["name"] for x in issue.get("labels") or []}:
            continue
        where = f"commit {commits[i]['sha'][:8]} names it" if i >= 0 else "it has an Issue-Note"
        print(f"::warning title=Open bug #{n}::{where} without \"Fixes #{n}\": it stays open and gets no comment about this release")
        out.append(n)
    return out


def gate(sha: str, wait_s: float = 5400, api=None, sleep=time.sleep, clock=time.monotonic) -> None:
    api = api or (lambda *a: json.loads(gh("api", *a) or "{}"))
    unclosed(sha, api)
    end, asked, missing = clock() + wait_s, set(), 0
    while True:
        runs = api(f"repos/{REPO}/actions/workflows/ci.yml/runs?head_sha={sha}&per_page=20")["workflow_runs"]
        runs = [r for r in runs if r.get("head_sha") == sha]
        run = max(runs, key=lambda r: (r.get("run_number") or 0), default=None)
        missing = missing + 1 if run is None else 0
        if missing > 10:
            raise SystemExit(f"CI never ran for {sha[:10]}: push it to main first")
        jobs = [] if run is None or run.get("status") != "completed" else \
            api(f"repos/{REPO}/actions/runs/{run['id']}/jobs?per_page=100")["jobs"]
        what, about = verdict(run, jobs, asked)
        if what == "green":
            print(f"CI #{run['run_number']} is green for {sha[:10]}")
            return
        if what == "red":
            raise SystemExit(f"CI #{run['run_number']} is not green for {sha[:10]}: " + ", ".join(j["name"] for j in about) +
                             "\nFind the cause and fix it; a red test is never just started again.")
        if what == "again":
            for j in about:
                asked.add(j["name"])
                print(f"GitHub had no machine for '{j['name']}' (no step ran): asking for it once more")
                api("-X", "POST", f"repos/{REPO}/actions/jobs/{j['id']}/rerun")
        if clock() > end:
            raise SystemExit(f"CI did not finish for {sha[:10]} in time")
        sleep(60)


# ------------------------------------------------------------------ draft / publish


def find(tag: str, lost: bool = False) -> dict | None:
    """The release of a tag, drafts too (only the list knows them). `lost`: also our draft that has no tag name any more
    (GitHub calls it "untagged-..." after a change that didn't name the tag)."""
    pages = json.loads(gh("api", "--paginate", "--slurp", f"repos/{REPO}/releases?per_page=100"))
    rels = [r for page in pages for r in page]
    return next((r for r in rels if r.get("tag_name") == tag), None) or next(
        (r for r in rels if lost and r.get("draft") and r.get("name") == f"SharkyClips {tag[1:]}"
         and str(r.get("tag_name")).startswith("untagged-")), None)


def no_tag(tag: str) -> None:
    if any(r["ref"] == f"refs/tags/{tag}" for r in json.loads(gh("api", f"repos/{REPO}/git/matching-refs/tags/{tag}"))):
        raise SystemExit(f"the tag {tag} exists without a published release: the tag is made by publishing, never before")


def own_draft(sha: str) -> dict:
    """The draft of VERSION, when it is this commit's. An old run started again ("Re-run failed jobs") must never put its
    files on a release that is public already or belongs to a newer commit."""
    tag = f"v{version()}"
    rel = find(tag)
    if rel is None:
        raise SystemExit(f"there is no draft for {tag}")
    if rel["target_commitish"] != sha:
        raise SystemExit(f"{tag} belongs to {rel['target_commitish'][:10]}, not to {sha[:10]}")
    if not rel["draft"]:
        raise SystemExit(f"{tag} is public: its files never change again")
    return rel


def attach(sha: str, files: list[str]) -> None:
    v = version()
    if not files or (odd := [f for f in files if Path(f).name not in names(v) or not Path(f).is_file()]):
        raise SystemExit(f"not files of release {v}: {odd if files else 'nothing given'}")
    own_draft(sha)
    gh("release", "upload", f"v{v}", *files, "--repo", REPO, "--clobber")
    print("attached to the draft:", ", ".join(Path(f).name for f in files))


def draft(sha: str) -> None:
    v = version()
    tag = f"v{v}"
    text = notes(v)
    rel = find(tag, lost=True)
    if rel and not rel["draft"]:
        raise SystemExit(f"{tag} is already published: raise VERSION for a new release")
    no_tag(tag)
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "notes.md"
        f.write_text(text, encoding="utf-8", newline="\n")
        if rel:
            for a in rel.get("assets") or []:  # files of an earlier try belong to another build
                gh("api", "-X", "DELETE", f"repos/{REPO}/releases/assets/{a['id']}")
            gh("api", "-X", "PATCH", f"repos/{REPO}/releases/{rel['id']}", "-f", f"tag_name={tag}", "-f", f"target_commitish={sha}",
               "-F", "draft=true", "-F", f"body=@{f}")
        else:
            gh("release", "create", tag, "--repo", REPO, "--draft", "--target", sha, "--title", f"SharkyClips {v}", "--notes-file", str(f))
    for k in range(5):  # the next jobs look it up by its tag: say so here, not after the installer is built
        now = find(tag)
        if now and now["draft"] and now["target_commitish"] == sha:
            break
        time.sleep(3 * k)
    else:
        raise SystemExit(f"the draft {tag} can't be found after it was made")
    print(f"draft release {tag} at {sha[:10]} (nobody sees it yet)")


def problems(folder: Path, v: str, digests: dict[str, str] | None = None) -> list[str]:
    """What is wrong with a release's downloaded files (empty = ready to go public)."""
    out = [f"{n} is missing" for n in names(v) if not (folder / n).is_file()]
    if out:
        return out
    setup = folder / names(v)[0]
    if setup.stat().st_size < MIN_SETUP:
        out.append(f"{setup.name} has only {setup.stat().st_size} bytes")
    if setup.open("rb").read(2) != b"MZ":
        out.append(f"{setup.name} is not a Windows program")
    real = {n: sha256(folder / n) for n in names(v)}
    for n in (setup.name, "install.sh"):
        line = (folder / f"{n}.sha256").read_text(encoding="utf-8").split()
        if not line or line[0].lower() != real[n] or (len(line) > 1 and line[-1].lstrip("*") != n):
            out.append(f"{n}.sha256 does not fit {n}")
    for n, d in (digests or {}).items():
        if n in real and d.startswith("sha256:") and d[7:].lower() != real[n]:
            out.append(f"{n}: GitHub's own checksum differs")
    for web in websites(v):
        try:
            with zipfile.ZipFile(folder / web) as z:
                site = json.loads(z.read("release.json"))
                page = z.read("download.html").decode("utf-8")
        except (zipfile.BadZipFile, KeyError, ValueError) as exc:
            out.append(f"{web} is broken: {exc!r}")
            continue
        if site.get("version") != v:
            out.append(f"{web} offers {site.get('version')}")
        for kind, n in (("setup", setup.name), ("install_sh", "install.sh")):
            if ((site.get("files") or {}).get(kind) or {}).get("sha256") != real[n] or real[n] not in page:
                out.append(f"{web} shows another checksum for {n}")
    return out


def publish(sha: str) -> None:
    v = version()
    tag = f"v{v}"
    rel = find(tag)
    if rel and not rel["draft"] and rel["target_commitish"] == sha:
        print(f"{tag} is already public")  # (published by hand after the check: the job goes on with the rest)
        return
    rel = own_draft(sha)
    no_tag(tag)  # GitHub would keep a tag somebody pushed meanwhile, whatever commit it is on
    with tempfile.TemporaryDirectory() as tmp:
        gh("release", "download", tag, "--repo", REPO, "--dir", tmp)
        bad = problems(Path(tmp), v, {a["name"]: str(a.get("digest") or "") for a in rel["assets"]})
    if bad:
        raise SystemExit(f"{tag} stays a draft:\n" + "\n".join(f"  - {b}" for b in bad))
    try:
        gh("api", "-X", "PATCH", f"repos/{REPO}/releases/{rel['id']}", "-f", f"tag_name={tag}", "-F", "draft=false", "-F", "prerelease=false", "-f", "make_latest=true")
    except SystemExit as exc:  # the workflow's own token may not make a tag when main got newer workflow files meanwhile
        raise SystemExit(f"{exc}\nEverything is checked. Publish it by hand, then re-run this job:\n"
                         f"  gh release edit {tag} --draft=false --latest") from exc
    print(f"{tag} is public: " + ", ".join(names(v)))


# ------------------------------------------------------------------ after publishing


def _fetch(url: str, dest: Path) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "sharkyclips-release-check"})  # no token: like a visitor
    with urllib.request.urlopen(req, timeout=120) as r, dest.open("wb") as f:  # noqa: S310 (https only)
        while block := r.read(1 << 20):
            f.write(block)


def live(v: str | None = None, tries: int = 10, sleep=time.sleep, fetch=_fetch) -> str:
    """Download the installer from the public link, like a visitor, and check it. Returns its SHA-256."""
    v = v or version()
    name = names(v)[0]
    url = f"https://github.com/{REPO}/releases/download/v{v}/{name}"
    last = ""
    with tempfile.TemporaryDirectory() as tmp:
        for k in range(tries):
            try:
                fetch(f"{url}.sha256", Path(tmp) / "sum")
                fetch(url, Path(tmp) / name)
            except OSError as exc:
                last = repr(exc)
            else:
                want, got = (Path(tmp) / "sum").read_text(encoding="utf-8").split()[0].lower(), sha256(Path(tmp) / name)
                if want == got:
                    print(f"{url}\n  downloaded, SHA-256 {got}: right")
                    return got
                last = f"SHA-256 {got} instead of {want}"
            if k < tries - 1:
                sleep(15)
    raise SystemExit(f"{url} does not give the installer: {last}")


NEWS_MARKS = ("<!-- news -->", "<!-- /news -->")
NEWS_MAX = 5


def news_block(lang: str, v: str) -> str:
    """"What's new" at the top of a README (docs/readme/news.json): the newest lines up to version v, at most five. The next
    version's lines may stand in the file already; they show up with the step "readme", so only after that release is public."""
    data = json.loads((ROOT / "docs" / "readme" / "news.json").read_text(encoding="utf-8"))

    def num(x: str) -> tuple[int, ...]:
        return tuple(int(n) for n in x.split("."))

    lines = [x for w in sorted(data["versions"], key=num, reverse=True) if num(w) <= num(v) for x in data["versions"][w][lang]]
    page = SITES["web"]["url"] + ("" if lang == "en" else f"{lang}/") + "updates.html"
    return "\n".join([NEWS_MARKS[0], f"## {data['heading'][lang]}", "", *(f"- {x}" for x in lines[:NEWS_MAX]), "",
                      f"[{data['all'][lang]}]({page})", NEWS_MARKS[1]])


def move_readmes(v: str, root: Path = ROOT) -> list[str]:
    """Badge, link and file names of all 12 READMEs to version v."""
    done = []
    for f in README_FILES:
        text = (root / f).read_bytes().decode("utf-8")
        old = set(re.findall(r"SharkyClips-Setup-(\d+\.\d+\.\d+)\.exe", text))
        if len(old) != 1:
            raise SystemExit(f"{f} names these installers: {old}")
        new = text.replace(old.pop(), v)
        a, z = (new.index(m) for m in NEWS_MARKS)
        new = new[:a] + news_block(f.split(".")[1] if f.count(".") == 2 else "en", v) + new[z + len(NEWS_MARKS[1]):]
        if new != text:
            (root / f).write_bytes(new.encode("utf-8"))
            done.append(f)
    return done


def move_site_links(root: Path = ROOT) -> list[str]:
    """The READMEs (and GitHub's "New issue" page) name the website's own address, https://sharkyclips.com/."""
    old, new = (SITES[k]["url"].removeprefix("https://").rstrip("/") for k in ("old", "web"))
    done = []
    for f in (*README_FILES, ".github/ISSUE_TEMPLATE/config.yml"):
        text = (root / f).read_bytes().decode("utf-8")
        if old in text:
            (root / f).write_bytes(text.replace(old, new).encode("utf-8"))
            done.append(f)
    return done


def site_opens(fetch=_fetch) -> None:
    """The app links to the privacy policy and the terms on sharkyclips.com: no release while they don't open."""
    for page in ("privacy.html", "terms.html"):
        url = SITES["web"]["url"] + page
        with tempfile.TemporaryDirectory() as tmp:
            try:
                fetch(url, Path(tmp) / page)
            except OSError as exc:
                raise SystemExit(f"{url} does not open ({exc!r}), and this version links to it") from exc


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["gate", "draft", "attach", "publish", "live", "readme"])
    ap.add_argument("files", nargs="*", help="attach: the files")
    ap.add_argument("--sha", default=os.environ.get("GITHUB_SHA") or "")
    a = ap.parse_args(argv)
    if a.step in ("gate", "draft", "attach", "publish") and not re.fullmatch(r"[0-9a-f]{40}", a.sha):
        ap.error("--sha: the full commit is needed")
    if a.step == "gate":
        site_opens()
        gate(a.sha)
    elif a.step == "draft":
        draft(a.sha)
    elif a.step == "attach":
        attach(a.sha, a.files)
    elif a.step == "publish":
        publish(a.sha)
    else:
        live()
        if a.step == "readme":
            print("changed:", ", ".join(dict.fromkeys(move_readmes(version()) + move_site_links())) or "nothing")
    return 0


if __name__ == "__main__":
    sys.exit(main())
