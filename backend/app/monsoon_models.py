"""SQLAlchemy ORM models for the Monsoon Memory module.

Defines the eight relational tables backing VarshaGrid's historical flood and
environmental intelligence registry. Uses the shared ``Base`` and metadata
naming conventions from ``app.base`` with Python-side UTC timestamp defaults.
"""

from datetime import date, datetime, timezone
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base

if TYPE_CHECKING:
    from .models import Complaint


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class FloodEvent(Base):
    """Canonical historical flood or extreme-monsoon event record."""

    __tablename__ = "flood_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    reference_code: Mapped[str] = mapped_column(
        String(40), unique=True, nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    hazard_type: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    severity: Mapped[str | None] = mapped_column(String(16), nullable=True)

    country_code: Mapped[str] = mapped_column(String(2), nullable=False, default="IN")
    state_name: Mapped[str] = mapped_column(String(80), nullable=False)
    city_name: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    authority_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    primary_ward_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    affected_wards_json: Mapped[list[str] | None] = mapped_column(
        JSON(none_as_null=True), nullable=True
    )
    locality_text: Mapped[str | None] = mapped_column(String(255), nullable=True)
    centroid_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    centroid_lon: Mapped[float | None] = mapped_column(Float, nullable=True)

    date_precision: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    event_year: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    monsoon_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    date_label: Mapped[str] = mapped_column(String(64), nullable=False)
    occurred_at_utc: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    evidence_class: Mapped[str] = mapped_column(String(32), nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="PENDING_VERIFICATION", index=True
    )
    is_simulated: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, index=True
    )
    superseded_by_event_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("flood_events.id", ondelete="SET NULL"),
        nullable=True,
    )

    created_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    updated_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    source_links: Mapped[list["EventSourceLink"]] = relationship(
        back_populates="event",
        cascade="all, delete-orphan",
        order_by="EventSourceLink.id",
    )
    footprints: Mapped[list["FloodFootprint"]] = relationship(
        back_populates="event",
        cascade="all, delete-orphan",
        order_by="FloodFootprint.id",
    )
    observations: Mapped[list["EnvironmentalObservation"]] = relationship(
        back_populates="event",
        passive_deletes=True,
        order_by="EnvironmentalObservation.observed_at",
    )
    complaint_links: Mapped[list["EventComplaintLink"]] = relationship(
        back_populates="event",
        cascade="all, delete-orphan",
        order_by="EventComplaintLink.id",
    )
    revisions: Mapped[list["EventRevisionHistory"]] = relationship(
        back_populates="event",
        passive_deletes=True,
        order_by="EventRevisionHistory.revision_number",
    )
    superseded_by_event: Mapped["FloodEvent | None"] = relationship(
        remote_side=[id],
        foreign_keys=[superseded_by_event_id],
    )

    __table_args__ = (
        CheckConstraint(
            "hazard_type IN ('RIVERINE', 'PLUVIAL', 'RESERVOIR_RELEASE', "
            "'TIDAL_COASTAL', 'MULTI_CAUSE', 'UNKNOWN')",
            name="hazard_type",
        ),
        CheckConstraint(
            "severity IS NULL OR severity IN "
            "('LOW', 'MODERATE', 'HIGH', 'SEVERE', 'EXTREME', 'UNKNOWN')",
            name="severity",
        ),
        CheckConstraint(
            "date_precision IN ('EXACT_DATE', 'APPROXIMATE_DATE', "
            "'DATE_RANGE', 'MONTH_YEAR', 'YEAR_ONLY', 'UNKNOWN')",
            name="date_precision",
        ),
        CheckConstraint(
            "evidence_class IN ('HISTORICAL_DOCUMENTED', 'DIRECT_OBSERVATION', "
            "'SATELLITE_DERIVED', 'ANALYTICAL_ESTIMATE', 'SIMULATED_DEMO')",
            name="evidence_class",
        ),
        CheckConstraint(
            "verification_status IN ('PENDING_VERIFICATION', 'PARTIALLY_VERIFIED', "
            "'VERIFIED', 'DISPUTED', 'REJECTED', 'SUPERSEDED')",
            name="verification_status",
        ),
        CheckConstraint(
            "(centroid_lat IS NULL AND centroid_lon IS NULL) OR "
            "(centroid_lat IS NOT NULL AND centroid_lon IS NOT NULL)",
            name="centroid_pair",
        ),
        CheckConstraint(
            "centroid_lat IS NULL OR (centroid_lat >= -90.0 AND centroid_lat <= 90.0)",
            name="centroid_lat_range",
        ),
        CheckConstraint(
            "centroid_lon IS NULL OR (centroid_lon >= -180.0 AND centroid_lon <= 180.0)",
            name="centroid_lon_range",
        ),
        CheckConstraint(
            "end_date IS NULL OR start_date IS NULL OR end_date >= start_date",
            name="date_order",
        ),
        CheckConstraint(
            "(date_precision = 'UNKNOWN' AND start_date IS NULL AND "
            "end_date IS NULL AND event_year IS NULL) OR "
            "(date_precision != 'UNKNOWN' AND start_date IS NOT NULL AND "
            "end_date IS NOT NULL AND event_year IS NOT NULL)",
            name="temporal_consistency",
        ),
        CheckConstraint(
            "date_precision != 'EXACT_DATE' OR start_date = end_date",
            name="exact_date_bounds",
        ),
        CheckConstraint(
            "date_precision != 'UNKNOWN' OR occurred_at_utc IS NULL",
            name="occurred_at_requires_known_date",
        ),
        CheckConstraint(
            "superseded_by_event_id IS NULL OR superseded_by_event_id != id",
            name="not_self_superseded",
        ),
        Index("ix_flood_events_city_year", "city_name", "event_year"),
        Index(
            "ix_flood_events_authority_dates",
            "authority_code",
            "start_date",
            "end_date",
        ),
    )


