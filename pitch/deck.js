/* خَتْم — pitch deck runtime. Works from file:// with no internet. */
"use strict";
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const K = window.KHATM;
const isPresenter = location.hash === "#presenter";

/* ============================================================ presenter window */
if (isPresenter) {
  document.body.className = "presenter";
  document.body.innerHTML = `<div class="pv">
    <main><p class="now" id="pvNow"></p><h1 id="pvTitle">بانتظار العرض…</h1><div class="notes" id="pvNotes">افتح هذي النافذة بالضغط على P من نافذة العرض.</div></main>
    <aside><div class="timer" id="pvTimer">00:00</div>
      <div class="next">الشريحة الجاية<b id="pvNext">—</b></div>
      <button id="pvPrev">السابقة</button><button id="pvNextBtn">الجاية</button><button id="pvReset">تصفير الوقت</button></aside></div>`;
  let t0 = null;
  setInterval(() => { if (!t0) return; const s = Math.floor((Date.now() - t0) / 1000); $("#pvTimer").textContent = `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`; }, 250);
  window.addEventListener("message", (e) => {
    const d = e.data || {}; if (d.type !== "state") return;
    if (!t0 && d.i > 0) t0 = Date.now();
    $("#pvNow").textContent = `شريحة ${d.i + 1} من ${d.n}`; $("#pvTitle").textContent = d.title; $("#pvNotes").textContent = d.notes; $("#pvNext").textContent = d.next;
  });
  const send = (cmd) => window.opener && window.opener.postMessage({ type: "cmd", cmd }, "*");
  $("#pvPrev").onclick = () => send("prev"); $("#pvNextBtn").onclick = () => send("next"); $("#pvReset").onclick = () => { t0 = Date.now(); };
  document.addEventListener("keydown", (e) => {
    if (["ArrowRight", "ArrowDown", "PageDown", " ", "Enter"].includes(e.key)) { e.preventDefault(); send("next"); }
    if (["ArrowLeft", "ArrowUp", "PageUp", "Backspace"].includes(e.key)) { e.preventDefault(); send("prev"); }
  });
  send("hello");
  throw new Error("presenter mode");   // stop the rest of the deck script
}

/* ============================================================ stage scaling */
const stage = $("#stage");
function fit() { const s = Math.min(innerWidth / 1920, innerHeight / 1080); stage.style.transform = `translate(-50%, -50%) scale(${s})`; }
addEventListener("resize", fit); fit();

/* ============================================================ navigation */
const slides = $$(".slide");
let cur = -1, presenterWin = null;
$$(".pn").forEach((el) => { const i = slides.indexOf(el.closest(".slide")); el.textContent = String(i - 1); });

function state() {
  const s = slides[cur], nx = slides[cur + 1];
  return { type: "state", i: cur, n: slides.length, title: s.dataset.title || "", notes: s.dataset.notes || "", next: nx ? nx.dataset.title : "— النهاية —" };
}
function go(i, instant = false) {
  i = Math.max(0, Math.min(slides.length - 1, i));
  if (i === cur) return;
  const prev = slides[cur], next = slides[i], forward = i > cur;
  if (prev) { prev.classList.remove("on"); leave(prev); }
  // restart entrance animations
  next.classList.remove("on"); void next.offsetWidth; next.classList.add("on");
  enter(next);
  if (!instant && cur >= 0 && !next.classList.contains("black") && !prev.classList.contains("black")) thread(forward);
  cur = i;
  history.replaceState(null, "", "#" + (i + 1));
  $("#progress").style.width = `${(cur / (slides.length - 1)) * 100}%`;
  $("#progress").style.opacity = next.classList.contains("black") ? 0 : 1;
  $("#dust").style.opacity = next.classList.contains("black") || next.classList.contains("light") || next.classList.contains("gold") ? 0 : .8;
  if (presenterWin && !presenterWin.closed) presenterWin.postMessage(state(), "*");
}
const nextSlide = () => go(cur + 1), prevSlide = () => go(cur - 1);

