#!/usr/bin/env node
// render.mjs - render reels/<slug>/composition/index.html frame by frame with
// Google Chrome (puppeteer-core) and pipe the frames into ffmpeg.
//
//   node render.mjs reels/<slug> [--fps 30] [--from s] [--to s] [--poster-at s]
//   node render.mjs reels/<slug> --stills auto|0.5,3.2,...      (PNG stills into qa/)
//
// The page must expose window.Reel with ready() and seek(t) (reel-runtime.js).
import { createRequire } from "module";
import { spawn, execFileSync } from "child_process";
import http from "http";
import fs from "fs";
import path from "path";
import { fileURLToPath } from "url";

const SKILL = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const require = createRequire(path.join(SKILL, "package.json"));
const puppeteer = require("puppeteer-core");

const args = process.argv.slice(2);
const proj = path.resolve(args[0] || ".");
const opt = (k, d) => { const i = args.indexOf(`--${k}`); return i >= 0 ? args[i + 1] : d; };
const comp = path.join(proj, "composition");
const tl = JSON.parse(fs.readFileSync(path.join(proj, "timeline.json"), "utf8"));
const W = tl.width || 1080, H = tl.height || 1920;
const fps = Number(opt("fps", tl.fps || 30));
const CHROME = process.env.CHROME_PATH || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";

// --- static server for composition/ (avoids file:// CORS for textures/fonts)
const MIME = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css",
  ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".svg": "image/svg+xml",
  ".woff2": "font/woff2", ".woff": "font/woff", ".ttf": "font/ttf", ".otf": "font/otf", ".json": "application/json",
  ".mp4": "video/mp4", ".wav": "audio/wav", ".mp3": "audio/mpeg" };
const server = http.createServer((req, res) => {
  const p = path.join(comp, decodeURIComponent(req.url.split("?")[0]).replace(/^\/+/, "") || "index.html");
  if (!p.startsWith(comp) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { "Content-Type": MIME[path.extname(p).toLowerCase()] || "application/octet-stream" });
  fs.createReadStream(p).pipe(res);
});
await new Promise(r => server.listen(0, "127.0.0.1", r));
const url = `http://127.0.0.1:${server.address().port}/index.html?render=1`;

const browser = await puppeteer.launch({
  executablePath: CHROME, headless: true,
  args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist",
         "--force-device-scale-factor=1", "--hide-scrollbars", "--mute-audio"],
});
const page = await browser.newPage();
page.on("console", m => { if (["error", "warning"].includes(m.type())) console.log(`[page ${m.type()}] ${m.text()}`); });
page.on("pageerror", e => console.log(`[page error] ${e.message}`));
await page.setViewport({ width: W, height: H, deviceScaleFactor: 1 });
await page.goto(url, { waitUntil: "networkidle0" });
await page.waitForFunction("window.Reel && window.Reel.ready", { timeout: 30000 });
await page.evaluate("window.Reel.ready()");
const seek = t => page.evaluate(async t => { await window.Reel.seek(t); }, t);
const shot = (type) => page.screenshot({ type, quality: type === "jpeg" ? 95 : undefined, clip: { x: 0, y: 0, width: W, height: H } });

const stills = opt("stills");
try {
  if (stills) {
    let times;
    if (stills === "auto") {
      times = [];
      for (const s of tl.segments) {
        times.push(+(s.start + s.dur * 0.6).toFixed(2));         // settled mid-segment
        if (s.start > 0) times.push(+(s.start + 0.12).toFixed(2)); // just after the cut / mid-transition
      }
    } else times = stills.split(",").map(Number);
    const qa = path.join(proj, "qa"); fs.mkdirSync(qa, { recursive: true });
    for (const t of times) {
      await seek(t);
      fs.writeFileSync(path.join(qa, `t${t.toFixed(2).padStart(6, "0")}.png`), await shot("png"));
    }
    console.log(`${times.length} stills -> ${qa}`);
  } else {
    const from = Number(opt("from", 0)), to = Number(opt("to", tl.duration));
    const n = Math.round((to - from) * fps);
    const outDir = path.join(proj, "out"); fs.mkdirSync(outDir, { recursive: true });
    const out = path.join(outDir, from === 0 && to === tl.duration ? "video.mp4" : `slice_${from}-${to}.mp4`);
    const ff = spawn("ffmpeg", ["-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", String(fps), "-c:v", "mjpeg",
      "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
      "-r", String(fps), "-movflags", "+faststart", out], { stdio: ["pipe", "inherit", "inherit"] });
    const posterAt = opt("poster-at");
    if (posterAt !== undefined) {
      await seek(Number(posterAt));
      const buf = await shot("jpeg");
      fs.writeFileSync(path.join(outDir, "poster.jpg"), buf);
    }
    const t0 = Date.now();
    for (let f = 0; f < n; f++) {
      const t = from + f / fps;
      await seek(f === 0 && posterAt !== undefined && from === 0 ? Number(posterAt) : t);
      const buf = await shot("jpeg");
      if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once("drain", r));
      if (f % fps === 0) process.stdout.write(`\r  frame ${f}/${n}  ${((Date.now() - t0) / 1000).toFixed(0)}s`);
    }
    ff.stdin.end();
    await new Promise((res, rej) => ff.on("close", c => c === 0 ? res() : rej(new Error("ffmpeg exited " + c))));
    console.log(`\n-> ${out}  (${n} frames, ${((Date.now() - t0) / 1000).toFixed(0)}s)`);
    if (posterAt === undefined) {
      // still write a poster from the middle of the first segment's settled hold
      const s0 = tl.segments[0];
      execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-ss", String(s0.start + s0.dur * 0.8), "-i", out,
        "-frames:v", "1", "-q:v", "2", path.join(outDir, "poster.jpg")]);
    }
  }
} finally {
  await browser.close(); server.close();
}
