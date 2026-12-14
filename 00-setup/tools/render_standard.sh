#!/usr/bin/env bash
# Vintage Dossier PRO - Standard Render Wrapper (Unix)
#
# Production entrypoint for short renders (< 2 minutes).
# Uses shared rendering configuration from system/rendering/config_loader.py
# Validates against render_job.schema.json contract.
#
# Usage: render_standard.sh <CompId> <out.mp4> [profile=local-standard] [frames=0-59] [concurrency] [crf] [scale] [quality] [muted=true] [log_level=error] [--preflight] [--skip-validation]
#
# Exit codes:
#   0 - Success
#   1 - General error
#   2 - Configuration error
#   3 - Composition not found
#   4 - Render failed
#   5 - Output validation failed
#   6 - Job contract validation failed
#   7 - Invalid arguments

set -e

# Parse arguments
C="${1:-}"
OUT="${2:-}"
PROFILE="${3:-local-standard}"
FRAMES="${4:-}"
CONCURRENCY_OVERRIDE="${5:-}"
CRF_OVERRIDE="${6:-}"
SCALE_OVERRIDE="${7:-}"
QUALITY_OVERRIDE="${8:-}"
MUTED="${9:-true}"
LOG_LEVEL="${10:-error}"
PREFLIGHT="${11:-false}"
SKIP_VALIDATION="${12:-false}"

# Validate required arguments
if [ -z "$C" ] || [ -z "$OUT" ]; then
    echo "Usage: $0 <CompId> <out.mp4> [profile] [frames] [concurrency] [crf] [scale] [quality] [muted] [log_level] [--preflight] [--skip-validation]"
    echo ""
    echo "Examples:"
    echo "  $0 ExampleFalklands1982 ../../99-exports/falklands_muted.mp4"
    echo "  $0 ExampleFalklands1982 ../../99-exports/falklands_muted.mp4 local-1080p"
    echo "  $0 ExampleFalklands1982 ../../99-exports/falklands_muted.mp4 local-standard 0-59"
    exit 7
fi

# Validate output path
if [[ ! "$OUT" == *.mp4 ]]; then
    echo "ERROR: Output path must end with .mp4: $OUT" >&2
    exit 7
fi

# Build CLI overrides JSON for Python config_loader
CLI_OVERRIDES_JSON="{}"
OVERRIDES=()

[ -n "$CONCURRENCY_OVERRIDE" ] && OVERRIDES+=("\"concurrency\": $CONCURRENCY_OVERRIDE")
[ -n "$CRF_OVERRIDE" ] && OVERRIDES+=("\"crf\": $CRF_OVERRIDE")
[ -n "$SCALE_OVERRIDE" ] && OVERRIDES+=("\"scale\": $SCALE_OVERRIDE")
[ -n "$QUALITY_OVERRIDE" ] && OVERRIDES+=("\"quality_tier\": \"$QUALITY_OVERRIDE\"")
[ "$MUTED" = "false" ] && OVERRIDES+=("\"muted\": false")
[ -n "$LOG_LEVEL" ] && [ "$LOG_LEVEL" != "error" ] && OVERRIDES+=("\"log_level\": \"$LOG_LEVEL\"")