document.addEventListener("keydown", (e) => {
  if (["ArrowRight", "ArrowDown", "PageDown", " ", "Enter", "n"].includes(e.key)) { e.preventDefault(); nextSlide(); }
  else if (["ArrowLeft", "ArrowUp", "PageUp", "Backspace", "p_"].includes(e.key)) { e.preventDefault(); prevSlide(); }
  else if (e.key === "Home") go(0); else if (e.key === "End") go(slides.length - 1);
  else if (e.key === "f" || e.key === "F") { document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen().catch(() => {}); }
  else if (e.key === "p" || e.key === "P") { presenterWin = window.open(location.pathname + "#presenter", "khatm-presenter", "width=1100,height=760"); setTimeout(() => presenterWin && presenterWin.postMessage(state(), "*"), 800); }
  else if (e.key === "r" || e.key === "R") { const s = slides[cur]; leave(s); s.classList.remove("on"); void s.offsetWidth; s.classList.add("on"); enter(s); }
  else if (e.key === "?") $("#help").classList.toggle("show");
});
stage.addEventListener("click", (e) => { if (e.target.closest("a,button")) return; nextSlide(); });
addEventListener("message", (e) => { const d = e.data || {}; if (d.type !== "cmd") return;
  if (d.cmd === "next") nextSlide(); if (d.cmd === "prev") prevSlide(); if (d.cmd === "hello" && presenterWin) presenterWin.postMessage(state(), "*"); });
let hideT; addEventListener("mousemove", () => { document.body.classList.add("pointer"); clearTimeout(hideT); hideT = setTimeout(() => document.body.classList.remove("pointer"), 1800); });

/* ============================================================ per-slide life */
const live = {};
function enter(s) {
  const vid = s.dataset.video && document.getElementById(s.dataset.video);
  if (vid) { vid.currentTime = 0; vid.play().catch(() => {}); }
  $$("[data-count]", s).forEach(countUp);
  if (s.dataset.live && live[s.dataset.live]) live[s.dataset.live].start();
}
function leave(s) {
  const vid = s.dataset.video && document.getElementById(s.dataset.video);
  if (vid) vid.pause();
  if (s.dataset.live && live[s.dataset.live]) live[s.dataset.live].stop();
}

/* numbers count up: "6/6", "0/12", "140-358", "2-5" */
function countUp(el) {
  const spec = el.dataset.count, sep = spec.includes("/") ? "/" : "–";
  const [a, b] = spec.split(/[\/-]/).map(Number);
  const t0 = performance.now() + 350, dur = 1300;
  const tick = (now) => {
    const u = Math.min(1, Math.max(0, (now - t0) / dur)), e = 1 - Math.pow(1 - u, 3);
    el.textContent = sep === "/" ? `${Math.round(a * e)}/${b}` : `${Math.round(a * e)}–${Math.round(b * e)}`;
    if (u < 1) requestAnimationFrame(tick);
  };
  el.textContent = sep === "/" ? `0/${b}` : "0–0";
  requestAnimationFrame(tick);
}

/* ============================================================ gold thread transition */
function thread(forward) {
  const path = $("#threadPath"), head = $("#threadHead");
  const y0 = 300 + Math.random() * 480, y1 = 300 + Math.random() * 480, a = 140 + Math.random() * 120;
  // Arabic reading direction: the thread runs right to left going forward
  const [xs, xe] = forward ? [1990, -70] : [-70, 1990];
  const d = `M${xs},${y0} C${xs + (xe - xs) * .3},${y0 - a} ${xs + (xe - xs) * .65},${y1 + a} ${xe},${y1}`;
  path.setAttribute("d", d);
  const L = path.getTotalLength();
  path.style.transition = "none"; path.style.opacity = 1;
  path.style.strokeDasharray = `${L}`; path.style.strokeDashoffset = `${L}`;
  const t0 = performance.now(), dur = 720;
  const step = (now) => {
    const u = Math.min(1, (now - t0) / dur), e = u < .5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2;
    path.style.strokeDashoffset = `${L * (1 - e)}`;
    const p = path.getPointAtLength(L * e); head.setAttribute("cx", p.x); head.setAttribute("cy", p.y); head.setAttribute("opacity", u < 1 ? 1 : 0);
    if (u < 1) requestAnimationFrame(step);
    else { path.style.transition = "opacity .45s"; path.style.opacity = 0; }
  };
  requestAnimationFrame(step);
}

