import {
  CalendarClock,
  ChevronRight,
  Database,
  History,
  Info,
  MapPin,
  MessageSquareWarning,
  PanelRightOpen,
  ShieldCheck,
} from "lucide-react";
import type {
  ComplaintFilters,
  ComplaintStatus,
  ComplaintSummary,
  MonsoonEventDetail,
  MonsoonFootprintCollection,
} from "../../types/domain";
import type { InspectedFeature } from "../../types/map";
import { CivicEyePanel } from "../civiceye/CivicEyePanel";
import { MonsoonEventPanel } from "./MonsoonEventPanel";
import { ProvenancePanel } from "./ProvenancePanel";

export type InspectorTabId = "inspector" | "event" | "civiceye" | "provenance";

interface FeatureInspectorProps {
  feature: InspectedFeature | null;
  osmLastUpdated: string | null;
  osmError: string | null;
  open: boolean;
  onToggleOpen: () => void;
  activeTab: InspectorTabId;
  onChangeTab: (tab: InspectorTabId) => void;
  selectedEventRef: string | null;
  eventDetail: MonsoonEventDetail | null;
  eventDetailLoading: boolean;
  eventDetailError: string | null;
  eventFootprints: MonsoonFootprintCollection | null;
  footprintsLoading: boolean;
  footprintsError: string | null;
  onRetrySelectedEvent: () => void;
  onClearSelectedEvent: () => void;
  complaints: ComplaintSummary[];
  statusCounts: Record<ComplaintStatus, number>;
  civiceyeOnline: boolean;
  civiceyeLoading: boolean;
  civiceyeError: string | null;
  selectedComplaintId: number | null;
  onSelectComplaint: (complaint: ComplaintSummary | null) => void;
  onFocusComplaint: (complaint: ComplaintSummary) => void;
  onOpenReportForm: () => void;
  onRefreshQueue: (filters?: Partial<ComplaintFilters>) => Promise<void>;
}

