// Framova landing: the Wafer sky (same sky.js as the app's Home), sticky header frost, waveform, scroll reveal.
(function () {
  "use strict";
  // preview an accent colour: ?accent=FF8F70 (used to compare options; nothing set = the normal page)
  const acc = new URLSearchParams(location.search).get("accent");
  if (acc && /^[0-9a-fA-F]{6}$/.test(acc)) {
    document.documentElement.style.setProperty("--accent", "#" + acc);
  }
  // skies: pixel clouds + Wafer's character texture, paused while off screen
  const skies = [];
  for (const band of document.querySelectorAll(".sky-band")) {
    const clouds = window.CloudBackground ? CloudBackground.mount(band.querySelector(".sky"), { seed: skies.length ? 7 : 1 }) : null;
    const ascii = window.AsciiSky ? AsciiSky.mount(band.querySelector(".sky-ascii")) : null;
    skies.push({ band, clouds, ascii });
  }
  const seen = new IntersectionObserver((list) => {
    for (const e of list) {
      const s = skies.find((k) => k.band === e.target);
      for (const m of [s.clouds, s.ascii]) if (m) e.isIntersecting ? m.resume() : m.pause();
    }
  });
  skies.forEach((s) => seen.observe(s.band));

  // header frosts once the page moves
  const nav = document.querySelector(".nav");
  const onScroll = () => nav.classList.toggle("stuck", scrollY > 8);
  addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  // waveform (music tile): seeded, so it looks the same on every visit; rises to the drop
  for (const w of document.querySelectorAll(".wv")) {
    let s = Number(w.dataset.seed) * 9301 + 49297;
    const rnd = () => ((s = (s * 9301 + 49297) % 233280) / 233280);
    const n = Number(w.dataset.n) || 60;
    for (let i = 0; i < n; i++) {
      const b = document.createElement("i");
      let v = 0.2 + rnd() * 0.8;
      if (w.dataset.rise) v *= 0.25 + 0.75 * Math.min(1, (i / n) / 0.7) ** 2;
      b.style.height = Math.round(v * 100) + "%";
      w.appendChild(b);
    }
  }

  // reveal on scroll
  const items = document.querySelectorAll("main .head, .ex, .tile, .big-stat, .prod, .cmp, .points > div, .final");
  const io = new IntersectionObserver((list) => {
    for (const e of list) if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); }
  }, { rootMargin: "0px 0px -8% 0px" });
  items.forEach((el) => { el.classList.add("rv"); io.observe(el); });
})();
