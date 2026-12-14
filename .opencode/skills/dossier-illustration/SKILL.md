---
name: dossier-illustration
description: LIVING ILLUSTRATIONS - the viewer's favourite signature (the animated 2D harbour scene at 0:11 of the Falklands example). Side-view engraved scenes where everything moves with parallax. Use when planning (Stage 5) and building (Stage 8) every Vintage Dossier video; they are mandatory.
user-invocable: true
---
# Vintage Dossier PRO Living Illustrations

**The viewer called the 0:11 shot of the reference ("HMS Hermes leaves Portsmouth": paper plate, engraved sky, lighthouse coast sliding away, escorts, carrier pitching with bow spray + wake + funnel smoke, helicopter, gulls, convoy rising over the horizon, ship counter) "absolutely amazing". Future videos must use MORE of this.**

Reference: `00-setup/engine/src/videos/_example-falklands-1982/Diorama.tsx`
View: `02-videos/_example-falklands-1982/reference/clip_1080p_LIVING-ILLUSTRATION_10.6-13.5s.mp4`, `screens/05-06`, `study/illustration_8fps_00.jpg` (frame by frame - count moving layers)

## Quotas (MANDATORY)
- **At least ONE living illustration per chapter**
- **~20-25% of runtime overall** (30s video: 1 scene of 2-3s; 10min: 8-12 scenes)
- Each scene: 2-6s on screen
- Enter with whip-pan / crane / zoom-through from desk; leave same way
- **Camera is SILENT** during entry/exit (no whoosh)
- Never two illustrations back-to-back; alternate with globe/chart/document/data sections

## Anatomy (ALL Required Every Time)
1. **Plate**: `PaperCard` (fibre paper, tape) holding one `<svg>`; double ink frame; paper multiply overlay on top of scene
2. **Sky**: `SkyEngraved` (day/night hatch) + sun/`Moon` + `CloudPuff`s drifting
3. **4+ Parallax Layers** moving at different speeds:
   - Far: skyline/coast/`Hills` (slow)
   - Mid: objects
   - Hero: main moving object
   - Near: waves/ground/rain (fast)
   - Parallax direction sells travel (background moves opposite to hero's travel)
4. **Hero Moves for Real**:
   - Bob/pitch
   - Wheels turn (`SteamTrain`, `VintageCar`)
   - Rotors spin (`Helo`)
   - Bow spray (`BowWave`)
   - Wake
   - Smoke (`Smokestack`)
   - Headlight beams
   - Window flicker (`Skyline`)
5. **Life Details**: gulls, rain, searchlights, lamp flicker, flags waving (`Flag`), horizon objects rising one by one
6. **One Typed Tape** (date + place) and at most one leader label / one counter (`SvgTape`, `Leader`, rolling number)
7. **Freeze Scene Time** when camera is elsewhere (`const ss = live ? s : frozen`) so pull-backs show a still plate

## Scene Recipes by Niche (Combine Components; Invent New Silhouettes Freely - Ink + Paper Palette)
- **War at Sea**: harbour/sea: `WaveRow` ×10 (3 speeds), `ShipPro` escorts, carrier/battleship hero, `Helo`, `Gull`, convoy on horizon
- **Air War**: aircraft formation over `CloudPuff` layers, flak bursts (`Explosion` small), searchlights from ground, contrails
- **Land War**: `Hills` + column of trucks/tanks (`TankIcon` side, or draw), dust trails, artillery flashes on horizon
- **Crime / Noir**: night `SkyEngraved` + `Moon` + two `Skyline`s + `Rain` + `StreetLamp` + `VintageCar` with headlights, silhouette doorway light; police searchlights for chase
- **British Raj / Colonial**: `Hills`, palms/temple domes silhouettes, `SteamTrain` crossing a bridge (draw arches), telegraph poles passing fast in foreground, dust; monsoon `Rain`
- **Spies / Cold War**: border checkpoint at night, searchlights, barbed-wire line passing in foreground, a car waiting
- **Heists**: bank facade at night, guard lamp swinging, getaway `VintageCar`, clock tower hands moving
- **Assassinations**: motorcade (cars in row, flags on fenders) passing buildings; crowd shown only as silhouettes of hats/umbrellas (NO cartoon people faces)
- **Disasters**: plant/ship/building silhouette with growing smoke plume (`Smokestack` large), alarm light pulsing
- **70s-90s**: skyline with lit billboards (plain shapes), TV antennas, jet airliner, helicopter news chopper

**Rules**: No cartoon PEOPLE (silhouettes of objects/vehicles/buildings; tiny crowd silhouettes allowed), no gore, no modern UI.

## Build Checklist
- Start from `Diorama.tsx` structure (constants W/H/HZ, layers in order, `ss` frozen time), **not its content**
- Stills at 3 moments of the scene; hero must read in 1s; labels must not cover hero
- Sound: only for things that visibly move in the scene (horn, rotor, gulls, passing car/train) - **no background beds**; see `dossier-sound`. No whoosh for camera entering.

## Component Reference (from `dossier-creative-toolkit`)
- `env.tsx`: `SkyEngraved`, `Moon`, `Skyline`, `Rain`, `Searchlights`, `StreetLamp`, `VintageCar`, `SteamTrain`, `Hills`
- `anim.tsx`: `WaveRow`, `CloudPuff`, `Gull`, `Helo`, `DeckJet`, `Smokestack`, `BowWave`, `Flag`, `ShipPro`, `WakeTrail`
- `pro.tsx`: `PaperCard`, `SvgTape`, `Leader`, `Roll`, `InkHighlight`
- `kit.tsx`: `Print`, `TypeLabel`, `Stamp`

## Key Files
- Reference implementation: `00-setup/engine/src/videos/_example-falklands-1982/Diorama.tsx`
- Environment components: `00-setup/engine/src/styles/dossier/env.tsx`
- Animation components: `00-setup/engine/src/styles/dossier/anim.tsx`
- Reference media: `02-videos/_example-falklands-1982/reference/`