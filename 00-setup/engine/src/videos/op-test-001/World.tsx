// Plassey 1757 — The Battle That Changed India
// 5-minute documentary (300s @ 30fps = 9000 frames)
// rajTeak theme, ReliefChart main map, map-drawing opener
import React from "react";
import { AbsoluteFill, interpolate, staticFile } from "remotion";
import { geoMercator, geoPath, geoGraticule } from "d3-geo";
import { T } from "../../styles/dossier/tokens";
import { BurnFlash, clamp, FilmLayer, PenPath, Roll, Stamp, useSec, wobblyEllipse } from "../../styles/dossier/kit";
import {
  along, Blinds, camAt, Cam3D, CK, DepthOfField, dOf, DustBeam, EZ, Engrave, Explosion, Fade, FirePro, FlapCell, flipSeq, fixWinding, geoDense,
  Globe, GlobeCtx, INK, InkHighlight, JetPro, LampPools, Leader, LightGrade, MissilePro, P2, PaperCard, PAPER, PenArrow, PulsePro, ProDesk, qPts, RGB, RoutePro, ShipPro, subPath, SvgTape,
} from "../../styles/dossier/pro";
import { CloudShadows, DayNight, Flag, ForeLayer, FG, Letterbox, rackFocus, SeaShimmer, SectionGrade, WakeTrail, Wisps } from "../../styles/dossier/anim";
import { Diorama, DIO } from "./Diorama";
import TL from "./timeline.json";
import GEO from "./geo.json";

const E = TL.ev; const FL = TL.flips;
const HAS_AUDIO = false; // render muted, then mux
const G = GEO as any;

// ---------- geodata (winding fixed once) ----------
const LAND = { type: "FeatureCollection", features: G.land.features.map((f: any) => ({ ...f, geometry: fixWinding(f.geometry) })) } as any;
const C = (n: string) => ({ ...G.countries[n], geometry: fixWinding(G.countries[n].geometry) });
const IND = C("India"), BGD = C("Bangladesh"), PAK = C("Pakistan");
const BORDERS = ["India", "Bangladesh", "Pakistan", "China", "Nepal", "Bhutan", "Myanmar", "Sri Lanka", "Afghanistan"].map(C);
const D = (n: string) => ({ ...G.detail[n], geometry: fixWinding(G.detail[n].geometry) });
const IND_D = D("India"), BGD_D = D("Bangladesh"), PAK_D = D("Pakistan");

// ---------- places ----------
const LL = {
  plassey: [88.25, 23.80] as P2,
  murshidabad: [88.27, 24.18] as P2,
  calcutta: [88.36, 22.57] as P2,
  allahabad: [81.85, 25.44] as P2,
  delhi: [77.23, 28.66] as P2,
};
const PLASSEY_ROUTE = []; // no route needed
const MEASURE = geoDense([LL.calcutta, LL.plassey], 0.008);

// ---------- world layout (world px) ----------
const CAL = { x: 0, y: 0 };
const GLB = { x: 1800, y: -50, R: 400 };
const MAPW = 2400, MAPH = 1350; const MAPC = { x: 1200, y: 1600 }; const MX0 = MAPC.x - MAPW / 2, MY0 = MAPC.y - MAPH / 2;
const BP = { x: 3200, y: 2200, w: 1300, h: 600 };
const CAS = { x: -1000, y: 2000, w: 1100, h: 800 };
const TAG = { x: 640, y: 60 };

// ---------- tactical chart projection (static) ----------
const MPROJ = geoMercator().fitExtent([[70, 70], [MAPW - 70, MAPH - 70]], { type: "MultiPoint", coordinates: [[85, 22], [92, 26]] } as any);
const MPATH = geoPath(MPROJ);
const mp = (ll: P2) => MPROJ(ll) as P2;
const MW = (ll: P2): P2 => { const p = mp(ll); return [MX0 + p[0], MY0 + p[1]]; };
const M_IND = MPATH(IND_D) ?? "", M_BGD = MPATH(BGD_D) ?? "", M_PAK = MPATH({ ...PAK, geometry: fixWinding(PAK.geometry) }) ?? "";
const M_LAND = [M_IND, M_BGD, M_PAK].join(" ");
const M_GRAT = MPATH(geoGraticule().step([2, 2]).extent([[84, 20], [93, 27]])()) ?? "";

const SHIMMER: P2[] = Array.from({ length: 46 }, (_, i) => [200 + ((i * 397) % 2300), 160 + ((i * 251) % 1180)] as P2).filter((p) => { const ll = MPROJ.invert!(p)!; return ll[0] > 84 && ll[0] < 93 && ll[1] > 20 && ll[1] < 27; });

const JET_IN = [mp([88.5, 24.0]), ...qPts(mp([88.5, 24.0]), mp([88.3, 23.9]), mp(LL.plassey), 50)] as P2[];
const JET_OUT = qPts(mp(LL.plassey), mp([88.2, 23.7]), mp([88.0, 23.6]), 40);

