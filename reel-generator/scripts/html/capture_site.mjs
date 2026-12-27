#!/usr/bin/env node
// capture_site.mjs URL OUT_PREFIX [--w 432] [--h 936] [--scale 2.5] [--wait 4000] [--shots 4] [--mobile 0 = desktop]
// Phone-sized screenshots of a website at several scroll positions (OUT_PREFIX_0.png, _1.png ...) with Brave/Chrome.
import { createRequire } from "module";
import path from "path";
import { fileURLToPath } from "url";
const SKILL = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const puppeteer = createRequire(path.join(SKILL, "package.json"))("puppeteer-core");
const a = process.argv.slice(2);
const opt = (k, d) => { const i = a.indexOf(`--${k}`); return i >= 0 ? a[i + 1] : d; };
const [url, prefix] = a;
import fs from "fs";
const exe = process.env.CHROME_PATH || ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"].find(p => fs.existsSync(p));
const browser = await puppeteer.launch({ executablePath: exe, headless: true, args: ["--hide-scrollbars", "--mute-audio"] });
const page = await browser.newPage();
const W = +opt("w", 432), H = +opt("h", 936);
await page.setViewport({ width: W, height: H, deviceScaleFactor: +opt("scale", 2.5), isMobile: opt("mobile", "1") !== "0", hasTouch: opt("mobile", "1") !== "0" });
await page.goto(url, { waitUntil: "networkidle2", timeout: 45000 }).catch(() => {});
await new Promise(r => setTimeout(r, +opt("wait", 4000)));
const total = await page.evaluate(() => document.documentElement.scrollHeight);
const n = +opt("shots", 4);
for (let i = 0; i < n; i++) {
  const y = Math.min(Math.max(0, total - H), Math.round(i * H * 0.9));
  await page.evaluate(y => window.scrollTo(0, y), y);
  await new Promise(r => setTimeout(r, 1200));
  await page.screenshot({ path: `${prefix}_${i}.png` });
  console.log(`${prefix}_${i}.png  scrollY=${y}`);
}
await browser.close();