class EventSource(Base):
    """Reusable documentary, institutional, or archival source catalog entry."""

    __tablename__ = "event_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_code: Mapped[str] = mapped_column(
        String(40), unique=True, nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    publisher: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    document_ref: Mapped[str | None] = mapped_column(String(160), nullable=True)
    publication_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    publication_date_precision: Mapped[str] = mapped_column(
        String(20), nullable=False, default="EXACT_DATE"
    )
    retrieved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    reliability_tier: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    verification_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="CATALOGED_UNREVIEWED"
    )
    access_restriction: Mapped[str] = mapped_column(
        String(40), nullable=False, default="PUBLIC"
    )
    copyright_note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    event_links: Mapped[list["EventSourceLink"]] = relationship(
        back_populates="source",
        passive_deletes=True,
    )
    footprints: Mapped[list["FloodFootprint"]] = relationship(
        back_populates="source",
        passive_deletes=True,
    )
    observations: Mapped[list["EnvironmentalObservation"]] = relationship(
        back_populates="source",
        passive_deletes=True,
    )

    __table_args__ = (
        CheckConstraint(
            "source_type IN ('OFFICIAL_REPORT', 'HYDROMET_BULLETIN', "
            "'PEER_REVIEWED_PAPER', 'NEWS_REPORT', 'ARCHIVAL_RECORD', "
            "'SATELLITE_CATALOG', 'CITIZEN_ARCHIVE', 'SIMULATED_FIXTURE')",
            name="source_type",
        ),
        CheckConstraint(
            "publication_date_precision IN ('EXACT_DATE', 'APPROXIMATE_DATE', "
            "'DATE_RANGE', 'MONTH_YEAR', 'YEAR_ONLY', 'UNKNOWN')",
            name="publication_date_precision",
        ),
        CheckConstraint(
            "reliability_tier IN ('PRIMARY_OFFICIAL', 'PEER_REVIEWED_RESEARCH', "
            "'SECONDARY_NEWS_ARCHIVE', 'COMMUNITY_CROWD', 'UNASSESSED')",
            name="reliability_tier",
        ),
        CheckConstraint(
            "verification_status IN ('CATALOGED_UNREVIEWED', 'ACCESS_VERIFIED', "
            "'RETRACTED_OR_BROKEN', 'ARCHIVED')",
            name="verification_status",
        ),
        CheckConstraint(
            "access_restriction IN ('PUBLIC', 'RESTRICTED_MOU', "
            "'COPYRIGHT_CITATION_ONLY', 'INTERNAL')",
            name="access_restriction",
        ),
    )


