#!/usr/bin/env node
"use strict";

const http = require("node:http");
const { execFileSync } = require("node:child_process");
const crypto = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const os = require("node:os");

// PORT: honor an explicit 0 (ephemeral) instead of falling back to 4097.
const PORT = (() => {
  const raw = process.env.PORT;
  if (raw === undefined || String(raw).trim() === "") return 4097;
  const n = Number(raw);
  return Number.isInteger(n) && n >= 0 && n <= 65535 ? n : 4097;
})();
const HOST = process.env.HOST || "0.0.0.0";
const OPENCODE_URL = (process.env.OPENCODE_URL || "http://127.0.0.1:4096").replace(/\/+$/, "");
const REPO_ROOT = fs.realpathSync(process.cwd());
const AUTH_TOKEN = process.env.GIT_MONITOR_TOKEN || crypto.randomBytes(6).toString("hex");
const AUTH_TOKEN_BUF = Buffer.from(AUTH_TOKEN, "utf8");

// --- Security & Path Guards ---
function verifyToken(req, urlObj) {
  const provided = req.headers["x-auth-token"] || urlObj.searchParams.get("token") || "";
  const providedBuf = Buffer.from(String(provided), "utf8");
  if (providedBuf.length !== AUTH_TOKEN_BUF.length) return false;
  return crypto.timingSafeEqual(providedBuf, AUTH_TOKEN_BUF);
}

function resolveSafeRepoPath(relPath) {
  if (typeof relPath !== "string" || !relPath.trim() || relPath.includes("\0")) {
    throw Object.assign(new Error("Invalid path"), { status: 400 });
  }
  const resolved = path.resolve(REPO_ROOT, relPath);
  if (resolved !== REPO_ROOT && !resolved.startsWith(REPO_ROOT + path.sep)) {
    throw Object.assign(new Error("Path traversal blocked"), { status: 403 });
  }
  return path.relative(REPO_ROOT, resolved).split(path.sep).join("/");
}

// --- Git Execution & FIFO Mutation Queue ---
function runGit(args, opts = {}) {
  try {
    const out = execFileSync("git", args, {
      cwd: REPO_ROOT,
      encoding: "utf8",
      timeout: opts.timeout || 15000,
      maxBuffer: 10 * 1024 * 1024,
      stdio: ["ignore", "pipe", "pipe"],
    });
    return out;
  } catch (err) {
    const stderr = err.stderr ? String(err.stderr).trim() : err.message;
    const error = new Error(stderr || "Git command failed");
    error.code = err.status;
    error.isLockError = /index\.lock|Unable to create.*lock/i.test(stderr);
    throw error;
  }
}

class GitMutationQueue {
  constructor() {
    this.tail = Promise.resolve();
  }

  enqueue(taskFn) {
    const run = this.tail.then(() => this.executeWithRetry(taskFn));
    this.tail = run.catch(() => {});
    return run;
  }

  async executeWithRetry(taskFn) {
    const delays = [100, 250, 600, 1200, 2500];
    for (let attempt = 0; attempt <= delays.length; attempt++) {
      try {
        return await taskFn();
      } catch (err) {
        if (err.isLockError && attempt < delays.length) {
          await new Promise((r) => setTimeout(r, delays[attempt]));
          continue;
        }
        if (err.isLockError) err.status = 409;
        throw err;
      }
    }
  }
}

const mutationQueue = new GitMutationQueue();

// --- Repository & OpenCode State ---
const sseClients = new Set();
let lastStateHash = "";
let cachedState = null;
let agentStatus = "idle";
let agentIdleTimer = null;
let lastAgentEvent = { text: "opencode · ready", ts: Date.now() };
let refreshTimer = null;

function collectGitState() {
  let branch = "HEAD";
  let ahead = 0;
  let behind = 0;
  const staged = [];
  const unstaged = [];
  const untracked = [];

  try {
    const statusRaw = runGit(["status", "--porcelain=v1", "-b"]);
    const lines = statusRaw.split(/\r?\n/).filter(Boolean);

    for (const line of lines) {
      if (line.startsWith("## ")) {
        const header = line.slice(3);
        const branchPart = header.split("...")[0].trim();
        branch = branchPart.replace(/^No commits yet on /, "") || "HEAD";
        const aheadMatch = header.match(/ahead (\d+)/);
        const behindMatch = header.match(/behind (\d+)/);
        if (aheadMatch) ahead = Number(aheadMatch[1]);
        if (behindMatch) behind = Number(behindMatch[1]);
        continue;
      }

      const x = line[0];
      const y = line[1];
      let filePath = line.slice(3);
      if (filePath.includes(" -> ")) filePath = filePath.split(" -> ").pop();
      filePath = filePath.replace(/^"|"$/g, "");

      if (x === "?" && y === "?") {
        untracked.push({ path: filePath, status: "U" });
      } else {
        if (x !== " " && x !== "?") staged.push({ path: filePath, status: x });
        if (y !== " " && y !== "?") unstaged.push({ path: filePath, status: y });
      }
    }
  } catch (err) {
    return {
      error: err.message,
      branch: "no-git",
      ahead: 0,
      behind: 0,
      staged: [],
      unstaged: [],
      untracked: [],
      history: [],
      agentStatus,
      lastAgentEvent,
    };
  }

  let history = [];
  try {
    const logRaw = runGit(["log", "-n", "25", "--pretty=format:%H|%h|%an|%ar|%D|%s"]);
    history = logRaw
      .split(/\r?\n/)
      .filter(Boolean)
      .map((row) => {
        const [fullHash, hash, author, time, refs, ...msgParts] = row.split("|");
        return {
          fullHash,
          hash,
          author,
          time,
          head: /HEAD/.test(refs || ""),
          msg: msgParts.join("|"),
        };
      });
  } catch {
    history = [];
  }

  return { branch, ahead, behind, staged, unstaged, untracked, history, agentStatus, lastAgentEvent };
}