// ---------- camera ----------
const CAM: CK[] = [
  { t: 0, x: CAL.x, y: CAL.y + 40, z: 1.02, tilt: 28, roll: -2.5 },
  { t: 2.5, x: CAL.x, y: CAL.y + 10, z: 1.2, tilt: 22, roll: -1, e: "soft" },
  { t: 4.0, x: 900, y: -40, z: 0.74, tilt: 14, roll: 1.2, e: "io" },
  { t: 6.0, x: GLB.x, y: GLB.y, z: 0.93, tilt: 9, roll: 0, e: "out" },
  { t: 12.0, x: GLB.x, y: GLB.y, z: 1.0, tilt: 7, e: "soft" },
  { t: 18.0, x: GLB.x, y: GLB.y, z: 1.12, tilt: 4, e: "io" },
  { t: 24.0, x: GLB.x, y: GLB.y, z: 1.16, tilt: 4, e: "soft" },
  { t: 30.0, x: GLB.x, y: GLB.y, z: 0.9, tilt: 11, roll: -1, e: "io" },
  { t: 36.0, x: GLB.x - 20, y: GLB.y, z: 0.95, tilt: 9, roll: 0, e: "soft" },
  { t: 42.0, x: GLB.x - 20, y: GLB.y, z: 0.9, tilt: 6, e: "soft" },
  { t: 54.0, x: GLB.x - 20, y: GLB.y, z: 1.0, tilt: 5, e: "soft" },
  { t: 66.0, x: GLB.x, y: GLB.y, z: 0.95, tilt: 6, e: "soft" },
  { t: 72.0, x: DIO.x, y: DIO.y, z: 1.17, tilt: 0, roll: 0, e: "out" },
  { t: 78.0, x: DIO.x + 30, y: DIO.y + 10, z: 1.26, tilt: 0, e: "soft" },
  { t: 78.5, x: (GLB.x + DIO.x) / 2, y: DIO.y, z: 0.82, tilt: 3, roll: 1.5, e: "in" },
  { t: 84.0, x: DIO.x, y: DIO.y, z: 1.17, tilt: 0, roll: 0, e: "out" },
  { t: 90.0, x: DIO.x, y: DIO.y, z: 1.0, tilt: 5, e: "soft" },
  { t: 96.0, x: DIO.x + 30, y: DIO.y + 10, z: 1.1, tilt: 4, e: "io" },
  { t: 102.0, x: DIO.x + 30, y: DIO.y, z: 1.2, tilt: 3, e: "soft" },
  { t: 108.0, x: MAPC.x, y: MAPC.y, z: 1.55, tilt: 33, roll: -3, e: "lin" },
  { t: 108.5, x: MAPC.x, y: MAPC.y, z: 1.1, tilt: 16, roll: -1, e: "out" },
  { t: 120.0, x: MAPC.x, y: MAPC.y + 20, z: 0.8, tilt: 16, roll: -1, e: "out" },
  { t: 132.0, x: BP.x, y: BP.y, z: 0.98, tilt: 9, roll: 1, e: "io" },
  { t: 138.0, x: BP.x + 30, y: BP.y, z: 1.1, tilt: 6, roll: 0, e: "soft" },
  { t: 144.0, x: 1300, y: 1000, z: 0.34, tilt: 0, roll: 2, e: "io" },
  { t: 150.0, x: CAL.x + 300, y: CAL.y + 20, z: 0.98, tilt: 20, roll: -1, e: "out" },
  { t: 156.0, x: CAL.x + 320, y: CAL.y + 30, z: 1.05, tilt: 18, e: "soft" },
  { t: 162.0, x: 700, y: 900, z: 0.62, tilt: 10, roll: 1, e: "io" },
  { t: 168.0, x: MW(LL.plassey)[0] - 60, y: MW(LL.plassey)[1] + 60, z: 1.0, tilt: 12, roll: 0, e: "out" },
  { t: 174.0, x: MW(LL.plassey)[0] - 40, y: MW(LL.plassey)[1] + 60, z: 1.1, tilt: 10, e: "soft" },
  { t: 180.0, x: 200, y: 1900, z: 0.6, tilt: 8, e: "io" },
  { t: 186.0, x: CAS.x, y: CAS.y, z: 1.0, tilt: 10, e: "out" },
  { t: 192.0, x: CAS.x + 20, y: CAS.y, z: 1.1, tilt: 8, e: "soft" },
  { t: 198.0, x: 500, y: 950, z: 0.4, tilt: 4, roll: 1.5, e: "io" },
  { t: 204.0, x: GLB.x, y: GLB.y, z: 0.92, tilt: 10, roll: 0, e: "out" },
  { t: 210.0, x: GLB.x, y: GLB.y, z: 1.12, tilt: 6, e: "soft" },
  { t: 216.0, x: GLB.x, y: GLB.y, z: 1.16, tilt: 6, e: "soft" },
  { t: 222.0, x: GLB.x, y: GLB.y, z: 1.2, tilt: 5, e: "soft" },
  { t: 228.0, x: GLB.x, y: GLB.y, z: 1.25, tilt: 5, e: "soft" },
  { t: 234.0, x: GLB.x, y: GLB.y, z: 1.3, tilt: 5, e: "soft" },
  { t: 240.0, x: GLB.x, y: GLB.y, z: 1.35, tilt: 5, e: "soft" },
  { t: 246.0, x: GLB.x, y: GLB.y, z: 1.4, tilt: 5, e: "soft" },
  { t: 252.0, x: GLB.x, y: GLB.y, z: 1.5, tilt: 5, e: "soft" },
  { t: 258.0, x: GLB.x, y: GLB.y, z: 1.55, tilt: 5, e: "soft" },
  { t: 264.0, x: GLB.x, y: GLB.y, z: 1.6, tilt: 5, e: "soft" },
  { t: 270.0, x: GLB.x, y: GLB.y, z: 1.65, tilt: 5, e: "soft" },
  { t: 276.0, x: GLB.x, y: GLB.y, z: 1.7, tilt: 5, e: "soft" },
  { t: 282.0, x: GLB.x, y: GLB.y, z: 1.75, tilt: 5, e: "soft" },
  { t: 288.0, x: GLB.x, y: GLB.y, z: 1.8, tilt: 5, e: "soft" },
  { t: 294.0, x: GLB.x, y: GLB.y, z: 1.9, tilt: 5, e: "soft" },
  { t: 300.0, x: GLB.x, y: GLB.y, z: 2.0, tilt: 5, e: "soft" },
];

const SHAKES = [
  { t: 1.5, amp: 8, dur: 0.35 },
  { t: 4.0, amp: 12, dur: 0.5 },
  { t: 72.0, amp: 34, dur: 0.75 },
  { t: 90.0, amp: 18, dur: 0.5 },
  { t: 120.0, amp: 16, dur: 0.45 },
];

