Framova for Mac
===============

The same app as on your Windows PC (same code, same versions), with your songs, sound effects, overlays, media
and settings already in it. It runs in the background and opens http://localhost:8765 in your browser.
Needs a Mac with Apple silicon (M1 or newer) and macOS 14 Sonoma or newer.

1. Drag Framova.app into Applications.

2. Open it. The Mac says it can't check apps that aren't from the App Store, because this one is your own and isn't
   signed by Apple. Allow it once:
     System Settings > Privacy & Security > scroll down > "Framova was blocked" > Open Anyway (then Open).
   (Or in Terminal: xattr -dr com.apple.quarantine /Applications/Framova.app)

3. The first time, a Terminal window sets everything up (about 10-20 minutes, once):
     Homebrew (asks for your Mac password if it isn't installed yet), ffmpeg, node, uv,
     Python 3.13 + the app's packages, "No game music" (y/n), the Whisper models, Claude Code (y/n).
   When it says Done, Framova opens in your browser. Close the Terminal window.

4. In Framova: Settings > Connect Claude, and sign in once.

After that, just open Framova from Applications or the Dock.

Where things are
  ~/Framova               the app (its code is refreshed from Framova.app every time you open it)
  ~/Framova/assets        the songs (music), sounds (sfx) and overlays - part of the app
  ~/Framova/workspace     your projects, uploaded media, settings
  ~/Framova/workspace/logs/app.log   what the app is doing

Your projects from the PC
  They are not in the app (several GB). To bring them: copy these folders from the PC's
  stream-clipper\workspace into ~/Framova/workspace on the Mac (with Framova closed):  runs  and  sources

A newer version: replace Framova.app with the new one and open it. Your workspace and Python stay.
Uninstall: delete Framova.app and the ~/Framova folder.
