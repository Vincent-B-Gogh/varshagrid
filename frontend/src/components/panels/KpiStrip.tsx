import type { JurisdictionId } from "../../types/domain";

interface KpiStripProps {
  jurisdiction: JurisdictionId;
  pmcWardCount: number | null;
  pcmcWardCount: number | null;
  riverCount: number | null;
  roadCount: number | null;
  facilityCount: number | null;
  riverineFeatureCount: number;
  pluvialFeatureCount: number;
  osmLoading: boolean;
  osmError: string | null;
  civiceyeOnline: boolean;
  civiceyeTotalCount: number;
  monsoonEventCount: number;
  monsoonVerifiedFootprintCount: number;
  monsoonLoading: boolean;
  monsoonError: string | null;
}

interface KpiCategory {
  label: string;
  value: string;
  detail: string;
  status: "connected" | "local" | "unavailable";
}

export function KpiStrip({
  jurisdiction,
  pmcWardCount,
  pcmcWardCount,
  riverCount,
  roadCount,
  facilityCount,
  riverineFeatureCount,
  pluvialFeatureCount,
  osmLoading,
  osmError,
  civiceyeOnline,
  civiceyeTotalCount,
  monsoonEventCount,
  monsoonVerifiedFootprintCount,
  monsoonLoading,
  monsoonError,
}: KpiStripProps) {
  const adminValue =
    jurisdiction === "PMC"
      ? `${pmcWardCount ?? "—"} PMC Admin Wards`
      : jurisdiction === "PCMC"
      ? `${pcmcWardCount ?? "—"} PCMC Wards`
      : `${(pmcWardCount ?? 0) + (pcmcWardCount ?? 0)} Wards (PMC+PCMC)`;

  const infraStatus: KpiCategory["status"] = osmError
    ? "unavailable"
    : osmLoading && facilityCount === null
    ? "unavailable"
    : "connected";

  const infraValue =
    facilityCount !== null && riverCount !== null && roadCount !== null
      ? `${facilityCount.toLocaleString()} pts · ${roadCount.toLocaleString()} rds`
      : osmLoading
      ? "Syncing OSM…"
      : "Unavailable";

  const monsoonStatus: KpiCategory["status"] = monsoonError
    ? "unavailable"
    : monsoonLoading && monsoonEventCount === 0
    ? "unavailable"
    : monsoonEventCount > 0
    ? "connected"
    : "unavailable";

  const monsoonValue = monsoonError
    ? "Unavailable"
    : monsoonLoading && monsoonEventCount === 0
    ? "Syncing…"
    : `${monsoonEventCount} Documented`;

  const monsoonDetail = monsoonError
    ? "Monsoon Memory API unreachable"
    : monsoonLoading && monsoonEventCount === 0
    ? "Querying Monsoon Memory API…"
    : monsoonEventCount === 0
    ? "No Pune historical events stored"
    : `${monsoonVerifiedFootprintCount} with verified footprint`;

  const localPolyTotal = riverineFeatureCount + pluvialFeatureCount;

  const categories: KpiCategory[] = [
    {
      label: "Administrative Coverage",
      value: adminValue,
      detail: "Verified DataMeet GeoJSON",
      status:
        pmcWardCount !== null || pcmcWardCount !== null
          ? "connected"
          : "unavailable",
    },
    {
      label: "Infrastructure Layers",
      value: infraValue,
      detail: osmError
        ? "OSM Overpass unreachable"
        : `${riverCount ?? "—"} rivers/canals · OSM ODbL`,
      status: infraStatus,
    },
    {
      label: "Monsoon Memory",
      value: monsoonValue,
      detail: monsoonDetail,
      status: monsoonStatus,
    },
    {
      label: "Satellite Acquisitions",
      value:
        localPolyTotal > 0 ? `${localPolyTotal} Local Polygons` : "Unavailable",
      detail:
        localPolyTotal > 0
          ? `User GeoJSON (${riverineFeatureCount} riv · ${pluvialFeatureCount} plv)`
          : "Bhuvan / Bhoonidhi / S1 disconnected",
      status: localPolyTotal > 0 ? "local" : "unavailable",
    },
    {
      label: "CivicEye & Telemetry",
      value: civiceyeOnline
        ? `${civiceyeTotalCount} CivicEye Report${civiceyeTotalCount === 1 ? "" : "s"}`
        : "Offline",
      detail: civiceyeOnline
        ? "SQLite MVP live · IMD/CWC offline"
        : "CivicEye API, IMD AWS & CWC offline",
      status: civiceyeOnline ? "connected" : "unavailable",
    },
  ];

  return (
    <section aria-label="Operational readiness summary" className="ue-kpi-grid">
      {categories.map((cat, idx) => (
        <div
          key={cat.label}
          style={{
            padding: "6px 12px",
            borderRight:
              idx < categories.length - 1
                ? "1px solid var(--border-subtle)"
                : "none",
            minWidth: 0,
          }}
        >
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              gap: "6px",
              fontSize: "10px",
              fontWeight: 600,
              color: "var(--text-muted)",
              textTransform: "uppercase",
              letterSpacing: "0.05em",
            }}
          >
            <span
              style={{
                overflow: "hidden",
                textOverflow: "ellipsis",
                whiteSpace: "nowrap",
              }}
            >
              {cat.label}
            </span>
            <span
              aria-hidden="true"
              style={{
                width: "6px",
                height: "6px",
                borderRadius: "50%",
                flexShrink: 0,
                backgroundColor:
                  cat.status === "connected"
                    ? "var(--status-ok)"
                    : cat.status === "local"
                    ? "var(--accent-primary)"
                    : "var(--status-unavailable)",
              }}
            />
          </div>

          <div
            className="mono"
            style={{
              fontSize: "13px",
              fontWeight: 600,
              color:
                cat.status === "unavailable"
                  ? "var(--text-secondary)"
                  : "var(--text-primary)",
              marginTop: "2px",
              whiteSpace: "nowrap",
              overflow: "hidden",
              textOverflow: "ellipsis",
            }}
          >
            {cat.value}
          </div>

          <div
            style={{
              fontSize: "10.5px",
              color: "var(--text-muted)",
              whiteSpace: "nowrap",
              overflow: "hidden",
              textOverflow: "ellipsis",
            }}
          >
            {cat.detail}
          </div>
        </div>
      ))}
    </section>
  );
}
