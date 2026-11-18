/* خَتْم — launch ad (20 s, 1920x1080). Deterministic: renderFrame(t) always draws the same image for the same t.
 *
 * Story (seconds):
 *  0.0– 4.2  THREAD    macro of the real collar zari, light runs across the metal thread (right to left)
 *  3.9– 8.0  PROBLEM   a paper certificate hangs on the bisht, slips off and lands on another piece
 *  8.0–14.0  KHATM     a scan reads the zari only, the engine's real keypoints ignite, link up,
 *                      then lift off the cloth and close into a seal: the bisht's fingerprint
 * 14.0–17.0  VERIFY    reference vs. a new phone capture, the same stitches meet, the seal locks: «مطابق»
 * 17.0–20.0  LOGO      the seal stamps, its stitches become the word, the thread runs to the needle
 *
 * Shared timing with sound.py lives in CUES (keep both in sync).
 */
"use strict";
const W = 1920, H = 1080, FPS = 30;
const K = window.KHATM;
const COL = { gold: "#C9A24A", light: "#E7CB7E", cream: "#F3EADA", ground: "#0c0b0a", deep: "#4d3b12" };
const BAR = 132;                       // letterbox bar height (≈2.35:1)

// ------------------------------------------------------------------ math
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, u) => a + (b - a) * u;
const seg = (t, a, b) => clamp((t - a) / (b - a));
const E = {
  io: u => u < .5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2,
  out: u => 1 - Math.pow(1 - u, 3),
  in: u => u * u * u,
  expoOut: u => u >= 1 ? 1 : 1 - Math.pow(2, -10 * u),
  expoIn: u => u <= 0 ? 0 : Math.pow(2, 10 * u - 10),
  expoIO: u => u <= 0 ? 0 : u >= 1 ? 1 : u < .5 ? Math.pow(2, 20 * u - 10) / 2 : (2 - Math.pow(2, -20 * u + 10)) / 2,
  sine: u => -(Math.cos(Math.PI * u) - 1) / 2,
  backOut: u => { const c1 = 1.4, c3 = c1 + 1; return 1 + c3 * Math.pow(u - 1, 3) + c1 * Math.pow(u - 1, 2); },
};
function mulberry(a) { return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }

// ------------------------------------------------------------------ timing shared with sound.py
const CUES = {
  scanStart: 8.6, scanDur: 1.5,      // scan line crosses the points box right -> left
  morph: 11.6,                       // stitches lift off into the seal
  shutter: 14.7,                     // the buyer's photo
  lock: 16.15,                       // seal locks, «مطابق»
  stamp: 17.25,                      // logo hit
};
window.CUES = CUES;

// ------------------------------------------------------------------ canvases
function mk(w, h) { const c = document.createElement("canvas"); c.width = w; c.height = h; return c; }
const pool = {};
function buf(name, w = W, h = H) {
  let c = pool[name];
  if (!c) c = pool[name] = mk(w, h);
  const x = c.getContext("2d");
  x.setTransform(1, 0, 0, 1, 0, 0); x.globalAlpha = 1; x.globalCompositeOperation = "source-over"; x.filter = "none";
  x.clearRect(0, 0, c.width, c.height);
  return c;
}
const ctxOf = c => c.getContext("2d");
function blurred(src, px, name) {          // half-resolution gaussian blur
  const h = buf(name + "_h", W / 2, H / 2), x = ctxOf(h);
  x.filter = `blur(${(px / 2).toFixed(2)}px)`;
  x.drawImage(src, 0, 0, W / 2, H / 2);
  x.filter = "none";
  return h;
}
// depth of field: blur everything except a focus band. band = [y0,y1] in screen px (soft), or null = uniform blur
function dof(ctx, sharp, px, band, name = "dof", feather = 260) {
  ctx.drawImage(sharp, 0, 0);
  if (px < 0.3) return;
  const b = blurred(sharp, px, name);
  const m = buf(name + "_m"), x = ctxOf(m);
  x.drawImage(b, 0, 0, W, H);
  if (band) {
    x.globalCompositeOperation = "destination-in";
    const g = x.createLinearGradient(0, band[0] - feather, 0, band[1] + feather);
    const a = feather / (band[1] - band[0] + 2 * feather), c = 1 - a;
    g.addColorStop(0, "rgba(0,0,0,1)"); g.addColorStop(clamp(a), "rgba(0,0,0,0)");
    g.addColorStop(clamp(c), "rgba(0,0,0,0)"); g.addColorStop(1, "rgba(0,0,0,1)");
    x.fillStyle = g; x.fillRect(0, 0, W, H);
  }
  ctx.drawImage(m, 0, 0);
}

// ------------------------------------------------------------------ assets
const IMG = {};
function loadImg(name, src) { return new Promise((ok, no) => { const i = new Image(); i.onload = () => { IMG[name] = i; ok(); }; i.onerror = no; i.src = src; }); }
const GEO = {};
window.ready = (async () => {
  const list = [["plate", "assets/plate.jpg"], ["copy", "assets/copy.jpg"], ["mask", "assets/zari_mask.png"],
    ["glint", "assets/glint.jpg"], ["wool", "assets/wool.jpg"], ["paper", "assets/paper.jpg"]];
  for (let i = 0; i < 8; i++) list.push(["grain" + i, `assets/grain${i}.png`]);
  await Promise.all(list.map(([n, s]) => loadImg(n, s)));
  await document.fonts.load('400 40px "Plex"'); await document.fonts.load('600 40px "Plex"');
  await document.fonts.ready;
  buildDerived();
  return true;
})();

function buildDerived() {
  const [PW, PH] = K.plate;
  // zari only (alpha = mask)
  const z = mk(PW, PH), zx = ctxOf(z);
  zx.drawImage(IMG.plate, 0, 0); zx.globalCompositeOperation = "destination-in"; zx.drawImage(IMG.mask, 0, 0);
  IMG.zari = z;
  // feathered plates for the wide shots (collar fades into the wool)
  for (const n of ["plate", "copy"]) {
    const c = mk(PW, PH), x = ctxOf(c);
    x.drawImage(IMG[n], 0, 0);
    x.globalCompositeOperation = "destination-in";
    const g = x.createRadialGradient(PW / 2, PH / 2, PH * 0.28, PW / 2, PH / 2, PW * 0.52);
    g.addColorStop(0, "rgba(0,0,0,1)"); g.addColorStop(1, "rgba(0,0,0,0)");
    x.setTransform(1, 0, 0, PH / PW * 1.25, 0, PH / 2 * (1 - PH / PW * 1.25));
    x.fillStyle = g; x.fillRect(0, -PH, PW, PH * 3);
    IMG[n + "F"] = c;
  }
  buildCard();
  buildSeal();
  buildLogo();
  buildParticles();
}

// ------------------------------------------------------------------ plate camera
// cam = {x, y, z, r}: plate pixel (x,y) sits at the screen centre (cx,cy); z = screen px per plate px
function camTx(ctx, cam, cx = W / 2, cy = H / 2) {
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.translate(cx, cy); ctx.rotate(cam.r || 0); ctx.scale(cam.z, cam.z); ctx.translate(-cam.x, -cam.y);
}
function toScreen(cam, px, py, cx = W / 2, cy = H / 2) {
  const c = Math.cos(cam.r || 0), s = Math.sin(cam.r || 0);
  const dx = (px - cam.x) * cam.z, dy = (py - cam.y) * cam.z;
  return [cx + dx * c - dy * s, cy + dx * s + dy * c];
}
function exposure(ctx, e) {             // e<1 darkens, e>1 brightens
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  if (e < 1) { ctx.fillStyle = `rgba(6,5,4,${(1 - e).toFixed(3)})`; ctx.fillRect(0, 0, W, H); }
  else if (e > 1) { ctx.globalCompositeOperation = "lighter"; ctx.globalAlpha = clamp(e - 1); ctx.drawImage(ctx.canvas, 0, 0); ctx.globalAlpha = 1; ctx.globalCompositeOperation = "source-over"; }
}