function broadcastEvent(eventName, payload) {
  const frame = `event: ${eventName}\ndata: ${JSON.stringify(payload)}\n\n`;
  for (const res of sseClients) {
    try {
      res.write(frame);
    } catch {
      sseClients.delete(res);
    }
  }
}

function syncAndBroadcast(force = false) {
  const next = collectGitState();
  const digest = crypto.createHash("sha256").update(JSON.stringify(next)).digest("hex");
  cachedState = next;
  if (force || digest !== lastStateHash) {
    lastStateHash = digest;
    broadcastEvent("state_update", next);
  }
}

function scheduleDebouncedSync() {
  clearTimeout(refreshTimer);
  refreshTimer = setTimeout(() => syncAndBroadcast(false), 150);
}

// --- OpenCode Upstream SSE Client ---
let upstreamReq = null;
let reconnectAttempt = 0;

function connectOpenCodeEvents() {
  const target = new URL("/event", OPENCODE_URL);
  upstreamReq = http.get(target, (res) => {
    reconnectAttempt = 0;
    let buffer = "";
    res.setEncoding("utf8");

    res.on("data", (chunk) => {
      buffer += chunk;
      let idx;
      while ((idx = buffer.indexOf("\n")) !== -1) {
        const line = buffer.slice(0, idx).trim();
        buffer = buffer.slice(idx + 1);
        if (!line.startsWith("data:")) continue;
        const rawJson = line.slice(5).trim();
        try {
          const evt = JSON.parse(rawJson);
          handleOpenCodeEvent(evt);
        } catch {
          // Ignore non-JSON frames
        }
      }
    });

    res.on("end", scheduleUpstreamReconnect);
    res.on("error", scheduleUpstreamReconnect);
  });

  upstreamReq.on("error", scheduleUpstreamReconnect);
}

function scheduleUpstreamReconnect() {
  const base = Math.min(10000, 500 * Math.pow(2, reconnectAttempt++));
  const jitter = Math.floor(Math.random() * 250);
  setTimeout(connectOpenCodeEvents, base + jitter);
}

function handleOpenCodeEvent(evt) {
  const type = String(evt?.type || evt?.event || "");
  const props = evt?.properties || evt?.data || {};
  const tool = props?.tool || props?.name || "";
  const filePath = props?.path || props?.file || props?.args?.filePath || props?.args?.path || "";

  if (/tool|file|write|edit|patch|session/i.test(type) || tool) {
    agentStatus = "busy";
    clearTimeout(agentIdleTimer);
    agentIdleTimer = setTimeout(() => {
      agentStatus = "idle";
      syncAndBroadcast(true);
    }, 2500);

    const label = filePath
      ? path.relative(REPO_ROOT, path.resolve(REPO_ROOT, filePath))
      : tool || type;

    lastAgentEvent = {
      text: `opencode · ${tool || "active"} ${label}`.trim(),
      ts: Date.now(),
    };

    scheduleDebouncedSync();
  }
}

// --- HTTP Helpers ---
function sendJson(res, status, body) {
  const json = JSON.stringify(body);
  res.writeHead(status, {
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
  });
  res.end(json);
}

function readJsonBody(req) {
  return new Promise((resolve, reject) => {
    let raw = "";
    req.on("data", (chunk) => {
      raw += chunk;
      if (raw.length > 1024 * 1024) {
        reject(Object.assign(new Error("Payload too large"), { status: 413 }));
        req.destroy();
      }
    });
    req.on("end", () => {
      if (!raw) return resolve({});
      try {
        resolve(JSON.parse(raw));
      } catch {
        reject(Object.assign(new Error("Invalid JSON"), { status: 400 }));
      }
    });
    req.on("error", reject);
  });
}