/* ============================================================ ambient dust */
(function dust() {
  const c = $("#dust"), x = c.getContext("2d"); c.width = 1920; c.height = 1080;
  const P = Array.from({ length: 46 }, () => ({ x: Math.random() * 1920, y: Math.random() * 1080, d: Math.random(), vx: (Math.random() - .5) * .25, vy: -.15 - Math.random() * .35, ph: Math.random() * 6.3 }));
  const frame = (t) => {
    x.clearRect(0, 0, 1920, 1080);
    for (const p of P) {
      p.x = (p.x + p.vx + 1920) % 1920; p.y = (p.y + p.vy + 1080) % 1080;
      const r = 1.2 + p.d * p.d * 22, a = (.05 + (1 - p.d) * .16) * (.6 + .4 * Math.sin(t / 900 + p.ph)) / (1 + p.d * 2);
      const g = x.createRadialGradient(p.x, p.y, 0, p.x, p.y, r);
      g.addColorStop(0, `rgba(255,232,180,${a})`); g.addColorStop(1, "rgba(231,203,126,0)");
      x.fillStyle = g; x.fillRect(p.x - r, p.y - r, r * 2, r * 2);
    }
    requestAnimationFrame(frame);
  };
  requestAnimationFrame(frame);
})();

/* ============================================================ live stitches (the engine's real keypoints) */
live.stitches = (function () {
  const c = $("#stitches"), x = c.getContext("2d"); c.width = 1920; c.height = 1080;
  const img = new Image(); img.src = K.collarData;
  const S = 1920 / K.collar[0];                         // image covers the stage
  const pts = K.points.map(([px, py]) => [px * S, py * S]);
  const xs = pts.map((p) => p[0]), minx = Math.min(...xs), maxx = Math.max(...xs);
  let cx = 0, cy = 0; pts.forEach(([a, b]) => { cx += a; cy += b; }); cx /= pts.length; cy /= pts.length;
  const order = pts.map((p, i) => ({ i, r: Math.hypot(p[0] - cx, p[1] - cy), a: Math.atan2(p[1] - cy, p[0] - cx) })).sort((p, q) => p.r - q.r);
  const target = []; order.forEach((o, k) => { target[o.i] = { a: o.a, r: 50 + Math.floor(k / pts.length * 5) * 34 + ((o.i * 37) % 13 - 6) }; });
  const SX = 760, SY = 520;                              // where the seal forms
  const ignite = (px) => .3 + (maxx + 60 - px) / (maxx - minx + 120) * 1.8;
  let raf = 0, t0 = 0;
  const ease = (u) => u < .5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2;
  const seg = (t, a, b) => Math.min(1, Math.max(0, (t - a) / (b - a)));
  function dot(px, py, a, s = 1) {
    const R = 15 * s, g = x.createRadialGradient(px, py, 0, px, py, R);
    g.addColorStop(0, `rgba(255,246,220,${a})`); g.addColorStop(.2, `rgba(240,205,120,${a * .75})`); g.addColorStop(1, "rgba(201,162,74,0)");
    x.fillStyle = g; x.fillRect(px - R, py - R, R * 2, R * 2);
  }
  function frame(now) {
    const t = (now - t0) / 1000;
    x.globalCompositeOperation = "source-over"; x.fillStyle = "#0E0C0A"; x.fillRect(0, 0, 1920, 1080);
    const lift = seg(t, 4.2, 5.6);
    if (img.complete) { x.globalAlpha = .62 * (1 - lift * .7); x.drawImage(img, 0, 0, 1920, 1080); x.globalAlpha = 1; }
    // scan: right of the line is read; the cloth goes darker
    const lx = 1920 - seg(t, .3, 2.1) * 2100;
    x.fillStyle = "rgba(8,7,6,.45)"; x.fillRect(Math.max(0, lx), 0, 1920, 1080);
    if (t < 2.4) { const g = x.createLinearGradient(lx - 8, 0, lx + 8, 0); g.addColorStop(0, "rgba(255,230,170,0)"); g.addColorStop(.5, "rgba(255,240,200,.95)"); g.addColorStop(1, "rgba(255,230,170,0)"); x.fillStyle = g; x.fillRect(lx - 8, 0, 16, 1080); }
    // readable fade for the overlay text
    let g = x.createLinearGradient(0, 0, 0, 1080); g.addColorStop(0, "rgba(14,12,10,.85)"); g.addColorStop(.28, "rgba(14,12,10,0)"); g.addColorStop(.72, "rgba(14,12,10,0)"); g.addColorStop(1, "rgba(14,12,10,.9)");
    x.fillStyle = g; x.fillRect(0, 0, 1920, 1080);
    // points: ignite, connect, then lift into the seal
    const rot = (t - 4.2) * .12;
    const pos = pts.map(([px, py], i) => {
      const d0 = (i % 17) / 17 * .5, u = ease(seg(t, 4.2 + d0, 5.4 + d0));
      const tg = target[i], a = tg.a + rot * (tg.r > 120 ? 1 : -1);
      const bx = SX + Math.cos(a) * tg.r, by = SY + Math.sin(a) * tg.r;
      return [px + (bx - px) * u, py + (by - py) * u - Math.sin(Math.PI * u) * 40, seg(t, ignite(px), ignite(px) + .15)];
    });
    x.globalCompositeOperation = "lighter"; x.lineWidth = 1.2;
    K.edges.forEach(([i, j], k) => {
      const t1 = Math.max(ignite(pts[i][0]), ignite(pts[j][0])) + .5 + (k % 7) * .05, u = seg(t, t1, t1 + .4);
      if (u <= 0) return; const [x0, y0] = pos[i], [x1, y1] = pos[j];
      x.strokeStyle = "rgba(231,203,126,.35)"; x.beginPath(); x.moveTo(x0, y0); x.lineTo(x0 + (x1 - x0) * u, y0 + (y1 - y0) * u); x.stroke();
    });
    pos.forEach(([px, py, on], i) => { if (on > 0) dot(px, py, on, 1 + Math.sin(Math.PI * seg(t, 4.2, 5.6)) * .5); const r = seg(t, ignite(pts[i][0]), ignite(pts[i][0]) + .6); if (r > 0 && r < 1) { x.strokeStyle = `rgba(231,203,126,${(1 - r) * .7})`; x.beginPath(); x.arc(pts[i][0], pts[i][1], 4 + r * 24, 0, 7); x.stroke(); } });
    // seal rings stitch closed
    const sp = seg(t, 5.0, 6.4);
    if (sp > 0) {
      x.lineCap = "round";
      [[228, [12, 8], 1.8, 1], [244, [], 1, -1], [36, [5, 5], 1.2, -1]].forEach(([r, dash, w, dir], k) => {
        const p = ease(Math.min(1, Math.max(0, sp * 1.3 - k * .15))); if (p <= 0) return;
        x.save(); x.translate(SX, SY); x.rotate(rot * dir - Math.PI / 2); x.setLineDash(dash); x.lineWidth = w; x.strokeStyle = "rgba(231,203,126,.85)";
        x.beginPath(); x.arc(0, 0, r, Math.PI * 2 * (1 - p), Math.PI * 2); x.stroke(); x.restore();
      });
      x.setLineDash([]);
      dot(SX, SY, ease(seg(t, 5.6, 6.6)) * .5, 7);
    }
    x.globalCompositeOperation = "source-over";
    raf = requestAnimationFrame(frame);
  }
  return { start() { cancelAnimationFrame(raf); t0 = performance.now(); raf = requestAnimationFrame(frame); }, stop() { cancelAnimationFrame(raf); } };
})();

