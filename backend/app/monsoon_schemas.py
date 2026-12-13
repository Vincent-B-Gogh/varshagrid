"""Strict Pydantic v2 schemas for Monsoon Memory domain validation & DTOs.

Separates API-safe input/output contracts from SQLAlchemy ORM models, omits
heavy footprint GeoJSON geometry from list/summary schemas, and enforces strict
cross-field provenance, temporal, unit, and spatial validation rules.
"""

from datetime import date, datetime
import json
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .services.monsoon_validation import (
    MonsoonValidationError,
    validate_event_temporal,
    validate_geojson_footprint,
    validate_publication_date,
    validate_simulation_consistency,
    validate_source_url,
    validate_wgs84_pair,
)

HazardTypeLiteral = Literal[
    "RIVERINE",
    "PLUVIAL",
    "RESERVOIR_RELEASE",
    "TIDAL_COASTAL",
    "MULTI_CAUSE",
    "UNKNOWN",
]
EventSeverityLiteral = Literal[
    "LOW", "MODERATE", "HIGH", "SEVERE", "EXTREME", "UNKNOWN"
]
DatePrecisionLiteral = Literal[
    "EXACT_DATE",
    "APPROXIMATE_DATE",
    "DATE_RANGE",
    "MONTH_YEAR",
    "YEAR_ONLY",
    "UNKNOWN",
]
EventEvidenceClassLiteral = Literal[
    "HISTORICAL_DOCUMENTED",
    "DIRECT_OBSERVATION",
    "SATELLITE_DERIVED",
    "ANALYTICAL_ESTIMATE",
    "SIMULATED_DEMO",
]
EventVerificationStatusLiteral = Literal[
    "PENDING_VERIFICATION",
    "PARTIALLY_VERIFIED",
    "VERIFIED",
    "DISPUTED",
    "REJECTED",
    "SUPERSEDED",
]
SourceTypeLiteral = Literal[
    "OFFICIAL_REPORT",
    "HYDROMET_BULLETIN",
    "PEER_REVIEWED_PAPER",
    "NEWS_REPORT",
    "ARCHIVAL_RECORD",
    "SATELLITE_CATALOG",
    "CITIZEN_ARCHIVE",
    "SIMULATED_FIXTURE",
]
ReliabilityTierLiteral = Literal[
    "PRIMARY_OFFICIAL",
    "PEER_REVIEWED_RESEARCH",
    "SECONDARY_NEWS_ARCHIVE",
    "COMMUNITY_CROWD",
    "UNASSESSED",
]
SourceVerificationStatusLiteral = Literal[
    "CATALOGED_UNREVIEWED",
    "ACCESS_VERIFIED",
    "RETRACTED_OR_BROKEN",
    "ARCHIVED",
]
AccessRestrictionLiteral = Literal[
    "PUBLIC", "RESTRICTED_MOU", "COPYRIGHT_CITATION_ONLY", "INTERNAL"
]
CitationRoleLiteral = Literal[
    "PRIMARY_BASIS",
    "SUPPORTING",
    "CORROBORATING",
    "CONTRADICTING",
    "CONTEXT_ONLY",
]
LinkVerificationStatusLiteral = Literal[
    "PROPOSED", "VERIFIED", "DISPUTED", "REJECTED"
]
MappingMethodLiteral = Literal[
    "OFFICIAL_SURVEY",
    "SAR_SATELLITE",
    "OPTICAL_SATELLITE",
    "REPORTED_APPROX_AREA",
    "DIGITIZED_ARCHIVE",
    "SIMULATED_MODEL",
]
FootprintEvidenceClassLiteral = Literal[
    "HISTORICAL_DOCUMENTED",
    "SATELLITE_DERIVED",
    "ANALYTICAL_ESTIMATE",
    "SIMULATED_DEMO",
]
ConfidenceTierLiteral = Literal["HIGH", "MODERATE", "LOW", "UNKNOWN"]
FootprintVerificationStatusLiteral = Literal[
    "PENDING_VERIFICATION",
    "VERIFIED",
    "APPROXIMATE_REFERENCE",
    "DISPUTED",
    "REJECTED",
    "SUPERSEDED",
]
ComplaintLinkBasisLiteral = Literal[
    "MANUAL_CURATED",
    "CITIZEN_REFERENCED",
    "AUTHORITY_TRIAGED",
    "SPATIOTEMPORAL_CANDIDATE",
]


