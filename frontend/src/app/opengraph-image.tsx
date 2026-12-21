import { ImageResponse } from "next/og";

export const alt = "AutoSolar IA — Da fatura ao dossiê de homologação em minutos";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function OpenGraphImage() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          background: "#11182b",
          color: "#fffdf9",
          padding: "72px 80px",
          fontFamily: "sans-serif",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 20 }}>
          <div style={{ width: 56, height: 4, background: "#f5a114" }} />
          <div style={{ fontSize: 30, letterSpacing: 2, color: "#f5a114" }}>
            AUTOSOLAR IA
          </div>
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 28 }}>
          <div style={{ fontSize: 76, fontWeight: 800, lineHeight: 1.08, letterSpacing: -2 }}>
            Da fatura ao dossiê de homologação em minutos.
          </div>
          <div style={{ fontSize: 32, lineHeight: 1.4, color: "#cfc6ae" }}>
            Unifilar .DXF editável, cálculo determinístico e memorial para integradoras solares.
          </div>
        </div>
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            borderTop: "1px solid #4b5568",
            paddingTop: 28,
            fontSize: 24,
            color: "#cfc6ae",
          }}
        >
          <span>Lei 14.300 · REN 1.000</span>
          <span>Você revisa antes de assinar</span>
        </div>
      </div>
    ),
    size,
  );
}
