# Framova

Paste a link to a long stream and get short, captioned vertical clips back. It runs on your own computer.

![Framova: paste a link, get clips](landing/assets/hero-showcase-sky.png)

Built with Python, FFmpeg, OpenCV and faster-whisper, with a plain JavaScript editor in the browser.

## How it works

1. **Listen.** Downloads only the audio and turns speech into text with word timings, on your computer.
2. **Find moments.** Scores every second by loudness, chat speed and hype words.
3. **Pick.** An AI tool you choose (Claude Code, Codex, Gemini, Ollama or your own command) picks the clips and writes the hook, title and hashtags. With AI off, the highest scores win.
4. **Render.** Downloads only the chosen moments, finds the streamer's face, puts the camera above the game, then adds captions, effects and sound.
5. **Check.** Marks each clip pass, warn or fail for problems such as silence, black frames or a missing face.
6. **Edit.** Trim, restyle and re-export in the browser. Nothing is posted for you.

## Run it on a Mac

Needs Apple silicon, macOS 14 or newer, Python 3.13, FFmpeg and Node.

```bash
python3.13 -m venv .venv
.venv/bin/pip install -r mac/requirements-mac.txt -c mac/constraints-mac.txt
.venv/bin/python clipper.py models
.venv/bin/python clipper.py app
```

It opens at http://localhost:8765. For Windows, see [README-WINDOWS.txt](README-WINDOWS.txt).

## Tests

```bash
.venv/bin/python -m unittest tests/test_*.py
```

The GPU tests are skipped on a computer without a supported graphics card.

## Not included

- **Music.** Add your own songs to `workspace/music/`. The styles look for the song names listed in `sclip/styles/`.
- **Emoji pictures.** On a Mac, the built-in emoji font is used instead.

Only clip streamers who allow it, credit them, and take a clip down if they ask. The sample clips and images belong to their creators.
