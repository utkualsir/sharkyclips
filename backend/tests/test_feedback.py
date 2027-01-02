"""1.2.74 "Send feedback / Report a bug": after 1.2.138 a ready e-mail to us, a pre-filled GitHub issue form as the second
way; nothing personal in either, and the app itself sends nothing."""

from __future__ import annotations

import getpass
import json
import platform
import re
import shutil
import socket
import subprocess
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import pytest

from sharkyclips import feedback

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = ROOT / ".github" / "ISSUE_TEMPLATE"


def _ids(name: str) -> set[str]:
    text = (TEMPLATES / name).read_text(encoding="utf-8")
    return set(re.findall(r"^\s+id:\s*([a-z_]+)\s*$", text, re.M))


def test_system_label_is_short_and_not_personal():
    label = feedback.system_label()
    assert 0 < len(label) <= 80
    for secret in {getpass.getuser(), socket.gethostname(), platform.node()} - {""}:
        assert secret.lower() not in label.lower()
    assert "\\" not in label and "/" not in label  # no paths


def test_linux_label_reads_only_the_pretty_name(tmp_path):
    f = tmp_path / "os-release"
    f.write_text('NAME="Ubuntu"\nPRETTY_NAME="Ubuntu 24.04.1 LTS"\nID=ubuntu\n', encoding="utf-8")
    assert feedback._linux_name(f) == "Ubuntu 24.04.1 LTS"
    assert feedback._linux_name(tmp_path / "missing") == "Linux"


def test_meta_carries_the_system_label():
    from fastapi.testclient import TestClient

    from sharkyclips.web.app import app

    meta = TestClient(app).get("/api/meta").json()  # no `with`: startup would install the real governor
    assert meta["system"] == feedback.system_label()


def test_issue_templates_have_the_fields_the_app_and_site_fill_in():
    bug = _ids("bug_report.yml")
    assert {"what", "version", "os", "source", "logs"} <= bug
    assert "source" in _ids("feature_request.yml")
    ts = (ROOT / "frontend" / "src" / "feedback.ts").read_text(encoding="utf-8")
    for field in re.findall(r'p\.set\("([a-z_]+)"', ts):
        if field in ("template", "labels", "title"):
            continue
        assert field in bug | _ids("feature_request.yml"), field
    assert "bug_report.yml" in ts and "feature_request.yml" in ts


def test_buttons_are_in_about_and_on_every_error_toast():
    lic = (ROOT / "frontend" / "src" / "components" / "Licenses.tsx").read_text(encoding="utf-8")
    assert lic.count("<FeedbackButtons />") == 2  # Easy and Pro settings
    toast = (ROOT / "frontend" / "src" / "toast.tsx").read_text(encoding="utf-8")
    assert 'openFeedback("bug"' in toast and 't.kind === "err"' in toast


def _node_ts() -> str | None:
    node = shutil.which("node")
    if not node:
        return None
    out = subprocess.run([node, "-e", "console.log(process.features && process.features.typescript || '')"],
                         capture_output=True, text=True)
    return node if out.stdout.strip() not in ("", "false", "undefined") else None