// --- Embedded Minimal OpenCode UI ---
const HTML_UI = `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>git · opencode</title>
<style>
:root {
  --bg: #0d0d0d; --surface: #141414; --surface-hover: #1a1a1a;
  --border: #222222; --border-strong: #303030; --text: #e5e5e5;
  --text-dim: #737373; --text-faint: #525252; --accent: #f5f5f5;
  --accent-text: #0d0d0d; --green: #4ade80; --amber: #fbbf24;
  --red: #f87171; --blue: #60a5fa;
  --font-sans: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", sans-serif;
  --font-mono: "JetBrains Mono", "SFMono-Regular", Consolas, Menlo, monospace;
}
* { box-sizing: border-box; margin: 0; padding: 0; -webkit-tap-highlight-color: transparent; }
body { background: #080808; color: var(--text); font-family: var(--font-sans); font-size: 13.5px; line-height: 1.5; display: flex; justify-content: center; min-height: 100vh; }
.shell { width: 100%; max-width: 480px; background: var(--bg); border-left: 1px solid var(--border); border-right: 1px solid var(--border); min-height: 100vh; display: flex; flex-direction: column; }
header { padding: 14px 16px; border-bottom: 1px solid var(--border); display: flex; align-items: center; justify-content: space-between; position: sticky; top: 0; background: rgba(13,13,13,0.92); backdrop-filter: blur(8px); z-index: 20; }
.branch-trigger { display: inline-flex; align-items: center; gap: 7px; background: transparent; border: 1px solid var(--border); color: var(--text); font-family: var(--font-mono); font-size: 12px; padding: 5px 10px; border-radius: 6px; cursor: pointer; }
.sync-count { color: var(--text-dim); font-size: 11px; }
.header-right { display: flex; align-items: center; gap: 6px; }
.status-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--green); }
.status-dot.busy { background: var(--blue); animation: pulse 1.1s infinite; }
@keyframes pulse { 0%,100% { opacity: 1; transform: scale(1); } 50% { opacity: 0.4; transform: scale(1.35); } }
.ghost-btn { background: transparent; border: 1px solid var(--border); color: var(--text-dim); font-family: var(--font-mono); font-size: 11.5px; padding: 5px 9px; border-radius: 6px; cursor: pointer; }
.ghost-btn:hover { color: var(--text); border-color: var(--border-strong); }
.agent-strip { padding: 9px 16px; border-bottom: 1px solid var(--border); display: flex; align-items: center; justify-content: space-between; gap: 10px; font-family: var(--font-mono); font-size: 11.5px; color: var(--text-dim); background: var(--surface); }
.agent-strip span { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tabs { display: flex; padding: 0 16px; border-bottom: 1px solid var(--border); gap: 18px; }
.tab { background: none; border: none; border-bottom: 2px solid transparent; color: var(--text-dim); font-size: 13px; font-weight: 500; padding: 10px 2px; cursor: pointer; display: inline-flex; align-items: center; gap: 6px; }
.tab.active { color: var(--text); border-bottom-color: var(--text); }
.tab-badge { font-family: var(--font-mono); font-size: 11px; color: var(--text-dim); }
.composer { padding: 14px 16px; border-bottom: 1px solid var(--border); }
.composer textarea { width: 100%; background: var(--surface); border: 1px solid var(--border); border-radius: 8px; color: var(--text); font-family: var(--font-sans); font-size: 13.5px; padding: 10px 12px; resize: none; outline: none; }
.composer textarea:focus { border-color: var(--border-strong); }
.composer-footer { display: flex; align-items: center; justify-content: space-between; margin-top: 10px; gap: 8px; }
.stage-all-link { background: none; border: none; color: var(--text-dim); font-family: var(--font-mono); font-size: 11.5px; cursor: pointer; }
.btn-group { display: flex; gap: 6px; }
.btn-primary { background: var(--accent); color: var(--accent-text); border: none; border-radius: 6px; padding: 6px 12px; font-size: 12.5px; font-weight: 600; cursor: pointer; }
.btn-primary:disabled, .btn-secondary:disabled { opacity: 0.25; cursor: not-allowed; }
.btn-secondary { background: var(--surface); color: var(--text); border: 1px solid var(--border); border-radius: 6px; padding: 6px 11px; font-size: 12.5px; font-weight: 500; cursor: pointer; }
.group-header { padding: 14px 16px 6px; display: flex; align-items: center; justify-content: space-between; font-family: var(--font-mono); font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--text-dim); }
.group-action { background: none; border: none; color: var(--text-dim); font-family: var(--font-mono); font-size: 11px; cursor: pointer; }
.file-item { padding: 10px 16px; display: flex; align-items: center; justify-content: space-between; gap: 12px; border-bottom: 1px solid rgba(34,34,34,0.55); cursor: pointer; }
.file-item:hover { background: var(--surface-hover); }
.file-left { display: flex; align-items: center; gap: 10px; min-width: 0; flex: 1; }
.tag { font-family: var(--font-mono); font-size: 11px; font-weight: 600; width: 14px; text-align: center; flex-shrink: 0; }
.tag-M { color: var(--amber); } .tag-A, .tag-U { color: var(--green); } .tag-D { color: var(--red); }
.path-wrap { min-width: 0; }
.file-title { font-family: var(--font-mono); font-size: 12.5px; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.file-sub { font-family: var(--font-mono); font-size: 11px; color: var(--text-dim); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.file-actions { display: flex; align-items: center; gap: 4px; flex-shrink: 0; }
.pill-action { background: var(--surface); border: 1px solid var(--border); color: var(--text-dim); font-family: var(--font-mono); font-size: 11px; padding: 3px 8px; border-radius: 5px; cursor: pointer; }
.pill-action:hover { color: var(--text); border-color: var(--border-strong); }
.commit-item { padding: 12px 16px; border-bottom: 1px solid var(--border); cursor: pointer; }
.commit-item:hover { background: var(--surface-hover); }
.commit-title { font-size: 13.5px; color: var(--text); font-weight: 500; }
.commit-meta { margin-top: 4px; display: flex; align-items: center; gap: 8px; font-family: var(--font-mono); font-size: 11px; color: var(--text-dim); }
.head-pill { color: var(--green); background: rgba(74,222,128,0.1); padding: 1px 6px; border-radius: 4px; }
.sheet { position: fixed; inset: 0; background: var(--bg); max-width: 480px; margin: 0 auto; z-index: 40; display: none; flex-direction: column; }
.sheet.open { display: flex; }
.sheet-head { padding: 12px 16px; border-bottom: 1px solid var(--border); display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.sheet-path { font-family: var(--font-mono); font-size: 12px; color: var(--text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.diff-body { flex: 1; overflow: auto; padding: 12px 0; font-family: var(--font-mono); font-size: 12px; line-height: 1.6; }
.d-line { padding: 1px 16px; white-space: pre; }
.d-hunk { color: var(--text-dim); padding-top: 6px; padding-bottom: 6px; }
.d-add { background: rgba(74,222,128,0.1); color: #86efac; }
.d-del { background: rgba(248,113,113,0.1); color: #fca5a5; }
.modal-bg { position: fixed; inset: 0; background: rgba(0,0,0,0.72); z-index: 50; display: none; align-items: flex-end; justify-content: center; }
.modal-bg.open { display: flex; }
.modal-card { width: 100%; max-width: 480px; background: var(--surface); border-top: 1px solid var(--border-strong); border-radius: 14px 14px 0 0; padding: 16px; max-height: 75vh; overflow: auto; }
.modal-title { font-family: var(--font-mono); font-size: 12px; color: var(--text-dim); margin-bottom: 10px; display: flex; justify-content: space-between; }
.branch-opt { padding: 10px 12px; border-radius: 6px; font-family: var(--font-mono); font-size: 12.5px; display: flex; justify-content: space-between; cursor: pointer; }
.branch-opt:hover { background: var(--surface-hover); }
.new-branch { margin-top: 12px; display: flex; gap: 8px; }
.new-branch input { flex: 1; background: var(--bg); border: 1px solid var(--border); border-radius: 6px; color: var(--text); font-family: var(--font-mono); font-size: 12px; padding: 8px 10px; outline: none; }
.toast { position: fixed; bottom: 18px; left: 50%; transform: translateX(-50%); background: var(--text); color: var(--bg); font-family: var(--font-mono); font-size: 11.5px; font-weight: 500; padding: 7px 14px; border-radius: 999px; opacity: 0; pointer-events: none; transition: opacity 0.18s ease; z-index: 70; max-width: 90%; text-align: center; }
.toast.show { opacity: 1; }
.hidden { display: none; }
.empty { padding: 24px 16px; text-align: center; color: var(--text-faint); font-family: var(--font-mono); font-size: 12px; }
</style>
</head>
<body>
<div class="shell">
  <header>
    <button class="branch-trigger" onclick="openBranches()">
      <span id="branchName">...</span>
      <span class="sync-count" id="syncBadge"></span>
    </button>
    <div class="header-right">
      <span class="status-dot" id="agentDot"></span>
      <span id="connState" class="sync-count">loading...</span>
      <button class="ghost-btn" onclick="remoteOp('fetch')">fetch</button>
      <button class="ghost-btn" onclick="remoteOp('pull')">pull</button>
      <button class="ghost-btn" onclick="remoteOp('push')">push</button>
    </div>
  </header>

  <div class="agent-strip">
    <span id="agentFeed">opencode · connecting...</span>
    <span>●</span>
  </div>

  <div class="tabs">
    <button class="tab active" id="tabChanges" onclick="switchTab('changes')">Changes <span class="tab-badge" id="badgeChanges">0</span></button>
    <button class="tab" id="tabHistory" onclick="switchTab('history')">History <span class="tab-badge" id="badgeHistory">0</span></button>
  </div>

  <div id="viewChanges">
    <div class="composer">
      <textarea id="msgInput" rows="2" placeholder="commit message" oninput="syncButtons()"></textarea>
      <div class="composer-footer">
        <button class="stage-all-link" onclick="apiPost('/api/stage', { all: true })">+ stage all</button>
        <div class="btn-group">
          <button class="btn-secondary" id="btnCommit" onclick="commit(false)" disabled>Commit</button>
          <button class="btn-primary" id="btnCommitPush" onclick="commit(true)" disabled>Commit & Push</button>
        </div>
      </div>
    </div>

    <div id="stagedWrap" class="hidden">
      <div class="group-header">
        <span>Staged (<span id="countStaged">0</span>)</span>
        <button class="group-action" onclick="apiPost('/api/unstage', { all: true })">unstage all</button>
      </div>
      <div id="listStaged"></div>
    </div>

    <div class="group-header">
      <span>Modified &amp; Untracked (<span id="countUnstaged">0</span>)</span>
    </div>
    <div id="listUnstaged"></div>
  </div>

  <div id="viewHistory" class="hidden"></div>
</div>

<div class="sheet" id="diffSheet">
  <div class="sheet-head">
    <button class="ghost-btn" onclick="closeDiff()">← back</button>
    <span class="sheet-path" id="diffPath"></span>
    <button class="ghost-btn" id="diffStageBtn" onclick="toggleDiffStage()">stage</button>
  </div>
  <div class="diff-body" id="diffBody"></div>
</div>

<div class="modal-bg" id="branchModal" onclick="closeBranches(event)">
  <div class="modal-card">
    <div class="modal-title">
      <span>SWITCH BRANCH</span>
      <button class="ghost-btn" onclick="closeBranches()">✕</button>
    </div>
    <div id="branchOptions"></div>
    <div class="new-branch">
      <input id="newBranchName" placeholder="new branch name" />
      <button class="btn-secondary" onclick="createBranch()">Create</button>
    </div>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>
const urlParams = new URLSearchParams(window.location.search);
if (urlParams.get("token")) {
  localStorage.setItem("git_monitor_token", urlParams.get("token"));
  urlParams.delete("token");
  const clean = window.location.pathname + (urlParams.toString() ? "?" + urlParams.toString() : "");
  window.history.replaceState({}, "", clean);
}

let token = localStorage.getItem("git_monitor_token") || "";
if (!token) {
  token = prompt("Enter git-monitor access token:") || "";
  if (token) localStorage.setItem("git_monitor_token", token);
}

let state = {
  branch: "...",
  ahead: 0,
  behind: 0,
  staged: [],
  unstaged: [],
  untracked: [],
  history: [],
  agentStatus: "idle",
  lastAgentEvent: { text: "" }
};
let activeDiff = null;

async function apiGet(path) {
  const res = await fetch(path, { headers: { "x-auth-token": token } });
  const json = await res.json();
  if (!json.ok) throw new Error(json.error || "Request failed");
  return json.data;
}

async function apiPost(path, body) {
  try {
    const res = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json", "x-auth-token": token },
      body: JSON.stringify(body || {})
    });
    const json = await res.json();
    if (!json.ok) throw new Error(json.error || "Action failed");
    if (json.data && json.data.message) toast(json.data.message);
    return json.data;
  } catch (err) {
    toast("error: " + err.message);
  }
}

function splitPath(p) {
  const i = p.lastIndexOf("/");
  return i === -1 ? { name: p, dir: "" } : { name: p.slice(i + 1), dir: p.slice(0, i) };
}

function esc(s) {
  return String(s)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function encodedPath(p) {
  return encodeURIComponent(p).replace(/'/g, "%27");
}

function fileItem(f, bucket) {
  const parts = splitPath(f.path);
  const enc = encodedPath(f.path);
  const dirHtml = parts.dir ? '<div class="file-sub">' + esc(parts.dir) + '</div>' : '';
  let actions = '';

  if (bucket === "staged") {
    actions =
      '<button class="pill-action" onclick="event.stopPropagation();unstageFile(decodeURIComponent(\\'' + enc + '\\'))">− unstage</button>';
  } else {
    actions =
      '<button class="pill-action" onclick="event.stopPropagation();stageFile(decodeURIComponent(\\'' + enc + '\\'))">+ stage</button>' +
      '<button class="pill-action" onclick="event.stopPropagation();discardFile(decodeURIComponent(\\'' + enc + '\\'), ' + (bucket === "untracked") + ')">↺</button>';
  }

  return '<div class="file-item" onclick="openDiff(decodeURIComponent(\\'' + enc + '\\'), \\'' + bucket + '\\')">' +
    '<div class="file-left">' +
      '<span class="tag tag-' + esc(f.status) + '">' + esc(f.status) + '</span>' +
      '<div class="path-wrap">' +
        '<div class="file-title">' + esc(parts.name) + '</div>' +
        dirHtml +
      '</div>' +
    '</div>' +
    '<div class="file-actions">' + actions + '</div>' +
  '</div>';
}

function render() {
  document.getElementById("branchName").textContent = state.branch;

  const syncParts = [];
  if (state.ahead > 0) syncParts.push("↑" + state.ahead);
  if (state.behind > 0) syncParts.push("↓" + state.behind);
  document.getElementById("syncBadge").textContent = syncParts.join(" ");

  const dot = document.getElementById("agentDot");
  dot.classList.toggle("busy", state.agentStatus === "busy");
  document.getElementById("agentFeed").textContent =
    (state.lastAgentEvent && state.lastAgentEvent.text) || "opencode · idle";

  const combinedUnstaged = state.unstaged
    .map(function (f) { return Object.assign({}, f, { bucket: "unstaged" }); })
    .concat(state.untracked.map(function (f) { return Object.assign({}, f, { bucket: "untracked" }); }));

  document.getElementById("badgeChanges").textContent = state.staged.length + combinedUnstaged.length;
  document.getElementById("badgeHistory").textContent = state.history.length;
  document.getElementById("countStaged").textContent = state.staged.length;
  document.getElementById("countUnstaged").textContent = combinedUnstaged.length;
  document.getElementById("stagedWrap").classList.toggle("hidden", state.staged.length === 0);

  document.getElementById("listStaged").innerHTML = state.staged
    .map(function (f) { return fileItem(f, "staged"); })
    .join("");

  const unstagedEl = document.getElementById("listUnstaged");
  if (!combinedUnstaged.length && !state.staged.length) {
    unstagedEl.innerHTML = '<div class="empty">Working tree clean</div>';
  } else {
    unstagedEl.innerHTML = combinedUnstaged
      .map(function (f) { return fileItem(f, f.bucket); })
      .join("");
  }

  document.getElementById("viewHistory").innerHTML = state.history.map(function (c) {
    return '<div class="commit-item" onclick="inspectCommit(\\'' + esc(c.hash) + '\\')">' +
      '<div class="commit-title">' + esc(c.msg) + '</div>' +
      '<div class="commit-meta">' +
        '<span>' + esc(c.hash) + '</span>' +
        (c.head ? '<span class="head-pill">HEAD</span>' : '') +
        '<span>' + esc(c.author) + ' · ' + esc(c.time) + '</span>' +
      '</div>' +
    '</div>';
  }).join("");

  syncButtons();
}

function switchTab(tab) {
  const isChanges = tab === "changes";
  document.getElementById("tabChanges").classList.toggle("active", isChanges);
  document.getElementById("tabHistory").classList.toggle("active", !isChanges);
  document.getElementById("viewChanges").classList.toggle("hidden", !isChanges);
  document.getElementById("viewHistory").classList.toggle("hidden", isChanges);
}

function syncButtons() {
  const ok =
    document.getElementById("msgInput").value.trim().length > 0 &&
    state.staged.length > 0;
  document.getElementById("btnCommit").disabled = !ok;
  document.getElementById("btnCommitPush").disabled = !ok;
}

async function commit(push) {
  const el = document.getElementById("msgInput");
  const message = el.value.trim();
  if (!message) return;
  const res = await apiPost("/api/commit", { message: message, push: push });
  if (res) el.value = "";
  syncButtons();
}

function remoteOp(op) {
  toast(op + "...");
  apiPost("/api/" + op, {});
}

function stageFile(file) {
  apiPost("/api/stage", { files: [file] });
}

function unstageFile(file) {
  apiPost("/api/unstage", { files: [file] });
}

function discardFile(file, untracked) {
  if (confirm((untracked ? "Delete untracked file " : "Discard changes in ") + file + "?")) {
    apiPost("/api/discard", { file: file, untracked: untracked });
  }
}

async function openDiff(file, type) {
  try {
    const data = await apiGet("/api/diff?file=" + encodeURIComponent(file) + "&type=" + encodeURIComponent(type));
    activeDiff = { file: file, type: type };
    document.getElementById("diffPath").textContent = file;
    document.getElementById("diffStageBtn").textContent = type === "staged" ? "unstage" : "stage";
    const lines = (data.diff || "(empty)").split(/\\r?\\n/);
    document.getElementById("diffBody").innerHTML = lines.map(function (l) {
      let cls = "";
      if (l.startsWith("@@")) cls = "d-hunk";
      else if (l.startsWith("+") && !l.startsWith("+++")) cls = "d-add";
      else if (l.startsWith("-") && !l.startsWith("---")) cls = "d-del";
      return '<div class="d-line ' + cls + '">' + esc(l) + '</div>';
    }).join("");
    document.getElementById("diffSheet").classList.add("open");
  } catch (err) {
    toast("error: " + err.message);
  }
}

function toggleDiffStage() {
  if (!activeDiff) return;
  const file = activeDiff.file;
  const type = activeDiff.type;
  closeDiff();
  apiPost(type === "staged" ? "/api/unstage" : "/api/stage", { files: [file] });
}

function closeDiff() {
  document.getElementById("diffSheet").classList.remove("open");
  activeDiff = null;
}

async function inspectCommit(hash) {
  try {
    const data = await apiGet("/api/commit-detail?hash=" + encodeURIComponent(hash));
    activeDiff = null;
    document.getElementById("diffPath").textContent = hash.slice(0, 7);
    document.getElementById("diffStageBtn").style.display = "none";
    document.getElementById("diffBody").innerHTML = (data.detail || "")
      .split(/\\r?\\n/)
      .map(function (l) { return '<div class="d-line">' + esc(l) + '</div>'; })
      .join("");
    document.getElementById("diffSheet").classList.add("open");
  } catch (err) {
    toast("error: " + err.message);
  }
}

async function openBranches() {
  try {
    const branches = await apiGet("/api/branches");
    document.getElementById("branchOptions").innerHTML = branches.map(function (b) {
      const enc = encodeURIComponent(b.name).replace(/'/g, "%27");
      return '<div class="branch-opt" onclick="checkout(decodeURIComponent(\\'' + enc + '\\'), false)">' +
        '<span>' + esc(b.name) + '</span>' +
        '<span>' + (b.current ? "●" : "") + '</span>' +
      '</div>';
    }).join("");
    document.getElementById("branchModal").classList.add("open");
  } catch (err) {
    toast("error: " + err.message);
  }
}

function closeBranches(e) {
  if (!e || e.target.id === "branchModal") {
    document.getElementById("branchModal").classList.remove("open");
    document.getElementById("diffStageBtn").style.display = "";
  }
}

async function checkout(branch, create) {
  closeBranches();
  await apiPost("/api/checkout", { branch: branch, create: create });
}

function createBranch() {
  const el = document.getElementById("newBranchName");
  const name = el.value.trim();
  if (!name) return;
  el.value = "";
  checkout(name, true);
}

let toastTimer;
function toast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(function () { el.classList.remove("show"); }, 2400);
}

function connectStream() {
  const es = new EventSource("/stream?token=" + encodeURIComponent(token));
  const conn = document.getElementById("connState");
  es.onopen = function () { conn.style.color = "var(--green)"; conn.textContent = "live"; };
  es.onerror = function () { conn.style.color = "var(--red)"; conn.textContent = "offline"; };
  es.addEventListener("state_update", function (e) {
    state = JSON.parse(e.data);
    render();
  });
}

apiGet("/api/state")
  .then(function (s) {
    state = s;
    render();
    connectStream();
  })
  .catch(function (err) { toast(err.message); });
</script>
</body>
</html>`;