// ------------------------------------------------------------------ particles (dust in the light)
let DUST = [], SPARKS = [];
function buildParticles() {
  const r = mulberry(11);
  for (let i = 0; i < 70; i++) DUST.push({ x: r() * W, y: r() * H, d: r(), vx: (r() - .5) * 14, vy: -6 - r() * 16, ph: r() * 6.28 });
  const s = mulberry(23);
  for (let i = 0; i < 90; i++) SPARKS.push({ a: s() * Math.PI * 2, v: 380 + s() * 900, life: .5 + s() * .9, w: .6 + s() * 1.6 });
}
function dust(ctx, t, alpha = 1, warm = 1) {
  if (alpha <= 0) return;
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalCompositeOperation = "lighter";
  for (const p of DUST) {
    const x = ((p.x + p.vx * t + Math.sin(t * .7 + p.ph) * 12) % W + W) % W;
    const y = ((p.y + p.vy * t) % H + H) % H;
    const rad = 1.2 + Math.pow(p.d, 2) * 26;                 // far/near = out of focus
    const a = alpha * (0.10 + (1 - p.d) * 0.22) * (0.6 + 0.4 * Math.sin(t * 1.3 + p.ph)) / (1 + p.d * 2.5);
    const g = ctx.createRadialGradient(x, y, 0, x, y, rad);
    g.addColorStop(0, `rgba(255,${Math.round(225 * warm + 20)},${Math.round(160 * warm + 40)},${a.toFixed(3)})`);
    g.addColorStop(p.d > .5 ? .75 : .2, `rgba(231,203,126,${(a * .5).toFixed(3)})`);
    g.addColorStop(1, "rgba(231,203,126,0)");
    ctx.fillStyle = g; ctx.fillRect(x - rad, y - rad, rad * 2, rad * 2);
  }
  ctx.globalCompositeOperation = "source-over";
}
function flare(ctx, x, y, len, a, hue = "255,214,140") {   // anamorphic streak
  if (a <= 0) return;
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalCompositeOperation = "lighter";
  let g = ctx.createLinearGradient(x - len, 0, x + len, 0);
  g.addColorStop(0, `rgba(${hue},0)`); g.addColorStop(.5, `rgba(${hue},${(a * .55).toFixed(3)})`); g.addColorStop(1, `rgba(${hue},0)`);
  ctx.fillStyle = g; ctx.fillRect(x - len, y - 2.2, len * 2, 4.4);
  g = ctx.createLinearGradient(x - len * .4, 0, x + len * .4, 0);
  g.addColorStop(0, `rgba(${hue},0)`); g.addColorStop(.5, `rgba(${hue},${(a * .25).toFixed(3)})`); g.addColorStop(1, `rgba(${hue},0)`);
  ctx.fillStyle = g; ctx.fillRect(x - len * .4, y - 9, len * .8, 18);
  const r = ctx.createRadialGradient(x, y, 0, x, y, 70);
  r.addColorStop(0, `rgba(255,248,225,${(a * .9).toFixed(3)})`); r.addColorStop(.15, `rgba(${hue},${(a * .35).toFixed(3)})`); r.addColorStop(1, `rgba(${hue},0)`);
  ctx.fillStyle = r; ctx.fillRect(x - 70, y - 70, 140, 140);
  ctx.globalCompositeOperation = "source-over";
}
function text(ctx, str, x, y, size, { weight = 400, alpha = 1, blur = 0, color = COL.cream, rise = 0 } = {}) {
  if (alpha <= 0.002) return;
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.save();
  ctx.font = `${weight} ${size}px "Plex"`; ctx.direction = "rtl"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
  ctx.globalAlpha = clamp(alpha);
  if (blur > 0.2) ctx.filter = `blur(${blur.toFixed(2)}px)`;
  ctx.shadowColor = "rgba(0,0,0,.65)"; ctx.shadowBlur = 24;
  ctx.fillStyle = color; ctx.fillText(str, x, y + rise);
  ctx.restore();
}
// a text line that breathes in (blur → sharp, small rise) and out
function line(ctx, str, t, t0, t1, y, size = 40, opt = {}) {
  const a = E.out(seg(t, t0, t0 + .7)) * (1 - E.in(seg(t, t1 - .45, t1)));
  const b = (1 - E.out(seg(t, t0, t0 + .8))) * 14 + E.in(seg(t, t1 - .45, t1)) * 10;
  text(ctx, str, W / 2, y, size, { ...opt, alpha: a, blur: b, rise: (1 - E.out(seg(t, t0, t0 + 1))) * 14 });
}

// ================================================================== SCENE 1 — the thread
function scene1(ctx, t) {
  const p = seg(t, 0, 4.4);
  const cam = { x: lerp(1010, 1300, E.sine(p)), y: lerp(870, 800, E.sine(p)), z: lerp(2.5, 2.0, E.out(p)), r: lerp(-.075, -.025, p) };
  const S = buf("s1"), s = ctxOf(S);
  camTx(s, cam); s.drawImage(IMG.plate, 0, 0);
  // the light runs across the zari from right to left
  const lx = lerp(W + 500, -500, E.io(seg(t, .5, 3.9)));
  const G = buf("s1g"), g = ctxOf(G);
  camTx(g, cam); g.drawImage(IMG.glint, 0, 0);
  g.setTransform(1, 0, 0, 1, 0, 0); g.globalCompositeOperation = "destination-in";
  const gr = g.createLinearGradient(lx - 420, 0, lx + 420, 120);
  gr.addColorStop(0, "rgba(0,0,0,0)"); gr.addColorStop(.5, "rgba(0,0,0,1)"); gr.addColorStop(1, "rgba(0,0,0,0)");
  g.fillStyle = gr; g.fillRect(0, 0, W, H);
  s.setTransform(1, 0, 0, 1, 0, 0);
  s.globalCompositeOperation = "lighter"; s.globalAlpha = .7; s.drawImage(G, 0, 0);
  // broad warm sheen with the glint
  const sh = s.createLinearGradient(lx - 700, 0, lx + 700, 200);
  sh.addColorStop(0, "rgba(255,200,120,0)"); sh.addColorStop(.5, "rgba(255,190,110,.10)"); sh.addColorStop(1, "rgba(255,200,120,0)");
  s.globalAlpha = 1; s.fillStyle = sh; s.fillRect(0, 0, W, H);
  s.globalCompositeOperation = "source-over";
  // rack focus: a thin plane of focus drifts down through the stitches
  const fy = lerp(380, 600, E.sine(seg(t, 0, 4.2)));
  dof(ctx, S, lerp(26, 18, p), [fy - 70, fy + 70], "s1dof", 230);
  dust(ctx, t, .9);
  // exposure: fade up from black
  exposure(ctx, E.out(seg(t, 0, 1.6)) * .98 + .02);
  line(ctx, "كلّ غُرزة… توقيعُ يد", t, 1.5, 3.85, H - BAR - 92, 42);
}

