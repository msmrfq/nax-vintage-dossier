---
name: dossier-creative-toolkit
description: Catalogue of the Vintage Dossier PRO Remotion components (kit.tsx, pro.tsx, anim.tsx, env.tsx) with their props, plus layout recipes per story type. Use while planning the storyboard (Stage 5) and coding (Stage 8).
user-invocable: true
---
# Vintage Dossier PRO Creative Toolkit

Complete component catalogue for building Vintage Dossier videos. Import from `../../styles/dossier/<file>`.

## Components by File

### kit.tsx (Base Layer)
```typescript
// Time & easing
useSec() → {f, s, fps, fr}
clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
Easing: ease (out-expo), easeInOut

// Drawing
PenPath(d, t, dur, width, color)
wobblyEllipse(cx, cy, rx, ry, seed)
Roll(from, to, t, t2)
Stamp(text, t, x, y, rot, size)
TypeLabel(text, t, cps, size, bar, style)
BurnFlash(t, dur, color)
FilmLayer(vignette)
PulseMarker

// Scene shell
Scene(a, b, inTr?, outTr?, children)  // inTr/outTr: slideUp | whipLeft | flash | shutter | none
Print(src, x, y, w, rot, t, from?, pin?, children?, aspect)
Pin(x, y)
TypeLabel(text, t, cps, size, style?, bar?)
Roll(from, to, t, t2)
```

### pro.tsx (Camera, Light, Materials, Maps, Premium Icons)
```typescript
// Camera
Cam3D(keys: CK[], shakes?: Shake[], hand?, maxBlur?, focus?, children)
CK = {t, x, y, z, tilt?, roll?, e?}  // e: io|soft|crash|over|out|in|lin
camAt(keys, s) → {x, y, z, tilt, roll}
EZ: io, soft, crash, over, out, in, lin

// Desk & Light
ProDesk(x0, y0, w, h)
LampPools(pools: {x, y, r, a?}[])
Blinds(x0, y0, w, h, angle?, op?, sweep?: {a, b, dist, rot})
DustBeam(n?, op?)
DepthOfField(amt?)
LightGrade(v?)
Fade(a, b, from, to)

// Paper Card (Premium)
PaperCard(x, y, w, h, rot?, t0, from?, tape?, exit?, children?, bg?)
// from = [dx, dy, drot] for drop animation
// exit = {t, dx, dy, rot, s} for exit animation

// Split-flap
Flip = {t, ch}
flipSeq(init, final, tLand, spins, step, charset, key) → Flip[]
FlapCell(seq: Flip[], w, h, size, dur?, font?)
flipTimes(seqs: Flip[][]) → number[] (for SFX)

// Geometry
fixWinding(geom)  // ALWAYS for d3-geo
geoDense(lonlat[], step) → P2[]
along(pts, u) → {p, ang, i}
subPath(pts, u0, u1) → P2[]
dOf(pts) → SVG path string
qPts(a, c, b, n) → P2[] (quadratic bezier)

// Globe
Globe(cx, cy, R, lon, lat, k, land, borders?, id, dim?, children)
// children = (g: GlobeCtx) => ReactNode
// GlobeCtx: {proj, path, vis, P, k, R}

// Highlights & Labels
InkHighlight(d, t, rgb, seed, reach, id, out, hatch?, width?, fill?)
RGB.red/blue/ochre
SvgTape(x, y, text, t, cps, size, red?, anchor?, out?)
Leader(a, b, t, text, size?, red?, anchor?, out?)
Engrave(x, y, text, t, size?, italic?, op?, out?)

// Premium Icons
ShipPro(x, y, t, size, flip?, seed?, dark?, list?)
JetPro(p, ang, trail, size, alt?, op?)
MissilePro(pts, t, t2, size)
Explosion(x, y, t, size, plumeUntil?)
FirePro(x, y, t, size)
RoutePro(pts, u, color, width)
PulsePro(x, y, t, r, color?)
PenArrow(pts, t, dur, width, color)
```

### anim.tsx (Things That Move and Live)
```typescript
// Flags
Flag(x, y, kind: "ar"|"uk", size?, raise?: [t0,t1], lower?: [t0,t1], id, appear?)
// Add more FlagArt kinds as needed (draw real flags)

// Trails & Effects
WakeTrail(pts, u, len?, width?)
Wisps(x, y, n?, height?, color?, width?, drift?, seed?)  // steam/smoke
CloudShadows(w, h, n?, speed?, seed?)
SeaShimmer(pts, size?)

// Foreground Parallax
ForeLayer(cam: CK[], items: FG[])
FG = {x, y, r, f, kind: "disc"|"ring"|"bar", rot?, op?}

// Editing Devices
Letterbox(a, b, h?)
DayNight(a, b, cycles?, depth?)  // time-lapse light cycles
SectionGrade(a, b, sat?, bright?)  // desaturate+dim for quiet sections
rackFocus(s, a, b, from) → blur amount

// Side-View Sea Environment
WaveRow(y, x0, x1, amp, wl, speed, width?, op?, phase?)
CloudPuff(x, y, sc?, seed?)
Gull(x, y, s, sc?, ph?)
Helo(x, y, s, sc?)  // Sea King-style helicopter
DeckJet(x, y, sc?)  // small jet on deck
Smokestack(x, y, s, wind?, n?, sc?)  // funnel smoke
BowWave(x, y, s, sc?)  // bow spray + foam
MonoText(x, y, text, size?, color?, anchor?)
```

