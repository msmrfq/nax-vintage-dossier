# Vintage Dossier PRO - Engine Guide

Technical reference for the Remotion/React/TypeScript rendering engine.

---

## Engine Architecture

```
00-setup/engine/
├── package.json              # Remotion 4.0.250 + React 18 + d3-geo
├── tsconfig.json             # ES2022, strict, bundler module resolution
├── remotion.config.ts        # Entry point + cross-platform Chromium detection
├── public/                   # Static assets (textures, SFX, geo)
│   ├── desk.jpg
│   ├── desk_big.jpg
│   ├── paper.jpg
│   ├── paper_fiber.jpg
│   ├── mapplate.jpg
│   ├── grain0-3.png
│   ├── sfx/                  # 33 studio SFX
│   └── _example-falklands-1982/mix.mp3
└── src/
    ├── index.ts              # registerRoot(Root)
    ├── Root.tsx              # Composition registry
    ├── styles/dossier/       # Design system (6 files)
    │   ├── tokens.ts         # Colors, fonts, motion
    │   ├── kit.tsx           # Base components
    │   ├── pro.tsx           # PRO layer (camera, globe, icons)
    │   ├── anim.tsx          # Animation components
    │   ├── env.tsx           # Living illustration environments
    │   └── variety.tsx       # Themes + map styles
    ├── selftest/             # Self-test compositions
    │   ├── SelfTest.tsx      # 4s test
    │   └── MapStyles.tsx     # 6s map showcase
    └── videos/               # Video projects
        └── _example-falklands-1982/
            ├── World.tsx     # Main composition (30s)
            ├── Diorama.tsx   # Living illustration
            ├── timeline.json # Events, flips, SFX
            └── geo.json      # Geographic data
```

---

## Core Design System

### tokens.ts
```typescript
export const T = {
  color: {
    desk: "#15120f",
    paper: "#e6dcc6",
    paperEdge: "#f1e9d6",
    ink: "#1d1914",
    inkSoft: "rgba(40,31,22,0.78)",
    tape: "#0e0c0a",
    tapeText: "#efe6d2",
    red: "#b8262b",        // ONLY accent
    title: "#efe6d2",
  },
  font: {
    mono: "'Courier Prime', 'Courier New', monospace",
    serif: "'Libre Baskerville', Georgia, serif",
  },
  shape: { printBorder: 0.045, shadow: "...", pin: 9 },
  motion: {
    printIn: { damping: 15, stiffness: 140, mass: 0.9 },
    snappy: { damping: 20, stiffness: 260, mass: 0.6 },
    push: 0.045,
  },
};
```

### kit.tsx - Base Components
| Component | Purpose |
|-----------|---------|
| `useSec()` | `{f, s, fps, fr}` - frame/time helpers |
| `clamp` | Interpolation clamp config |
| `Print` | Archival photo/print with drop animation |
| `Pin` | Red push-pin for prints |
| `TypeLabel` | Typewriter tape label (types out) |
| `Roll` | Rolling number counter |
| `PenPath` | SVG path drawing animation |
| `Arrow` | Curved arrow with head |
| `StringLine` | Sagging red string between pins |
| `Stamp` | Rubber stamp with spring |
| `BurnFlash` | Light-burn flash at cuts |
| `FilmLayer` | Grain, vignette, flicker, dust |
| `Desk` | Desk surface with subtle drift |
| `Cam` | Simple 2D camera (deprecated, use Cam3D) |
| `WorldCam` | 3D world camera with motion blur |
| `WorldDesk` | Infinite desk surface |
| `WPrint` | World-space print (3D) |
| `CountryFocus` | Globe country highlight |
| `CartoonUnit/Ship` | War-room icons |

