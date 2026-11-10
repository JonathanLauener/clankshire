#!/usr/bin/env bash
# render1.sh <page relative to drafts/> <out.png> [query]
# 1920x1080 at device scale 1 (1 CSS px = 1 monitor px), for pixel-art drafts that must stay crisp.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
chromium --headless=new --disable-gpu --hide-scrollbars --allow-file-access-from-files \
  --force-device-scale-factor=1 --window-size=1920,1080 --virtual-time-budget=8000 \
  --screenshot="$2" "file://$here/$1${3:+?$3}" 2>/dev/null >/dev/null
echo "$2"
