#!/bin/sh
set -e
# The platforms change often, so every start fetches the newest yt-dlp. Without network the old one stays.
timeout 120 uv pip install --quiet --no-cache --python /opt/yt-dlp/bin/python --upgrade \
    'yt-dlp[default,curl-cffi,deno]' || echo "yt-dlp update failed, keeping the installed version" >&2
echo "yt-dlp $(yt-dlp --ignore-config --version)"
exec "$@"
