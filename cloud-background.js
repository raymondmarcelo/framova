/*
 * Cloud Background
 * ------------------------------------------------------------------
 * Your pixel-art clouds, recoloured warm cream, banking up from the bottom
 * of a muted sage sky: a hazy back layer, a bright front layer, a few far
 * clouds higher up, all drifting slowly at different speeds.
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

  // palette of the sage-sky design
  const SKY_TOP = [138, 164, 162];
  const SKY_MID = [152, 176, 172];
  const SKY_LOW = [176, 188, 172];
  // your sprite colours -> warm cream versions
  const RECOLOR = [
    { from: [248, 248, 248], to: [252, 243, 212] }, // highlight / outline
    { from: [240, 240, 240], to: [238, 224, 184] }, // body
    { from: [204, 222, 222], to: [176, 176, 148] }, // shadow
  ];

  // depth layers, back to front
  //   scale: art-pixel size relative to the front layer
  //   haze:  how much the colours sink into the sky
  //   band:  where the bottom of each cloud sits (fraction of viewport height)
  //   gap:   spacing between clouds as a fraction of their width (<1 overlaps into a bank)
  const LAYERS = [
    { name: 'far',   scale: 0.5,  speed: 2,  haze: 0.55, band: [0.18, 0.5],  gap: 2.2, pool: [1, 2, 3, 4, 6, 7] },
    { name: 'back',  scale: 0.75, speed: 5,  haze: 0.32, band: [0.74, 0.9],  gap: 0.55, pool: [0, 1, 2, 3, 6, 7] },
    { name: 'front', scale: 1,    speed: 10, haze: 0,    band: [0.97, 1.1],  gap: 0.5, pool: [0, 3, 7, 7, 0, 3, 6] },
  ];

  const lerp = (a, b, t) => a + (b - a) * t;
  const mix = (c1, c2, t) => [lerp(c1[0], c2[0], t), lerp(c1[1], c2[1], t), lerp(c1[2], c2[2], t)];
  const rgb = (c) => `rgb(${c[0] | 0},${c[1] | 0},${c[2] | 0})`;
  function rng(seed) {
    let s = (seed * 2654435761) >>> 0 || 1;
    return () => { s ^= s << 13; s ^= s >>> 17; s ^= s << 5; return (s >>> 0) / 4294967296; };
  }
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
    const r = rng(o.seed);
    let raw = [], sprites = [], clouds = [], W = 0, H = 0, dpr = 1, raf = 0, last = 0, base = 6;

    function px(layer) { return Math.max(2, Math.round(base * layer.scale)); }

    function make(li, x) {
      const L = LAYERS[li];
      const idx = L.pool[(r() * L.pool.length) | 0];
      const img = sprites[li][idx];
      const s = px(L);
      const w = img.width * s, h = img.height * s;
      const bottom = lerp(L.band[0], L.band[1], r()) * H;
      return { li, img, s, w, h, x, y: bottom - h, flip: r() < 0.5 };
    }

    function populate() {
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

    function resize() {
      const cw = canvas.clientWidth, ch = canvas.clientHeight;
      dpr = Math.min(global.devicePixelRatio || 1, 2);
      W = cw; H = ch;
      canvas.width = Math.round(cw * dpr); canvas.height = Math.round(ch * dpr);
      base = o.pixel === 'auto' ? Math.max(4, Math.round(Math.min(cw / 200, ch / 110))) : o.pixel;
      populate();
      draw();
    }

    function draw() {
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.imageSmoothingEnabled = false;
      const sky = ctx.createLinearGradient(0, 0, 0, H);
      sky.addColorStop(0, rgb(SKY_TOP)); sky.addColorStop(0.55, rgb(SKY_MID)); sky.addColorStop(1, rgb(SKY_LOW));
      ctx.fillStyle = sky; ctx.fillRect(0, 0, W, H);

      for (let li = 0; li < LAYERS.length; li++) {
        for (const c of clouds) {
          if (c.li !== li) continue;
          const x = Math.round(c.x / c.s) * c.s;            // snap to this layer's pixel grid
          const y = Math.round(c.y / c.s) * c.s;
          if (c.flip) {
            ctx.save(); ctx.translate(x + c.w, y); ctx.scale(-1, 1);
            ctx.drawImage(c.img, 0, 0, c.w, c.h); ctx.restore();
          } else ctx.drawImage(c.img, x, y, c.w, c.h);
        }
        // soft haze between the back bank and the front bank
        if (LAYERS[li].name === 'back') {
          const hz = ctx.createLinearGradient(0, H * 0.6, 0, H);
          hz.addColorStop(0, 'rgba(176,188,172,0)'); hz.addColorStop(1, 'rgba(196,196,170,0.45)');
          ctx.fillStyle = hz; ctx.fillRect(0, H * 0.6, W, H * 0.4);
        }
      }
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

    function loop(now) {
      raf = requestAnimationFrame(loop);
      if (document.hidden) { last = now; return; }
      const dt = Math.min(0.1, (now - (last || now)) / 1000);
      last = now;
      step(dt);
      draw();
    }

    let timer = 0;
    const ro = new ResizeObserver(() => { if (!raw.length) return; clearTimeout(timer); timer = setTimeout(resize, 100); });
    ro.observe(canvas);

    Promise.all(SPRITES.map(load)).then((list) => {
      raw = list;
      sprites = LAYERS.map((L) => raw.map((im) => prepare(im, L.haze, o.original)));
      resize();
      if (!reduced && o.speed) raf = requestAnimationFrame(loop);
    });

    return { destroy() { cancelAnimationFrame(raf); ro.disconnect(); } };
  }

  global.CloudBackground = { mount };
})(window);
