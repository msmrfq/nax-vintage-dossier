# Vintage Dossier PRO - Troubleshooting Guide

Common issues and solutions.

---

## Setup Issues

### "MISSING ffmpeg" / "MISSING rubberband"
**Cause:** Tools not in PATH or not installed.
**Solution:**
```powershell
# Install via winget
winget install Gyan.FFmpeg
winget install breakfastdust.rubberband

# Or Chocolatey
choco install ffmpeg rubberband

# Verify
where ffmpeg
where rubberband
```
**Note:** Restart PowerShell after installation.

### "Node >= 18 required"
**Cause:** Node.js version too old.
**Solution:**
```powershell
node --version
# Should show v18.x.x or higher
# Reinstall from https://nodejs.org/ (LTS)
```

### "Cannot find module" / TypeScript Errors
**Cause:** Dependencies not installed or version mismatch.
**Solution:**
```powershell
cd 00-setup/engine
rm -rf node_modules package-lock.json  # Clean install
npm install --no-audit --no-fund --loglevel=error
npx tsc -p .  # Should pass with 0 errors
```

### Python Packages Fail to Install
**Cause:** Permission issues or missing build tools.
**Solution:**
```powershell
# Try with --break-system-packages
python -m pip install --break-system-packages numpy pillow scipy soundfile pyloudnorm

# Or use virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install numpy pillow scipy soundfile pyloudnorm
```

### pocketsphinx Install Fails (Windows)
**Cause:** No pre-built wheels for Python 3.11+ on Windows.
**Solution:**
```powershell
# Option 1: Conda (recommended)
conda install -c conda-forge pocketsphinx

# Option 2: Manual wheel
# Download from https://github.com/bambocher/pocketsphinx-python/releases
pip install pocketsphinx-*.whl

# Option 3: Accept fallback
# System will use silence-map estimate (documented in dossier-voice)
```

### "ENOENT: no such file or directory" for Textures
**Cause:** Textures not generated.
**Solution:**
```powershell
cd 00-setup
python tools/make_textures.py engine/public --seed 7
python tools/make_textures_pro.py engine/public --seed 7
```

### Map Data Download Fails
**Cause:** Network issues or GitHub rate limiting.
**Solution:**
```powershell
# Manual download
$mapsDir = "01-assets/maps"
New-Item -ItemType Directory -Force -Path $mapsDir

# Natural Earth
Invoke-WebRequest "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_land.geojson" -OutFile "$mapsDir\ne_50m_land.geojson"
Invoke-WebRequest "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson" -OutFile "$mapsDir\ne_50m_admin_0_countries.geojson"
Invoke-WebRequest "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_0_countries.geojson" -OutFile "$mapsDir\ne_10m_admin_0_countries.geojson"

# Historical (1938)
Invoke-WebRequest "https://raw.githubusercontent.com/aourednik/historical-basemaps/master/geojson/world_1938.geojson" -OutFile "$mapsDir\world_1938.geojson"
```

---

## Render Issues

Uses shared rendering configuration from `system/rendering/` (defaults: 720p, concurrency=1).

### Render Very Slow
**Cause:** CPU-bound, high complexity, low concurrency.
**Solutions:**
```powershell
# Increase concurrency (if VRAM allows)
npx remotion render <CompId> out.mp4 --concurrency=2 --crf=18

# Use chunked rendering for long videos
python 00-setup/windows/render_long.py <CompId> out.mp4 mix.wav 60

# Reduce quality for drafts
npx remotion render <CompId> out.mp4 --scale=0.5 --crf=23
```

### "Container is temporary" / "Download MP4 immediately"
**Cause:** Remotion runs in ephemeral environment (cloud).
**Solution:** Download output file immediately after render completes.

### Render Fails Mid-Way
**Cause:** Memory pressure, disk space, or Chromium crash.
**Solutions:**
- Check disk space: `df -h` / Windows: `Get-PSDrive C`
- Monitor RAM: Task Manager / `htop`
- Use `render_long.py` (resumable chunks)
- Reduce concurrency: `--concurrency=1` (default)

### Black Frames in Output
**Cause:** Component returns null early, missing keyframes, or camera outside world.
**Debug:**
```bash
# Generate QA stills at problem times
node 00-setup/tools/stills.mjs <CompId> /tmp/qa 10.5 10.6 10.7

# Check for early returns in components
# Ensure hooks are before any early `return null`
```

### Globe Fills Entire Sphere
**Cause:** Ring winding order wrong (d3-geo requires clockwise).
**Fix:** Always pass shapes through `fixWinding()`:
```typescript
const LAND = { features: geo.land.features.map(f => ({...f, geometry: fixWinding(f.geometry)})) };
const C = (n) => ({ ...geo.countries[n], geometry: fixWinding(geo.countries[n].geometry) });
```

### React Error #310 (Hook After Early Return)
**Cause:** Hook called after conditional `return null`.
**Fix:** Move all hooks to top of component:
```tsx
// ❌ Wrong
const Comp = () => {
  if (s < 5) return null;
  const { s } = useSec(); // Hook after return!
  return <div>...</div>;
};

// ✅ Correct
const Comp = () => {
  const { s } = useSec(); // Hook first
  if (s < 5) return null;
  return <div>...</div>;
};
```

