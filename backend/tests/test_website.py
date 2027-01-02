"""1.2.74: the website (docs/sitegen -> docs/site) in 12 languages."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SITEGEN = ROOT / "docs" / "sitegen"

# sentences of the privacy policy / home page that Google reviewed for the YouTube API (keep them)
GOOGLE_REVIEWED = [
    "adheres to the <a href=\"https://developers.google.com/terms/api-services-user-data-policy\">Google\n    API Services User Data Policy</a>, including the Limited Use requirements",
    "SharkyClips uses the <b>YouTube API Services</b>",
    "Any number that was not refreshed for <b>30 days</b> is deleted automatically.",
    "We do not receive, sell, rent or share YouTube data or any other data.",
]


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    spec = importlib.util.spec_from_file_location("sitegen_build", SITEGEN / "build.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    out = tmp_path_factory.mktemp("site")
    # the static files (fonts, images) are not copied: the HTML is what is checked here
    mod.OUT = out
    assert mod.main([]) == 0
    return mod, out


@pytest.fixture(scope="module")
def web(tmp_path_factory):
    """The same website for https://sharkyclips.com/ (after 1.2.135), with its pictures and fonts."""
    mod = _load("sitegen_build_web", SITEGEN / "build.py")
    out = tmp_path_factory.mktemp("web")
    assert mod.main(["--site", "web", "--out", str(out)]) == 0
    return mod, out


def test_every_language_has_every_text():
    spec = importlib.util.spec_from_file_location("sitegen_build2", SITEGEN / "build.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    texts = mod.load_texts()
    assert sorted(texts) == sorted(["en", "tr", "es", "pt", "de", "fr", "hu", "pl", "ru", "ar", "zh", "ja"])
    assert mod.check_texts(texts) == []


def test_all_pages_are_written_with_alternates(site):
    mod, out = site
    pages = sorted(p.relative_to(out).as_posix() for p in out.rglob("*.html"))
    assert len(pages) == 12 * 8 + 3  # 8 pages per language + 404 + the Instagram sign-in relay (1.2.103) + Google's ownership file
    assert "connect/instagram.html" in pages
    sitemap = (out / "sitemap.xml").read_text(encoding="utf-8")
    assert sitemap.count("<loc>") == 96 and 'hreflang="x-default"' in sitemap
    assert "Sitemap: https://utkualsir.github.io/sharkyclips-site/sitemap.xml" in (out / "robots.txt").read_text(encoding="utf-8")
    home = (out / "index.html").read_text(encoding="utf-8")
    for lang in ("en", "tr", "pt-BR", "zh-Hans", "ar", "x-default"):
        assert f'hreflang="{lang}"' in home
    assert '<html lang="ar" dir="rtl">' in (out / "ar" / "index.html").read_text(encoding="utf-8")
    assert '"@type":"SoftwareApplication"' in home and '"@type":"FAQPage"' in (out / "faq.html").read_text(encoding="utf-8")


def test_google_site_ownership_proof_stays(site):
    _, out = site
    name = "google182e06ea924d62bd.html"
    assert (out / name).read_bytes() == b"google-site-verification: google182e06ea924d62bd.html"
    tag = '<meta name="google-site-verification" content="iOInMi9T_bFTHisYL5jzp2Wgl0TOkQDsVzai_t736vk" />'
    home = (out / "index.html").read_text(encoding="utf-8")
    assert home.split("</head>")[0].count(tag) == 1
    assert "google-site-verification" not in (out / "tr" / "index.html").read_text(encoding="utf-8")


def test_privacy_and_terms_keep_the_reviewed_text_and_urls(site):
    mod, out = site
    privacy = (out / "privacy.html").read_text(encoding="utf-8")  # same URL Google knows
    for s in GOOGLE_REVIEWED:
        assert s in privacy or s in (out / "index.html").read_text(encoding="utf-8"), s[:60]
    assert (out / "terms.html").is_file()
    tr = (out / "tr" / "privacy.html").read_text(encoding="utf-8")
    assert '<div lang="en">' in tr and GOOGLE_REVIEWED[1] in tr  # the binding English text, below a summary
    home = (out / "index.html").read_text(encoding="utf-8")
    assert "How SharkyClips uses YouTube" in home and "yt-analytics.readonly" not in home  # scope dropped in 1.2.81


def test_no_external_fonts_scripts_or_trackers(site):
    mod, out = site
    allowed = ("https://utkualsir.github.io/sharkyclips-site/",)  # canonical / og / alternate links
    for page in out.rglob("*.html"):
        html = page.read_text(encoding="utf-8")
        for tag, attr in (("script", "src"), ("link", "href"), ("img", "src"), ("source", "src"), ("iframe", "src")):
            for m in re.finditer(rf"<{tag}\b[^>]*\b{attr}=\"(https?://[^\"]+)\"", html):
                if tag == "link" and re.search(r'rel="(canonical|alternate)"', m.group(0)):
                    continue
                assert m.group(1).startswith(allowed), f"{page.name}: {m.group(0)[:120]}"
        assert "googletagmanager" not in html and "google-analytics" not in html and "fonts.googleapis" not in html
    css = (out / "site.css").read_text(encoding="utf-8")
    assert "http" not in css  # fonts come from the site itself


def test_feedback_links_prefill_the_issue_form(site):
    mod, out = site
    contact = (out / "contact.html").read_text(encoding="utf-8")
    assert "issues/new?template=bug_report.yml&source=website" in contact
    assert "template=feature_request.yml&source=website" in contact and "security/advisories/new" in contact
    assert "@gmail" not in contact  # no personal e-mail address on the site


def test_favicon_is_the_app_logo():
    spec = importlib.util.spec_from_file_location("make_icons", ROOT / "installer" / "make_icons.py")
    mi = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mi)
    assert (ROOT / "docs" / "site" / "favicon.svg").read_text(encoding="utf-8") == mi.svg("dark")
    assert (ROOT / "frontend" / "public" / "favicon.svg").read_text(encoding="utf-8") == mi.svg("dark")
    assert mi.TILE_DARK.lower() in mi.svg("dark").lower() and "FFD23F" not in mi.svg("dark")  # Classic, not 1.2.65


