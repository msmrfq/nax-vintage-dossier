# git-monitor

Local-only tooling for the git dashboard; this whole folder is untracked by git.

## Start
Double-click `git-monitor\start-git-monitor.bat`, or run `.\git-monitor\start-git-monitor.ps1`.
It loads `git-monitor.env`, optionally launches OpenCode, starts the daemon detached
from the repo root (it survives the launcher window closing) and prints loopback + LAN URLs.

## Stop
`.\git-monitor\stop-git-monitor.ps1` (prompts `Y/n`; add `-Yes` for scripted use; safe when idle).

## First run
Edit `git-monitor\git-monitor.env`: set `OPENCODE_EXE` to your OpenCode Desktop
executable to auto-launch it (blank = off). Keep `GIT_MONITOR_TOKEN` at 32+ chars.

## Connect from Android
- LAN: `http://<host-lan-ip>:4097/?token=<token>` (printed at start, same Wi-Fi).
- Tailscale: same URL with the host's `100.x.y.z` address.
- Firewall: `New-NetFirewallRule -DisplayName git-monitor -Direction Inbound -Protocol TCP -LocalPort 4097 -Action Allow`

## Files
- `git-monitor.js` - the daemon (run with the repo root as working directory).
- `start-git-monitor.bat` - double-click entry point; pauses on error.
- `start-git-monitor.ps1` - env load, OpenCode launch, detached start, URL print.
- `stop-git-monitor.ps1` - stops the listener on the configured port; idempotent.
- `start-git-monitor.sh` - minimal Unix equivalent (nohup + background).
- `git-monitor.env` - local settings + token (private).
- `git-monitor.log` - daemon output from the last start.
