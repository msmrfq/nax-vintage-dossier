#!/usr/bin/env bash
# Vintage Dossier PRO - Chunked Long Render (Unix)
#
# THIN PLATFORM ADAPTER for the canonical P3 chunk lifecycle.
#
# Bash is limited to:
# - CLI argument parsing and environment setup
# - Calling the SHARED Python lifecycle (system/rendering/chunk_execution.py)
#   and the shared manifest/fingerprint/config Python modules
# - Invoking Remotion when the lifecycle decides a render is required
# - Exit-code propagation
#
# ALL lifecycle DECISIONS (reuse predicate, failure classification, recovery
# transitions, media validation, valid-state promotion) live in
# chunk_execution.py — invoked here via the `evaluate` and `post-render` CLI
# subcommands. The only manifest operations performed directly in this script
# are thin canonical-primitive calls (create/load/save/transition) for
# bootstrap steps (manifest creation, force-rerender, pre-render 'rendering'
# persist); no decision logic is duplicated here.

set -euo pipefail

C="${1:-}"; OUT="${2:-}"; MIX="${3:-}"
shift 3 || true

PROFILE="local-standard"
CHUNK_SECONDS=""
CONCURRENCY_OVERRIDE=""
CRF_OVERRIDE=""
SCALE_OVERRIDE=""
QUALITY_OVERRIDE=""
RESUME=false
FORCE_RERENDER=()

while [[ $# -gt 0 ]]; do
    case "$1" in
        --profile) PROFILE="${2:-}"; shift 2 ;;
        --chunk-seconds) CHUNK_SECONDS="${2:-}"; shift 2 ;;
        --concurrency) CONCURRENCY_OVERRIDE="${2:-}"; shift 2 ;;
        --crf) CRF_OVERRIDE="${2:-}"; shift 2 ;;
        --scale) SCALE_OVERRIDE="${2:-}"; shift 2 ;;
        --quality) QUALITY_OVERRIDE="${2:-}"; shift 2 ;;
        --resume) RESUME=true; shift ;;
        --force-rerender) FORCE_RERENDER+=("${2:-}"); shift 2 ;;
        *) echo "Unknown option: $1" >&2; exit 1 ;;
    esac
done

if [[ -z "$C" || -z "$OUT" || -z "$MIX" ]]; then
    echo "Usage: $0 <CompId> <out.mp4> <mix.wav> [options...]" >&2
    exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
ENGINE_DIR="$REPO_ROOT/00-setup/engine"
RENDERING_DIR="$REPO_ROOT/system/rendering"
CONTRACTS_DIR="$REPO_ROOT/system/contracts"
export SCRIPT_DIR REPO_ROOT ENGINE_DIR

if [[ ! -f "$ENGINE_DIR/package.json" ]]; then
    echo "ERROR: Engine directory not found: $ENGINE_DIR" >&2
    exit 1
fi

OUT="$(realpath "$OUT")"
MIX="$(realpath "$MIX")"
export C OUT MIX PROFILE RESUME

# ---------------------------------------------------------------------------
# Build CLI overrides JSON via Python (single quoting authority)
# ---------------------------------------------------------------------------
OVERRIDES_ARGS=()
[[ -n "$CONCURRENCY_OVERRIDE" ]] && OVERRIDES_ARGS+=(concurrency "$CONCURRENCY_OVERRIDE")
[[ -n "$CRF_OVERRIDE" ]] && OVERRIDES_ARGS+=(crf "$CRF_OVERRIDE")
[[ -n "$SCALE_OVERRIDE" ]] && OVERRIDES_ARGS+=(scale "$SCALE_OVERRIDE")
[[ -n "$QUALITY_OVERRIDE" ]] && OVERRIDES_ARGS+=(quality_tier "$QUALITY_OVERRIDE")
[[ -n "$CHUNK_SECONDS" ]] && OVERRIDES_ARGS+=(chunk_seconds "$CHUNK_SECONDS")