# ---- phase D7: proof on the website (demo video, real results, comparison, requirements, download trust)


def test_hero_shows_kick_promise_and_the_demo_video_first(site):
    mod, out = site
    home = (out / "index.html").read_text(encoding="utf-8")
    hero = home[home.index('<section class="hero">'):home.index("</section>", home.index('<section class="hero">'))]
    assert "Works with Kick" in hero
    for s in ("100% free", "No watermark", "No limits", "Runs on your PC"):
        assert s in hero, s
    # the demo is part of the hero (above the fold), autoplays muted, has a poster and captions in every language
    video = re.search(r"<video\b[^>]*>", hero).group(0)
    for attr in ("autoplay", "muted", "loop", "playsinline", "controls", 'poster="img/demo-poster.webp"'):
        assert attr in video, attr
    assert hero.count('<track kind="captions"') == 12 and 'srclang="en" label="English" src="img/demo-en.vtt" default' in hero
    for code in mod.CODES:
        vtt = (out / "img" / f"demo-{code}.vtt").read_text(encoding="utf-8")
        assert vtt.startswith("WEBVTT") and vtt.count("-->") == len(mod.DEMO_CUES)
    assert mod.DEMO_CUES[-1][1] == 31.0  # the video's length (docs/phase-d7.md)
    # reduced motion pauses it
    assert "prefers-reduced-motion: reduce" in home


def test_real_results_gallery_has_before_and_after_pairs(site):
    mod, out = site
    home = (out / "index.html").read_text(encoding="utf-8")
    assert home.index('id="results"') < home.index('id="how"')  # right after the hero
    assert 4 <= home.count('class="ba"') <= 6
    for n in range(1, home.count('class="ba"') + 1):
        assert f"img/results/{n}-before.webp" in home and f"img/results/{n}-after.webp" in home
        assert (mod.REPO / "docs" / "site" / "img" / "results" / f"{n}-before.webp").is_file()
        assert (mod.REPO / "docs" / "site" / "img" / "results" / f"{n}-after.webp").is_file()
    texts = mod.load_texts()
    for code in mod.CODES:
        for it in texts[code]["results"]["items"]:
            assert it["title"] not in ("TITLE", "") and it["why"] not in ("WHY", ""), code


def test_comparison_table_is_dated_and_sourced(site):
    mod, out = site
    home = (out / "index.html").read_text(encoding="utf-8")
    table = home[home.index('id="compare"'):home.index("</section>", home.index('id="compare"'))]
    for name in ("SharkyClips", "Eklipse", "OpusClip", "StreamLadder"):
        assert f'<th scope="col">{name}</th>' in table
    assert "28 November 2026" in table and table.count("<tr>") == 1 + 9
    for row in ("Price", "Watermark", "Clip limits", "Kick", "Swear-word bleeping", "Languages", "Game-aware detection"):
        assert f'<th scope="row">{row}</th>' in table
    # official pages only
    for u in mod.COMPARE_SOURCES:
        assert u.startswith(("https://eklipse.gg/", "https://www.opus.pro/", "https://help.opus.pro/",
                             "https://streamladder.com/", "https://www.streamladder.com/")) and f'href="{u}"' in table


def test_youtube_section_stays_on_the_home_page_collapsed(site):
    mod, out = site
    home = (out / "index.html").read_text(encoding="utf-8")
    sec = home[home.index('<section id="youtube"'):home.index("</section>", home.index('<section id="youtube"'))]
    assert "How SharkyClips uses YouTube" in sec and "<code>youtube</code>" in sec and "yt-analytics.readonly" not in sec
    assert '<details class="more" id="youtube-details">' in sec and "<details class=\"more\" id=\"youtube-details\" open" not in sec
    assert "Your look" not in home and "Themes and colours" in home
    assert "Edge, Chrome, Opera and Brave" in home


