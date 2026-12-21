"""The editor's live text-preset sheets drawn on every core (server.preset_sheet).

A preset's animation is ~50 frames of pack.text_frame at ~0.45 s each. On threads Python's lock held them to ~2x
(54 frames: 12 s on 6 threads, 39 s while a background export ran - the preview showed only the still frame).
Here each frame is drawn in its own process and shrunk there to the caption preview's pixels for all four parities.
The shrink is an exact k x k block average (INTER_AREA at 1/k), so a frame shrunk on its own k-pixel grid gives the
same pixels as the whole sheet shrunk at once: the blocks are the same, the zeros around it stay zero.
"""
import numpy as np

_READY = False


def _setup():
    global _READY
    if not _READY:
        import cv2
        cv2.setNumThreads(1)   # one frame per process: OpenCV's own threads only fight the other workers
        _READY = True


def frame_cells(look, text, lt, dur, size, W, color, rot, k):
    """One frame -> ((w, h), {(qx, qy): (ax, ay, uint8 cell)}): the frame on the canvas grid whose lines sit where
    (q + x) % k == 0, corner (ax, ay) from the centre pixel, shrunk by k and turned to 8 bits like the sheet."""
    import cv2
    from sclip import pack
    _setup()
    f = pack.turn(pack.text_frame(look, text, lt, dur, size, W, color), rot)
    h, w = f.shape[:2]
    ox, oy = -w // 2, -h // 2   # paste: corner = centre pixel - size / 2 (frames are even-sized)
    cells = {}
    for qx in (0, 1):
        for qy in (0, 1):
            ax, ay = ox - (qx + ox) % k, oy - (qy + oy) % k
            bx, by = ox + w, oy + h
            bx += (-(qx + bx)) % k
            by += (-(qy + by)) % k
            big = np.zeros((by - ay, bx - ax, 4), np.float32)
            big[oy - ay:oy - ay + h, ox - ax:ox - ax + w] = f
            np.minimum(big[..., :3], 1.0, out=big[..., :3])   # paste clips a glow past white per canvas pixel
            small = cv2.resize(big, ((bx - ax) // k, (by - ay) // k), interpolation=cv2.INTER_AREA)
            cells[(qx, qy)] = (ax, ay, np.clip(small * 255 + 0.5, 0, 255).astype(np.uint8))
    return (w, h), cells