export RENDER_CONFIG
RENDER_CONFIG=$(python3 - "$PROFILE" "${OVERRIDES_ARGS[@]:-}" << 'PYEOF'
import sys, json
sys.path.insert(0, __import__('os').environ['RENDERING_DIR'])
sys.path.insert(0, __import__('os').environ['CONTRACTS_DIR'])
from config_loader import load_render_config, RenderConfigError

profile = sys.argv[1]
pairs = sys.argv[2:]
overrides = {}
for i in range(0, len(pairs) - 1, 2):
    k, v = pairs[i], pairs[i + 1]
    try:
        overrides[k] = json.loads(v)
    except (ValueError, TypeError):
        overrides[k] = v

try:
    cfg = load_render_config(profile=profile, cli_overrides=overrides)
    print(json.dumps(cfg))
except RenderConfigError as e:
    print(json.dumps({"CONFIG_ERROR": str(e)}))
    sys.exit(2)
PYEOF
) || { echo "ERROR: Failed to load render configuration: $RENDER_CONFIG" >&2; exit 1; }

if echo "$RENDER_CONFIG" | grep -q 'CONFIG_ERROR'; then
    echo "ERROR: $RENDER_CONFIG" >&2
    exit 1
fi
export RENDER_CONFIG

FPS=$(echo "$RENDER_CONFIG" | python3 -c "import sys, json; print(json.load(sys.stdin)['fps'])")
CHUNK_SECONDS_CFG=$(echo "$RENDER_CONFIG" | python3 -c "import sys, json; print(json.load(sys.stdin).get('chunk_seconds', 60))")

# ---------------------------------------------------------------------------
# Total frames for composition
# ---------------------------------------------------------------------------
TOTAL=$( (cd "$ENGINE_DIR" && npx remotion compositions 2>/dev/null) | awk -v c="$C" '$1==c{print $4}')
if [[ -z "$TOTAL" ]]; then
    echo "ERROR: Composition '$C' not found" >&2
    exit 1
fi
export TOTAL

D="$(dirname "$OUT")/.chunks_$C"
mkdir -p "$D"
MANIFEST_PATH="$D/manifest.json"
export MANIFEST_PATH D

# ---------------------------------------------------------------------------
# Dependency hashes (canonical collector)
# ---------------------------------------------------------------------------
DEPS_FILE="$D/deps.json"
python3 - << 'PYEOF' > "$DEPS_FILE"
import sys, json, os
sys.path.insert(0, os.environ['RENDERING_DIR'])
sys.path.insert(0, os.environ['CONTRACTS_DIR'])
from chunk_fingerprint import collect_renderer_dependency_hashes
print(json.dumps(collect_renderer_dependency_hashes()))
PYEOF
export DEPS_FILE

# ---------------------------------------------------------------------------
# Create manifest when absent (shared Python implementation)
# ---------------------------------------------------------------------------
if [[ ! -f "$MANIFEST_PATH" ]]; then
    echo "Creating new manifest..."
    python3 - "$C" "$TOTAL" "$OUT" << 'PYEOF'
import sys, json, os
sys.path.insert(0, os.environ['RENDERING_DIR'])
sys.path.insert(0, os.environ['CONTRACTS_DIR'])
from chunk_fingerprint import compute_chunk_fingerprint
from chunk_planner import plan_chunks
from chunk_manifest import create_chunk_manifest, save_manifest_atomic
from render_job import build_job_for_execution

render_config = json.loads(os.environ['RENDER_CONFIG'])
comp_id = sys.argv[1]
total = int(sys.argv[2])
out = sys.argv[3]
deps = json.load(open(os.environ['DEPS_FILE']))

plans = plan_chunks(total, render_config.get('chunk_seconds', 60), render_config.get('fps', 30))
for plan in plans:
    plan['fingerprint'] = compute_chunk_fingerprint(
        render_config, comp_id, plan['start_frame'], plan['end_frame_exclusive'] - 1,
        dependency_hashes=deps,
    )

job = build_job_for_execution(
    comp_id=comp_id,
    output_path=out,
    effective_render_config=render_config,
    total_frames=total,
    start_frame=0,
    end_frame_exclusive=total,
)
manifest = create_chunk_manifest(job, render_config, deps, plans)
save_manifest_atomic(__import__('pathlib').Path(os.environ['MANIFEST_PATH']), manifest)
print(f"Manifest created with {len(manifest['chunks'])} chunks")
PYEOF
else
    echo "Using existing manifest: $MANIFEST_PATH"
fi

