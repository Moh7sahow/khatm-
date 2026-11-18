"""Generate the Khatm motion compositions from real project data.

- the logo outlines come from brand/build_logo.py (same outlines as the approved logo)
- the gold stitch points are the SuperPoint keypoints the engine finds on the real collar photo
  (assets/stitches.json, produced from data/device_test/B01_P1_L1_Z2.jpg)

Run:  python motion/build.py   (writes index.html and compositions/*.html)
"""
from __future__ import annotations

import importlib.util
import json
import math
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FONTS = Path("/home/user/khatm-data/fonts")

spec = importlib.util.spec_from_file_location("build_logo", ROOT / "brand" / "build_logo.py")
logo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(logo)

GROUND, GOLD, GOLD_LIGHT, CREAM = "#0c0b0a", "#C9A24A", "#E7CB7E", "#F3EADA"
FONT_FACE = """
    @font-face { font-family: "Plex"; src: url("assets/fonts/IBMPlexSansArabic-400.ttf"); font-weight: 400; }
    @font-face { font-family: "Plex"; src: url("assets/fonts/IBMPlexSansArabic-600.ttf"); font-weight: 600; }"""

# ---------------------------------------------------------------- sting (4 s)
word_d = logo.text_path(FONTS / "Aref+Ruqaa.ttf", logo.WORD, 240, 350, 260)
tag_d = logo.text_path(FONTS / "IBM+Plex+Sans+Arabic.ttf", logo.TAGLINE, 30, 430, 452)
THREAD_D = "M224,338 C232,380 300,392 360,384 C420,376 470,372 520,356 C556,344 572,318 584,300"

sting = f"""<template>
  <style>{FONT_FACE}
    #sting {{ position: absolute; inset: 0; background: {GROUND}; }}
    #sting-logo {{ position: absolute; left: 50%; top: 50%; width: 722px; height: 760px;
                   margin-left: -361px; margin-top: -380px; }}
  </style>
  <div id="sting" data-composition-id="sting" data-width="1920" data-height="1080">
    <svg id="sting-logo" class="clip" data-start="0" data-duration="4" viewBox="184 -45 494 520"
         xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">
      {logo.DEFS.replace("<defs>", '<defs>').replace("</defs>", f'''
        <clipPath id="sting-wipe"><rect id="sting-wipe-rect" x="184" y="-60" width="0" height="440"/></clipPath>
        <mask id="sting-thread-mask" maskUnits="userSpaceOnUse" x="150" y="200" width="560" height="260">
          <path id="sting-thread-draw" d="{THREAD_D}" fill="none" stroke="#fff" stroke-width="24" stroke-linecap="round"/>
        </mask>
      </defs>''')}
      <g id="sting-thread" mask="url(#sting-thread-mask)">
        <path d="M224,338 C232,380 300,392 360,384" fill="none" stroke="url(#threadG)" stroke-width="3.4" stroke-linecap="round"/>
        <path d="M360,384 C420,376 470,372 520,356" fill="none" stroke="url(#threadG)" stroke-width="3.4" stroke-linecap="round" stroke-dasharray="14 9"/>
        <path d="M520,356 C556,344 572,318 584,300" fill="none" stroke="url(#threadG)" stroke-width="3.4" stroke-linecap="round"/>
      </g>
      <g id="sting-needle-wrap" transform="translate(653,242) rotate(-40)"><g id="sting-needle"><use href="#needle"/></g></g>
      <g id="sting-word" clip-path="url(#sting-wipe)">
        <path d="{word_d}" fill="none" stroke="#4d3b12" stroke-width="7" stroke-linejoin="round"/>
        <path d="{word_d}" fill="url(#satin)"/>
      </g>
      <path id="sting-tag" d="{tag_d}" fill="#CDB57A"/>
    </svg>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    const draw = document.getElementById("sting-thread-draw");
    const len = draw.getTotalLength();
    gsap.set(draw, {{ strokeDasharray: len, strokeDashoffset: len }});
    // the word is stitched right to left, the way Arabic is written
    tl.fromTo("#sting-wipe-rect", {{ attr: {{ x: 680, width: 0 }} }},
              {{ attr: {{ x: 184, width: 496 }}, duration: 1.3, ease: "power2.inOut" }}, 0.25);
    tl.fromTo("#sting-word", {{ opacity: 0.2 }}, {{ opacity: 1, duration: 0.9, ease: "power2.out" }}, 0.25);
    // then the thread leaves the meem's tail and runs to the needle
    tl.fromTo(draw, {{ strokeDashoffset: len }}, {{ strokeDashoffset: 0, duration: 0.9, ease: "power2.inOut" }}, 1.45);
    tl.fromTo("#sting-needle", {{ opacity: 0, x: -40 }}, {{ opacity: 1, x: 0, duration: 0.55, ease: "expo.out" }}, 2.05);
    tl.fromTo("#sting-tag", {{ opacity: 0, filter: "blur(8px)" }}, {{ opacity: 1, filter: "blur(0px)", duration: 0.2, ease: "power4.out" }}, 2.65);
    window.__timelines["sting"] = tl;
  </script>
</template>
"""

