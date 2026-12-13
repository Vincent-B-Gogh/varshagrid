import {
  AlertTriangle,
  CalendarClock,
  ExternalLink,
  FileText,
  Layers,
  MapPin,
  RefreshCw,
  ShieldCheck,
  X,
} from "lucide-react";
import type {
  MonsoonEventDetail,
  MonsoonFootprintCollection,
} from "../../types/domain";
import {
  formatCitationRoleLabel,
  formatConfidenceTierLabel,
  formatDatePrecisionLabel,
  formatEvidenceClassLabel,
  formatHazardLabel,
  formatMappingMethodLabel,
  formatMonsoonDateBounds,
  formatSeverityLabel,
  formatSourceReliabilityLabel,
  formatVerificationBadge,
  isSafeExternalUrl,
} from "../../utils/monsoonFormat";

interface MonsoonEventPanelProps {
  selectedEventRef: string | null;
  eventDetail: MonsoonEventDetail | null;
  detailLoading: boolean;
  detailError: string | null;
  eventFootprints: MonsoonFootprintCollection | null;
  footprintsLoading: boolean;
  footprintsError: string | null;
  onRetry: () => void;
  onClearEvent: () => void;
}

function BadgePill({
  label,
  color,
  backgroundColor,
  borderColor,
}: {
  label: string;
  color: string;
  backgroundColor: string;
  borderColor: string;
}) {
  return (
    <span
      className="mono"
      style={{
        display: "inline-flex",
        alignItems: "center",
        fontSize: "9.5px",
        fontWeight: 600,
        padding: "1px 6px",
        borderRadius: "3px",
        color,
        backgroundColor,
        border: `1px solid ${borderColor}`,
      }}
    >
      {label}
    </span>
  );
}

