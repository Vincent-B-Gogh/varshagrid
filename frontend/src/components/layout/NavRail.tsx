import {
  Activity,
  ChevronLeft,
  ChevronRight,
  CloudRain,
  Compass,
  FlaskConical,
  History,
  Layers,
  Radio,
  Users,
} from "lucide-react";
import type { ComponentType } from "react";
import { NAV_DESTINATIONS } from "../../config/navigation";
import type { NavDestinationId } from "../../types/domain";

interface NavRailProps {
  activeId: NavDestinationId;
  onSelect: (id: NavDestinationId) => void;
  expanded: boolean;
  onToggleExpanded: () => void;
}

const ICONS: Record<NavDestinationId, ComponentType<{ size?: number }>> = {
  "command-centre": Compass,
  floodvision: Layers,
  "monsoon-memory": History,
  citypulse: Activity,
  "citizen-intelligence": Users,
  responseiq: Radio,
  "scenario-lab": FlaskConical,
};

export function NavRail({
  activeId,
  onSelect,
  expanded,
  onToggleExpanded,
}: NavRailProps) {
  return (
    <aside
      aria-label="Primary navigation"
      style={{
        width: expanded ? "226px" : "56px",
        flexShrink: 0,
        backgroundColor: "var(--bg-surface)",
        borderRight: "1px solid var(--border-subtle)",
        display: "flex",
        flexDirection: "column",
        justifyContent: "space-between",
        padding: expanded ? "10px 10px" : "10px 7px",
        userSelect: "none",
        transition: "width 160ms ease",
      }}
    >
      <div>
        {/* Brand lockup + collapse toggle */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: expanded ? "space-between" : "center",
            gap: "8px",
            padding: expanded ? "2px 4px 12px" : "2px 0 12px",
            borderBottom: "1px solid var(--border-subtle)",
            marginBottom: "10px",
          }}
        >
          {expanded ? (
            <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
              <div
                style={{
                  width: "28px",
                  height: "28px",
                  borderRadius: "4px",
                  backgroundColor: "rgba(56, 189, 248, 0.12)",
                  border: "1px solid rgba(56, 189, 248, 0.35)",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  color: "var(--accent-primary)",
                  flexShrink: 0,
                }}
              >
                <CloudRain size={15} />
              </div>
              <div style={{ whiteSpace: "nowrap" }}>
                <div
                  style={{
                    fontWeight: 650,
                    fontSize: "12.5px",
                    letterSpacing: "0.03em",
                    color: "var(--text-primary)",
                  }}
                >
                  VARSHAGRID
                </div>
                <div
                  className="mono"
                  style={{ fontSize: "9.5px", color: "var(--text-muted)" }}
                >
                  CIVIC FLOOD OPS · IN
                </div>
              </div>
            </div>
          ) : (
            <button
              type="button"
              onClick={onToggleExpanded}
              title="Expand navigation rail"
              aria-label="Expand navigation rail"
              style={{
                width: "34px",
                height: "34px",
                borderRadius: "4px",
                backgroundColor: "rgba(56, 189, 248, 0.1)",
                border: "1px solid rgba(56, 189, 248, 0.3)",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                color: "var(--accent-primary)",
                cursor: "pointer",
              }}
            >
              <CloudRain size={16} />
            </button>
          )}

          {expanded && (
            <button
              type="button"
              onClick={onToggleExpanded}
              title="Collapse navigation rail"
              aria-label="Collapse navigation rail"
              style={{
                width: "24px",
                height: "24px",
                borderRadius: "4px",
                border: "1px solid var(--border-subtle)",
                backgroundColor: "var(--bg-panel)",
                color: "var(--text-secondary)",
                display: "inline-flex",
                alignItems: "center",
                justifyContent: "center",
                cursor: "pointer",
                flexShrink: 0,
              }}
            >
              <ChevronLeft size={14} />
            </button>
          )}
        </div>

        {expanded && (
          <div
            style={{
              fontSize: "10px",
              fontWeight: 600,
              letterSpacing: "0.08em",
              textTransform: "uppercase",
              color: "var(--text-muted)",
              padding: "2px 6px 6px",
            }}
          >
            Platform Modules
          </div>
        )}

        <nav style={{ display: "flex", flexDirection: "column", gap: "4px" }}>
          {NAV_DESTINATIONS.map((item) => {
            const Icon = ICONS[item.id];
            const isActive = activeId === item.id;
            const isPlanned = item.status === "planned";

            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelect(item.id)}
                title={
                  isPlanned
                    ? `${item.label} (Planned) — ${item.description}`
                    : `${item.label} — ${item.description}`
                }
                style={{
                  position: "relative",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: expanded ? "space-between" : "center",
                  width: "100%",
                  height: expanded ? "34px" : "36px",
                  padding: expanded ? "0 8px" : "0",
                  borderRadius: "4px",
                  border: isActive
                    ? "1px solid rgba(56, 189, 248, 0.35)"
                    : "1px solid transparent",
                  backgroundColor: isActive
                    ? "rgba(56, 189, 248, 0.1)"
                    : "transparent",
                  color: isActive
                    ? "var(--text-primary)"
                    : isPlanned
                    ? "var(--text-secondary)"
                    : "var(--text-primary)",
                  cursor: "pointer",
                  textAlign: "left",
                  fontSize: "12px",
                  fontWeight: isActive ? 600 : 500,
                }}
                onMouseEnter={(e) => {
                  if (!isActive) {
                    e.currentTarget.style.backgroundColor = "var(--bg-hover)";
                  }
                }}
                onMouseLeave={(e) => {
                  if (!isActive) {
                    e.currentTarget.style.backgroundColor = "transparent";
                  }
                }}
              >
                <span
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: "9px",
                    whiteSpace: "nowrap",
                  }}
                >
                  <span
                    style={{
                      color: isActive
                        ? "var(--accent-primary)"
                        : isPlanned
                        ? "var(--text-muted)"
                        : "var(--text-secondary)",
                      display: "inline-flex",
                      flexShrink: 0,
                    }}
                  >
                    <Icon size={16} />
                  </span>
                  {expanded && <span>{item.label}</span>}
                </span>

                {expanded && isPlanned && (
                  <span
                    className="mono"
                    style={{
                      fontSize: "8.5px",
                      padding: "1px 4px",
                      borderRadius: "3px",
                      border: "1px solid var(--border-subtle)",
                      color: "var(--text-muted)",
                      flexShrink: 0,
                    }}
                  >
                    PLAN
                  </span>
                )}

                {!expanded && isPlanned && (
                  <span
                    aria-hidden="true"
                    style={{
                      position: "absolute",
                      top: "6px",
                      right: "6px",
                      width: "4px",
                      height: "4px",
                      borderRadius: "50%",
                      backgroundColor: "var(--text-muted)",
                    }}
                  />
                )}
              </button>
            );
          })}
        </nav>
      </div>

      {/* Bottom control */}
      <div
        style={{
          borderTop: "1px solid var(--border-subtle)",
          paddingTop: "8px",
          display: "flex",
          flexDirection: "column",
          alignItems: expanded ? "stretch" : "center",
          gap: "6px",
        }}
      >
        {!expanded ? (
          <button
            type="button"
            onClick={onToggleExpanded}
            title="Expand module labels"
            aria-label="Expand module labels"
            style={{
              width: "34px",
              height: "28px",
              borderRadius: "4px",
              border: "1px solid var(--border-subtle)",
              backgroundColor: "var(--bg-panel)",
              color: "var(--text-secondary)",
              display: "inline-flex",
              alignItems: "center",
              justifyContent: "center",
              cursor: "pointer",
            }}
          >
            <ChevronRight size={14} />
          </button>
        ) : (
          <div style={{ fontSize: "10.5px", color: "var(--text-muted)", lineHeight: 1.4 }}>
            <div style={{ color: "var(--text-secondary)", fontWeight: 500 }}>
              Pune Pilot (PMC / PCMC)
            </div>
            <div>See the water. Understand the impact.</div>
          </div>
        )}
      </div>
    </aside>
  );
}