class EventSourceLink(Base):
    """Event-to-source citation link supporting multiple claims per source."""

    __tablename__ = "event_source_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("flood_events.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("event_sources.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    citation_role: Mapped[str] = mapped_column(
        String(24), nullable=False, default="SUPPORTING"
    )
    page_or_section: Mapped[str | None] = mapped_column(String(120), nullable=True)
    evidence_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    link_verification_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="PROPOSED"
    )
    created_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    event: Mapped[FloodEvent] = relationship(back_populates="source_links")
    source: Mapped[EventSource] = relationship(back_populates="event_links")

    __table_args__ = (
        CheckConstraint(
            "citation_role IN ('PRIMARY_BASIS', 'SUPPORTING', 'CORROBORATING', "
            "'CONTRADICTING', 'CONTEXT_ONLY')",
            name="citation_role",
        ),
        CheckConstraint(
            "link_verification_status IN ('PROPOSED', 'VERIFIED', 'DISPUTED', 'REJECTED')",
            name="link_verification_status",
        ),
    )


class EnvironmentalStation(Base):
    """Monitoring station, gauge, dam, or grid cell independent of events."""

    __tablename__ = "environmental_stations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    provider: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    station_code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    station_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    country_code: Mapped[str] = mapped_column(String(2), nullable=False, default="IN")
    state_name: Mapped[str] = mapped_column(String(80), nullable=False)
    city_name: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    authority_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    elevation_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    observations: Mapped[list["EnvironmentalObservation"]] = relationship(
        back_populates="station",
        passive_deletes=True,
    )

    __table_args__ = (
        UniqueConstraint(
            "provider",
            "station_code",
            name="uq_environmental_stations_provider_code",
        ),
        CheckConstraint(
            "station_type IN ('RAINGAUGE_AWS', 'RIVER_GAUGE', 'RESERVOIR_DAM', "
            "'IMD_GRID_CELL', 'URBAN_WATER_SENSOR')",
            name="station_type",
        ),
        CheckConstraint(
            "latitude >= -90.0 AND latitude <= 90.0",
            name="lat_range",
        ),
        CheckConstraint(
            "longitude >= -180.0 AND longitude <= 180.0",
            name="lon_range",
        ),
        Index("ix_environmental_stations_coords", "latitude", "longitude"),
    )