// --- HTTP Server & Router ---
const server = http.createServer(async (req, res) => {
  const urlObj = new URL(req.url, `http://${req.headers.host || "localhost"}`);
  const pathname = urlObj.pathname;

  if (req.method === "GET" && pathname === "/") {
    res.writeHead(200, {
      "Content-Type": "text/html; charset=utf-8",
      "Cache-Control": "no-store",
    });
    return res.end(HTML_UI);
  }

  if (!verifyToken(req, urlObj)) {
    return sendJson(res, 401, { ok: false, error: "Unauthorized" });
  }

  if (req.method === "GET" && pathname === "/stream") {
    res.writeHead(200, {
      "Content-Type": "text/event-stream; charset=utf-8",
      "Cache-Control": "no-cache",
      Connection: "keep-alive",
    });
    sseClients.add(res);
    if (!cachedState) cachedState = collectGitState();
    res.write(`event: state_update\ndata: ${JSON.stringify(cachedState)}\n\n`);
    req.on("close", () => sseClients.delete(res));
    return;
  }

  try {
    if (req.method === "GET" && pathname === "/api/state") {
      syncAndBroadcast(false);
      return sendJson(res, 200, { ok: true, data: cachedState });
    }

    if (req.method === "GET" && pathname === "/api/diff") {
      const rel = resolveSafeRepoPath(urlObj.searchParams.get("file") || "");
      const type = urlObj.searchParams.get("type") || "unstaged";

      if (type === "untracked") {
        const fullPath = path.join(REPO_ROOT, rel);
        let fileStat = null;
        try { fileStat = fs.statSync(fullPath); } catch { fileStat = null; }
        if (!fileStat) {
          return sendJson(res, 404, { ok: false, error: "File not found" });
        }
        if (fileStat.isDirectory()) {
          return sendJson(res, 200, { ok: true, data: { diff: "[directory]" } });
        }
        const buf = fs.readFileSync(fullPath);
        if (buf.includes(0)) {
          return sendJson(res, 200, { ok: true, data: { diff: "[Binary file]" } });
        }
        const text = buf.subarray(0, 262144).toString("utf8");
        const formatted = text.split(/\r?\n/).map((l) => "+" + l).join("\n");
        return sendJson(res, 200, {
          ok: true,
          data: {
            diff: `@@ -0,0 +1,${text.split(/\r?\n/).length} @@ (untracked)\n${formatted}`,
          },
        });
      }

      const args = type === "staged" ? ["diff", "--cached", "--", rel] : ["diff", "--", rel];
      const diff = runGit(args);
      return sendJson(res, 200, { ok: true, data: { diff } });
    }

    if (req.method === "GET" && pathname === "/api/commit-detail") {
      const hash = urlObj.searchParams.get("hash") || "";
      if (!/^[0-9a-f]{7,40}$/i.test(hash)) {
        return sendJson(res, 400, { ok: false, error: "Invalid commit hash" });
      }
      const detail = runGit(["show", "--stat", "--format=fuller", hash]);
      return sendJson(res, 200, { ok: true, data: { detail } });
    }

    if (req.method === "GET" && pathname === "/api/branches") {
      const raw = runGit(["branch", "--format=%(refname:short)|%(HEAD)"]);
      const branches = raw
        .split(/\r?\n/)
        .filter(Boolean)
        .map((line) => {
          const [name, head] = line.split("|");
          return { name, current: head === "*" };
        });
      return sendJson(res, 200, { ok: true, data: branches });
    }

    if (req.method === "POST") {
      const body = await readJsonBody(req);

      if (pathname === "/api/stage") {
        await mutationQueue.enqueue(() => {
          if (body.all) return runGit(["add", "-A"]);
          const files = (body.files || []).map(resolveSafeRepoPath);
          if (!files.length) {
            throw Object.assign(new Error("No files specified"), { status: 400 });
          }
          return runGit(["add", "--", ...files]);
        });
        syncAndBroadcast(true);
        return sendJson(res, 200, {
          ok: true,
          data: { message: body.all ? "staged all" : "staged" },
        });
      }

      if (pathname === "/api/unstage") {
        await mutationQueue.enqueue(() => {
          if (body.all) return runGit(["reset", "HEAD"]);
          const files = (body.files || []).map(resolveSafeRepoPath);
          if (!files.length) {
            throw Object.assign(new Error("No files specified"), { status: 400 });
          }
          return runGit(["reset", "HEAD", "--", ...files]);
        });
        syncAndBroadcast(true);
        return sendJson(res, 200, {
          ok: true,
          data: { message: body.all ? "unstaged all" : "unstaged" },
        });
      }

      if (pathname === "/api/discard") {
        const rel = resolveSafeRepoPath(body.file);
        if (body.untracked) {
          const target = path.join(REPO_ROOT, rel);
          let targetStat = null;
          try { targetStat = fs.statSync(target); } catch { targetStat = null; }
          if (!targetStat) {
            return sendJson(res, 404, { ok: false, error: "File not found" });
          }
          if (targetStat.isDirectory()) {
            return sendJson(res, 400, { ok: false, error: "Refusing to delete a directory" });
          }
        }
        await mutationQueue.enqueue(() => {
          if (body.untracked) {
            fs.unlinkSync(path.join(REPO_ROOT, rel));
          } else {
            runGit(["checkout", "--", rel]);
          }
        });
        syncAndBroadcast(true);
        return sendJson(res, 200, { ok: true, data: { message: `discarded ${rel}` } });
      }

      if (pathname === "/api/commit") {
        const message = typeof body.message === "string" ? body.message.trim() : "";
        if (!message) {
          return sendJson(res, 400, { ok: false, error: "Commit message required" });
        }
        const resultMsg = await mutationQueue.enqueue(() => {
          runGit(["commit", "-m", message]);
          if (body.push) {
            runGit(["push"], { timeout: 30000 });
            return "committed & pushed";
          }
          return "committed";
        });
        syncAndBroadcast(true);
        return sendJson(res, 200, { ok: true, data: { message: resultMsg } });
      }

      if (pathname === "/api/checkout") {
        const branch = typeof body.branch === "string" ? body.branch.trim() : "";
        if (!branch) {
          return sendJson(res, 400, { ok: false, error: "Branch name required" });
        }
        try {
          runGit(["check-ref-format", "--branch", branch]);
        } catch {
          return sendJson(res, 400, { ok: false, error: "Invalid branch name" });
        }
        await mutationQueue.enqueue(() => {
          runGit(body.create ? ["checkout", "-b", branch] : ["checkout", branch]);
        });
        syncAndBroadcast(true);
        return sendJson(res, 200, { ok: true, data: { message: `switched to ${branch}` } });
      }

      if (
        pathname === "/api/push" ||
        pathname === "/api/pull" ||
        pathname === "/api/fetch"
      ) {
        const cmd = pathname.split("/").pop();
        await mutationQueue.enqueue(() => runGit([cmd], { timeout: 30000 }));
        syncAndBroadcast(true);
        return sendJson(res, 200, { ok: true, data: { message: `${cmd} complete` } });
      }
    }

    return sendJson(res, 404, { ok: false, error: "Not found" });
  } catch (err) {
    return sendJson(res, err.status || 500, { ok: false, error: err.message });
  }
});