# ---------------------------------------------------------------- thread → seal (20 s)
st = json.loads((HERE / "assets" / "stitches.json").read_text())
pts, edges, box = st["points"], st["edges"], st["box"]
cx = sum(p[0] for p in pts) / len(pts)
cy = sum(p[1] for p in pts) / len(pts)
order = sorted(range(len(pts)), key=lambda i: math.hypot(pts[i][0] - cx, pts[i][1] - cy))
dots = "\n".join(f'<circle class="t-dot" cx="{pts[i][0]}" cy="{pts[i][1]}" r="7"/>' for i in order)
lines = "\n".join(
    f'<line class="t-edge" x1="{pts[a][0]}" y1="{pts[a][1]}" x2="{pts[b][0]}" y2="{pts[b][1]}"/>' for a, b in edges)

# camera: whole photo (2560x1440 shown at 0.75) -> the stitch box filling the frame
bw = box[2] - box[0]
zoom = 1920 / bw
cam_x, cam_y = -box[0] * zoom, -box[1] * zoom

# fingerprint ridges sewn in running stitch (seeded, so every render is identical)
rnd = random.Random(7)
ridges = []
for k in range(1, 12):
    rx, ry, rot = 24 * k, 29 * k, math.radians(-18 + k * 2.2)
    gap = 0.35 + rnd.random() * 0.45
    start = rnd.random() * 2 * math.pi
    d = []
    for i in range(121):
        a = start + (2 * math.pi - gap) * i / 120
        wob = 1 + 0.035 * math.sin(a * 3 + k)
        x, y = math.cos(a) * rx * wob, math.sin(a) * ry * wob
        X = x * math.cos(rot) - y * math.sin(rot)
        Y = x * math.sin(rot) + y * math.cos(rot) + 10
        d.append(f"{'L' if i else 'M'}{X:.1f},{Y:.1f}")
    ridges.append("".join(d))
ridge_paths = "\n".join(f'<path class="t-ridge" d="{d}"/>' for d in ridges)
teeth = "\n".join(
    f'<line x1="{math.cos(a) * 372:.1f}" y1="{math.sin(a) * 372:.1f}" x2="{math.cos(a) * 398:.1f}" y2="{math.sin(a) * 398:.1f}"/>'
    for a in (i / 150 * 2 * math.pi for i in range(150)))

# illustrative QR-like card (not a real code)
rq = random.Random(42)
cells = []
n, c = 21, 12
for y in range(n):
    for x in range(n):
        if (x < 8 and y < 8) or (x > n - 9 and y < 8) or (x < 8 and y > n - 9):
            continue
        if rq.random() < 0.5:
            cells.append(f'<rect x="{x * c}" y="{y * c}" width="{c}" height="{c}"/>')
for fx, fy in ((0, 0), (n - 7, 0), (0, n - 7)):
    cells.append(f'<rect x="{fx * c}" y="{fy * c}" width="{7 * c}" height="{7 * c}"/>'
                 f'<rect x="{(fx + 1) * c}" y="{(fy + 1) * c}" width="{5 * c}" height="{5 * c}" fill="{CREAM}"/>'
                 f'<rect x="{(fx + 2) * c}" y="{(fy + 2) * c}" width="{3 * c}" height="{3 * c}"/>')