export function MonsoonEventPanel({
  selectedEventRef,
  eventDetail,
  detailLoading,
  detailError,
  eventFootprints,
  footprintsLoading,
  footprintsError,
  onRetry,
  onClearEvent,
}: MonsoonEventPanelProps) {
  if (!selectedEventRef) {
    return (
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
          <CalendarClock size={14} color="var(--accent-primary)" />
          Monsoon Memory Inspector
        </div>
        <p style={{ margin: "0 0 8px" }}>
          Current Baseline operational view is active. Select a documented flood
          event from the Monsoon Memory Timeline below to inspect temporal
          uncertainty, documentary citations, and available inundation footprints.
        </p>
        <div className="mono" style={{ fontSize: "10px", color: "var(--text-muted)" }}>
          Verification status and analytical confidence are reported separately.
        </div>
      </div>
    );
  }

  if (detailLoading && !eventDetail) {
    return (
      <div
        style={{
          padding: "12px",
          borderRadius: "4px",
          border: "1px solid var(--border-subtle)",
          backgroundColor: "var(--bg-surface)",
          color: "var(--text-secondary)",
          fontSize: "11.5px",
        }}
      >
        <div className="mono" style={{ fontWeight: 600, marginBottom: "4px" }}>
          Loading {selectedEventRef}…
        </div>
        <div style={{ fontSize: "11px", color: "var(--text-muted)" }}>
          Fetching event provenance, documentary sources, and GeoJSON footprints.
        </div>
      </div>
    );
  }

  if (detailError && !eventDetail) {
    return (
      <div
        role="alert"
        style={{
          padding: "12px",
          borderRadius: "4px",
          border: "1px solid rgba(239, 68, 68, 0.45)",
          backgroundColor: "rgba(239, 68, 68, 0.08)",
          color: "#fca5a5",
          fontSize: "11.5px",
          display: "flex",
          flexDirection: "column",
          gap: "8px",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "6px", fontWeight: 600 }}>
          <AlertTriangle size={14} />
          Unable to load {selectedEventRef}
        </div>
        <div style={{ fontSize: "11px", color: "#fecaca" }}>{detailError}</div>
        <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
          <button
            type="button"
            onClick={onRetry}
            className="mono"
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "4px",
              padding: "3px 8px",
              borderRadius: "3px",
              border: "1px solid rgba(248, 113, 113, 0.55)",
              backgroundColor: "rgba(239, 68, 68, 0.16)",
              color: "#fecaca",
              fontSize: "10.5px",
              cursor: "pointer",
            }}
          >
            <RefreshCw size={10} />
            Retry
          </button>
          <button
            type="button"
            onClick={onClearEvent}
            className="mono"
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "4px",
              padding: "3px 8px",
              borderRadius: "3px",
              border: "1px solid var(--border-strong)",
              backgroundColor: "var(--bg-panel)",
              color: "var(--text-secondary)",
              fontSize: "10.5px",
              cursor: "pointer",
            }}
          >
            <X size={10} />
            Clear Selection
          </button>
        </div>
      </div>
    );
  }

  if (!eventDetail) return null;

  const eventVerification = formatVerificationBadge(eventDetail.verification_status);
  const renderedFeaturesCount = eventFootprints?.features.length ?? 0;
  const dateBoundsText = formatMonsoonDateBounds(
    eventDetail.date_precision,
    eventDetail.date_label,
    eventDetail.start_date,
    eventDetail.end_date
  );

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
      {/* Event Identity Header */}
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
            marginBottom: "6px",
          }}
        >
          <span
            className="mono"
            style={{
              fontSize: "10px",
              color: "var(--accent-primary)",
              fontWeight: 600,
            }}
          >
            {eventDetail.reference_code} · {eventDetail.authority_code}
          </span>
          <button
            type="button"
            onClick={onClearEvent}
            className="mono"
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "3px",
              padding: "1px 6px",
              borderRadius: "3px",
              border: "1px solid var(--border-strong)",
              backgroundColor: "var(--bg-panel)",
              color: "var(--text-secondary)",
              fontSize: "9.5px",
              cursor: "pointer",
            }}
            title="Clear selected event and return to Current Baseline"
          >
            <X size={10} />
            Clear
          </button>
        </div>

        <h3
          style={{
            margin: "0 0 6px",
            fontSize: "13.5px",
            fontWeight: 600,
            color: "var(--text-primary)",
          }}
        >
          {eventDetail.title}
        </h3>

        <div style={{ display: "flex", flexWrap: "wrap", gap: "5px", marginBottom: "7px" }}>
          <BadgePill {...eventVerification} />
          <BadgePill
            label={formatEvidenceClassLabel(eventDetail.evidence_class)}
            color="#93c5fd"
            backgroundColor="rgba(59, 130, 246, 0.12)"
            borderColor="rgba(59, 130, 246, 0.35)"
          />
          <BadgePill
            label={formatHazardLabel(eventDetail.hazard_type)}
            color="#cbd5e1"
            backgroundColor="rgba(100, 116, 139, 0.14)"
            borderColor="rgba(100, 116, 139, 0.35)"
          />
        </div>

        <p
          style={{
            margin: 0,
            fontSize: "11.5px",
            color: "var(--text-secondary)",
            lineHeight: 1.5,
          }}
        >
          {eventDetail.summary}
        </p>

        {eventDetail.description && (
          <p
            style={{
              margin: "6px 0 0",
              fontSize: "11px",
              color: "var(--text-muted)",
              lineHeight: 1.5,
            }}
          >
            {eventDetail.description}
          </p>
        )}
      </div>

      {/* Temporal Precision & Bounds */}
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
            justifyContent: "space-between",
            gap: "6px",
            marginBottom: "6px",
          }}
        >
          <span
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "5px",
              fontSize: "10px",
              fontWeight: 600,
              textTransform: "uppercase",
              letterSpacing: "0.05em",
              color: "var(--text-muted)",
            }}
          >
            <CalendarClock size={11} />
            Temporal Record
          </span>
          <BadgePill
            label={formatDatePrecisionLabel(eventDetail.date_precision)}
            color={eventDetail.date_precision === "UNKNOWN" ? "#fbbf24" : "#9aa8ba"}
            backgroundColor={
              eventDetail.date_precision === "UNKNOWN"
                ? "rgba(245, 158, 11, 0.12)"
                : "rgba(100, 116, 139, 0.14)"
            }
            borderColor={
              eventDetail.date_precision === "UNKNOWN"
                ? "rgba(245, 158, 11, 0.4)"
                : "rgba(100, 116, 139, 0.35)"
            }
          />
        </div>

        <dl
          style={{
            margin: 0,
            display: "grid",
            gridTemplateColumns: "auto 1fr",
            gap: "4px 10px",
            fontSize: "11px",
          }}
        >
          <dt style={{ color: "var(--text-muted)" }}>Recorded Label</dt>
          <dd className="mono" style={{ margin: 0, color: "var(--text-primary)" }}>
            {eventDetail.date_label}
          </dd>
          <dt style={{ color: "var(--text-muted)" }}>Calendar Bounds</dt>
          <dd className="mono" style={{ margin: 0, color: "var(--text-secondary)" }}>
            {dateBoundsText}
          </dd>
          {eventDetail.monsoon_year !== null && (
            <>
              <dt style={{ color: "var(--text-muted)" }}>Monsoon Season</dt>
              <dd className="mono" style={{ margin: 0, color: "var(--text-secondary)" }}>
                {eventDetail.monsoon_year}
              </dd>
            </>
          )}
        </dl>
      </div>

      {/* Geography & Provenance Overview */}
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
            marginBottom: "6px",
          }}
        >
          <MapPin size={11} />
          Geography &amp; Civic Linkages
        </div>

        <dl
          style={{
            margin: 0,
            display: "grid",
            gridTemplateColumns: "auto 1fr",
            gap: "4px 10px",
            fontSize: "11px",
          }}
        >
          <dt style={{ color: "var(--text-muted)" }}>Jurisdiction</dt>
          <dd style={{ margin: 0, color: "var(--text-primary)" }}>
            {eventDetail.city_name}, {eventDetail.state_name} ({eventDetail.authority_code})
          </dd>
          <dt style={{ color: "var(--text-muted)" }}>Severity</dt>
          <dd style={{ margin: 0, color: "var(--text-secondary)" }}>
            {formatSeverityLabel(eventDetail.severity)}
          </dd>
          {eventDetail.primary_ward_name && (
            <>
              <dt style={{ color: "var(--text-muted)" }}>Primary Ward</dt>
              <dd style={{ margin: 0, color: "var(--text-secondary)" }}>
                {eventDetail.primary_ward_name}
              </dd>
            </>
          )}
          {eventDetail.affected_wards.length > 0 && (
            <>
              <dt style={{ color: "var(--text-muted)" }}>Affected Wards</dt>
              <dd style={{ margin: 0, color: "var(--text-secondary)" }}>
                {eventDetail.affected_wards.join(", ")}
              </dd>
            </>
          )}
          {eventDetail.locality_text && (
            <>
              <dt style={{ color: "var(--text-muted)" }}>Localities</dt>
              <dd style={{ margin: 0, color: "var(--text-secondary)" }}>
                {eventDetail.locality_text}
              </dd>
            </>
          )}
          <dt style={{ color: "var(--text-muted)" }}>Linked CivicEye</dt>
          <dd className="mono" style={{ margin: 0, color: "var(--text-secondary)" }}>
            {eventDetail.linked_complaints_count} report
            {eventDetail.linked_complaints_count === 1 ? "" : "s"}
          </dd>
        </dl>

        <div
          style={{
            marginTop: "7px",
            paddingTop: "7px",
            borderTop: "1px solid var(--border-subtle)",
            fontSize: "10.5px",
            color: "var(--text-secondary)",
          }}
        >
          <strong style={{ color: "var(--text-primary)" }}>Provenance:</strong>{" "}
          {eventDetail.provenance_summary}
        </div>
      </div>

      {/* Flood Footprints Section */}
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
            justifyContent: "space-between",
            gap: "6px",
            marginBottom: "6px",
          }}
        >
          <span
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "5px",
              fontSize: "10px",
              fontWeight: 600,
              textTransform: "uppercase",
              letterSpacing: "0.05em",
              color: "var(--text-muted)",
            }}
          >
            <Layers size={11} />
            Flood Footprints ({eventDetail.footprints.length})
          </span>
          {footprintsLoading && (
            <span className="mono" style={{ fontSize: "9.5px", color: "var(--accent-primary)" }}>
              Loading GeoJSON…
            </span>
          )}
        </div>

        {footprintsError && (
          <div
            role="alert"
            style={{
              padding: "6px 8px",
              marginBottom: "7px",
              borderRadius: "3px",
              backgroundColor: "rgba(239, 68, 68, 0.1)",
              border: "1px solid rgba(239, 68, 68, 0.35)",
              color: "#fca5a5",
              fontSize: "10.5px",
            }}
          >
            Could not load map footprint polygons: {footprintsError}
          </div>
        )}

        {eventDetail.footprints.length === 0 ? (
          <div style={{ fontSize: "11px", color: "var(--text-muted)", lineHeight: 1.45 }}>
            No geographic flood footprint is currently stored for this event. Map
            viewport remains unchanged.
          </div>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: "7px" }}>
            {!footprintsLoading && !footprintsError && (
              <div className="mono" style={{ fontSize: "10px", color: "var(--text-secondary)" }}>
                {renderedFeaturesCount} GeoJSON footprint feature
                {renderedFeaturesCount === 1 ? "" : "s"} active on Pune map
              </div>
            )}
            {eventDetail.footprints.map((fp) => {
              const fpVerification = formatVerificationBadge(fp.verification_status);
              return (
                <div
                  key={fp.footprint_code}
                  style={{
                    padding: "7px 8px",
                    borderRadius: "3px",
                    backgroundColor: "var(--bg-panel)",
                    border: "1px solid var(--border-subtle)",
                    display: "flex",
                    flexDirection: "column",
                    gap: "4px",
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
                    <span style={{ fontSize: "11.5px", fontWeight: 600, color: "var(--text-primary)" }}>
                      {fp.title}
                    </span>
                    <span className="mono" style={{ fontSize: "9.5px", color: "var(--text-muted)" }}>
                      {fp.footprint_code}
                    </span>
                  </div>

                  {/* Confidence and Verification kept explicitly separate */}
                  <div style={{ display: "flex", flexWrap: "wrap", gap: "4px" }}>
                    <BadgePill
                      label={`Verification: ${fpVerification.label}`}
                      color={fpVerification.color}
                      backgroundColor={fpVerification.backgroundColor}
                      borderColor={fpVerification.borderColor}
                    />
                    <BadgePill
                      label={formatConfidenceTierLabel(fp.confidence_tier)}
                      color="#93c5fd"
                      backgroundColor="rgba(59, 130, 246, 0.12)"
                      borderColor="rgba(59, 130, 246, 0.35)"
                    />
                  </div>

                  <div className="mono" style={{ fontSize: "10px", color: "var(--text-secondary)" }}>
                    {formatMappingMethodLabel(fp.mapping_method)} · {fp.geometry_type}
                    {fp.area_km2 !== null ? ` · ${fp.area_km2.toFixed(2)} km²` : ""}
                  </div>

                  {(fp.observation_start_date || fp.observation_end_date) && (
                    <div className="mono" style={{ fontSize: "10px", color: "var(--text-muted)" }}>
                      Observed: {fp.observation_start_date ?? "?"} to{" "}
                      {fp.observation_end_date ?? "?"}
                    </div>
                  )}

                  {fp.spatial_accuracy_desc && (
                    <div style={{ fontSize: "10.5px", color: "var(--text-muted)" }}>
                      {fp.spatial_accuracy_desc}
                    </div>
                  )}

                  {fp.source_crs_text && (
                    <div className="mono" style={{ fontSize: "9.5px", color: "var(--text-muted)" }}>
                      Source CRS: {fp.source_crs_text}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Documentary Sources Section */}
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
            marginBottom: "6px",
          }}
        >
          <FileText size={11} />
          Documentary Evidence ({eventDetail.sources.length})
        </div>

        {eventDetail.sources.length === 0 ? (
          <div style={{ fontSize: "11px", color: "var(--text-muted)" }}>
            No public documentary sources are currently linked to this record.
          </div>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: "7px" }}>
            {eventDetail.sources.map((src) => {
              const linkBadge = formatVerificationBadge(src.link_verification_status);
              const safeUrl = isSafeExternalUrl(src.url);

              return (
                <div
                  key={`${src.source_code}-${src.citation_role}`}
                  style={{
                    padding: "7px 8px",
                    borderRadius: "3px",
                    backgroundColor: "var(--bg-panel)",
                    border: "1px solid var(--border-subtle)",
                    display: "flex",
                    flexDirection: "column",
                    gap: "4px",
                  }}
                >
                  <div
                    style={{
                      display: "flex",
                      alignItems: "flex-start",
                      justifyContent: "space-between",
                      gap: "6px",
                    }}
                  >
                    <span
                      style={{
                        fontSize: "11.5px",
                        fontWeight: 600,
                        color: "var(--text-primary)",
                      }}
                    >
                      {src.title}
                    </span>
                    <span className="mono" style={{ fontSize: "9.5px", color: "var(--text-muted)", flexShrink: 0 }}>
                      {src.source_code}
                    </span>
                  </div>

                  <div style={{ fontSize: "10.5px", color: "var(--text-secondary)" }}>
                    {src.publisher} · {src.source_type}
                  </div>

                  {/* Reliability tier kept distinct from link verification */}
                  <div style={{ display: "flex", flexWrap: "wrap", gap: "4px" }}>
                    <BadgePill
                      label={formatSourceReliabilityLabel(src.reliability_tier)}
                      color="#cbd5e1"
                      backgroundColor="rgba(100, 116, 139, 0.14)"
                      borderColor="rgba(100, 116, 139, 0.35)"
                    />
                    <BadgePill
                      label={`Link: ${linkBadge.label}`}
                      color={linkBadge.color}
                      backgroundColor={linkBadge.backgroundColor}
                      borderColor={linkBadge.borderColor}
                    />
                    <BadgePill
                      label={formatCitationRoleLabel(src.citation_role)}
                      color="#93c5fd"
                      backgroundColor="rgba(59, 130, 246, 0.12)"
                      borderColor="rgba(59, 130, 246, 0.35)"
                    />
                  </div>

                  {src.evidence_description && (
                    <div style={{ fontSize: "10.5px", color: "var(--text-secondary)", lineHeight: 1.45 }}>
                      {src.evidence_description}
                    </div>
                  )}

                  {(src.publication_date || src.document_ref || src.page_or_section) && (
                    <div className="mono" style={{ fontSize: "9.5px", color: "var(--text-muted)" }}>
                      {[
                        src.publication_date ? `Published: ${src.publication_date}` : null,
                        src.document_ref ? `Ref: ${src.document_ref}` : null,
                        src.page_or_section ? `Sec: ${src.page_or_section}` : null,
                      ]
                        .filter(Boolean)
                        .join(" · ")}
                    </div>
                  )}

                  {src.copyright_note && (
                    <div
                      style={{
                        display: "flex",
                        alignItems: "flex-start",
                        gap: "4px",
                        fontSize: "10px",
                        color: "var(--text-muted)",
                      }}
                    >
                      <ShieldCheck size={11} style={{ flexShrink: 0, marginTop: "2px" }} />
                      <span>{src.copyright_note}</span>
                    </div>
                  )}

                  {safeUrl && (
                    <div>
                      <a
                        href={safeUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="mono"
                        style={{
                          display: "inline-flex",
                          alignItems: "center",
                          gap: "4px",
                          fontSize: "10px",
                          color: "var(--accent-primary)",
                          textDecoration: "none",
                        }}
                      >
                        <ExternalLink size={10} />
                        Open Source Record
                      </a>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