def test_error_text_is_scrubbed_before_it_goes_into_the_form(tmp_path):
    node = _node_ts()
    if not node:
        pytest.skip("needs Node with TypeScript support (22.18+)")
    src = (ROOT / "frontend" / "src" / "feedback.ts").as_uri()
    err = ("File not found: C:\\Users\\alice\\Videos\\my stream.mp4 - see /home/alice/x.log, "
           "mail alice@example.com, token abcdefghijklmnopqrstuvwxyz0123456789, "
           "url https://www.youtube.com/watch?v=secret123&list=x http://127.0.0.1:8000/api/x")
    script = tmp_path / "run.mjs"
    script.write_text(f"""
const m = await import({json.dumps(src)});
m.setFeedbackInfo({{version: "1.2.74", system: "Windows 11 (AMD64, build 26100)"}});
console.log(JSON.stringify({{bug: m.feedbackUrl("bug", {json.dumps(err)}), plain: m.feedbackUrl("bug"),
  idea: m.feedbackUrl("idea"), scrub: m.scrub({json.dumps(err)})}}));
""", encoding="utf-8")
    res = subprocess.run([node, str(script)], capture_output=True, text=True, timeout=60)
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    for leak in ("alice", "example.com", "abcdefghijklmnopqrstuvwxyz", "secret123", "8000", "Videos"):
        assert leak not in out["scrub"], leak
        assert leak not in out["bug"], leak
    q = {k: v[0] for k, v in parse_qs(urlparse(out["bug"]).query).items()}
    assert urlparse(out["bug"]).netloc == "github.com" and out["bug"].startswith(feedback.REPO_URL + "/issues/new?")
    assert q["template"] == "bug_report.yml" and q["version"] == "1.2.74" and q["source"] == "app"
    assert q["os"] == "Windows 11 (AMD64, build 26100)" and "File not found: <path>" in q["what"]
    plain = {k: v[0] for k, v in parse_qs(urlparse(out["plain"]).query).items()}
    assert set(plain) == {"template", "labels", "version", "os", "source"}  # nothing else without an error
    assert "feature_request.yml" in out["idea"] and "version" not in out["idea"]


# ---------------------------------------------------------------- after 1.2.138: the e-mail

LOCALES = ROOT / "frontend" / "src" / "i18n" / "locales"
LANGS = ("en", "tr", "es", "pt", "de", "fr", "hu", "ru", "ar", "zh", "ja", "pl")
REPORT = {"details": "Last step: import (error, at download, 2 min ago)\nError: Download failed [vod]\nVideo source: KickVOD",
          "hardware": "CPU: Test (16 threads), RAM 32 GB; GPU: none found", "log": "\n".join(f"line {i} " + "x" * 200 for i in range(40))}


def _words(lang: str, kind: str) -> dict:
    text = (LOCALES / f"{lang}.ts").read_text(encoding="utf-8")

    def t(key: str) -> str:
        return json.loads(re.search(rf'^  "{re.escape(key)}": (".*"),$', text, re.M).group(1))

    return {"subject": t(f"bugrep.subject_{kind}"), "ask": t(f"bugrep.ask_{kind}"), "filled": t("bugrep.filled")}


