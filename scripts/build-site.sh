#!/bin/sh
# Put the project page together: website/ plus logo, icons and fonts of the app, so neither exists twice.
# Usage: scripts/build-site.sh <target folder>
set -eu
cd "$(dirname "$0")/.."
target=${1:?target folder is missing}
mkdir -p "$target"
cp -R website/. "$target/"
cp -R src/clipleser/static/logo.svg src/clipleser/static/fonts.css src/clipleser/static/fonts "$target/"
cp src/clipleser/static/favicon.svg src/clipleser/static/favicon-32.png src/clipleser/static/apple-touch-icon.png "$target/"
cp .github/social-preview.png "$target/bilder/vorschau.png"