class EnvironmentalObservation(Base):
    """Hydro-meteorological measurement anchored to a station, event, or location."""

    __tablename__ = "environmental_observations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    station_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("environmental_stations.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    event_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("flood_events.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    source_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("event_sources.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    parameter: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(24), nullable=False)
    aggregation_period: Mapped[str] = mapped_column(String(24), nullable=False)
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    window_start_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    evidence_class: Mapped[str] = mapped_column(String(32), nullable=False)
    qc_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="RAW_UNVALIDATED", index=True
    )
    is_simulated: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, index=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    station: Mapped[EnvironmentalStation | None] = relationship(
        back_populates="observations"
    )
    event: Mapped[FloodEvent | None] = relationship(back_populates="observations")
    source: Mapped[EventSource | None] = relationship(back_populates="observations")

    __table_args__ = (
        CheckConstraint(
            "parameter IN ('RAINFALL', 'RIVER_LEVEL', 'RESERVOIR_LEVEL', "
            "'RESERVOIR_DISCHARGE', 'RESERVOIR_INFLOW', 'WATER_DEPTH')",
            name="parameter",
        ),
        CheckConstraint(
            "aggregation_period IN ('INSTANTANEOUS', 'FIFTEEN_MIN', 'HOURLY', "
            "'SIX_HOURLY', 'DAILY_24H', 'EVENT_CUMULATIVE', 'UNKNOWN')",
            name="aggregation_period",
        ),
        CheckConstraint(
            "evidence_class IN ('DIRECT_OBSERVATION', 'HISTORICAL_DOCUMENTED', "
            "'ANALYTICAL_ESTIMATE', 'SIMULATED_DEMO')",
            name="evidence_class",
        ),
        CheckConstraint(
            "qc_status IN ('RAW_UNVALIDATED', 'PROVISIONAL', 'QC_PASSED', "
            "'SUSPECT', 'REJECTED')",
            name="qc_status",
        ),
        CheckConstraint(
            "(latitude IS NULL AND longitude IS NULL) OR "
            "(latitude IS NOT NULL AND longitude IS NOT NULL)",
            name="coords_pair",
        ),
        CheckConstraint(
            "latitude IS NULL OR (latitude >= -90.0 AND latitude <= 90.0)",
            name="lat_range",
        ),
        CheckConstraint(
            "longitude IS NULL OR (longitude >= -180.0 AND longitude <= 180.0)",
            name="lon_range",
        ),
        CheckConstraint(
            "station_id IS NOT NULL OR (latitude IS NOT NULL AND longitude IS NOT NULL)",
            name="location_required",
        ),
        CheckConstraint(
            "value >= -1e300 AND value <= 1e300",
            name="finite_value",
        ),
        CheckConstraint(
            "(aggregation_period = 'INSTANTANEOUS' AND window_start_at IS NULL) OR "
            "(aggregation_period = 'UNKNOWN' AND "
            "(window_start_at IS NULL OR window_start_at <= observed_at)) OR "
            "(aggregation_period IN ('FIFTEEN_MIN', 'HOURLY', 'SIX_HOURLY', "
            "'DAILY_24H', 'EVENT_CUMULATIVE') AND window_start_at IS NOT NULL AND "
            "window_start_at <= observed_at)",
            name="window_rules",
        ),
        Index(
            "ix_environmental_observations_station_param_time",
            "station_id",
            "parameter",
            "observed_at",
        ),
        Index(
            "ix_environmental_observations_event_param",
            "event_id",
            "parameter",
        ),
    )