// ================================================================== certificate card
const CARD_W = 520, CARD_H = 700;
function buildCard() {
  const c = mk(CARD_W, CARD_H), x = ctxOf(c);
  const r = 18;
  x.save();
  x.beginPath(); x.roundRect(0, 0, CARD_W, CARD_H, r); x.clip();
  x.drawImage(IMG.paper, 0, 0, CARD_W, CARD_H);
  // slight paper curl shading
  let g = x.createLinearGradient(0, 0, CARD_W, CARD_H);
  g.addColorStop(0, "rgba(255,255,255,.10)"); g.addColorStop(.6, "rgba(0,0,0,0)"); g.addColorStop(1, "rgba(70,50,20,.16)");
  x.fillStyle = g; x.fillRect(0, 0, CARD_W, CARD_H);
  x.restore();
  // double gold frame
  x.strokeStyle = "#B08B3A"; x.lineWidth = 3; x.beginPath(); x.roundRect(22, 22, CARD_W - 44, CARD_H - 44, 10); x.stroke();
  x.lineWidth = 1.2; x.beginPath(); x.roundRect(32, 32, CARD_W - 64, CARD_H - 64, 7); x.stroke();
  // punched hole with a gold eyelet
  x.fillStyle = "#1a1612"; x.beginPath(); x.arc(CARD_W / 2, 70, 13, 0, 7); x.fill();
  x.strokeStyle = "#C9A24A"; x.lineWidth = 5; x.beginPath(); x.arc(CARD_W / 2, 70, 15, 0, 7); x.stroke();
  // title
  x.direction = "rtl"; x.textAlign = "center"; x.fillStyle = "#2a2118";
  x.font = '600 50px "Plex"'; x.fillText("شهادة أصالة", CARD_W / 2, 165);
  x.font = '400 25px "Plex"'; x.fillStyle = "#5a4a36"; x.fillText("بشت حساوي · صناعة يدوية", CARD_W / 2, 210);
  // fine rule
  x.strokeStyle = "rgba(150,115,50,.6)"; x.lineWidth = 1; x.beginPath(); x.moveTo(110, 240); x.lineTo(CARD_W - 110, 240); x.stroke();
  // gold foil seal
  const cx = CARD_W / 2, cy = 360;
  g = x.createRadialGradient(cx - 22, cy - 26, 6, cx, cy, 82);
  g.addColorStop(0, "#F7E3A4"); g.addColorStop(.45, "#D3AE57"); g.addColorStop(1, "#8C6A25");
  x.fillStyle = g; x.beginPath();
  for (let i = 0; i < 48; i++) { const a = i / 48 * Math.PI * 2, rr = i % 2 ? 76 : 82; x.lineTo(cx + Math.cos(a) * rr, cy + Math.sin(a) * rr); }
  x.closePath(); x.fill();
  x.strokeStyle = "rgba(90,66,20,.55)"; x.lineWidth = 2; x.beginPath(); x.arc(cx, cy, 58, 0, 7); x.stroke();
  x.beginPath(); x.arc(cx, cy, 50, 0, 7); x.stroke();
  x.fillStyle = "rgba(80,58,18,.8)"; x.font = '600 30px "Plex"'; x.fillText("أصلي", cx, cy + 11);
  // QR-like block
  const q = mulberry(5), qs = 9, qx = cx - 21 * qs / 2, qy = 470;
  x.fillStyle = "#1f1a14";
  for (let i = 0; i < 21; i++) for (let j = 0; j < 21; j++) {
    const fin = (a, b) => i >= a && i < a + 7 && j >= b && j < b + 7;
    let on;
    if (fin(0, 0) || fin(14, 0) || fin(0, 14)) { const ii = i % 14 % 7, jj = j % 14 % 7; on = ii === 0 || ii === 6 || jj === 0 || jj === 6 || (ii > 1 && ii < 5 && jj > 1 && jj < 5); }
    else on = q() > .52;
    if (on) x.fillRect(qx + i * qs, qy + j * qs, qs, qs);
  }
  x.font = '400 20px "Plex"'; x.fillStyle = "#6b5a44"; x.fillText("No. 0427", cx, CARD_H - 30);
  IMG.card = c;
  // soft shadow sprite
  const sd = mk(CARD_W + 160, CARD_H + 160), sx = ctxOf(sd);
  sx.filter = "blur(26px)"; sx.fillStyle = "rgba(0,0,0,.8)"; sx.fillRect(80, 80, CARD_W, CARD_H);
  IMG.cardShadow = sd;
}
// draw the card: (x,y) = hole (pivot) on screen, ang = swing, turn = rotation about the vertical axis, sc = scale
function drawCard(ctx, x, y, ang, turn, sc, shadowA = .55, light = 0) {
  const cs = Math.cos(turn);
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.save();
  ctx.translate(x + 30 * sc, y + 40 * sc); ctx.rotate(ang); ctx.scale(sc * Math.abs(cs), sc);
  ctx.globalAlpha = shadowA; ctx.drawImage(IMG.cardShadow, -CARD_W / 2 - 80, -70 - 80);
  ctx.restore();
  ctx.save();
  ctx.translate(x, y); ctx.rotate(ang); ctx.scale(sc * Math.abs(cs), sc);
  ctx.drawImage(IMG.card, -CARD_W / 2, -70);
  // turning shade + specular sweep
  ctx.globalCompositeOperation = "source-atop";
  ctx.fillStyle = `rgba(20,14,8,${(clamp(1 - Math.abs(cs)) * .9 + (turn > 0 ? .05 : 0)).toFixed(3)})`;
  ctx.fillRect(-CARD_W / 2, -70, CARD_W, CARD_H);
  if (light > 0) {
    const g = ctx.createLinearGradient(-CARD_W / 2, -70, CARD_W / 2, CARD_H - 70);
    const u = light;
    g.addColorStop(clamp(u - .2), "rgba(255,240,200,0)"); g.addColorStop(clamp(u), "rgba(255,240,200,.35)"); g.addColorStop(clamp(u + .2), "rgba(255,240,200,0)");
    ctx.fillStyle = g; ctx.fillRect(-CARD_W / 2, -70, CARD_W, CARD_H);
  }
  ctx.restore();
}
function threadLine(ctx, x0, y0, x1, y1, sag, a = 1) {
  if (a <= 0) return;
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  const g = ctx.createLinearGradient(x0, y0, x1, y1);
  g.addColorStop(0, "#B98F36"); g.addColorStop(1, "#F3DC98");
  ctx.strokeStyle = g; ctx.lineWidth = 3; ctx.globalAlpha = a; ctx.lineCap = "round";
  ctx.beginPath(); ctx.moveTo(x0, y0); ctx.quadraticCurveTo((x0 + x1) / 2 + sag, (y0 + y1) / 2, x1, y1); ctx.stroke();
  ctx.globalAlpha = 1;
}

