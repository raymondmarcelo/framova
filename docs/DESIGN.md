# Stream Clipper design system

Based on the Linear style reference the user chose (styles.refero.design, "midnight precision instrument").
Layout and workflow follow OpusClip (dashboard input card, clip grid/list, transcript editor). Own name and logo.

## Principles
- Near-black canvas; elevation from surface steps and hairline borders, not shadows.
- One accent per view: white `#ffffff` (`--accent`: the primary button, the active state). Everything else greyscale.
  NO yellow/lime accent: the user removed the old acid lime `#e4f222` ("i hate it"); don't bring it back.
- Virality scores use the accent too (they are the thing to look at), grades use accent/grey.
- Weights 400 / 510 / 590 only. No bold 700. Tight tracking on large type.
- Radii: 6px (buttons, inputs), 12px (cards), pill (chips). Nothing larger.
- Compact density: 8 / 12 / 24 spacing ladder.

## Tokens
| Token | Value | Use |
|---|---|---|
| void | #08090a | page canvas |
| carbon | #0f1011 | cards, sidebar |
| obsidian | #161718 | raised panels, inputs inside cards |
| graphite | #23252a | hairline borders, ghost buttons |
| smoke | #383b3f | stronger separators |
| ash | #62666d | muted text, inactive icons |
| fog | #8a8f98 | tertiary text, placeholders |
| mist | #d0d6e0 | body text, button text |
| paper | #ffffff | headings |
| accent | #ffffff | the one primary action, scores (was lime #e4f222, removed) |
| green | #27a644 | PASS |
| coral | #eb5757 | FAIL, destructive |
| amber | #f2c94c | WARN |
| violet | #6366f1 | tags |

Type: Inter (system fallback `-apple-system`), mono `ui-monospace` for timestamps and keys.
Scale: 12 label, 13 caption, 14 UI, 16 body, 20 emphasis, 24 heading, 32/48 display (510, -0.022em).

## Home workspace
- Keep the layout the user reaffirmed in their screenshot: a compact link card with tabs above it, quick-action
  pills below, and a wide frosted Recent projects panel with a thumbnail grid. Do not replace the grid with a narrow list.
- The Wafer video guides the typography and sage sky; clouds stay at the bottom and rise at the corners.
- No marketing headline or introductory subtitle above the creation card (the user explicitly removed them).
- Use the bundled Inter Variable font (`app/static/fonts`, with its OFL license); do not rely on Windows/macOS fallbacks.
- Home search filters actual projects. Upload, link setup, live hunt, editor access, project menus and processing ETA stay functional.
- Scope the home layout to `.home-page`; project, setup and editor pages keep their existing dark surfaces.
