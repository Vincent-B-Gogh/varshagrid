import {
  AlertTriangle,
  ChevronDown,
  ChevronUp,
  Clock,
  Layers,
  MapPin,
  RefreshCw,
} from "lucide-react";
import { useState } from "react";
import type { JurisdictionId, MonsoonTimelineItem } from "../../types/domain";
import {
  formatEvidenceClassLabel,
  formatHazardLabel,
  formatVerificationBadge,
} from "../../utils/monsoonFormat";

interface TimelineBarProps {
  items: MonsoonTimelineItem[];
  loading: boolean;
  error: string | null;
  selectedEventRef: string | null;
  onSelectEvent: (referenceCode: string | null) => void;
  onRetry: () => void;
  onFocusJurisdiction?: (id: JurisdictionId) => void;
}

export function TimelineBar({
  items,
  loading,
  error,
  selectedEventRef,
  onSelectEvent,
  onRetry,
  onFocusJurisdiction,
}: TimelineBarProps) {
  const [expanded, setExpanded] = useState(true);

  const selectedItem =
    selectedEventRef !== null
      ? items.find((item) => item.reference_code === selectedEventRef) ?? null
      : null;

  const canFocusAuthority =
    selectedItem?.authority_code === "PMC" ||
    selectedItem?.authority_code === "PCMC";

  return (
    <section
      aria-label="Monsoon Memory historical timeline"
      style={{
        backgroundColor: "var(--bg-surface)",
        borderTop: "1px solid var(--border-subtle)",
        padding: "7px 14px 9px",
        flexShrink: 0,
      }}
    >
      {/* Header Row */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: "10px",
          flexWrap: "wrap",
          marginBottom: expanded ? "7px" : 0,
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: "8px",
            minWidth: 0,
            flexWrap: "wrap",
          }}
        >
          <span
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "5px",
              fontSize: "10.5px",
              fontWeight: 600,
              textTransform: "uppercase",
              letterSpacing: "0.06em",
              color: "var(--text-secondary)",
            }}
          >
            <Clock size={12} color="var(--accent-primary)" />
            Monsoon Memory Timeline
          </span>

          <button
            type="button"
            onClick={() => onSelectEvent(null)}
            aria-pressed={selectedEventRef === null}
            className="mono"
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "4px",
              padding: "2px 7px",
              borderRadius: "3px",
              border:
                selectedEventRef === null
                  ? "1px solid var(--accent-primary)"
                  : "1px solid var(--border-strong)",
              backgroundColor:
                selectedEventRef === null
                  ? "rgba(56, 189, 248, 0.14)"
                  : "var(--bg-panel)",
              color:
                selectedEventRef === null
                  ? "var(--accent-primary)"
                  : "var(--text-secondary)",
              fontSize: "10px",
              fontWeight: 600,
              cursor: "pointer",
            }}
            title="Return to Current Baseline operational layers and clear historical event overlay"
          >
            <Layers size={10} />
            Current Baseline
          </button>

          <span
            className="mono"
            style={{
              fontSize: "10.5px",
              color: selectedItem ? "var(--text-primary)" : "var(--text-muted)",
              whiteSpace: "nowrap",
              overflow: "hidden",
              textOverflow: "ellipsis",
            }}
          >
            {selectedItem
              ? `${selectedItem.date_precision === "UNKNOWN" ? "Date Unknown" : selectedItem.date_label} · ${selectedItem.title}`
              : loading
              ? "Loading Pune Monsoon Memory…"
              : `${items.length} historical event${items.length === 1 ? "" : "s"}`}
          </span>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
          {selectedItem && canFocusAuthority && onFocusJurisdiction && (
            <button
              type="button"
              onClick={() =>
                onFocusJurisdiction(selectedItem.authority_code as JurisdictionId)
              }
              className="mono"
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: "4px",
                padding: "2px 7px",
                borderRadius: "3px",
                border: "1px solid var(--border-strong)",
                backgroundColor: "var(--bg-panel)",
                color: "var(--text-secondary)",
                fontSize: "10px",
                cursor: "pointer",
              }}
              title={`Center map on ${selectedItem.authority_code}`}
            >
              <MapPin size={10} />
              Focus {selectedItem.authority_code}
            </button>
          )}

          <button
            type="button"
            onClick={onRetry}
            disabled={loading}
            className="mono"
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "4px",
              padding: "2px 7px",
              borderRadius: "3px",
              border: "1px solid var(--border-subtle)",
              backgroundColor: "var(--bg-panel)",
              color: "var(--text-secondary)",
              fontSize: "10px",
              cursor: loading ? "wait" : "pointer",
              opacity: loading ? 0.65 : 1,
            }}
            title="Refresh Monsoon Memory timeline"
          >
            <RefreshCw size={10} />
            {loading ? "Syncing…" : "Refresh"}
          </button>

          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            aria-expanded={expanded}
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "3px",
              padding: "2px 7px",
              borderRadius: "3px",
              border: "1px solid var(--border-subtle)",
              backgroundColor: "var(--bg-panel)",
              color: "var(--text-secondary)",
              fontSize: "10px",
              cursor: "pointer",
            }}
          >
            {expanded ? <ChevronDown size={11} /> : <ChevronUp size={11} />}
            {expanded ? "Collapse" : "Show"}
          </button>
        </div>
      </div>

      {/* Expanded Body */}
      {expanded && (
        <>
          {error && (
            <div
              role="alert"
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                gap: "8px",
                padding: "7px 10px",
                marginBottom: items.length > 0 ? "7px" : 0,
                borderRadius: "4px",
                backgroundColor: "rgba(239, 68, 68, 0.1)",
                border: "1px solid rgba(239, 68, 68, 0.4)",
                fontSize: "11px",
                color: "#fca5a5",
              }}
            >
              <span style={{ display: "inline-flex", alignItems: "center", gap: "6px" }}>
                <AlertTriangle size={13} />
                <span>
                  Unable to load Monsoon Memory timeline ({error}). Live CivicEye and
                  base map layers remain active.
                </span>
              </span>
              <button
                type="button"
                onClick={onRetry}
                className="mono"
                style={{
                  padding: "2px 8px",
                  borderRadius: "3px",
                  border: "1px solid rgba(248, 113, 113, 0.55)",
                  backgroundColor: "rgba(239, 68, 68, 0.18)",
                  color: "#fecaca",
                  fontSize: "10px",
                  cursor: "pointer",
                  flexShrink: 0,
                }}
              >
                Retry
              </button>
            </div>
          )}

          {loading && items.length === 0 ? (
            <div
              className="mono"
              style={{
                padding: "10px 12px",
                borderRadius: "4px",
                border: "1px solid var(--border-subtle)",
                backgroundColor: "var(--bg-panel)",
                color: "var(--text-secondary)",
                fontSize: "11px",
              }}
            >
              Loading Pune Monsoon Memory timeline…
            </div>
          ) : !error && items.length === 0 ? (
            <div
              style={{
                padding: "9px 12px",
                borderRadius: "4px",
                border: "1px dashed var(--border-strong)",
                backgroundColor: "var(--bg-panel)",
                color: "var(--text-secondary)",
                fontSize: "11px",
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                gap: "12px",
                flexWrap: "wrap",
              }}
            >
              <span>
                No documented Pune flood events are currently available in Monsoon Memory.
              </span>
              <span className="mono" style={{ fontSize: "10px", color: "var(--text-muted)" }}>
                Current Baseline operational view active · No synthetic events generated
              </span>
            </div>
          ) : items.length > 0 ? (
            <div
              className="ue-timeline-grid"
              style={{
                maxHeight: "196px",
                overflowY: "auto",
                paddingRight: "2px",
              }}
            >
              {items.map((item) => {
                const isSelected = item.reference_code === selectedEventRef;
                const verification = formatVerificationBadge(item.verification_status);
                const isUnknownDate = item.date_precision === "UNKNOWN";

                return (
                  <button
                    key={item.reference_code}
                    type="button"
                    aria-pressed={isSelected}
                    onClick={() => onSelectEvent(item.reference_code)}
                    style={{
                      textAlign: "left",
                      padding: "7px 9px",
                      borderRadius: "4px",
                      border: isSelected
                        ? "1px solid var(--accent-primary)"
                        : "1px solid var(--border-subtle)",
                      backgroundColor: isSelected
                        ? "rgba(56, 189, 248, 0.08)"
                        : "var(--bg-panel)",
                      cursor: "pointer",
                      display: "flex",
                      flexDirection: "column",
                      gap: "3px",
                      minWidth: 0,
                    }}
                  >
                    <div
                      style={{
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "space-between",
                        gap: "6px",
                      }}
                    >
                      <span
                        className="mono"
                        style={{
                          fontSize: "10.5px",
                          fontWeight: 600,
                          color: isUnknownDate
                            ? "#fbbf24"
                            : isSelected
                            ? "var(--accent-primary)"
                            : "var(--text-primary)",
                          whiteSpace: "nowrap",
                          overflow: "hidden",
                          textOverflow: "ellipsis",
                        }}
                        title={
                          isUnknownDate
                            ? "Exact date unknown in source archive"
                            : item.date_label
                        }
                      >
                        {isUnknownDate ? "Date Unknown" : item.date_label}
                      </span>

                      <span
                        className="mono"
                        style={{
                          fontSize: "9px",
                          padding: "0 4px",
                          borderRadius: "3px",
                          border: "1px solid var(--border-strong)",
                          color:
                            item.authority_code === "PCMC"
                              ? "var(--accent-pcmc)"
                              : "var(--accent-pmc)",
                          flexShrink: 0,
                        }}
                      >
                        {item.authority_code}
                      </span>
                    </div>

                    <div
                      style={{
                        fontSize: "11.5px",
                        fontWeight: 600,
                        color: "var(--text-primary)",
                        whiteSpace: "nowrap",
                        overflow: "hidden",
                        textOverflow: "ellipsis",
                      }}
                      title={item.title}
                    >
                      {item.title}
                    </div>

                    <div
                      style={{
                        fontSize: "10px",
                        color: "var(--text-muted)",
                        whiteSpace: "nowrap",
                        overflow: "hidden",
                        textOverflow: "ellipsis",
                      }}
                      title={`${item.location_label} · ${formatHazardLabel(item.hazard_type)}`}
                    >
                      {formatHazardLabel(item.hazard_type)} · {item.location_label || "Pune"}
                    </div>

                    <div
                      style={{
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "space-between",
                        gap: "4px",
                        marginTop: "2px",
                        flexWrap: "wrap",
                      }}
                    >
                      <span
                        className="mono"
                        style={{
                          fontSize: "9px",
                          padding: "1px 5px",
                          borderRadius: "3px",
                          color: verification.color,
                          backgroundColor: verification.backgroundColor,
                          border: `1px solid ${verification.borderColor}`,
                        }}
                      >
                        {verification.label}
                      </span>

                      <span
                        className="mono"
                        style={{
                          fontSize: "9px",
                          color: item.has_verified_footprint
                            ? "#fbbf24"
                            : "var(--text-muted)",
                        }}
                      >
                        {item.has_verified_footprint
                          ? "Verified Footprint"
                          : "No Verified Footprint"}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          ) : null}

          {/* Provenance Strip */}
          <div
            style={{
              marginTop: "6px",
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              gap: "12px",
              flexWrap: "wrap",
              fontSize: "10.5px",
              color: "var(--text-secondary)",
            }}
          >
            <span>
              {selectedItem ? (
                <>
                  <strong style={{ color: "var(--text-primary)" }}>
                    {selectedItem.reference_code}:
                  </strong>{" "}
                  {selectedItem.provenance_summary} (
                  {formatEvidenceClassLabel(selectedItem.evidence_class)})
                </>
              ) : (
                <>
                  <strong style={{ color: "var(--text-primary)" }}>
                    Current Baseline:
                  </strong>{" "}
                  Verified PMC/PCMC wards, live OSM infrastructure, and CivicEye reports
                  active; select a timeline event to inspect historical records and
                  footprints.
                </>
              )}
            </span>
          </div>
        </>
      )}
    </section>
  );
}