// ================================================================== SCENE 2 — the paper moves
const PIECE_B = 2350;                       // world x of the second piece
function scene2(ctx, t) {
  // camera in world space: pans from piece A (0) to piece B
  const pan = E.expoIO(seg(t, 5.55, 6.45));
  const camX = lerp(0, PIECE_B, pan);
  const push = 1 + .16 * E.in(seg(t, 7.1, 8.05));
  const S = buf("s2"), s = ctxOf(S);
  // wool ground with parallax
  s.fillStyle = "#0b0a09"; s.fillRect(0, 0, W, H);
  s.setTransform(1, 0, 0, 1, 0, 0);
  s.globalAlpha = .9;
  const wx = -(camX * .82) % 1024;
  for (let i = -1; i < 4; i++) for (let j = 0; j < 2; j++) s.drawImage(IMG.wool, wx + i * 1024, j * 1024 - 300);
  s.globalAlpha = 1;
  const z = .66 * push;
  // piece A and piece B (B is "another piece": same craft, different object)
  for (const [img, wxp, wy] of [[IMG.plateF, 0, 0], [IMG.copyF, PIECE_B, -40]]) {
    const sx = (wxp - camX) * push;
    if (Math.abs(sx) > W * 1.3) continue;
    camTx(s, { x: 1280, y: 700, z, r: -.02 }, W / 2 + sx, H / 2 + 60 + wy);
    s.drawImage(img, 0, 0);
  }
  // key light from the top right, falloff
  s.setTransform(1, 0, 0, 1, 0, 0);
  const kl = s.createRadialGradient(W * .62, H * .25, 80, W * .55, H * .5, W * .75);
  kl.addColorStop(0, "rgba(0,0,0,0)"); kl.addColorStop(1, "rgba(0,0,0,.62)");
  s.fillStyle = kl; s.fillRect(0, 0, W, H);

  // the card: enters huge (it wipes the macro shot), settles on A, slips off at 5.55, flies to B
  const enter = E.out(seg(t, 3.9, 4.95));
  const attachA = { x: W / 2 + 170, y: 300 }, attachB = { x: W / 2 + 120 + (PIECE_B - camX) * push - (PIECE_B - camX) * push, y: 330 };
  let px, py, sc, ang, turn;
  const swing = (t0, amp) => amp * Math.exp(-(t - t0) * 1.6) * Math.sin((t - t0) * 5.2);
  if (t < 5.55) {
    sc = lerp(3.6, .62, enter) * push;
    px = lerp(W / 2 + 40, attachA.x, enter); py = lerp(-900, attachA.y, enter);
    ang = lerp(.5, 0, enter) + swing(4.6, .16);
    turn = lerp(-1.1, 0, E.out(seg(t, 3.9, 5.1))) + .12 * Math.sin(t * 1.7);
  } else {
    // in world space: from A to B along an arc, then a damped swing on B
    const u = E.expoIO(seg(t, 5.55, 6.45));
    const wxp = lerp(170, PIECE_B + 120, u);
    px = W / 2 + (wxp - camX) * push;
    py = lerp(attachA.y, attachB.y, u) - Math.sin(Math.PI * u) * 150;
    py = H / 2 + (py - H / 2) * push;
    px = W / 2 + (px - W / 2);
    sc = .62 * push * (1 + Math.sin(Math.PI * u) * .25);
    ang = Math.sin(Math.PI * u) * -.5 + (t > 6.45 ? swing(6.45, .22) : 0);
    turn = Math.sin(Math.PI * u) * 2.6 + (t > 6.45 ? .1 * Math.sin((t - 6.45) * 2) : 0);
  }
  // the thread it hangs from (snaps at 5.55)
  const topA = W / 2 + 150 - camX * push;
  if (t < 5.55) threadLine(s, topA, BAR - 10, px, py, 18 * Math.sin(t * 2), clamp(enter * 1.4 - .3));
  else {
    const snap = seg(t, 5.55, 5.9);
    threadLine(s, topA, BAR - 10, topA + 30 * snap, lerp(py, 160, E.out(snap)), 60 * snap, 1 - snap);
    const topB = W / 2 + (PIECE_B + 100 - camX) * push;
    threadLine(s, topB, BAR - 10, px, py, 12 * Math.sin(t * 2.4), E.out(seg(t, 6.2, 6.6)));
  }
  const cardLight = seg(t, 6.5, 7.6);
  drawCard(s, px, py, ang, turn, sc, .55, cardLight > 0 && cardLight < 1 ? cardLight * 1.4 - .2 : 0);
  // DOF: while the card is huge it is out of focus; the background softens behind the card later
  const near = clamp((sc / push - .62) / 2);
  const bgBlur = lerp(2, 9, E.io(seg(t, 6.5, 7.6)));
  dof(ctx, S, Math.max(bgBlur, near * 30), null, "s2dof");
  if (near < .2) {                  // draw the card sharp again on top when it is in focus
    // (the dof pass blurred everything uniformly; restore a crisp card)
    const C = buf("s2c"), c = ctxOf(C);
    drawCard(c, px, py, ang, turn, sc, 0, cardLight > 0 && cardLight < 1 ? cardLight * 1.4 - .2 : 0);
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = 1 - near * 5; ctx.drawImage(C, 0, 0); ctx.globalAlpha = 1;
  }
  dust(ctx, t, .5);
  line(ctx, "الشهادةُ الورقيّة تنتقل… من قطعةٍ إلى أخرى", t, 4.95, 7.85, H - BAR - 92, 40);
}

// ================================================================== stitches (real SuperPoint keypoints)
const P = () => K.points;
let SEAL = null;
function buildSeal() {
  const pts = K.points;
  let cx = 0, cy = 0; for (const [x, y] of pts) { cx += x; cy += y; } cx /= pts.length; cy /= pts.length;
  const d = pts.map(([x, y], i) => ({ i, a: Math.atan2(y - cy, x - cx), r: Math.hypot(x - cx, y - cy) }));
  const byR = [...d].sort((a, b) => a.r - b.r);
  const r = mulberry(3);
  const target = new Array(pts.length);
  byR.forEach((p, k) => {
    const ring = Math.floor(k / pts.length * 5);
    target[p.i] = { a: p.a, r: 62 + ring * 40 + (r() - .5) * 14 };
  });
  const xs = pts.map(p => p[0]);
  SEAL = { target, cx, cy, minx: Math.min(...xs), maxx: Math.max(...xs) };
}
// time the scan line passes plate x (the same formula is in sound.py)
function igniteAt(px) {
  const { minx, maxx } = SEAL;
  return CUES.scanStart + (maxx + 80 - px) / (maxx - minx + 160) * CUES.scanDur;
}
function sealPos(i, t, cx, cy, sc) {
  const tg = SEAL.target[i];
  const a = tg.a + (t - CUES.morph) * .16 * (tg.r > 150 ? 1 : -1);
  return [cx + Math.cos(a) * tg.r * sc, cy + Math.sin(a) * tg.r * sc];
}
function dot(ctx, x, y, a, size = 1, hot = 0) {
  if (a <= 0) return;
  const R = 16 * size;
  const g = ctx.createRadialGradient(x, y, 0, x, y, R);
  g.addColorStop(0, `rgba(255,246,220,${a.toFixed(3)})`);
  g.addColorStop(.18, `rgba(240,205,120,${(a * .75).toFixed(3)})`);
  g.addColorStop(.5, `rgba(201,162,74,${(a * .18 + hot * .15).toFixed(3)})`);
  g.addColorStop(1, "rgba(201,162,74,0)");
  ctx.fillStyle = g; ctx.fillRect(x - R, y - R, R * 2, R * 2);
}
function ring(ctx, x, y, r, a, w = 1.4, color = "231,203,126") {
  if (a <= 0) return;
  ctx.strokeStyle = `rgba(${color},${a.toFixed(3)})`; ctx.lineWidth = w;
  ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2); ctx.stroke();
}
// the seal ornaments: stitched (dashed) rings that draw on
function sealRings(ctx, cx, cy, sc, t, prog, rot = 0, alpha = 1) {
  if (prog <= 0 || alpha <= 0) return;
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.lineCap = "round";
  const rings = [[262, [12, 8], 1.6, 1], [278, [], 1.0, -1], [44, [5, 5], 1.2, -1]];
  rings.forEach(([r, dash, w, dir], k) => {
    const R = r * sc, len = 2 * Math.PI * R;
    const p = E.io(clamp(prog * 1.3 - k * .15));
    if (p <= 0) return;
    ctx.save();
    ctx.translate(cx, cy); ctx.rotate(rot * dir - Math.PI / 2);
    ctx.strokeStyle = `rgba(231,203,126,${(alpha * .85).toFixed(3)})`; ctx.lineWidth = w * Math.max(1, sc);
    ctx.setLineDash(dash.length ? dash.map(v => v * sc) : []);
    ctx.beginPath(); ctx.arc(0, 0, R, Math.PI * 2 * (1 - p), Math.PI * 2); ctx.stroke();
    ctx.restore();
  });
  ctx.setLineDash([]);
  // tick marks like a watch bezel
  ctx.save(); ctx.translate(cx, cy); ctx.rotate(-rot * .5);
  const n = 72;
  for (let i = 0; i < n * clamp(prog * 1.2 - .25); i++) {
    const a = i / n * Math.PI * 2, r0 = 288 * sc, r1 = (i % 6 ? 296 : 306) * sc;
    ctx.strokeStyle = `rgba(201,162,74,${(alpha * .6).toFixed(3)})`; ctx.lineWidth = 1.2;
    ctx.beginPath(); ctx.moveTo(Math.cos(a) * r0, Math.sin(a) * r0); ctx.lineTo(Math.cos(a) * r1, Math.sin(a) * r1); ctx.stroke();
  }
  ctx.restore();
}
// draws points+edges at given positions
function constellation(ctx, pos, t, { edgeA = 1, dotA = 1, size = 1, edgeT0 = null } = {}) {
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalCompositeOperation = "lighter";
  const E2 = K.edges;
  ctx.lineCap = "round";
  for (let k = 0; k < E2.length; k++) {
    const [i, j] = E2[k];
    let pr = 1;
    if (edgeT0 !== null) {
      const t0 = Math.max(igniteAt(K.points[i][0]), igniteAt(K.points[j][0])) + .55 + (k % 7) * .05;
      pr = E.out(seg(t, t0, t0 + .45));
    }
    if (pr <= 0 || !pos[i] || !pos[j]) continue;
    const [x0, y0] = pos[i], [x1, y1] = pos[j];
    ctx.strokeStyle = `rgba(231,203,126,${(.32 * edgeA).toFixed(3)})`; ctx.lineWidth = 1.1;
    ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(lerp(x0, x1, pr), lerp(y0, y1, pr)); ctx.stroke();
  }
  pos.forEach((p, i) => { if (p) dot(ctx, p[0], p[1], dotA * (p[2] ?? 1), size * (p[3] ?? 1)); });
  ctx.globalCompositeOperation = "source-over";
}