### Motion Blur Not Working
**Cause:** `hand` prop not set or velocity too low.
**Fix:** Ensure `Cam3D` has `hand={1}` and objects move with screen-space velocity.

---

## Audio Issues

### Voiceover Alignment Fails
**Cause:** Unknown words, mismatched speech, poor audio quality.
**Solutions:**
```bash
# Check unknown words
python 00-setup/tools/voice/align.py voice/voiceover-trimmed.wav script_spoken.txt words.json
# Add unknown words to spoken.json (case-sensitive!)
# {"Exocet":"exit set", "Seventy-four":"seventy four"}

# For mismatches: edit script_spoken.txt to match actual speech, re-align
```

### Audio Too Loud / Quiet
**Cause:** `FX_UNDER_VOICE` not calibrated.
**Fix:** Edit `mix_studio.py`:
```python
FX_UNDER_VOICE = 12.0  # 11=too loud, 17=too low
# Change by ±2, re-run mix + mux
```

### True Peak Exceeds -1.5 dBTP
**Cause:** Transients too loud.
**Fix:** Increase limiter in `mix_studio.py` or reduce individual SFX `gain` in timeline.json.

### No Audio in Output
**Cause:** Mux failed or audio stream missing.
**Debug:**
```bash
ffprobe -v error -show_entries stream=codec_type -of csv=p=0 output.mp4
# Should show: video, audio
```

---

## Visual Issues

### Labels Clipped / Overlapping
**Cause:** Position not accounting for camera zoom or safe margins.
**Fix:** Use `PaperCard` with proper padding, ensure ≥36px between labels, check `clamp` in interpolations.

### Static Frame > 1s
**Cause:** Component not animating, missing `useSec()` drive.
**Fix:** Ensure every visible object has motion (position, scale, rotation, opacity). Use `interpolate(s, ...)` or `spring()`.

### Two Adjacent Sections Identical
**Cause:** Storyboard didn't enforce variety.
**Fix:** Check `_ledger.md` before Stage 5. Enforce: different environment + device per section.

### Living Illustration Not Moving
**Cause:** `ss = live ? s : frozen` not implemented, or `live` logic wrong.
**Fix:** 
```typescript
const live = s > start && s < end;
const ss = live ? s : frozen; // frozen = fixed time when off-camera
```

### Map/Globe Not Showing Correct Region
**Cause:** `geoMercator().fitExtent()` box wrong, or `geo.json` missing detail.
**Fix:** Verify `--box` in `make_geo.py` includes story region with margin. Check `geo.json` has `detail` for chart countries.

---

## Workflow Issues

### "Agent didn't wait for approval"
**Cause:** State machine not properly checked.
**Fix:** Agent must read `STATUS.md` before every action. Use `state_machine.py` transitions.

### "Stage skipped without approval"
**Cause:** Auto-mode logic error.
**Fix:** Verify `mode` in `project_spec.json`. STEP mode = one stage per interaction.

### "Previous video choices repeated"
**Cause:** `_ledger.md` not checked.
**Fix:** Agent must read ledger before Stage 1 (topics) and Stage 5 (variety choices).

### "Real people photos not validated"
**Cause:** Stage 7 checklist not enforced.
**Fix:** Agent must generate checklist with filenames, search queries, mandatory flags. Validate all mandatory before "All material ready".

---

## Performance Optimization

### Render Speed Tips
| Technique | Impact |
|-----------|--------|
| `--concurrency=N` (match CPU cores) | 2-4x faster |
| `--scale=0.5` for QA/drafts | 4x faster |
| `render_long.py` for >2min | Enables resume, prevents OOM |
| Close other apps | Frees RAM/CPU |
| SSD for temp/cache | Faster I/O |

### Memory Reduction
- Use `scale: 0.5` in `stills.mjs` for QA
- Limit `chunks` in `render_long.py` (default 60s)
- Clear `node_modules/.cache` periodically

---

## Getting Help

### Logs to Check
- `ENV-REPORT.md` - Environment capabilities
- `BENCHMARK_RESULTS.json` - Render performance
- Remotion console output (bundling, rendering progress)
- `mix_studio.py` output (placed/silent counts, loudness)

### Debug Commands
```bash
# Verify video
ffprobe -v error -show_entries format=duration,size -of csv=p=0 video.mp4
ffprobe -v error -show_entries stream=codec_type,width,height,r_frame_rate -of csv=p=0 video.mp4

# Verify audio
ffmpeg -hide_banner -i video.mp4 -af ebur128=peak=true -f null - 2>&1 | grep -E "^\s+(I|Peak):"

# Check timeline.json structure
python -c "import json; print(json.dumps(json.load(open('timeline.json')), indent=2))"

# Test geo.json
python -c "import json; g=json.load(open('geo.json')); print('countries:', list(g['countries'].keys())); print('detail:', list(g['detail'].keys()))"
```

### Reporting Issues
Include:
1. `ENV-REPORT.md` content
2. Exact command that failed
3. Full error output
4. `STATUS.md` for current project
5. Steps to reproduce