import { CloudRain, Plus, Waves } from "lucide-react";
import { JURISDICTION_VIEWS } from "../../config/mapConfig";
import type { HazardFilter, JurisdictionId } from "../../types/domain";

interface TopBarProps {
  jurisdiction: JurisdictionId;
  onChangeJurisdiction: (id: JurisdictionId) => void;
  hazardFilter: HazardFilter;
  onChangeHazardFilter: (filter: HazardFilter) => void;
  activeModuleLabel: string;
  civiceyeOnline: boolean;
  onOpenReportIssue: () => void;
}

const JURISDICTIONS: JurisdictionId[] = ["PMC", "PCMC", "ALL"];

export function TopBar({
  jurisdiction,
  onChangeJurisdiction,
  hazardFilter,
  onChangeHazardFilter,
  activeModuleLabel,
  civiceyeOnline,
  onOpenReportIssue,
}: TopBarProps) {
  return (
    <header
      style={{
        height: "44px",
        flexShrink: 0,
        backgroundColor: "var(--bg-surface)",
        borderBottom: "1px solid var(--border-subtle)",
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        padding: "0 12px",
        gap: "12px",
      }}
    >
      {/* Hierarchy Left: Breadcrumb + Module Name */}
      <div style={{ display: "flex", alignItems: "center", gap: "10px", minWidth: 0 }}>
        <nav
          aria-label="Geographic hierarchy"
          style={{
            display: "flex",
            alignItems: "center",
            gap: "6px",
            fontSize: "12px",
            color: "var(--text-muted)",
            whiteSpace: "nowrap",
          }}
        >
          <span>India</span>
          <span>/</span>
          <span>Maharashtra</span>
          <span>/</span>
          <span>Pune</span>
          <span>/</span>
          <span
            style={{
              color:
                jurisdiction === "PCMC"
                  ? "var(--accent-pcmc)"
                  : "var(--accent-pmc)",
              fontWeight: 600,
            }}
          >
            {JURISDICTION_VIEWS[jurisdiction].label}
          </span>
        </nav>

        <span
          className="ue-hide-sm"
          style={{
            fontSize: "11.5px",
            color: "var(--text-secondary)",
            borderLeft: "1px solid var(--border-subtle)",
            paddingLeft: "10px",
            whiteSpace: "nowrap",
            overflow: "hidden",
            textOverflow: "ellipsis",
          }}
        >
          {activeModuleLabel}
        </span>
      </div>

      {/* Controls Center/Right */}
      <div style={{ display: "flex", alignItems: "center", gap: "8px", flexShrink: 0 }}>
        {/* Municipal Jurisdiction */}
        <div
          role="group"
          aria-label="Municipal jurisdiction selector"
          style={{
            display: "inline-flex",
            border: "1px solid var(--border-strong)",
            borderRadius: "4px",
            overflow: "hidden",
            backgroundColor: "var(--bg-panel)",
          }}
        >
          {JURISDICTIONS.map((id) => {
            const selected = jurisdiction === id;
            const activeColor =
              id === "PCMC" ? "var(--accent-pcmc)" : "var(--accent-pmc)";
            return (
              <button
                key={id}
                type="button"
                onClick={() => onChangeJurisdiction(id)}
                title={JURISDICTION_VIEWS[id].fullName}
                style={{
                  padding: "3px 8px",
                  fontSize: "11px",
                  fontWeight: selected ? 600 : 500,
                  border: "none",
                  borderRight:
                    id !== "ALL" ? "1px solid var(--border-subtle)" : "none",
                  backgroundColor: selected
                    ? id === "PCMC"
                      ? "rgba(45, 212, 191, 0.14)"
                      : "rgba(56, 189, 248, 0.14)"
                    : "transparent",
                  color: selected ? activeColor : "var(--text-secondary)",
                  cursor: "pointer",
                }}
              >
                {JURISDICTION_VIEWS[id].label}
              </button>
            );
          })}
        </div>

        {/* Separate Hazard Filter */}
        <div
          role="group"
          aria-label="Hazard type filter"
          className="ue-hide-sm"
          style={{
            display: "inline-flex",
            alignItems: "center",
            border: "1px solid var(--border-strong)",
            borderRadius: "4px",
            overflow: "hidden",
            backgroundColor: "var(--bg-panel)",
          }}
        >
          <button
            type="button"
            onClick={() => onChangeHazardFilter("all")}
            style={{
              padding: "3px 8px",
              fontSize: "11px",
              fontWeight: hazardFilter === "all" ? 600 : 500,
              border: "none",
              borderRight: "1px solid var(--border-subtle)",
              backgroundColor:
                hazardFilter === "all" ? "var(--bg-elevated)" : "transparent",
              color:
                hazardFilter === "all"
                  ? "var(--text-primary)"
                  : "var(--text-secondary)",
              cursor: "pointer",
            }}
          >
            All
          </button>
          <button
            type="button"
            onClick={() => onChangeHazardFilter("riverine")}
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "4px",
              padding: "3px 8px",
              fontSize: "11px",
              fontWeight: hazardFilter === "riverine" ? 600 : 500,
              border: "none",
              borderRight: "1px solid var(--border-subtle)",
              backgroundColor:
                hazardFilter === "riverine"
                  ? "rgba(2, 132, 199, 0.2)"
                  : "transparent",
              color:
                hazardFilter === "riverine"
                  ? "#7dd3fc"
                  : "var(--text-secondary)",
              cursor: "pointer",
            }}
          >
            <Waves size={11} />
            Riverine
          </button>
          <button
            type="button"
            onClick={() => onChangeHazardFilter("pluvial")}
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "4px",
              padding: "3px 8px",
              fontSize: "11px",
              fontWeight: hazardFilter === "pluvial" ? 600 : 500,
              border: "none",
              backgroundColor:
                hazardFilter === "pluvial"
                  ? "rgba(124, 58, 237, 0.22)"
                  : "transparent",
              color:
                hazardFilter === "pluvial"
                  ? "#ddd6fe"
                  : "var(--text-secondary)",
              cursor: "pointer",
            }}
          >
            <CloudRain size={11} />
            Pluvial
          </button>
        </div>

        {/* CivicEye Primary Action */}
        <button
          type="button"
          onClick={onOpenReportIssue}
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: "4px",
            padding: "4px 9px",
            borderRadius: "4px",
            border: "1px solid rgba(56, 189, 248, 0.45)",
            backgroundColor: "rgba(56, 189, 248, 0.14)",
            color: "var(--accent-primary)",
            fontSize: "11px",
            fontWeight: 600,
            cursor: "pointer",
            whiteSpace: "nowrap",
          }}
        >
          <Plus size={12} />
          Report Issue
        </button>

        {/* Quiet status indicator */}
        <div
          className="mono ue-hide-sm"
          title={
            civiceyeOnline
              ? "CivicEye local SQLite API connected. FloodVision, IMD AWS, NWDP SCADA & CWC remain offline."
              : "CivicEye local API, FloodVision, IMD AWS, NWDP SCADA & CWC are offline."
          }
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: "6px",
            padding: "3px 8px",
            borderRadius: "4px",
            border: "1px solid var(--border-subtle)",
            backgroundColor: "var(--bg-panel)",
            color: "var(--text-secondary)",
            fontSize: "10.5px",
            whiteSpace: "nowrap",
          }}
        >
          <span
            style={{
              width: "6px",
              height: "6px",
              borderRadius: "50%",
              backgroundColor: civiceyeOnline
                ? "var(--status-ok)"
                : "var(--status-warn)",
              opacity: 0.9,
            }}
          />
          <span>{civiceyeOnline ? "CivicEye: Live" : "Telemetry: Offline"}</span>
        </div>
      </div>
    </header>
  );
}
