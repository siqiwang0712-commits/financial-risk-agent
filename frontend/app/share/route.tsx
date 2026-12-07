import { readFile } from "node:fs/promises";
import { ImageResponse } from "next/og";
export const dynamic = "force-static";
export async function GET() {
  const logo = await readFile(process.cwd() + "/components/guardian.png");
  return new ImageResponse(
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        width: "100%",
        height: "100%",
        padding: 80,
        background: "#102a24",
        color: "#f8faf6",
        fontSize: 42,
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: 24, fontSize: 58 }}>
        {/* ImageResponse renders its own raster image outside the page. */}
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          alt="FinRisk Guardian"
          src={"data:image/png;base64," + logo.toString("base64")}
          width={100}
          height={100}
          style={{ background: "white", borderRadius: 12 }}
        />{" "}
        FinRisk
      </div>
      <div style={{ display: "flex", fontSize: 86, marginTop: 74, letterSpacing: -3 }}>
        The cost of shared errors
      </div>
      <div style={{ display: "flex", marginTop: 32, color: "#a1e7ca" }}>
        Evidence-Constrained Decision Intelligence
      </div>
    </div>,
    { width: 1200, height: 630 },
  );
}