// ================================================================== SCENE 3 — khatm reads the stitches
function scene3(ctx, t) {
  const cam = { x: 1085, y: 815, z: lerp(.98, 1.1, E.sine(seg(t, 8, 12))), r: 0 };
  const S = buf("s3"), s = ctxOf(S);
  camTx(s, cam); s.drawImage(IMG.plate, 0, 0);
  s.setTransform(1, 0, 0, 1, 0, 0);
  s.fillStyle = "rgba(6,5,4,.56)"; s.fillRect(0, 0, W, H);
  // scan: right of the line = already read. cloth goes dark, zari stays and turns luminous
  const { minx, maxx } = SEAL;
  const lpx = maxx + 80 - seg(t, CUES.scanStart, CUES.scanStart + CUES.scanDur) * (maxx - minx + 160);
  const [lsx] = toScreen(cam, lpx, 0);
  const scanned = t >= CUES.scanStart;
  if (scanned) {
    const xEdge = t > CUES.scanStart + CUES.scanDur ? -50 : lsx;
    const Z = buf("s3z"), z = ctxOf(Z);
    z.fillStyle = "rgba(4,3,2,.82)"; z.fillRect(0, 0, W, H);
    camTx(z, cam); z.globalAlpha = .95; z.drawImage(IMG.zari, 0, 0); z.globalAlpha = 1;
    z.setTransform(1, 0, 0, 1, 0, 0);
    z.globalCompositeOperation = "source-atop"; z.fillStyle = "rgba(201,150,60,.28)"; z.fillRect(0, 0, W, H);
    z.globalCompositeOperation = "destination-in";
    const g = z.createLinearGradient(xEdge - 60, 0, xEdge + 60, 0);
    g.addColorStop(0, "rgba(0,0,0,0)"); g.addColorStop(1, "rgba(0,0,0,1)");
    z.fillStyle = g; z.fillRect(0, 0, W, H);
    s.drawImage(Z, 0, 0);
    // the scan light itself
    if (t < CUES.scanStart + CUES.scanDur + .2) {
      const a = 1 - seg(t, CUES.scanStart + CUES.scanDur, CUES.scanStart + CUES.scanDur + .2);
      s.globalCompositeOperation = "lighter";
      let gg = s.createLinearGradient(lsx - 260, 0, lsx + 20, 0);
      gg.addColorStop(0, "rgba(255,200,110,0)"); gg.addColorStop(1, `rgba(255,205,120,${(.16 * a).toFixed(3)})`);
      s.fillStyle = gg; s.fillRect(lsx - 260, 0, 280, H);
      gg = s.createLinearGradient(lsx - 6, 0, lsx + 6, 0);
      gg.addColorStop(0, "rgba(255,230,170,0)"); gg.addColorStop(.5, `rgba(255,240,200,${(.95 * a).toFixed(3)})`); gg.addColorStop(1, "rgba(255,230,170,0)");
      s.fillStyle = gg; s.fillRect(lsx - 6, 0, 12, H);
      s.globalCompositeOperation = "source-over";
    }
  }
  // the background drifts out of focus as the stitches lift off
  const lift = seg(t, CUES.morph, CUES.morph + 1.4);
  dof(ctx, S, E.io(lift) * 30, null, "s3dof");
  exposure(ctx, 1 - E.io(lift) * .62);
  if (scanned) {
    const sx = W / 2, sy = H / 2 - 10;
    const pos = K.points.map(([x, y], i) => {
      const ti = igniteAt(x);
      const on = seg(t, ti, ti + .12);
      if (on <= 0) return null;
      const [ax, ay] = toScreen(cam, x, y);
      const m0 = CUES.morph + (i % 23) / 23 * .55;
      const u = E.io(seg(t, m0, m0 + 1.05));
      const [bx, by] = sealPos(i, t, sx, sy, .9);
      const sw = Math.sin(Math.PI * u) * 70;        // swirl on the way
      const nx = -(by - ay), ny = bx - ax, nl = Math.hypot(nx, ny) || 1;
      return [lerp(ax, bx, u) + nx / nl * sw, lerp(ay, by, u) + ny / nl * sw, on, 1 + Math.sin(Math.PI * u) * .6];
    });
    // ignition rings
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalCompositeOperation = "lighter";
    K.points.forEach(([x, y], i) => {
      const ti = igniteAt(x), u = seg(t, ti, ti + .6);
      if (u > 0 && u < 1 && pos[i]) ring(ctx, pos[i][0], pos[i][1], 4 + E.out(u) * 26, (1 - u) * .7, 1.2);
    });
    ctx.globalCompositeOperation = "source-over";
    constellation(ctx, pos, t, { edgeT0: true, size: 1.05 });
    // seal rings close around the new fingerprint
    const sp = seg(t, CUES.morph + .9, CUES.morph + 2.2);
    sealRings(ctx, sx, sy, .9, t, sp, (t - CUES.morph) * .12);
    const core = E.out(seg(t, CUES.morph + 1.2, CUES.morph + 2.2));
    if (core > 0) { ctx.globalCompositeOperation = "lighter"; dot(ctx, sx, sy, core * .5, 9); ctx.globalCompositeOperation = "source-over"; }
  }
  dust(ctx, t, .35 + lift * .5);
  line(ctx, "لكنّ الغُرَز… لا تنتقل", t, 8.25, 10.6, H - BAR - 92, 42);
}