// ---------- globe state: x=lon, y=lat, z=zoom ----------
const GK: CK[] = [
  { t: 0, x: 78, y: 22, z: 1 }, { t: 3.0, x: 76, y: 21, z: 1, e: "soft" },
  { t: 4.5, x: 88, y: 24, z: 1.35, e: "io" }, { t: 6.5, x: 88, y: 24, z: 1.5, e: "soft" },
  { t: 10.0, x: 88.25, y: 23.8, z: 11, e: "io" }, { t: 14.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 18.0, x: 40, y: 10, z: 1.05, e: "io" }, { t: 24.0, x: 40, y: 10, z: 1.1, e: "soft" },
  { t: 30.0, x: 88, y: 20, z: 1.1, e: "io" }, { t: 36.0, x: 88, y: 20, z: 1.2, e: "soft" },
  { t: 42.0, x: 88.25, y: 23.8, z: 12, e: "io" }, { t: 48.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 54.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 60.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 66.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 72.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 78.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 84.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 90.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 96.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 102.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 108.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 114.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 120.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 126.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 132.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 138.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 144.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 150.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 156.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 162.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 168.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 174.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 180.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 186.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 192.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 198.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 204.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 210.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 216.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 222.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 222.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 228.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 234.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 240.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 246.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 252.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 258.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 264.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 270.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 276.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 282.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 294.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
  { t: 300.0, x: 88.25, y: 23.8, z: 12.5, e: "soft" },
];
const GK_END: CK[] = [{ t: 0, x: 88.25, y: 23.8, z: 12.5 }, { t: 300, x: 88.25, y: 23.8, z: 12.5, e: "lin" }];

const globeState = (s: number) => {
  if (s >= 144.0) { const c = camAt(GK_END, s); return { lon: c.x, lat: c.y, k: c.z }; }
  const c = camAt(GK, s);
  return { lon: c.x, lat: c.y, k: c.z };
};

// ---------- flip calendar ----------
const MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"];
const DIG = "0123456789".split(""); const DAYS = Array.from({ length: 31 }, (_, i) => String(i + 1).padStart(2, "0"));
const fs = (k: keyof typeof TL.flips, set: string[]) => { const q = TL.flips[k] as any; return flipSeq(q.init, q.land, q.t, q.spins, q.step, set, k); };
const SEQ = { month: fs("month", MONTHS), day: fs("day", DAYS), y: [fs("year1", DIG), fs("year2", DIG), fs("year3", DIG), fs("year4", DIG)] };

const Calendar: React.FC = () => {
  const { s } = useSec(); const dot = interpolate(s, [1.5, 1.62], [0, 1], clamp);
  return <div style={{ position: "absolute", left: CAL.x - 470, top: CAL.y - 330, width: 940, height: 640 }}>
    <div style={{ position: "absolute", inset: 0, borderRadius: 34, background: "linear-gradient(160deg,#3a3129 0%,#1c1712 55%,#120e0b 100%)", boxShadow: "40px 60px 70px rgba(0,0,0,0.75), 8px 12px 18px rgba(0,0,0,0.6), inset 0 2px 0 rgba(255,235,200,0.18), inset 0 -4px 10px rgba(0,0,0,0.6)" }} />
    <div style={{ position: "absolute", left: 22, top: 22, right: 22, bottom: 22, borderRadius: 22, background: "#0e0b09", boxShadow: "inset 0 6px 16px rgba(0,0,0,0.9)" }} />
    <div style={{ position: "absolute", left: 50, top: 48, display: "flex", gap: 22 }}>
      <FlapCell seq={SEQ.month} w={470} h={250} size={170} dur={0.13} />
      <FlapCell seq={SEQ.day} w={320} h={250} size={170} dur={0.13} />
    </div>
    <div style={{ position: "absolute", left: 50, top: 330, display: "flex", gap: 14 }}>
      {SEQ.y.map((q, i) => <FlapCell key={i} seq={q} w={186} h={250} size={170} />)}
      <div style={{ width: 60, height: 250, position: "relative" }}><div style={{ position: "absolute", left: 10, bottom: 24, width: 34, height: 34, borderRadius: "50%", background: T.color.red, transform: `scale(${interpolate(s, [1.5, 1.62], [0, 1], clamp)})`, boxShadow: "0 0 18px rgba(184,38,43,0.6)" }} /></div>
    </div>
    <div style={{ position: "absolute", left: 0, right: 0, top: 0, height: 300, borderRadius: "34px 34px 0 0", background: "linear-gradient(180deg, rgba(255,240,210,0.08), rgba(0,0,0,0))", pointerEvents: "none" }} />
  </div>;
};

const DayTag: React.FC = () => {
  const { s } = useSec(); if (s < 102.0) return null;
  return <PaperCard x={TAG.x} y={TAG.y} w={420} h={330} rot={5} t0={102.0} from={[60, -90, 12]} tape={false}>
    <svg width={420} height={330} style={{ position: "absolute" }}>
      <SvgTape x={34} y={60} text={E.L_allahabad.text} t={E.L_allahabad.t} cps={E.L_allahabad.cps} size={30} />
      <PenPath d="M40,268 Q200,255 380,262" t={105.0} dur={0.3} width={6} />
    </svg>
    <div style={{ position: "absolute", left: 30, top: 80, width: 360, textAlign: "center", fontFamily: T.font.serif, fontWeight: 700, fontSize: 168, color: INK }}><Roll from={E.R_diwani.from} to={E.R_diwani.to} t={E.R_diwani.t} t2={E.R_diwani.t2} /></div>
  </PaperCard>;
};

// ---------- globe overlays ----------
const GlobeLayers: React.FC<{ g: GlobeCtx; s: number }> = ({ g, s }) => {
  const P = g.P; const R = g.R * g.k; const vis = (ll: P2) => g.vis(ll);
  return <g>
    {s < 8.0 ? <InkHighlight id="gind" d={g.path(IND) ?? ""} t={3.5} rgb={RGB.red} seed={P(LL.plassey)} reach={R * 0.55} out={8.0} /> : null}
    {s >= 4.5 && s < 8.0 ? <PenArrow pts={[[88.25, 23.8], [88.5, 24.0], [88.25, 23.85]]} t={4.5} dur={0.9} width={7} /> : null}
    {s >= 4.5 && s < 8.0 ? [0, 1, 2].map((i) => { const u = interpolate(s, [4.5 + i * 0.1, 6.5], [0.05, 0.88 - i * 0.06], { ...clamp, easing: EZ.io }); const q = along([[88.25, 23.8], [88.5, 24.0], [88.25, 23.85]], u).p; return <g key={i}><WakeTrail pts={[[88.25, 23.8], [88.5, 24.0], [88.25, 23.85]]} u={u} len={0.12} width={3 + g.k * 0.6} /><ShipPro x={q[0] + (i - 1) * 14} y={q[1] - 8} t={4.5 + i * 0.1} size={30 + g.k * 4} seed={i} /></g>; }) : null}
    {s >= 5.0 && s < 8.0 ? <Flag x={g.P(LL.plassey)[0] + 6} y={g.P(LL.plassey)[1] - 4} kind="in" size={48 + g.k * 3} raise={[5.0, 5.6]} appear={5.0} id="gfl" /> : null}
    {s < 8.0 ? <InkHighlight id="gpla" d={g.path({ type: "Point", coordinates: LL.plassey }) ?? ""} t={5.5} rgb={RGB.red} seed={g.P(LL.plassey)} reach={R * 0.06} width={3} out={7.8} /> : null}
    {s >= 5.5 && s < 8.0 && vis(LL.plassey) ? <PulsePro x={g.P(LL.plassey)[0]} y={g.P(LL.plassey)[1]} t={5.5} r={9} /> : null}
    {s < 6.0 ? <Leader a={g.P([85.5, 24.5])} b={[g.P([85.5, 24.5])[0] - 280, g.P([85.5, 24.5])[1] - 140]} t={5.5} text={E.L_bengal.text} anchor="end" out={5.5} /> : null}
    {s < 6.0 ? <SvgTape x={along([[88.25, 23.8], [88.5, 24.0], [88.25, 23.85]], 0.4).p[0] + 35} y={along([[88.25, 23.8], [88.5, 24.0], [88.25, 23.85]], 0.4).p[1] - 18} text={E.L_jagatseth.text} t={E.L_jagatseth.t} cps={E.L_jagatseth.cps} size={22} red out={5.5} /> : null}
    {s > 6.5 && s < 8.0 ? <><Leader a={g.P([88.25, 23.8])} b={[g.P([88.25, 23.8])[0] + 220, g.P([88.25, 23.8])[1] - 200]} t={E.L_mirjafar.t - 0.25} text={E.L_mirjafar.text} out={7.6} />
      <SvgTape x={g.P([88.25, 23.8])[0] + 225} y={g.P([88.25, 23.8])[1] - 170} text={E.L_french.text} t={E.L_french.t} size={20} out={7.6} />
      <Engrave x={g.P([88.25, 23.8])[0]} y={g.P([88.25, 23.8])[1]} text="BENGAL SUBAL" t={6.5} size={44} italic out={7.6} /></> : null}
    {s >= 6.0 && s < 8.0 ? <InkHighlight id="gfrench" d={g.path({ type: "Point", coordinates: [88.5, 24.0] }) ?? ""} t={6.0} rgb={RGB.red} seed={g.P([88.5, 24.0])} reach={R * 0.06} width={3} out={7.8} /> : null}
    {s >= 6.5 && s < 8.0 ? <Leader a={g.P([88.5, 24.0])} b={[g.P([88.5, 24.0])[0] + 200, g.P([88.5, 24.0])[1] - 180]} t={E.L_french.t - 0.25} text={E.L_french.text} out={7.6} /> : null}
    {s > 6.5 && s < 8.0 ? <><Leader a={g.P([88.25, 23.8])} b={[g.P([88.25, 23.8])[0] + 220, g.P([88.25, 23.8])[1] - 200]} t={E.L_clive.t - 0.25} text={E.L_clive.text} out={7.6} />
      <SvgTape x={g.P([88.25, 23.8])[0] + 225} y={g.P([88.25, 23.8])[1] - 170} text={E.L_clive.text} t={E.L_clive.t} size={20} out={7.6} />
      <Engrave x={g.P([88.25, 23.8])[0]} y={g.P([88.25, 23.8])[1]} text="BENGAL SUBAL" t={6.5} size={44} italic out={7.6} /></> : null}
  </g>;
};
const GlobeObj: React.FC = () => {
  const { s } = useSec(); const st = globeState(s);
  const dim = interpolate(s, [90.0, 92.0], [0, 0.18], clamp);
  return <Globe cx={GLB.x} cy={GLB.y} R={GLB.R} lon={st.lon} lat={st.lat} k={st.k} land={LAND} borders={BORDERS} id="g1" dim={dim}>{(g) => <GlobeLayers g={g} s={s} />}</Globe>;
};

// ---------- compass & scale ----------
const Compass: React.FC<{ x: number; y: number; t: number }> = ({ x, y, t }) => {
  const { s } = useSec(); const p = interpolate(s, [t, t + 0.9], [0, 1], { ...clamp, easing: EZ.over }); if (p <= 0) return null;
  const pts = Array.from({ length: 16 }, (_, i) => { const a = (i / 16) * Math.PI * 2 - Math.PI / 2; const r = i % 4 === 0 ? 110 : i % 2 === 0 ? 60 : 40; return `${(Math.cos(a) * r).toFixed(1)},${(Math.sin(a) * r).toFixed(1)}`; });
  return <g transform={`translate(${x},${y}) rotate(${(1 - p) * -120}) scale(${p})`} opacity={0.85}>
    <circle r={84} fill="none" stroke={INK} strokeWidth={2} /><circle r={92} fill="none" stroke={INK} strokeWidth={1} strokeDasharray="2 6" />
    <polygon points={pts.join(" ")} fill="rgba(42,33,24,0.18)" stroke={INK} strokeWidth={2} />
    <polygon points="0,-110 12,-12 0,0 -12,-12" fill={T.color.red} />
    <text y={-122} textAnchor="middle" fontFamily={T.font.serif} fontWeight={700} fontSize={30} fill={INK}>N</text>
  </g>;
};
const ScaleBar: React.FC<{ x: number; y: number; t: number }> = ({ x, y, t }) => {
  const { s } = useSec(); const p = interpolate(s, [t, t + 0.6], [0, 1], { ...clamp, easing: EZ.io }); if (p <= 0) return null;
  const kmPx = (mp([88.5, 23.8])[0] - mp([88.0, 23.8])[0]) / (111.32 * Math.cos(23.8 * Math.PI / 180)); const L = 200 * kmPx;
  return <g transform={`translate(${x},${y})`} opacity={0.85}>{[0, 1, 2, 3].map((i) => <rect key={i} x={(i * L / 4) * p} y={0} width={(L / 4) * p} height={12} fill={i % 2 ? "rgba(0,0,0,0)" : INK} stroke={INK} strokeWidth={2} />)}
    {p > 0.95 ? <>{[0, 50, 100].map((v, i) => <text key={v} x={i * L / 2} y={42} textAnchor="middle" fontFamily={T.font.mono} fontWeight={700} fontSize={22} fill={INK}>{v}</text>)}<text x={L + 18} y={12} fontFamily={T.font.mono} fontWeight={700} fontSize={22} fill={INK}>KM</text></> : null}</g>;
};

// ---------- tactical chart ----------
const ChartLayers: React.FC = () => {
  const { s } = useSec();
  const jet = (lag: number, off: number) => {
    const uIn = interpolate(s, [66.0 + lag, 72.0 + lag], [0, 1], { ...clamp, easing: EZ.in }); const uOut = interpolate(s, [72.0 + lag, 78.0 + lag], [0, 1], { ...clamp, easing: EZ.in });
    if (s < 66.0 + lag || s > 78.5 + lag) return null; const path = uOut > 0 ? JET_OUT : JET_IN; const u = uOut > 0 ? uOut : uIn; const h = along(path, u);
    const trail = uOut > 0 ? [...subPath(JET_IN, 0.75, 1), ...subPath(JET_OUT, 0, u)] : subPath(JET_IN, Math.max(0, u - 0.28), u);
    const nrm = (h.ang + 90) * Math.PI / 180; const sh = (p: P2): P2 => [p[0] + Math.cos(nrm) * off, p[1] + Math.sin(nrm) * off];
    const op = interpolate(s, [78.0 + lag, 78.5 + lag], [1, 0], clamp) * interpolate(s, [66.0 + lag, 66.2 + lag], [0, 1], clamp);
    const alt = uOut > 0 ? 40 : interpolate(u, [0.03, 0.2], [0, 40], clamp); const sz = uOut > 0 ? 74 : interpolate(u, [0.03, 0.2], [56, 74], clamp);
    const off2 = uOut > 0 ? off : off * interpolate(u, [0.02, 0.25], [0.15, 1], clamp);
    const sh2 = (p: P2): P2 => [p[0] + Math.cos(nrm) * off2, p[1] + Math.sin(nrm) * off2];
    return <JetPro p={sh2(h.p)} ang={h.ang} trail={trail.map(sh2)} size={sz} alt={alt} op={op} />;
  };
  const sheff0 = mp(LL.plassey); const hit = s >= 72.0; const sheff: P2 = [sheff0[0], sheff0[1]];
  const bluePla = s >= 120.0;
  return (
    <g>
      <path d={M_IND} fill={`rgba(${RGB.red},0.1)`} />
      {!bluePla || s < 126.0 ? <InkHighlight id="mpla" d={MPATH({ type: "Point", coordinates: LL.plassey }) ?? ""} t={72.0} rgb={RGB.red} seed={mp(LL.plassey)} reach={300} width={3} fill={0.3} out={126.0} /> : null}
      {bluePla ? <InkHighlight id="mplab" d={MPATH({ type: "Point", coordinates: LL.plassey }) ?? ""} t={120.0} rgb={RGB.blue} seed={mp(LL.plassey)} reach={320} width={4} fill={0.42} /> : null}
      <Engrave x={mp([87.5, 24.5])[0]} y={mp([87.5, 24.5])[1]} text="BENGAL" t={72.5} size={54} />
      <Engrave x={mp([87.8, 24.2])[0]} y={mp([87.8, 24.2])[1]} text="SUBH" t={72.6} size={26} italic />
      <Engrave x={mp([88.25, 23.8])[0]} y={mp([88.25, 23.8])[1]} text="PLASSEY" t={72.7} size={36} />
      <Engrave x={mp([88.5, 24.2])[0]} y={mp([88.5, 24.2])[1]} text="BHAGIRATHI RIVER" t={72.8} size={40} italic op={0.5} />
      <Compass x={MAPW - 220} y={MAPH - 220} t={72.75} />
      <ScaleBar x={120} y={MAPH - 110} t={73.0} />
      <SvgTape x={110} y={120} text={E.L_date1.text} t={E.L_date1.t} cps={E.L_date1.cps} size={46} />
      {[[0, 0], [70, -55], [150, 40]].map(([dx, dy], i) => { const mv = i === 0 ? interpolate(s, [72.0, 78.0], [0, 30], clamp) : (s - 72.0) * 14; const lst = i === 0 ? interpolate(s, [78.0, 80.0], [0, 9], { ...clamp, easing: EZ.out }) : 0; const pts: P2[] = [[sheff[0] + dx + 200, sheff[1] + dy + 4], [sheff[0] + dx - mv, sheff[1] + dy + 4]]; return <g key={i}>{s > 72.0 ? <WakeTrail pts={pts} u={1} len={0.5} width={i ? 4 : 5} /> : null}<ShipPro x={sheff[0] + dx - mv} y={sheff[1] + dy} t={72.05 + i * 0.12} size={i ? 60 : 70} seed={i * 2} flip dark={i === 0 && hit} list={lst} /></g>; })}
      <Leader a={sheff} b={[sheff[0] + 140, sheff[1] - 200]} t={E.L_clive.t - 0.25} text={E.L_clive.text} size={26} out={78.0} />
      <PulsePro x={mp(LL.calcutta)[0]} y={mp(LL.calcutta)[1]} t={66.0} r={10} />
      <Leader a={mp(LL.calcutta)} b={[mp(LL.calcutta)[0] - 40, mp(LL.calcutta)[1] + 170]} t={E.L_calcutta.t - 0.25} text={E.L_calcutta.text} size={26} out={78.0} />
      <g transform={`translate(${mp([88.0, 23.8])[0]},${mp([88.0, 23.8])[1]}) rotate(${Math.atan2(mp([88.2, 23.9])[1] - mp([88.0, 23.8])[1], mp([88.2, 23.9])[0] - mp([88.0, 23.8])[0]) * 180 / Math.PI})`}><rect x={-10} y={-9} width={Math.hypot(mp([88.2, 23.9])[0] - mp([88.0, 23.8])[0], mp([88.2, 23.9])[1] - mp([88.0, 23.8])[1]) + 20} height={18} fill="#6b5d48" stroke={INK} strokeWidth={2} />
        {Array.from({ length: 6 }, (_, i) => <line key={i} x1={i * 14} y1={0} x2={i * 14 + 7} y2={0} stroke="#efe6cf" strokeWidth={2} />)}</g>
      {jet(0.07, -60)}{jet(0, 55)}
      {s > 72.0 && s < 72.5 ? <circle cx={mp(LL.plassey)[0]} cy={mp(LL.plassey)[1]} r={interpolate(s, [72.0, 72.5], [8, 60], clamp)} fill={`rgba(245,236,214,${interpolate(s, [72.0, 72.5], [0.9, 0], clamp)})`} /> : null}
      <MissilePro pts={[[mp(LL.plassey)[0], mp(LL.plassey)[1]], [mp(LL.plassey)[0] + (mp(LL.plassey)[0] + mp([88.5, 24.0])[0]) / 2, mp(LL.plassey)[1] + (mp(LL.plassey)[1] + mp([88.5, 24.0])[1]) / 2 + 12], mp([88.5, 24.0])]} t={72.0} t2={78.0} />
      {s >= 72.0 && s < 78.0 ? <SvgTape x={mp(LL.plassey)[0] - 30} y={mp(LL.plassey)[1] - 90} text={E.L_french.text} t={E.L_french.t} cps={E.L_french.cps} size={26} red anchor="end" out={78.0} /> : null}
      <Explosion x={sheff[0]} y={sheff[1] - 8} t={72.0} size={1.1} />
      <FirePro x={sheff[0] + 6} y={sheff[1] - 12} t={72.2} size={0.9} />
      <PenArrow pts={[[mp(LL.plassey)[0], mp(LL.plassey)[1]], [mp(LL.plassey)[0] - 50, mp(LL.plassey)[1] - 30], [mp(LL.plassey)[0] - 100, mp(LL.plassey)[1] - 50]]} t={78.0} dur={0.55} width={8} color={`rgb(${RGB.blue})`} />
      <PenArrow pts={[[mp(LL.plassey)[0], mp(LL.plassey)[1]], [mp(LL.plassey)[0] - 40, mp(LL.plassey)[1] - 25], [mp(LL.plassey)[0] - 80, mp(LL.plassey)[1] - 40]]} t={78.2} dur={0.55} width={8} color={`rgb(${RGB.blue})`} />
      <Flag x={mp(LL.plassey)[0] + 14} y={mp(LL.plassey)[1] - 6} kind="in" size={74} appear={66.0} lower={[78.0, 78.3]} id="cfa" />
      <Flag x={mp(LL.plassey)[0] + 14} y={mp(LL.plassey)[1] - 6} kind="uk" size={74} appear={78.3} raise={[78.3, 78.7]} id="cfu" />
      {s > 78.0 ? <><PulsePro x={mp(LL.plassey)[0]} y={mp(LL.plassey)[1]} t={78.0} r={10} color={`rgb(${RGB.blue})`} />
        <Leader a={mp(LL.plassey)} b={[mp(LL.plassey)[0] + 110, mp(LL.plassey)[1] - 150]} t={E.L_mirjafarnawab.t - 0.25} text={E.L_mirjafarnawab.text} size={26} /></> : null}
    </g>
  );
};

const Chart: React.FC = () => {
  const pad = 80;
  return <div style={{ position: "absolute", left: MX0, top: MY0, width: MAPW, height: MAPH }}>
    <div style={{ position: "absolute", left: -pad, top: -pad, width: MAPW + 2 * pad, height: MAPH + 2 * pad, background: T.color.paper, transform: "rotate(-0.7deg)", boxShadow: "30px 50px 80px rgba(0,0,0,0.7), 4px 8px 14px rgba(0,0,0,0.5)", overflow: "hidden" }}>
      <div style={{ position: "absolute", inset: 0, backgroundImage: `url(${staticFile("paper_fiber.jpg")})`, backgroundSize: "1400px 1400px", mixBlendMode: "multiply" }} />
      <div style={{ position: "absolute", inset: 0, background: "linear-gradient(100deg, rgba(255,250,236,0.2), rgba(0,0,0,0) 35%, rgba(0,0,0,0) 65%, rgba(40,25,10,0.22))" }} />
      <div style={{ position: "absolute", left: MAPW / 3 + pad, top: 0, width: 3, height: "100%", background: "linear-gradient(90deg, rgba(0,0,0,0.12), rgba(255,255,255,0.15))" }} />
      <div style={{ position: "absolute", left: 0, top: MAPH / 2 + pad, width: "100%", height: 3, background: "linear-gradient(180deg, rgba(0,0,0,0.12), rgba(255,255,255,0.15))" }} />
      <div style={{ position: "absolute", inset: 0, boxShadow: "inset 0 0 90px rgba(90,60,25,0.4)" }} />
    </div>
    <svg width={MAPW} height={MAPH} style={{ position: "absolute", overflow: "hidden" }}>
      <defs><pattern id="mEng" width={9} height={9} patternUnits="userSpaceOnUse"><line x1={0} y1={4.5} x2={9} y2={4.5} stroke="rgba(60,45,28,0.15)" strokeWidth={1.2} /></pattern>
        <pattern id="mHach" width={16} height={16} patternUnits="userSpaceOnUse" patternTransform="rotate(-30)"><line x1={0} y1={8} x2={7} y2={8} stroke="rgba(60,45,28,0.18)" strokeWidth={1.4} /></pattern></defs>
      <rect width={MAPW} height={MAPH} fill={PAPER.ocean} opacity={0.92} /><rect width={MAPW} height={MAPH} fill="url(#mEng)" />
      <path d={M_GRAT} fill="none" stroke="rgba(50,38,24,0.3)" strokeWidth={1.4} />
      {[24, 16, 9].map((o) => <g key={o}><path d={M_LAND} fill="none" stroke="rgba(52,38,22,0.3)" strokeWidth={o * 2 + 1.6} strokeLinejoin="round" /><path d={M_LAND} fill="none" stroke="#c6b897" strokeWidth={o * 2 - 1.6} strokeLinejoin="round" /></g>)}
      <path d={M_LAND} fill={PAPER.land} /><path d={M_LAND} fill="url(#mHach)" />
      <path d={M_LAND} fill="none" stroke="rgba(40,28,16,0.9)" strokeWidth={2.4} strokeLinejoin="round" />
      <SeaShimmer pts={SHIMMER} />
      <CloudShadows w={MAPW} h={MAPH} n={5} speed={55} seed="ch" />
      <ChartLayers />
      <rect x={20} y={20} width={MAPW - 40} height={MAPH - 40} fill="none" stroke={INK} strokeWidth={4} /><rect x={32} y={32} width={MAPW - 64} height={MAPH - 64} fill="none" stroke={INK} strokeWidth={1.5} />
    </svg>
  </div>;
};

const SurrenderStamp: React.FC = () => {
  const fk = mp(LL.plassey); return <Stamp text="MIR JAFAR · NAWAB · 1757" t={78.0} x={fk[0] - 120} y={fk[1] + 250} rot={-7} size={58} />;
};

// ---------- blueprint (EIC ship) ----------
const SHIP_HULL = ["M0,110 L1000,92 L930,150 L28,150 L0,110", "M40,150 L930,150"];
const SHIP_SUPER = ["M180,110 L180,72 L300,72 L300,110", "M300,110 L300,80 L420,80 L420,110", "M420,110 L432,34 L506,34 L512,110 M428,52 L508,52", "M560,110 L560,66 L700,66 L716,110", "M592,66 L600,42 L690,42 L700,66 M610,54 L680,54", "M645,42 L645,-12 M612,-24 L678,-24 L678,-6 L612,-6 Z", "M372,80 L372,14 M356,26 L388,26"];
const SHIP_DETAIL = ["M260,72 m-18,0 a18,18 0 1,1 36,0", "M650,-6 m0,0", "M784,104 L796,86 L830,86 L840,104 M800,86 L818,70", "M872,100 Q880,78 906,78 L914,100 M906,86 L968,82", "M640,42 m-16,0 a16,16 0 1,1 32,0"];
const Blueprint: React.FC = () => {
  const { s } = useSec(); if (s < 102.0) return null;
  const draw = (arr: string[], t: number, dur: number) => arr.map((d, i) => <PenPath key={d + i} d={d} t={t + i * (dur / arr.length) * 0.6} dur={dur / arr.length * 1.4} width={3} color={INK} />);
  const dimP = interpolate(s, [104.0, 106.0], [0, 1], { ...clamp, easing: EZ.io });
  return <PaperCard x={BP.x} y={BP.y} w={BP.w} h={BP.h} rot={-2.2} t0={102.0} from={[120, -140, -8]}>
    <div style={{ position: "absolute", inset: 0, backgroundImage: "repeating-linear-gradient(0deg, rgba(40,60,90,0.10) 0 1.5px, rgba(0,0,0,0) 1.5px 40px), repeating-linear-gradient(90deg, rgba(40,60,90,0.10) 0 1.5px, rgba(0,0,0,0) 1.5px 40px)" }} />
    <svg width={BP.w} height={BP.h} style={{ position: "absolute" }}>
      <g transform="translate(110,250) scale(1.17)">
        {draw(SHIP_HULL, 102.5, 0.45)}{draw(SHIP_SUPER, 102.8, 0.6)}{draw(SHIP_DETAIL, 103.2, 0.4)}
        {dimP > 0 ? <g opacity={0.85}><line x1={0} y1={185} x2={1000 * dimP} y2={185} stroke={INK} strokeWidth={2} /><line x1={0} y1={172} x2={0} y2={198} stroke={INK} strokeWidth={2} />
          {dimP > 0.98 ? <><line x1={1000} y1={172} x2={1000} y2={198} stroke={INK} strokeWidth={2} /><rect x={440} y={170} width={120} height={30} fill={T.color.paper} /><text x={500} y={194} textAnchor="middle" fontFamily={T.font.mono} fontWeight={700} fontSize={26} fill={INK}>1200 TONS</text></> : null}</g> : null}
        {s > 104.0 ? <Wisps x={480} y={60} n={3} height={200} color="60,50,42" width={14} drift={90} seed="bpw" /> : null}
        <PenPath d={wobblyEllipse(470, 118, 96, 58, 5)} t={103.5} dur={0.45} width={5} />
        <PenArrow pts={qPts([300, 260], [360, 230], [440, 160], 20)} t={103.8} dur={0.3} width={5} />
      </g>
      <SvgTape x={40} y={60} text={E.L_ship1.text} t={E.L_ship1.t} cps={E.L_ship1.cps} size={30} />
      <SvgTape x={40} y={112} text={E.L_ship2.text} t={E.L_ship2.t} cps={E.L_ship2.cps} size={24} />
      <SvgTape x={BP.w - 60} y={BP.h - 70} text={E.L_ship3.text} t={E.L_ship3.t} cps={E.L_ship3.cps} size={30} red anchor="end" />
      <g opacity={0.7}><rect x={BP.w - 420} y={36} width={380} height={86} fill="none" stroke={INK} strokeWidth={2} /><line x1={BP.w - 420} y1={72} x2={BP.w - 40} y2={72} stroke={INK} strokeWidth={1.5} />
        <text x={BP.w - 404} y={62} fontFamily={T.font.mono} fontWeight={700} fontSize={20} fill={INK}>EAST INDIA COMPANY</text><text x={BP.w - 404} y={104} fontFamily={T.font.mono} fontSize={18} fill={INK}>SHIP OF THE LINE</text></g>
    </svg>
  </PaperCard>;
};

// ---------- casualties card ----------
const CasCard: React.FC = () => {
  const { s } = useSec(); if (s < 132.0) return null;
  const cols = 37, cell = 17, total = 907; const t0 = 134.0, t1 = 142.0;
  const col = (i: number) => i < 649 ? `rgb(${RGB.red})` : i < 899 ? `rgb(${RGB.blue})` : `rgb(${RGB.ochre})`;
  const shown = Math.floor(interpolate(s, [t0, t1], [0, total], { ...clamp, easing: EZ.soft }));
  return <PaperCard x={CAS.x} y={CAS.y} w={CAS.w} h={CAS.h} rot={1.8} t0={132.0} from={[-140, -100, 9]}>
    <svg width={CAS.w} height={CAS.h} style={{ position: "absolute" }}>
      <SvgTape x={50} y={70} text={E.L_cas.text} t={E.L_cas.t} cps={E.L_cas.cps} size={30} />
      <g transform={`translate(${CAS.w - 50 - cols * cell},120)`}>{Array.from({ length: shown }, (_, i) => { const age = (shown - i) / 40; const pop = Math.min(1, age); return <rect key={i} x={(i % cols) * cell + (1 - pop) * 6} y={Math.floor(i / cols) * cell + (1 - pop) * 6} width={12 * pop} height={12 * pop} rx={2} fill={col(i)} opacity={0.9} />; })}</g>
      {[[E.L_cas1, RGB.red, 0], [E.L_cas2, RGB.blue, 1], [E.L_cas3, RGB.ochre, 2]].map(([ev, rgb, i]: any) => s >= ev.t ? <g key={i}><rect x={60} y={560 + i * 72} width={30} height={30} rx={3} fill={`rgb(${rgb})`} /><SvgTape x={106} y={575 + i * 72} text={ev.text} t={ev.t} cps={ev.cps} size={26} /></g> : null)}
    </svg>
    <div style={{ position: "absolute", left: 40, top: 170, width: 470, textAlign: "center", fontFamily: T.font.serif, fontWeight: 700, fontSize: 190, color: INK, lineHeight: 1 }}><Roll from={0} to={907} t={E.R_casualties.t} t2={E.R_casualties.t2} /></div>
    <div style={{ position: "absolute", left: 40, top: 380, width: 470, textAlign: "center", fontFamily: T.font.mono, fontWeight: 700, fontSize: 30, letterSpacing: "0.3em", color: INK, opacity: interpolate(s, [138.0, 140.0], [0, 1], clamp) }}>CASUALTIES</div>
  </PaperCard>;
};

// ---------- desk props ----------
const Props: React.FC = () => <svg width={10} height={10} style={{ position: "absolute", left: 0, top: 0, overflow: "visible" }}>
  <g transform="translate(-760,-300)"><circle r={118} fill="rgba(0,0,0,0.5)" transform="translate(26,34)" /><circle r={112} fill="#d8cdb4" stroke="#8e826a" strokeWidth={6} /><circle r={88} fill="#2a1a0f" /><ellipse cx={-28} cy={-30} rx={26} ry={12} fill="rgba(255,240,210,0.25)" transform="rotate(-30)" />
    <path d="M108,-20 Q170,-24 170,10 Q170,40 170,10 Q170,40 108,34" fill="none" stroke="#d8cdb4" strokeWidth={22} /><Wisps x={0} y={-20} n={3} height={300} width={12} drift={70} seed="mug" /></g>
  <g transform="translate(1100,470)"><circle r={92} fill="rgba(0,0,0,0.45)" transform="translate(18,26)" /><circle r={88} fill="#4a3f33" stroke="#2a2118" strokeWidth={5} /><circle r={62} fill="#2b241d" />
    <rect x={-10} y={-6} width={120} height={14} rx={6} fill="#efe6d4" transform="rotate(-24)" /><rect x={96} y={-6} width={20} height={14} rx={4} fill="#c1683a" transform="rotate(-24)" />
    <circle cx={100} cy={-46} r={5} fill="#ffb060" opacity={0.8} /><Wisps x={100} y={-50} n={2} height={420} width={7} drift={120} seed="cig" color="215,210,200" /></g>
  <g transform="translate(-880,420)"><circle r={150} fill="rgba(0,0,0,0.5)" transform="translate(30,40)" /><circle r={140} fill="#8a6a35" stroke="#3d2b10" strokeWidth={6} /><circle r={100} fill="#a8854a" /><circle r={36} fill="#3d2b10" /></g>
  <g opacity={0.35}><circle cx={-640} cy={-420} r={110} fill="none" stroke="rgba(70,40,15,0.9)" strokeWidth={9} strokeDasharray="420 60 200 30" /><circle cx={-630} cy={-412} r={98} fill="none" stroke="rgba(70,40,15,0.5)" strokeWidth={3} /></g>
  <g transform="translate(2600,1050) rotate(-18)"><rect x={0} y={0} width={620} height={26} rx={4} fill="#5a1f1a" /><polygon points="620,0 700,13 620,26" fill="#d8c29a" /><polygon points="680,9 700,13 680,17" fill="#222" /><rect x={-50} y={0} width={50} height={26} fill="#a89260" /><rect x={8} y={20} width={600} height={10} fill="rgba(0,0,0,0.35)" style={{ filter: "blur(4px)" }} transform="translate(10,18)" /></g>
  <g transform="translate(-300,1180) rotate(4)"><rect x={10} y={16} width={1100} height={70} fill="rgba(0,0,0,0.45)" style={{ filter: "blur(8px)" }} /><rect x={0} y={0} width={1100} height={70} rx={4} fill="#a07f43" />
    {Array.from({ length: 56 }, (_, i) => <line key={i} x1={i * 20} y1={0} x2={i * 20} y2={i % 5 === 0 ? 30 : 16} stroke="#3b2b12" strokeWidth={2} />)}</g>
  <g transform="translate(3780,1700) rotate(30)" fill="none" stroke="#9a9a94" strokeWidth={5}><path d="M0,0 L0,90 Q0,110 20,110 Q40,110 40,90 L40,20 Q40,6 28,6 Q16,6 16,20 L16,80" /></g>
</svg>;

// ---------- foreground ----------
const FORE: FG[] = [
  { x: -430, y: 170, r: 260, f: 1.7, kind: "disc" },
  { x: 930, y: 330, r: 170, f: 1.8, kind: "ring" },
  { x: BP.x + 430, y: BP.y + 330, r: 150, f: 1.7, kind: "bar", rot: -25 },
  { x: CAS.x - 470, y: CAS.y + 340, r: 170, f: 1.7, kind: "disc", op: 0.9 },
];

// ---------- composition ----------
export const Plassey1757: React.FC = () => {
  const { s } = useSec(); const c = camAt(CAM, s);
  return <AbsoluteFill style={{ background: "#0c0a08" }}>
    <Cam3D keys={CAM} shakes={SHAKES} hand={1} focus={rackFocus(s, 0.05, 1.0, 9)}>
      <ProDesk x0={-3200} y0={-2400} w={9600} h={7200} />
      <LampPools pools={[{ x: CAL.x, y: CAL.y, r: 1100 }, { x: GLB.x, y: GLB.y, r: 1300 }, { x: MAPC.x, y: MAPC.y, r: 1900, a: 0.18 }, { x: BP.x, y: BP.y, r: 1100 }, { x: CAS.x, y: CAS.y, r: 1100 }]} />
      <Props />
      <Chart />
      <SurrenderStamp />
      <Blueprint />
      <CasCard />
      <Calendar />
      <DayTag />
      <svg width={10} height={10} style={{ position: "absolute", left: CAL.x - 470, top: CAL.y - 400, overflow: "visible" }}><SvgTape x={0} y={0} text={E.L_title.text} t={E.L_title.t} cps={E.L_title.cps} size={28} /></svg>
      <Diorama />
      <GlobeObj />
      <Blinds x0={-3200} y0={-2400} w={9600} h={7200} op={0.15} sweep={{ a: 102.0, b: 108.0, dist: 1400, rot: -22 }} />
    </Cam3D>
    <ForeLayer cam={CAM} items={FORE} />
    <DepthOfField amt={Math.max(0, c.tilt - 4) / 4.5} />
    <DayNight a={102.0} b={108.0} cycles={3} />
    <SectionGrade a={132.0} b={150.0} sat={0.5} bright={0.9} />
    <Letterbox a={66.0} b={72.0} h={118} />
    <Fade a={138.0} b={144.0} from={0} to={0.25} />
    <DustBeam />
    <LightGrade />
    <BurnFlash t={4.0} dur={0.45} />
    <BurnFlash t={72.0} dur={0.3} color="255,200,140" />
    <BurnFlash t={78.0} dur={0.3} color="255,200,140" />
    <BurnFlash t={120.0} dur={0.3} color="255,200,140" />
    <FilmLayer vignette={0.35} />
    <Fade a={0} b={0.35} from={1} to={0} />
    <Fade a={294.5} b={300} from={0} to={1} />
    {HAS_AUDIO ? <Audio src={staticFile("op-test-001/mix.mp3")} /> : null}
  </AbsoluteFill>;
};
export const DURATION = 9000; // 300s * 30fps