### pro.tsx - PRO Layer
| Component | Purpose |
|-----------|---------|
| `Cam3D` | Perspective camera (tilt, handheld, motion blur, shakes) |
| `ProDesk` | Large desk with texture |
| `LampPools` | Warm light pools on active objects |
| `Blinds` | Venetian blind shadows + time-lapse sweep |
| `DustBeam` | Dust motes in lamp beam |
| `DepthOfField` | Tilt-shift DoF (screen-space) |
| `LightGrade` | Warm vignette + lamp key |
| `Fade` | Fade to/from black |
| `PaperCard` | Premium document (fibre, curl, tape, lift shadow) |
| `FlapCell` | Split-flap calendar cell |
| `flipSeq` | Generate flip sequences |
| `Globe` | Engraved orthographic globe (multi-scale) |
| `InkHighlight` | Pen trace → glow → bleed → hatch |
| `SvgTape` | Typewriter tape in world space |
| `Leader` | Leader line + label |
| `Engrave` | Engraved text |
| `ShipPro/JetPro/MissilePro` | Premium animated icons |
| `Explosion/FirePro` | Cinematic explosions |
| `RoutePro/PulsePro/PenArrow` | Routes, pulses, arrows |

### anim.tsx - Animation Components
| Component | Purpose |
|-----------|---------|
| `Flag` | Waving flag (AR/UK) with raise/lower |
| `WakeTrail` | Wake behind moving ship |
| `Wisps` | Steam/smoke rising |
| `CloudShadows` | Moving cloud shadows on map |
| `SeaShimmer` | Specular highlights on water |
| `ForeLayer` | Out-of-focus foreground parallax |
| `Letterbox` | Cinematic letterbox |
| `DayNight` | Time-lapse light cycles |
| `SectionGrade` | Desaturate/dim for quiet sections |
| `rackFocus` | Focus pull blur amount |
| `WaveRow` | Engraved wave row (parallax) |
| `CloudPuff` | Procedural cloud |
| `Gull` | Seagull (wing flap) |
| `Helo` | Helicopter (rotor spin, bob) |
| `DeckJet` | Jet on carrier deck |
| `Smokestack` | Funnel smoke puffs |
| `BowWave` | Bow spray + foam |
| `MonoText` | Monospace text in SVG |

### env.tsx - Living Illustration Environments
| Component | Purpose |
|-----------|---------|
| `SkyEngraved` | Paper sky with horizontal hatch |
| `Moon` | Moon with craters + glow |
| `Skyline` | City silhouette with window flicker |
| `Rain` | Two-depth angled rain streaks |
| `Searchlights` | Sweeping searchlight beams |
| `StreetLamp` | Gas lamp with flickering glow |
| `VintageCar` | 1930s-50s saloon (wheels turn, lights) |
| `SteamTrain` | Locomotive (drivers, rods, smoke, steam) |
| `Hills` | Rolling engraved ground strip |

### variety.tsx - Themes + Map Styles
| Component | Purpose |
|-----------|---------|
| `THEMES` | 8 presets (deskDark, deskLight, grade, accent, mood) |
| `ThemeGrade` | Screen-space color grade |
| `fitProj` | Mercator projection fitted to box |
| `SketchChart` | Hand-drawn map (draws itself) |
| `ReliefChart` | 2.5D raised relief (tilt 20-35°) |
| `WarTable` | Dark war-room + WoodBlock units |
| `WoodBlock` | Wooden unit block pushed along path |

---

## Composition Structure

### Root.tsx Registration
```tsx
export const Root: React.FC = () => <>
  <Composition id="SelfTest" component={SelfTest} width={1920} height={1080} fps={30} durationInFrames={120} />
  <Composition id="MapStyles" component={MapStyles} width={1920} height={1080} fps={30} durationInFrames={180} />
  <Composition id="ExampleFalklands1982" component={Falklands1982} width={1920} height={1080} fps={30} durationInFrames={FALK_DUR} />
  {/* NEW VIDEOS: Add one <Composition> per video */}
  <Composition id="MyVideoSlug" component={MyVideo} width={1920} height={1080} fps={30} durationInFrames={MY_DUR} />
</>;
```