def _strip_required(value: str, field_name: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} must not be blank.")
    return cleaned


def _strip_optional(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


# ---------------------------------------------------------------------------
# Historical Flood Events
# ---------------------------------------------------------------------------


class FloodEventCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reference_code: str | None = Field(default=None, min_length=4, max_length=40)
    title: str = Field(..., min_length=3, max_length=200)
    summary: str = Field(..., min_length=10, max_length=4000)
    description: str | None = Field(default=None, max_length=20000)
    hazard_type: HazardTypeLiteral
    severity: EventSeverityLiteral | None = None

    country_code: str = Field(default="IN", min_length=2, max_length=2)
    state_name: str = Field(..., min_length=2, max_length=80)
    city_name: str = Field(..., min_length=2, max_length=80)
    authority_code: str = Field(..., min_length=2, max_length=32)
    primary_ward_name: str | None = Field(default=None, max_length=120)
    affected_wards: list[str] | None = Field(default=None, max_length=250)
    locality_text: str | None = Field(default=None, max_length=255)
    centroid_lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    centroid_lon: float | None = Field(default=None, ge=-180.0, le=180.0)

    date_precision: DatePrecisionLiteral
    start_date: date | None = None
    end_date: date | None = None
    event_year: int | None = Field(default=None, ge=1800, le=2100)
    monsoon_year: int | None = Field(default=None, ge=1800, le=2100)
    date_label: str = Field(..., min_length=3, max_length=64)
    occurred_at_utc: datetime | None = None

    evidence_class: EventEvidenceClassLiteral
    is_simulated: bool = False
    created_by: str | None = Field(default=None, max_length=120)

    @field_validator("country_code")
    @classmethod
    def _upper_country(cls, v: str) -> str:
        c = v.strip().upper()
        if len(c) != 2 or not c.isalpha():
            raise ValueError("country_code must be a 2-letter ISO code.")
        return c

    @field_validator("authority_code")
    @classmethod
    def _clean_authority(cls, v: str) -> str:
        c = _strip_required(v, "authority_code").upper()
        if "+" in c or "," in c or "/" in c:
            raise ValueError(
                "authority_code must represent a single normalized scope code (avoid concatenated values)."
            )
        return c

    @field_validator("affected_wards")
    @classmethod
    def _clean_wards(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        cleaned = [w.strip() for w in v if w and w.strip()]
        return cleaned

    @model_validator(mode="after")
    def _validate_domain_invariants(self) -> "FloodEventCreateIn":
        self.title = _strip_required(self.title, "title")
        self.summary = _strip_required(self.summary, "summary")
        self.description = _strip_optional(self.description)
        self.state_name = _strip_required(self.state_name, "state_name")
        self.city_name = _strip_required(self.city_name, "city_name")
        self.primary_ward_name = _strip_optional(self.primary_ward_name)
        self.locality_text = _strip_optional(self.locality_text)
        self.created_by = _strip_optional(self.created_by)
        if self.reference_code is not None:
            self.reference_code = _strip_required(self.reference_code, "reference_code").upper()

        try:
            validate_wgs84_pair(
                self.centroid_lat, self.centroid_lon, required=False, label="centroid"
            )
            validate_simulation_consistency(
                evidence_class=self.evidence_class, is_simulated=self.is_simulated
            )
            temporal = validate_event_temporal(
                date_precision=self.date_precision,
                start_date=self.start_date,
                end_date=self.end_date,
                event_year=self.event_year,
                monsoon_year=self.monsoon_year,
                date_label=self.date_label,
                occurred_at_utc=self.occurred_at_utc,
            )
        except MonsoonValidationError as exc:
            raise ValueError(str(exc)) from exc

        self.start_date = temporal.start_date
        self.end_date = temporal.end_date
        self.event_year = temporal.event_year
        self.monsoon_year = temporal.monsoon_year
        self.date_label = temporal.date_label
        self.occurred_at_utc = temporal.occurred_at_utc
        return self


class FloodEventUpdateIn(BaseModel):
    """Correction update payload; cannot alter verification_status or supersede directly."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=3, max_length=200)
    summary: str | None = Field(default=None, min_length=10, max_length=4000)
    description: str | None = Field(default=None, max_length=20000)
    hazard_type: HazardTypeLiteral | None = None
    severity: EventSeverityLiteral | None = None

    primary_ward_name: str | None = Field(default=None, max_length=120)
    affected_wards: list[str] | None = Field(default=None, max_length=250)
    locality_text: str | None = Field(default=None, max_length=255)
    centroid_lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    centroid_lon: float | None = Field(default=None, ge=-180.0, le=180.0)

    date_precision: DatePrecisionLiteral | None = None
    start_date: date | None = None
    end_date: date | None = None
    event_year: int | None = Field(default=None, ge=1800, le=2100)
    monsoon_year: int | None = Field(default=None, ge=1800, le=2100)
    date_label: str | None = Field(default=None, min_length=3, max_length=64)
    occurred_at_utc: datetime | None = None

    evidence_class: EventEvidenceClassLiteral | None = None
    reason: str = Field(..., min_length=3, max_length=500)
    updated_by: str | None = Field(default=None, max_length=120)

    @model_validator(mode="after")
    def _clean_reason(self) -> "FloodEventUpdateIn":
        for req_field in (
            "title",
            "summary",
            "hazard_type",
            "date_precision",
            "date_label",
            "evidence_class",
        ):
            if req_field in self.model_fields_set and getattr(self, req_field) is None:
                raise ValueError(f"{req_field} cannot be set to null.")
        self.reason = _strip_required(self.reason, "reason")
        self.updated_by = _strip_optional(self.updated_by)
        return self


class FloodEventVerificationIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_status: Literal[
        "PENDING_VERIFICATION",
        "PARTIALLY_VERIFIED",
        "VERIFIED",
        "DISPUTED",
        "REJECTED",
    ]
    reason: str = Field(..., min_length=3, max_length=500)
    changed_by: str | None = Field(default=None, max_length=120)

    @model_validator(mode="after")
    def _clean_fields(self) -> "FloodEventVerificationIn":
        self.reason = _strip_required(self.reason, "reason")
        self.changed_by = _strip_optional(self.changed_by)
        return self


class FloodEventSupersedeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    replacement_event_id: int = Field(..., ge=1)
    reason: str = Field(..., min_length=3, max_length=500)
    changed_by: str | None = Field(default=None, max_length=120)

    @model_validator(mode="after")
    def _clean_fields(self) -> "FloodEventSupersedeIn":
        self.reason = _strip_required(self.reason, "reason")
        self.changed_by = _strip_optional(self.changed_by)
        return self


class FloodEventRevisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: int
    revision_number: int
    change_type: str
    changed_fields_json: list[str]
    previous_snapshot_json: dict[str, Any] | None
    new_snapshot_json: dict[str, Any]
    reason: str | None
    changed_by: str | None
    changed_at: datetime


# ---------------------------------------------------------------------------
# Sources & Citations
# ---------------------------------------------------------------------------


class EventSourceCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_code: str | None = Field(default=None, min_length=4, max_length=40)
    title: str = Field(..., min_length=3, max_length=255)
    publisher: str = Field(..., min_length=2, max_length=160)
    source_type: SourceTypeLiteral
    url: str | None = Field(default=None, max_length=512)
    document_ref: str | None = Field(default=None, max_length=160)
    publication_date: date | None = None
    publication_date_precision: DatePrecisionLiteral = "EXACT_DATE"
    retrieved_at: datetime | None = None
    reliability_tier: ReliabilityTierLiteral
    access_restriction: AccessRestrictionLiteral = "PUBLIC"
    copyright_note: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def _validate_source(self) -> "EventSourceCreateIn":
        self.title = _strip_required(self.title, "title")
        self.publisher = _strip_required(self.publisher, "publisher")
        self.document_ref = _strip_optional(self.document_ref)
        self.copyright_note = _strip_optional(self.copyright_note)
        if self.source_code is not None:
            self.source_code = _strip_required(self.source_code, "source_code").upper()

        try:
            self.url = validate_source_url(self.url)
            self.publication_date, self.publication_date_precision = validate_publication_date(
                self.publication_date, self.publication_date_precision
            )
            if self.retrieved_at is not None:
                if self.retrieved_at.tzinfo is None or self.retrieved_at.utcoffset() is None:
                    raise MonsoonValidationError("retrieved_at must be timezone-aware.")
        except MonsoonValidationError as exc:
            raise ValueError(str(exc)) from exc
        return self


class EventSourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source_code: str
    title: str
    publisher: str
    source_type: SourceTypeLiteral
    url: str | None
    document_ref: str | None
    publication_date: date | None
    publication_date_precision: DatePrecisionLiteral
    retrieved_at: datetime | None
    reliability_tier: ReliabilityTierLiteral
    verification_status: SourceVerificationStatusLiteral
    access_restriction: AccessRestrictionLiteral
    copyright_note: str | None
    created_at: datetime
    updated_at: datetime


class EventSourceLinkCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_id: int = Field(..., ge=1)
    citation_role: CitationRoleLiteral = "SUPPORTING"
    page_or_section: str | None = Field(default=None, max_length=120)
    evidence_description: str | None = Field(default=None, max_length=4000)
    created_by: str | None = Field(default=None, max_length=120)

    @model_validator(mode="after")
    def _clean(self) -> "EventSourceLinkCreateIn":
        self.page_or_section = _strip_optional(self.page_or_section)
        self.evidence_description = _strip_optional(self.evidence_description)
        self.created_by = _strip_optional(self.created_by)
        return self


class EventSourceLinkVerifyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_status: LinkVerificationStatusLiteral
    reason: str | None = Field(default=None, max_length=500)


class EventSourceLinkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: int
    source_id: int
    citation_role: CitationRoleLiteral
    page_or_section: str | None
    evidence_description: str | None
    link_verification_status: LinkVerificationStatusLiteral
    created_by: str | None
    created_at: datetime
    source: EventSourceOut | None = None


# ---------------------------------------------------------------------------
# Flood Footprints
# ---------------------------------------------------------------------------


class FloodFootprintCreateIn(BaseModel):
    """Input contract for creating a flood footprint. Bbox & area are always computed server-side."""

    model_config = ConfigDict(extra="forbid")

    footprint_code: str | None = Field(default=None, min_length=4, max_length=48)
    event_id: int = Field(..., ge=1)
    source_id: int | None = Field(default=None, ge=1)
    title: str = Field(..., min_length=3, max_length=160)
    mapping_method: MappingMethodLiteral
    evidence_class: FootprintEvidenceClassLiteral
    confidence_tier: ConfidenceTierLiteral = "UNKNOWN"
    spatial_accuracy_desc: str | None = Field(default=None, max_length=160)
    source_crs_text: str | None = Field(default=None, max_length=64)
    declared_geometry_type: Literal["Polygon", "MultiPolygon"] | None = None
    geojson_geometry: dict[str, Any] | str
    observation_start_date: date | None = None
    observation_end_date: date | None = None
    floodvision_job_ref: str | None = Field(default=None, max_length=64)
    is_simulated: bool = False

    @model_validator(mode="after")
    def _validate_footprint(self) -> "FloodFootprintCreateIn":
        self.title = _strip_required(self.title, "title")
        self.spatial_accuracy_desc = _strip_optional(self.spatial_accuracy_desc)
        self.source_crs_text = _strip_optional(self.source_crs_text)
        self.floodvision_job_ref = _strip_optional(self.floodvision_job_ref)
        if self.footprint_code is not None:
            self.footprint_code = _strip_required(self.footprint_code, "footprint_code").upper()

        if (
            self.observation_start_date is not None
            and self.observation_end_date is not None
            and self.observation_end_date < self.observation_start_date
        ):
            raise ValueError(
                "observation_end_date cannot be earlier than observation_start_date."
            )

        try:
            validate_simulation_consistency(
                evidence_class=self.evidence_class, is_simulated=self.is_simulated
            )
            validate_geojson_footprint(
                self.geojson_geometry,
                expected_geometry_type=self.declared_geometry_type,
            )
        except MonsoonValidationError as exc:
            raise ValueError(str(exc)) from exc
        return self


class FloodFootprintSummaryOut(BaseModel):
    """Lightweight footprint representation omitting full GeoJSON coordinates."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    footprint_code: str
    event_id: int
    source_id: int | None
    title: str
    mapping_method: MappingMethodLiteral
    evidence_class: FootprintEvidenceClassLiteral
    confidence_tier: ConfidenceTierLiteral
    verification_status: FootprintVerificationStatusLiteral
    spatial_accuracy_desc: str | None
    source_crs_text: str | None
    geometry_type: Literal["Polygon", "MultiPolygon"]
    bbox_min_lon: float
    bbox_min_lat: float
    bbox_max_lon: float
    bbox_max_lat: float
    area_km2: float | None
    observation_start_date: date | None
    observation_end_date: date | None
    floodvision_job_ref: str | None
    superseded_by_footprint_id: int | None
    is_simulated: bool
    created_at: datetime
    updated_at: datetime


class FloodFootprintDetailOut(FloodFootprintSummaryOut):
    geometry: dict[str, Any]

    @classmethod
    def from_orm_footprint(cls, row: Any) -> "FloodFootprintDetailOut":
        summary = FloodFootprintSummaryOut.model_validate(row)
        return cls(
            **summary.model_dump(),
            geometry=json.loads(row.geojson_geometry),
        )


# ---------------------------------------------------------------------------
# CivicEye Associations & Composite Event Responses
# ---------------------------------------------------------------------------


class EventComplaintLinkCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: int = Field(..., ge=1)
    complaint_id: int = Field(..., ge=1)
    link_basis: ComplaintLinkBasisLiteral
    rationale: str | None = Field(default=None, max_length=2000)
    linked_by: str | None = Field(default=None, max_length=120)

    @model_validator(mode="after")
    def _clean(self) -> "EventComplaintLinkCreateIn":
        self.rationale = _strip_optional(self.rationale)
        self.linked_by = _strip_optional(self.linked_by)
        return self


class EventComplaintLinkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: int
    complaint_id: int
    link_basis: ComplaintLinkBasisLiteral
    verification_status: LinkVerificationStatusLiteral
    rationale: str | None
    linked_by: str | None
    created_at: datetime


class FloodEventSummaryOut(BaseModel):
    """Lightweight event projection without footprint geometry blobs."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    reference_code: str
    title: str
    summary: str
    hazard_type: HazardTypeLiteral
    severity: EventSeverityLiteral | None
    country_code: str
    state_name: str
    city_name: str
    authority_code: str
    primary_ward_name: str | None
    affected_wards_json: list[str] | None
    locality_text: str | None
    centroid_lat: float | None
    centroid_lon: float | None
    date_precision: DatePrecisionLiteral
    start_date: date | None
    end_date: date | None
    event_year: int | None
    monsoon_year: int | None
    date_label: str
    occurred_at_utc: datetime | None
    evidence_class: EventEvidenceClassLiteral
    verification_status: EventVerificationStatusLiteral
    is_simulated: bool
    superseded_by_event_id: int | None
    created_by: str | None
    updated_by: str | None
    created_at: datetime
    updated_at: datetime


class FloodEventDetailOut(FloodEventSummaryOut):
    description: str | None = None
    source_links: list[EventSourceLinkOut] = Field(default_factory=list)
    footprints: list[FloodFootprintSummaryOut] = Field(default_factory=list)
    complaint_links: list[EventComplaintLinkOut] = Field(default_factory=list)
    revisions: list[FloodEventRevisionOut] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Public Read API Schemas (Privacy-Filtered, No Curator/Revision/Geometry Bloat)
# ---------------------------------------------------------------------------


class PublicEventListItemOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    reference_code: str
    title: str
    summary: str
    hazard_type: HazardTypeLiteral
    severity: EventSeverityLiteral | None
    authority_code: str
    primary_ward_name: str | None
    date_precision: DatePrecisionLiteral
    start_date: date | None
    end_date: date | None
    date_label: str
    event_year: int | None
    evidence_class: EventEvidenceClassLiteral
    verification_status: EventVerificationStatusLiteral
    has_verified_footprint: bool
    created_at: datetime


class PublicEventListOut(BaseModel):
    items: list[PublicEventListItemOut]
    total: int
    limit: int
    offset: int


class PublicSourceSummaryOut(BaseModel):
    """Attribution-safe documentary source linked to a public event."""

    model_config = ConfigDict(extra="forbid")

    source_code: str
    title: str
    publisher: str
    source_type: SourceTypeLiteral
    url: str | None
    document_ref: str | None
    publication_date: date | None
    publication_date_precision: DatePrecisionLiteral
    reliability_tier: ReliabilityTierLiteral
    access_restriction: Literal["PUBLIC", "COPYRIGHT_CITATION_ONLY"]
    copyright_note: str | None
    citation_role: CitationRoleLiteral
    page_or_section: str | None
    evidence_description: str | None
    link_verification_status: LinkVerificationStatusLiteral


class PublicFootprintMetaOut(BaseModel):
    """Lightweight public footprint metadata omitting raw GeoJSON coordinates."""

    model_config = ConfigDict(extra="forbid")

    footprint_code: str
    title: str
    mapping_method: MappingMethodLiteral
    evidence_class: FootprintEvidenceClassLiteral
    confidence_tier: ConfidenceTierLiteral
    verification_status: FootprintVerificationStatusLiteral
    spatial_accuracy_desc: str | None
    source_crs_text: str | None
    geometry_type: Literal["Polygon", "MultiPolygon"]
    area_km2: float | None
    observation_start_date: date | None
    observation_end_date: date | None


class PublicEventDetailOut(BaseModel):
    """Public event detail omitting curator IDs, revisions, restricted sources, and PII."""

    model_config = ConfigDict(extra="forbid")

    id: int
    reference_code: str
    title: str
    summary: str
    description: str | None
    hazard_type: HazardTypeLiteral
    severity: EventSeverityLiteral | None
    country_code: str
    state_name: str
    city_name: str
    authority_code: str
    primary_ward_name: str | None
    affected_wards: list[str]
    locality_text: str | None
    centroid_lat: float | None
    centroid_lon: float | None
    date_precision: DatePrecisionLiteral
    start_date: date | None
    end_date: date | None
    event_year: int | None
    monsoon_year: int | None
    date_label: str
    occurred_at_utc: datetime | None
    evidence_class: EventEvidenceClassLiteral
    verification_status: EventVerificationStatusLiteral
    superseded_by_event_id: int | None
    sources: list[PublicSourceSummaryOut]
    footprints: list[PublicFootprintMetaOut]
    footprint_count: int
    has_verified_footprint: bool
    linked_complaints_count: int
    provenance_summary: str
    created_at: datetime
    updated_at: datetime


class PublicFootprintFeaturePropertiesOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    footprint_code: str
    title: str
    mapping_method: MappingMethodLiteral
    evidence_class: FootprintEvidenceClassLiteral
    confidence_tier: ConfidenceTierLiteral
    verification_status: FootprintVerificationStatusLiteral
    spatial_accuracy_desc: str | None
    area_km2: float | None
    observation_start_date: date | None
    observation_end_date: date | None


class PublicFootprintFeatureOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["Feature"] = "Feature"
    id: str
    geometry: dict[str, Any]
    properties: PublicFootprintFeaturePropertiesOut


class PublicFootprintFeatureCollectionOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["FeatureCollection"] = "FeatureCollection"
    features: list[PublicFootprintFeatureOut]


class PublicTimelineItemOut(BaseModel):
    """Lightweight timeline slot designed to replace static frontend PUNE_TIMELINE_SLOTS."""

    model_config = ConfigDict(extra="forbid")

    id: int
    reference_code: str
    date_precision: DatePrecisionLiteral
    date_label: str
    title: str
    location_label: str
    hazard_type: HazardTypeLiteral
    authority_code: str
    event_year: int | None
    verification_status: EventVerificationStatusLiteral
    evidence_class: EventEvidenceClassLiteral
    has_verified_footprint: bool
    provenance_summary: str
