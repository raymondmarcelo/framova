STREAM CLIPPER FOR WINDOWS
==========================

Install (once, about 10-20 minutes, needs internet):
  1. Unzip this folder somewhere permanent, e.g. Documents\stream-clipper
     (not inside Downloads if you clean that, and not a OneDrive-synced folder).
  2. Double-click "Install Stream Clipper.bat".
     If Windows shows "Windows protected your PC": More info > Run anyway
     (it's a plain text script - you can open it in Notepad and read every step).
  3. Answer the two questions: "No game music" (y/n) and, if missing, Claude Code (y/n).

Open:
  "Stream Clipper" on your Desktop or in the Start menu. It runs in the background (no window)
  and opens http://localhost:8765. The dashboard shows the version and a Restart button for updates.

Claude:
  Settings > Connect Claude signs Claude Code in (once). You sign in yourself in your browser.

What gets installed and from where (official sources only):
  - uv (Astral) and ffmpeg (Gyan.FFmpeg): via winget, Microsoft's package manager
  - Python 3.13 + packages: inside this folder (.venv), exact versions in windows\requirements-win.txt
  - PyTorch + Demucs: only if you said yes to "No game music"
  - AI models (Whisper, Demucs): from their official Hugging Face pages, checksum-checked
  Nothing else on the computer is changed. To remove: delete this folder and the two shortcuts.

Logs (if something goes wrong): workspace\logs\app.log
Health check: open a terminal in this folder and run   .venv\Scripts\python clipper.py check

Note: emoji pictures are not included; without them Windows leaves emoji out.
