#!/usr/bin/env bash
# Renders scripts/og/og.html to app/opengraph-image.png (the WhatsApp/Instagram share preview).
# Needs Google Chrome, and a connection for the fonts. Run from the landing folder: ./scripts/make-og.sh
set -euo pipefail
cd "$(dirname "$0")/.."
CHROME="${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
"$CHROME" --headless=new --disable-gpu --hide-scrollbars --window-size=1200,630 --virtual-time-budget=10000 \
  --screenshot="$PWD/app/opengraph-image.png" "file://$PWD/scripts/og/og.html" 2>/dev/null
echo "Wrote app/opengraph-image.png"
