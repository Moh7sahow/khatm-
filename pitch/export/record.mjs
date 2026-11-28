// Record each slide of the HTML deck as a video, frame-exact, using Chrome virtual time
// (CSS animations, requestAnimationFrame canvases and WebGL all follow it).
//   node pitch/export/record.mjs            -> pitch/export/out/slide-NN.mp4 + slide-NN.png (last frame)
import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";
const { chromium } = createRequire(import.meta.url)("playwright");
const HERE = dirname(fileURLToPath(import.meta.url));
const OUT = join(HERE, "out"); mkdirSync(OUT, { recursive: true });
const FPS = 30;
// seconds per slide (index 0-based as in the deck). The ad (1) is not recorded: the real file is used.
const DUR = { 2: 3.5, 3: 3, 4: 4.5, 5: 3, 6: 3.5, 7: 7.5, 8: 15.5, 9: 3, 10: 3, 11: 3, 12: 3, 13: 7.5, 14: 3, 15: 3, 16: 3, 17: 3, 18: 3.5 };
const only = process.argv[2] ? process.argv[2].split(",").map(Number) : Object.keys(DUR).map(Number);

const b = await chromium.launch({ args: ["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist", "--autoplay-policy=no-user-gesture-required"] });
for (const i of only) {
  const p = await b.newPage({ viewport: { width: 1920, height: 1080 } });
  p.on("pageerror", (e) => console.log("ERR", i, e.message));
  await p.goto("file://" + join(HERE, "..", "index.html") + "#" + i);   // previous slide, instant
  await p.waitForTimeout(1200);
  // slide 8 (phone): the phone video is composited later by ffmpeg; steps follow our clock
  await p.evaluate(() => { const v = document.getElementById("live"); if (v) v.style.visibility = "hidden"; window.__fakeVideoT = 0; });
  const cdp = await p.context().newCDPSession(p);
  await cdp.send("Emulation.setVirtualTimePolicy", { policy: "pause" });
  await p.keyboard.press("ArrowRight");                                   // enter the slide: thread + entrance
  const n = Math.round(DUR[i] * FPS);
  const file = join(OUT, `slide-${String(i).padStart(2, "0")}.mp4`);
  const ff = spawn("ffmpeg", ["-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", String(FPS), "-c:v", "mjpeg", "-i", "-",
    "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p", "-movflags", "+faststart", file], { stdio: ["pipe", "inherit", "inherit"] });
  let last;
  for (let f = 0; f < n; f++) {
    await new Promise((res) => { cdp.once("Emulation.virtualTimeBudgetExpired", res); cdp.send("Emulation.setVirtualTimePolicy", { policy: "advance", budget: 1000 / FPS }); });
    if (i === 8) await p.evaluate((t) => document.querySelectorAll(".vsteps li").forEach((li) => li.classList.toggle("now", t >= +li.dataset.from && t < +li.dataset.to)), f / FPS - 0.5);
    const { data } = await cdp.send("Page.captureScreenshot", { format: "jpeg", quality: 92 });
    last = Buffer.from(data, "base64");
    if (!ff.stdin.write(last)) await new Promise((r) => ff.stdin.once("drain", r));
  }
  ff.stdin.end(); await new Promise((r) => ff.on("close", r));
  writeFileSync(join(OUT, `slide-${String(i).padStart(2, "0")}.jpg`), last);
  console.log("slide", i, n, "frames");
  await p.close();
}
await b.close();
