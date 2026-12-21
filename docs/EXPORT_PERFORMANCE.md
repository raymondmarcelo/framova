# Export performance investigation

Inspected on 2026-11-24 on the user's Windows laptop (RTX 3050 Ti Laptop GPU and Intel UHD Graphics).

## Installed CapCut evidence

The local installation is `AppData/Local/CapCut/Apps/5.6.0.2080`. Its shipped components include:

| Component | Observed metadata |
| --- | --- |
| `Qt6Core.dll` | Qt C++ framework, 6.2.2.476 |
| `avcodec-61.dll`, `avformat-61.dll` | FFmpeg codec/container libraries, 61.3.100 / 61.1.100 |
| `ttvideoeditor.dll`, `videoeditor.dll` | Native video editor libraries |
| `renderkit_windows.dll` | Additional native rendering library |
| `VEAngle/libGLESv2.dll`, `D3DCompiler_47.dll` | ANGLE and Direct3D shader components |
| `libvpl.dll` | Intel VPL dispatcher, 2.11.0.0 |

This confirms a native Qt/media/graphics stack. File presence does **not** establish which graphics path CapCut uses for a particular export, its caching algorithm, or an end-to-end performance comparison. Original application source was not available. No CapCut binaries or source were copied into Stream Clipper.

## Changes implemented in v39

- `sclip/encoding.py` shares hardware encoder detection between rendering and export. A real one-frame encode checks driver availability; detection is cached per FFmpeg executable and codec. H.264 and HEVC support NVIDIA, Intel, AMD, and Apple encoders, with software fallback.
- `sclip/exporting.py` inspects the saved media before exporting. Container-only changes, audio removal, and explicit settings equal to the existing resolution/frame rate reuse the compressed video when compatible. AAC audio is also reused when included.
- Resolution, frame-rate, bitrate, or codec changes use hardware encoding when available. A failed hardware export retries with the CPU. User cancellation does not retry.
- The main renderer retains its existing NVENC p5 / quality 19 settings. The conversion step uses NVENC p4 / quality 20, replacing its previous CPU-only x264/x265 path.
- The existing direct download of an unchanged MP4 remains available.

## Measurements

Source: the existing saved Lucia v2 clip, 46.267 seconds, 1080 x 1400, 60 fps, H.264/AAC. Sequential local measurements, one run per case, including process startup. These are export conversions of an already-rendered clip, not a CapCut benchmark or full effects renders.

| Operation | Before | After |
| --- | ---: | ---: |
| H.264, 720 px wide x 934, 30 fps, recommended bitrate | 14.426 s (x264 fast) | 6.006 s (NVENC, including initial hardware probe) |
| MOV with unchanged picture/audio | Not measured | 0.276 s (stream copy) |
| MP4 with audio removed, unchanged picture | Not measured | 0.385 s (video stream copy) |
| HEVC, 720 px wide x 934, 30 fps | Not measured | 6.870 s (NVENC) |

Encoder quality scales are not identical. The H.264 conversion outputs were 14.38 MB for x264 and 24.90 MB for NVENC. Dimensions, frame rate, and duration were preserved, and the ending was visually checked. Do not claim identical compression or file size.

A separate full effects render under cProfile took 155.98 seconds for a 46.267-second output, including about 17.7 seconds of uncached analysis. Frame cropping/upscaling, effects, and raw-frame transport still take substantial work. Threaded profiler cumulative timings overlap and should not be added. This first change does not convert the compositor into a GPU renderer or eliminate the intermediate saved render when exporting unsaved edits.

## Validation

- `python -m unittest discover -s tests -v`: 15 cases cover passthrough, changed settings, unsupported hardware, caching, failed hardware fallback, cancellation, CPU failure, missing audio, and HEVC playback tagging.
- Actual H.264 and HEVC hardware exports passed FFprobe checks for dimensions, frame rate, audio presence, and duration.
- MOV and muted MP4 video packet SHA-256 hashes exactly matched the source.
- Actual two-second fixtures covered MP3, GIF, fixed bitrate, and CPU encoding. Expected frame counts held at 15, 24, and 30 fps.
- No saved project version was overwritten during testing.

## Remaining architectural work

The major remaining bottleneck is composition before encoding. Measure it separately with wall-clock stage timers, then evaluate a GPU compositor for scaling, layers, grades, and motion while retaining an available CPU path. Preserve frame-exact caption animation, fixed-duration ending timing, and music alignment. Integrate final export settings into that render plan to avoid first creating a full-resolution intermediate for unsaved edits. Cache unchanged compositions only with keys covering source, cuts, layout, effects, captions, and output settings.
