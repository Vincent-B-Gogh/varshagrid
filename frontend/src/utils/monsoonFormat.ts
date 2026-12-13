import type {
  MonsoonCitationRole,
  MonsoonDatePrecision,
  MonsoonEvidenceClass,
  MonsoonFootprintConfidenceTier,
  MonsoonFootprintMappingMethod,
  MonsoonFootprintVerificationStatus,
  MonsoonHazardType,
  MonsoonLinkVerificationStatus,
  MonsoonSeverity,
  MonsoonSourceReliabilityTier,
  MonsoonVerificationStatus,
} from "../types/domain.ts";

export interface StatusBadgeSpec {
  label: string;
  color: string;
  backgroundColor: string;
  borderColor: string;
}

export function isSelectionResultCurrent(
  activeSeq: number,
  requestSeq: number,
  aborted: boolean
): boolean {
  return !aborted && activeSeq === requestSeq;
}

export function isSafeExternalUrl(url: string | null | undefined): string | null {
  if (!url) return null;
  const trimmed = url.trim();
  if (!trimmed) return null;
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol === "http:" || parsed.protocol === "https:") {
      return parsed.toString();
    }
    return null;
  } catch {
    return null;
  }
}

export function formatHazardLabel(hazard: MonsoonHazardType): string {
  switch (hazard) {
    case "RIVERINE":
      return "Riverine Flood";
    case "PLUVIAL":
      return "Pluvial Waterlogging";
    case "RESERVOIR_RELEASE":
      return "Reservoir Release";
    case "TIDAL_COASTAL":
      return "Tidal / Coastal";
    case "MULTI_CAUSE":
      return "Multi-Cause Flood";
    case "UNKNOWN":
      return "Hazard Unspecified";
  }
}

export function formatSeverityLabel(severity: MonsoonSeverity | null): string {
  if (!severity) return "Unspecified";
  switch (severity) {
    case "LOW":
      return "Low";
    case "MODERATE":
      return "Moderate";
    case "HIGH":
      return "High";
    case "SEVERE":
      return "Severe";
    case "EXTREME":
      return "Extreme";
    case "UNKNOWN":
      return "Unknown";
  }
}

export function formatDatePrecisionLabel(precision: MonsoonDatePrecision): string {
  switch (precision) {
    case "EXACT_DATE":
      return "Exact Calendar Date";
    case "APPROXIMATE_DATE":
      return "Approximate Date";
    case "DATE_RANGE":
      return "Date Range";
    case "MONTH_YEAR":
      return "Month & Year Only";
    case "YEAR_ONLY":
      return "Year Only";
    case "UNKNOWN":
      return "Unknown Date";
  }
}

export function formatMonsoonDateBounds(
  datePrecision: MonsoonDatePrecision,
  dateLabel: string,
  startDate: string | null,
  endDate: string | null
): string {
  if (datePrecision === "UNKNOWN") {
    return dateLabel || "Date unknown";
  }
  if (startDate && endDate) {
    return startDate === endDate ? startDate : `${startDate} to ${endDate}`;
  }
  if (startDate) return `From ${startDate}`;
  if (endDate) return `Until ${endDate}`;
  return dateLabel;
}

export function formatVerificationBadge(
  status:
    | MonsoonVerificationStatus
    | MonsoonFootprintVerificationStatus
    | MonsoonLinkVerificationStatus
): StatusBadgeSpec {
  switch (status) {
    case "VERIFIED":
      return {
        label: "Verified",
        color: "#34d399",
        backgroundColor: "rgba(16, 185, 129, 0.14)",
        borderColor: "rgba(16, 185, 129, 0.45)",
      };
    case "PARTIALLY_VERIFIED":
      return {
        label: "Partially Verified",
        color: "#38bdf8",
        backgroundColor: "rgba(56, 189, 248, 0.14)",
        borderColor: "rgba(56, 189, 248, 0.45)",
      };
    case "APPROXIMATE_REFERENCE":
      return {
        label: "Approximate Reference",
        color: "#fbbf24",
        backgroundColor: "rgba(245, 158, 11, 0.14)",
        borderColor: "rgba(245, 158, 11, 0.45)",
      };
    case "PENDING_VERIFICATION":
    case "PROPOSED":
      return {
        label: status === "PROPOSED" ? "Proposed Link" : "Pending Verification",
        color: "#fbbf24",
        backgroundColor: "rgba(245, 158, 11, 0.12)",
        borderColor: "rgba(245, 158, 11, 0.35)",
      };
    case "DISPUTED":
      return {
        label: "Disputed",
        color: "#f87171",
        backgroundColor: "rgba(239, 68, 68, 0.14)",
        borderColor: "rgba(239, 68, 68, 0.45)",
      };
    case "SUPERSEDED":
      return {
        label: "Superseded",
        color: "#94a3b8",
        backgroundColor: "rgba(100, 116, 139, 0.18)",
        borderColor: "rgba(100, 116, 139, 0.4)",
      };
    case "REJECTED":
      return {
        label: "Rejected",
        color: "#f87171",
        backgroundColor: "rgba(239, 68, 68, 0.14)",
        borderColor: "rgba(239, 68, 68, 0.45)",
      };
  }
}

export function formatEvidenceClassLabel(evidenceClass: MonsoonEvidenceClass): string {
  switch (evidenceClass) {
    case "HISTORICAL_DOCUMENTED":
      return "Historical Documented";
    case "DIRECT_OBSERVATION":
      return "Direct Observation";
    case "SATELLITE_DERIVED":
      return "Satellite-Derived";
    case "ANALYTICAL_ESTIMATE":
      return "Analytical Estimate";
    case "SIMULATED_DEMO":
      return "Simulated Demo";
  }
}

export function formatSourceReliabilityLabel(
  tier: MonsoonSourceReliabilityTier
): string {
  switch (tier) {
    case "PRIMARY_OFFICIAL":
      return "Primary Official Record";
    case "PEER_REVIEWED_RESEARCH":
      return "Peer-Reviewed Research";
    case "SECONDARY_NEWS_ARCHIVE":
      return "News / Secondary Archive";
    case "COMMUNITY_CROWD":
      return "Community / Crowd Record";
    case "UNASSESSED":
      return "Reliability Unassessed";
  }
}

export function formatCitationRoleLabel(role: MonsoonCitationRole): string {
  switch (role) {
    case "PRIMARY_BASIS":
      return "Primary Basis";
    case "SUPPORTING":
      return "Supporting";
    case "CORROBORATING":
      return "Corroborating";
    case "CONTRADICTING":
      return "Contradicting";
    case "CONTEXT_ONLY":
      return "Context Only";
  }
}

export function formatMappingMethodLabel(
  method: MonsoonFootprintMappingMethod
): string {
  switch (method) {
    case "OFFICIAL_SURVEY":
      return "Official Field Survey";
    case "SAR_SATELLITE":
      return "SAR Satellite Detection";
    case "OPTICAL_SATELLITE":
      return "Optical Satellite";
    case "REPORTED_APPROX_AREA":
      return "Reported Approximate Area";
    case "DIGITIZED_ARCHIVE":
      return "Digitized Archive Map";
    case "SIMULATED_MODEL":
      return "Simulated Model";
  }
}

export function formatConfidenceTierLabel(
  confidence: MonsoonFootprintConfidenceTier
): string {
  switch (confidence) {
    case "HIGH":
      return "High Analytical Confidence";
    case "MODERATE":
      return "Moderate Analytical Confidence";
    case "LOW":
      return "Low Analytical Confidence";
    case "UNKNOWN":
      return "Confidence Unknown";
  }
}