def _mails(tmp_path, jobs: list[dict]) -> list[dict]:
    """feedback.ts itself, in Node: [{kind, lang, error, report, log}] -> [{to, subject, body, mailto, gmail}]."""
    node = _node_ts()
    if not node:
        pytest.skip("needs Node with TypeScript support (22.18+)")
    script = tmp_path / "mail.mjs"
    (tmp_path / "jobs.json").write_text(json.dumps([{**j, "words": _words(j["lang"], j["kind"])} for j in jobs]), encoding="utf-8")
    script.write_text(f"""
import {{ readFileSync }} from "node:fs";
const m = await import({json.dumps((ROOT / "frontend" / "src" / "feedback.ts").as_uri())});
m.setFeedbackInfo({{version: "1.2.138", system: "Windows 11 (AMD64, build 26100)"}});
const jobs = JSON.parse(readFileSync({json.dumps(str(tmp_path / "jobs.json"))}, "utf-8"));
console.log(JSON.stringify(jobs.map((j) => {{
  const x = m.supportMail(j.kind, j.lang, j.words, j.error, j.report, j.log !== false);
  return {{...x, mailto: m.mailtoUrl(x), gmail: m.gmailUrl(x)}};
}})));
""", encoding="utf-8")
    res = subprocess.run([node, str(script)], capture_output=True, text=True, timeout=60, encoding="utf-8")
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def test_the_mail_in_every_language(tmp_path):
    long = "Çok uzun bir hata 💥 " * 200
    jobs = [{"kind": k, "lang": lang, "error": e, "report": r} for lang in LANGS for k, e, r in (
        ("bug", "Download failed", REPORT), ("bug", long, {**REPORT, "details": "é" * 9000}), ("bug", None, None), ("idea", None, None))]
    for j, m in zip(jobs, _mails(tmp_path, jobs)):
        words = _words(j["lang"], j["kind"])
        assert m["to"] == ("destek@sharkyclips.com" if j["lang"] == "tr" else "support@sharkyclips.com")
        assert m["subject"].startswith(f"SharkyClips 1.2.138: {words['subject']}") and "\n" not in m["subject"]
        assert m["body"].startswith(words["ask"] + "\n\n") and words["filled"] in m["body"]
        assert "SharkyClips 1.2.138" in m["body"] and "System: Windows 11 (AMD64, build 26100)" in m["body"]
        # Windows opens an address of about 2,000 characters; what the dialog shows is what the mail program gets
        assert len(m["mailto"]) <= 1900, (j["lang"], j["kind"], len(m["mailto"]))
        url = urlparse(m["mailto"])
        q = {k: v[0] for k, v in parse_qs(url.query, keep_blank_values=True).items()}
        assert url.scheme == "mailto" and url.path == m["to"] and set(q) == {"subject", "body"}
        assert q["body"].replace("\r\n", "\n") == m["body"] and q["subject"] == m["subject"] and "+" not in url.query
        g = {k: v[0] for k, v in parse_qs(urlparse(m["gmail"]).query).items()}
        assert m["gmail"].startswith("https://mail.google.com/mail/?") and g["to"] == m["to"]
        assert g["su"] == m["subject"] and g["body"].replace("\r\n", "\n") == m["body"]
        if j["error"] == "Download failed":
            assert "Error: Download failed" in m["body"] and m["body"].count("Error:") == 1  # (said once)
            assert "Last step: import" in m["body"] and "Video source: KickVOD" in m["body"] and "\nLog:\n" in m["body"]
            assert "line 39 " in m["body"] and "line 0 " not in m["body"]  # the newest lines
        elif j["error"]:
            assert "…" in m["body"] and len(m["body"]) < 1500
        else:
            assert "Error:" not in m["body"] and "Log:" not in m["body"]


def test_the_log_stays_out_when_it_is_not_ticked(tmp_path):
    with_log, without = _mails(tmp_path, [{"kind": "bug", "lang": "en", "error": "x", "report": REPORT, "log": x} for x in (True, False)])
    assert "Log:" in with_log["body"] and "line 39" in with_log["body"]
    assert "Log:" not in without["body"] and "line 39" not in unquote(without["mailto"])


def test_nothing_personal_goes_into_the_mail(tmp_path):
    err = ("File not found: C:\\Users\\Ada Lovelace\\Videos\\my hidden-stream-77 stream.mp4 - see /home/ada love/x y.log, "
           "mail ada@example.com, token abcdefghijklmnopqrstuvwxyz0123456789, url https://www.youtube.com/watch?v=hidden-video-77")
    masked = feedback.bug_report([], err)
    raw, done = _mails(tmp_path, [{"kind": "bug", "lang": "en", "error": err, "report": r} for r in (None, {**masked, "log": ""})])
    for m in (raw, done):  # without the server's answer the page masks it alone
        whole = unquote(m["mailto"]) + m["body"] + m["subject"]
        assert "File not found: <path>" in m["body"]
        for leak in ("ada", "Ada", "Lovelace", "hidden-", "stream.mp4", "example.com", "abcdefghijklmnop", "Videos"):
            assert leak not in whole, leak


def test_the_app_never_sends_the_mail_itself():
    dialog = (ROOT / "frontend" / "src" / "components" / "BugReport.tsx").read_text(encoding="utf-8")
    ts = (ROOT / "frontend" / "src" / "feedback.ts").read_text(encoding="utf-8")
    assert "window.open" not in dialog + ts and "fetch(" not in dialog + ts and ".click()" not in dialog + ts
    assert dialog.index("bugrep-mail") < dialog.index('data-testid="bugrep-open"')  # the e-mail first, GitHub second
    backend = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "backend" / "sharkyclips").rglob("*.py"))
    assert "smtplib" not in backend and "@sharkyclips.com" not in backend
