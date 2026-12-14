import React from "react";
import { Composition } from "remotion";
import { SelfTest } from "./selftest/SelfTest";
import { MapStyles } from "./selftest/MapStyles";
import { Falklands1982, DURATION as FALK_DUR } from "./videos/_example-falklands-1982/World";
import { Plassey1757, DURATION as PLASSEY_DUR } from "./videos/op-test-001/World";
import { SyntheticTest, SYNTHETIC_DURATION } from "./selftest/SyntheticTest";
// VIDEO-REGISTRY: add one <Composition> per video (id = slug in PascalCase, duration from its timeline.json).
// Videos render MUTED; the studio mix is muxed afterwards (tools/mix_studio.py + ffmpeg), so audio fixes never need a re-render.
export const Root: React.FC = () => <>
  <Composition id="SelfTest" component={SelfTest} width={1920} height={1080} fps={30} durationInFrames={120} />
  <Composition id="MapStyles" component={MapStyles} width={1920} height={1080} fps={30} durationInFrames={180} />
  <Composition id="ExampleFalklands1982" component={Falklands1982} width={1920} height={1080} fps={30} durationInFrames={FALK_DUR} />
  <Composition id="Plassey1757" component={Plassey1757} width={1920} height={1080} fps={30} durationInFrames={PLASSEY_DUR} />
  <Composition id="SyntheticTest" component={SyntheticTest} width={1920} height={1080} fps={30} durationInFrames={SYNTHETIC_DURATION} />
</>;
