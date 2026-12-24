import { ImageResponse } from "next/og";
import { COLORS } from "./colors";

/** The Blearn mark (a table) as a PNG of the given size. */
export function appIcon(px: number) {
  const unit = px / 28;
  const leg = { width: unit * 4, height: unit * 9, borderRadius: unit, background: COLORS.muted };
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: unit, background: COLORS.head }}>
        <div style={{ width: unit * 20, height: unit * 5, borderRadius: unit * 1.2, background: COLORS.fg }} />
        <div style={{ width: unit * 18, display: "flex", justifyContent: "space-between" }}>
          <div style={leg} />
          <div style={leg} />
        </div>
      </div>
    ),
    { width: px, height: px },
  );
}
