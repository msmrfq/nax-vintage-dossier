#!/usr/bin/env bash
# usage: bash bench_render.sh <CompId> [engine_dir=engine] [profile=local-standard] [concurrency] [crf] [scale] [quality]
# Benchmarks render speed at different scales using shared rendering configuration.
# Uses shared config_loader.py and get_remotion_render_args for parity with Windows bench_render.py
set -e

# Parse arguments
C="${1:-}"
ENGINE="${2:-../engine}"
PROFILE="${3:-local-standard}"
CONCURRENCY_OVERRIDE="${4:-}"
CRF_OVERRIDE="${5:-}"
SCALE_OVERRIDE="${6:-}"
QUALITY_OVERRIDE="${7:-}"
FRAMES="${8:-40}"
WARMUP_FRAMES="${9:-10}"
OUTPUT="${10:-BENCHMARK_RESULTS.json}"
TIMEOUT="${11:-600}"

if [ -z "$C" ]; then
    echo "Usage: $0 <CompId> [engine_dir] [profile] [concurrency] [crf] [scale] [quality] [frames] [warmup_frames] [output] [timeout]"
    echo ""
    echo "Examples:"
    echo "  $0 ExampleFalklands1982"
    echo "  $0 ExampleFalklands1982 ../engine local-1080p 4 22"
    echo "  $0 ExampleFalklands1982 ../engine local-standard 0.5 preview"
    exit 1
fi