### env.tsx (Living Illustration Environments)
```typescript
SkyEngraved(w, hz, night?)  // paper tone + horizontal hatch
Moon(x, y, r?, s)  // with craters, glow
Skyline(w, hz, s, seed?, speed?, scale?, tone?)  // window flicker
Rain(w, h, s, n?, angle?, op?)  // two depths, angled streaks
Searchlights(xs[], y, s, len?)  // sweeping beams
StreetLamp(x, y, s, h?)  // gas lamp with flickering glow
VintageCar(x, y, s, sc?, speed?, lights?)  // 1930s-50s saloon, wheels turn
SteamTrain(x, y, s, sc?, speed?, cars?)  // rotating drivers, connecting rod, chimney smoke
Hills(w, hz, s, speed?, tone?, amp?, seed?)  // rolling engraved ground strip
```

### variety.tsx (Themes + Alternative Map Styles)
```typescript
// Themes (pick ONE per video, log in _ledger.md)
THEMES = {
  classicSepia: {deskDark: "14,11,9", deskLight: "58,45,34", grade: "#c89a5a", ...},
  noirSteel: {deskDark: "10,12,15", deskLight: "44,50,58", grade: "#5a7898", ...},
  rajTeak: {deskDark: "22,12,6", deskLight: "92,58,30", grade: "#d9a44e", ...},
  coldWarGrey: {deskDark: "16,17,16", deskLight: "60,64,58", grade: "#8a9a86", ...},
  navalNavy: {deskDark: "8,12,20", deskLight: "34,46,66", grade: "#4c6c9a", ...},
  desertKhaki: {deskDark: "26,20,12", deskLight: "104,86,58", grade: "#d6b27a", ...},
  bloodLeather: {deskDark: "20,8,8", deskLight: "70,30,26", grade: "#9a3a30", ...},
  ashDisaster: {deskDark: "14,14,14", deskLight: "52,52,50", grade: "#9a9a92", ...},
}
ThemeGrade(theme)  // screen-space colour grade

// Map Styles (pick ONE main per video)
fitProj(box, w, h) → geoMercator projection
SketchChart(w, h, box, features, t, dur?, id, ink?, wash?, children?)  // hand-drawn, draws itself
ReliefChart(w, h, box, features, t, id, height?, land?, side?, sea?, children?)  // raised 2.5D
WarTable(w, h, box, features, t, id, children?)  // dark war-room, chalk, WoodBlock units
WoodBlock(pts, t, t2, color?, label?, size?, seed?)  // pushed along path

// Helpers
pick<T>(list: T[], key: string) → T  // deterministic per-video choice
```

## Recipes (Story Types - Mix Devices from dossier-style; Living Illustration in Every Chapter)

### War Origin
Flap date → Globe zoom to region (aggressor ink-bleed, leader label) → Fleet/columns moving with wakes → Living illustration of mobilisation → Burn → Operational chart (vehicles, routes, strikes) → Document/blueprint → Time-lapse to outcome → Stamp → Casualty data card → Pull-back to globe

### Crime Case
Rack-focus on case-file card (CASE NO / DATE / CITY tapes) → Night-city living illustration (rain, lamp, car) → City chart with route + pulses → Evidence card with red-pen circles → Timeline strip of cards → Verdict stamp (GUILTY / UNSOLVED / CASE CLOSED)

### British Raj
1880-1930 basemap (fetch_basemap.sh + make_geo --hist) → Province ink-bleed → Steam-train living illustration → Telegram document line-draw → Data card → Stamp

### Heist
Blueprint floor plan drawing itself + dot moving through rooms with clock counter → Night bank living illustration (getaway car) → Route chart → Money counter race → Stamp

### Spies
Network board (cards + strings) → Checkpoint living illustration (searchlights) → Cipher text typed and decoded (letters scramble then settle) → Map dead-drop route → Stamp

### Disaster / Incident
Big number card → Chart pulse + fire → Plant/ship living illustration with growing plume → Time-lapse → Strikethrough myth reveal

### Map Framing
- Story region in middle 50% of chart plate
- Globe for distance/scale moments
- Flat chart for action

## Key Files (Source of Truth)
- `00-setup/engine/src/styles/dossier/kit.tsx`
- `00-setup/engine/src/styles/dossier/pro.tsx`
- `00-setup/engine/src/styles/dossier/anim.tsx`
- `00-setup/engine/src/styles/dossier/env.tsx`
- `00-setup/engine/src/styles/dossier/variety.tsx`
- Reference: `00-setup/engine/src/videos/_example-falklands-1982/World.tsx`, `Diorama.tsx`