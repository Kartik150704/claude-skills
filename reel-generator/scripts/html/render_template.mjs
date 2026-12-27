#!/usr/bin/env node
// render_template.mjs <template_dir> <data.json> <out.mp4> [--dur 2.8] [--fps 30] [--w 1080] [--h 1920] [--stills 0.5,1.2]
// Renders an HTML template frame by frame (window.Reel.seek) with Brave/Chrome via puppeteer-core -> ffmpeg mp4.
// Asset paths in data.json may be absolute file paths; they are served through /@fs/<path>.
import { createRequire } from "module";
import { spawn } from "child_process";
import http from "http";
import fs from "fs";
import path from "path";
import { fileURLToPath } from "url";
const SKILL = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const puppeteer = createRequire(path.join(SKILL, "package.json"))("puppeteer-core");
const a = process.argv.slice(2);
const opt = (k, d) => { const i = a.indexOf(`--${k}`); return i >= 0 ? a[i + 1] : d; };
const [tplDir, dataPath, out] = a.map(x => x && !x.startsWith("--") ? x : null);
const ROOT = path.resolve(tplDir, "..");             // templates/ (so ../runtime.js resolves)
const tplName = path.basename(path.resolve(tplDir));
const W = +opt("w", 1080), H = +opt("h", 1920), fps = +opt("fps", 30), dur = +opt("dur", 2.8);
const data = JSON.parse(fs.readFileSync(dataPath, "utf8"));
const fsify = v => {   // absolute file paths anywhere in the data (also inside lists / objects) -> /@fs/ URLs
  if (typeof v === "string") return (v.startsWith("/") && fs.existsSync(v)) ? "/@fs" + encodeURI(v) : v;
  if (Array.isArray(v)) return v.map(fsify);
  if (v && typeof v === "object") { for (const k of Object.keys(v)) v[k] = fsify(v[k]); return v; }
  return v;
};
fsify(data);
const MIME = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".png": "image/png", ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg", ".webp": "image/webp", ".svg": "image/svg+xml", ".json": "application/json", ".woff2": "font/woff2",
  ".ttf": "font/ttf", ".otf": "font/otf", ".mp4": "video/mp4", ".gif": "image/gif" };
const server = http.createServer((req, res) => {
  const u = decodeURIComponent(req.url.split("?")[0]);
  if (u === "/__data.json") { res.writeHead(200, { "Content-Type": "application/json" }); return res.end(JSON.stringify(data)); }
  const p = u.startsWith("/@fs/") ? u.slice(4) : path.join(ROOT, u.replace(/^\/+/, ""));
  if (!fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { "Content-Type": MIME[path.extname(p).toLowerCase()] || "application/octet-stream" });
  fs.createReadStream(p).pipe(res);
});
await new Promise(r => server.listen(0, "127.0.0.1", r));
const url = `http://127.0.0.1:${server.address().port}/${tplName}/index.html?render=1&data=/__data.json`;
const exe = process.env.CHROME_PATH || ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"].find(p => fs.existsSync(p));
const browser = await puppeteer.launch({ executablePath: exe, headless: true,
  args: ["--hide-scrollbars", "--mute-audio", "--force-device-scale-factor=1", "--font-render-hinting=none"] });
const page = await browser.newPage();
page.on("pageerror", e => console.log("[page error]", e.message));
await page.setViewport({ width: W, height: H, deviceScaleFactor: 1 });
await page.goto(url, { waitUntil: "networkidle0", timeout: 60000 });
await page.waitForFunction("window.Reel && window.Reel.ready", { timeout: 30000 });
const seek = t => page.evaluate(async t => { await window.Reel.seek(t); }, t);
const shot = type => page.screenshot({ type, quality: type === "jpeg" ? 93 : undefined, clip: { x: 0, y: 0, width: W, height: H } });
try {
  const stills = opt("stills");
  if (stills) {
    for (const t of stills.split(",").map(Number)) {
      await seek(t);
      const p = out.replace(/\.mp4$/, "") + `_t${t.toFixed(2)}.png`;
      fs.writeFileSync(p, await shot("png")); console.log(p);
    }
  } else {
    const n = Math.round(dur * fps);
    fs.mkdirSync(path.dirname(path.resolve(out)), { recursive: true });
    const ff = spawn("ffmpeg", ["-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", String(fps), "-c:v", "mjpeg",
      "-i", "-", "-frames:v", String(n), "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", out],
      { stdio: ["pipe", "inherit", "inherit"] });
    for (let f = 0; f < n; f++) {
      await seek(f / fps);
      const buf = await shot("jpeg");
      if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once("drain", r));
    }
    ff.stdin.end();
    await new Promise(r => ff.on("close", r));
    console.log(JSON.stringify({ output: out, frames: n, fps }));
  }
} finally { await browser.close(); server.close(); }