qr = "".join(cells)

LABELS = [("t-l1", "زري الياقة من الخلف", 0.6, 3.0),
          ("t-l2", "نقاط تقاطع الغرز", 4.0, 3.2),
          ("t-l3", "شبكة لا تتكرر", 7.6, 2.8),
          ("t-l4", "بصمة رقمية للقطعة", 11.4, 2.8)]
labels = "\n".join(f'<div id="{i}" class="clip t-label" data-start="{s}" data-duration="{d}"><span>{t}</span></div>'
                   for i, t, s, d in LABELS)
label_tweens = "\n".join(
    f'tl.fromTo("#{i} span", {{opacity: 0, filter: "blur(8px)"}}, {{opacity: 1, filter: "blur(0px)", duration: 0.2, ease: "power4.out"}}, {s + 0.05});\n'
    f'    tl.to("#{i} span", {{opacity: 0, filter: "blur(6px)", duration: 0.18, ease: "power2.in"}}, {s + d - 0.25});'
    for i, _, s, d in LABELS)

thread = f"""<template>
  <style>{FONT_FACE}
    #thread {{ position: absolute; inset: 0; background: {GROUND}; overflow: hidden; }}
    #t-stage {{ position: absolute; inset: 0; }}
    #t-cam {{ position: absolute; left: 0; top: 0; width: 2560px; height: 1440px; transform-origin: 0 0; }}
    #t-photo {{ position: absolute; inset: 0; width: 2560px; height: 1440px; }}
    #t-net {{ position: absolute; inset: 0; width: 2560px; height: 1440px; overflow: visible; }}
    .t-dot {{ fill: {GOLD_LIGHT}; stroke: {GROUND}; stroke-width: 2; }}
    .t-edge {{ stroke: {GOLD_LIGHT}; stroke-width: 2.2; stroke-linecap: round; }}
    #t-seal {{ position: absolute; left: 960px; top: 540px; width: 0; height: 0; overflow: visible; }}
    #t-seal svg {{ position: absolute; left: -420px; top: -420px; width: 840px; height: 840px; overflow: visible; }}
    .t-ridge {{ fill: none; stroke: {GOLD}; stroke-width: 7; stroke-linecap: round; stroke-dasharray: 16 10; }}
    #t-teeth line {{ stroke: {GOLD}; stroke-width: 4; stroke-linecap: round; }}
    #t-qr {{ position: absolute; left: 1200px; top: 300px; width: 340px; height: 340px; background: {CREAM};
             border-radius: 22px; padding: 44px; }}
    #t-qr svg {{ width: 252px; height: 252px; display: block; }}
    .t-label {{ position: absolute; right: 150px; bottom: 120px; font: 600 54px/1.3 "Plex"; color: {GOLD_LIGHT};
                direction: rtl; text-align: right; }}
    .t-label span {{ display: inline-block; padding: 14px 34px 18px; border-radius: 18px;
                     background: rgba(12, 11, 10, 0.78); }}
    #t-tag {{ position: absolute; left: 0; right: 0; bottom: 120px; text-align: center; font: 600 64px/1.3 "Plex";
              color: {GOLD_LIGHT}; direction: rtl; }}
  </style>
  <div id="thread" data-composition-id="thread" data-width="1920" data-height="1080">
    <div id="t-stage" class="clip" data-start="0" data-duration="20">
      <div id="t-cam" data-layout-allow-overflow>
        <img id="t-photo" src="assets/collar.jpg" alt="">
        <svg id="t-net" viewBox="0 0 2560 1440">
          <g id="t-edges">{lines}</g>
          <g id="t-dots">{dots}</g>
        </svg>
      </div>
      <div id="t-seal">
        <svg viewBox="-420 -420 840 840">
          <g id="t-ring" opacity="0">
            <g id="t-teeth">{teeth}</g>
            <circle r="362" fill="none" stroke="{GOLD}" stroke-width="7"/>
            <circle r="344" fill="none" stroke="{GOLD}" stroke-width="3.5" stroke-dasharray="12 9"/>
          </g>
          <circle id="t-flash" r="362" fill="none" stroke="{GOLD_LIGHT}" stroke-width="6" opacity="0"/>
          <g id="t-print">{ridge_paths}</g>
        </svg>
      </div>
      <div id="t-qr"><svg viewBox="0 0 252 252" fill="{GROUND}">{qr}</svg></div>
      <svg id="t-link" style="position:absolute;left:0;top:0;width:1920px;height:1080px;overflow:visible" viewBox="0 0 1920 1080">
        <path id="t-link-path" d="M955,470 C1020,420 1110,420 1190,470" fill="none" stroke="{GOLD_LIGHT}" stroke-width="4" stroke-dasharray="14 10" stroke-linecap="round"/>
      </svg>
      <div id="t-tag"><span>خَتمه من خيطه</span></div>
    </div>
    {labels}
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    const dots = gsap.utils.toArray("#thread .t-dot");
    const edges = gsap.utils.toArray("#thread .t-edge");
    const ridges = gsap.utils.toArray("#thread .t-ridge");
    edges.forEach((e) => {{ const l = e.getTotalLength(); gsap.set(e, {{ strokeDasharray: l, strokeDashoffset: l }}); }});
    ridges.forEach((r) => {{ const l = r.getTotalLength(); r.dataset.len = l; }});

    // 1. the real collar, then the camera moves in on the stitches
    tl.fromTo("#t-photo", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.6, ease: "power2.out" }}, 0);
    tl.fromTo("#t-cam", {{ scale: 0.75, x: 0, y: 0 }}, {{ scale: {zoom:.4f}, x: {cam_x:.1f}, y: {cam_y:.1f}, duration: 2.8, ease: "power2.inOut" }}, 0.8);
    // 2. the stitch points the engine really detects on this photo
    tl.fromTo(dots, {{ scale: 0, opacity: 0, transformOrigin: "50% 50%" }},
              {{ scale: 1, opacity: 1, duration: 0.45, ease: "expo.out", stagger: 0.035 }}, 3.8);
    // 3. they join into a network; the photo steps back
    tl.to("#t-photo", {{ opacity: 0.32, duration: 1.0, ease: "power2.inOut" }}, 6.8);
    tl.to(edges, {{ strokeDashoffset: 0, duration: 0.5, ease: "power2.out", stagger: 0.014 }}, 6.6);
    // 4. the network becomes the bisht's fingerprint
    tl.to("#t-net", {{ scale: 0.55, opacity: 0, transformOrigin: "{cx:.0f}px {cy:.0f}px", duration: 0.8, ease: "power3.in" }}, 10.2);
    tl.to("#t-photo", {{ opacity: 0, duration: 1.0, ease: "power2.inOut" }}, 10.2);
    ridges.forEach((r, i) => {{
      const l = +r.dataset.len;
      tl.fromTo(r, {{ strokeDasharray: `16 10`, opacity: 0, scale: 0.9, transformOrigin: "0px 0px" }},
                {{ opacity: 1, scale: 1, duration: 0.6, ease: "expo.out" }}, 10.7 + i * 0.07);
    }});
    // 5. sealed: the ring closes around the print, a single stamp
    tl.fromTo("#t-ring", {{ opacity: 0, scale: 1.22, transformOrigin: "0px 0px" }},
              {{ opacity: 1, scale: 1, duration: 0.6, ease: "expo.out" }}, 14.0);
    tl.to("#t-seal svg", {{ scale: 0.94, duration: 0.1, ease: "power3.in", transformOrigin: "50% 50%" }}, 14.75);
    tl.to("#t-seal svg", {{ scale: 1, duration: 0.3, ease: "expo.out" }}, 14.85);
    tl.set("#t-flash", {{ opacity: 0, scale: 1, transformOrigin: "0px 0px" }}, 0);
    tl.set("#t-flash", {{ opacity: 0.9 }}, 14.85);
    tl.to("#t-flash", {{ opacity: 0, scale: 1.35, duration: 0.6, ease: "power2.out" }}, 14.86);
    // 6. the seal steps aside for its QR card, joined by a thread
    tl.to("#t-seal", {{ x: -350, scale: 0.8, duration: 0.8, ease: "power3.inOut" }}, 15.6);
    tl.fromTo("#t-qr", {{ opacity: 0, scale: 0.92, filter: "blur(8px)" }},
              {{ opacity: 1, scale: 1, filter: "blur(0px)", duration: 0.5, ease: "expo.out" }}, 16.1);
    const link = document.getElementById("t-link-path"); const ll = link.getTotalLength();
    tl.fromTo(link, {{ opacity: 0, strokeDashoffset: ll }}, {{ opacity: 1, strokeDashoffset: 0, duration: 0.6, ease: "power2.out" }}, 16.5);
    tl.fromTo("#t-tag span", {{ opacity: 0, filter: "blur(8px)" }}, {{ opacity: 1, filter: "blur(0px)", duration: 0.2, ease: "power4.out" }}, 17.3);
    {label_tweens}
    window.__timelines["thread"] = tl;
  </script>
</template>
"""