export function FeatureInspector({
  feature,
  osmLastUpdated,
  osmError,
  open,
  onToggleOpen,
  activeTab,
  onChangeTab,
  selectedEventRef,
  eventDetail,
  eventDetailLoading,
  eventDetailError,
  eventFootprints,
  footprintsLoading,
  footprintsError,
  onRetrySelectedEvent,
  onClearSelectedEvent,
  complaints,
  statusCounts,
  civiceyeOnline,
  civiceyeLoading,
  civiceyeError,
  selectedComplaintId,
  onSelectComplaint,
  onFocusComplaint,
  onOpenReportForm,
  onRefreshQueue,
}: FeatureInspectorProps) {
  if (!open) {
    return (
      <div
        style={{
          width: "38px",
          flexShrink: 0,
          backgroundColor: "var(--bg-surface)",
          borderLeft: "1px solid var(--border-subtle)",
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          paddingTop: "10px",
          gap: "10px",
        }}
      >
        <button
          type="button"
          onClick={onToggleOpen}
          title="Open Inspector & CivicEye Panel"
          aria-label="Open Inspector & CivicEye Panel"
          style={{
            width: "26px",
            height: "26px",
            borderRadius: "4px",
            border: "1px solid var(--border-strong)",
            backgroundColor: "var(--bg-panel)",
            color: "var(--text-primary)",
            display: "inline-flex",
            alignItems: "center",
            justifyContent: "center",
            cursor: "pointer",
          }}
        >
          <PanelRightOpen size={14} />
        </button>
        <div
          className="mono"
          style={{
            writingMode: "vertical-rl",
            transform: "rotate(180deg)",
            fontSize: "10px",
            letterSpacing: "0.08em",
            color: "var(--text-muted)",
            textTransform: "uppercase",
          }}
        >
          Inspector
        </div>
      </div>
    );
  }

  const isWard =
    feature?.layerId === "wards-pmc" || feature?.layerId === "wards-pcmc";
  const openComplaintsCount =
    complaints.filter(
      (c) => c.status !== "RESOLVED" && c.status !== "REJECTED"
    ).length;

  return (
    <aside
      aria-label="Contextual inspector, CivicEye queue, and provenance"
      style={{
        width: "320px",
        flexShrink: 0,
        backgroundColor: "var(--bg-panel)",
        borderLeft: "1px solid var(--border-subtle)",
        display: "flex",
        flexDirection: "column",
        minHeight: 0,
      }}
    >
      {/* Tabs + Collapse */}
      <div
        style={{
          display: "flex",
          alignItems: "stretch",
          borderBottom: "1px solid var(--border-subtle)",
          backgroundColor: "var(--bg-surface)",
          flexShrink: 0,
        }}
      >
        <button
          type="button"
          onClick={() => onChangeTab("inspector")}
          style={{
            flex: 1,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: "4px",
            padding: "8px 4px",
            border: "none",
            borderBottom:
              activeTab === "inspector"
                ? "2px solid var(--accent-primary)"
                : "2px solid transparent",
            backgroundColor: "transparent",
            color:
              activeTab === "inspector"
                ? "var(--text-primary)"
                : "var(--text-secondary)",
            fontSize: "11px",
            fontWeight: 600,
            cursor: "pointer",
          }}
        >
          <MapPin size={12} />
          Inspector
        </button>
        <button
          type="button"
          onClick={() => onChangeTab("event")}
          style={{
            flex: 1,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: "4px",
            padding: "8px 4px",
            border: "none",
            borderBottom:
              activeTab === "event"
                ? "2px solid var(--accent-primary)"
                : "2px solid transparent",
            backgroundColor: "transparent",
            color:
              activeTab === "event"
                ? "var(--text-primary)"
                : "var(--text-secondary)",
            fontSize: "11px",
            fontWeight: 600,
            cursor: "pointer",
          }}
        >
          <CalendarClock size={12} />
          Event
          {selectedEventRef && (
            <span
              aria-hidden="true"
              style={{
                width: "6px",
                height: "6px",
                borderRadius: "50%",
                backgroundColor: "#fbbf24",
              }}
            />
          )}
        </button>
        <button
          type="button"
          onClick={() => onChangeTab("civiceye")}
          style={{
            flex: 1,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: "4px",
            padding: "8px 4px",
            border: "none",
            borderBottom:
              activeTab === "civiceye"
                ? "2px solid var(--accent-primary)"
                : "2px solid transparent",
            backgroundColor: "transparent",
            color:
              activeTab === "civiceye"
                ? "var(--text-primary)"
                : "var(--text-secondary)",
            fontSize: "11px",
            fontWeight: 600,
            cursor: "pointer",
          }}
        >
          <MessageSquareWarning size={12} />
          CivicEye
          {civiceyeOnline && (
            <span
              className="mono"
              style={{
                fontSize: "9px",
                padding: "0 4px",
                borderRadius: "3px",
                backgroundColor: "rgba(56, 189, 248, 0.14)",
                color: "var(--accent-primary)",
              }}
            >
              {openComplaintsCount}
            </span>
          )}
        </button>
        <button
          type="button"
          onClick={() => onChangeTab("provenance")}
          style={{
            flex: 1,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: "4px",
            padding: "8px 4px",
            border: "none",
            borderBottom:
              activeTab === "provenance"
                ? "2px solid var(--accent-primary)"
                : "2px solid transparent",
            backgroundColor: "transparent",
            color:
              activeTab === "provenance"
                ? "var(--text-primary)"
                : "var(--text-secondary)",
            fontSize: "11px",
            fontWeight: 600,
            cursor: "pointer",
          }}
        >
          <Database size={12} />
          Sources
        </button>
        <button
          type="button"
          onClick={onToggleOpen}
          title="Collapse Panel"
          aria-label="Collapse Panel"
          style={{
            width: "32px",
            border: "none",
            borderLeft: "1px solid var(--border-subtle)",
            backgroundColor: "transparent",
            color: "var(--text-muted)",
            display: "inline-flex",
            alignItems: "center",
            justifyContent: "center",
            cursor: "pointer",
          }}
        >
          <ChevronRight size={14} />
        </button>
      </div>

      <div style={{ flex: 1, overflowY: "auto", padding: "10px" }}>
        {activeTab === "provenance" ? (
          <ProvenancePanel
            osmLastUpdated={osmLastUpdated}
            osmError={osmError}
          />
        ) : activeTab === "event" ? (
          <MonsoonEventPanel
            selectedEventRef={selectedEventRef}
            eventDetail={eventDetail}
            detailLoading={eventDetailLoading}
            detailError={eventDetailError}
            eventFootprints={eventFootprints}
            footprintsLoading={footprintsLoading}
            footprintsError={footprintsError}
            onRetry={onRetrySelectedEvent}
            onClearEvent={onClearSelectedEvent}
          />
        ) : activeTab === "civiceye" ? (
          <CivicEyePanel
            complaints={complaints}
            statusCounts={statusCounts}
            civiceyeOnline={civiceyeOnline}
            loading={civiceyeLoading}
            error={civiceyeError}
            selectedComplaintId={selectedComplaintId}
            onSelectComplaint={onSelectComplaint}
            onFocusComplaint={onFocusComplaint}
            onOpenReportForm={onOpenReportForm}
            onRefreshQueue={onRefreshQueue}
          />
        ) : feature ? (
          <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
            {/* Header Summary */}
            <div
              style={{
                padding: "10px",
                borderRadius: "4px",
                backgroundColor: "var(--bg-surface)",
                border: "1px solid var(--border-strong)",
              }}
            >
              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  gap: "6px",
                  marginBottom: "4px",
                }}
              >
                <span
                  className="mono"
                  style={{
                    fontSize: "9.5px",
                    color: "var(--accent-primary)",
                    textTransform: "uppercase",
                  }}
                >
                  {feature.layerLabel}
                </span>
                <span
                  className="mono"
                  style={{
                    fontSize: "9.5px",
                    padding: "1px 5px",
                    borderRadius: "3px",
                    border: "1px solid var(--border-strong)",
                    color:
                      feature.jurisdiction === "PCMC"
                        ? "var(--accent-pcmc)"
                        : "var(--accent-pmc)",
                  }}
                >
                  {feature.jurisdiction}
                </span>
              </div>

              <h3
                style={{
                  margin: "0 0 2px",
                  fontSize: "13.5px",
                  fontWeight: 600,
                  color: "var(--text-primary)",
                }}
              >
                {feature.title}
              </h3>
              <div style={{ fontSize: "11px", color: "var(--text-secondary)" }}>
                {feature.subtitle}
              </div>
            </div>

            {/* Geometry & Area */}
            <div
              style={{
                padding: "9px 10px",
                borderRadius: "4px",
                backgroundColor: "var(--bg-surface)",
                border: "1px solid var(--border-subtle)",
              }}
            >
              <div
                style={{
                  fontSize: "10px",
                  fontWeight: 600,
                  textTransform: "uppercase",
                  letterSpacing: "0.05em",
                  color: "var(--text-muted)",
                  marginBottom: "6px",
                }}
              >
                Geometry &amp; Location
              </div>
              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: "1fr 1fr",
                  gap: "8px",
                  fontSize: "11.5px",
                }}
              >
                <div>
                  <div style={{ fontSize: "10px", color: "var(--text-muted)" }}>
                    Geometry Type
                  </div>
                  <div className="mono">{feature.geometryType}</div>
                </div>
                {feature.areaKm2 !== undefined && feature.areaKm2 !== null && (
                  <div>
                    <div style={{ fontSize: "10px", color: "var(--text-muted)" }}>
                      Geodesic Area
                    </div>
                    <div className="mono">{feature.areaKm2.toFixed(2)} km²</div>
                  </div>
                )}
                {feature.coordinates && (
                  <div style={{ gridColumn: "1 / -1" }}>
                    <div style={{ fontSize: "10px", color: "var(--text-muted)" }}>
                      {feature.geometryType === "Point"
                        ? "Coordinates"
                        : "Bounding Centroid"}
                    </div>
                    <div className="mono" style={{ fontSize: "11px" }}>
                      {feature.coordinates[1]}°N, {feature.coordinates[0]}°E
                    </div>
                  </div>
                )}
              </div>
            </div>

            {/* Available Infrastructure inside Ward */}
            {isWard && (
              <div
                style={{
                  padding: "9px 10px",
                  borderRadius: "4px",
                  backgroundColor: "var(--bg-surface)",
                  border: "1px solid var(--border-subtle)",
                }}
              >
                <div
                  style={{
                    fontSize: "10px",
                    fontWeight: 600,
                    textTransform: "uppercase",
                    letterSpacing: "0.05em",
                    color: "var(--text-muted)",
                    marginBottom: "6px",
                  }}
                >
                  Available Infrastructure (OSM Live)
                </div>

                {feature.wardFacilities ? (
                  <div
                    style={{
                      display: "grid",
                      gridTemplateColumns: "repeat(3, 1fr)",
                      gap: "6px",
                      marginBottom: "6px",
                    }}
                  >
                    <MiniMetric
                      label="Medical"
                      value={feature.wardFacilities.hospitalsAndClinics}
                    />
                    <MiniMetric
                      label="Schools"
                      value={feature.wardFacilities.schools}
                    />
                    <MiniMetric
                      label="Fire Stn"
                      value={feature.wardFacilities.fireStations}
                    />
                  </div>
                ) : (
                  <div
                    style={{
                      fontSize: "11px",
                      color: "var(--text-muted)",
                      marginBottom: "6px",
                    }}
                  >
                    OSM infrastructure layer unavailable or still syncing.
                  </div>
                )}

                <div style={{ fontSize: "10px", color: "var(--text-muted)", lineHeight: 1.35 }}>
                  Point-in-polygon count over mapped OSM amenities only. PMC
                  stormwater drains &amp; building inventories are unavailable.
                </div>
              </div>
            )}

            {/* Flood History Honesty for Wards */}
            {isWard && (
              <div
                style={{
                  padding: "9px 10px",
                  borderRadius: "4px",
                  backgroundColor: "var(--bg-surface)",
                  border: "1px solid var(--border-subtle)",
                }}
              >
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: "5px",
                    fontSize: "10px",
                    fontWeight: 600,
                    textTransform: "uppercase",
                    letterSpacing: "0.05em",
                    color: "var(--text-muted)",
                    marginBottom: "4px",
                  }}
                >
                  <History size={11} />
                  Flood History
                </div>
                <div style={{ fontSize: "11px", color: "var(--text-secondary)", lineHeight: 1.4 }}>
                  Unavailable — no historical flood footprints or Monsoon Memory
                  indices are connected for this ward.
                </div>
              </div>
            )}

            {/* Hazard & confidence if flood polygon */}
            {feature.hazardType && (
              <div
                style={{
                  padding: "9px 10px",
                  borderRadius: "4px",
                  backgroundColor: "var(--bg-surface)",
                  border: "1px solid var(--border-subtle)",
                }}
              >
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: "6px",
                    fontSize: "11px",
                    fontWeight: 600,
                    color: "var(--text-primary)",
                    marginBottom: "6px",
                  }}
                >
                  <ShieldCheck size={13} color="var(--accent-primary)" />
                  Detection Classification
                </div>
                <div
                  style={{
                    display: "grid",
                    gridTemplateColumns: "1fr 1fr",
                    gap: "6px",
                    fontSize: "11.5px",
                  }}
                >
                  <div>
                    <div style={{ fontSize: "10px", color: "var(--text-muted)" }}>
                      Hazard Type
                    </div>
                    <div style={{ textTransform: "capitalize", fontWeight: 500 }}>
                      {feature.hazardType}
                    </div>
                  </div>
                  <div>
                    <div style={{ fontSize: "10px", color: "var(--text-muted)" }}>
                      Confidence Class
                    </div>
                    <div style={{ textTransform: "capitalize", fontWeight: 500 }}>
                      {feature.confidence}
                    </div>
                  </div>
                </div>
              </div>
            )}

            {/* Raw Feature Properties */}
            <div
              style={{
                padding: "9px 10px",
                borderRadius: "4px",
                backgroundColor: "var(--bg-surface)",
                border: "1px solid var(--border-subtle)",
              }}
            >
              <div
                style={{
                  fontSize: "10px",
                  fontWeight: 600,
                  textTransform: "uppercase",
                  letterSpacing: "0.05em",
                  color: "var(--text-muted)",
                  marginBottom: "6px",
                }}
              >
                Source Attributes
              </div>
              <dl
                style={{
                  margin: 0,
                  display: "grid",
                  gridTemplateColumns: "104px 1fr",
                  rowGap: "4px",
                  columnGap: "8px",
                  fontSize: "11px",
                }}
              >
                {Object.entries(feature.properties)
                  .filter(
                    ([k, v]) =>
                      k !== "wardDisplayName" &&
                      k !== "provider" &&
                      v !== null &&
                      v !== undefined &&
                      v !== ""
                  )
                  .map(([k, v]) => (
                    <div key={k} style={{ display: "contents" }}>
                      <dt
                        className="mono"
                        style={{
                          color: "var(--text-muted)",
                          fontSize: "10px",
                          overflow: "hidden",
                          textOverflow: "ellipsis",
                        }}
                      >
                        {k}
                      </dt>
                      <dd
                        style={{
                          margin: 0,
                          color: "var(--text-secondary)",
                          wordBreak: "break-word",
                        }}
                      >
                        {String(v)}
                      </dd>
                    </div>
                  ))}
              </dl>
            </div>

            {/* Attribution Footer */}
            <div
              style={{
                padding: "8px 10px",
                borderRadius: "4px",
                backgroundColor: "rgba(100, 116, 139, 0.07)",
                border: "1px solid var(--border-subtle)",
                fontSize: "10.5px",
                color: "var(--text-secondary)",
                lineHeight: 1.45,
              }}
            >
              <strong style={{ color: "var(--text-primary)" }}>
                Attribution:
              </strong>{" "}
              {feature.provider}
            </div>
          </div>
        ) : (
          <div
            style={{
              padding: "14px 12px",
              borderRadius: "4px",
              border: "1px dashed var(--border-strong)",
              backgroundColor: "var(--bg-surface)",
              color: "var(--text-secondary)",
              fontSize: "11.5px",
              lineHeight: 1.55,
            }}
          >
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: "6px",
                color: "var(--text-primary)",
                fontWeight: 600,
                marginBottom: "8px",
              }}
            >
              <Info size={14} color="var(--accent-primary)" />
              Feature Inspector Ready
            </div>
            <p style={{ margin: "0 0 8px" }}>
              Select any feature on the Pune map to inspect verified geometry,
              jurisdiction, and source provenance:
            </p>
            <ul
              style={{
                margin: 0,
                paddingLeft: "16px",
                display: "flex",
                flexDirection: "column",
                gap: "4px",
                color: "var(--text-muted)",
                fontSize: "11px",
              }}
            >
              <li>
                <strong style={{ color: "var(--accent-pmc)" }}>PMC</strong> /{" "}
                <strong style={{ color: "var(--accent-pcmc)" }}>PCMC</strong>{" "}
                wards (area &amp; mapped OSM facilities)
              </li>
              <li>Mula-Mutha-Pavana rivers &amp; canal corridors</li>
              <li>Arterial roads, bridges &amp; hospitals/schools</li>
              <li>CivicEye citizen reports (click marker or switch to CivicEye tab)</li>
            </ul>
          </div>
        )}
      </div>
    </aside>
  );
}

function MiniMetric({ label, value }: { label: string; value: number }) {
  return (
    <div
      style={{
        padding: "5px 6px",
        borderRadius: "3px",
        backgroundColor: "var(--bg-panel)",
        border: "1px solid var(--border-subtle)",
      }}
    >
      <div style={{ fontSize: "9.5px", color: "var(--text-muted)" }}>{label}</div>
      <div className="mono" style={{ fontSize: "13px", fontWeight: 600 }}>
        {value}
      </div>
    </div>
  );
}
