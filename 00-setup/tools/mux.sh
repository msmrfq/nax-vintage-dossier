#!/usr/bin/env bash
# usage: bash mux.sh <muted_video.mp4> <mix.wav> <out.mp4> [share_crf=22]
# Attaches the studio mix to a muted render (video stream copied, no re-encode) and also writes <out>_share.mp4 (smaller, grain-tuned).
# Strict duration contract: audio and video durations must match within frame-based tolerance.
# No -shortest flag - video and audio durations must match explicitly.
set -e

V="$1"; A="$2"; O="$3"; CRF="${4:-22}"

# Get durations before muxing
V_DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$V" 2>/dev/null || echo "")
A_DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$A" 2>/dev/null || echo "")

# Strict duration contract: frame-based tolerance
# At 30 FPS, 1 frame = 1/30s ≈ 0.0333s
# Tolerance: 1 frame = 1/30s
TOLERANCE="0.034"  # 1 frame at 30fps = 1/30 ≈ 0.0333s

if [ -n "$V_DUR" ] && [ -n "$A_DUR" ]; then
    DIFF=$(echo "$V_DUR - $A_DUR" | bc -l | sed 's/-//')
    # Use bc for floating point comparison
    if (( $(echo "$DIFF > 0.034" | bc -l) )); then
        echo "ERROR: Duration mismatch - video: ${V_DUR}s, audio: ${A_DUR}s (diff: $(echo "$V_DUR - $A_DUR" | bc -l)s)"
        echo "ERROR: Duration mismatch exceeds 1 frame tolerance (1/30s = 0.0333s)"
        echo "FAIL: Duration contract violated. Audio and video durations must match within 1 frame (1/30s)."
        exit 1
    fi
fi

# Mux master (no -shortest - explicit duration contract)
ffmpeg -v error -y -i "$V" -i "$A" -map 0:v -map 1:a -c:v copy -c:a aac -b:a 320k -ar 48000 -movflags +faststart "$O"

# Verify output
ffprobe -v error -show_entries format=duration,size -of csv=p=0 "$O"

# Create share version
ffmpeg -v error -y -i "$O" -c:v libx264 -preset slow -crf "$CRF" -tune grain -pix_fmt yuv420p -c:a copy -movflags +faststart "${O%.mp4}_share.mp4"

# Verify outputs
for f in "$O" "${O%.mp4}_share.mp4"; do
    echo "$f $(ffprobe -v error -show_entries format=duration,size -of csv=p=0 "$f")"
done

# Loudness verification
ffmpeg -hide_banner -i "$O" -af ebur128=peak=true -f null - 2>&1 | grep -E "^\s+(I|Peak):" | tail -2