class FloodFootprint(Base):
    """Canonical WGS84 geographic flood extent evidence linked to an event.

    SQLite uses separate indexed longitude/latitude bbox B-tree pairs for rectangular
    prefiltering until a future PostgreSQL/PostGIS migration introduces a GiST column.
    """

    __tablename__ = "flood_footprints"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    footprint_code: Mapped[str] = mapped_column(
        String(48), unique=True, nullable=False, index=True
    )
    event_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("flood_events.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("event_sources.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    mapping_method: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    evidence_class: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence_tier: Mapped[str] = mapped_column(String(20), nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="PENDING_VERIFICATION", index=True
    )
    spatial_accuracy_desc: Mapped[str | None] = mapped_column(String(160), nullable=True)
    source_crs_text: Mapped[str | None] = mapped_column(String(64), nullable=True)
    geometry_type: Mapped[str] = mapped_column(String(24), nullable=False)
    geojson_geometry: Mapped[str] = mapped_column(Text, nullable=False)

    bbox_min_lon: Mapped[float] = mapped_column(Float, nullable=False)
    bbox_min_lat: Mapped[float] = mapped_column(Float, nullable=False)
    bbox_max_lon: Mapped[float] = mapped_column(Float, nullable=False)
    bbox_max_lat: Mapped[float] = mapped_column(Float, nullable=False)
    area_km2: Mapped[float | None] = mapped_column(Float, nullable=True)

    observation_start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    observation_end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    floodvision_job_ref: Mapped[str | None] = mapped_column(String(64), nullable=True)
    superseded_by_footprint_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("flood_footprints.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_simulated: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    event: Mapped[FloodEvent] = relationship(back_populates="footprints")
    source: Mapped[EventSource | None] = relationship(back_populates="footprints")
    superseded_by_footprint: Mapped["FloodFootprint | None"] = relationship(
        remote_side=[id],
        foreign_keys=[superseded_by_footprint_id],
    )

    __table_args__ = (
        CheckConstraint(
            "mapping_method IN ('OFFICIAL_SURVEY', 'SAR_SATELLITE', "
            "'OPTICAL_SATELLITE', 'REPORTED_APPROX_AREA', 'DIGITIZED_ARCHIVE', "
            "'SIMULATED_MODEL')",
            name="mapping_method",
        ),
        CheckConstraint(
            "evidence_class IN ('HISTORICAL_DOCUMENTED', 'SATELLITE_DERIVED', "
            "'ANALYTICAL_ESTIMATE', 'SIMULATED_DEMO')",
            name="evidence_class",
        ),
        CheckConstraint(
            "confidence_tier IN ('HIGH', 'MODERATE', 'LOW', 'UNKNOWN')",
            name="confidence_tier",
        ),
        CheckConstraint(
            "verification_status IN ('PENDING_VERIFICATION', 'VERIFIED', "
            "'APPROXIMATE_REFERENCE', 'DISPUTED', 'REJECTED', 'SUPERSEDED')",
            name="verification_status",
        ),
        CheckConstraint(
            "geometry_type IN ('Polygon', 'MultiPolygon')",
            name="geometry_type",
        ),
        CheckConstraint(
            "bbox_min_lon >= -180.0 AND bbox_max_lon <= 180.0 AND bbox_min_lon <= bbox_max_lon",
            name="bbox_lon_range",
        ),
        CheckConstraint(
            "bbox_min_lat >= -90.0 AND bbox_max_lat <= 90.0 AND bbox_min_lat <= bbox_max_lat",
            name="bbox_lat_range",
        ),
        CheckConstraint(
            "area_km2 IS NULL OR area_km2 >= 0.0",
            name="non_negative_area",
        ),
        CheckConstraint(
            "observation_start_date IS NULL OR observation_end_date IS NULL OR "
            "observation_end_date >= observation_start_date",
            name="obs_date_order",
        ),
        CheckConstraint(
            "superseded_by_footprint_id IS NULL OR superseded_by_footprint_id != id",
            name="not_self_superseded",
        ),
        Index("ix_flood_footprints_bbox_lon", "bbox_min_lon", "bbox_max_lon"),
        Index("ix_flood_footprints_bbox_lat", "bbox_min_lat", "bbox_max_lat"),
    )


class EventComplaintLink(Base):
    """Explicit, provenance-tracked link between a flood event and a CivicEye complaint."""

    __tablename__ = "event_complaint_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("flood_events.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    complaint_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("complaints.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    link_basis: Mapped[str] = mapped_column(String(32), nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="PROPOSED"
    )
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    linked_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    event: Mapped[FloodEvent] = relationship(back_populates="complaint_links")
    complaint: Mapped["Complaint"] = relationship("Complaint")

    __table_args__ = (
        UniqueConstraint(
            "event_id",
            "complaint_id",
            name="uq_event_complaint_links_event_complaint",
        ),
        CheckConstraint(
            "link_basis IN ('MANUAL_CURATED', 'CITIZEN_REFERENCED', "
            "'AUTHORITY_TRIAGED', 'SPATIOTEMPORAL_CANDIDATE')",
            name="link_basis",
        ),
        CheckConstraint(
            "verification_status IN ('PROPOSED', 'VERIFIED', 'DISPUTED', 'REJECTED')",
            name="verification_status",
        ),
    )


class EventRevisionHistory(Base):
    """Append-only audit trail preserving flood-event corrections and status transitions."""

    __tablename__ = "event_revision_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("flood_events.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    change_type: Mapped[str] = mapped_column(String(24), nullable=False)
    changed_fields_json: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    previous_snapshot_json: Mapped[dict[str, Any] | None] = mapped_column(
        JSON(none_as_null=True), nullable=True
    )
    new_snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    changed_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    event: Mapped[FloodEvent] = relationship(back_populates="revisions")

    __table_args__ = (
        UniqueConstraint(
            "event_id",
            "revision_number",
            name="uq_event_revision_history_event_rev",
        ),
        CheckConstraint(
            "revision_number > 0",
            name="revision_positive",
        ),
        CheckConstraint(
            "change_type IN ('CREATED', 'CORRECTION', 'VERIFICATION_CHANGE', 'SUPERSEDED')",
            name="change_type",
        ),
        CheckConstraint(
            "change_type = 'CREATED' OR previous_snapshot_json IS NOT NULL",
            name="previous_snapshot_required",
        ),
        Index("ix_event_revision_history_event_rev", "event_id", "revision_number"),
    )
