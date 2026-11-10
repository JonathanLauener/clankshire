#!/usr/bin/env bash
# render.sh <page relative to drafts/> <out.png> [query]
# 1536x864 logical @1.25 = the real 1920x1080 monitors (same as the Omarchy theme drafts)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
chromium --headless=new --disable-gpu --hide-scrollbars --allow-file-access-from-files \
  --force-device-scale-factor=1.25 --window-size=1536,864 --virtual-time-budget=4000 \
  --screenshot="$2" "file://$here/$1${3:+?$3}" 2>/dev/null >/dev/null
echo "$2"