DUR = {"chime": 2.54, "click-soft": 0.37, "impact-bass-1": 2.12, "notification": 2.46, "pop": 0.72,
       "riser": 10.03, "sparkle": 1.8, "whoosh-cinematic": 5.54, "whoosh-short": 0.57}
# (sound, start s, volume): every sound sits on a visible action
CUES = ([("click-soft", t, 0.5) for t in (0.30, 0.50, 0.72, 0.95, 1.18, 1.40)]       # needle stitches the word
        + [("whoosh-short", 1.50, 0.45), ("sparkle", 2.05, 0.5), ("chime", 2.62, 0.45)]  # thread, needle, tagline
        + [("whoosh-cinematic", 4.3, 0.3)]                                            # camera moves in
        + [("pop", round(7.8 + i * 0.3, 2), 0.32) for i in range(8)]                 # stitch points appear
        + [("click-soft", round(10.7 + i * 0.4, 2), 0.28) for i in range(6)]         # network lines draw
        + [("riser", 8.77, 0.22)]                                                     # builds to the stamp
        + [("whoosh-short", 14.2, 0.45), ("whoosh-short", 18.0, 0.35),               # morph, ring closes
           ("impact-bass-1", 18.78, 0.7),                                             # stamp
           ("pop", 20.1, 0.5), ("whoosh-short", 20.5, 0.3), ("chime", 21.3, 0.45)])  # QR, thread link, tagline
