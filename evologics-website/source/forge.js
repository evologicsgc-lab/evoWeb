/* ===== Forge: one part, three stages (three.js r128) ===== */
(() => {
  const sec = document.getElementById('forge');
  if (!sec) return;
  const steps = [...sec.querySelectorAll('.forge-step')];
  const tabs = [...sec.querySelectorAll('.forge-tabs button')];
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const smooth = (a, b, v) => { const t = clamp((v - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
  let progress = 0, stage = -1, scene = null;

  // Scroll position inside the tall section → 0..1
  const measure = () => {
    const r = sec.getBoundingClientRect(), run = r.height - innerHeight;
    progress = run > 0 ? clamp(-r.top / run, 0, 1) : 0;
    const s = progress < 0.34 ? 0 : progress < 0.68 ? 1 : 2;
    if (s !== stage) {
      stage = s;
      steps.forEach((el, i) => el.classList.toggle('on', i === s));
      tabs.forEach((b, i) => { if (i === s) b.setAttribute('aria-current', 'step'); else b.removeAttribute('aria-current'); });
    }
    tabs.forEach((b, i) => b.style.setProperty('--fill', clamp((progress - i / 3) * 3, 0, 1).toFixed(3)));
    if (scene) scene.request();
  };
  tabs.forEach((b, i) => b.addEventListener('click', () => {
    const run = sec.offsetHeight - innerHeight;
    const top = sec.getBoundingClientRect().top + scrollY + run * (i / 3 + 0.16);
    scrollTo({top, behavior: reduced.matches ? 'auto' : 'smooth'});
  }));
  addEventListener('scroll', measure, {passive: true});
  addEventListener('resize', measure);
  measure();

  function start() {
    const THREE = window.THREE;
    const C = hex => new THREE.Color(hex).convertSRGBToLinear();   // brand colours are sRGB
    const canvas = document.getElementById('forgeCanvas');
    let renderer;
    try { renderer = new THREE.WebGLRenderer({canvas, antialias: true, alpha: true}); }
    catch (e) { sec.classList.add('no-gl'); return; }
    renderer.setPixelRatio(Math.min(2, devicePixelRatio || 1));
    renderer.outputEncoding = THREE.sRGBEncoding;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.05;

    const sc = new THREE.Scene();
    const cam = new THREE.PerspectiveCamera(30, 1, 0.1, 50);

    // ---- Geometry: a helical spur gear with a hub, bore and spoke windows ----
    const T = 20, rp = 1, m = (2 * rp) / T, ra = rp + m, rf = rp - 1.25 * m, H = 0.62, TWIST = 0.42;
    const shape = new THREE.Shape();
    const per = Math.PI * 2 / T;
    const prof = [[-0.5, rf], [-0.3, rf], [-0.2, rp], [-0.11, ra], [0.11, ra], [0.2, rp], [0.3, rf]];
    for (let i = 0; i < T; i++) for (let k = 0; k < prof.length; k++) {
      const a = (i + prof[k][0]) * per, r = prof[k][1];
      const x = r * Math.cos(a), y = r * Math.sin(a);
      if (i === 0 && k === 0) shape.moveTo(x, y); else shape.lineTo(x, y);
    }
    shape.closePath();
    const bore = new THREE.Path(); bore.absarc(0, 0, 0.2, 0, Math.PI * 2, true); shape.holes.push(bore);
    for (let k = 0; k < 6; k++) {
      const a = k * Math.PI / 3 + Math.PI / 6, c = 0.55;
      const hole = new THREE.Path(); hole.absarc(c * Math.cos(a), c * Math.sin(a), 0.16, 0, Math.PI * 2, true); shape.holes.push(hole);
    }
    const geo = new THREE.ExtrudeGeometry(shape, {depth: H, steps: 40, curveSegments: 28, bevelEnabled: true, bevelThickness: 0.025, bevelSize: 0.022, bevelSegments: 2});
    geo.translate(0, 0, -H / 2);
    geo.rotateX(-Math.PI / 2);                    // build direction = +Y
    // Twist around Y in proportion to height (positions and normals).
    const pos = geo.attributes.position, nor = geo.attributes.normal;
    for (let i = 0; i < pos.count; i++) {
      const y = pos.getY(i), a = (y / H) * TWIST, c = Math.cos(a), s = Math.sin(a);
      const x = pos.getX(i), z = pos.getZ(i); pos.setXYZ(i, x * c - z * s, y, x * s + z * c);
      const nx = nor.getX(i), nz = nor.getZ(i); nor.setXYZ(i, nx * c - nz * s, nor.getY(i), nx * s + nz * c);
    }
    geo.computeBoundingBox();
    const yMin = geo.boundingBox.min.y, yMax = geo.boundingBox.max.y;

    // ---- Material: plastic with layer ridges, a rising build plane and copper cross-section ----
    const makeU = () => ({
      uBuild: {value: yMin - 0.01}, uLayer: {value: 0.03}, uRidge: {value: 0.9},
      uCap: {value: C('#B66B45')}, uHot: {value: C('#E2A27A')}, uTop: {value: yMax}
    });
    const makeMat = U => {
    const mat = new THREE.MeshStandardMaterial({color: C('#C2C2BD'), roughness: 0.5, metalness: 0.05, side: THREE.DoubleSide});
      mat.onBeforeCompile = sh => {
        Object.assign(sh.uniforms, U);
        sh.vertexShader = sh.vertexShader
          .replace('#include <common>', '#include <common>\nvarying vec3 vObj;\nvarying vec3 vUp;')
          .replace('#include <begin_vertex>', '#include <begin_vertex>\nvObj = position;\nvUp = normalize(normalMatrix * vec3(0.0, 1.0, 0.0));');
        sh.fragmentShader = sh.fragmentShader
          .replace('#include <common>', '#include <common>\nvarying vec3 vObj;\nvarying vec3 vUp;\nuniform float uBuild, uLayer, uRidge, uTop;\nuniform vec3 uCap, uHot;')
          .replace('void main() {', 'void main() {\n  if (vObj.y > uBuild) discard;')
          .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\n  float ph = vObj.y / uLayer * 6.2831853;\n  normal = normalize(normal + vUp * sin(ph) * 0.35 * uRidge * (1.0 - abs(dot(normal, vUp))));')
          .replace('#include <dithering_fragment>', `#include <dithering_fragment>
  if (!gl_FrontFacing) {
      // Looking into the cut: the layer being made, in copper.
      float v = 0.78 + 0.22 * sin(vObj.x * 40.0 + vObj.z * 40.0);
      gl_FragColor = vec4(uCap * v, 1.0);
  }
  float edge = 1.0 - smoothstep(0.0, 0.018, uBuild - vObj.y);
  if (uBuild < uTop) gl_FragColor.rgb = mix(gl_FragColor.rgb, uHot, edge * 0.85);`);
      };
      return mat;
    };
    const U = makeU();
    const mat = makeMat(U);
    const part = new THREE.Mesh(geo, mat);

    // Wireframe of the model (the design file), clipped to show only what is not yet built.
    const edges = new THREE.LineSegments(new THREE.EdgesGeometry(geo, 30), new THREE.LineBasicMaterial({color: C('#B7B7B2'), transparent: true, opacity: 0.9}));
    const grid = new THREE.Group(); grid.add(part); grid.add(edges);
    // Build plate: a thin disc of light lines under the part.
    const plate = new THREE.Mesh(new THREE.CircleGeometry(1.5, 96), new THREE.MeshBasicMaterial({color: C('#222222'), transparent: true, opacity: 0.0}));
    plate.rotation.x = -Math.PI / 2; plate.position.y = yMin - 0.005;
    const rings = new THREE.Group();
    for (let r = 0.4; r <= 1.45; r += 0.26) {
      const g = new THREE.RingGeometry(r, r + 0.004, 128); const ln = new THREE.Mesh(g, new THREE.MeshBasicMaterial({color: C('#B7B7B2'), transparent: true, opacity: 0.12, side: THREE.DoubleSide}));
      ln.rotation.x = -Math.PI / 2; ln.position.y = yMin - 0.004; rings.add(ln);
    }
    const rig = new THREE.Group(); rig.add(grid); rig.add(plate); rig.add(rings);
    sc.add(rig);

    // Lights: soft key, cool fill, warm copper rim from behind.
    sc.add(new THREE.HemisphereLight(0xf5f5f2, 0x171717, 0.55));
    const key = new THREE.DirectionalLight(0xffffff, 1.45); key.position.set(-3, 5, 4); sc.add(key);
    const fill = new THREE.DirectionalLight(0xdfe3e8, 0.45); fill.position.set(4, 1, 3); sc.add(fill);
    const rim = new THREE.DirectionalLight(0xd08a63, 1.25); rim.position.set(2.5, 2.2, -4); sc.add(rim);

    // Pointer tilt
    let tx = 0, ty = 0, cx = 0, cy = 0;
    sec.addEventListener('pointermove', e => { const r = sec.getBoundingClientRect(); tx = (e.clientX / innerWidth - 0.5); ty = ((e.clientY - Math.max(0, r.top)) / innerHeight - 0.5); }, {passive: true});
    sec.addEventListener('pointerleave', () => { tx = ty = 0; });

    const size = () => {
      const w = canvas.clientWidth, h = canvas.clientHeight;
      if (!w || !h) return;
      renderer.setSize(w, h, false);
      cam.aspect = w / h;
      const narrow = w / h < 1;
      cam.position.set(0, narrow ? 2.3 : 2.2, narrow ? 6.1 : 5.6);
      cam.lookAt(0, -0.05, 0);
      cam.updateProjectionMatrix();
    };
    new ResizeObserver(() => { size(); scene.request(); }).observe(canvas);

    let visible = false, raf = 0, last = performance.now(), spin = 0;
    const draw = now => {
      raf = 0;
      const dt = Math.min(0.05, (now - last) / 1000); last = now;
      const p = progress;
      // Stage mapping
      const build = smooth(0.24, 0.7, p);                 // 0 = only the model, 1 = fully built
      U.uBuild.value = build >= 1 ? yMax + 0.1 : yMin - 0.01 + (yMax - yMin + 0.02) * build;
      U.uRidge.value = 1.0 - 0.75 * smooth(0.72, 0.95, p); // layer lines soften as the part is finished
      U.uLayer.value = 0.03 - 0.012 * smooth(0.72, 0.95, p);
      edges.material.opacity = 0.9 * (1 - smooth(0.66, 0.84, p));
      edges.visible = edges.material.opacity > 0.01;
      plate.material.opacity = 0.9 * smooth(0.18, 0.3, p) * (1 - smooth(0.8, 0.95, p));
      rings.children.forEach(r => r.material.opacity = 0.12 * (1 - smooth(0.8, 0.95, p)));
      // Motion: slow idle spin plus a scroll-coupled turn; a gentle tilt towards the cursor.
      spin += dt * (reduced.matches ? 0.06 : 0.18);
      cx += (tx - cx) * 0.06; cy += (ty - cy) * 0.06;
      rig.rotation.y = spin + p * Math.PI * 1.1 + cx * 0.5;
      rig.rotation.x = 0.08 + cy * 0.22;
      rig.position.y = 0.05 * Math.sin(spin * 1.3);
      renderer.render(sc, cam);
      const moving = true;
      if (visible && !document.hidden && moving) raf = requestAnimationFrame(draw);
    };
    scene = {request() { if (!raf && visible) raf = requestAnimationFrame(draw); }};
    new IntersectionObserver(([en]) => { visible = en.isIntersecting; last = performance.now(); scene.request(); }, {rootMargin: '100px'}).observe(sec);
    document.addEventListener('visibilitychange', () => scene.request());
    size(); measure();
    visible = sec.getBoundingClientRect().top < innerHeight && sec.getBoundingClientRect().bottom > 0;
    scene.request();
    window.evologicsForge = {renderer, U};
    startMini(THREE, C, geo, yMin, yMax, makeU, makeMat);
  }

  // ---- Hero: a small 3D viewer of the finished gear that visitors can drag to turn ----
  function startMini(THREE, C, geo, yMin, yMax, makeU, makeMat) {
    const box = document.getElementById('miniView'), canvas = document.getElementById('miniCanvas');
    if (!box || !canvas) return;
    let r;
    try { r = new THREE.WebGLRenderer({canvas, antialias: true, alpha: true}); } catch (e) { box.classList.add('no-gl'); return; }
    r.setPixelRatio(Math.min(2, devicePixelRatio || 1));
    r.outputEncoding = THREE.sRGBEncoding; r.toneMapping = THREE.ACESFilmicToneMapping;
    const s2 = new THREE.Scene(), cam = new THREE.PerspectiveCamera(32, 1, 0.1, 50);
    const U = makeU(); U.uBuild.value = yMax + 0.1; U.uRidge.value = 0.45; U.uLayer.value = 0.02;
    const mat = makeMat(U);
    // Industrial black on the light page, soft silver on the dark one.
    const tone = () => {
      const dark = document.documentElement.dataset.theme === 'dark';
      mat.color.copy(C(dark ? '#C9C9C4' : '#3A3A3A')); mat.roughness = dark ? 0.5 : 0.42;
      loop();
    };
    const mesh = new THREE.Mesh(geo, mat);
    const rig = new THREE.Group(); rig.add(mesh); s2.add(rig);
    s2.add(new THREE.HemisphereLight(0xf5f5f2, 0x171717, 0.6));
    const k = new THREE.DirectionalLight(0xffffff, 1.6); k.position.set(-3, 5, 4); s2.add(k);
    const f2 = new THREE.DirectionalLight(0xffffff, 0.5); f2.position.set(4, 1, 3); s2.add(f2);
    const rim = new THREE.DirectionalLight(0xd08a63, 2.0); rim.position.set(3, 2, -4); s2.add(rim);
    const size = () => {
      const w = canvas.clientWidth, h = canvas.clientHeight; if (!w || !h) return;
      r.setSize(w, h, false); cam.aspect = w / h;
      const d = Math.max(4.7, 1.3 / (Math.tan(16 * Math.PI / 180) * (w / h)));   // keep the whole gear in frame
      cam.position.set(0, d * 0.46, d); cam.lookAt(0, -0.05, 0); cam.updateProjectionMatrix();
    };
    new ResizeObserver(size).observe(canvas);
    // Drag to turn, with a little inertia; slow idle turn otherwise.
    let ry = 0.6, rx = 0.42, vy = 0, vx = 0, drag = null, visible = false, raf = 0, last = performance.now();
    box.addEventListener('pointerdown', e => { drag = {x: e.clientX, y: e.clientY}; box.setPointerCapture(e.pointerId); });
    box.addEventListener('pointermove', e => {
      if (!drag) return;
      const dx = e.clientX - drag.x, dy = e.clientY - drag.y; drag = {x: e.clientX, y: e.clientY};
      vy = dx * 0.012; vx = dy * 0.008; ry += vy; rx = Math.max(-0.4, Math.min(1.1, rx + vx)); loop();
    });
    const end = () => { drag = null; };
    let tx = 0, ty = 0, cx = 0, cy = 0;
    const hero = document.getElementById('hero') || box;
    hero.addEventListener('pointermove', e => { if (drag) return; tx = e.clientX / innerWidth - 0.5; ty = e.clientY / innerHeight - 0.5; loop(); }, {passive: true});
    hero.addEventListener('pointerleave', () => { tx = ty = 0; });
    box.addEventListener('pointerup', end); box.addEventListener('pointercancel', end);
    function frame(now) {
      raf = 0;
      const dt = Math.min(0.05, (now - last) / 1000); last = now;
      if (!drag) { ry += vy + dt * (reduced.matches ? 0.12 : 0.35); vy *= 0.94; }
      cx += (tx - cx) * 0.05; cy += (ty - cy) * 0.05;
      rig.rotation.y = ry + cx * 0.6; rig.rotation.x = rx + cy * 0.3;
      rig.position.y = 0.04 * Math.sin(now / 1400);
      r.render(s2, cam);
      loop();
    }
    function loop() { if (!raf && visible && !document.hidden) raf = requestAnimationFrame(frame); }
    new IntersectionObserver(([en]) => { visible = en.isIntersecting; last = performance.now(); loop(); }).observe(box);
    document.addEventListener('visibilitychange', loop);
    new MutationObserver(tone).observe(document.documentElement, {attributes: true, attributeFilter: ['data-theme']});
    tone(); size(); loop();
  }

  const boot = () => {
    if (window.THREE) start();
    else { sec.classList.add('no-gl'); const v = document.getElementById('miniView'); if (v) v.classList.add('no-gl'); }
  };
  if (document.readyState === 'complete') boot(); else addEventListener('load', boot);
})();