### World.tsx Pattern (Per Video)
```typescript
// 1. Imports
import { useSec, clamp } from "../styles/dossier/kit";
import { Cam3D, PaperCard, Globe, ... } from "../styles/dossier/pro";
import { Flag, WaveRow, ... } from "../styles/dossier/anim";
import { SkyEngraved, ... } from "../styles/dossier/env";
import { THEMES, ThemeGrade } from "../styles/dossier/variety";
import TL from "./timeline.json";
import GEO from "./geo.json";

// 2. Geo Data (fixWinding ALWAYS)
const LAND = { features: GEO.land.features.map(f => ({...f, geometry: fixWinding(f.geometry)})) };
const C = (n) => ({ ...GEO.countries[n], geometry: fixWinding(GEO.countries[n].geometry) });

// 3. World Layout (fixed positions ≥600px apart)
const CAL = { x: 0, y: 0 };
const GLB = { x: 1750, y: -60, R: 440 };
// ... MAPC, BP, CAS, TAG positions

// 4. Camera Keys (CK[])
const CAM: CK[] = [
  { t: 0, x: CAL.x, y: CAL.y + 40, z: 1.02, tilt: 28, roll: -2.5 },
  // ... keyframes keyed to word times
];
const SHAKES = [{ t: 2.0, amp: 8, dur: 0.35 }, ...];

// 5. Globe State (lon, lat, k)
const GK: CK[] = [{ t: 0, x: 8, y: 20, z: 1 }, ...];
function globeState(s) { ... }

// 6. Components (Calendar, Globe, Chart, Blueprint, etc.)
const Calendar = () => { ... };
const GlobeObj = () => { ... };
const Chart = () => { ... };
const Diorama = () => { ... };

// 7. Composition
export const MyVideo: React.FC = () => {
  const { s } = useSec(); const c = camAt(CAM, s);
  return <AbsoluteFill style={{ background: "#0c0a08" }}>
    <Cam3D keys={CAM} shakes={SHAKES} hand={1} focus={rackFocus(s, 0.05, 1.0, 9)}>
      <ProDesk ... /> <LampPools ... /> <Props /> <Chart /> ...
      <Calendar /> <Diorama /> <GlobeObj /> <Blinds ... />
    </Cam3D>
    <ForeLayer cam={CAM} items={FORE} />
    <DepthOfField amt={Math.max(0, c.tilt - 4) / 4.5} />
    <DayNight ... /> <SectionGrade ... /> <Letterbox ... />
    <Fade ... /> <DustBeam /> <LightGrade /> <BurnFlash ... />
    <FilmLayer vignette={0.35} />
    <Fade a={0} b={0.35} from={1} to={0} />
    <Fade a={duration-0.65} b={duration} from={0} to={1} />
  </AbsoluteFill>;
};
export const DURATION = Math.round(TL.duration * 30);
```

---

## Timeline.json Structure

```json
{
  "duration": 30.0,
  "ev": {
    "L_file": { "kind": "type", "t": 0.25, "cps": 34, "text": "FILE 1982/04 · SOUTH ATLANTIC" },
    "L_arg": { "kind": "type", "t": 3.2, "cps": 26, "text": "ARGENTINA" },
    "R_miles": { "kind": "roll", "t": 8.15, "t2": 9.05, "from": 0, "to": 8000 }
  },
  "flips": {
    "month": { "init": "MAR", "land": "APR", "t": 0.38, "spins": 5, "step": 0.06 },
    "ff": { "t0": 20.62, "t1": 21.25 }
  },
  "sfx": [
    { "name": "flap0", "t": 0.38, "gain": -20 },
    { "name": "jet", "t": 15.55, "gain": -13 }
  ]
}
```

### Event Types
| Kind | Fields | Purpose |
|------|--------|---------|
| `type` | `t`, `cps`, `text` | Typewriter labels (drives `TypeLabel`/`SvgTape`) |
| `roll` | `t`, `t2`, `from`, `to` | Rolling numbers (drives `Roll`) |

### Flips
| Flip | Fields | Purpose |
|------|--------|---------|
| `month/day/y1-y4` | `init`, `land`, `t`, `spins`, `step` | Split-flap calendar |
| `ff` | `t0`, `t1` | Time-lapse fast-forward |

