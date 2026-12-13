import { ArrowLeft, Construction } from "lucide-react";
import type { NavDestination } from "../../types/domain";

interface PlannedModuleViewProps {
  destination: NavDestination;
  onReturnToCommandCentre: () => void;
}

export function PlannedModuleView({
  destination,
  onReturnToCommandCentre,
}: PlannedModuleViewProps) {
  return (
    <div
      style={{
        flex: 1,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: "24px",
        backgroundColor: "var(--bg-canvas)",
      }}
    >
      <div
        style={{
          maxWidth: "560px",
          width: "100%",
          backgroundColor: "var(--bg-panel)",
          border: "1px solid var(--border-strong)",
          borderRadius: "6px",
          padding: "24px",
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            marginBottom: "14px",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
            <Construction size={18} color="var(--status-warn)" />
            <h2
              style={{
                margin: 0,
                fontSize: "16px",
                fontWeight: 600,
                color: "var(--text-primary)",
              }}
            >
              {destination.label}
            </h2>
          </div>
          <span
            className="mono"
            style={{
              fontSize: "10px",
              padding: "2px 7px",
              borderRadius: "3px",
              border: "1px solid rgba(245, 158, 11, 0.4)",
              backgroundColor: "rgba(245, 158, 11, 0.1)",
              color: "#fbbf24",
            }}
          >
            PLANNED MODULE · NOT IMPLEMENTED
          </span>
        </div>

        <p
          style={{
            margin: "0 0 16px",
            color: "var(--text-secondary)",
            fontSize: "13px",
            lineHeight: 1.55,
          }}
        >
          {destination.description}
        </p>

        <div
          style={{
            borderTop: "1px solid var(--border-subtle)",
            paddingTop: "12px",
            marginBottom: "18px",
          }}
        >
          <div
            style={{
              fontSize: "11px",
              fontWeight: 600,
              textTransform: "uppercase",
              letterSpacing: "0.06em",
              color: "var(--text-muted)",
              marginBottom: "8px",
            }}
          >
            Planned Integration Scope (Pune PMC / PCMC)
          </div>
          <ul
            style={{
              margin: 0,
              paddingLeft: "18px",
              color: "var(--text-secondary)",
              fontSize: "12.5px",
              display: "flex",
              flexDirection: "column",
              gap: "6px",
            }}
          >
            {destination.plannedCapabilities.map((cap) => (
              <li key={cap}>{cap}</li>
            ))}
          </ul>
        </div>

        <button
          type="button"
          onClick={onReturnToCommandCentre}
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: "6px",
            padding: "7px 12px",
            borderRadius: "4px",
            border: "1px solid rgba(56, 189, 248, 0.45)",
            backgroundColor: "rgba(56, 189, 248, 0.12)",
            color: "var(--accent-primary)",
            fontSize: "12px",
            fontWeight: 600,
            cursor: "pointer",
          }}
        >
          <ArrowLeft size={14} />
          Return to Command Centre
        </button>
      </div>
    </div>
  );
}