def test_download_page_has_checksums_requirements_times_and_mac(site):
    mod, out = site
    dl = (out / "download.html").read_text(encoding="utf-8")
    stats = mod.load_json(mod.STATS_FILE)
    assert "bash ~/Downloads/install.sh" in dl and mod.INSTALL_SH_URL in dl
    sums = stats["sha256"].get(mod.VERSION)
    if sums:  # the release's checksum files exist (stats refreshed after the release)
        assert re.fullmatch(r"[0-9a-f]{64}", sums["setup"]) and f'<code class="hash" translate="no">{sums["setup"]}</code>' in dl
        assert sums["install_sh"] in dl
        assert dl.index('id="checksum"') < dl.index('id="requirements"')  # right below the download button
    else:  # a version bump before its release: no box, and never another version's checksum
        assert '<code class="hash"' not in dl
        assert not any(v["setup"] in dl for v in stats["sha256"].values())
    for part in ("Processor", "Memory", "Graphics card", "Disk"):
        assert f'<th scope="row">{part}</th>' in dl
    bench = mod.load_json(mod.BENCH_FILE)
    assert "gpu60" in bench["measured"] and any(k.startswith("light") for k in bench["measured"])
    assert 'id="speed"' in dl and "1-hour stream" in dl and "3-hour stream" in dl and bench["machine"]["cpu"] in dl
    # cells without a run of that length are estimated, and the table says so
    sec, est = mod.bench_seconds(bench, "gpu", 60)
    assert not est and sec == bench["measured"]["gpu60"]["total"]
    s180, est180 = mod.bench_seconds(bench, "gpu", 180)
    assert est180 and 2 * sec < s180 < 3 * sec
    assert "(estimated)" in dl and "Times marked" in dl
    assert "smartscreen.webp" in dl
    # the badges are drawn at build time: no request to a badge service
    assert "shields.io" not in dl and f"{mod.GH}/stargazers" in (out / "index.html").read_text(encoding="utf-8")