/* ============================================================ 3D hood (future concept) */
live.cone = (function () {
  const canvas = $("#cone");
  if (!window.THREE) return { start() {}, stop() {} };
  const T = THREE;
  const r = new T.WebGLRenderer({ canvas, antialias: true, alpha: true });
  r.setPixelRatio(Math.min(2, devicePixelRatio)); r.setSize(1920, 1080, false);
  r.outputEncoding = T.sRGBEncoding; r.toneMapping = T.ACESFilmicToneMapping;
  const scene = new T.Scene();
  const cam = new T.PerspectiveCamera(30, 1920 / 1080, 1, 5000);
  scene.add(new T.HemisphereLight(0xfff1d6, 0x1a1410, .55));
  const key = new T.DirectionalLight(0xffe8c0, 1.1); key.position.set(-300, 500, 300); scene.add(key);
  const rim = new T.DirectionalLight(0xc9a24a, .8); rim.position.set(400, 200, -300); scene.add(rim);

  const world = new T.Group(); world.position.set(-260, -60, 0); scene.add(world);
  // the bisht: the real collar photo on the table
  const tex = new T.TextureLoader().load(K.collarData); tex.encoding = T.sRGBEncoding;
  const cloth = new T.Mesh(new T.PlaneGeometry(520, 292), new T.MeshStandardMaterial({ map: tex, roughness: .8, metalness: .1 }));
  cloth.rotation.x = -Math.PI / 2; world.add(cloth);
  // hollow frustum shell, 150x120 at the bottom, 70x70 at the top, 150 mm tall (hardware/cone.py)
  const H = 150, B = [75, 60], Tp = [35, 35];
  const v = [[-B[0], 0, -B[1]], [B[0], 0, -B[1]], [B[0], 0, B[1]], [-B[0], 0, B[1]], [-Tp[0], H, -Tp[1]], [Tp[0], H, -Tp[1]], [Tp[0], H, Tp[1]], [-Tp[0], H, Tp[1]]];
  const faces = [[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]];
  const pos = []; faces.forEach(([a, b, c, d]) => pos.push(...v[a], ...v[b], ...v[c], ...v[a], ...v[c], ...v[d]));
  const g = new T.BufferGeometry(); g.setAttribute("position", new T.Float32BufferAttribute(pos, 3)); g.computeVertexNormals();
  const shellMat = new T.MeshStandardMaterial({ color: 0x4a3c28, roughness: .5, metalness: .3, side: T.DoubleSide, transparent: true, opacity: .62 });
  const shell = new T.Mesh(g, shellMat);
  const edges = new T.LineSegments(new T.EdgesGeometry(g), new T.LineBasicMaterial({ color: 0xf3dc98 }));
  const hood = new T.Group(); hood.add(shell, edges); world.add(hood);
  // gold rods along the frame edges so the hood reads clearly on a dark stage
  const rodMat = new T.MeshStandardMaterial({ color: 0xc9a24a, emissive: 0x6b5220, metalness: .7, roughness: .35 });
  const rod = (a, b) => { const A = new T.Vector3(...a), Bv = new T.Vector3(...b), len = A.distanceTo(Bv);
    const m = new T.Mesh(new T.CylinderGeometry(1.3, 1.3, len, 8), rodMat); m.position.copy(A).add(Bv).multiplyScalar(.5);
    m.quaternion.setFromUnitVectors(new T.Vector3(0, 1, 0), Bv.clone().sub(A).normalize()); hood.add(m); };
  [[0, 1], [1, 2], [2, 3], [3, 0], [4, 5], [5, 6], [6, 7], [7, 4], [0, 4], [1, 5], [2, 6], [3, 7]].forEach(([a, b]) => rod(v[a], v[b]));
  // top plate with the camera window
  const sh = new T.Shape(); sh.moveTo(-55, -55); sh.lineTo(55, -55); sh.lineTo(55, 55); sh.lineTo(-55, 55); sh.lineTo(-55, -55);
  const hole = new T.Path(); hole.moveTo(-30, -30); hole.lineTo(30, -30); hole.lineTo(30, 30); hole.lineTo(-30, 30); hole.lineTo(-30, -30); sh.holes.push(hole);
  const plate = new T.Mesh(new T.ExtrudeGeometry(sh, { depth: 3, bevelEnabled: false }), new T.MeshStandardMaterial({ color: 0x2a231a, roughness: .5, metalness: .3 }));
  plate.rotation.x = -Math.PI / 2; plate.position.y = H; hood.add(plate);
  plate.add(new T.LineSegments(new T.EdgesGeometry(plate.geometry), new T.LineBasicMaterial({ color: 0xe7cb7e, transparent: true, opacity: .6 })));
  // LED strip inside, near the top
  const ledMat = new T.MeshBasicMaterial({ color: 0x3a2f1c });
  const ring = new T.Mesh(new T.TorusGeometry(40, 1.6, 8, 4), ledMat); ring.rotation.x = Math.PI / 2; ring.rotation.z = Math.PI / 4; ring.position.y = H - 14; hood.add(ring);
  const led = new T.PointLight(0xfff0d0, 0, 420, 1.6); led.position.y = H - 20; hood.add(led);
  // the light the camera sees: a soft beam from the window down to the zari
  const beam = new T.Mesh(new T.CylinderGeometry(22, 70, H - 4, 4, 1, true), new T.MeshBasicMaterial({ color: 0xffe6a8, transparent: true, opacity: 0, side: T.DoubleSide, depthWrite: false, blending: T.AdditiveBlending }));
  beam.rotation.y = Math.PI / 4; beam.position.y = H / 2; hood.add(beam);
  // the phone lying on the plate, camera over the window
  const phone = new T.Group();
  const body = new T.Mesh(new T.BoxGeometry(76, 8, 160), new T.MeshStandardMaterial({ color: 0x0b0a09, roughness: .35, metalness: .6 }));
  const screen = new T.Mesh(new T.PlaneGeometry(70, 152), new T.MeshStandardMaterial({ color: 0x0e0c0a, emissive: 0xc9a24a, emissiveIntensity: .0, roughness: .2 }));
  screen.rotation.x = -Math.PI / 2; screen.position.y = 4.1;
  const bump = new T.Mesh(new T.CylinderGeometry(9, 9, 2, 24), new T.MeshStandardMaterial({ color: 0x222222, metalness: .8, roughness: .3 })); bump.position.set(0, -5, -40);
  phone.add(body, screen, bump); phone.position.set(0, H + 3 + 4, 40); hood.add(phone);
  const pedestal = new T.Mesh(new T.CircleGeometry(420, 64), new T.MeshBasicMaterial({ color: 0x0e0c0a, transparent: true, opacity: 0 })); scene.add(pedestal);

  let raf = 0, t0 = 0;
  const seg = (t, a, b) => Math.min(1, Math.max(0, (t - a) / (b - a)));
  const ease = (u) => 1 - Math.pow(1 - u, 3);
  function frame(now) {
    const t = (now - t0) / 1000;
    const orbit = -0.9 + ease(seg(t, 0, 2.2)) * .5 + t * .07;
    const R = 820 - ease(seg(t, 0, 2.2)) * 140;
    cam.position.set(world.position.x + Math.sin(orbit) * R, 430 - ease(seg(t, 0, 2.2)) * 90, Math.cos(orbit) * R);
    cam.lookAt(world.position.x, 70, 0);
    phone.position.y = H + 7 + (1 - ease(seg(t, .8, 1.8))) * 160;
    const on = ease(seg(t, 2.1, 2.7));
    led.intensity = on * 2.4; ledMat.color.setRGB(.23 + on * .77, .18 + on * .76, .11 + on * .7);
    beam.material.opacity = ease(seg(t, 2.6, 3.4)) * .11;
    screen.material.emissiveIntensity = ease(seg(t, 1.8, 2.4)) * .35;
    r.render(scene, cam);
    raf = requestAnimationFrame(frame);
  }
  return { start() { cancelAnimationFrame(raf); t0 = performance.now(); raf = requestAnimationFrame(frame); }, stop() { cancelAnimationFrame(raf); } };
})();

/* steps beside the phone follow the video */
(function syncSteps() {
  const v = document.getElementById("live"); if (!v) return;
  const items = [...document.querySelectorAll(".vsteps li")];
  const tick = () => { const t = v.currentTime; items.forEach((li) => li.classList.toggle("now", t >= +li.dataset.from && t < +li.dataset.to)); };
  v.addEventListener("timeupdate", tick); v.addEventListener("seeked", tick); setInterval(tick, 200);
})();

/* ============================================================ start */
const startAt = parseInt(location.hash.slice(1), 10);
go(Number.isFinite(startAt) ? startAt - 1 : 0, true);
