import { Config } from "@remotion/cli/config";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

Config.setEntryPoint("./src/index.ts");

// Cross-platform Chromium detection
function findChromium(): string | undefined {
  const candidates: string[] = [];
  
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

const chromium = findChromium();
if (chromium) {
  Config.setBrowserExecutable(chromium);
  console.log(`Using Chromium: ${chromium}`);
} else {
  console.log("No system Chromium found, Remotion will download its own");
}

Config.setVideoImageFormat("jpeg");
Config.setJpegQuality(92);