def test_durations_read_like_people_say_them():
    spec = importlib.util.spec_from_file_location("sitegen_build3", SITEGEN / "build.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    t = mod.load_texts()["en"]
    assert mod.fmt_duration(7 * 60 + 20, t) == "about 7 min"
    assert mod.fmt_duration(42 * 60, t) == "about 40 min"
    assert mod.fmt_duration(83 * 60, t) == "about 1 h 25 min"
    assert mod.fmt_duration(119 * 60, t) == "about 2 h"
    assert mod.compact_number(2827, "en") == "2.8k" and mod.compact_number(2827, "de") == "2,8k"
    assert mod.compact_number(37, "tr") == "37"


# ---- 1.2.78: the website always offers the latest release (version, size, checksums) ----

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_committed_site_offers_this_version():
    """docs/site is rebuilt on every version bump: an old version or another version's checksum fails."""
    import json

    build = _load("sitegen_build4", SITEGEN / "build.py")
    site = ROOT / "docs" / "site"
    offered = json.loads((site / "release.json").read_text(encoding="utf-8"))
    assert offered["version"] == build.VERSION, "run python docs/sitegen/build.py after the VERSION bump"
    dl = (site / "download.html").read_text(encoding="utf-8")
    assert build.SETUP_NAME in dl and f"version {build.VERSION}" in dl
    assert f'id="v{build.VERSION}"' in (site / "updates.html").read_text(encoding="utf-8")
    stats = build.load_json(build.STATS_FILE)
    want = stats.get("sha256", {}).get(build.VERSION, {})
    for kind in ("setup", "install_sh"):
        assert offered["files"][kind]["sha256"] == want.get(kind)
        if want.get(kind):
            assert want[kind] in dl
    for v, sums in stats.get("sha256", {}).items():
        if v != build.VERSION and sums.get("setup") != want.get("setup"):
            assert sums["setup"] not in dl, f"download page shows the checksum of {v}"


def test_size_comes_from_the_release_asset(site):
    mod, out = site
    stats = mod.load_json(mod.STATS_FILE)
    known = stats.get("bytes", {})
    if known:
        newest = max(known, key=lambda v: [int(x) for x in v.split(".")])
        expect = round(known.get(mod.VERSION, known[newest])["setup"] / 1_000_000)
        assert mod.setup_mb() == expect
        assert f"{expect} MB" in (out / "download.html").read_text(encoding="utf-8")


def test_check_release_catches_a_stale_site(site):
    mod, out = site
    chk = _load("check_release", SITEGEN / "check_release.py")
    pages = chk.read_site(str(out))
    v = mod.VERSION
    rel = {"version": v, "files": {
        "setup": {"name": f"SharkyClips-Setup-{v}.exe", "sha256": "a" * 64, "bytes": 5},
        "install_sh": {"name": "install.sh", "sha256": "b" * 64, "bytes": 6}}}
    problems = chk.compare(pages, rel)
    assert any("checksum" in p for p in problems)  # the built site doesn't carry these made-up sums
    fake = dict(pages, **{"release.json": __import__("json").dumps({"version": v, "files": {
        "setup": {"sha256": "a" * 64, "bytes": 5}, "install_sh": {"sha256": "b" * 64, "bytes": 6}}}),
        "download.html": pages["download.html"] + "a" * 64 + "b" * 64})
    assert chk.compare(fake, rel) == []
    newer = dict(rel, version="99.0.0")
    stale = chk.compare(fake, newer)
    assert any("latest release is 99.0.0" in p for p in stale) and any("Updates page" in p for p in stale)
    missing = {"version": v, "files": {k: dict(f, sha256=None) for k, f in rel["files"].items()}}
    assert any("no install.sh.sha256" in p for p in chk.compare(fake, missing))


def test_every_release_publishes_the_website():
    wf = (ROOT / ".github" / "workflows" / "installer.yml").read_text(encoding="utf-8")
    job = wf[wf.index("  website:"):wf.index("  publish:")]
    assert "needs: [macos-script, build-test-release]" in job
    assert "build.py --stats --require-release" in job and "check_release.py" in job
    assert 'release.py attach "website-$v.zip"' in job
    daily = (ROOT / ".github" / "workflows" / "site-check.yml").read_text(encoding="utf-8")
    assert "schedule:" in daily and "site_watchdog.py" in daily  # 1.2.101: check_release + the update chain
    assert "build.py --site web --out site-web" in job and "check_release.py --site site-web" in job
    assert '"website-sharkyclips.com-$v.zip"' in job  # both addresses, every release
    site_wf = (SITEGEN / "site-repo" / "update.yml").read_text(encoding="utf-8")
    assert "update_from_release.py" in site_wf and "check_release.py" in site_wf
    publish = (ROOT / "docs" / "publish-site.sh").read_text(encoding="utf-8")
    assert "site-repo/update.yml" in publish and "check_release.py" in publish


def test_site_repo_update_refuses_odd_files():
    upd = (SITEGEN / "site-repo" / "update_from_release.py").read_text(encoding="utf-8")
    m = re.search(r'ALLOWED = re.compile\(r"(.+)"\)', upd)
    allowed = re.compile(m.group(1))
    for ok in ("index.html", "tr/download.html", "img/shots/a-1280.webp", "fonts/x.woff2", "release.json"):
        assert allowed.match(ok)
    for bad in ("run.sh", "x.exe", ".github/workflows/evil.yml", "a b.html", "x.js"):
        assert not allowed.match(bad)
    assert '".." in n.split("/")' in upd and 'n.startswith("/")' in upd


@pytest.mark.parametrize("which,zip_name", [("site", "website"), ("web", "website-sharkyclips.com")])
def test_site_repo_update_unpacks_the_release_zip(which, zip_name, request, tmp_path, monkeypatch):
    """The site repo's script with a fake release: old site + its zip -> the new site, own files kept."""
    import io
    import json
    import shutil
    import sys
    import zipfile

    mod, out = request.getfixturevalue(which)
    v = mod.VERSION
    repo = tmp_path / "site-repo"
    (repo / ".github").mkdir(parents=True)
    shutil.copy(SITEGEN / "site-repo" / "update_from_release.py", repo / ".github")
    shutil.copy(SITEGEN / "check_release.py", repo / ".github")
    (repo / "README.md").write_text("keep", encoding="utf-8")
    if which == "web":
        (repo / "CNAME").write_text("sharkyclips.com\n", encoding="utf-8")
        (repo / ".github" / "site.json").write_text(json.dumps({"url": mod.BASE, "zip": zip_name}), encoding="utf-8")
    (repo / "old.html").write_text("stale", encoding="utf-8")
    (repo / "release.json").write_text(json.dumps({"version": "0.0.1"}), encoding="utf-8")
    built = {p.relative_to(out).as_posix(): p.read_bytes() for p in out.rglob("*") if p.is_file()}
    sums = {"setup": "c" * 64, "install_sh": "d" * 64}
    rj = json.loads(built["release.json"])
    for k in sums:
        rj["files"][k].update(sha256=sums[k], bytes=7)
    built["release.json"] = json.dumps(rj).encode()
    built["download.html"] += ("c" * 64 + "d" * 64).encode()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for n, b in built.items():
            z.writestr(n, b)
    monkeypatch.syspath_prepend(str(repo / ".github"))
    sys.modules.pop("check_release", None)
    upd = _load("update_from_release", repo / ".github" / "update_from_release.py")
    chk = sys.modules["check_release"]
    other = "website" if which == "web" else "website-sharkyclips.com"
    rel_api = {"tag_name": f"v{v}", "assets": [{"name": f"{other}-{v}.zip", "browser_download_url": "https://x/other"},
                                               {"name": f"{zip_name}-{v}.zip", "browser_download_url": "https://x/z"}]}
    rel = {"version": v, "files": {"setup": {"name": mod.SETUP_NAME, "sha256": sums["setup"], "bytes": 7},
                                   "install_sh": {"name": "install.sh", "sha256": sums["install_sh"], "bytes": 7}}}
    monkeypatch.setattr(chk, "_get", lambda url, api=False: json.dumps(rel_api).encode())
    monkeypatch.setattr(chk, "latest_release", lambda repo_name=None: rel)
    monkeypatch.setattr(upd, "_get", lambda url: buf.getvalue() if url == "https://x/z" else pytest.fail(url))
    assert upd.me()["url"] == mod.BASE
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    assert upd.main() == 0
    assert json.loads((repo / "release.json").read_text(encoding="utf-8"))["version"] == v
    assert (repo / "README.md").read_text(encoding="utf-8") == "keep" and not (repo / "old.html").exists()
    assert (repo / ".github" / "check_release.py").is_file() and (repo / "tr" / "download.html").is_file()
    assert upd.main() == 0  # second run: already current, nothing to do
    if which == "web":
        assert (repo / "CNAME").read_text(encoding="utf-8") == "sharkyclips.com\n"  # else the domain is lost
    # the other address' website is refused
    (repo / "release.json").write_text(json.dumps({"version": "0.0.1"}), encoding="utf-8")
    monkeypatch.setattr(upd, "me", lambda: {"url": "https://example.org/", "zip": zip_name})
    assert upd.main() == 1 and (repo / "tr" / "download.html").is_file()
    # a zip with a script in it is refused and the site stays as it is
    bad = io.BytesIO()
    with zipfile.ZipFile(bad, "w") as z:
        z.writestr("index.html", "x")
        z.writestr("release.json", "{}")
        z.writestr("evil.sh", "x")
    (repo / "release.json").write_text(json.dumps({"version": "0.0.1"}), encoding="utf-8")
    monkeypatch.setattr(upd, "_get", lambda url: bad.getvalue())
    assert upd.main() == 1 and (repo / "tr" / "download.html").is_file()


def test_pages_are_built_without_pillow(monkeypatch):
    """1.2.105: the release job builds the site with plain Python; a Pillow import there left the website behind."""
    import sys

    from PIL import Image

    spec = importlib.util.spec_from_file_location("sitegen_build3", SITEGEN / "build.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    shots = sorted((ROOT / "docs/site/img/shots").glob("*.webp"))
    assert shots
    for f in shots:
        with Image.open(f) as im:
            assert mod.webp_size(f) == im.size, f.name
    monkeypatch.setitem(sys.modules, "PIL", None)
    assert 'width="' in mod.picture("en", shots[0].name.rsplit("-", 1)[0], "x", 1280, 800)


def test_every_language_tells_what_the_sign_in_service_gets(site):
    """1.2.132: codes and tokens of TikTok / Meta pass through our relay; no page may say there is no server at all."""
    import json

    mod, out = site
    for lang in mod.load_texts():
        t = json.loads((SITEGEN / "i18n" / f"{lang}.json").read_text(encoding="utf-8"))
        assert t["privacy"]["relay"].count("<li>") == 5 and "Cloudflare" in t["privacy"]["relay"] and t["privacy"]["relay_h"], lang
        page = (out / ("" if lang == "en" else lang) / "privacy.html").read_text(encoding="utf-8")
        assert 'id="sign-in-service"' in page and "sharkyclips-relay.utkualsir.workers.dev" in page, lang
        if lang != "en":  # in the reader's language, above the binding English text
            assert page.index(mod.esc(t["privacy"]["relay_h"])) < page.index('<div lang="en">'), lang
    for old in (r"[Tt]here is no SharkyClips server(?! in between)", r"It has no server"):  # "in between": said of YouTube, true
        for f in [*out.rglob("*.html"), ROOT / "README.md", ROOT / "docs/sitegen/legal/terms.html"]:
            assert not re.search(old, " ".join(f.read_text(encoding="utf-8").split())), (old, f.name)


# ---- after 1.2.135: two addresses. The old one (TikTok, Meta, proof files) stays as it is; people and Google get sharkyclips.com

OLD_URL, WEB_URL = "https://utkualsir.github.io/sharkyclips-site/", "https://sharkyclips.com/"


def _pages(out: Path) -> dict[str, str]:
    return {p.relative_to(out).as_posix(): p.read_text(encoding="utf-8") for p in out.rglob("*.html")}


def test_the_old_address_is_built_as_before(tmp_path):
    """Byte for byte what is committed (only the sitemap carries today's date), without a word about the new address."""
    import shutil

    mod = _load("sitegen_build_old", SITEGEN / "build.py")
    committed, out = ROOT / "docs" / "site", tmp_path / "old"
    shutil.copytree(committed, out)
    for f in [*out.rglob("*.html"), *out.rglob("*.vtt"), *(out / n for n in ("site.css", "release.json", "sitemap.xml", "robots.txt"))]:
        f.write_bytes(b"stale")  # so that every one of them has to be written again
    assert mod.main(["--out", str(out)]) == 0
    day = re.compile(rb"<lastmod>[^<]*</lastmod>")

    def tree(root: Path) -> dict[str, bytes]:
        text = (".html", ".vtt", ".css", ".json", ".xml", ".txt", ".svg")
        raw = {p.relative_to(root).as_posix(): p for p in root.rglob("*") if p.is_file()}
        return {n: day.sub(b"", p.read_bytes().replace(b"\r\n", b"\n")) if p.suffix in text else p.read_bytes() for n, p in raw.items()}

    a, b = tree(out), tree(committed)
    assert sorted(a) == sorted(b) and [n for n in b if a[n] != b[n]] == []
    assert "CNAME" not in a and "connect/instagram.html" in a
    # (the Updates page may name the new address: a changelog entry tells about it; the privacy policy too: the status file, 1.2.136)
    assert [n for n, x in a.items() if b"sharkyclips.com" in x and not n.endswith(("updates.html", "privacy.html"))] == []


def test_the_new_address_names_only_itself(web):
    mod, out = web
    pages = _pages(out)
    assert len(pages) == 12 * 8 + 1  # no sign-in page, no proof file: Meta, TikTok and the file check know the old address
    for name, html in pages.items():
        for m in re.finditer(r'<(?:link|meta)\b[^>]*(?:href|content)="(https?://[^"]+)"', html):
            assert m.group(1).startswith(WEB_URL), (name, m.group(0)[:140])
        if name != "404.html":
            path = "" if name == "index.html" else name.replace("/index.html", "/")
            assert f'<link rel="canonical" href="{WEB_URL}{path}">' in html, name
            assert f'<meta property="og:url" content="{WEB_URL}{path}">' in html, name
        assert f'href="{OLD_URL}' not in html and "google-site-verification" not in html, name
    sitemap = (out / "sitemap.xml").read_text(encoding="utf-8")
    assert sitemap.count(f"<loc>{WEB_URL}") == 96 and "github.io" not in sitemap
    assert (out / "robots.txt").read_text(encoding="utf-8").endswith(f"Sitemap: {WEB_URL}sitemap.xml\n")


@pytest.mark.parametrize("which", ["site", "web"])
def test_no_link_inside_the_website_is_broken(which, request):
    """Every link, picture, font and #anchor of every page leads to something that is there."""
    from urllib.parse import unquote, urljoin, urlsplit

    mod, out = request.getfixturevalue(which)
    pages = _pages(out)
    ids = {n: set(re.findall(r'\bid="([^"]+)"', h)) for n, h in pages.items()}
    bad, checked = [], 0
    for name, html in pages.items():
        here = mod.BASE + name
        refs = re.findall(r'\b(?:href|src|poster)="([^"]+)"', html)
        refs += [x.split()[0] for s in re.findall(r'\bsrcset="([^"]+)"', html) for x in s.split(",")]
        for ref in refs:
            full = urljoin(here, ref.replace("&amp;", "&"))
            if not full.startswith(mod.BASE):
                assert urlsplit(full).scheme in ("https", "mailto", "http"), (name, ref)
                continue
            checked += 1
            path, _, anchor = full[len(mod.BASE):].partition("#")
            path = unquote(path.split("?")[0])
            path = path + "index.html" if path == "" or path.endswith("/") else path
            if not (out / path).is_file() and not (which == "site" and (ROOT / "docs" / "site" / path).is_file()):
                bad.append((name, ref))
            elif anchor and path in ids and anchor not in ids[path]:
                bad.append((name, ref))
    assert checked > 3000 and bad == []


def test_the_new_home_page_says_what_it_is_and_why_it_uses_youtube(web):
    """What Google's review looks for, in every language, without opening anything."""
    mod, out = web
    texts = mod.load_texts()
    for code in mod.CODES:
        home = (out / ("" if code == "en" else code) / "index.html").read_text(encoding="utf-8")
        a, t = texts[code]["about"], texts[code]
        part = home[home.index('<section id="about"'):]
        part = part[:part.index("</section>")]
        assert home.index('<section class="hero">') < home.index('<section id="about"') < home.index('id="results"'), code
        for s in (a["h"], a["what"], a["why_p"], *a["why"], a["how"]):
            assert mod.esc(s) in part, (code, s)
        assert "SharkyClips" in a["what"] and "YouTube" in a["why_p"] and len(a["why"]) == 3, code
        for page in ("privacy", "terms"):
            assert f'<a class="btn" href="{"" if code == "en" else "../" + code + "/"}{page}.html">{mod.esc(t[page]["h1"])}</a>' in part, code
        yt = home[home.index('<section id="youtube"'):]
        yt = yt[:yt.index("</section>")]
        assert "<code>youtube</code>" in yt and "<details" not in yt, code  # every permission in plain sight
        assert "<form" not in home and 'type="password"' not in home, code
        if code != "en":  # written in that language, not left in English
            assert not {a["h"], a["what"], a["how"]} & {texts["en"]["about"][k] for k in ("h", "what", "how")}, code
    policy = " ".join((out / "privacy.html").read_text(encoding="utf-8").split())
    assert "on this website (<code>/connect" not in policy  # the sign-in page is not on this address, and the policy says where it is
    assert policy.count("utkualsir.github.io/sharkyclips-site") >= 2 and "SharkyClips uses the <b>YouTube API Services</b>" in policy


def test_the_opening_is_on_the_new_home_pages_only_and_hides_nothing(site, web):
    """1.2.137 (docs/sitegen/intro.py); how it moves, ends and lands: frontend/scripts/intro-check.mjs."""
    mod, out = web
    homes = {("" if c == "en" else c + "/") + "index.html" for c in mod.CODES}
    pages = _pages(out)
    assert {n for n, h in pages.items() if 'id="intro"' in h or "sc-intro" in h} == homes
    assert not [n for n, h in _pages(site[1]).items() if "intro" in h.lower().split("<main", 1)[0]]
    intro = mod.intro
    assert sum(len(x.encode()) for x in (intro.HEAD, intro.css(), intro.markup(), intro.JS)) <= 15 * 1024
    everything = intro.HEAD + intro.css() + intro.markup() + intro.JS
    assert not re.search(r"userAgent|bot\b|crawl|https?://(?!www\.w3\.org/2000/svg)|<video|<audio|fetch\(", everything, re.I)  # the same page for everybody
    for name in homes:
        h = pages[name]
        head, body = h.split("<body>", 1)
        assert intro.HEAD in head and body.lstrip().startswith('<div class="intro-box" id="intro" aria-hidden="true">'), name
        assert re.search(r"<h1>[^<]{8,}</h1>", body) and body.index("<header") < body.index("<h1>"), name  # whole without a script
    # without the script's word it is not there at all; with it, the stylesheet alone takes it away
    assert ".intro-box{display: none}" in intro.css() and "in-gone 2.4s" in intro.css()
    assert "prefers-reduced-motion" in intro.HEAD and "location.hash" in intro.HEAD


def test_the_policy_names_the_opening_mark_on_the_new_address_only(site, web):
    """After 1.2.137: the opening keeps `sc-intro` in the session storage; section 9 says so, in all 12 languages (the
    English text is on every one of them). The old address has no opening, so its policy stays as it is."""
    def section(root: Path, code: str) -> str:
        page = (root / ("" if code == "en" else code) / "privacy.html").read_text(encoding="utf-8")
        return " ".join(page[page.index("<h2>9. This website</h2>"):page.index("<h2>10. Children</h2>")].split())

    new, old = web[1], site[1]
    assert 'sessionStorage.setItem("sc-intro"' in (new / "index.html").read_text(encoding="utf-8")
    for code in web[0].CODES:
        text = section(new, code)
        assert "opening animation only once per visit" in text and "session storage" in text, code
        assert "deleted when you close the tab" in text and "never sent anywhere" in text, code
        assert "works the same way, without the opening;" in text, code
        assert "local storage" in text and "no cookies" in text, code  # what stood there still stands
        assert "session storage" not in section(old, code), code


def _ld_dates(node):
    """Every date in a page's structured data: (type.property, value). By the property's name, so a date in any other form counts too."""
    if isinstance(node, dict):
        for k, v in node.items():
            if isinstance(v, str) and (re.search(r"(Date|date[A-Z]\w*|Until|validFrom|validThrough|expires)$", k) or re.match(r"\d{4}-\d\d", v)):
                yield f"{node.get('@type')}.{k}", v
            else:
                yield from _ld_dates(v)
    elif isinstance(node, list):
        for v in node:
            yield from _ld_dates(v)


def test_dates_for_search_engines_carry_time_and_time_zone(web):
    """Google Search Console, 2026-12-28: "Datetime property 'uploadDate' is missing a time zone". On every page of sharkyclips.com
    (the old address keeps the day alone: it stays as it was reviewed)."""
    import json
    from datetime import datetime

    found = []
    for name, html in _pages(web[1]).items():
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
            for what, value in _ld_dates(json.loads(block)):
                assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(Z|[+-]\d\d:\d\d)", value), (name, what, value)
                assert datetime.fromisoformat(value) <= datetime.now().astimezone(), (name, what, value)
                found.append((name, what))
    homes = ["index.html", *(f"{x[0]}/index.html" for x in web[0].LANGS if x[0] != "en")]
    assert len(homes) == 12 and sorted(found) == sorted((n, "VideoObject.uploadDate") for n in homes)


def test_the_app_links_to_the_new_address_and_signs_in_at_the_old_one():
    from sharkyclips import assist, official

    assert official.RELAY == OLD_URL + "connect/instagram.html"  # registered at Meta
    assert OLD_URL + "connect/instagram.html" in (ROOT / "relay" / "worker.js").read_text(encoding="utf-8")
    assert assist.store_manifest("1.2.3", "edge")["homepage_url"] == WEB_URL
    for f in (ROOT / "frontend" / "src").rglob("*.ts*"):
        assert "github.io/sharkyclips-site" not in f.read_text(encoding="utf-8"), f
    import json

    forms = json.loads((ROOT / "docs" / "platform-approval" / "form-fields.json").read_text(encoding="utf-8"))
    assert forms["tiktok"]["website_url" if "website_url" in forms["tiktok"] else "app"] and OLD_URL in json.dumps(forms["tiktok"])
    assert WEB_URL not in json.dumps([forms["tiktok"], forms["meta"]]) and forms["google"]["home_url"] == WEB_URL
    assert forms["google"]["privacy_url"].startswith(WEB_URL + "privacy.html")


def test_sharkyclips_com_puts_the_mail_first_in_every_language(site, web):
    """After 1.2.138: the e-mail above GitHub, the privacy text says what we get, nothing says the opposite. The old address stays as it is."""
    import html as H
    import json

    old, new = site[1], web[1]
    words = json.loads((SITEGEN / "mail.json").read_text(encoding="utf-8"))
    langs = list(site[0].load_texts())
    assert sorted(words) == sorted(langs) and len(langs) == 12 and len({tuple(w) for w in words.values()}) == 1
    for lang in langs:
        at = "" if lang == "en" else lang
        mail = "destek@sharkyclips.com" if lang == "tr" else "support@sharkyclips.com"
        w = words[lang]
        contact = (new / at / "contact.html").read_text(encoding="utf-8")
        main = contact[contact.index("<main"):contact.index("</main>")]
        assert f'href="mailto:{mail}"' in main and f">{mail}</a>" in main and H.escape(w["lead"]) in main, lang
        assert main.index("mailto:") < main.index('id="github"') < main.index("issues/new?template=bug_report.yml"), lang
        assert "security/advisories/new" in main and "sharkyclips-site/issues" not in main, lang
        privacy = (new / at / "privacy.html").read_text(encoding="utf-8")
        text = H.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", privacy)))
        for said in ('"Send feedback" (in Settings and in error messages) opens a GitHub page', "never receive any of it", "or any other data. It is not",
                     *([w["old"]] if lang != "en" else [])):
            assert said not in text.replace(H.unescape(w["new"]), ""), (lang, said)  # (the Turkish new sentence ends like the old one)
        assert 'id="contact"' in privacy and "Cloudflare (Email Routing)" in text and "Gmail (Google)" in text, lang
        if lang != "en":  # in the reader's language too, above the binding English text
            assert H.unescape(w["new"]) in text and privacy.index(site[0].esc(w["priv_h"])) < privacy.index('<div lang="en">'), lang
            assert w["priv"].count("<li>") == 5 and "Cloudflare" in w["priv"] and "Gmail" in w["priv"], lang
        faq = (new / at / "faq.html").read_text(encoding="utf-8")
        assert faq.count(f"mailto:{mail}") >= 2 and "{" not in re.sub(r"<(script|style)\b.*?</\1>", "", main, flags=re.S), lang
        assert f"mailto:{'support@sharkyclips.com'}" in (new / at / "terms.html").read_text(encoding="utf-8"), lang
    for page in old.rglob("*.html"):
        assert "@sharkyclips.com" not in page.read_text(encoding="utf-8"), page


def test_the_app_and_the_site_use_the_same_addresses(web):
    ts = (ROOT / "frontend" / "src" / "feedback.ts").read_text(encoding="utf-8")
    assert {web[0].support_mail(x) for x in ("tr", "en", "ja")} == set(re.findall(r"[a-z]+@sharkyclips\.com", ts))


# ---- after 1.2.138: the long video and the video from photos on sharkyclips.com, its own comparison, nothing that is not out yet


def test_the_new_home_page_shows_the_long_video_and_the_video_from_photos(site, web):
    import json

    mod, out = web
    words = json.loads((SITEGEN / "web.json").read_text(encoding="utf-8"))
    assert sorted(words) == sorted(mod.CODES)

    def shape(x):
        return {k: shape(v) for k, v in x.items()} if isinstance(x, dict) else len(x) if isinstance(x, list) else str
    assert len({json.dumps(shape(w), default=str, sort_keys=True) for w in words.values()}) == 1
    for name in ("long", "photos"):
        for w in (640, 1280):
            assert (out / "img" / "shots" / f"{name}-{w}.webp").is_file()
    for code, w in words.items():
        at = out / ("" if code == "en" else code)
        home = (at / "index.html").read_text(encoding="utf-8")
        assert home.index('id="about"') < home.index('id="more"') < home.index('id="results"'), code
        part = home[home.index('id="more"'):]
        part = part[:part.index("</section>")]
        for k in ("long", "photo"):
            assert all(mod.esc(x) in part for x in (w[k]["h"], w[k]["p"], w[k]["alt"])), (code, k)
        features = (at / "features.html").read_text(encoding="utf-8")
        assert 'id="long-video"' in features and 'id="slideshow"' in features and 'id="lowend"' in features, code
        if code != "en":
            assert not {w["lead"], w["long"]["p"], w["photo"]["p"], *w["compare"].values()} & {
                words["en"]["lead"], words["en"]["long"]["p"], words["en"]["photo"]["p"], *words["en"]["compare"].values()}, code
    for page in site[1].rglob("*.html"):
        assert "img/shots/photos" not in page.read_text(encoding="utf-8"), page


def test_texts_of_the_next_version_wait_for_it(web, tmp_path, monkeypatch):
    """What is written for a version that is not out yet stands on no page; with that VERSION it is there by itself."""
    import json

    words = json.loads((SITEGEN / "web.json").read_text(encoding="utf-8"))
    mod = _load("sitegen_build_next", SITEGEN / "build.py")
    waits = {(code, v, x) for code, w in words.items() for part in (w["long"]["next"], w["photo"].get("next", {}), w["mail_next"]) for v, x in part.items()}
    assert len(waits) >= 24
    changelog = tmp_path / "repo" / "CHANGELOG.md"
    for now in ("1.2.138", "1.2.139"):
        out = tmp_path / now
        monkeypatch.setattr(mod, "VERSION", now)
        mod.use_site("web", out)
        pages = {}
        if now == "1.2.139":  # the policy takes that release's date from the changelog
            changelog.parent.mkdir()
            changelog.write_text("## [1.2.139] - 2027-01-09\n", encoding="utf-8")
            monkeypatch.setattr(mod, "REPO", changelog.parent)
        texts = mod.load_texts()
        for code in mod.CODES:
            pages[code] = mod.page_index(code, texts) + mod.page_contact(code, texts) + mod.page_features(code, texts)
        for code, v, x in waits:
            assert (mod.esc(x) in pages[code]) == (v == now), (now, code, x)
        policy = mod.legal_text("privacy")
        assert ("opens as an e-mail in your own mail program" in policy) == (now == "1.2.139")
        assert ("Last updated 9 January 2027" if now == "1.2.139" else "Last updated 2 January 2027") in policy


def test_the_comparison_on_the_new_address_was_read_again(site, web):
    mod, out = web
    home = (out / "index.html").read_text(encoding="utf-8")
    table = home[home.index('id="compare"'):home.index("</section>", home.index('id="compare"'))]
    assert "2 January 2027" in table and "28 November 2026" not in table and table.count("<tr>") == 1 + 9
    assert "Free plan; Premium from $24.99" in table and "From the Starter plan ($15 a month)" in table and "60 credits" in table
    for u in mod.WEB_COMPARE_SOURCES:
        assert u.startswith(("https://eklipse.gg/", "https://www.opus.pro/", "https://help.opus.pro/", "https://streamladder.com/",
                             "https://www.streamladder.com/")) and f'href="{u}"' in table
    assert "2 January 2027" not in (site[1] / "index.html").read_text(encoding="utf-8")  # the old address keeps its table