audio_tags = "\n".join(
    f'      <audio id="sfx-{i:02d}" class="clip" src="assets/sfx/{n}.mp3" data-start="{t}" data-duration="{DUR[n]}" '
    f'data-volume="{v}" data-track-index="{ {'riser': 20, 'whoosh-cinematic': 21}.get(n, 10 + i % 4) }" data-audio-group="sfx"'
    + (' data-fade-in="2"' if n == "riser" else "") + '></audio>'
    for i, (n, t, v) in enumerate(CUES))

index = f"""<!doctype html>
<html lang="ar">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1920, height=1080" />
    <script src="assets/gsap.min.js"></script>
    <style>
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ margin: 0; width: 1920px; height: 1080px; overflow: hidden; background: {GROUND}; }}
      #root {{ position: relative; width: 100%; height: 100%; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="24" data-width="1920" data-height="1080">
      <div id="sting" data-composition-id="sting" data-composition-src="compositions/sting.html"
           data-start="0" data-duration="4" data-track-index="1" data-track-kind="graphics" data-width="1920" data-height="1080"></div>
      <div id="thread" data-composition-id="thread" data-composition-src="compositions/thread.html"
           data-start="4" data-duration="20" data-track-index="2" data-track-kind="graphics" data-width="1920" data-height="1080"></div>
{audio_tags}
    </div>
    <script>
      window.__timelines["main"] = gsap.timeline({{ paused: true }});
    </script>
  </body>
</html>
"""

(HERE / "compositions").mkdir(exist_ok=True)
(HERE / "compositions" / "sting.html").write_text(sting, encoding="utf-8")
(HERE / "compositions" / "thread.html").write_text(thread, encoding="utf-8")
(HERE / "index.html").write_text(index, encoding="utf-8")
print("wrote index.html, compositions/sting.html, compositions/thread.html")
