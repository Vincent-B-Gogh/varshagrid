"""Isolated SQLite tests for the curated Pune Monsoon Memory seed importer."""

from contextlib import closing
from io import StringIO
from pathlib import Path
import sqlite3
import sys

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.monsoon_models import (  # noqa: E402
    EventRevisionHistory,
    EventSource,
    EventSourceLink,
    FloodEvent,
    FloodFootprint,
)
from app.services.monsoon_queries import (  # noqa: E402
    get_public_pune_event_detail,
    list_public_pune_events,
    list_public_pune_timeline,
)
from scripts.seed_monsoon_events import (  # noqa: E402
    CONFIRM_TOKEN,
    DEFAULT_SEED_FILE,
    SeedConflictError,
    SeedImportError,
    SeedMigrationError,
    main as seed_cli_main,
    mask_database_url,
    run_seed_import,
)


def _migrate_temp_db(db_file: Path, revision: str = "head") -> str:
    db_url = f"sqlite:///{db_file.as_posix()}"
    cfg = Config(str(BACKEND_DIR / "alembic.ini"), stdout=StringIO())
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, revision)
    return db_url


def _seed_civiceye_row(db_file: Path) -> None:
    with closing(sqlite3.connect(db_file)) as raw:
        raw.execute("PRAGMA foreign_keys=ON")
        raw.execute(
            """
            INSERT INTO complaints (
                id, reference_code, category, description, severity, status,
                latitude, longitude, jurisdiction, ward_name, submitted_at, updated_at
            ) VALUES (
                101, 'UE-PMC-2026-0101', 'waterlogging', 'Existing CivicEye record',
                'HIGH', 'SUBMITTED', 18.5204, 73.8567, 'PMC', 'Kasba - Vishrambagwada',
                '2026-07-01T10:00:00Z', '2026-07-01T10:00:00Z'
            )
            """
        )
        raw.execute(
            """
            INSERT INTO complaint_status_history (
                complaint_id, from_status, to_status, note, changed_at
            ) VALUES (101, NULL, 'SUBMITTED', 'Initial report', '2026-07-01T10:00:00Z')
            """
        )
        raw.commit()


def _table_counts(db_url: str) -> dict[str, int]:
    eng = create_engine(db_url, connect_args={"check_same_thread": False}, future=True)
    SessionLocal = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    try:
        with SessionLocal() as session:
            return {
                "events": int(session.scalar(select(func.count(FloodEvent.id))) or 0),
                "sources": int(session.scalar(select(func.count(EventSource.id))) or 0),
                "links": int(session.scalar(select(func.count(EventSourceLink.id))) or 0),
                "revisions": int(
                    session.scalar(select(func.count(EventRevisionHistory.id))) or 0
                ),
                "footprints": int(session.scalar(select(func.count(FloodFootprint.id))) or 0),
            }
    finally:
        eng.dispose()


def test_dry_run_creates_no_records_and_masks_credentials(tmp_path: Path):
    db_file = tmp_path / "seed_dry_run.db"
    db_url = _migrate_temp_db(db_file, "head")

    summary = run_seed_import(
        seed_file=DEFAULT_SEED_FILE,
        database_url=db_url,
        apply=False,
    )

    assert summary.dry_run is True
    assert summary.alembic_revision == "0002"
    assert summary.events_created == ["MM-PMR-2019-0001", "MM-PMC-2024-0001"]
    assert len(summary.sources_created) == 7
    assert summary.links_created == 7
    assert summary.links_verified == 7
    assert _table_counts(db_url) == {
        "events": 0,
        "sources": 0,
        "links": 0,
        "revisions": 0,
        "footprints": 0,
    }

    masked = mask_database_url("postgresql+psycopg://curator:supersecret@db.internal:5432/urban_eye")
    assert "supersecret" not in masked
    assert "***" in masked


