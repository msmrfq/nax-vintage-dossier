#!/usr/bin/env bash
# start-git-monitor.sh - minimal Unix launcher for git-monitor.js.
#
# The daemon must run with the repository root as its working directory, so this
# script changes to the parent folder while keeping its own files in git-monitor/.
#
# Detachment is deliberately minimal: nohup + background only. There is no
# pm2/systemd/nssm integration, and no automatic restart if the daemon dies.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd)"
cd "$REPO_ROOT"

ENV_FILE="$SCRIPT_DIR/git-monitor.env"
LIMIT_KEYS=0
if [[ ! -f "$ENV_FILE" && -f "$REPO_ROOT/.env.local" ]]; then
  ENV_FILE="$REPO_ROOT/.env.local"
  LIMIT_KEYS=1
fi

if [[ ! -f "$ENV_FILE" ]]; then
  echo "git-monitor: missing git-monitor.env (or .env.local)" >&2
  exit 1
fi

while IFS= read -r raw || [[ -n "$raw" ]]; do
  line="${raw%$'\r'}"
  line="${line#"${line%%[![:space:]]*}"}"
  line="${line%"${line##*[![:space:]]}"}"
  if [[ -z "$line" || "$line" == \#* ]]; then
    continue
  fi
  if [[ "$line" != *=* ]]; then
    continue
  fi

  key="${line%%=*}"
  value="${line#*=}"
  key="${key#"${key%%[![:space:]]*}"}"
  key="${key%"${key##*[![:space:]]}"}"
  value="${value#"${value%%[![:space:]]*}"}"
  value="${value%"${value##*[![:space:]]}"}"

  if (( LIMIT_KEYS )); then
    case "$key" in
      GIT_MONITOR_TOKEN|OPENCODE_URL|PORT|HOST|OPENCODE_EXE) ;;
      *) continue ;;
    esac
  fi

  if [[ ${#value} -ge 2 ]]; then
    if [[ "${value:0:1}" == '"' && "${value: -1}" == '"' ]] || [[ "${value:0:1}" == "'" && "${value: -1}" == "'" ]]; then
      value="${value:1:${#value}-2}"
    fi
  fi

  export "$key=$value"
done < "$ENV_FILE"

TOKEN="${GIT_MONITOR_TOKEN:-}"
if [[ ${#TOKEN} -lt 32 ]]; then
  echo "git-monitor: GIT_MONITOR_TOKEN missing or shorter than 32 chars in $ENV_FILE" >&2
  exit 1
fi

if ! command -v node >/dev/null 2>&1; then
  echo "git-monitor: node not found on PATH" >&2
  exit 1
fi

PORT="${PORT:-4097}"
LOG_FILE="$SCRIPT_DIR/git-monitor.log"
PID_FILE="$SCRIPT_DIR/git-monitor.pid"

port_open() {
  (exec 3<>"/dev/tcp/127.0.0.1/$PORT") >/dev/null 2>&1
}

print_urls() {
  printf '  -> http://127.0.0.1:%s/?token=%s\n' "$PORT" "$TOKEN"
  local ips=""
  if command -v hostname >/dev/null 2>&1; then
    ips="$(hostname -I 2>/dev/null || true)"
  fi
  local ip
  for ip in $ips; do
    case "$ip" in
      127.*|169.254.*) continue ;;
    esac
    printf '  -> http://%s:%s/?token=%s\n' "$ip" "$PORT" "$TOKEN"
  done
}

if port_open; then
  echo "git-monitor: already running on port $PORT"
  print_urls
  exit 0
fi

nohup node "$SCRIPT_DIR/git-monitor.js" > "$LOG_FILE" 2>&1 &
echo "$!" > "$PID_FILE"

for ((i = 0; i < 25; i++)); do
  if port_open; then
    echo "git-monitor: running on port $PORT (pid $(cat "$PID_FILE"))"
    print_urls
    exit 0
  fi
  sleep 0.4
done

echo "git-monitor: failed to become ready within 10s; last 40 log lines:" >&2
tail -n 40 "$LOG_FILE" >&2 || true
exit 1
