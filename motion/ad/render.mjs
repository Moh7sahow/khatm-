// Render the Khatm ad frame by frame with headless Chromium, pipe PNG frames into FFmpeg.
//   node motion/ad/render.mjs                         -> motion/ad/out/khatm-ad-silent.mp4 (video only)
//   node motion/ad/render.mjs --stills 1,4.5,9 --dir X -> PNG stills for review
//   node motion/ad/render.mjs --from 8 --to 14         -> partial render (for quick review)
import { createServer } from "node:http";
import { readFile, mkdir, writeFile } from "node:fs/promises";
import { spawn } from "node:child_process";
import { extname, join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const HERE = dirname(fileURLToPath(import.meta.url));
const args = Object.fromEntries(process.argv.slice(2).reduce((a, v, i, arr) => (v.startsWith("--") ? a.concat([[v.slice(2), arr[i + 1]?.startsWith("--") || arr[i + 1] === undefined ? true : arr[i + 1]]]) : a), []));
const FPS = 30, DUR = 20;

const types = { ".html": "text/html", ".js": "text/javascript", ".jpg": "image/jpeg", ".png": "image/png", ".ttf": "font/ttf" };
const server = createServer(async (req, res) => {
  try {
    const p = join(HERE, decodeURIComponent(req.url.split("?")[0]).replace(/^\/$/, "/index.html"));
    res.writeHead(200, { "content-type": types[extname(p)] || "application/octet-stream" });
    res.end(await readFile(p));
  } catch { res.writeHead(404); res.end(); }
});
await new Promise(r => server.listen(0, "127.0.0.1", r));
const url = `http://127.0.0.1:${server.address().port}/index.html`;

const browser = await chromium.launch({ args: ["--disable-gpu-vsync", "--font-render-hinting=none"] });
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
page.on("console", m => console.log("[page]", m.text()));
page.on("pageerror", e => { console.error("[page error]", e); process.exitCode = 1; });
await page.goto(url);
await page.evaluate(() => document.body.classList.add("render"));
await page.evaluate(() => window.ready);
const shot = () => page.screenshot({ type: "png", clip: { x: 0, y: 0, width: 1920, height: 1080 } });

if (args.stills) {
  const dir = args.dir || join(HERE, "out", "stills");
  await mkdir(dir, { recursive: true });
  for (const s of String(args.stills).split(",")) {
    const t = +s;
    await page.evaluate(t => window.renderFrame(t), t);
    await writeFile(join(dir, `t${t.toFixed(2).padStart(5, "0")}.png`), await shot());
    console.log("still", t);
  }
} else {
  const from = +(args.from ?? 0), to = +(args.to ?? DUR);
  const out = args.out || join(HERE, "out", "khatm-ad-silent.mp4");
  await mkdir(dirname(out), { recursive: true });
  const ff = spawn("ffmpeg", ["-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", String(FPS), "-c:v", "png", "-i", "-",
    "-c:v", "libx264", "-preset", "slow", "-crf", "14", "-profile:v", "high", "-pix_fmt", "yuv420p",
    "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-movflags", "+faststart", out], { stdio: ["pipe", "inherit", "inherit"] });
  const n0 = Math.round(from * FPS), n1 = Math.round(to * FPS);
  const t0 = Date.now();
  for (let n = n0; n < n1; n++) {
    await page.evaluate(t => window.renderFrame(t), n / FPS);
    const png = await shot();
    if (!ff.stdin.write(png)) await new Promise(r => ff.stdin.once("drain", r));
    if (n % 30 === 0) console.log(`frame ${n}/${n1}  ${((Date.now() - t0) / 1000).toFixed(0)}s`);
  }
  ff.stdin.end();
  await new Promise(r => ff.on("close", r));
  console.log("wrote", out);
}
await browser.close();
server.close();
