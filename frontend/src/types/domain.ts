import type { Feature, FeatureCollection, MultiPolygon, Polygon } from "geojson";

export type JurisdictionId = "PMC" | "PCMC" | "ALL";

export type HazardFilter = "all" | "riverine" | "pluvial";

export type HazardType = "riverine" | "pluvial";

export type DetectionConfidence = "verified" | "inferred" | "uncertain";

export type SourceAvailability =
  | "connected"
  | "partial"
  | "unavailable"
  | "user-loaded";

export type NavDestinationId =
  | "command-centre"
  | "floodvision"
  | "monsoon-memory"
  | "citypulse"
  | "citizen-intelligence"
  | "responseiq"
  | "scenario-lab";

export interface NavDestination {
  id: NavDestinationId;
  label: string;
  shortLabel: string;
  status: "active" | "planned";
  description: string;
  plannedCapabilities: string[];
}

export interface IndianDataSourceSpec {
  id: string;
  name: string;
  provider: string;
  role: string;
  format: string;
  geographicCoverage: string;
  temporalCoverage: string;
  resolution: string;
  accessMethod: string;
  licensing: string;
  limitations: string;
  integrationStatus: SourceAvailability;
  statusNote: string;
}

export interface FloodFeatureProperties {
  hazardType: HazardType;
  confidence: DetectionConfidence;
  sourceLabel: string;
  acquisitionDate?: string;
  areaKm2?: number;
  notes?: string;
}

/* ---- CivicEye Citizen Reporting & Authority Management Types ---- */

export type IssueCategory =
  | "pothole_road_damage"
  | "blocked_stormwater_drain"
  | "waterlogging"
  | "garbage_accumulation"
  | "broken_streetlight"
  | "water_supply"
  | "fallen_tree"
  | "other_civic_hazard";

export type IssueSeverity = "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";

export type ComplaintStatus =
  | "SUBMITTED"
  | "UNDER_REVIEW"
  | "VERIFIED"
  | "ASSIGNED"
  | "IN_PROGRESS"
  | "RESOLVED"
  | "REJECTED";

export interface StatusHistoryEntry {
  id: number;
  from_status: ComplaintStatus | null;
  to_status: ComplaintStatus;
  assigned_to: string | null;
  note: string | null;
  changed_at: string;
}

export interface ComplaintSummary {
  id: number;
  reference_code: string;
  category: IssueCategory;
  description: string;
  severity: IssueSeverity;
  status: ComplaintStatus;
  latitude: number;
  longitude: number;
  jurisdiction: string;
  ward_name: string | null;
  assigned_to: string | null;
  attachment_ref: string | null;
  attachment_url: string | null;
  submitted_at: string;
  updated_at: string;
}

export interface ComplaintDetail extends ComplaintSummary {
  status_history: StatusHistoryEntry[];
  allowed_next_statuses: ComplaintStatus[];
}

export interface ComplaintListResponse {
  items: ComplaintSummary[];
  total: number;
  status_counts: Record<ComplaintStatus, number>;
}

export interface ComplaintFilters {
  search: string;
  category: IssueCategory | "";
  severity: IssueSeverity | "";
  status: ComplaintStatus | "";
  jurisdiction: string;
}

export interface CreateComplaintInput {
  category: IssueCategory;
  description: string;
  severity: IssueSeverity;
  latitude: number;
  longitude: number;
  photo?: File | null;
}

export interface UpdateComplaintStatusInput {
  status: ComplaintStatus;
  assigned_to?: string | null;
  note?: string | null;
}

/* ---- Monsoon Memory Historical Event & Provenance Types ---- */

export type MonsoonHazardType =
  | "RIVERINE"
  | "PLUVIAL"
  | "RESERVOIR_RELEASE"
  | "TIDAL_COASTAL"
  | "MULTI_CAUSE"
  | "UNKNOWN";

export type MonsoonDatePrecision =
  | "EXACT_DATE"
  | "APPROXIMATE_DATE"
  | "DATE_RANGE"
  | "MONTH_YEAR"
  | "YEAR_ONLY"
  | "UNKNOWN";

export type MonsoonVerificationStatus =
  | "PENDING_VERIFICATION"
  | "PARTIALLY_VERIFIED"
  | "VERIFIED"
  | "DISPUTED"
  | "REJECTED"
  | "SUPERSEDED";

export type MonsoonEvidenceClass =
  | "HISTORICAL_DOCUMENTED"
  | "DIRECT_OBSERVATION"
  | "SATELLITE_DERIVED"
  | "ANALYTICAL_ESTIMATE"
  | "SIMULATED_DEMO";

export type MonsoonSeverity =
  | "LOW"
  | "MODERATE"
  | "HIGH"
  | "SEVERE"
  | "EXTREME"
  | "UNKNOWN";