// ================================================================== SCENE 4 — verification
const PANEL = { w: 700, h: 560, gap: 260 };
function panelRect(side) {           // side -1 = reference (right in RTL reading), +1 = new capture
  const x = side < 0 ? W / 2 + PANEL.gap / 2 : W / 2 - PANEL.gap / 2 - PANEL.w;
  return { x, y: H / 2 - PANEL.h / 2 - 10, w: PANEL.w, h: PANEL.h };
}
const CAM_REF = { x: 1085, y: 815, z: .62, r: 0 };
const CAM_NEW = { x: 1060, y: 835, z: .66, r: .12 };
function scene4(ctx, t) {
  const S = buf("s4"), s = ctxOf(S);
  s.fillStyle = "#0a0908"; s.fillRect(0, 0, W, H);
  const intro = E.out(seg(t, 14.3, 14.9));
  const outro = E.in(seg(t, 16.65, 17.1));
  const spread = 1 + outro * .35;
  const refR = panelRect(-1), newR = panelRect(1);
  const drawPanel = (R, cam, img, warm, reveal) => {
    if (reveal <= 0) return;
    const cx = W / 2 + (R.x + R.w / 2 - W / 2) * spread, cy = R.y + R.h / 2;
    s.save();
    s.setTransform(1, 0, 0, 1, 0, 0);
    s.globalAlpha = reveal;
    s.beginPath(); s.roundRect(cx - R.w / 2, cy - R.h / 2, R.w, R.h, 14); s.clip();
    camTx(s, cam, cx, cy); s.drawImage(img, 0, 0);
    s.setTransform(1, 0, 0, 1, 0, 0);
    s.fillStyle = warm; s.fillRect(0, 0, W, H);
    s.restore();
    s.setTransform(1, 0, 0, 1, 0, 0);
    s.strokeStyle = `rgba(201,162,74,${(.55 * reveal).toFixed(3)})`; s.lineWidth = 1.2;
    s.beginPath(); s.roundRect(cx - R.w / 2, cy - R.h / 2, R.w, R.h, 14); s.stroke();
    return [cx, cy];
  };
  const refC = drawPanel(refR, CAM_REF, IMG.plate, "rgba(5,4,3,.38)", intro);
  // the new capture: arrives a beat later, warmer light, a little rotated (a phone in a shop)
  const capIn = E.out(seg(t, 14.4, 14.85));
  const newC = drawPanel(newR, CAM_NEW, IMG.plate, "rgba(40,22,0,.30)", capIn);
  // viewfinder corners on the new capture
  if (newC && capIn > 0) {
    const [cx, cy] = newC, w = newR.w / 2 - 26, h = newR.h / 2 - 26, L = 34;
    s.strokeStyle = `rgba(243,234,218,${(.7 * capIn * (1 - outro)).toFixed(3)})`; s.lineWidth = 2;
    for (const [sx, sy] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
      s.beginPath(); s.moveTo(cx + sx * w, cy + sy * (h - L)); s.lineTo(cx + sx * w, cy + sy * h); s.lineTo(cx + sx * (w - L), cy + sy * h); s.stroke();
    }
  }
  const bgBlur = outro * 26;
  dof(ctx, S, bgBlur, null, "s4dof");
  // shutter flash on the capture
  const fl = seg(t, CUES.shutter, CUES.shutter + .35);
  if (newC && fl > 0 && fl < 1) {
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.fillStyle = `rgba(255,246,225,${((1 - E.out(fl)) * .32).toFixed(3)})`;
    ctx.beginPath(); ctx.roundRect(newC[0] - newR.w / 2, newC[1] - newR.h / 2, newR.w, newR.h, 14); ctx.fill();
  }
  // stitches on both
  const refP = [], newP = [];
  const ptsA = E.out(seg(t, 14.5, 15.0)) * (1 - outro);
  const ptsB = E.out(seg(t, CUES.shutter + .1, CUES.shutter + .5)) * (1 - outro);
  K.points.forEach(([x, y], i) => {
    refP[i] = refC ? [...toScreen(CAM_REF, x, y, refC[0], refC[1]), ptsA, .55] : null;
    newP[i] = newC ? [...toScreen(CAM_NEW, x, y, newC[0], newC[1]), ptsB, .55] : null;
  });
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalCompositeOperation = "lighter";
  refP.forEach(p => p && dot(ctx, p[0], p[1], p[2], p[3]));
  newP.forEach(p => p && dot(ctx, p[0], p[1], p[2], p[3]));
  // match lines: each stitch finds itself in the other photo
  const order = K.points.map((p, i) => i).sort((a, b) => K.points[a][1] - K.points[b][1]);
  const lockU = seg(t, CUES.lock - .1, CUES.lock + .5);
  order.forEach((i, k) => {
    const t0 = 15.0 + k / order.length * .85, u = E.io(seg(t, t0, t0 + .4));
    if (u <= 0 || !refP[i] || !newP[i]) return;
    const [x0, y0] = newP[i], [x1, y1] = refP[i];
    const mx = (x0 + x1) / 2, my = (y0 + y1) / 2 - 60 + (k % 5) * 20;
    const a = (.32 + .5 * (1 - u) + lockU * .3) * (1 - outro);
    ctx.strokeStyle = `rgba(231,203,126,${a.toFixed(3)})`; ctx.lineWidth = 1.3;
    ctx.beginPath(); ctx.moveTo(x0, y0);
    // partial quadratic: sample along it
    const N = 18;
    for (let n = 1; n <= N * u; n++) {
      const v = n / N, x = (1 - v) * (1 - v) * x0 + 2 * (1 - v) * v * mx + v * v * x1, y = (1 - v) * (1 - v) * y0 + 2 * (1 - v) * v * my + v * v * y1;
      ctx.lineTo(x, y);
    }
    ctx.stroke();
    if (u > 0 && u < 1) {               // bright head
      const v = u, x = (1 - v) * (1 - v) * x0 + 2 * (1 - v) * v * mx + v * v * x1, y = (1 - v) * (1 - v) * y0 + 2 * (1 - v) * v * my + v * v * y1;
      dot(ctx, x, y, .9, .5);
    }
  });
  ctx.globalCompositeOperation = "source-over";
  // the seal sits between the two photos; it locks when the stitches agree
  const sc = lerp(.9, .3, E.expoIO(seg(t, 14.0, 14.55))) * (1 + outro * 1.6);
  const scx = W / 2, scy = H / 2 - 10;
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  const back = ctx.createRadialGradient(scx, scy, 0, scx, scy, 330 * sc);
  back.addColorStop(0, "rgba(8,7,6,.95)"); back.addColorStop(.85, "rgba(8,7,6,.85)"); back.addColorStop(1, "rgba(8,7,6,0)");
  ctx.fillStyle = back; ctx.fillRect(scx - 340 * sc, scy - 340 * sc, 680 * sc, 680 * sc);
  const sealPts = K.points.map((p, i) => [...sealPos(i, t, scx, scy, sc), 1, Math.max(.45, sc)]);
  constellation(ctx, sealPts, t, { edgeA: .9, size: Math.max(.45, sc) });
  const spin = (t - CUES.morph) * .12 + E.expoOut(lockU) * .6;
  sealRings(ctx, scx, scy, sc, t, 1, spin);
  if (lockU > 0) {
    ctx.globalCompositeOperation = "lighter";
    ring(ctx, scx, scy, (290 + E.out(lockU) * 120) * sc, (1 - lockU) * .8, 2);
    dot(ctx, scx, scy, (1 - lockU) * .9, 8 * sc + 2);
    ctx.globalCompositeOperation = "source-over";
  }
  text(ctx, "مطابق", scx, scy + 330 * sc + 34, 40, { weight: 600, color: COL.light,
    alpha: E.out(seg(t, CUES.lock + .05, CUES.lock + .45)) * (1 - outro), blur: (1 - E.out(seg(t, CUES.lock, CUES.lock + .5))) * 8 });
  dust(ctx, t, .3);
}

