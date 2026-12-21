---
name: new-style
description: Create a new Stream Clipper editing style (or rebuild one) the way this project keeps them - its own folder in sclip/styles/<style>/ with its look, picking rule, effect/sound/overlay/music lists, recipe.md for Claude and refs/, registered in sclip/styles/__init__.py, with the fixed layout rule (facecam found = cam on top + gameplay below for the whole clip, no facecam = the clip on its own) and tests. Use whenever the user wants a new style, "a style like this clip", to copy a reference Short into a style, or to add/remove a style.
---

# New editing style

A style decides the WHOLE look of a clip. Each one lives in its own folder and only plays what it lists: an effect,
sound, overlay or song added for one style must never show up in another. The engine (render, motion, captions, editor) is shared.

The pickable styles are `wholesome` and `deagzzz` (`sclip/styles/<id>/`) - copy one as the template (a style with the freeze ending sets `LOOK["ending_look"]`, see `sclip/ending.py`). `legacy/` holds
old looks that only render old clips; never add a new style there.

## 1. Ask / gather first

- The reference Short(s) the user wants copied (link or file). The style is copied from them 1:1 - measure frames,
  don't eyeball (canvas size, cam/game split in px, divider px + colour, caption font/size/colours/position, timing).
- What moments it is for (the picking rule) and how long the clips are (min-max s).
- Which effects, sounds, overlays and music it may use. Anything not listed stays OFF.
- Keep the user's standing rules: no emoji stickers from the AI except the ending heart, no synthesized sounds (only
  files in `assets/sfx`, `assets/overlays`, `assets/music`), no yellow/lime UI accent.

## 2. The layout rule (every new style, unless the user says otherwise)

The user wants the layout decided ONCE from what Claude SEES and never changed inside a clip:

- Claude finds a facecam AND gameplay -> **facecam on top, gameplay below, for the whole clip** (layout `stack`,
  one `split` shot, no cam/game shot switches, no zoom changes).
- Claude finds NO facecam -> **the clip on its own**: one full picture, no cam panel (never a panel guessed from a
  face inside the game).
- Camera only (no gameplay) -> one full picture of the camera, never the cam twice.
- Claude couldn't look (usage limit, AI off) -> the facecam remembered for that stream (`regions.recall`), else the
  face analysis decides, with a QC warning if no cam was found.
- The user's own pick in the editor's Layout menu always wins.

How to get it:
- `LOOK["fixed_layout"] = True` - read by `render.choose_layout` (the decision above), the render's `cam_vis`, the
  QC warning, and `server` -> editor preview (`spec.fixed_layout` in app.js: no shot switches in the preview).
- `shape()` forces ONE split shot over the whole clip. Wholesome's is `ending.body_plan`; a style without an ending:

  ```python
  def shape(pl, start, end, **_):
      return dict(pl or {}, shots=[{"from": 0.0, "to": round(end - start, 4), "layout": "split", "zoom": 1.0}])
  ```
- `NOTE` and `recipe.md` tell Claude: "ONE fixed split shot for the whole clip, zoom 1, never switch to game or cam;
  camera-only footage stays one full picture."
- Tests: `tests/test_layout.py` checks the rule for wholesome - add the new style to it.

## 3. The folder: `sclip/styles/<id>/`

`__init__.py` (copy wholesome's, then change every value; comments say what each is):

| name | what |
|---|---|
| `LOOK` | `label`, `ref`, `desc` (shown in the picker), `canvas` (w, h), `cam_frac`, `cam_pos` top/bottom, `divider` {color, px} or None, `caption` {font (family, weight) in `styles.FONTS`, size px on a 1080-wide frame, case, color, emph, stroke, words per page, y seam/low, keywords, anim, fx [...]}, `hook`, `effects`, `beats`, `fixed_layout`, optional `no_zoom`, `music`, `still_end`, `ending`, `film` |
| `PICK` | (what moments the clip finder looks for, (min s, max s)) |
| `FAVOURITES` | True = the user's favourite Shorts (`assets/clip_refs/refs.json`, add the id to a ref's `styles`) guide picking |
| `EFFECTS` | what it can play at all (Claude's plan, the editor's + menu, the render) - names from `sclip/styles/effects.py` |
| `CLAUDE` | the part of EFFECTS Claude is told about and may write (subset of EFFECTS) |
| `TEXT` | animated text: `fonts` (`motion.FONTS`), `in` / `out` / `loop` (`motion.INS/OUTS/LOOPS`; first = fallback). Loops are `("none",)` unless the user asks (`"wave"` is ready) |
| `SOUNDS` / `OVERLAYS` / `MUSIC` | names of the user's files in assets/sfx, assets/overlays, assets/music (`"*"` = any song) |
| `SHEETS` | [(refs/<file>, label)] reference sheets for the one-message edit |
| `NOTE` | extra paragraph for the one-message edit (the skill reads recipe.md instead) |
| `shape()` | the style's own touch on Claude's plan (section 2) |

Also in the folder:
- `recipe.md` - what Claude is told for THIS style only: the reference frame by frame, which effect at which kind of
  moment, the layout rule. `recipe.<effect>.md` is added only while that effect is on CLAUDE.
- `refs/` - the reference frames (`<id>.jpg`, `<id>_overview.jpg` 1 fps, `<id>_burstN_<t>s.jpg` 10 fps around each
  effect, `*_halfsec_N.jpg`). File names must not clash with another style's refs.

## 4. Register it

- `sclip/styles/__init__.py`: import it, add to `KITS` and `STYLES`. The first entry of `KITS` is the default style.
- Places that still name a style by hand - decide for each whether the new style does the same as wholesome
  (better: turn the check into a LOOK key, like `fixed_layout`):
  - `sclip/render.py`: auto-cut pacing (`style_id == "wholesome"` -> gentle 20 %, else tight jump cuts), Claude's
    accent marks drawn in the style highlight, `wholesome.VERSION`, `PREVIEW_TEXT` (picker preview words) and the
    preview's accent colours.
  - `app/server.py`: the wholesome ending / `body_plan` checks.
  - `app/static/app.js`: `claudeAccent` style check.
- A new effect: draw it in the engine, describe it in `sclip/styles/effects.py`, then add it to ONE style's list.

## 5. Check

- `.venv/Scripts/python.exe -m unittest discover -s tests` (Mac: `.venv/bin/python`) - `test_style_kits.py` checks
  every style has its folder, recipe, refs and real list names; add the new style to `test_layout.py`.
- Render one test clip from a 30-60 min timeframe (`clipper.py make --link URL --window 1:00:00-1:30:00`, in the
  background, read the log) with a facecam stream AND one without a facecam: check the layout lines in the log
  ("Claude found no facecam, so the clip plays on its own") and compare frames with the reference.
- Bump `APP_VERSION` in `app/static/app.js`.