# Resolve engine directory
if [[ ! "$ENGINE" = /* ]]; then
    ENGINE="$(dirname "$0")/../engine"
fi
ENGINE=$(realpath "$ENGINE" 2>/dev/null || readlink -f "$ENGINE")

if [ ! -f "$ENGINE/package.json" ]; then
    echo "ERROR: Engine directory not found: $ENGINE" >&2
    exit 1
fi

# Build CLI overrides JSON
CLI_OVERRIDES_JSON="{}"
OVERRIDES=()
[ -n "$CONCURRENCY_OVERRIDE" ] && OVERRIDES+=("\"concurrency\": $CONCURRENCY_OVERRIDE")
[ -n "$CRF_OVERRIDE" ] && OVERRIDES+=("\"crf\": $CRF_OVERRIDE")
[ -n "$SCALE_OVERRIDE" ] && OVERRIDES+=("\"scale\": $SCALE_OVERRIDE")
[ -n "$QUALITY_OVERRIDE" ] && OVERRIDES+=("\"quality_tier\": \"$QUALITY_OVERRIDE\"")
if [ ${#OVERRIDES[@]} -gt 0 ]; then
    CLI_OVERRIDES_JSON="$(IFS=,; echo "{${OVERRIDES[*]}}")"
fi
export CLI_OVERRIDES_JSON

# Load render configuration from shared config (includes CLI overrides)
RENDER_CONFIG=$(python3 -c "
import sys, json, os
sys.path.insert(0, os.path.join(os.path.dirname('$0'), '../../system/rendering'))
from config_loader import load_render_config, RenderConfigError
cli_overrides = json.loads(os.environ.get('CLI_OVERRIDES_JSON', '{}'))
try:
    cfg = load_render_config(profile='$PROFILE', cli_overrides=cli_overrides)
    print(json.dumps(cfg))
except RenderConfigError as e:
    print('CONFIG_ERROR:' + str(e), file=sys.stderr)
    sys.exit(1)
" 2>&1)

if [ $? -ne 0 ]; then
    if [[ "$RENDER_CONFIG" == CONFIG_ERROR:* ]]; then
        echo "ERROR: ${RENDER_CONFIG#CONFIG_ERROR:}" >&2
    else
        echo "ERROR: Failed to load render configuration: $RENDER_CONFIG" >&2
    fi
    exit 1
fi

export RENDER_CONFIG

# Extract base config values
CONCURRENCY=$(echo "$RENDER_CONFIG" | python3 -c "import sys, json; print(json.load(sys.stdin)['concurrency'])")
SCALE=$(echo "$RENDER_CONFIG" | python3 -c "import sys, json; print(json.load(sys.stdin)['scale'])")
CRF=$(echo "$RENDER_CONFIG" | python3 -c "import sys, json; print(json.load(sys.stdin)['quality']['crf'])")
NATIVE_SCALE=$(echo "$RENDER_CONFIG" | python3 -c "import sys, json; print(json.load(sys.stdin)['scale'])")
FPS=$(echo "$RENDER_CONFIG" | python3 -c "import sys, json; print(json.load(sys.stdin)['fps'])")
RESOLUTION_WIDTH=$(echo "$RENDER_CONFIG" | python3 -c "import sys, json; print(json.load(sys.stdin)['resolution']['width'])")
RESOLUTION_HEIGHT=$(echo "$RENDER_CONFIG" | python3 -c "import sys, json; print(json.load(sys.stdin)['resolution']['height'])")
QUALITY_TIER=$(echo "$RENDER_CONFIG" | python3 -c "import sys, json; print(json.load(sys.stdin).get('quality_tier', 'master'))")
MUTED=$(echo "$RENDER_CONFIG" | python3 -c "import sys, json; print(json.load(sys.stdin).get('muted', true))")

# Get native scale for deduplication
NATIVE_SCALE=$SCALE

# Determine scales to test: native, 0.5, 1.0 (deduplicated)
# Use Python for proper float deduplication
TEST_SCALES_JSON=$(python3 -c "
import json
scales = [$NATIVE_SCALE, 0.5, 1.0]
seen = set()
unique = []
for s in scales:
    if s not in seen:
        seen.add(s)
        unique.append(s)
print(json.dumps(unique))
")

echo "Benchmarking $C in $ENGINE"
echo "Profile: $PROFILE"
echo "Resolution: ${RESOLUTION_WIDTH}x${RESOLUTION_HEIGHT}"
echo "FPS: $FPS"
echo "Concurrency: $CONCURRENCY"
echo "Native Scale: $NATIVE_SCALE"
echo "CRF: $CRF"
echo "Quality Tier: $QUALITY_TIER"
echo "Test Scales: $TEST_SCALES_JSON"
echo ""

# Generate remotion arguments using Python (shared with Windows)
# We'll use a Python script for the actual benchmark loop for parity
python3 -c "
import sys, json, os, subprocess, time, tempfile
sys.path.insert(0, os.path.join(os.path.dirname('$0'), '../../system/rendering'))
from config_loader import get_remotion_render_args, load_render_config

render_config = json.loads(os.environ.get('RENDER_CONFIG', '{}'))
comp_id = '$C'
engine_dir = '$ENGINE'
frames = $FRAMES
warmup_frames = $WARMUP_FRAMES
timeout = $TIMEOUT
test_scales = json.loads('''$TEST_SCALES_JSON''')
native_scale = $NATIVE_SCALE

results = {}
platform = 'unix'

for scale_override in test_scales:
    # Create config with scale override
    cli_overrides = {}
    # Preserve base CLI overrides
    base_overrides = json.loads(os.environ.get('CLI_OVERRIDES_JSON', '{}'))
    cli_overrides.update(base_overrides)
    if abs(scale_override - native_scale) > 0.001:
        cli_overrides['scale'] = scale_override
    
    try:
        test_config = load_render_config(profile='$PROFILE', cli_overrides=cli_overrides)
    except Exception as e:
        print(f'ERROR: Configuration error for scale {scale_override}: {e}', file=sys.stderr)
        sys.exit(1)
    
    is_native = abs(scale_override - native_scale) < 0.001
    scale_label = f'{scale_override:.2f}' if not is_native else f'{scale_override:.2f} (native)'
    
    print(f'=== Scale {scale_label} ===')
    print(f'  Config: scale={test_config[\"scale\"]:.4f}, concurrency={test_config[\"concurrency\"]}, '
          f'CRF={test_config[\"quality\"][\"crf\"]}, quality={test_config.get(\"quality_tier\", \"master\")}')
    
    # Warm-up render
    print(f'  Warm-up ({warmup_frames} frames)...')
    with tempfile.NamedTemporaryFile(suffix='.mp4', delete=False) as tmp:
        warmup_output = tmp.name
    
    try:
        args = get_remotion_render_args(
            test_config,
            comp_id=comp_id,
            output_path=warmup_output,
            frames=f'0-{warmup_frames-1}'
        )
        start = time.time()
        result = subprocess.run(args, cwd=engine_dir, capture_output=True, text=True, timeout=timeout)
        t1 = time.time() - start
    finally:
        if os.path.exists(warmup_output):
            try:
                os.unlink(warmup_output)
            except:
                pass
    
    if result.returncode != 0:
        err_msg = f'Warm-up failed (exit {result.returncode}): {result.stderr}'
        print(f'  {err_msg}')
        results[f'scale_{scale_override:.2f}'] = {
            'scale': scale_override,
            'is_native': is_native,
            'error': err_msg,
            'warmup_time': None,
            'benchmark_time': None,
            'spf': None,
            'estimated_10min_min': None,
            'config': {
                'scale': test_config['scale'],
                'concurrency': test_config['concurrency'],
                'crf': test_config['quality']['crf'],
                'quality_tier': test_config.get('quality_tier', 'master')
            }
        }
        continue
    
    # Benchmark render
    print(f'  Benchmark ({frames} frames)...')
    with tempfile.NamedTemporaryFile(suffix='.mp4', delete=False) as tmp:
        bench_output = tmp.name
    
    try:
        args = get_remotion_render_args(
            test_config,
            comp_id=comp_id,
            output_path=bench_output,
            frames=f'0-{frames-1}'
        )
        start = time.time()
        result = subprocess.run(args, cwd=engine_dir, capture_output=True, text=True, timeout=timeout)
        t2 = time.time() - start
    finally:
        if os.path.exists(bench_output):
            try:
                os.unlink(bench_output)
            except:
                pass
    
    if result.returncode != 0:
        err_msg = f'Benchmark failed (exit {result.returncode}): {result.stderr}'
        print(f'  {err_msg}')
        results[f'scale_{scale_override:.2f}'] = {
            'scale': scale_override,
            'is_native': is_native,
            'error': err_msg,
            'warmup_time': round(t1, 3),
            'benchmark_time': None,
            'spf': None,
            'estimated_10min_min': None,
            'config': {
                'scale': test_config['scale'],
                'concurrency': test_config['concurrency'],
                'crf': test_config['quality']['crf'],
                'quality_tier': test_config.get('quality_tier', 'master')
            }
        }
        continue
    
    # Calculate per-frame time (excluding warm-up overhead)
    frame_diff = frames - warmup_frames
    spf = (t2 - t1) / frame_diff if frame_diff > 0 else 0
    
    # Estimated time for 10-minute video at 30fps = 18000 frames
    # Scale by 2.0 for PRO scenes (estimated multiplier, clearly labeled)
    pro_multiplier = 2.0
    estimated_seconds = spf * 18000 * pro_multiplier
    estimated_minutes = round(estimated_seconds / 60, 1)
    
    result = {
        'scale': scale_override,
        'is_native': is_native,
        'warmup_frames': warmup_frames,
        'benchmark_frames': frames,
        'warmup_time': round(t1, 3),
        'benchmark_time': round(t2, 3),
        'spf': round(spf, 3),
        'estimated_10min_min': estimated_minutes,
        'estimated_10min_min_pro_multiplier': pro_multiplier,
        'config': {
            'scale': test_config['scale'],
            'concurrency': test_config['concurrency'],
            'crf': test_config['quality']['crf'],
            'quality_tier': test_config.get('quality_tier', 'master')
        }
    }
    results[f'scale_{scale_override:.2f}'] = result
    
    print(f'  Scale {scale_label}: {spf:.3f}s/frame -> 10-min video ~ {estimated_minutes} min '
          f'(PRO scenes ~{pro_multiplier}x ESTIMATED)')

# Build output
output = {
    'comp_id': comp_id,
    'timestamp': time.strftime('%Y-%m-%dT%H:%M:%S'),
    'platform': platform,
    'cpu_cores': os.cpu_count() if hasattr(os, 'cpu_count') else None,
    'profile': '$PROFILE',
    'engine_dir': engine_dir,
    'base_config': {
        'resolution': render_config['resolution'],
        'fps': render_config['fps'],
        'concurrency': render_config['concurrency'],
        'native_scale': native_scale,
        'crf': render_config['quality']['crf'],
        'quality_tier': render_config.get('quality_tier', 'master'),
        'muted': render_config.get('muted', True)
    },
    'cli_overrides': json.loads(os.environ.get('CLI_OVERRIDES_JSON', '{}')),
    'benchmark_params': {
        'warmup_frames': warmup_frames,
        'benchmark_frames': frames,
        'timeout_seconds': timeout
    },
    'results': results
}

# Save results
output_file = '$OUTPUT'
with open(output_file, 'w') as f:
    json.dump(output, f, indent=2)

print(f'\nResults saved to {output_file}')
print('\n=== SUMMARY ===')
any_failed = False
for scale_key, data in results.items():
    if data.get('spf') is not None:
        label = 'native' if data['is_native'] else 'override'
        print(f\"Scale {data['scale']:.2f} ({label}): {data['spf']:.3f}s/frame (10-min ~ {data['estimated_10min_min']} min ESTIMATED)\")
    else:
        print(f\"Scale {data['scale']:.2f}: FAILED - {data.get('error', 'unknown')}\")
        any_failed = True

sys.exit(1 if any_failed else 0)
" 2>&1

exit $?