if [ ${#OVERRIDES[@]} -gt 0 ]; then
    CLI_OVERRIDES_JSON="$(IFS=,; echo "{${OVERRIDES[*]}}")"
fi
export CLI_OVERRIDES_JSON

# Get render configuration from shared config (includes CLI overrides)
RENDER_CONFIG=$(python3 -c "
import sys, json, os
sys.path.insert(0, '$(dirname \"$0\")/../../system/rendering')
from config_loader import load_render_config, RenderConfigError
cli_overrides = json.loads(os.environ.get('CLI_OVERRIDES_JSON', '{}'))
try:
    cfg = load_render_config(profile='$PROFILE', cli_overrides=cli_overrides)
    print(json.dumps(cfg))
except RenderConfigError as e:
    print('CONFIG_ERROR:' + str(e), file=sys.stderr)
    sys.exit(2)
" 2>&1)

if [ $? -ne 0 ]; then
    if [[ "$RENDER_CONFIG" == CONFIG_ERROR:* ]]; then
        echo "ERROR: ${RENDER_CONFIG#CONFIG_ERROR:}" >&2
    else
        echo "ERROR: Failed to load render configuration: $RENDER_CONFIG" >&2
    fi
    exit 2
fi

export RENDER_CONFIG

# Extract key config values
CONCURRENCY=$(echo "$RENDER_CONFIG" | python3 -c "import sys, json; print(json.load(sys.stdin)['concurrency'])")
SCALE=$(echo "$RENDER_CONFIG" | python3 -c "import sys, json; print(json.load(sys.stdin)['scale'])")
CRF=$(echo "$RENDER_CONFIG" | python3 -c "import sys, json; print(json.load(sys.stdin)['quality']['crf'])")
FPS=$(echo "$RENDER_CONFIG" | python3 -c "import sys, json; print(json.load(sys.stdin)['fps'])")
RESOLUTION_WIDTH=$(echo "$RENDER_CONFIG" | python3 -c "import sys, json; print(json.load(sys.stdin)['resolution']['width'])")
RESOLUTION_HEIGHT=$(echo "$RENDER_CONFIG" | python3 -c "import sys, json; print(json.load(sys.stdin)['resolution']['height'])")
MUTED_CFG=$(echo "$RENDER_CONFIG" | python3 -c "import sys, json; print(json.load(sys.stdin).get('muted', true))")
CHUNK_SECONDS=$(echo "$RENDER_CONFIG" | python3 -c "import sys, json; print(json.load(sys.stdin).get('chunk_seconds', 60))")

# Preflight check
if [ "$PREFLIGHT" = "true" ]; then
    echo "$RENDER_CONFIG" | python3 -c "
import sys, json
cfg = json.load(sys.stdin)
quality = cfg.get('quality', {})
resolution = cfg.get('resolution', {})
print('VINTAGEDOSSIER RENDER PREFLIGHT')
print(f\"Profile:          {cfg.get('profile', 'unknown')}\")
print(f\"Output:           {resolution.get('width', '?')} x {resolution.get('height', '?')}\")
print(f\"FPS:              {cfg.get('fps', '?')}\")
print(f\"Concurrency:      {cfg.get('concurrency', '?')}\")
print(f\"Quality tier:     {cfg.get('quality_tier', 'master')}\")
print(f\"CRF:              {quality.get('crf', '?')}\")
print(f\"Scale factor:     {cfg.get('scale', '?')}\")
print(f\"Chunk duration:   {cfg.get('chunk_seconds', '?')} seconds\")
print(f\"Audio sample rate:{cfg.get('audio_sample_rate', '?')} Hz\")
print(f\"Muted render:     {'enabled' if cfg.get('muted') else 'disabled'}\")
print()
print(\"Configuration:   VALID\")
print(\"Render status:   READY\")
"
    exit 0
fi

# Find engine directory
ENGINE_DIR="$(dirname "$0")/../engine"
if [ ! -f "$ENGINE_DIR/package.json" ]; then
    echo "ERROR: Engine directory not found: $ENGINE_DIR" >&2
    exit 1
fi

# Get total frames for composition
TOTAL=$(npx remotion compositions 2>/dev/null | awk -v c="$C" '$1==c{print $4}')
[ -z "$TOTAL" ] && { echo "ERROR: Composition '$C' not found" >&2; exit 3; }

# Parse frame range
START_FRAME=0
END_FRAME=$((TOTAL - 1))
if [ -n "$FRAMES" ]; then
    START_FRAME=$(echo "$FRAMES" | cut -d'-' -f1)
    END_FRAME=$(echo "$FRAMES" | cut -d'-' -f2)
    
    # Validate frame range
    if ! [[ "$START_FRAME" =~ ^[0-9]+$ ]] || ! [[ "$END_FRAME" =~ ^[0-9]+$ ]]; then
        echo "ERROR: Invalid frame range format: $FRAMES. Use 'start-end' (e.g., '0-59')" >&2
        exit 7
    fi
    
    if [ "$START_FRAME" -lt 0 ] || [ "$END_FRAME" -ge "$TOTAL" ] || [ "$START_FRAME" -gt "$END_FRAME" ]; then
        echo "ERROR: Frame range $START_FRAME-$END_FRAME out of bounds (0-$((TOTAL-1)))" >&2
        exit 7
    fi
fi

FRAMES_TO_RENDER=$((END_FRAME - START_FRAME + 1))
EXPECTED_DURATION=$(echo "scale=3; $FRAMES_TO_RENDER / $FPS" | bc)

# Build the canonical v2 RenderJob via the SHARED builder (F-01 fix).
# Both Windows and Unix entrypoints emit identical contract-conformant jobs.
# Half-open contract: end_frame_exclusive = inclusive END_FRAME + 1.
JOB_CONFIG=$(RENDER_CONFIG="$RENDER_CONFIG" python3 -c "
import json, os, sys
sys.path.insert(0, '$(dirname \"$0\")/../../system/rendering')
from render_job import build_job_for_execution
render_config = json.loads(os.environ.get('RENDER_CONFIG', '{}'))
job = build_job_for_execution(
    composition_id='$C',
    output_path='$OUT',
    effective_render_config=render_config,
    total_frames=$TOTAL,
    start_frame=$START_FRAME,
    end_frame_exclusive=$END_FRAME + 1,
)
print(json.dumps(job))
")

# Validate job contract
if [ "$SKIP_VALIDATION" != "true" ]; then
    VALIDATION_RESULT=$(python3 -c "
import json, sys, os
try:
    import jsonschema
except ImportError:
    print('ERROR: jsonschema package not installed - job validation is mandatory', file=sys.stderr)
    sys.exit(6)

job = json.loads('''$JOB_CONFIG''')
schema_path = '$(dirname \"$0\")/../../system/contracts/render_job.schema.json'
with open(schema_path, 'r') as f:
    schema = json.load(f)

try:
    jsonschema.validate(instance=job, schema=schema)
    print('OK')
except jsonschema.ValidationError as e:
    print('VALIDATION_ERROR:' + e.message, file=sys.stderr)
    sys.exit(6)
" 2>&1)
    
    if [ $? -ne 0 ]; then
        if [[ "$VALIDATION_RESULT" == VALIDATION_ERROR:* ]]; then
            echo "ERROR: Job validation failed: ${VALIDATION_RESULT#VALIDATION_ERROR:}" >&2
        else:
            echo "ERROR: $VALIDATION_RESULT" >&2
        exit 6
    fi
fi
fi

# Generate remotion CLI arguments using Python
REMOTION_ARGS=$(python3 -c "
import sys, json, os
sys.path.insert(0, '$(dirname \"$0\")/../../system/rendering')
from config_loader import get_remotion_render_args

render_config = json.loads(os.environ.get('RENDER_CONFIG', '{}'))
comp_id = '$C'
output_path = '$OUT'
frames_str = '$START_FRAME-$END_FRAME' if $START_FRAME > 0 or $END_FRAME < $TOTAL - 1 else None
args = get_remotion_render_args(render_config, comp_id, output_path, frames_str)
print(json.dumps(args))
" 2>&1)

if [ $? -ne 0 ]; then
    echo "ERROR: Failed to generate remotion arguments: $REMOTION_ARGS" >&2
    exit 1
fi

# Execute remotion render
echo "Rendering $C frames $START_FRAME-$END_FRAME ($FRAMES_TO_RENDER frames) -> $OUT"
echo "Expected duration: ${EXPECTED_DURATION}s at ${FPS}fps"

# Use Python to run the command with proper argument handling
python3 -c "
import subprocess, json, sys, os
args = json.loads('''$REMOTION_ARGS''')
# Ensure we're in the engine directory
engine_dir = os.path.join(os.path.dirname('$(dirname \"$0\")'), 'engine')
result = subprocess.run(args, cwd=engine_dir, capture_output=True, text=True, timeout=3600)
if result.returncode != 0:
    print(f'RENDER FAILED (exit code {result.returncode}): {result.stderr}', file=sys.stderr)
    # Clean up partial output
    if os.path.exists('$OUT'):
        try:
            os.unlink('$OUT')
        except:
            pass
    sys.exit(result.returncode)
print('Render completed successfully')
" 2>&1

RENDER_EXIT=$?
if [ $RENDER_EXIT -ne 0 ]; then
    exit $RENDER_EXIT
fi

# Validate output with ffprobe
VALIDATION_OUTPUT=$(python3 -c "
import subprocess, json, sys, os

output_path = '$OUT'
expected_duration = $EXPECTED_DURATION
expected_fps = $FPS
expected_width = $RESOLUTION_WIDTH
expected_height = $RESOLUTION_HEIGHT

if not os.path.exists(output_path):
    print('VALIDATION_FAILED: Output file does not exist')
    sys.exit(1)

if os.path.getsize(output_path) == 0:
    print('VALIDATION_FAILED: Output file is empty')
    sys.exit(1)

cmd = [
    'ffprobe', '-v', 'error',
    '-show_entries', 'stream=codec_type,width,height,r_frame_rate,duration',
    '-show_entries', 'format=duration,size',
    '-of', 'json',
    output_path
]
result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
if result.returncode != 0:
    print(f'VALIDATION_FAILED: FFprobe failed: {result.stderr}')
    sys.exit(1)

try:
    probe_data = json.loads(result.stdout)
except json.JSONDecodeError:
    print('VALIDATION_FAILED: FFprobe output not valid JSON')
    sys.exit(1)

video_streams = [s for s in probe_data.get('streams', []) if s.get('codec_type') == 'video']
if not video_streams:
    print('VALIDATION_FAILED: No video stream found in output')
    sys.exit(1)

stream = video_streams[0]
width = stream.get('width')
height = stream.get('height')
if width != expected_width or height != expected_height:
    print(f'VALIDATION_FAILED: Resolution mismatch: expected {expected_width}x{expected_height}, got {width}x{height}')
    sys.exit(1)

fps_str = stream.get('r_frame_rate', '0/1')
try:
    num, denom = map(int, fps_str.split('/'))
    actual_fps = num / denom if denom != 0 else 0
except:
    actual_fps = 0

if abs(actual_fps - expected_fps) > 0.1:
    print(f'VALIDATION_FAILED: FPS mismatch: expected {expected_fps}, got {actual_fps}')
    sys.exit(1)

duration = float(stream.get('duration', 0))
tolerance = 1.0 / expected_fps + 0.01
if abs(duration - expected_duration) > tolerance:
    print(f'VALIDATION_FAILED: Duration mismatch: expected {expected_duration:.3f}s, got {duration:.3f}s')
    sys.exit(1)

final_size = os.path.getsize(output_path)
print(f'VALIDATION_OK: {output_path} ({final_size:,} bytes, {duration:.3f}s)')
" 2>&1)

if [ $? -ne 0 ]; then
    echo "$VALIDATION_OUTPUT" >&2
    # Clean up invalid output
    if [ -f "$OUT" ]; then
        rm -f "$OUT"
    fi
    exit 5
fi

# Success
echo "$VALIDATION_OUTPUT"
exit 0