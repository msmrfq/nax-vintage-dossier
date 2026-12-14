// QA stills without re-bundling per frame. Run from 00-setup/engine:
//   node ../tools/stills.mjs <CompositionId> <outDir> <sec> [sec ...]      (half-res jpgs f_<sec>.jpg)
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { createRequire } from "node:module";
const require = createRequire(path.resolve("package.json")); // resolve Remotion from the engine (cwd), not from tools/
const { bundle } = require("@remotion/bundler");
const { renderStill, selectComposition } = require("@remotion/renderer");

const [id, out, ...rest] = process.argv.slice(2);
const secs = rest.map(Number);
fs.mkdirSync(out, { recursive: true });

// Cross-platform Chromium detection (same logic as remotion.config.ts)
function findChromium() {
  const candidates = [];
  
  // Linux: Playwright browsers
  if (process.platform === "linux") {
    const pwDir = "/opt/pw-browsers";
    if (fs.existsSync(pwDir)) {
      try {
        const dirs = fs.readdirSync(pwDir).filter(d => d.startsWith("chromium_headless_shell"));
        for (const d of dirs) {
          const b = path.join(pwDir, d);
          const sub = fs.readdirSync(b).find(x => x.startsWith("chrome-headless-shell"));
          if (sub) candidates.push(path.join(b, sub, "chrome-headless-shell"));
        }
      } catch {}
    }
  }
  
  // Windows: Check common Chrome/Edge locations
  if (process.platform === "win32") {
    const winPaths = [
      path.join(process.env["PROGRAMFILES"] || "C:\\Program Files", "Google\\Chrome\\Application\\chrome.exe"),
      path.join(process.env["PROGRAMFILES(X86)"] || "C:\\Program Files (x86)", "Google\\Chrome\\Application\\chrome.exe"),
      path.join(process.env["PROGRAMFILES"] || "C:\\Program Files", "Microsoft\\Edge\\Application\\msedge.exe"),
      path.join(process.env["PROGRAMFILES(X86)"] || "C:\\Program Files (x86)", "Microsoft\\Edge\\Application\\msedge.exe"),
      path.join(process.env["LOCALAPPDATA"] || "", "Google\\Chrome\\Application\\chrome.exe"),
      path.join(process.env["LOCALAPPDATA"] || "", "Microsoft\\Edge\\Application\\msedge.exe"),
    ];
    for (const p of winPaths) {
      if (p && fs.existsSync(p)) candidates.push(p);
    }
  }
  
  // macOS: Check common locations
  if (process.platform === "darwin") {
    const macPaths = [
      "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
      "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
      "/Applications/Chromium.app/Contents/MacOS/Chromium",
    ];
    for (const p of macPaths) {
      if (fs.existsSync(p)) candidates.push(p);
    }
  }
  
  // Check for Puppeteer/Playwright cache
  const cacheDir = path.join(os.homedir(), ".cache", "puppeteer");
  if (fs.existsSync(cacheDir)) {
    try {
      const dirs = fs.readdirSync(cacheDir).filter(d => d.startsWith("chrome-"));
      for (const d of dirs.sort().reverse()) {
        const exe = path.join(cacheDir, d, "chrome-" + (process.platform === "win32" ? "win" : process.platform === "darwin" ? "mac" : "linux"), "chrome" + (process.platform === "win32" ? ".exe" : ""));
        if (fs.existsSync(exe)) candidates.push(exe);
      }
    } catch {}
  }
  
  return candidates.find(p => p && fs.existsSync(p));
}

const browserExecutable = findChromium();
if (browserExecutable) {
  console.log(`Using Chromium: ${browserExecutable}`);
} else {
  console.log("No system Chromium found, Remotion will download its own");
}

const serveUrl = await bundle({ entryPoint: path.resolve("src/index.ts") });
const composition = await selectComposition({ serveUrl, id, browserExecutable });

for (const s of secs) {
  const t0 = Date.now();
  await renderStill({
    composition,
    serveUrl,
    frame: Math.min(composition.durationInFrames - 1, Math.round(s * 30)),
    output: `${out}/f_${s.toFixed(2).padStart(6, "0")}.jpg`,
    imageFormat: "jpeg",
    jpegQuality: 82,
    scale: 0.5,
    browserExecutable
  });
  console.log(`${s}s ${Date.now() - t0} ms`);
}