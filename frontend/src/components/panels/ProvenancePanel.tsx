import { INDIAN_DATA_SOURCES } from "../../config/dataSources";

interface ProvenancePanelProps {
  osmLastUpdated: string | null;
  osmError: string | null;
}

export function ProvenancePanel({
  osmLastUpdated,
  osmError,
}: ProvenancePanelProps) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
      <div
        style={{
          padding: "8px 10px",
          borderRadius: "4px",
          backgroundColor: "var(--bg-elevated)",
          border: "1px solid var(--border-subtle)",
          fontSize: "11px",
          color: "var(--text-secondary)",
          lineHeight: 1.45,
        }}
      >
        <strong style={{ color: "var(--text-primary)" }}>
          Strict Provenance Policy:
        </strong>{" "}
        Only verified local boundary files and live OpenStreetMap Overpass
        queries are rendered. Disconnected Indian telemetry &amp; satellite feeds
        are explicitly marked unavailable rather than simulated.
      </div>

      {INDIAN_DATA_SOURCES.map((src) => {
        const isOsm = src.id === "osm-supplementary";
        const effectiveStatus = isOsm
          ? osmError
            ? "unavailable"
            : "connected"
          : src.integrationStatus;

        const badge =
          effectiveStatus === "connected"
            ? { label: "CONNECTED", color: "#34d399", bg: "rgba(16,185,129,0.12)" }
            : effectiveStatus === "partial"
            ? { label: "PARTIAL", color: "#fbbf24", bg: "rgba(245,158,11,0.12)" }
            : { label: "UNAVAILABLE", color: "#94a3b8", bg: "rgba(100,116,139,0.16)" };

        return (
          <div
            key={src.id}
            style={{
              padding: "9px 10px",
              borderRadius: "4px",
              border: "1px solid var(--border-subtle)",
              backgroundColor: "var(--bg-surface)",
            }}
          >
            <div
              style={{
                display: "flex",
                alignItems: "flex-start",
                justifyContent: "space-between",
                gap: "8px",
                marginBottom: "4px",
              }}
            >
              <div
                style={{
                  fontSize: "12px",
                  fontWeight: 600,
                  color: "var(--text-primary)",
                }}
              >
                {src.name}
              </div>
              <span
                className="mono"
                style={{
                  fontSize: "9px",
                  padding: "1px 5px",
                  borderRadius: "3px",
                  color: badge.color,
                  backgroundColor: badge.bg,
                  flexShrink: 0,
                }}
              >
                {badge.label}
              </span>
            </div>

            <div
              style={{
                fontSize: "11px",
                color: "var(--text-secondary)",
                marginBottom: "6px",
              }}
            >
              {src.provider}
            </div>

            <dl
              style={{
                margin: 0,
                display: "grid",
                gridTemplateColumns: "82px 1fr",
                rowGap: "3px",
                columnGap: "6px",
                fontSize: "10.5px",
              }}
            >
              <dt style={{ color: "var(--text-muted)" }}>Format</dt>
              <dd style={{ margin: 0, color: "var(--text-secondary)" }}>
                {src.format}
              </dd>
              <dt style={{ color: "var(--text-muted)" }}>Resolution</dt>
              <dd style={{ margin: 0, color: "var(--text-secondary)" }}>
                {src.resolution}
              </dd>
              <dt style={{ color: "var(--text-muted)" }}>Access</dt>
              <dd style={{ margin: 0, color: "var(--text-secondary)" }}>
                {src.accessMethod}
              </dd>
              <dt style={{ color: "var(--text-muted)" }}>License</dt>
              <dd style={{ margin: 0, color: "var(--text-secondary)" }}>
                {src.licensing}
              </dd>
              <dt style={{ color: "var(--text-muted)" }}>Limits</dt>
              <dd style={{ margin: 0, color: "var(--text-secondary)" }}>
                {src.limitations}
              </dd>
            </dl>

            <div
              className="mono"
              style={{
                marginTop: "6px",
                paddingTop: "5px",
                borderTop: "1px solid var(--border-subtle)",
                fontSize: "10px",
                color:
                  effectiveStatus === "connected"
                    ? "#6ee7b7"
                    : "var(--text-muted)",
              }}
            >
              {isOsm
                ? osmError
                  ? `Live Overpass error: ${osmError}`
                  : osmLastUpdated
                  ? `Synced at ${new Date(osmLastUpdated).toLocaleTimeString()}`
                  : "Syncing live Overpass…"
                : src.statusNote}
            </div>
          </div>
        );
      })}
    </div>
  );
}
