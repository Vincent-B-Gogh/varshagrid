"""Alembic lifecycle, schema parity, and existing-data preservation tests for 0002."""

from contextlib import closing, redirect_stdout
from io import StringIO
from pathlib import Path
import sqlite3
import subprocess
import sys

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.runtime.migration import MigrationContext as RuntimeMigrationContext
import pytest
from sqlalchemy import create_engine, inspect

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


MONSOON_TABLES = {
    "flood_events",
    "event_sources",
    "event_source_links",
    "environmental_stations",
    "environmental_observations",
    "flood_footprints",
    "event_complaint_links",
    "event_revision_history",
}


def _make_cfg(db_file: Path, *, stdout: StringIO | None = None) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"), stdout=stdout or StringIO())
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file.as_posix()}")
    return cfg


def test_monsoon_migration_0001_to_0002_lifecycle_indexes_and_downgrade(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    db_file = tmp_path / "monsoon_lifecycle.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    cfg = _make_cfg(db_file)
    command.upgrade(cfg, "0001")

    # Seed pre-existing CivicEye data at 0001 before upgrading to 0002
    with closing(sqlite3.connect(db_file)) as raw:
        raw.execute("PRAGMA foreign_keys=ON")
        raw.execute(
            """
            INSERT INTO complaints (
                id, reference_code, category, description, severity, status,
                latitude, longitude, jurisdiction, ward_name, submitted_at, updated_at
            ) VALUES (
                42, 'UE-PMC-2026-0042', 'waterlogging',
                'Existing CivicEye row preserved across 0001->0002->0001.',
                'HIGH', 'VERIFIED', 18.5204, 73.8567, 'PMC', 'Kasba Vishrambagwada',
                '2026-12-01T08:00:00+00:00', '2026-12-01T09:00:00+00:00'
            )
            """
        )
        raw.execute(
            """
            INSERT INTO complaint_status_history (
                id, complaint_id, from_status, to_status, note, changed_at
            ) VALUES (
                100, 42, 'SUBMITTED', 'VERIFIED', 'Verified before 0002.', '2026-12-01T09:00:00+00:00'
            )
            """
        )
        raw.commit()

    # Upgrade 0001 -> 0002
    command.upgrade(cfg, "head")
    command.check(cfg)

    engine = create_engine(db_url, future=True)
    try:
        insp = inspect(engine)
        tables = set(insp.get_table_names())
        assert MONSOON_TABLES <= tables
        assert {"complaints", "complaint_status_history", "alembic_version"} <= tables

        with engine.connect() as conn:
            assert RuntimeMigrationContext.configure(conn).get_current_revision() == "0002"

        # Verify CivicEye baseline tables remain unchanged
        assert len(insp.get_columns("complaints")) == 15
        assert len(insp.get_columns("complaint_status_history")) == 7
        assert len(insp.get_indexes("complaints")) == 6
        assert len(insp.get_indexes("complaint_status_history")) == 1

        # Verify key indexes on Monsoon tables
        fe_indexes = {i["name"]: i for i in insp.get_indexes("flood_events")}
        assert fe_indexes["ix_flood_events_reference_code"]["unique"] == 1
        assert fe_indexes["ix_flood_events_city_year"]["column_names"] == [
            "city_name",
            "event_year",
        ]
        assert fe_indexes["ix_flood_events_authority_dates"]["column_names"] == [
            "authority_code",
            "start_date",
            "end_date",
        ]
        for idx_name in (
            "ix_flood_events_city_name",
            "ix_flood_events_authority_code",
            "ix_flood_events_event_year",
            "ix_flood_events_hazard_type",
            "ix_flood_events_verification_status",
            "ix_flood_events_date_precision",
            "ix_flood_events_is_simulated",
        ):
            assert idx_name in fe_indexes

        es_indexes = {i["name"]: i for i in insp.get_indexes("event_sources")}
        assert es_indexes["ix_event_sources_source_code"]["unique"] == 1
        assert {"ix_event_sources_publisher", "ix_event_sources_source_type", "ix_event_sources_reliability_tier"} <= set(es_indexes)

        stn_uqs = {u["name"]: u["column_names"] for u in insp.get_unique_constraints("environmental_stations")}
        assert stn_uqs["uq_environmental_stations_provider_code"] == ["provider", "station_code"]
        assert "ix_environmental_stations_coords" in {i["name"] for i in insp.get_indexes("environmental_stations")}

        obs_indexes = {i["name"]: i for i in insp.get_indexes("environmental_observations")}
        assert obs_indexes["ix_environmental_observations_station_param_time"]["column_names"] == [
            "station_id",
            "parameter",
            "observed_at",
        ]
        assert obs_indexes["ix_environmental_observations_event_param"]["column_names"] == [
            "event_id",
            "parameter",
        ]

        fp_indexes = {i["name"]: i for i in insp.get_indexes("flood_footprints")}
        assert fp_indexes["ix_flood_footprints_footprint_code"]["unique"] == 1
        assert fp_indexes["ix_flood_footprints_bbox_lon"]["column_names"] == [
            "bbox_min_lon",
            "bbox_max_lon",
        ]
        assert fp_indexes["ix_flood_footprints_bbox_lat"]["column_names"] == [
            "bbox_min_lat",
            "bbox_max_lat",
        ]

        rev_indexes = {i["name"]: i for i in insp.get_indexes("event_revision_history")}
        assert rev_indexes["ix_event_revision_history_event_rev"]["column_names"] == [
            "event_id",
            "revision_number",
        ]
    finally:
        engine.dispose()

    # Pre-existing CivicEye rows must survive 0001 -> 0002 unchanged
    with closing(sqlite3.connect(db_file)) as raw:
        assert raw.execute(
            "SELECT reference_code, status, ward_name FROM complaints WHERE id = 42"
        ).fetchone() == ("UE-PMC-2026-0042", "VERIFIED", "Kasba Vishrambagwada")
        assert raw.execute(
            "SELECT complaint_id, from_status, to_status FROM complaint_status_history WHERE id = 100"
        ).fetchone() == (42, "SUBMITTED", "VERIFIED")

    # Downgrade 0002 -> 0001 removes Monsoon tables while preserving CivicEye schema & data
    command.downgrade(cfg, "0001")
    engine = create_engine(db_url, future=True)
    try:
        tables_after_down = set(inspect(engine).get_table_names())
        assert tables_after_down.isdisjoint(MONSOON_TABLES)
        assert {"complaints", "complaint_status_history", "alembic_version"} <= tables_after_down
        with engine.connect() as conn:
            assert RuntimeMigrationContext.configure(conn).get_current_revision() == "0001"
    finally:
        engine.dispose()

    with closing(sqlite3.connect(db_file)) as raw:
        assert raw.execute(
            "SELECT reference_code, status FROM complaints WHERE id = 42"
        ).fetchone() == ("UE-PMC-2026-0042", "VERIFIED")
        assert raw.execute(
            "SELECT to_status FROM complaint_status_history WHERE id = 100"
        ).fetchone() == ("VERIFIED",)

    # Re-upgrade 0001 -> 0002 cleanly with zero drift
    command.upgrade(cfg, "head")
    command.check(cfg)


def test_monsoon_metadata_parity_and_side_effect_free_registration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    from app.base import Base
    import app.models  # noqa: F401
    import app.monsoon_models  # noqa: F401

    assert MONSOON_TABLES <= set(Base.metadata.tables.keys())

    # Subprocess registration probe confirms zero app.db import side effects
    probe = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys; sys.path.insert(0, r'" + str(BACKEND_DIR) + "'); "
                "from app.base import Base; import app.models; "
                "assert 'app.db' not in sys.modules; "
                "assert "
                + repr(MONSOON_TABLES)
                + " <= set(Base.metadata.tables.keys())"
            ),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert probe.returncode == 0

    db_file = tmp_path / "monsoon_parity.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    cfg = _make_cfg(db_file)
    command.upgrade(cfg, "head")
    command.check(cfg)

    engine = create_engine(db_url, future=True)
    try:
        with engine.connect() as conn:
            mc = MigrationContext.configure(
                conn,
                opts={
                    "compare_type": True,
                    "compare_server_default": False,
                    "render_as_batch": True,
                },
            )
            diffs = compare_metadata(mc, Base.metadata)
            assert diffs == []
    finally:
        engine.dispose()

    # Verify offline PostgreSQL DDL generation covers all 8 tables without SQLite PRAGMAs
    pg_buf = StringIO()
    pg_cfg = Config(str(BACKEND_DIR / "alembic.ini"), stdout=pg_buf)
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://example/urban_eye")
    with redirect_stdout(pg_buf):
        command.upgrade(pg_cfg, "0001:0002", sql=True)
    sql_out = pg_buf.getvalue()
    for table_name in MONSOON_TABLES:
        assert f"CREATE TABLE {table_name}" in sql_out
    assert "PRAGMA" not in sql_out