def test_apply_without_confirm_token_refuses_writes(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    db_file = tmp_path / "seed_confirm.db"
    db_url = _migrate_temp_db(db_file, "head")

    rc = seed_cli_main(["--database-url", db_url, "--apply"])
    assert rc == 1
    captured = capsys.readouterr()
    assert CONFIRM_TOKEN in captured.err
    assert _table_counts(db_url)["events"] == 0


def test_first_apply_imports_curated_events_sources_revisions_and_no_footprints(tmp_path: Path):
    db_file = tmp_path / "seed_apply.db"
    db_url = _migrate_temp_db(db_file, "head")
    _seed_civiceye_row(db_file)

    rc = seed_cli_main(
        ["--database-url", db_url, "--apply", "--confirm", CONFIRM_TOKEN]
    )
    assert rc == 0

    assert _table_counts(db_url) == {
        "events": 2,
        "sources": 7,
        "links": 7,
        "revisions": 4,
        "footprints": 0,
    }

    eng = create_engine(db_url, connect_args={"check_same_thread": False}, future=True)
    SessionLocal = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    try:
        with SessionLocal() as session:
            evt_2019 = session.scalar(
                select(FloodEvent).where(FloodEvent.reference_code == "MM-PMR-2019-0001")
            )
            evt_2024 = session.scalar(
                select(FloodEvent).where(FloodEvent.reference_code == "MM-PMC-2024-0001")
            )
            assert evt_2019 is not None and evt_2024 is not None

            assert evt_2019.authority_code == "PMR"
            assert evt_2019.date_precision == "APPROXIMATE_DATE"
            assert evt_2019.date_label == "4\u20136 August 2019 (approx.)"
            assert evt_2019.verification_status == "PARTIALLY_VERIFIED"
            assert evt_2019.severity is None
            assert evt_2019.primary_ward_name is None
            assert evt_2019.affected_wards_json is None
            assert evt_2019.centroid_lat is None and evt_2019.centroid_lon is None
            assert len(evt_2019.source_links) == 3
            assert all(lk.link_verification_status == "VERIFIED" for lk in evt_2019.source_links)
            assert [r.change_type for r in evt_2019.revisions] == [
                "CREATED",
                "VERIFICATION_CHANGE",
            ]

            assert evt_2024.authority_code == "PMC"
            assert evt_2024.date_precision == "EXACT_DATE"
            assert evt_2024.date_label == "25 July 2024"
            assert evt_2024.verification_status == "VERIFIED"
            assert evt_2024.severity is None
            assert evt_2024.primary_ward_name is None
            assert evt_2024.affected_wards_json is None
            assert evt_2024.centroid_lat is None and evt_2024.centroid_lon is None
            assert len(evt_2024.source_links) == 4
            assert all(lk.link_verification_status == "VERIFIED" for lk in evt_2024.source_links)
            assert [r.change_type for r in evt_2024.revisions] == [
                "CREATED",
                "VERIFICATION_CHANGE",
            ]

            imd_report = session.scalar(
                select(EventSource).where(EventSource.source_code == "SRC-IMD-MONSOON-2024")
            )
            assert imd_report is not None
            assert imd_report.publication_date_precision == "EXACT_DATE"
            assert str(imd_report.publication_date) == "2025-03-06"
            assert imd_report.url == "https://imdpune.gov.in/Reports/Monsoon_Report/monsoon_report_2024.pdf"
            assert imd_report.reliability_tier == "PRIMARY_OFFICIAL"
            assert imd_report.access_restriction == "COPYRIGHT_CITATION_ONLY"

            created_revs = int(
                session.scalar(
                    select(func.count(EventRevisionHistory.id)).where(
                        EventRevisionHistory.change_type == "CREATED"
                    )
                )
                or 0
            )
            ver_revs = int(
                session.scalar(
                    select(func.count(EventRevisionHistory.id)).where(
                        EventRevisionHistory.change_type == "VERIFICATION_CHANGE"
                    )
                )
                or 0
            )
            assert created_revs == 2
            assert ver_revs == 2

            # Verify public query endpoints consume seeded data cleanly without footprints
            listed = list_public_pune_events(session)
            assert listed.total == 2
            timeline = list_public_pune_timeline(session)
            assert [t.reference_code for t in timeline] == [
                "MM-PMR-2019-0001",
                "MM-PMC-2024-0001",
            ]
            assert all(t.has_verified_footprint is False for t in timeline)
            detail_2024 = get_public_pune_event_detail(session, "MM-PMC-2024-0001")
            assert detail_2024.footprint_count == 0
            assert len(detail_2024.sources) == 4
    finally:
        eng.dispose()

    # Confirm pre-existing CivicEye records remained completely untouched
    with closing(sqlite3.connect(db_file)) as raw:
        row = raw.execute(
            "SELECT reference_code, status FROM complaints WHERE id = 101"
        ).fetchone()
        hist_count = raw.execute(
            "SELECT COUNT(*) FROM complaint_status_history WHERE complaint_id = 101"
        ).fetchone()[0]
    assert row == ("UE-PMC-2026-0101", "SUBMITTED")
    assert hist_count == 1


def test_re_running_identical_seed_is_idempotent_unchanged(tmp_path: Path):
    db_file = tmp_path / "seed_idempotent.db"
    db_url = _migrate_temp_db(db_file, "head")

    first = run_seed_import(
        seed_file=DEFAULT_SEED_FILE,
        database_url=db_url,
        apply=True,
        confirm_token=CONFIRM_TOKEN,
    )
    assert len(first.events_created) == 2

    second = run_seed_import(
        seed_file=DEFAULT_SEED_FILE,
        database_url=db_url,
        apply=True,
        confirm_token=CONFIRM_TOKEN,
    )
    assert second.events_created == []
    assert second.events_unchanged == ["MM-PMR-2019-0001", "MM-PMC-2024-0001"]
    assert second.sources_created == []
    assert len(second.sources_unchanged) == 7
    assert second.links_created == 0
    assert _table_counts(db_url) == {
        "events": 2,
        "sources": 7,
        "links": 7,
        "revisions": 4,
        "footprints": 0,
    }


def test_conflicting_existing_event_or_source_fails_safely_without_overwrite(tmp_path: Path):
    db_file = tmp_path / "seed_conflict.db"
    db_url = _migrate_temp_db(db_file, "head")

    run_seed_import(
        seed_file=DEFAULT_SEED_FILE,
        database_url=db_url,
        apply=True,
        confirm_token=CONFIRM_TOKEN,
    )

    # Simulate curator edit on existing event summary
    with closing(sqlite3.connect(db_file)) as raw:
        raw.execute(
            "UPDATE flood_events SET summary = 'Curator edited summary text.' WHERE reference_code = 'MM-PMC-2024-0001'"
        )
        raw.commit()

    with pytest.raises(SeedConflictError, match="MM-PMC-2024-0001"):
        run_seed_import(
            seed_file=DEFAULT_SEED_FILE,
            database_url=db_url,
            apply=True,
            confirm_token=CONFIRM_TOKEN,
        )

    # Curator edit must remain intact; revert summary then test conflicting source metadata
    with closing(sqlite3.connect(db_file)) as raw:
        summary_val = raw.execute(
            "SELECT summary FROM flood_events WHERE reference_code = 'MM-PMC-2024-0001'"
        ).fetchone()[0]
        assert summary_val == "Curator edited summary text."
        raw.execute(
            "UPDATE event_sources SET title = 'Curator edited source title' WHERE source_code = 'SRC-IE-2019-0805'"
        )
        raw.commit()

    with pytest.raises(SeedConflictError, match="SRC-IE-2019-0805"):
        run_seed_import(
            seed_file=DEFAULT_SEED_FILE,
            database_url=db_url,
            apply=True,
            confirm_token=CONFIRM_TOKEN,
        )

    with closing(sqlite3.connect(db_file)) as raw:
        src_title = raw.execute(
            "SELECT title FROM event_sources WHERE source_code = 'SRC-IE-2019-0805'"
        ).fetchone()[0]
    assert src_title == "Curator edited source title"


def test_partial_import_failure_rolls_back_entire_batch(tmp_path: Path):
    db_file = tmp_path / "seed_rollback.db"
    db_url = _migrate_temp_db(db_file, "head")

    def _boom_after_first(_session, ref_code: str) -> None:
        if ref_code == "MM-PMR-2019-0001":
            raise SeedImportError("Simulated mid-batch failure after Event 1")

    with pytest.raises(SeedImportError, match="Simulated mid-batch failure"):
        run_seed_import(
            seed_file=DEFAULT_SEED_FILE,
            database_url=db_url,
            apply=True,
            confirm_token=CONFIRM_TOKEN,
            _after_event_hook=_boom_after_first,
        )

    assert _table_counts(db_url) == {
        "events": 0,
        "sources": 0,
        "links": 0,
        "revisions": 0,
        "footprints": 0,
    }


def test_missing_migration_0002_refuses_writes_without_upgrading(tmp_path: Path):
    db_file = tmp_path / "seed_rev_0001.db"
    db_url = _migrate_temp_db(db_file, "0001")
    _seed_civiceye_row(db_file)

    with pytest.raises(SeedMigrationError, match="0002"):
        run_seed_import(
            seed_file=DEFAULT_SEED_FILE,
            database_url=db_url,
            apply=True,
            confirm_token=CONFIRM_TOKEN,
        )

    # Verify Alembic revision stayed at 0001 and CivicEye record survived
    with closing(sqlite3.connect(db_file)) as raw:
        rev = raw.execute("SELECT version_num FROM alembic_version").fetchone()[0]
        complaint_ref = raw.execute(
            "SELECT reference_code FROM complaints WHERE id = 101"
        ).fetchone()[0]
    assert rev == "0001"
    assert complaint_ref == "UE-PMC-2026-0101"