export type MonsoonSourceReliabilityTier =
  | "PRIMARY_OFFICIAL"
  | "PEER_REVIEWED_RESEARCH"
  | "SECONDARY_NEWS_ARCHIVE"
  | "COMMUNITY_CROWD"
  | "UNASSESSED";

export type MonsoonSourceAccessRestriction =
  | "PUBLIC"
  | "COPYRIGHT_CITATION_ONLY";

export type MonsoonCitationRole =
  | "PRIMARY_BASIS"
  | "SUPPORTING"
  | "CORROBORATING"
  | "CONTRADICTING"
  | "CONTEXT_ONLY";

export type MonsoonLinkVerificationStatus =
  | "PROPOSED"
  | "VERIFIED"
  | "DISPUTED"
  | "REJECTED";

export type MonsoonFootprintMappingMethod =
  | "OFFICIAL_SURVEY"
  | "SAR_SATELLITE"
  | "OPTICAL_SATELLITE"
  | "REPORTED_APPROX_AREA"
  | "DIGITIZED_ARCHIVE"
  | "SIMULATED_MODEL";

export type MonsoonFootprintConfidenceTier =
  | "HIGH"
  | "MODERATE"
  | "LOW"
  | "UNKNOWN";

export type MonsoonFootprintVerificationStatus =
  | "PENDING_VERIFICATION"
  | "VERIFIED"
  | "APPROXIMATE_REFERENCE"
  | "DISPUTED"
  | "REJECTED"
  | "SUPERSEDED";

export interface MonsoonTimelineItem {
  id: number;
  reference_code: string;
  date_precision: MonsoonDatePrecision;
  date_label: string;
  title: string;
  location_label: string;
  hazard_type: MonsoonHazardType;
  authority_code: string;
  event_year: number | null;
  verification_status: MonsoonVerificationStatus;
  evidence_class: MonsoonEvidenceClass;
  has_verified_footprint: boolean;
  provenance_summary: string;
}

export interface MonsoonPublicSource {
  source_code: string;
  title: string;
  publisher: string;
  source_type: string;
  url: string | null;
  document_ref: string | null;
  publication_date: string | null;
  publication_date_precision: MonsoonDatePrecision;
  reliability_tier: MonsoonSourceReliabilityTier;
  access_restriction: MonsoonSourceAccessRestriction;
  copyright_note: string | null;
  citation_role: MonsoonCitationRole;
  page_or_section: string | null;
  evidence_description: string | null;
  link_verification_status: MonsoonLinkVerificationStatus;
}

export interface MonsoonPublicFootprintSummary {
  footprint_code: string;
  title: string;
  mapping_method: MonsoonFootprintMappingMethod;
  evidence_class: MonsoonEvidenceClass;
  confidence_tier: MonsoonFootprintConfidenceTier;
  verification_status: MonsoonFootprintVerificationStatus;
  spatial_accuracy_desc: string | null;
  source_crs_text: string | null;
  geometry_type: "Polygon" | "MultiPolygon";
  area_km2: number | null;
  observation_start_date: string | null;
  observation_end_date: string | null;
}

export interface MonsoonEventDetail {
  id: number;
  reference_code: string;
  title: string;
  summary: string;
  description: string | null;
  hazard_type: MonsoonHazardType;
  severity: MonsoonSeverity | null;
  country_code: string;
  state_name: string;
  city_name: string;
  authority_code: string;
  primary_ward_name: string | null;
  affected_wards: string[];
  locality_text: string | null;
  centroid_lat: number | null;
  centroid_lon: number | null;
  date_precision: MonsoonDatePrecision;
  start_date: string | null;
  end_date: string | null;
  event_year: number | null;
  monsoon_year: number | null;
  date_label: string;
  occurred_at_utc: string | null;
  evidence_class: MonsoonEvidenceClass;
  verification_status: MonsoonVerificationStatus;
  superseded_by_event_id: number | null;
  sources: MonsoonPublicSource[];
  footprints: MonsoonPublicFootprintSummary[];
  footprint_count: number;
  has_verified_footprint: boolean;
  linked_complaints_count: number;
  provenance_summary: string;
  created_at: string;
  updated_at: string;
}

export interface MonsoonFootprintFeatureProperties {
  footprint_code: string;
  title: string;
  mapping_method: MonsoonFootprintMappingMethod;
  evidence_class: MonsoonEvidenceClass;
  confidence_tier: MonsoonFootprintConfidenceTier;
  verification_status: MonsoonFootprintVerificationStatus;
  spatial_accuracy_desc: string | null;
  area_km2: number | null;
  observation_start_date: string | null;
  observation_end_date: string | null;
}

export type MonsoonFootprintFeature = Feature<
  Polygon | MultiPolygon,
  MonsoonFootprintFeatureProperties
> & { id?: string | number };

export type MonsoonFootprintCollection = FeatureCollection<
  Polygon | MultiPolygon,
  MonsoonFootprintFeatureProperties
>;
