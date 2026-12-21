#!/bin/bash
# Starts Framova from ~/Framova: it runs in the background (no window) and opens http://localhost:8765 in your
# browser - the same as the Windows shortcut. Starting it again while it runs = a restart (clipper.py app asks the
# old copy to hand over the port; it refuses while it is making clips, then that one is opened instead).
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT" || exit 1
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
mkdir -p workspace/logs
nohup "$ROOT/.venv/bin/python" "$ROOT/clipper.py" app >> "$ROOT/workspace/logs/app.log" 2>&1 < /dev/null &
disown 2>/dev/null
exit 0
