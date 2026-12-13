"""Add Monsoon Memory schema (eight relational tables).

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-13 16:35:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0002"
down_revision: Union[str, Sequence[str], None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create the eight Monsoon Memory tables, constraints, and indexes."""
    # 1. Parent & independent registry tables
    op.create_table(
        "flood_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("reference_code", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("hazard_type", sa.String(length=24), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=True),
        sa.Column("country_code", sa.String(length=2), nullable=False),
        sa.Column("state_name", sa.String(length=80), nullable=False),
        sa.Column("city_name", sa.String(length=80), nullable=False),
        sa.Column("authority_code", sa.String(length=32), nullable=False),
        sa.Column("primary_ward_name", sa.String(length=120), nullable=True),
        sa.Column("affected_wards_json", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("locality_text", sa.String(length=255), nullable=True),
        sa.Column("centroid_lat", sa.Float(), nullable=True),
        sa.Column("centroid_lon", sa.Float(), nullable=True),
        sa.Column("date_precision", sa.String(length=20), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("event_year", sa.Integer(), nullable=True),
        sa.Column("monsoon_year", sa.Integer(), nullable=True),
        sa.Column("date_label", sa.String(length=64), nullable=False),
        sa.Column("occurred_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("evidence_class", sa.String(length=32), nullable=False),
        sa.Column("verification_status", sa.String(length=24), nullable=False),
        sa.Column("is_simulated", sa.Boolean(), nullable=False),
        sa.Column("superseded_by_event_id", sa.Integer(), nullable=True),
        sa.Column("created_by", sa.String(length=120), nullable=True),
        sa.Column("updated_by", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "hazard_type IN ('RIVERINE', 'PLUVIAL', 'RESERVOIR_RELEASE', "
            "'TIDAL_COASTAL', 'MULTI_CAUSE', 'UNKNOWN')",
            name=op.f("ck_flood_events_hazard_type"),
        ),
        sa.CheckConstraint(
            "severity IS NULL OR severity IN "
            "('LOW', 'MODERATE', 'HIGH', 'SEVERE', 'EXTREME', 'UNKNOWN')",
            name=op.f("ck_flood_events_severity"),
        ),
        sa.CheckConstraint(
            "date_precision IN ('EXACT_DATE', 'APPROXIMATE_DATE', "
            "'DATE_RANGE', 'MONTH_YEAR', 'YEAR_ONLY', 'UNKNOWN')",
            name=op.f("ck_flood_events_date_precision"),
        ),
        sa.CheckConstraint(
            "evidence_class IN ('HISTORICAL_DOCUMENTED', 'DIRECT_OBSERVATION', "
            "'SATELLITE_DERIVED', 'ANALYTICAL_ESTIMATE', 'SIMULATED_DEMO')",
            name=op.f("ck_flood_events_evidence_class"),
        ),
        sa.CheckConstraint(
            "verification_status IN ('PENDING_VERIFICATION', 'PARTIALLY_VERIFIED', "
            "'VERIFIED', 'DISPUTED', 'REJECTED', 'SUPERSEDED')",
            name=op.f("ck_flood_events_verification_status"),
        ),
        sa.CheckConstraint(
            "(centroid_lat IS NULL AND centroid_lon IS NULL) OR "
            "(centroid_lat IS NOT NULL AND centroid_lon IS NOT NULL)",
            name=op.f("ck_flood_events_centroid_pair"),
        ),
        sa.CheckConstraint(
            "centroid_lat IS NULL OR (centroid_lat >= -90.0 AND centroid_lat <= 90.0)",
            name=op.f("ck_flood_events_centroid_lat_range"),
        ),
        sa.CheckConstraint(
            "centroid_lon IS NULL OR (centroid_lon >= -180.0 AND centroid_lon <= 180.0)",
            name=op.f("ck_flood_events_centroid_lon_range"),
        ),
        sa.CheckConstraint(
            "end_date IS NULL OR start_date IS NULL OR end_date >= start_date",
            name=op.f("ck_flood_events_date_order"),
        ),
        sa.CheckConstraint(
            "(date_precision = 'UNKNOWN' AND start_date IS NULL AND "
            "end_date IS NULL AND event_year IS NULL) OR "
            "(date_precision != 'UNKNOWN' AND start_date IS NOT NULL AND "
            "end_date IS NOT NULL AND event_year IS NOT NULL)",
            name=op.f("ck_flood_events_temporal_consistency"),
        ),
        sa.CheckConstraint(
            "date_precision != 'EXACT_DATE' OR start_date = end_date",
            name=op.f("ck_flood_events_exact_date_bounds"),
        ),
        sa.CheckConstraint(
            "date_precision != 'UNKNOWN' OR occurred_at_utc IS NULL",
            name=op.f("ck_flood_events_occurred_at_requires_known_date"),
        ),
        sa.CheckConstraint(
            "superseded_by_event_id IS NULL OR superseded_by_event_id != id",
            name=op.f("ck_flood_events_not_self_superseded"),
        ),
        sa.ForeignKeyConstraint(
            ["superseded_by_event_id"],
            ["flood_events.id"],
            name=op.f("fk_flood_events_superseded_by_event_id_flood_events"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_flood_events")),
    )
    op.create_index(
        op.f("ix_flood_events_reference_code"),
        "flood_events",
        ["reference_code"],
        unique=True,
    )
    op.create_index(
        op.f("ix_flood_events_hazard_type"), "flood_events", ["hazard_type"], unique=False
    )
    op.create_index(
        op.f("ix_flood_events_city_name"), "flood_events", ["city_name"], unique=False
    )
    op.create_index(
        op.f("ix_flood_events_authority_code"),
        "flood_events",
        ["authority_code"],
        unique=False,
    )
    op.create_index(
        op.f("ix_flood_events_date_precision"),
        "flood_events",
        ["date_precision"],
        unique=False,
    )
    op.create_index(
        op.f("ix_flood_events_event_year"), "flood_events", ["event_year"], unique=False
    )
    op.create_index(
        op.f("ix_flood_events_verification_status"),
        "flood_events",
        ["verification_status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_flood_events_is_simulated"),
        "flood_events",
        ["is_simulated"],
        unique=False,
    )
    op.create_index(
        "ix_flood_events_city_year",
        "flood_events",
        ["city_name", "event_year"],
        unique=False,
    )
    op.create_index(
        "ix_flood_events_authority_dates",
        "flood_events",
        ["authority_code", "start_date", "end_date"],
        unique=False,
    )

    op.create_table(
        "event_sources",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("source_code", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("publisher", sa.String(length=160), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("url", sa.String(length=512), nullable=True),
        sa.Column("document_ref", sa.String(length=160), nullable=True),
        sa.Column("publication_date", sa.Date(), nullable=True),
        sa.Column("publication_date_precision", sa.String(length=20), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reliability_tier", sa.String(length=32), nullable=False),
        sa.Column("verification_status", sa.String(length=24), nullable=False),
        sa.Column("access_restriction", sa.String(length=40), nullable=False),
        sa.Column("copyright_note", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "source_type IN ('OFFICIAL_REPORT', 'HYDROMET_BULLETIN', "
            "'PEER_REVIEWED_PAPER', 'NEWS_REPORT', 'ARCHIVAL_RECORD', "
            "'SATELLITE_CATALOG', 'CITIZEN_ARCHIVE', 'SIMULATED_FIXTURE')",
            name=op.f("ck_event_sources_source_type"),
        ),
        sa.CheckConstraint(
            "publication_date_precision IN ('EXACT_DATE', 'APPROXIMATE_DATE', "
            "'DATE_RANGE', 'MONTH_YEAR', 'YEAR_ONLY', 'UNKNOWN')",
            name=op.f("ck_event_sources_publication_date_precision"),
        ),
        sa.CheckConstraint(
            "reliability_tier IN ('PRIMARY_OFFICIAL', 'PEER_REVIEWED_RESEARCH', "
            "'SECONDARY_NEWS_ARCHIVE', 'COMMUNITY_CROWD', 'UNASSESSED')",
            name=op.f("ck_event_sources_reliability_tier"),
        ),
        sa.CheckConstraint(
            "verification_status IN ('CATALOGED_UNREVIEWED', 'ACCESS_VERIFIED', "
            "'RETRACTED_OR_BROKEN', 'ARCHIVED')",
            name=op.f("ck_event_sources_verification_status"),
        ),
        sa.CheckConstraint(
            "access_restriction IN ('PUBLIC', 'RESTRICTED_MOU', "
            "'COPYRIGHT_CITATION_ONLY', 'INTERNAL')",
            name=op.f("ck_event_sources_access_restriction"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_event_sources")),
    )
    op.create_index(
        op.f("ix_event_sources_source_code"),
        "event_sources",
        ["source_code"],
        unique=True,
    )
    op.create_index(
        op.f("ix_event_sources_publisher"),
        "event_sources",
        ["publisher"],
        unique=False,
    )
    op.create_index(
        op.f("ix_event_sources_source_type"),
        "event_sources",
        ["source_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_event_sources_reliability_tier"),
        "event_sources",
        ["reliability_tier"],
        unique=False,
    )

    op.create_table(
        "environmental_stations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("station_code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("station_type", sa.String(length=32), nullable=False),
        sa.Column("country_code", sa.String(length=2), nullable=False),
        sa.Column("state_name", sa.String(length=80), nullable=False),
        sa.Column("city_name", sa.String(length=80), nullable=False),
        sa.Column("authority_code", sa.String(length=32), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("elevation_m", sa.Float(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "station_type IN ('RAINGAUGE_AWS', 'RIVER_GAUGE', 'RESERVOIR_DAM', "
            "'IMD_GRID_CELL', 'URBAN_WATER_SENSOR')",
            name=op.f("ck_environmental_stations_station_type"),
        ),
        sa.CheckConstraint(
            "latitude >= -90.0 AND latitude <= 90.0",
            name=op.f("ck_environmental_stations_lat_range"),
        ),
        sa.CheckConstraint(
            "longitude >= -180.0 AND longitude <= 180.0",
            name=op.f("ck_environmental_stations_lon_range"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_environmental_stations")),
        sa.UniqueConstraint(
            "provider",
            "station_code",
            name="uq_environmental_stations_provider_code",
        ),
    )
    op.create_index(
        op.f("ix_environmental_stations_provider"),
        "environmental_stations",
        ["provider"],
        unique=False,
    )
    op.create_index(
        op.f("ix_environmental_stations_station_type"),
        "environmental_stations",
        ["station_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_environmental_stations_city_name"),
        "environmental_stations",
        ["city_name"],
        unique=False,
    )
    op.create_index(
        "ix_environmental_stations_coords",
        "environmental_stations",
        ["latitude", "longitude"],
        unique=False,
    )

    # 2. Dependent & associative tables
    op.create_table(
        "event_source_links",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("event_id", sa.Integer(), nullable=False),
        sa.Column("source_id", sa.Integer(), nullable=False),
        sa.Column("citation_role", sa.String(length=24), nullable=False),
        sa.Column("page_or_section", sa.String(length=120), nullable=True),
        sa.Column("evidence_description", sa.Text(), nullable=True),
        sa.Column("link_verification_status", sa.String(length=24), nullable=False),
        sa.Column("created_by", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "citation_role IN ('PRIMARY_BASIS', 'SUPPORTING', 'CORROBORATING', "
            "'CONTRADICTING', 'CONTEXT_ONLY')",
            name=op.f("ck_event_source_links_citation_role"),
        ),
        sa.CheckConstraint(
            "link_verification_status IN ('PROPOSED', 'VERIFIED', 'DISPUTED', 'REJECTED')",
            name=op.f("ck_event_source_links_link_verification_status"),
        ),
        sa.ForeignKeyConstraint(
            ["event_id"],
            ["flood_events.id"],
            name=op.f("fk_event_source_links_event_id_flood_events"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["event_sources.id"],
            name=op.f("fk_event_source_links_source_id_event_sources"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_event_source_links")),
    )
    op.create_index(
        op.f("ix_event_source_links_event_id"),
        "event_source_links",
        ["event_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_event_source_links_source_id"),
        "event_source_links",
        ["source_id"],
        unique=False,
    )

    op.create_table(
        "environmental_observations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("station_id", sa.Integer(), nullable=True),
        sa.Column("event_id", sa.Integer(), nullable=True),
        sa.Column("source_id", sa.Integer(), nullable=True),
        sa.Column("parameter", sa.String(length=32), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("unit", sa.String(length=24), nullable=False),
        sa.Column("aggregation_period", sa.String(length=24), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("window_start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("evidence_class", sa.String(length=32), nullable=False),
        sa.Column("qc_status", sa.String(length=24), nullable=False),
        sa.Column("is_simulated", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "parameter IN ('RAINFALL', 'RIVER_LEVEL', 'RESERVOIR_LEVEL', "
            "'RESERVOIR_DISCHARGE', 'RESERVOIR_INFLOW', 'WATER_DEPTH')",
            name=op.f("ck_environmental_observations_parameter"),
        ),
        sa.CheckConstraint(
            "aggregation_period IN ('INSTANTANEOUS', 'FIFTEEN_MIN', 'HOURLY', "
            "'SIX_HOURLY', 'DAILY_24H', 'EVENT_CUMULATIVE', 'UNKNOWN')",
            name=op.f("ck_environmental_observations_aggregation_period"),
        ),
        sa.CheckConstraint(
            "evidence_class IN ('DIRECT_OBSERVATION', 'HISTORICAL_DOCUMENTED', "
            "'ANALYTICAL_ESTIMATE', 'SIMULATED_DEMO')",
            name=op.f("ck_environmental_observations_evidence_class"),
        ),
        sa.CheckConstraint(
            "qc_status IN ('RAW_UNVALIDATED', 'PROVISIONAL', 'QC_PASSED', "
            "'SUSPECT', 'REJECTED')",
            name=op.f("ck_environmental_observations_qc_status"),
        ),
        sa.CheckConstraint(
            "(latitude IS NULL AND longitude IS NULL) OR "
            "(latitude IS NOT NULL AND longitude IS NOT NULL)",
            name=op.f("ck_environmental_observations_coords_pair"),
        ),
        sa.CheckConstraint(
            "latitude IS NULL OR (latitude >= -90.0 AND latitude <= 90.0)",
            name=op.f("ck_environmental_observations_lat_range"),
        ),
        sa.CheckConstraint(
            "longitude IS NULL OR (longitude >= -180.0 AND longitude <= 180.0)",
            name=op.f("ck_environmental_observations_lon_range"),
        ),
        sa.CheckConstraint(
            "station_id IS NOT NULL OR (latitude IS NOT NULL AND longitude IS NOT NULL)",
            name=op.f("ck_environmental_observations_location_required"),
        ),
        sa.CheckConstraint(
            "value >= -1e300 AND value <= 1e300",
            name=op.f("ck_environmental_observations_finite_value"),
        ),
        sa.CheckConstraint(
            "(aggregation_period = 'INSTANTANEOUS' AND window_start_at IS NULL) OR "
            "(aggregation_period = 'UNKNOWN' AND "
            "(window_start_at IS NULL OR window_start_at <= observed_at)) OR "
            "(aggregation_period IN ('FIFTEEN_MIN', 'HOURLY', 'SIX_HOURLY', "
            "'DAILY_24H', 'EVENT_CUMULATIVE') AND window_start_at IS NOT NULL AND "
            "window_start_at <= observed_at)",
            name=op.f("ck_environmental_observations_window_rules"),
        ),
        sa.ForeignKeyConstraint(
            ["event_id"],
            ["flood_events.id"],
            name=op.f("fk_environmental_observations_event_id_flood_events"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["event_sources.id"],
            name=op.f("fk_environmental_observations_source_id_event_sources"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["station_id"],
            ["environmental_stations.id"],
            name=op.f("fk_environmental_observations_station_id_environmental_stations"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_environmental_observations")),
    )
    op.create_index(
        op.f("ix_environmental_observations_station_id"),
        "environmental_observations",
        ["station_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_environmental_observations_event_id"),
        "environmental_observations",
        ["event_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_environmental_observations_source_id"),
        "environmental_observations",
        ["source_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_environmental_observations_parameter"),
        "environmental_observations",
        ["parameter"],
        unique=False,
    )
    op.create_index(
        op.f("ix_environmental_observations_observed_at"),
        "environmental_observations",
        ["observed_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_environmental_observations_qc_status"),
        "environmental_observations",
        ["qc_status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_environmental_observations_is_simulated"),
        "environmental_observations",
        ["is_simulated"],
        unique=False,
    )
    op.create_index(
        "ix_environmental_observations_station_param_time",
        "environmental_observations",
        ["station_id", "parameter", "observed_at"],
        unique=False,
    )
    op.create_index(
        "ix_environmental_observations_event_param",
        "environmental_observations",
        ["event_id", "parameter"],
        unique=False,
    )

    op.create_table(
        "flood_footprints",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("footprint_code", sa.String(length=48), nullable=False),
        sa.Column("event_id", sa.Integer(), nullable=False),
        sa.Column("source_id", sa.Integer(), nullable=True),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("mapping_method", sa.String(length=32), nullable=False),
        sa.Column("evidence_class", sa.String(length=32), nullable=False),
        sa.Column("confidence_tier", sa.String(length=20), nullable=False),
        sa.Column("verification_status", sa.String(length=24), nullable=False),
        sa.Column("spatial_accuracy_desc", sa.String(length=160), nullable=True),
        sa.Column("source_crs_text", sa.String(length=64), nullable=True),
        sa.Column("geometry_type", sa.String(length=24), nullable=False),
        sa.Column("geojson_geometry", sa.Text(), nullable=False),
        sa.Column("bbox_min_lon", sa.Float(), nullable=False),
        sa.Column("bbox_min_lat", sa.Float(), nullable=False),
        sa.Column("bbox_max_lon", sa.Float(), nullable=False),
        sa.Column("bbox_max_lat", sa.Float(), nullable=False),
        sa.Column("area_km2", sa.Float(), nullable=True),
        sa.Column("observation_start_date", sa.Date(), nullable=True),
        sa.Column("observation_end_date", sa.Date(), nullable=True),
        sa.Column("floodvision_job_ref", sa.String(length=64), nullable=True),
        sa.Column("superseded_by_footprint_id", sa.Integer(), nullable=True),
        sa.Column("is_simulated", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "mapping_method IN ('OFFICIAL_SURVEY', 'SAR_SATELLITE', "
            "'OPTICAL_SATELLITE', 'REPORTED_APPROX_AREA', 'DIGITIZED_ARCHIVE', "
            "'SIMULATED_MODEL')",
            name=op.f("ck_flood_footprints_mapping_method"),
        ),
        sa.CheckConstraint(
            "evidence_class IN ('HISTORICAL_DOCUMENTED', 'SATELLITE_DERIVED', "
            "'ANALYTICAL_ESTIMATE', 'SIMULATED_DEMO')",
            name=op.f("ck_flood_footprints_evidence_class"),
        ),
        sa.CheckConstraint(
            "confidence_tier IN ('HIGH', 'MODERATE', 'LOW', 'UNKNOWN')",
            name=op.f("ck_flood_footprints_confidence_tier"),
        ),
        sa.CheckConstraint(
            "verification_status IN ('PENDING_VERIFICATION', 'VERIFIED', "
            "'APPROXIMATE_REFERENCE', 'DISPUTED', 'REJECTED', 'SUPERSEDED')",
            name=op.f("ck_flood_footprints_verification_status"),
        ),
        sa.CheckConstraint(
            "geometry_type IN ('Polygon', 'MultiPolygon')",
            name=op.f("ck_flood_footprints_geometry_type"),
        ),
        sa.CheckConstraint(
            "bbox_min_lon >= -180.0 AND bbox_max_lon <= 180.0 AND bbox_min_lon <= bbox_max_lon",
            name=op.f("ck_flood_footprints_bbox_lon_range"),
        ),
        sa.CheckConstraint(
            "bbox_min_lat >= -90.0 AND bbox_max_lat <= 90.0 AND bbox_min_lat <= bbox_max_lat",
            name=op.f("ck_flood_footprints_bbox_lat_range"),
        ),
        sa.CheckConstraint(
            "area_km2 IS NULL OR area_km2 >= 0.0",
            name=op.f("ck_flood_footprints_non_negative_area"),
        ),
        sa.CheckConstraint(
            "observation_start_date IS NULL OR observation_end_date IS NULL OR "
            "observation_end_date >= observation_start_date",
            name=op.f("ck_flood_footprints_obs_date_order"),
        ),
        sa.CheckConstraint(
            "superseded_by_footprint_id IS NULL OR superseded_by_footprint_id != id",
            name=op.f("ck_flood_footprints_not_self_superseded"),
        ),
        sa.ForeignKeyConstraint(
            ["event_id"],
            ["flood_events.id"],
            name=op.f("fk_flood_footprints_event_id_flood_events"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["event_sources.id"],
            name=op.f("fk_flood_footprints_source_id_event_sources"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["superseded_by_footprint_id"],
            ["flood_footprints.id"],
            name=op.f("fk_flood_footprints_superseded_by_footprint_id_flood_footprints"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_flood_footprints")),
    )
    op.create_index(
        op.f("ix_flood_footprints_footprint_code"),
        "flood_footprints",
        ["footprint_code"],
        unique=True,
    )
    op.create_index(
        op.f("ix_flood_footprints_event_id"),
        "flood_footprints",
        ["event_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_flood_footprints_source_id"),
        "flood_footprints",
        ["source_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_flood_footprints_mapping_method"),
        "flood_footprints",
        ["mapping_method"],
        unique=False,
    )
    op.create_index(
        op.f("ix_flood_footprints_verification_status"),
        "flood_footprints",
        ["verification_status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_flood_footprints_is_simulated"),
        "flood_footprints",
        ["is_simulated"],
        unique=False,
    )
    op.create_index(
        "ix_flood_footprints_bbox_lon",
        "flood_footprints",
        ["bbox_min_lon", "bbox_max_lon"],
        unique=False,
    )
    op.create_index(
        "ix_flood_footprints_bbox_lat",
        "flood_footprints",
        ["bbox_min_lat", "bbox_max_lat"],
        unique=False,
    )

    op.create_table(
        "event_complaint_links",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("event_id", sa.Integer(), nullable=False),
        sa.Column("complaint_id", sa.Integer(), nullable=False),
        sa.Column("link_basis", sa.String(length=32), nullable=False),
        sa.Column("verification_status", sa.String(length=24), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=True),
        sa.Column("linked_by", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "link_basis IN ('MANUAL_CURATED', 'CITIZEN_REFERENCED', "
            "'AUTHORITY_TRIAGED', 'SPATIOTEMPORAL_CANDIDATE')",
            name=op.f("ck_event_complaint_links_link_basis"),
        ),
        sa.CheckConstraint(
            "verification_status IN ('PROPOSED', 'VERIFIED', 'DISPUTED', 'REJECTED')",
            name=op.f("ck_event_complaint_links_verification_status"),
        ),
        sa.ForeignKeyConstraint(
            ["complaint_id"],
            ["complaints.id"],
            name=op.f("fk_event_complaint_links_complaint_id_complaints"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["event_id"],
            ["flood_events.id"],
            name=op.f("fk_event_complaint_links_event_id_flood_events"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_event_complaint_links")),
        sa.UniqueConstraint(
            "event_id",
            "complaint_id",
            name="uq_event_complaint_links_event_complaint",
        ),
    )
    op.create_index(
        op.f("ix_event_complaint_links_event_id"),
        "event_complaint_links",
        ["event_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_event_complaint_links_complaint_id"),
        "event_complaint_links",
        ["complaint_id"],
        unique=False,
    )

    op.create_table(
        "event_revision_history",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("event_id", sa.Integer(), nullable=False),
        sa.Column("revision_number", sa.Integer(), nullable=False),
        sa.Column("change_type", sa.String(length=24), nullable=False),
        sa.Column("changed_fields_json", sa.JSON(), nullable=False),
        sa.Column("previous_snapshot_json", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("new_snapshot_json", sa.JSON(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("changed_by", sa.String(length=120), nullable=True),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "revision_number > 0",
            name=op.f("ck_event_revision_history_revision_positive"),
        ),
        sa.CheckConstraint(
            "change_type IN ('CREATED', 'CORRECTION', 'VERIFICATION_CHANGE', 'SUPERSEDED')",
            name=op.f("ck_event_revision_history_change_type"),
        ),
        sa.CheckConstraint(
            "change_type = 'CREATED' OR previous_snapshot_json IS NOT NULL",
            name=op.f("ck_event_revision_history_previous_snapshot_required"),
        ),
        sa.ForeignKeyConstraint(
            ["event_id"],
            ["flood_events.id"],
            name=op.f("fk_event_revision_history_event_id_flood_events"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_event_revision_history")),
        sa.UniqueConstraint(
            "event_id",
            "revision_number",
            name="uq_event_revision_history_event_rev",
        ),
    )
    op.create_index(
        op.f("ix_event_revision_history_event_id"),
        "event_revision_history",
        ["event_id"],
        unique=False,
    )
    op.create_index(
        "ix_event_revision_history_event_rev",
        "event_revision_history",
        ["event_id", "revision_number"],
        unique=False,
    )


def downgrade() -> None:
    """Drop Monsoon Memory tables in reverse dependency order without altering CivicEye."""
    op.drop_index("ix_event_revision_history_event_rev", table_name="event_revision_history")
    op.drop_index(op.f("ix_event_revision_history_event_id"), table_name="event_revision_history")
    op.drop_table("event_revision_history")

    op.drop_index(op.f("ix_event_complaint_links_complaint_id"), table_name="event_complaint_links")
    op.drop_index(op.f("ix_event_complaint_links_event_id"), table_name="event_complaint_links")
    op.drop_table("event_complaint_links")

    op.drop_index("ix_flood_footprints_bbox_lat", table_name="flood_footprints")
    op.drop_index("ix_flood_footprints_bbox_lon", table_name="flood_footprints")
    op.drop_index(op.f("ix_flood_footprints_is_simulated"), table_name="flood_footprints")
    op.drop_index(op.f("ix_flood_footprints_verification_status"), table_name="flood_footprints")
    op.drop_index(op.f("ix_flood_footprints_mapping_method"), table_name="flood_footprints")
    op.drop_index(op.f("ix_flood_footprints_source_id"), table_name="flood_footprints")
    op.drop_index(op.f("ix_flood_footprints_event_id"), table_name="flood_footprints")
    op.drop_index(op.f("ix_flood_footprints_footprint_code"), table_name="flood_footprints")
    op.drop_table("flood_footprints")

    op.drop_index("ix_environmental_observations_event_param", table_name="environmental_observations")
    op.drop_index(
        "ix_environmental_observations_station_param_time",
        table_name="environmental_observations",
    )
    op.drop_index(op.f("ix_environmental_observations_is_simulated"), table_name="environmental_observations")
    op.drop_index(op.f("ix_environmental_observations_qc_status"), table_name="environmental_observations")
    op.drop_index(op.f("ix_environmental_observations_observed_at"), table_name="environmental_observations")
    op.drop_index(op.f("ix_environmental_observations_parameter"), table_name="environmental_observations")
    op.drop_index(op.f("ix_environmental_observations_source_id"), table_name="environmental_observations")
    op.drop_index(op.f("ix_environmental_observations_event_id"), table_name="environmental_observations")
    op.drop_index(op.f("ix_environmental_observations_station_id"), table_name="environmental_observations")
    op.drop_table("environmental_observations")

    op.drop_index(op.f("ix_event_source_links_source_id"), table_name="event_source_links")
    op.drop_index(op.f("ix_event_source_links_event_id"), table_name="event_source_links")
    op.drop_table("event_source_links")

    op.drop_index("ix_environmental_stations_coords", table_name="environmental_stations")
    op.drop_index(op.f("ix_environmental_stations_city_name"), table_name="environmental_stations")
    op.drop_index(op.f("ix_environmental_stations_station_type"), table_name="environmental_stations")
    op.drop_index(op.f("ix_environmental_stations_provider"), table_name="environmental_stations")
    op.drop_table("environmental_stations")

    op.drop_index(op.f("ix_event_sources_reliability_tier"), table_name="event_sources")
    op.drop_index(op.f("ix_event_sources_source_type"), table_name="event_sources")
    op.drop_index(op.f("ix_event_sources_publisher"), table_name="event_sources")
    op.drop_index(op.f("ix_event_sources_source_code"), table_name="event_sources")
    op.drop_table("event_sources")

    op.drop_index("ix_flood_events_authority_dates", table_name="flood_events")
    op.drop_index("ix_flood_events_city_year", table_name="flood_events")
    op.drop_index(op.f("ix_flood_events_is_simulated"), table_name="flood_events")
    op.drop_index(op.f("ix_flood_events_verification_status"), table_name="flood_events")
    op.drop_index(op.f("ix_flood_events_event_year"), table_name="flood_events")
    op.drop_index(op.f("ix_flood_events_date_precision"), table_name="flood_events")
    op.drop_index(op.f("ix_flood_events_authority_code"), table_name="flood_events")
    op.drop_index(op.f("ix_flood_events_city_name"), table_name="flood_events")
    op.drop_index(op.f("ix_flood_events_hazard_type"), table_name="flood_events")
    op.drop_index(op.f("ix_flood_events_reference_code"), table_name="flood_events")
    op.drop_table("flood_events")