# Force re-render through canonical transitions
if [[ ${#FORCE_RERENDER[@]} -gt 0 ]]; then
    for CID in "${FORCE_RERENDER[@]}"; do
        [[ -z "$CID" ]] && continue
        export CID
        python3 - << 'PYEOF'
import sys, os, json
sys.path.insert(0, os.environ['RENDERING_DIR'])
sys.path.insert(0, os.environ['CONTRACTS_DIR'])
from chunk_manifest import load_manifest, save_manifest_atomic, transition_chunk
from chunk_validator import mark_chunk_for_rerender
from pathlib import Path

cid = os.environ['CID']
path = Path(os.environ['MANIFEST_PATH'])
manifest = load_manifest(path)
if manifest and cid in manifest.get('chunks', {}):
    if manifest['chunks'][cid].get('state') == 'valid':
        transition_chunk(manifest, cid, 'stale')
    mark_chunk_for_rerender(manifest, cid)
    save_manifest_atomic(path, manifest)
PYEOF
    done
fi

# ---------------------------------------------------------------------------
# Chunk iteration: ALL lifecycle decisions via chunk_execution.py (P3)
# ---------------------------------------------------------------------------
CHUNK_IDS_JSON=$(python3 - << 'PYEOF'
import sys, json, os
sys.path.insert(0, os.environ['RENDERING_DIR'])
sys.path.insert(0, os.environ['CONTRACTS_DIR'])
from chunk_manifest import load_manifest
from pathlib import Path

manifest = load_manifest(Path(os.environ['MANIFEST_PATH']))
ids = sorted(manifest.get('chunks', {}).keys(), key=lambda x: manifest['chunks'][x]['chunk_index'])
print(json.dumps(ids))
PYEOF
)

CHUNK_IDS=$(echo "$CHUNK_IDS_JSON" | python3 -c "import sys, json; [print(x) for x in json.load(sys.stdin)]")

for CHUNK_ID in $CHUNK_IDS; do
    echo "=== Processing chunk: $CHUNK_ID ==="
    export CHUNK_ID

    # --- Lifecycle decision via the SHARED module (evaluate only) -----------
    DECISION=$(python3 "$RENDERING_DIR/chunk_execution.py" evaluate \
        "$MANIFEST_PATH" "$D" "$CHUNK_ID" \
        <(echo "$RENDER_CONFIG") "$DEPS_FILE" "$C") || {
        echo "ERROR: lifecycle evaluation failed for $CHUNK_ID: $DECISION" >&2
        exit 1
    }

    ACTION=$(echo "$DECISION" | python3 -c "import sys, json; print(json.load(sys.stdin).get('action', 'fail'))")

    if [[ "$ACTION" == "reuse" ]]; then
        echo "  Chunk $CHUNK_ID reused (validated OK)"
        continue
    fi
    if [[ "$ACTION" != "render" ]]; then
        echo "ERROR: unexpected lifecycle action for $CHUNK_ID: $DECISION" >&2
        exit 1
    fi

    # --- Render required: chunk record + frames ------------------------------
    CHUNK_REC_JSON=$(python3 - << 'PYEOF'
import sys, json, os
sys.path.insert(0, os.environ['RENDERING_DIR'])
sys.path.insert(0, os.environ['CONTRACTS_DIR'])
from chunk_manifest import load_manifest
from pathlib import Path

manifest = load_manifest(Path(os.environ['MANIFEST_PATH']))
rec = manifest['chunks'][os.environ['CHUNK_ID']]
print(json.dumps(rec))
PYEOF
)
    START_FRAME=$(echo "$CHUNK_REC_JSON" | python3 -c "import sys, json; print(json.load(sys.stdin)['start_frame'])")
    END_EXCLUSIVE=$(echo "$CHUNK_REC_JSON" | python3 -c "import sys, json; print(json.load(sys.stdin)['end_frame_exclusive'])")
    CHUNK_FILE="$D/$(echo "$CHUNK_REC_JSON" | python3 -c "import sys, json; print(json.load(sys.stdin)['output_filename'])")"
    FRAMES_STR="${START_FRAME}-$((END_EXCLUSIVE - 1))"

    # Persist 'rendering' state BEFORE invoking Remotion (crash safety)
    python3 - << 'PYEOF'
import sys, os
sys.path.insert(0, os.environ['RENDERING_DIR'])
sys.path.insert(0, os.environ['CONTRACTS_DIR'])
from chunk_manifest import load_manifest, save_manifest_atomic, transition_chunk
from pathlib import Path

path = Path(os.environ['MANIFEST_PATH'])
manifest = load_manifest(path)
transition_chunk(manifest, os.environ['CHUNK_ID'], 'rendering')
save_manifest_atomic(path, manifest)
PYEOF

    # --- Platform execution: invoke Remotion (explicit arg array) -----------
    echo "  Rendering frames $FRAMES_STR -> $CHUNK_FILE"
    RENDER_OK="true"
    RENDER_ERR=""
    (cd "$ENGINE_DIR" && python3 - << 'PYEOF'
import sys, json, os, subprocess
sys.path.insert(0, os.environ['RENDERING_DIR'])
sys.path.insert(0, os.environ['CONTRACTS_DIR'])
from config_loader import get_remotion_render_args

render_config = json.loads(os.environ['RENDER_CONFIG'])
comp_id = os.environ['C']
output_path = os.environ['CHUNK_FILE']
frames = os.environ['FRAMES_STR']
args = get_remotion_render_args(render_config, comp_id=comp_id, output_path=output_path, frames=frames)
result = subprocess.run(args, capture_output=True, text=True, timeout=3600)
if result.returncode != 0:
    sys.stderr.write(result.stderr[-4000:])
sys.exit(result.returncode)
PYEOF
    ) || { RENDER_OK="false"; RENDER_ERR="remotion renderer exited non-zero"; }

    # --- Post-render finalize via the SHARED lifecycle -----------------------
    # Single sequence authority: fingerprint refresh -> media validation ->
    # legal-state failure handling OR evidence-bearing valid promotion, with
    # atomic persistence. Identical to the Windows in-process path.
    # NOTE: the || guard is REQUIRED under `set -e` — without it a non-zero
    # finalize exit (renderer/validation failure) aborts the script before the
    # diagnostic lines below can run (reviewer N-2).
    export RENDER_OK RENDER_ERR
    FINALIZE=""
    FINALIZE=$(python3 "$RENDERING_DIR/chunk_execution.py" post-render \
        "$MANIFEST_PATH" "$D" "$CHUNK_ID" \
        <(echo "$RENDER_CONFIG") "$DEPS_FILE" "$C" "$RENDER_OK" "$RENDER_ERR") || {
        echo "ERROR: post-render finalize FAILED for $CHUNK_ID: ${FINALIZE:-<no output>}" >&2
        exit 1
    }

    PROMOTED=$(echo "$FINALIZE" | python3 -c "import sys, json; print(json.load(sys.stdin).get('promoted_valid', False))")
    if [[ "$PROMOTED" != "True" ]]; then
        echo "  Post-render finalize did not promote: $FINALIZE" >&2
        exit 1
    fi
    echo "  Chunk $CHUNK_ID rendered + validated + promoted to valid"
done

# ---------------------------------------------------------------------------
# Concatenate + mux
# ---------------------------------------------------------------------------
echo "Concatenating chunks and muxing audio..."
python3 - << 'PYEOF'
import sys, os, subprocess
from pathlib import Path

D = Path(os.environ['D'])
OUT = Path(os.environ['OUT'])
MIX = Path(os.environ['MIX'])

list_path = D / 'list.txt'
chunks = sorted([f for f in D.iterdir() if f.name.startswith('part_') and f.suffix == '.mp4'])
if not chunks:
    print('No chunks found', file=sys.stderr)
    sys.exit(1)
with open(list_path, 'w') as f:
    for chunk in chunks:
        f.write(f"file '{chunk}'\n")

concat_video = D / 'concatenated.mp4'
cmd = ['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(list_path), '-c:v', 'copy', str(concat_video)]
result = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
if result.returncode != 0:
    print(f'Concat failed: {result.stderr}', file=sys.stderr)
    sys.exit(1)

cmd = [
    'ffmpeg', '-y', '-v', 'error',
    '-i', str(concat_video),
    '-i', str(MIX),
    '-map', '0:v', '-map', '1:a',
    '-c:v', 'copy',
    '-c:a', 'aac', '-b:a', '320k', '-ar', '48000',
    '-movflags', '+faststart',
    str(OUT)
]
result = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
if result.returncode != 0:
    print(f'Mux failed: {result.stderr}', file=sys.stderr)
    sys.exit(1)

cmd = ['ffprobe', '-v', 'error', '-show_entries', 'format=duration,size', '-of', 'csv=p=0', str(OUT)]
result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
if result.returncode != 0:
    print(f'Output verification failed: {result.stderr}', file=sys.stderr)
    sys.exit(1)
print(f'DONE -> {result.stdout.strip()}')
PYEOF

echo "DONE -> $OUT"
exit 0