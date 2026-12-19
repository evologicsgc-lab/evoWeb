/*
 * Laminar Toolpaths — seeded generative engine for the EVOLOGICS hero.
 * Plain Canvas 2D, no dependencies. The same seed, size and settings always
 * deposit the same structure, step for step.
 *
 *   const art = Laminar.create(canvas, {seed, speed, lines, palette, transparent});
 *   art.step();               // advance one step and draw (call once per frame)
 *   art.set({speed: 1.4});    // live update; seed/lines/size changes rebuild
 *   art.pointer(x, y);        // cursor position in CSS px, or art.pointer(null)
 */
(function (global) {
  'use strict';

  // ---------- seeded randomness ----------
  function mulberry32(a) {
    return function () {
      a |= 0; a = (a + 0x6D2B79F5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  // ---------- seeded 3D simplex noise (after Gustavson) ----------
  function makeNoise(rnd) {
    const grad = [[1,1,0],[-1,1,0],[1,-1,0],[-1,-1,0],[1,0,1],[-1,0,1],[1,0,-1],[-1,0,-1],[0,1,1],[0,-1,1],[0,1,-1],[0,-1,-1]];
    const p = new Uint8Array(256);
    for (let i = 0; i < 256; i++) p[i] = i;
    for (let i = 255; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); const t = p[i]; p[i] = p[j]; p[j] = t; }
    const perm = new Uint8Array(512), pm12 = new Uint8Array(512);
    for (let i = 0; i < 512; i++) { perm[i] = p[i & 255]; pm12[i] = perm[i] % 12; }
    const F3 = 1 / 3, G3 = 1 / 6;
    return function (x, y, z) {
      const s = (x + y + z) * F3;
      const i = Math.floor(x + s), j = Math.floor(y + s), k = Math.floor(z + s);
      const t = (i + j + k) * G3;
      const x0 = x - (i - t), y0 = y - (j - t), z0 = z - (k - t);
      let i1, j1, k1, i2, j2, k2;
      if (x0 >= y0) {
        if (y0 >= z0) { i1 = 1; j1 = 0; k1 = 0; i2 = 1; j2 = 1; k2 = 0; }
        else if (x0 >= z0) { i1 = 1; j1 = 0; k1 = 0; i2 = 1; j2 = 0; k2 = 1; }
        else { i1 = 0; j1 = 0; k1 = 1; i2 = 1; j2 = 0; k2 = 1; }
      } else {
        if (y0 < z0) { i1 = 0; j1 = 0; k1 = 1; i2 = 0; j2 = 1; k2 = 1; }
        else if (x0 < z0) { i1 = 0; j1 = 1; k1 = 0; i2 = 0; j2 = 1; k2 = 1; }
        else { i1 = 0; j1 = 1; k1 = 0; i2 = 1; j2 = 1; k2 = 0; }
      }
      const x1 = x0 - i1 + G3, y1 = y0 - j1 + G3, z1 = z0 - k1 + G3;
      const x2 = x0 - i2 + 2 * G3, y2 = y0 - j2 + 2 * G3, z2 = z0 - k2 + 2 * G3;
      const x3 = x0 - 1 + 0.5, y3 = y0 - 1 + 0.5, z3 = z0 - 1 + 0.5;
      const ii = i & 255, jj = j & 255, kk = k & 255;
      let n = 0, tt, g;
      tt = 0.6 - x0 * x0 - y0 * y0 - z0 * z0;
      if (tt > 0) { g = grad[pm12[ii + perm[jj + perm[kk]]]]; tt *= tt; n += tt * tt * (g[0] * x0 + g[1] * y0 + g[2] * z0); }
      tt = 0.6 - x1 * x1 - y1 * y1 - z1 * z1;
      if (tt > 0) { g = grad[pm12[ii + i1 + perm[jj + j1 + perm[kk + k1]]]]; tt *= tt; n += tt * tt * (g[0] * x1 + g[1] * y1 + g[2] * z1); }
      tt = 0.6 - x2 * x2 - y2 * y2 - z2 * z2;
      if (tt > 0) { g = grad[pm12[ii + i2 + perm[jj + j2 + perm[kk + k2]]]]; tt *= tt; n += tt * tt * (g[0] * x2 + g[1] * y2 + g[2] * z2); }
      tt = 0.6 - x3 * x3 - y3 * y3 - z3 * z3;
      if (tt > 0) { g = grad[pm12[ii + 1 + perm[jj + 1 + perm[kk + 1]]]]; tt *= tt; n += tt * tt * (g[0] * x3 + g[1] * y3 + g[2] * z3); }
      return 32 * n; // about -1..1
    };
  }

  // ---------- palettes taken from the EVOLOGICS brand ----------
  const PALETTES = {
    'soft-white': {label: 'Industrial black on soft white', bg: '#F5F5F2', ink: '#171717', accent: '#B66B45'},
    'industrial-black': {label: 'Soft white on industrial black', bg: '#171717', ink: '#F5F5F2', accent: '#C57B55'},
    'charcoal': {label: 'Silver on charcoal', bg: '#292929', ink: '#B7B7B2', accent: '#B66B45'},
    'concrete': {label: 'Soft white on concrete grey', bg: '#777777', ink: '#F5F5F2', accent: '#171717'}
  };

  const TAU = Math.PI * 2;
  function rgba(hex, a) {
    const h = hex.replace('#', '');
    const n = parseInt(h.length === 3 ? h.replace(/./g, c => c + c) : h, 16);
    return 'rgba(' + (n >> 16 & 255) + ',' + (n >> 8 & 255) + ',' + (n & 255) + ',' + a + ')';
  }

  function create(canvas, options) {
    const ctx = canvas.getContext('2d');
    const o = Object.assign({
      seed: 1, speed: 1, lines: 1800,
      palette: 'soft-white', colors: null,  // colors: {bg, ink, accent} overrides palette
      transparent: false,                   // fade to transparent instead of painting a background
      inkAlpha: 0.13, accentAlpha: 0.32, fade: 0.012,
      width: 0, height: 0, dpr: 0, prewarm: 70,
      style: 'toolpath'                     // 'toolpath': faceted hex paths (EVOLOGICS) · 'flow': smooth streamlines
    }, options || {});

    let flowBase = 0, W = 0, H = 0, dpr = 1, rnd, noise, bands = [], ps = [], t = 0, col, mx = null, my = null, steps = 0;

    function colors() { return o.colors || PALETTES[o.palette] || PALETTES['soft-white']; }

    function size() {
      const r = canvas.getBoundingClientRect();
      W = Math.max(1, Math.round(o.width || r.width || canvas.width));
      H = Math.max(1, Math.round(o.height || r.height || canvas.height));
      dpr = o.dpr || Math.min(2, global.devicePixelRatio || 1);
      canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    }

    // Layer strata: unequal heights, alternating raster headings, own angular step.
    function buildBands() {
      bands = [];
      const L = H / (4 + rnd() * 3);              // a few tall layers
      let y = 0, i = 0;
      while (y < H - 1) {
        const h = Math.min(H - y, L * (0.6 + rnd() * 0.8));
        bands.push({
          y0: y, y1: y + h,
          z: i * (0.035 + rnd() * 0.05),          // each layer slices the field slightly deeper
          rot: (i % 2 ? Math.PI / 6 : 0),          // alternate the hex grid per layer
          q: Math.PI / 3                            // 60° facets: honeycomb geometry
        });
        y += h; i++;
      }
    }

    function spawn(p) {
      // Choose a band weighted by its height, then a start point inside it.
      let r = rnd() * H, b = 0;
      while (b < bands.length - 1 && r > bands[b].y1) b++;
      const B = bands[b];
      p.b = b;
      p.x = rnd() * W;
      p.y = B.y0 + 1 + rnd() * Math.max(1, B.y1 - B.y0 - 2);
      p.fy = rnd() < 0.5 ? 1 : -1;       // vertical travel direction inside the layer
      p.fx = rnd() < 0.5 ? 1 : -1;
      p.life = o.style === 'flow' ? 700 + Math.floor(rnd() * 1400) : 140 + Math.floor(rnd() * 320);
      p.age = 0;
      p.accent = rnd() < 0.07;
      p.infill = rnd() < 0.1;
      p.h = undefined;
      p.turns = 0;
      return p;
    }

    function rebuild() {
      size();
      rnd = mulberry32(o.seed >>> 0 || 1);
      noise = makeNoise(rnd);
      buildBands();
      flowBase = rnd() * TAU;
      ps = [];
      const n = Math.max(50, Math.min(6000, o.lines | 0));
      for (let i = 0; i < n; i++) ps.push(spawn({}));
      t = 0; steps = 0;
      clear();
      for (let i = 0; i < o.prewarm; i++) advance(false);
    }

    function clear() {
      col = colors();
      ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.restore();
      // Lines live on a transparent layer; the background is the element's own colour.
      // (Tiny-alpha fills over a dark colour round towards black in 8-bit canvases.)
      canvas.style.backgroundColor = o.transparent ? '' : col.bg;
    }

    const inkPath = [], accPath = [];
    function advance(usePointer) {
      col = colors();
      const sp = Math.max(0, o.speed);
      if (sp === 0) return;
      // Slow fade keeps the surface breathing instead of saturating. Fading the alpha
      // in larger steps every few frames avoids 8-bit rounding stalls.
      if (steps % 6 === 0) {
        ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0);
        ctx.globalCompositeOperation = 'destination-out';
        ctx.fillStyle = 'rgba(0,0,0,' + Math.min(0.5, 1 - Math.pow(1 - o.fade * (o.style === 'flow' ? 0.22 : 1) * Math.sqrt(sp), 6)).toFixed(4) + ')';
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        ctx.restore();
      }

      t += 0.0021 * sp;
      const s = 1 / (H * 0.42);                      // field scale tied to height
      const step = Math.max(1.15, H / 470) * sp * (o.style === 'flow' ? 0.85 : 1);
      const R = Math.max(110, Math.min(W, H) * 0.17); // cursor influence radius
      const R2 = R * R;
      const hasP = usePointer && mx !== null;
      inkPath.length = 0; accPath.length = 0;

      const e = 1.5, flow = o.style === 'flow', sf = 1 / (Math.max(W, H) * 0.62);
      for (let i = 0; i < ps.length; i++) {
        const p = ps[i];
        let b = p.b;
        // Which layer is the nozzle in now? Each layer slices the field at its own depth.
        if (p.y < bands[b].y0 || p.y >= bands[b].y1) { b = 0; while (b < bands.length - 1 && p.y >= bands[b].y1) b++; p.b = b; }
        const B = bands[b], z = t + B.z;
        let a;
        if (flow) {
          // Smooth streamlines: the heading is read straight from the field, so paths gather
          // into dense, hair-like bundles where the field converges.
          a = (noise(p.x * sf, p.y * sf, t * 0.6) + 0.18 * noise(p.x * sf * 2.6, p.y * sf * 2.6, t + 3.3)) * Math.PI * 1.55 + flowBase;
        } else {
        const f = (x, y) => noise(x * s, y * s, z) + 0.22 * noise(x * s * 2.7, y * s * 2.7, z + 7.1);
        const gx = f(p.x + e, p.y) - f(p.x - e, p.y), gy = f(p.x, p.y + e) - f(p.x, p.y - e);
        // Perimeters follow the contour; infill passes cross it.
        const raw = Math.atan2(gy, gx) + (p.infill ? 0 : Math.PI / 2);
        // Hold a straight run until the field has turned past most of a facet, then snap:
        // straight travel, deliberate corners.
        let diff = raw - p.h; diff -= TAU * Math.round(diff / TAU);
        p.turns *= 0.92;
        if (p.h === undefined || Math.abs(diff) > B.q * 0.62) {
          if (p.h !== undefined) p.turns += 1;
          p.h = Math.round((raw + B.rot) / B.q) * B.q - B.rot;
        }
        // A nozzle orbiting a tiny peak would scribble; lift it and start a new path.
        if (p.turns > 2.6) { spawn(p); continue; }
        a = p.h;
        }
        let vx = Math.cos(a) * p.fx, vy = Math.sin(a) * p.fx;
        let px = 0, py = 0;
        if (hasP) {
          const dx = p.x - mx, dy = p.y - my, d2 = dx * dx + dy * dy;
          if (d2 < R2) {
            const d = Math.sqrt(d2) || 1, w = (1 - d / R) * (1 - d / R);
            const ux = dx / d, uy = dy / d;
            vx = vx * (1 - w) + ux * w * 1.8;
            vy = vy * (1 - w) + uy * w * 1.8;
            const m = Math.hypot(vx, vy) || 1; vx /= m; vy /= m;
            px = ux * w * 1.6 * sp; py = uy * w * 1.6 * sp;
          }
        }
        const x0 = p.x, y0 = p.y;
        const x1 = x0 + vx * step + px, y1 = y0 + vy * step + py;
        p.age++;
        if (x1 < -2 || x1 > W + 2 || y1 < -2 || y1 > H + 2 || p.age > p.life) { spawn(p); continue; }
        p.x = x1; p.y = y1;
        (p.accent ? accPath : inkPath).push(x0, y0, x1, y1);
      }
      stroke(inkPath, rgba(col.ink, o.inkAlpha * (flow ? 0.62 : 1)), flow ? 0.55 : 0.7);
      stroke(accPath, rgba(col.accent, o.accentAlpha * (flow ? 0.5 : 1)), flow ? 0.7 : 0.9);
      steps++;
    }

    function stroke(arr, style, lw) {
      if (!arr.length) return;
      ctx.beginPath();
      for (let i = 0; i < arr.length; i += 4) { ctx.moveTo(arr[i], arr[i + 1]); ctx.lineTo(arr[i + 2], arr[i + 3]); }
      ctx.strokeStyle = style; ctx.lineWidth = lw; ctx.stroke();
    }

    rebuild();

    return {
      step() { advance(true); },
      steps: () => steps,
      set(next) {
        const rebuildKeys = ['seed', 'style', 'lines', 'width', 'height', 'palette', 'colors', 'transparent'];
        // Colour-only changes restyle without rebuilding.
        let needs = false;
        for (const k in next) { if (rebuildKeys.includes(k) && JSON.stringify(o[k]) !== JSON.stringify(next[k])) needs = true; o[k] = next[k]; }
        if (needs) rebuild();
      },
      recolor(next) { Object.assign(o, next); },   // change colours without rebuilding (theme switch)
      resize() { rebuild(); },
      pointer(x, y) { if (x === null || x === undefined) { mx = my = null; } else { mx = x; my = y; } },
      get options() { return Object.assign({}, o); }
    };
  }

  global.Laminar = {create, PALETTES};
})(typeof window !== 'undefined' ? window : globalThis);
