import { ImageResponse } from "next/og";

/** The Blearn mark (a table with orange legs) as a PNG of the given size. */
export function appIcon(px: number) {
  const unit = px / 28;
  const leg = { width: unit * 4, height: unit * 9, borderRadius: unit, background: "#ff8a1f" };
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: unit, background: "#06080e" }}>
        <div style={{ width: unit * 20, height: unit * 5, borderRadius: unit * 1.2, background: "#f4f6fb" }} />
        <div style={{ width: unit * 18, display: "flex", justifyContent: "space-between" }}>
          <div style={leg} />
          <div style={leg} />
        </div>
      </div>
    ),
    { width: px, height: px },
  );
}
