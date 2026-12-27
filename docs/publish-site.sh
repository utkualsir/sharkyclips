#!/usr/bin/env bash
# Publish the website to its public repos (GitHub Pages):
#   bash docs/publish-site.sh "commit message"         docs/site -> sharkyclips-site -> https://utkualsir.github.io/sharkyclips-site/
#   bash docs/publish-site.sh --web "commit message"   built here -> sharkyclips-web -> https://sharkyclips.com/
# The public repos hold only static files (no source code). Both addresses stay: TikTok, Meta's sign-in page and
# the proof files are bound to the old one, so it never gets a custom domain or a redirect.
# Commits use the GitHub no-reply address so no personal email lands in the public history.
#
# 1.2.78: after every release the installer workflow attaches both websites as zips (built with the
# release's real sizes and checksums) and the site repos' own workflow (.github/, copied below)
# puts them live within the hour. This script is for changes between releases
# (and for updating that workflow).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
site=old
if [ "${1:-}" = "--web" ]; then site=web; shift; fi
msg="${1:-Update website}"
py="${PYTHON:-python}"
field() { "$py" -c "import json,sys; print(json.load(open(sys.argv[1], encoding='utf-8'))[sys.argv[2]][sys.argv[3]])" "$here/sitegen/sites.json" "$site" "$1" | tr -d '\r'; }
repo="$(field repo)"
url="$(field url)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
built="$here/site"
if [ "$site" = web ]; then  # never committed in the app repo: built now, with the newest release's real sizes and checksums
  built="$tmp/built"
  cp "$here/sitegen/stats.json" "$tmp/stats.json"
  "$py" "$here/sitegen/build.py" --site web --out "$built" --stats --require-release --stats-file "$tmp/stats.json"
  "$py" "$here/sitegen/check_release.py" --site "$built"
fi
gh repo clone "$repo" "$tmp/site" -- -q
find "$tmp/site" -mindepth 1 -maxdepth 1 ! -name .git ! -name README.md ! -name status.json -exec rm -rf {} +
cp -r "$built/." "$tmp/site/"
touch "$tmp/site/.nojekyll"
# the site repo's own workflow that puts each release's website live (1.2.78)
mkdir -p "$tmp/site/.github/workflows"
cp "$here/sitegen/site-repo/update.yml" "$tmp/site/.github/workflows/update.yml"
cp "$here/sitegen/site-repo/update_from_release.py" "$here/sitegen/check_release.py" "$tmp/site/.github/"
if [ "$site" = web ]; then  # its custom domain, and which of the two sites this repo is
  printf '%s\n' "$url" | sed 's#^https://##; s#/$##' > "$tmp/site/CNAME"
  # 1.2.136: may new people connect YouTube? Changed by hand in the site repo (full | open | verified): what stands there stays
  [ -f "$tmp/site/status.json" ] || cp "$here/sitegen/site-repo/status.json" "$tmp/site/status.json"
  printf '{"url": "%s", "zip": "%s"}\n' "$url" "$(field zip)" > "$tmp/site/.github/site.json"
fi
cd "$tmp/site"
git config user.name utkualsir
git config user.email "$(gh api user -q .id)+utkualsir@users.noreply.github.com"
git add -A
if git diff --cached --quiet; then echo "Website already up to date."; exit 0; fi
git commit -q -m "$msg"
git push -q origin HEAD:main
echo "Pushed. GitHub Pages updates in about a minute: $url"
