/*
 * Home page sky (Stream Clipper) - the user's pixel clouds (assets/clouds) over a sage sky
 * ------------------------------------------------------------------
 * Your pixel-art clouds, recoloured warm cream, banking up from the bottom
 * of a muted sage sky. The banks rise at the corners, leaving the workspace
 * clear, and drift slowly at different speeds.
 * No dependencies; the 8 cloud sprites are embedded below (PNGs in /clouds).
 *
 *   <canvas id="sky"></canvas>
 *   <script src="cloud-background.js"></script>
 *   <script>CloudBackground.mount(document.getElementById('sky'));</script>
 *
 * Options (all optional):
 *   pixel    number | 'auto' – size of one art pixel in the front layer (CSS px)
 *   speed    number          – drift multiplier (0 = still)
 *   original boolean         – true keeps the clouds' original white/grey colours
 *   seed     number          – different seed = different arrangement
 *
 * Respects prefers-reduced-motion (clouds stay still).
 */
(function (global) {
  'use strict';

  const SPRITES = [
    'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAC0AAAAZCAYAAACl8achAAABfUlEQVR4nM2XvY6DMBCEAaVwiShTRpRX8v5PcGVKK2XKiNJdTuZwtCy7y/ovyUhRwGD783hsoG3eIOfcE5cZY9rU9pIrxsI65zbXjDHwuP04tATLga/nKp5TU0kSLHUPHoCkrnlDfkvXLQ69dl61ThfdeiWXY1QjHkn1zCczXQrsa6ADOLHVvWZJE7GsLQ93cL3fl/9xGA7rGgReZSFiwHC+urOBtY8H10ZDwcGy4LbkuPgEOpoqzh0PrXFbMxPUU5J1GjsJf0figC0zA1S51M8OGk4N9ZIDFw3slOoYl43DsLuXO5a0sZ6D1YjrkHLdEoOhyn/OZzIiy8k8z0/KQQ0chArXNHm2TO5xG1S2Tx4Yw1KuhUbCFOcuNK08F94eOwkwHFNuStJmM0ZwJ1seLtg5zeLIcdtGDiqkwKei7/t2ycnv7Vbl7UyzCGHksCgjp8vlH5oC9xep8hSNDFSqVN9kErgfXOzAJsYQjVEbp3OlBZ9WsBwV/RrnnCutP5E9LGD+yPidAAAAAElFTkSuQmCC',
    'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAADMAAAAPCAYAAABJGff8AAABNElEQVR4nMVVyw2DMAzFVQ8+IkZAjMD+E3QExAiIY25URrXkunacUGif1CqY5H2cAND8CSmlTdcQEb7hhF+Ka46UkuQ6zMuAUgNSWIqXCHscFmp4NeAbE1pYd57qNUEkL54ZpsSEPBpi3ce9miByLVYGgijItCzN0HV7ncYEumbBWqMWpEauURiEu1tFbZBDEKRoFESblM3QvJEHRNybnAt0o791XTf68diaSAasIJ4hqy5DyGB6VyaxlsesZ71VzZ3xgkTwAmmTXLOOlTXHg7dD8JjnPUCuO4ycAX2Ezpg3GHP0s0Q71rYtvIUphSWgg3tGa+cNQWA5f+x7yL4dvKAlD/BVjZkczTAMoXbnrsBQ2Lyij5IViDqRC2rdp5rHV4rxxWGh6gvLJiJTOUGLT687yvsEN6z2GV39KlwAAAAASUVORK5CYII=',
    'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACgAAAASCAYAAAApH5ymAAABHklEQVR4nL1VOw7CMAxNEEPmHAH1CNz/BIyMVceOVUdvRQkycl07v4Y+CUHCi/387KbW/BEAsPE955ytiVFFbhEHAL895xx+F+e9XSWOriVnLxUoiZNElgi9m46AQmdQJLb8khkEIk5zj4MK1OayS4vh264oTBM3LsthTfma+9UtxkChYqgYdkkkiRndpLHxv4OtWtKUICCuBRGD91mRGodfRTsH13UVrwdaHVYb8J5n0xs0vjiDgSC1gs1L/Aze75zg65Z2Y3yERddSh8+0rCUu8p6PhxUFIimXdGwohIOf4Tz7mqaNkmur5KD8VBtLEZ8UKrKlyhqEtuXyBQ7+Fm/vXIAeiQMkPueor7pUMh7EZM6l+DkUHaRJzyRrwQfnIu0M/Z9JEgAAAABJRU5ErkJggg==',
    'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAC0AAAAZCAYAAACl8achAAABNklEQVR4nM2XwQ2DMAxFMeKQMyOgjtD9J2CEqCNUHHNrRVVLVsCxHWy1/0gc5/nHCQBDp0opL24spQRDoOAKbCnlMJ5SCoefeoDPYEnMAd5boycwN+dn0BJw7SzGRoCPmiBpYa4VLLviCm1pi8g+pgINtNYxhG4dxuRwo4gJtm0z9STX23TsKjj03se9Sg7uQwRwfj6H2zyHFQHSwdsBUFoQbk7+Pm/l4Q4zLQSwb2kwddfiWgseVeeyFILg0DpomoQaZaFwzW5SU03fHj1CoMyAS8bQgu7L8nF6kpK1FvRUPmklTlMNZZlsBcnG3OhsLVgfD/XLw+K2F+CZxlZwPaYB2WMigXeJwZadkMDWKpcVFqWa5AF+7wS8/BPwD8Bq6CuLegPvMiW0tEkE7PBVV2IOPhKU6g2ufM8uQeryDQAAAABJRU5ErkJggg==',
    'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAcAAAAGCAYAAAAPDoR2AAAARklEQVR4nGNgQAI/fvz4D8IwPhOyBDqbEUR8+PDhPwcHB0gQ2SAGRpAEiggDA8Odd+8gxoIYMA6yBNzYM/fuYeg2UVJiBABkdCkiCeYP6gAAAABJRU5ErkJggg==',
    'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAwAAAAICAYAAADN5B7xAAAAYUlEQVR4nGNkQAM/fvz4jy7GwcHBCGMzYlP848cPZMUMyJqY8ClG5v+AyoN1oSu+8+4dg4qQELrLwADZBrhiXAAkx3Lm3r3/+BSjizGCNOA0Eg2YKClBAgmkCVkjNj6MDQACzExU5xWYBgAAAABJRU5ErkJggg==',
    'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACAAAAAPCAYAAACFgM0XAAAAy0lEQVR4nLWUzQ2DMAyFY8TBZ0aIOgL7T9ARKkZAOfpGZSRXweTPJH0SoDjG37NBAdchIjp0DBHBUmN6Cg8h3OBPBL2dE9EvjojOOhGwwFS8alQMlUxAC5xhUqwFnDIRraFogFTHVqDVDOSgnDwSzvrsu3sty8XMJH8zw+SSdapADzyWsObYlaVAr6QevLftnEDORApcy9X7OfOr9zDXklqVe78E5+d5kyn8WwK9HcWr96A3U8mj4SwTRCbFxVJTE4jeG93MxVDv5/sCimaFgK5zPg0AAAAASUVORK5CYII=',
    'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAGEAAAAZCAYAAAAhd0APAAACN0lEQVR4nN1Zwa3DIAwN1T/kGHWEKCN0/wkyQtQRoh659YuoriwHE9sEFfIubcHY4IcfNHFdxfDev2Ptfd+77kJwLSX/qkS4WhPvvWdt+77H36tZgxXVkeATyefIaJ0IV1I6JMnxaLyGABRDHKtWmCfOJQ9Lxee3K0UAjtkyCbdc6aDJgzZolxyyGJREKbRxmiZBo90pmzOT5o2Et14JJa6cnbUKLHOqCX8aY8tOC8mhyeX8eEUil3XdPqf7fee79Plw9p9Iixyp7CUEeHK2QII5HPWHGCWkCfzicw/P2xpTxRxMIAWNpKR8Leu62+XQHoD7cEzwSa+uNEFcO+3HNtK1ayvClTiQYTI5Or0kdjslh4sXqcJve0gUt6YYgdK1WIhQkXDm4cftdKn254Ajh9oAUdy6gw039vPp1AdzqjQtBHAJPNJ0rR21T8kY7ueSCMg9V6SXhJ0uUk3F7TQpmp1MoR07CSvBImO5j0xgPJVF6T9593q9xGznSINUfgAWwq1zpRVB53rkiyNT+gjnZkmKVSZy7BeFD228WBVoNkHsuhpr567Obn4+36kAmvKWjrXGs463Vm7OeM27kI0EbBQCanbS0SFYElNEMiS2EljPI86W9oEEDsPgNiYoEVfHZKhE6ZijmyD04/YoCY9xFN1vteSB39KkP8ZxV+ExxBIiwdE4qd9g962EM8EtniN2PpkQGufXVQ6JTm30Jt5GzYJElqreHEjn1AQJHYFVPlM+Ur601a3FPys9EigebV/4AAAAAElFTkSuQmCC'
  ];

  const DEFAULTS = { pixel: 'auto', speed: 1, original: false, seed: 5 };

  // palette of the sage-sky design: www.wafer.ai's --v2-green #95aba7, a touch warmer toward the cloud bank
  const SKY_TOP = [149, 171, 167];
  const SKY_MID = [149, 171, 167];
  const SKY_LOW = [158, 178, 170];
  // your sprite colours -> warm cream versions
  const RECOLOR = [
    { from: [248, 248, 248], to: [244, 234, 205] }, // highlight / outline
    { from: [240, 240, 240], to: [224, 213, 177] }, // body
    { from: [204, 222, 222], to: [155, 170, 150] }, // shadow
  ];

  // depth layers, back to front
  //   scale: art-pixel size relative to the front layer
  //   haze:  how much the colours sink into the sky
  //   band:  where the bottom of each cloud sits (fraction of viewport height)
  //   gap:   spacing between clouds as a fraction of their width (<1 overlaps into a bank)
  const LAYERS = [
  //   blur:  softness in art pixels (the reference clouds are soft, with a faint pixel grid)
    { name: 'far',   scale: 0.65, speed: 1,   haze: 0.48, blur: 0.25, band: [0.97, 1.03], gap: 0.65, pool: [0, 1, 2, 3, 6] },
    { name: 'back',  scale: 0.95, speed: 1.8, haze: 0.24, blur: 0.18, band: [1.04, 1.11], gap: 0.68, pool: [0, 1, 3, 6, 7] },
    { name: 'front', scale: 1.25, speed: 2.8, haze: 0,    blur: 0.12, band: [1.12, 1.20], gap: 0.72, pool: [0, 3, 7] },
  ];

  const lerp = (a, b, t) => a + (b - a) * t;
  const mix = (c1, c2, t) => [lerp(c1[0], c2[0], t), lerp(c1[1], c2[1], t), lerp(c1[2], c2[2], t)];
  const rgb = (c) => `rgb(${c[0] | 0},${c[1] | 0},${c[2] | 0})`;
  function rng(seed) {
    let s = (seed * 2654435761) >>> 0 || 1;
    return () => { s ^= s << 13; s ^= s >>> 17; s ^= s << 5; return (s >>> 0) / 4294967296; };
  }
  // The window is in the background (another app or tab in front): both skies stop drawing until it is back.
  const asleep = () => document.hidden || !document.hasFocus();
  const load = (src) => new Promise((res) => { const im = new Image(); im.onload = () => res(im); im.src = src; });

  // Recolour a sprite (and blend toward the sky for distance) at native size.
  function prepare(im, haze, original) {
    const c = document.createElement('canvas'); c.width = im.width; c.height = im.height;
    const g = c.getContext('2d');
    g.drawImage(im, 0, 0);
    const img = g.getImageData(0, 0, c.width, c.height), d = img.data;
    for (let k = 0; k < d.length; k += 4) {
      if (!d[k + 3]) continue;
      let col = [d[k], d[k + 1], d[k + 2]];
      if (!original) {
        let best = RECOLOR[0], bd = 1e9;
        for (const m of RECOLOR) {
          const dd = Math.abs(m.from[0] - col[0]) + Math.abs(m.from[1] - col[1]) + Math.abs(m.from[2] - col[2]);
          if (dd < bd) { bd = dd; best = m; }
        }
        col = best.to;
      }
      col = mix(col, SKY_MID, haze);
      d[k] = col[0]; d[k + 1] = col[1]; d[k + 2] = col[2];
    }
    g.putImageData(img, 0, 0);
    return c;
  }

  function mount(canvas, userOpts) {
    const o = Object.assign({}, DEFAULTS, userOpts || {});
    const ctx = canvas.getContext('2d');
    const reduced = global.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
    let r = rng(o.seed);
    let raw = [], sprites = [], clouds = [], W = 0, H = 0, dpr = 1, raf = 0, last = 0, base = 6, destroyed = false;

    function px(layer) { return Math.max(2, Math.round(base * layer.scale)); }

    // Each sprite at its final size: pixel-upscaled, softened, with a faint pixel grid on top.
    let soft = [];
    const canFilter = (() => { const g = document.createElement('canvas').getContext('2d'); g.filter = 'blur(1px)'; return g.filter === 'blur(1px)'; })();
    function soften(im, s, blurArt) {
      const b = Math.round(blurArt * s), pad = b * 2;
      const up = document.createElement('canvas'); up.width = im.width * s; up.height = im.height * s;
      const ug = up.getContext('2d'); ug.imageSmoothingEnabled = !canFilter; ug.drawImage(im, 0, 0, up.width, up.height);
      const c = document.createElement('canvas'); c.width = up.width + pad * 2; c.height = up.height + pad * 2;
      const g = c.getContext('2d');
      if (canFilter && b) g.filter = `blur(${b}px)`;
      g.drawImage(up, pad, pad);
      g.filter = 'none';
      // Small staggered dots keep the reference's dithered texture, without a visible grid.
      const cell = 4, pat = document.createElement('canvas'); pat.width = pat.height = cell;
      const pg = pat.getContext('2d'); pg.fillStyle = 'rgba(66,82,62,0.19)'; pg.fillRect(0, 0, 1, 1); pg.fillRect(2, 2, 1, 1);
      g.globalCompositeOperation = 'source-atop'; g.fillStyle = g.createPattern(pat, 'repeat'); g.fillRect(0, 0, c.width, c.height);
      c.pad = pad;
      return c;
    }
    function buildSoft() { soft = LAYERS.map((L, li) => sprites[li].map((im) => soften(im, px(L), L.blur))); }

    // A cloud keeps its sprite, flip, height-in-band and x; size and y follow the current sprite scale + sky height,
    // so a resize (or coming back to Home) moves the SAME clouds instead of drawing a new random arrangement
    //.
    function place(c) {
      const L = LAYERS[c.li], img = soft[c.li][c.idx];
      c.img = img; c.s = px(L); c.w = img.width; c.h = img.height;
      c.y = lerp(L.band[0], L.band[1], c.bt) * H + img.pad - c.h;
      return c;
    }
    function make(li, x) {
      const L = LAYERS[li];
      const idx = L.pool[(r() * L.pool.length) | 0];
      const bt = r();
      return place({ li, idx, bt, x, flip: r() < 0.5 });
    }

    function populate() {   // fills the sky left to right from the seed: always the same first arrangement
      r = rng(o.seed);
      clouds = [];
      LAYERS.forEach((L, li) => {
        let x = -r() * 200;
        while (x < W + 50) {
          const c = make(li, x);
          clouds.push(c);
          x += c.w * L.gap * lerp(0.8, 1.2, r());
        }
      });
    }
    function extend() {     // a wider sky: add clouds after the right-most one of each layer
      LAYERS.forEach((L, li) => {
        let right = -Infinity;
        for (const c of clouds) if (c.li === li) right = Math.max(right, c.x + c.w * L.gap);
        while (right < W + 50) { const c = make(li, right); clouds.push(c); right = c.x + c.w * L.gap * lerp(0.8, 1.2, r()); }
      });
    }

    function resize() {
      const cw = canvas.clientWidth, ch = canvas.clientHeight;
      if (destroyed || !raw.length || !cw || !ch) return;
      const nd = Math.min(global.devicePixelRatio || 1, 2);
      if (cw === W && ch === H && nd === dpr && clouds.length) return;   // same size (e.g. Home shown again): keep them
      const oldW = W;
      dpr = nd; W = cw; H = ch;
      canvas.width = Math.round(cw * dpr); canvas.height = Math.round(ch * dpr);
      const nb = o.pixel === 'auto' ? Math.max(3, Math.min(8, Math.round(Math.min(cw / 200, ch / 115)))) : o.pixel;
      if (nb !== base || !soft.length) { base = nb; buildSoft(); }
      if (!clouds.length) populate();
      else { const k = W / oldW; for (const c of clouds) { c.x *= k; place(c); } extend(); }
      draw();
    }

    function draw() {
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.imageSmoothingEnabled = true;
      const sky = ctx.createLinearGradient(0, 0, 0, H);
      sky.addColorStop(0, rgb(SKY_TOP)); sky.addColorStop(0.55, rgb(SKY_MID)); sky.addColorStop(1, rgb(SKY_LOW));
      ctx.fillStyle = sky; ctx.fillRect(0, 0, W, H);

      for (let li = 0; li < LAYERS.length; li++) {
        for (const c of clouds) {
          if (c.li !== li) continue;
          const [x, y] = spot(c);
          if (c.flip) {
            ctx.save(); ctx.translate(x + c.w, y); ctx.scale(-1, 1);
            ctx.drawImage(c.img, 0, 0, c.w, c.h); ctx.restore();
          } else ctx.drawImage(c.img, x, y, c.w, c.h);
        }
        // soft haze between the back bank and the front bank
        if (LAYERS[li].name === 'back') {
          const hz = ctx.createLinearGradient(0, H * 0.85, 0, H);
          hz.addColorStop(0, 'rgba(172,186,174,0)'); hz.addColorStop(1, 'rgba(200,198,172,0.18)');
          ctx.fillStyle = hz; ctx.fillRect(0, H * 0.85, W, H * 0.15);
        }
      }
    }

    // Where a cloud lands on whole CSS pixels. Raise only the edges of the bank; recomputed as it drifts so the
    // center stays clear.
    function spot(c) {
      const edge = Math.min(1, Math.abs((c.x + c.w / 2) / W - 0.5) * 2);
      return [Math.round(c.x), Math.round(c.y - edge * edge * Math.min(H * 0.25, 220))];
    }
    function step(dt) {
      for (let i = 0; i < clouds.length; i++) {
        const c = clouds[i];
        c.x += LAYERS[c.li].speed * o.speed * dt;
        if (c.x > W + 10) {
          // recycle: re-enter on the left, just behind the left-most cloud of its layer
          let minX = Infinity;
          for (const d of clouds) if (d.li === c.li && d !== c) minX = Math.min(minX, d.x);
          const n = make(c.li, 0);
          n.x = Math.min(minX, 0) - n.w * LAYERS[c.li].gap * lerp(0.8, 1.2, r());
          clouds[i] = n;
        }
      }
    }

    let paused = false;
    function loop(now) {
      if (destroyed || paused) { raf = 0; return; }
      raf = requestAnimationFrame(loop);
      if (asleep()) { last = now; return; }   // window in the background: the sky holds still
      // 10 frames a second: the clouds drift 1-3 px a second and land on whole pixels, so each still steps one
      // pixel at a time - 30 a second repainted the whole sky (and the frosted cards' blur over it) for nothing.
      if (last && now - last < 1000 / 10 - 4) return;
      const dt = Math.min(0.15, (now - (last || now)) / 1000);
      last = now;
      step(dt);
      draw();
    }

    let timer = 0;
    const ro = new ResizeObserver(() => { if (!raw.length) return; clearTimeout(timer); timer = setTimeout(resize, 100); });
    ro.observe(canvas);

    Promise.all(SPRITES.map(load)).then((list) => {
      if (destroyed) return;
      raw = list;
      sprites = LAYERS.map((L) => raw.map((im) => prepare(im, L.haze, o.original)));
      resize();
      if (!reduced && o.speed && !paused && !raf) raf = requestAnimationFrame(loop);
    });

    return {
      pause() { paused = true; cancelAnimationFrame(raf); raf = 0; },
      resume() { if (destroyed) return; paused = false; last = 0; if (raw.length && !reduced && o.speed && !raf) raf = requestAnimationFrame(loop); },
      destroy() { destroyed = true; cancelAnimationFrame(raf); clearTimeout(timer); ro.disconnect(); },
    };
  }

  global.CloudBackground = { mount };

  /*
   * AsciiSky - www.wafer.ai's sky texture (its AsciiField script, same numbers): a grid of tiny white Space Mono
   * characters (293 columns; cell = advance 4.9147 x line 8.906, font 8.438 at that advance), drawn on two canvases
   * that the CSS blends over the sky (overlay, and a blurred plus-lighter copy). Every ~300 ms 260 cells step one
   * notch along the ink ramp; a white band sweeps across every 46.2 s; the mouse lights a 190 px circle.
   * The characters are made from noise here (Wafer's own grid file is theirs to host): mostly "=", with "#", "@",
   * "+", "." where the noise is denser or thinner - the same mix as Wafer's file.
   */
  const ASCII = { cols: 293, fontPx: 8.438, linePx: 8.906, advancePx: 4.914675767918089, blur: 10, period: 46200, band: 0.42 };
  function mountAscii(host) {
    const [master, glow] = host.querySelectorAll('canvas');
    const ctx = master.getContext('2d'), gctx = glow.getContext('2d');
    const base = document.createElement('canvas'), bctx = base.getContext('2d');
    const reduced = global.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
    const font = (w) => `${w * (ASCII.fontPx / ASCII.advancePx)}px "Space Mono", ui-monospace, monospace`;
    let ramp = [' ', '.', '+', '=', '#', '@'], rampAt = new Map(), rows = [], W = 0, H = 0, dpr = 1, cellW = 1, cellH = 1;
    let raf = 0, lastFrame = 0, lastChurn = 0, frame = 0, paused = false, destroyed = false;
    const mouse = { x: 0, y: 0, on: false };
    const glowScale = Math.min(0.5, Math.max(0.1, 8 / Math.max(ASCII.blur, 16)));

    // ramp sorted by how much ink each character has (as Wafer measures it)
    function sortRamp() {
      const c = document.createElement('canvas'); c.width = c.height = 24;
      const g = c.getContext('2d', { willReadFrequently: true }); g.font = '18px "Space Mono", ui-monospace, monospace'; g.fillStyle = '#fff';
      const ink = new Map(ramp.slice(1).map((ch) => { g.clearRect(0, 0, 24, 24); g.fillText(ch, 2, 24 * 0.8);
        let n = 0; const d = g.getImageData(0, 0, 24, 24).data; for (let k = 3; k < d.length; k += 4) n += d[k]; return [ch, n]; }));
      ramp = [' ', ...ramp.slice(1).sort((a, b) => ink.get(a) - ink.get(b))];
      rampAt = new Map(ramp.map((ch, i) => [ch, i]));
    }
    // smooth value noise, a few octaves
    const R = rng(11), lattice = Array.from({ length: 4096 }, () => R());
    const at = (x, y) => lattice[((x * 73856093) ^ (y * 19349663)) & 4095];
    const smooth = (t) => t * t * (3 - 2 * t);
    function noise(x, y) {
      const xi = Math.floor(x), yi = Math.floor(y), xf = smooth(x - xi), yf = smooth(y - yi);
      return lerp(lerp(at(xi, yi), at(xi + 1, yi), xf), lerp(at(xi, yi + 1), at(xi + 1, yi + 1), xf), yf);
    }
    const fbm = (x, y) => (noise(x, y) * 0.55 + noise(x * 2.1, y * 2.1) * 0.28 + noise(x * 4.3, y * 4.3) * 0.17);
    function build(nRows) {
      rows = [];
      for (let r = 0; r < nRows; r++) {
        let line = '';
        for (let c = 0; c < ASCII.cols; c++) {
          const v = fbm(c / 26, r / 9);   // stretched sideways like Wafer's cloud rows
          line += v < 0.2 ? ' ' : v < 0.27 ? '.' : v < 0.35 ? '+' : v < 0.6 ? '=' : v < 0.72 ? '#' : '@';
        }
        rows.push(line);
      }
    }
    function cell(c, r, ch) {
      const x = c * cellW, y = r * cellH;
      bctx.clearRect(x, y, cellW, cellH);
      if (ch && ch !== ' ') bctx.fillText(ch, x, y + cellH * 0.78);
    }
    function paintBase() {
      bctx.setTransform(dpr, 0, 0, dpr, 0, 0); bctx.clearRect(0, 0, W, H);
      bctx.fillStyle = '#ffffff'; bctx.textBaseline = 'alphabetic'; bctx.font = font(cellW);
      rows.forEach((line, r) => { for (let c = 0; c < line.length; c++) cell(c, r, line[c]); });
    }
    function churn() {   // 260 cells step one sixth of the ramp up or down
      if (!rows.length) return;   // the loop can tick before the first resize built the grid
      const step = Math.max(1, Math.round(ramp.length / 6));
      for (let k = 0; k < 260; k++) {
        const r = (Math.random() * rows.length) | 0, c = (Math.random() * ASCII.cols) | 0, ch = rows[r][c], i = rampAt.get(ch) ?? -1;
        if (i < 1) continue;
        const j = i + (Math.random() < 0.5 ? -step : step), nch = ramp[j < 0 || j > ramp.length - 1 ? i : j];
        rows[r] = rows[r].slice(0, c) + nch + rows[r].slice(c + 1);
        cell(c, r, nch);
      }
    }
    function draw(now) {
      ctx.clearRect(0, 0, W, H);
      ctx.drawImage(base, 0, 0, W, H);
      const t = (now % ASCII.period) / ASCII.period * 1.84 - ASCII.band, cl = (v) => Math.max(0, Math.min(1, v));
      const a = cl(t - ASCII.band / 2), o = cl(t), b = cl(t + ASCII.band / 2), peak = 0.55 * (1 - Math.abs(o - t) / ASCII.band);
      const sweep = ctx.createLinearGradient(0, 0, W, 0);
      sweep.addColorStop(0, 'rgba(255,255,255,0)'); if (a > 0) sweep.addColorStop(a, 'rgba(255,255,255,0)');
      sweep.addColorStop(o, `rgba(255,255,255,${Math.max(0, peak)})`);
      if (b > o && b < 1) sweep.addColorStop(b, 'rgba(255,255,255,0)'); sweep.addColorStop(1, 'rgba(255,255,255,0)');
      ctx.save(); ctx.globalCompositeOperation = 'source-atop'; ctx.fillStyle = sweep; ctx.fillRect(0, 0, W, H); ctx.restore();
      if (mouse.on) {
        const m = ctx.createRadialGradient(mouse.x, mouse.y, 0, mouse.x, mouse.y, 190);
        m.addColorStop(0, 'rgba(255,255,255,0.9)'); m.addColorStop(1, 'rgba(255,255,255,0)');
        ctx.save(); ctx.globalCompositeOperation = 'source-atop'; ctx.fillStyle = m; ctx.fillRect(0, 0, W, H); ctx.restore();
      }
    }
    function blurPass() {
      gctx.clearRect(0, 0, W, H); gctx.filter = `blur(${ASCII.blur * glowScale}px)`;
      gctx.drawImage(master, 0, 0, W, H); gctx.filter = 'none';
    }
    function resize() {
      const w = host.clientWidth, h = host.clientHeight;
      if (destroyed || !w || !h) return;
      dpr = Math.min(Math.min(global.devicePixelRatio || 1, 2), 1700 / w);
      W = w; H = h; cellW = W / ASCII.cols; cellH = cellW * (ASCII.linePx / ASCII.advancePx);
      for (const c of [master, base]) { c.width = Math.round(W * dpr); c.height = Math.round(H * dpr); }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      glow.width = Math.round(W * dpr * glowScale); glow.height = Math.round(H * dpr * glowScale);
      gctx.setTransform(dpr * glowScale, 0, 0, dpr * glowScale, 0, 0);
      build(Math.ceil(H / cellH) + 1); paintBase(); draw(performance.now()); blurPass();
    }
    // 15 frames a second is plenty for the slow sweep and the churn; 30 while the mouse light is moving.
    let lastMove = 0;
    function loop(now) {
      if (destroyed || paused) { raf = 0; return; }
      raf = requestAnimationFrame(loop);
      if (asleep()) return;
      const fps = mouse.on && now - lastMove < 600 ? 30 : 15;
      if (now - lastFrame < 1000 / fps - 4) return;
      lastFrame = now; frame++;
      if (now - lastChurn > 297) { lastChurn = now; churn(); }
      draw(now);
      if (frame % 2 === 0) blurPass();
    }
    const onMove = (e) => {
      if (e.pointerType !== 'mouse' || paused) return;
      const b = master.getBoundingClientRect();
      lastMove = performance.now();
      mouse.x = e.clientX - b.left; mouse.y = e.clientY - b.top; mouse.on =mouse.x >= 0 && mouse.y >= 0 && mouse.x <= b.width && mouse.y <= b.height;
    };
    global.addEventListener('pointermove', onMove);
    document.addEventListener('pointerleave', () => { mouse.on = false; });
    let timer = 0;
    const ro = new ResizeObserver(() => { clearTimeout(timer); timer = setTimeout(resize, 100); });
    ro.observe(host);
    const start = () => { if (!reduced && !paused && !raf && !destroyed) raf = requestAnimationFrame(loop); };
    document.fonts.load('10px "Space Mono"').catch(() => {}).then(() => { if (destroyed) return; sortRamp(); resize(); start(); });
    return {
      pause() { paused = true; mouse.on = false; cancelAnimationFrame(raf); raf = 0; },
      resume() { paused = false; if (W) start(); },
      destroy() { destroyed = true; cancelAnimationFrame(raf); clearTimeout(timer); ro.disconnect(); global.removeEventListener('pointermove', onMove); },
    };
  }
  global.AsciiSky = { mount: mountAscii };
})(window);
