import React from "react";
import { useCurrentFrame } from "remotion";

export const SYNTHETIC_DURATION = 300; // 10 seconds at 30fps

export const SyntheticTest: React.FC = () => {
  const frame = useCurrentFrame();
  
  // Animate color from blue to red over duration using simple interpolation
  const t = frame / SYNTHETIC_DURATION;
  const r = Math.round(255 * t);
  const b = Math.round(255 * (1 - t));
  const color = `rgb(${r}, 0, ${b})`;
  
  // Simple animated rectangle - use frame directly for position
  const x = (frame / SYNTHETIC_DURATION) * 800;
  
  return (
    <div
      style={{
        position: "absolute",
        width: "1920px",
        height: "1080px",
        backgroundColor: "#1a1a1a",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
      }}
    >
      <div
        style={{
          position: "absolute",
          left: `${x}px`,
          top: "400px",
          width: "320px",
          height: "280px",
          backgroundColor: color,
          borderRadius: "16px",
          boxShadow: "0 8px 32px rgba(0,0,0,0.5)",
        }}
      />
      <div
        style={{
          position: "absolute",
          bottom: "100px",
          left: 0,
          right: 0,
          textAlign: "center",
          color: "#FFFFFF",
          fontFamily: "monospace",
          fontSize: "48px",
          fontWeight: "bold",
        }}
      >
        SYNTHETIC TEST — Frame {frame} / {SYNTHETIC_DURATION}
      </div>
    </div>
  );
}