// ================================================================== SCENE 5 — logo
const LOGO = {};
function buildLogo() {
  const svg = document.getElementById("geo");
  const NS = "http://www.w3.org/2000/svg";
  const mkPath = d => { const p = document.createElementNS(NS, "path"); p.setAttribute("d", d); svg.appendChild(p); return p; };
  LOGO.word = new Path2D(K.word);
  const wp = mkPath(K.word), L = wp.getTotalLength();
  // 70 target points along the word outline: where the seal's stitches land
  LOGO.targets = K.points.map((_, i) => { const q = wp.getPointAtLength((i * 0.618034 % 1) * L); return [q.x, q.y]; });
  LOGO.threads = ["M224,338 C232,380 300,392 360,384", "M360,384 C420,376 470,372 520,356", "M520,356 C556,344 572,318 584,300"].map(d => {
    const p = mkPath(d), l = p.getTotalLength(), pts = [];
    for (let k = 0; k <= 60; k++) { const q = p.getPointAtLength(k / 60 * l); pts.push([q.x, q.y]); }
    return { pts, l };
  });
  LOGO.threadLen = LOGO.threads.reduce((a, b) => a + b.l, 0);
  // satin pattern tile (5x5 units at 8x)
  const tile = mk(40, 40), x = ctxOf(tile);
  x.fillStyle = "#A6842D"; x.fillRect(0, 0, 40, 40);
  x.fillStyle = "#DDBB68"; x.fillRect(0, 0, 25.6, 40);
  x.fillStyle = "#F7E6AE"; x.fillRect(0, 0, 8.8, 40);
  LOGO.tile = tile;
  LOGO.needle = new Path2D("M0,0 L-14,-2.2 L-96,-4.2 Q-104,0 -96,4.2 L-14,2.2 Z");
}
const LOGO_T = { x: W / 2, y: 488, k: .9 };   // viewBox (431,180) -> screen
function logoTx(ctx, k = LOGO_T.k, y = LOGO_T.y) { ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.translate(LOGO_T.x, y); ctx.scale(k, k); ctx.translate(-431, -180); }
function logoToScreen(x, y, k, ly) { return [LOGO_T.x + (x - 431) * k, ly + (y - 180) * k]; }
function scene5(ctx, t) {
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.fillStyle = "#0a0908"; ctx.fillRect(0, 0, W, H);
  // warm glow behind the mark
  const glowA = E.out(seg(t, CUES.stamp, CUES.stamp + 1.2));
  const bg = ctx.createRadialGradient(W / 2, 470, 0, W / 2, 470, 900);
  bg.addColorStop(0, `rgba(70,50,20,${(.55 * glowA).toFixed(3)})`); bg.addColorStop(1, "rgba(10,9,8,0)");
  ctx.fillStyle = bg; ctx.fillRect(0, 0, W, H);
  dust(ctx, t, .55);
  const k = LOGO_T.k * lerp(.965, 1.0, E.out(seg(t, CUES.stamp, 20))), ly = LOGO_T.y;
  // seal: grows in, then stamps
  const pre = E.io(seg(t, 16.95, CUES.stamp));
  const hit = seg(t, CUES.stamp, CUES.stamp + .5);
  const sc = t < CUES.stamp ? lerp(.86, 1.02, pre) : lerp(.94, .9, E.out(hit));
  const scx = W / 2, scy = H / 2 - 10;
  const fly = seg(t, CUES.stamp + .05, CUES.stamp + 1.1);
  const ringsA = 1 - E.in(seg(t, CUES.stamp + .1, CUES.stamp + .7));
  sealRings(ctx, scx, scy, sc * (1 + E.out(seg(t, CUES.stamp + .1, CUES.stamp + .8)) * .35), t, 1, (t - CUES.morph) * .12 + .6, ringsA);
  // stitches leave the seal and land on the word outline
  const wordIn = seg(t, CUES.stamp + .45, CUES.stamp + 1.45);       // right-to-left fill
  const pts = K.points.map((p, i) => {
    const [ax, ay] = sealPos(i, t, scx, scy, sc);
    const d0 = (i % 17) / 17 * .3, u = E.io(seg(fly, d0, d0 + .7));
    const [bx, by] = logoToScreen(...LOGO.targets[i], k, ly);
    const fade = 1 - seg(t, CUES.stamp + .9, CUES.stamp + 1.6);
    return [lerp(ax, bx, u), lerp(ay, by, u) - Math.sin(Math.PI * u) * 50, fade, lerp(.9, .5, u)];
  });
  constellation(ctx, pts, t, { edgeA: 1 - E.out(fly) });
  // the word
  if (wordIn > 0) {
    const C = buf("logo"), c = ctxOf(C);
    logoTx(c, k, ly);
    c.lineJoin = "round"; c.strokeStyle = COL.deep; c.lineWidth = 7; c.stroke(LOGO.word);
    const pat = c.createPattern(LOGO.tile, "repeat");
    pat.setTransform(new DOMMatrix().rotate(-50).scale(1 / 8));
    c.fillStyle = pat; c.fill(LOGO.word);
    // satin sheen
    const sh = seg(t, 18.7, 20.0);
    if (sh > 0) {
      c.globalCompositeOperation = "source-atop";
      const sx = lerp(720, 140, E.io(sh));
      const g = c.createLinearGradient(sx - 60, 0, sx + 60, 40);
      g.addColorStop(0, "rgba(255,245,215,0)"); g.addColorStop(.5, "rgba(255,245,215,.42)"); g.addColorStop(1, "rgba(255,245,215,0)");
      c.fillStyle = g; c.fillRect(0, -100, 900, 700);
      c.globalCompositeOperation = "source-over";
    }
    // right-to-left reveal with a hot leading edge
    c.setTransform(1, 0, 0, 1, 0, 0);
    const [xl] = logoToScreen(184, 0, k, ly), [xr] = logoToScreen(678, 0, k, ly);
    const ex = lerp(xr + 40, xl - 40, E.io(wordIn));
    if (wordIn < 1) {
      c.globalCompositeOperation = "source-atop";
      const e = c.createLinearGradient(ex - 40, 0, ex + 40, 0);
      e.addColorStop(0, "rgba(255,240,200,0)"); e.addColorStop(.5, "rgba(255,244,215,.95)"); e.addColorStop(1, "rgba(255,240,200,0)");
      c.fillStyle = e; c.fillRect(ex - 40, 0, 80, H);
    }
    c.globalCompositeOperation = "destination-in";
    const g = c.createLinearGradient(ex - 50, 0, ex + 50, 0);
    g.addColorStop(0, "rgba(0,0,0,0)"); g.addColorStop(1, "rgba(0,0,0,1)");
    c.fillStyle = g; c.fillRect(0, 0, W, H);
    c.globalCompositeOperation = "source-over";
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.drawImage(C, 0, 0);
  }
  // the thread runs from the meem's tail to the needle
  const thr = E.io(seg(t, 18.45, 19.15));
  if (thr > 0) {
    logoTx(ctx, k, ly);
    const g = ctx.createLinearGradient(224, 0, 584, 0);
    g.addColorStop(0, "#B98F36"); g.addColorStop(1, "#F3DC98");
    ctx.strokeStyle = g; ctx.lineWidth = 3.4; ctx.lineCap = "round";
    let left = thr * LOGO.threadLen, head = null;
    LOGO.threads.forEach((s, n) => {
      if (left <= 0) return;
      const f = Math.min(1, left / s.l); left -= s.l;
      ctx.setLineDash(n === 1 ? [14, 9] : []);
      ctx.beginPath();
      const m = Math.max(1, Math.round(f * 60));
      ctx.moveTo(...s.pts[0]); for (let q = 1; q <= m; q++) ctx.lineTo(...s.pts[q]);
      ctx.stroke(); head = s.pts[m];
    });
    ctx.setLineDash([]);
    if (head && thr < 1) { const [hx, hy] = logoToScreen(...head, k, ly); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalCompositeOperation = "lighter"; dot(ctx, hx, hy, .9, .7); ctx.globalCompositeOperation = "source-over"; }
  }
  // needle slides in along its own axis
  const nd = E.expoOut(seg(t, 18.95, 19.45));
  if (nd > 0) {
    logoTx(ctx, k, ly);
    ctx.translate(653, 242); ctx.rotate(-40 * Math.PI / 180); ctx.translate(-70 * (1 - nd), 0);
    ctx.globalAlpha = clamp(nd * 1.5);
    const g = ctx.createLinearGradient(-100, -5, 0, 5);
    g.addColorStop(0, "#FFFFFF"); g.addColorStop(.5, "#D5D8DD"); g.addColorStop(1, "#8F959D");
    ctx.fillStyle = g; ctx.fill(LOGO.needle);
    ctx.fillStyle = "#0c0b0a"; ctx.beginPath(); ctx.ellipse(-90, 0, 5.5, 1.6, 0, 0, 7); ctx.fill();
    ctx.globalAlpha = 1;
    const [tx, ty] = logoToScreen(653, 242, k, ly);
    flare(ctx, tx, ty, 520, Math.sin(Math.PI * seg(t, 19.3, 19.95)) * .9, "220,230,255");
  }
  // stamp impact: flash + shockwave + sparks
  if (hit > 0 && hit < 1) {
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalCompositeOperation = "lighter";
    ring(ctx, scx, scy, 280 + E.out(hit) * 900, (1 - hit) * .6, 3);
    ring(ctx, scx, scy, 260 + E.out(hit) * 600, (1 - hit) * .35, 10, "201,162,74");
    ctx.globalCompositeOperation = "source-over";
  }
  const st = t - CUES.stamp;
  if (st > 0 && st < 1.5) {
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalCompositeOperation = "lighter"; ctx.lineCap = "round";
    for (const p of SPARKS) {
      if (st > p.life) continue;
      const u = st / p.life, d = p.v * (1 - Math.pow(1 - st / 1.5, 3)) * .9 + 250;
      const x = scx + Math.cos(p.a) * d, y = scy + Math.sin(p.a) * d + 60 * st * st;
      const tl = 26 * (1 - u) + 4;
      ctx.strokeStyle = `rgba(255,215,140,${((1 - u) * .85).toFixed(3)})`; ctx.lineWidth = p.w;
      ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x - Math.cos(p.a) * tl, y - Math.sin(p.a) * tl); ctx.stroke();
    }
    ctx.globalCompositeOperation = "source-over";
  }
  // tagline
  line(ctx, "خَتْم… للأصالة بصمة", t, 19.0, 99, H - BAR - 120, 46, { weight: 400, color: COL.cream });
}