const pollInterval = setInterval(() => syncAndBroadcast(false), 3000);
const heartbeatInterval = setInterval(() => {
  for (const res of sseClients) {
    try {
      res.write(": keepalive\n\n");
    } catch {
      sseClients.delete(res);
    }
  }
}, 15000);

function getNetworkUrls(port) {
  const urls = [`http://127.0.0.1:${port}/?token=${AUTH_TOKEN}`];
  const nets = os.networkInterfaces();
  for (const list of Object.values(nets)) {
    for (const net of list || []) {
      if (net.family === "IPv4" && !net.internal) {
        urls.push(`http://${net.address}:${port}/?token=${AUTH_TOKEN}`);
      }
    }
  }
  return urls;
}

server.listen(PORT, HOST, () => {
  const actualPort = server.address().port;
  console.log(`\n[git-monitor] Serving ${REPO_ROOT}`);
  console.log(`[git-monitor] Upstream OpenCode: ${OPENCODE_URL}/event`);
  for (const u of getNetworkUrls(actualPort)) {
    console.log(`  → ${u}`);
  }
  console.log("");
  syncAndBroadcast(true);
  connectOpenCodeEvents();
});

function shutdown() {
  clearInterval(pollInterval);
  clearInterval(heartbeatInterval);
  clearTimeout(agentIdleTimer);
  clearTimeout(refreshTimer);
  if (upstreamReq) upstreamReq.destroy();
  for (const res of sseClients) {
    try {
      res.end();
    } catch {}
  }
  server.close(() => process.exit(0));
}

process.on("SIGINT", shutdown);
process.on("SIGTERM", shutdown);
