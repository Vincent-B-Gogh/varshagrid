export function MapLegend() {
  return (
    <div
      style={{
        position: "absolute",
        bottom: "36px",
        left: "12px",
        zIndex: 10,
        backgroundColor: "rgba(14, 20, 30, 0.92)",
        border: "1px solid var(--border-subtle)",
        borderRadius: "4px",
        padding: "8px 10px",
        fontSize: "11px",
        color: "var(--text-secondary)",
        maxWidth: "290px",
        backdropFilter: "blur(6px)",
      }}
    >
      <div
        style={{
          fontSize: "10px",
          fontWeight: 600,
          letterSpacing: "0.06em",
          textTransform: "uppercase",
          color: "var(--text-muted)",
          marginBottom: "6px",
        }}
      >
        Hazard &amp; Confidence Symbology
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "8px" }}>
        <div>
          <div style={{ color: "#7dd3fc", fontWeight: 600, marginBottom: "4px" }}>
            Riverine Flood
          </div>
          <LegendRow
            swatchStyle={{
              backgroundColor: "rgba(2, 132, 199, 0.55)",
              border: "1.5px solid #38bdf8",
            }}
            label="Verified incident"
          />
          <LegendRow
            swatchStyle={{
              backgroundColor: "rgba(56, 189, 248, 0.3)",
              border: "1.5px dashed #7dd3fc",
            }}
            label="Inferred extent"
          />
          <LegendRow
            swatchStyle={{
              backgroundColor: "rgba(148, 163, 184, 0.2)",
              border: "1.5px dotted #cbd5e1",
            }}
            label="Uncertain detection"
          />
        </div>

        <div>
          <div style={{ color: "#ddd6fe", fontWeight: 600, marginBottom: "4px" }}>
            Pluvial Waterlogging
          </div>
          <LegendRow
            swatchStyle={{
              backgroundColor: "rgba(124, 58, 237, 0.55)",
              border: "1.5px solid #c4b5fd",
            }}
            label="Verified incident"
          />
          <LegendRow
            swatchStyle={{
              backgroundColor: "rgba(139, 92, 246, 0.3)",
              border: "1.5px dashed #ddd6fe",
            }}
            label="Inferred extent"
          />
          <LegendRow
            swatchStyle={{
              backgroundColor: "rgba(217, 119, 6, 0.22)",
              border: "1.5px dotted #fbbf24",
            }}
            label="Uncertain detection"
          />
        </div>
      </div>

      <div
        style={{
          marginTop: "7px",
          paddingTop: "6px",
          borderTop: "1px solid var(--border-subtle)",
          display: "flex",
          flexWrap: "wrap",
          gap: "8px",
          fontSize: "10.5px",
        }}
      >
        <span style={{ display: "inline-flex", alignItems: "center", gap: "4px" }}>
          <span
            style={{
              width: "10px",
              height: "2px",
              backgroundColor: "#38bdf8",
              display: "inline-block",
            }}
          />
          PMC Wards
        </span>
        <span style={{ display: "inline-flex", alignItems: "center", gap: "4px" }}>
          <span
            style={{
              width: "10px",
              height: "2px",
              backgroundColor: "#2dd4bf",
              display: "inline-block",
            }}
          />
          PCMC Wards
        </span>
        <span style={{ display: "inline-flex", alignItems: "center", gap: "4px" }}>
          <span
            style={{
              width: "7px",
              height: "7px",
              borderRadius: "50%",
              backgroundColor: "#f43f5e",
              display: "inline-block",
            }}
          />
          Hospital
        </span>
        <span style={{ display: "inline-flex", alignItems: "center", gap: "4px" }}>
          <span
            style={{
              width: "7px",
              height: "7px",
              borderRadius: "50%",
              backgroundColor: "#f59e0b",
              display: "inline-block",
            }}
          />
          School
        </span>
        <span style={{ display: "inline-flex", alignItems: "center", gap: "4px" }}>
          <span
            style={{
              width: "8px",
              height: "8px",
              borderRadius: "50%",
              backgroundColor: "#fb923c",
              border: "1px solid #f8fafc",
              display: "inline-block",
            }}
          />
          CivicEye
        </span>
        <span style={{ display: "inline-flex", alignItems: "center", gap: "4px" }}>
          <span
            style={{
              width: "10px",
              height: "8px",
              borderRadius: "2px",
              backgroundColor: "rgba(217, 119, 6, 0.36)",
              border: "1.5px solid #fbbf24",
              display: "inline-block",
            }}
          />
          Historical Footprint
        </span>
      </div>
    </div>
  );
}

function LegendRow({
  swatchStyle,
  label,
}: {
  swatchStyle: React.CSSProperties;
  label: string;
}) {
  return (
    <div
      style={{
        display: "flex",
        alignItems: "center",
        gap: "5px",
        marginBottom: "3px",
        fontSize: "10.5px",
      }}
    >
      <span
        style={{
          width: "12px",
          height: "9px",
          borderRadius: "2px",
          flexShrink: 0,
          ...swatchStyle,
        }}
      />
      <span>{label}</span>
    </div>
  );
}
