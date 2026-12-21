#!/bin/sh
# Renders the Framova hero showcase image (landing/hero-image/index.html) to PNG at 2x.
# Needs the app running (it serves landing/ at /landingpage/, so the fonts load). Output:
#   landing/assets/hero-showcase.png      transparent background (put it on any page)
#   landing/assets/hero-showcase-sky.png  on the sage sky (preview / social)
cd "$(dirname "$0")/../.." || exit 1
CHROME="${CHROME:-/c/Program Files/Google/Chrome/Application/chrome.exe}"
URL="http://localhost:8765/landingpage/hero-image/index.html"
OUT="$(cd landing/assets && pwd -W 2>/dev/null || pwd)"
for v in ":hero-showcase.png" "?bg=sky:hero-showcase-sky.png"; do
  q="${v%%:*}"; f="${v#*:}"
  "$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=2 --window-size=1600,1000 \
    --default-background-color=00000000 --virtual-time-budget=4000 --screenshot="$OUT/$f" "$URL$q" 2>/dev/null
  echo "wrote landing/assets/$f"
done