### SFX
| Field | Purpose |
|-------|---------|
| `name` | SFX name (matches `public/sfx/<name>.wav`) |
| `t` | Time in seconds |
| `gain` | Relative dB offset from `TARGET` median |
| `loop` | Loop until end (for beds) |
| `diegetic` | Override camera mute (for visible animations) |

---

## Rendering Pipeline

Uses shared rendering configuration from `system/rendering/` (defaults: 720p, concurrency=1, CRF 20 master).

### Short Video (< 2 min)
```bash
cd 00-setup/engine
npx remotion render <CompId> ../../99-exports/<slug>_muted.mp4 --muted --log=error
```

### Long Video (Chunked, Resumable)
Uses shared config automatically (720p, concurrency=1, CRF 20).
```bash
python 00-setup/windows/render_long.py <CompId> ../../99-exports/<slug>_muted.mp4 <mix.wav> [chunk_sec=60]
```

### Override Examples
```bash
# 1080p output
python 00-setup/windows/render_long.py <CompId> out.mp4 mix.wav --profile local-1080p

# Higher concurrency for faster render (if VRAM allows)
python 00-setup/windows/render_long.py <CompId> out.mp4 mix.wav --concurrency 2

# Preview quality (faster)
python 00-setup/windows/render_long.py <CompId> out.mp4 mix.wav --quality preview
```

### Audio Mix
```bash
python 00-setup/tools/mix_studio.py \
  00-setup/engine/src/videos/<slug>/timeline.json \
  02-videos/<slug>/voice/voiceover-trimmed.wav \
  00-setup/engine/public/sfx \
  02-videos/<slug>/mix
```

### Mux (Master + Share)
```bash
python 00-setup/windows/mux.py \
  99-exports/<slug>_muted.mp4 \
  02-videos/<slug>/mix/mix.wav \
  99-exports/<slug>.mp4 [share_crf=22]
```

### QC
```bash
# Stills
node 00-setup/tools/stills.mjs <CompId> /tmp/qa 0.5 2.5 5.0 ...

# Contact Sheets
python 00-setup/tools/contact_sheets.py 99-exports/<slug>.mp4 /tmp/cs --fps 0.5 --cols 5 --rows 3
```

---

## Adding a New Video

1. **Create project folder**: `00-setup/engine/src/videos/<slug>/`
2. **Create `geo.json`**:
   ```bash
   python 00-setup/tools/make_geo.py \
     00-setup/engine/src/videos/<slug>/geo.json \
     --globe-borders "CountryA,CountryB" \
     --detail "CountryA" \
     --box lon0,lat0,lon1,lat1
   ```
3. **Create `timeline.json`** from storyboard (Stage 5)
4. **Create `World.tsx`** following pattern above
5. **Create `Diorama.tsx`** if living illustrations needed
6. **Register in `Root.tsx`**:
   ```tsx
   import { MyVideo, DURATION as MY_DUR } from "./videos/<slug>/World";
   <Composition id="MyVideoSlug" component={MyVideo} width={1920} height={1080} fps={30} durationInFrames={MY_DUR} />
   ```
7. **Run QA stills**, review, fix
8. **Render → Mix → Mux → QC → Deliver**

---

## TypeScript Compilation

```bash
cd 00-setup/engine
npx tsc -p .
```
- Must pass with 0 errors
- Strict mode enabled
- No emit (type-check only)

---

## Asset Generation

### Textures (Per Video - New Seed)
```bash
# Base textures
python 00-setup/tools/make_textures.py 00-setup/engine/public --seed <N>

# Pro textures (theme colors)
python 00-setup/tools/make_textures_pro.py 00-setup/engine/public --seed <N> --desk-dark "R,G,B" --desk-light "R,G,B"
```

### SFX Library
```bash
# Studio synth (always)
python 00-setup/tools/make_sfx_studio.py 00-setup/engine/public/sfx

# AI upgrade (if available)
# Generate from sfx_prompts.json → import_sfx.py
```

### Map Data
```bash
# Modern (Natural Earth)
bash 00-setup/tools/fetch_geo.sh 01-assets/maps

# Historical
bash 00-setup/tools/fetch_basemap.sh 1938 01-assets/maps
```