#!/bin/bash
# Framova setup for the Mac (Framova.app opens this in Terminal the first time, and when its packages change).
# The same steps as the Windows installer (windows/install.ps1), from official sources only:
#   Homebrew (brew.sh): ffmpeg, node (YouTube's challenge solver for yt-dlp) and uv (Python installer, by Astral)
#   PyPI: the Python packages at the exact versions the Windows copy runs (mac/requirements-mac.txt + constraints-mac.txt)
#   huggingface.co (official model pages): Whisper and Demucs models
# Python and every package live in ~/Framova/.venv. It never signs in to anything and never changes security settings.
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT" || exit 1
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
export PYTHONUTF8=1

step() { echo; printf '\033[36m== %s\033[0m\n' "$1"; }
fail() { echo; printf '\033[31mSetup stopped: %s\033[0m\n' "$1"; read -r -p "Press Enter to close" _; exit 1; }
have() { command -v "$1" >/dev/null 2>&1; }
yes_no() { local a; read -r -p "$1 (y/n) " a; [[ "$a" == [yY]* ]]; }

printf '\033[32mFramova setup\033[0m\n'
echo "Folder: $ROOT"
# the packages (OpenCV, PyAV, PyTorch at these versions) are built for Apple-silicon Macs on macOS 14 or newer
[ "$(uname -m)" = "arm64" ] || fail "Framova needs a Mac with Apple silicon (M1 or newer)."
[ "$(sw_vers -productVersion | cut -d. -f1)" -ge 14 ] 2>/dev/null || fail "Framova needs macOS 14 (Sonoma) or newer."

step "1/6  Homebrew"
if ! have brew; then
  echo "Homebrew isn't installed. Framova uses it for ffmpeg (video), node and uv."
  if yes_no "Install Homebrew now with its official installer (brew.sh)? It asks for your Mac password."; then
    /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
  fi
  for b in /opt/homebrew/bin/brew /usr/local/bin/brew; do [ -x "$b" ] && eval "$("$b" shellenv)"; done
fi
have brew || fail "Homebrew is needed. Install it from brew.sh, then open Framova again."

step "2/6  ffmpeg, node and uv"
have ffmpeg || brew install ffmpeg
have node || have deno || brew install node
have uv || brew install uv
have ffmpeg || fail "ffmpeg did not install (see the messages above)."
have uv || fail "uv did not install (see the messages above)."

step "3/6  Python 3.13 and the app's packages (in .venv)"
PY=3.13.18   # the Windows copy's Python
uv python install $PY || { PY=3.13; uv python install $PY; } || fail "Python 3.13 did not install."
[ -x .venv/bin/python ] || uv venv .venv --python $PY || fail "the Python folder (.venv) could not be made."
uv pip install --python .venv/bin/python -r mac/requirements-mac.txt -c mac/constraints-mac.txt || fail "the Python packages did not install (see the messages above)."

step "4/6  'No game music' (PyTorch + Demucs, about 1 GB) - the Windows copy has it"
if .venv/bin/python -c "import torch, demucs" >/dev/null 2>&1; then
  echo "Already installed."
elif yes_no "Install it?"; then
  uv pip install --python .venv/bin/python -r mac/requirements-music-mac.txt -c mac/constraints-mac.txt \
    || echo "It didn't install (see the messages above). Everything else works without it."
fi

step "5/6  The AI models (Whisper, and Demucs if installed; about 2 GB, once)"
.venv/bin/python clipper.py models || printf '\033[33mSome models did not download now - they will on first use.\033[0m\n'

step "6/6  Claude Code and a health check"
if ! have claude; then
  echo "Claude Code isn't installed. It picks and edits the clips."
  if yes_no "Install it now with Anthropic's official installer (claude.ai/install.sh)?"; then
    curl -fsSL https://claude.ai/install.sh | bash
    export PATH="$HOME/.local/bin:$PATH"
  fi
fi
if have claude; then echo "Claude Code found. Sign in once in Framova: Settings > Connect Claude."
else printf '\033[33mWithout Claude Code, clips are picked by loudness and chat only. Install it later from claude.com/claude-code.\033[0m\n'; fi
.venv/bin/python clipper.py check

cat mac/requirements-mac.txt mac/constraints-mac.txt > .venv/.framova-packages
echo
printf '\033[32mDone! Framova is opening in your browser (http://localhost:8765).\033[0m\n'
echo "Next time just open Framova from Applications. You can close this window."
/bin/bash mac/start.sh