// ================================================================== compositing
function sceneAt(ctx, t) {
  if (t < 4.05) scene1(ctx, t);
  else if (t < 8.0) {
    scene2(ctx, t);
    if (t < 4.6) {                       // the card wipes over the macro: keep the macro visible above the card's top edge
      const F = buf("x12"), f = ctxOf(F); scene1(f, t);
      const u = E.out(seg(t, 3.9, 4.95)), edge = lerp(-900, 300, u) - 70 * lerp(3.6, .62, u) + 40;
      f.setTransform(1, 0, 0, 1, 0, 0); f.globalCompositeOperation = "destination-in";
      const g = f.createLinearGradient(0, edge - 120, 0, edge + 40); g.addColorStop(0, "rgba(0,0,0,1)"); g.addColorStop(1, "rgba(0,0,0,0)");
      f.fillStyle = g; f.fillRect(0, 0, W, H);
      ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = 1 - seg(t, 4.3, 4.6); ctx.drawImage(F, 0, 0); ctx.globalAlpha = 1;
    }
  }
  else if (t < 14.0) scene3(ctx, t);
  else if (t < 17.0) scene4(ctx, t);
  else scene5(ctx, t);
  // flashes on the cuts
  const flash = (t0, d, a) => { const u = seg(t, t0, t0 + d); if (u > 0 && u < 1) { ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.fillStyle = `rgba(255,236,200,${(a * (1 - E.out(u))).toFixed(3)})`; ctx.fillRect(0, 0, W, H); } };
  const pre = seg(t, 7.75, 8.0); if (pre > 0 && t < 8) { ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.fillStyle = `rgba(255,236,200,${(E.in(pre) * .9).toFixed(3)})`; ctx.fillRect(0, 0, W, H); }
  flash(8.0, .5, .9);
  flash(13.98, .3, .25);
  flash(CUES.stamp, .4, .28);
  // fade to black between 16.95 and 17.0 is avoided: the seal carries the cut
}
// motion blur: more samples where things move fast
function samples(t) {
  const fast = [[3.9, 4.7], [5.5, 6.6], [11.55, 13.0], [16.6, 17.6], [18.9, 19.35]];
  return fast.some(([a, b]) => t >= a && t <= b) ? 6 : 2;
}
function finish(ctx, t, frame) {
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  // bloom: bright parts glow
  const B = buf("bloom", W / 4, H / 4), b = ctxOf(B);
  b.filter = "brightness(0.55) contrast(3.2) blur(5px)"; b.drawImage(ctx.canvas, 0, 0, W / 4, H / 4); b.filter = "none";
  ctx.globalCompositeOperation = "lighter"; ctx.globalAlpha = .55; ctx.drawImage(B, 0, 0, W, H);
  ctx.globalAlpha = 1; ctx.globalCompositeOperation = "source-over";
  // vignette
  const v = ctx.createRadialGradient(W / 2, H / 2, H * .35, W / 2, H / 2, W * .72);
  v.addColorStop(0, "rgba(0,0,0,0)"); v.addColorStop(1, "rgba(0,0,0,.55)");
  ctx.fillStyle = v; ctx.fillRect(0, 0, W, H);
  // grain
  ctx.globalCompositeOperation = "overlay"; ctx.globalAlpha = .10;
  const gi = IMG["grain" + (frame % 8)], ox = (frame * 37) % 60, oy = (frame * 53) % 40;
  ctx.drawImage(gi, -ox, -oy, W + 120, H + 80);
  ctx.globalAlpha = 1; ctx.globalCompositeOperation = "source-over";
  // letterbox
  ctx.fillStyle = "#000"; ctx.fillRect(0, 0, W, BAR); ctx.fillRect(0, H - BAR, W, BAR);
}
window.renderFrame = function (t) {
  const out = document.getElementById("out"), o = ctxOf(out);
  const n = samples(t), shutter = .5 / FPS;
  const F = buf("frame");
  o.setTransform(1, 0, 0, 1, 0, 0); o.globalCompositeOperation = "source-over";
  for (let i = 0; i < n; i++) {
    const ts = n === 1 ? t : t + (i / (n - 1) - .5) * shutter;
    const f = ctxOf(F); f.setTransform(1, 0, 0, 1, 0, 0); f.globalAlpha = 1; f.globalCompositeOperation = "source-over"; f.filter = "none";
    f.fillStyle = "#000"; f.fillRect(0, 0, W, H);
    sceneAt(f, Math.max(0, ts));
    o.globalAlpha = 1 / (i + 1); o.drawImage(F, 0, 0);
  }
  o.globalAlpha = 1;
  finish(o, t, Math.round(t * FPS));
  return true;
};
