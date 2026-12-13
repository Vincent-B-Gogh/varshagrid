"""ORM and database-constraint tests for the Monsoon Memory relational schema."""

from datetime import date, datetime, timezone
from pathlib import Path
import sqlite3
import sys

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.models import Complaint, ComplaintStatusHistory  # noqa: E402
from app.monsoon_models import (  # noqa: E402
    EnvironmentalObservation,
    EnvironmentalStation,
    EventComplaintLink,
    EventRevisionHistory,
    EventSource,
    EventSourceLink,
    FloodEvent,
    FloodFootprint,
)


@pytest.fixture()
def monsoon_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Create an isolated SQLite DB upgraded to revision 0002 with FK enforcement."""
    db_file = tmp_path / "monsoon_models.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    engine = create_engine(db_url, future=True)

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    SessionFactory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    try:
        yield engine, SessionFactory, db_file
    finally:
        engine.dispose()


def _make_event(
    ref: str = "MM-EX-2024-0001",
    *,
    date_precision: str = "EXACT_DATE",
    start_date: date | None = date(2024, 7, 25),
    end_date: date | None = date(2024, 7, 25),
    event_year: int | None = 2024,
    date_label: str = "25 Jul 2024",
    centroid_lat: float | None = 18.5204,
    centroid_lon: float | None = 73.8567,
    is_simulated: bool = True,
) -> FloodEvent:
    return FloodEvent(
        reference_code=ref,
        title="Synthetic Monsoon Episode",
        summary="Synthetic test record for schema validation.",
        hazard_type="RIVERINE",
        severity="MODERATE",
        country_code="IN",
        state_name="Maharashtra",
        city_name="ExampleCity",
        authority_code="EX-AUTH",
        primary_ward_name="Ward 1",
        affected_wards_json=["Ward 1", "Ward 2"],
        centroid_lat=centroid_lat,
        centroid_lon=centroid_lon,
        date_precision=date_precision,
        start_date=start_date,
        end_date=end_date,
        event_year=event_year,
        monsoon_year=event_year,
        date_label=date_label,
        evidence_class="SIMULATED_DEMO",
        verification_status="PENDING_VERIFICATION",
        is_simulated=is_simulated,
    )


def _make_source(code: str = "SRC-EX-2024-001", url: str | None = None) -> EventSource:
    return EventSource(
        source_code=code,
        title="Synthetic Archival Report",
        publisher="Example Hydromet Agency",
        source_type="OFFICIAL_REPORT",
        url=url,
        document_ref="EX-DOC-1",
        publication_date=date(2024, 8, 1),
        publication_date_precision="MONTH_YEAR",
        reliability_tier="PRIMARY_OFFICIAL",
        verification_status="CATALOGED_UNREVIEWED",
        access_restriction="PUBLIC",
    )


def _make_station(provider: str = "EX_MET", code: str = "STN_01") -> EnvironmentalStation:
    return EnvironmentalStation(
        provider=provider,
        station_code=code,
        name="Example Observatory",
        station_type="RAINGAUGE_AWS",
        country_code="IN",
        state_name="Maharashtra",
        city_name="ExampleCity",
        authority_code="EX-AUTH",
        latitude=18.53,
        longitude=73.85,
        elevation_m=560.0,
    )


def test_orm_round_trip_and_relationships_across_all_eight_tables(monsoon_db):
    _engine, SessionFactory, _db_file = monsoon_db

    with SessionFactory() as db:
        ev = _make_event("MM-EX-2024-0001")
        src = _make_source("SRC-EX-001", url=None)
        stn = _make_station("EX_MET", "AWS_100")
        complaint = Complaint(
            reference_code="UE-PMC-2026-0101",
            category="waterlogging",
            description="Synthetic complaint linked in isolation test.",
            severity="HIGH",
            status="SUBMITTED",
            latitude=18.52,
            longitude=73.85,
            jurisdiction="PMC",
        )
        db.add_all([ev, src, stn, complaint])
        db.flush()

        # Multiple links from the SAME (event_id, source_id) are allowed
        link_primary = EventSourceLink(
            event_id=ev.id,
            source_id=src.id,
            citation_role="PRIMARY_BASIS",
            page_or_section="Table 1, p. 3",
            evidence_description="Primary episode listing.",
        )
        link_contradict = EventSourceLink(
            event_id=ev.id,
            source_id=src.id,
            citation_role="CONTRADICTING",
            page_or_section="Appendix B, p. 19",
            evidence_description="Conflicting depth note.",
            link_verification_status="DISPUTED",
        )

        # Observation tied to station & event, plus standalone station observation
        obs_event = EnvironmentalObservation(
            station_id=stn.id,
            event_id=ev.id,
            source_id=src.id,
            parameter="RAINFALL",
            value=112.4,
            unit="mm",
            aggregation_period="DAILY_24H",
            window_start_at=datetime(2024, 7, 24, 3, 0, tzinfo=timezone.utc),
            observed_at=datetime(2024, 7, 25, 3, 0, tzinfo=timezone.utc),
            evidence_class="SIMULATED_DEMO",
            qc_status="QC_PASSED",
            is_simulated=True,
        )
        obs_standalone = EnvironmentalObservation(
            station_id=stn.id,
            event_id=None,
            parameter="RAINFALL",
            value=4.2,
            unit="mm",
            aggregation_period="INSTANTANEOUS",
            observed_at=datetime(2024, 6, 15, 6, 0, tzinfo=timezone.utc),
            evidence_class="DIRECT_OBSERVATION",
            is_simulated=False,
        )

        fp = FloodFootprint(
            footprint_code="FP-EX-2024-0001-01",
            event_id=ev.id,
            source_id=src.id,
            title="Synthetic Approximate Extent",
            mapping_method="REPORTED_APPROX_AREA",
            evidence_class="SIMULATED_DEMO",
            confidence_tier="LOW",
            verification_status="APPROXIMATE_REFERENCE",
            spatial_accuracy_desc="Approximate synthetic polygon",
            source_crs_text="EPSG:4326",
            geometry_type="Polygon",
            geojson_geometry=(
                '{"type":"Polygon","coordinates":[[[73.84,18.51],[73.86,18.51],'
                '[73.86,18.53],[73.84,18.53],[73.84,18.51]]]}'
            ),
            bbox_min_lon=73.84,
            bbox_min_lat=18.51,
            bbox_max_lon=73.86,
            bbox_max_lat=18.53,
            area_km2=4.68,
            observation_start_date=date(2024, 7, 25),
            observation_end_date=date(2024, 7, 25),
            is_simulated=True,
        )

        comp_link = EventComplaintLink(
            event_id=ev.id,
            complaint_id=complaint.id,
            link_basis="SPATIOTEMPORAL_CANDIDATE",
            verification_status="PROPOSED",
            rationale="Synthetic co-location candidate pending curator review.",
        )

        rev1 = EventRevisionHistory(
            event_id=ev.id,
            revision_number=1,
            change_type="CREATED",
            changed_fields_json=["title", "verification_status"],
            previous_snapshot_json=None,
            new_snapshot_json={"title": ev.title, "verification_status": "PENDING_VERIFICATION"},
            reason="Initial test creation.",
            changed_by="curator_test",
        )
        rev2 = EventRevisionHistory(
            event_id=ev.id,
            revision_number=2,
            change_type="VERIFICATION_CHANGE",
            changed_fields_json=["verification_status"],
            previous_snapshot_json={"verification_status": "PENDING_VERIFICATION"},
            new_snapshot_json={"verification_status": "PARTIALLY_VERIFIED"},
            reason="Corroborated by source link.",
            changed_by="curator_test",
        )

        db.add_all([link_primary, link_contradict, obs_event, obs_standalone, fp, comp_link, rev1, rev2])
        db.commit()

    with SessionFactory() as db:
        loaded = db.query(FloodEvent).filter_by(reference_code="MM-EX-2024-0001").one()
        assert loaded.affected_wards_json == ["Ward 1", "Ward 2"]
        assert len(loaded.source_links) == 2
        assert len(loaded.footprints) == 1
        assert len(loaded.observations) == 1
        assert len(loaded.complaint_links) == 1
        assert [r.revision_number for r in loaded.revisions] == [1, 2]
        assert loaded.revisions[1].previous_snapshot_json == {
            "verification_status": "PENDING_VERIFICATION"
        }
        assert loaded.complaint_links[0].complaint.reference_code == "UE-PMC-2026-0101"

        standalone_rows = (
            db.query(EnvironmentalObservation)
            .filter(EnvironmentalObservation.event_id.is_(None))
            .all()
        )
        assert len(standalone_rows) == 1
        assert standalone_rows[0].station.station_code == "AWS_100"


def test_flood_event_temporal_coordinate_and_enum_constraints(monsoon_db):
    engine, SessionFactory, db_file = monsoon_db

    # Valid MONTH_YEAR, YEAR_ONLY, DATE_RANGE, UNKNOWN events succeed
    with SessionFactory() as db:
        db.add_all(
            [
                _make_event(
                    "MM-EX-MONTH-1",
                    date_precision="MONTH_YEAR",
                    start_date=date(2019, 9, 1),
                    end_date=date(2019, 9, 30),
                    event_year=2019,
                    date_label="Sep 2019",
                ),
                _make_event(
                    "MM-EX-YEAR-1",
                    date_precision="YEAR_ONLY",
                    start_date=date(2018, 1, 1),
                    end_date=date(2018, 12, 31),
                    event_year=2018,
                    date_label="2018",
                ),
                _make_event(
                    "MM-EX-UNK-1",
                    date_precision="UNKNOWN",
                    start_date=None,
                    end_date=None,
                    event_year=None,
                    date_label="Unknown date",
                    centroid_lat=None,
                    centroid_lon=None,
                ),
            ]
        )
        db.commit()

    # Invalid cases must raise IntegrityError at SQLite DB level
    invalid_cases = [
        # Duplicate reference_code
        dict(reference_code="MM-EX-MONTH-1"),
        # Invalid enum values
        dict(hazard_type="METEOR_IMPACT"),
        dict(severity="MEGA"),
        dict(date_precision="CENTURY"),
        dict(evidence_class="RUMOR"),
        dict(verification_status="AUTO_APPROVED"),
        # Latitude/longitude out of range or unpaired
        dict(centroid_lat=95.0, centroid_lon=73.8),
        dict(centroid_lat=18.5, centroid_lon=-181.0),
        dict(centroid_lat=18.5, centroid_lon=None),
        dict(centroid_lat=None, centroid_lon=73.8),
        # Temporal inconsistencies
        dict(
            date_precision="DATE_RANGE",
            start_date=date(2024, 7, 28),
            end_date=date(2024, 7, 25),
            event_year=2024,
        ),
        dict(
            date_precision="EXACT_DATE",
            start_date=date(2024, 7, 25),
            end_date=date(2024, 7, 26),
            event_year=2024,
        ),
        dict(
            date_precision="MONTH_YEAR",
            start_date=date(2024, 7, 1),
            end_date=date(2024, 7, 31),
            event_year=None,
        ),
        dict(
            date_precision="UNKNOWN",
            start_date=date(2024, 7, 1),
            end_date=date(2024, 7, 1),
            event_year=None,
        ),
        dict(
            date_precision="UNKNOWN",
            start_date=None,
            end_date=None,
            event_year=2024,
        ),
    ]
    for idx, overrides in enumerate(invalid_cases):
        with SessionFactory() as db:
            kwargs = dict(ref=f"MM-EX-BAD-{idx}")
            if "reference_code" in overrides:
                kwargs["ref"] = overrides["reference_code"]
            ev = _make_event(**{k: v for k, v in kwargs.items()})
            for field, val in overrides.items():
                setattr(ev, field, val)
            db.add(ev)
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()

    # Unknown date with non-null occurred_at_utc blocked directly via SQL
    with sqlite3.connect(db_file) as raw:
        raw.execute("PRAGMA foreign_keys=ON")
        with pytest.raises(sqlite3.IntegrityError):
            raw.execute(
                """
                INSERT INTO flood_events (
                    reference_code, title, summary, hazard_type, country_code,
                    state_name, city_name, authority_code, date_precision,
                    date_label, occurred_at_utc, evidence_class,
                    verification_status, is_simulated, created_at, updated_at
                ) VALUES (
                    'MM-SQL-UNK-TS', 'Bad TS', 'Summary', 'PLUVIAL', 'IN',
                    'Maharashtra', 'Pune', 'PMC', 'UNKNOWN',
                    'Unknown', '2024-07-25T10:00:00+00:00', 'SIMULATED_DEMO',
                    'PENDING_VERIFICATION', 1, '2024-07-25T10:00:00+00:00',
                    '2024-07-25T10:00:00+00:00'
                )
                """
            )
        # Self-supersession blocked directly via SQL
        ev_id = raw.execute(
            "SELECT id FROM flood_events WHERE reference_code = 'MM-EX-MONTH-1'"
        ).fetchone()[0]
        with pytest.raises(sqlite3.IntegrityError):
            raw.execute(
                "UPDATE flood_events SET superseded_by_event_id = ? WHERE id = ?",
                (ev_id, ev_id),
            )

    # Also validate raw SQL execution doesn't break engine state
    with engine.connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM flood_events")).scalar_one() == 3


def test_source_station_observation_footprint_link_and_revision_constraints(monsoon_db):
    _engine, SessionFactory, db_file = monsoon_db

    with SessionFactory() as db:
        ev = _make_event("MM-EX-CON-1")
        src = _make_source("SRC-CON-1")
        stn = _make_station("IMD", "43063")
        complaint = Complaint(
            reference_code="UE-PMC-2026-0202",
            category="blocked_stormwater_drain",
            description="Synthetic complaint for constraint tests.",
            severity="MEDIUM",
            status="SUBMITTED",
            latitude=18.51,
            longitude=73.84,
            jurisdiction="PMC",
        )
        db.add_all([ev, src, stn, complaint])
        db.commit()
        ev_id, src_id, stn_id, comp_id = ev.id, src.id, stn.id, complaint.id

    # Unique source_code & source enums
    with SessionFactory() as db:
        db.add(_make_source("SRC-CON-1"))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

    for bad_col, bad_val in [
        ("source_type", "TABLOID"),
        ("reliability_tier", "VERIFIED_TRUTH"),
        ("verification_status", "APPROVED"),
        ("access_restriction", "SECRET"),
    ]:
        with SessionFactory() as db:
            s = _make_source(f"SRC-BAD-{bad_col}")
            setattr(s, bad_col, bad_val)
            db.add(s)
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()

    # Source link enums
    for bad_col, bad_val in [
        ("citation_role", "SPECULATION"),
        ("link_verification_status", "AUTO_TRUE"),
    ]:
        with SessionFactory() as db:
            lnk = EventSourceLink(event_id=ev_id, source_id=src_id)
            setattr(lnk, bad_col, bad_val)
            db.add(lnk)
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()

    # Station uniqueness + enums + ranges
    with SessionFactory() as db:
        db.add(_make_station("IMD", "43063"))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

    for bad_col, bad_val in [
        ("station_type", "SATELLITE"),
        ("latitude", -91.0),
        ("longitude", 181.0),
    ]:
        with SessionFactory() as db:
            st_bad = _make_station("IMD", f"BAD_{bad_col}")
            setattr(st_bad, bad_col, bad_val)
            db.add(st_bad)
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()

    # Observation constraints (including finite Inf/NaN via raw SQLite, location, time windows)
    t_end = datetime(2024, 7, 25, 12, 0, tzinfo=timezone.utc)
    t_after = datetime(2024, 7, 25, 13, 0, tzinfo=timezone.utc)
    bad_obs_specs = [
        dict(parameter="WIND_SPEED", station_id=stn_id, aggregation_period="INSTANTANEOUS", window_start_at=None),
        dict(parameter="RAINFALL", station_id=stn_id, aggregation_period="ANNUAL", window_start_at=None),
        dict(parameter="RAINFALL", station_id=stn_id, aggregation_period="INSTANTANEOUS", window_start_at=t_end),
        dict(parameter="RAINFALL", station_id=stn_id, aggregation_period="HOURLY", window_start_at=None),
        dict(parameter="RAINFALL", station_id=stn_id, aggregation_period="DAILY_24H", window_start_at=t_after),
        dict(parameter="RAINFALL", station_id=None, latitude=None, longitude=None, aggregation_period="INSTANTANEOUS"),
        dict(parameter="RAINFALL", station_id=None, latitude=18.5, longitude=None, aggregation_period="INSTANTANEOUS"),
        dict(parameter="RAINFALL", station_id=None, latitude=95.0, longitude=73.8, aggregation_period="INSTANTANEOUS"),
        dict(parameter="RAINFALL", station_id=stn_id, aggregation_period="INSTANTANEOUS", qc_status="GOLD"),
    ]
    for spec in bad_obs_specs:
        with SessionFactory() as db:
            obs = EnvironmentalObservation(
                station_id=spec.get("station_id"),
                event_id=ev_id,
                parameter=spec["parameter"],
                value=10.0,
                unit="mm",
                aggregation_period=spec["aggregation_period"],
                observed_at=t_end,
                window_start_at=spec.get("window_start_at"),
                latitude=spec.get("latitude"),
                longitude=spec.get("longitude"),
                evidence_class="DIRECT_OBSERVATION",
                qc_status=spec.get("qc_status", "RAW_UNVALIDATED"),
            )
            db.add(obs)
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()

    # Non-finite Inf / -Inf / NaN value must fail directly in SQLite CHECK / NOT NULL
    with sqlite3.connect(db_file) as raw:
        raw.execute("PRAGMA foreign_keys=ON")
        for bad_val in (float("inf"), float("-inf"), float("nan")):
            with pytest.raises(sqlite3.IntegrityError):
                raw.execute(
                    """
                    INSERT INTO environmental_observations (
                        station_id, parameter, value, unit, aggregation_period,
                        observed_at, evidence_class, qc_status, is_simulated, created_at
                    ) VALUES (?, 'RAINFALL', ?, 'mm', 'INSTANTANEOUS',
                        '2024-07-25T12:00:00+00:00', 'DIRECT_OBSERVATION',
                        'RAW_UNVALIDATED', 0, '2024-07-25T12:00:00+00:00')
                    """,
                    (stn_id, bad_val),
                )

    # Localized observation without station_id succeeds when lat+lon are present
    with SessionFactory() as db:
        db.add(
            EnvironmentalObservation(
                station_id=None,
                event_id=None,
                parameter="WATER_DEPTH",
                value=0.75,
                unit="m",
                aggregation_period="UNKNOWN",
                observed_at=t_end,
                window_start_at=None,
                latitude=18.52,
                longitude=73.85,
                evidence_class="HISTORICAL_DOCUMENTED",
            )
        )
        db.commit()

    # Footprint constraints
    bad_fp_specs = [
        dict(geometry_type="GeometryCollection"),
        dict(geometry_type="Point"),
        dict(mapping_method="GUESSWORK"),
        dict(confidence_tier="CERTAIN"),
        dict(bbox_min_lon=-181.0),
        dict(bbox_max_lat=91.0),
        dict(bbox_min_lon=74.0, bbox_max_lon=73.0),
        dict(bbox_min_lat=19.0, bbox_max_lat=18.0),
        dict(area_km2=-0.01),
        dict(
            observation_start_date=date(2024, 7, 26),
            observation_end_date=date(2024, 7, 25),
        ),
    ]
    for idx, spec in enumerate(bad_fp_specs):
        with SessionFactory() as db:
            fp = FloodFootprint(
                footprint_code=f"FP-BAD-{idx}",
                event_id=ev_id,
                title="Bad footprint",
                mapping_method=spec.get("mapping_method", "SAR_SATELLITE"),
                evidence_class="SIMULATED_DEMO",
                confidence_tier=spec.get("confidence_tier", "LOW"),
                geometry_type=spec.get("geometry_type", "Polygon"),
                geojson_geometry='{"type":"Polygon","coordinates":[]}',
                bbox_min_lon=spec.get("bbox_min_lon", 73.8),
                bbox_min_lat=spec.get("bbox_min_lat", 18.5),
                bbox_max_lon=spec.get("bbox_max_lon", 73.9),
                bbox_max_lat=spec.get("bbox_max_lat", 18.6),
                area_km2=spec.get("area_km2", 1.0),
                observation_start_date=spec.get("observation_start_date"),
                observation_end_date=spec.get("observation_end_date"),
                is_simulated=True,
            )
            db.add(fp)
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()

    # Complaint link uniqueness + enums
    with SessionFactory() as db:
        db.add(
            EventComplaintLink(
                event_id=ev_id,
                complaint_id=comp_id,
                link_basis="MANUAL_CURATED",
                verification_status="VERIFIED",
            )
        )
        db.commit()

    with SessionFactory() as db:
        db.add(
            EventComplaintLink(
                event_id=ev_id,
                complaint_id=comp_id,
                link_basis="CITIZEN_REFERENCED",
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

    # Revision history constraints
    with SessionFactory() as db:
        db.add(
            EventRevisionHistory(
                event_id=ev_id,
                revision_number=1,
                change_type="CREATED",
                changed_fields_json=["title"],
                previous_snapshot_json=None,
                new_snapshot_json={"title": "Init"},
            )
        )
        db.commit()

    bad_revs = [
        # Duplicate (event_id, revision_number)
        dict(revision_number=1, change_type="CREATED", previous_snapshot_json=None),
        # revision_number <= 0
        dict(revision_number=0, change_type="CREATED", previous_snapshot_json=None),
        # Non-CREATED without previous_snapshot_json
        dict(revision_number=2, change_type="CORRECTION", previous_snapshot_json=None),
        # Invalid change_type
        dict(revision_number=2, change_type="DELETED", previous_snapshot_json={"title": "Init"}),
    ]
    for spec in bad_revs:
        with SessionFactory() as db:
            db.add(
                EventRevisionHistory(
                    event_id=ev_id,
                    revision_number=spec["revision_number"],
                    change_type=spec["change_type"],
                    changed_fields_json=["title"],
                    previous_snapshot_json=spec["previous_snapshot_json"],
                    new_snapshot_json={"title": "Updated"},
                )
            )
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()


def test_sqlite_foreign_key_restrict_cascade_and_set_null_behaviors(monsoon_db):
    _engine, SessionFactory, db_file = monsoon_db

    # Populate two isolated event graphs: ev_plain (no revisions) and ev_audited (with revision)
    with SessionFactory() as db:
        ev_plain = _make_event("MM-FK-PLAIN")
        ev_audited = _make_event("MM-FK-AUDITED")
        src_link = _make_source("SRC-FK-LNK")
        src_fp = _make_source("SRC-FK-FP")
        src_obs = _make_source("SRC-FK-OBS")
        stn = _make_station("CWC", "RIV_01")
        comp = Complaint(
            reference_code="UE-PMC-2026-0303",
            category="waterlogging",
            description="Synthetic complaint for FK cascade test.",
            severity="HIGH",
            status="SUBMITTED",
            latitude=18.52,
            longitude=73.85,
            jurisdiction="PMC",
        )
        comp_hist_row = None
        db.add_all([ev_plain, ev_audited, src_link, src_fp, src_obs, stn, comp])
        db.flush()

        comp_hist_row = ComplaintStatusHistory(
            complaint_id=comp.id,
            from_status=None,
            to_status="SUBMITTED",
            note="Baseline",
        )
        ev_plain.superseded_by_event_id = ev_audited.id
        db.add(comp_hist_row)
        db.add(
            EventSourceLink(event_id=ev_plain.id, source_id=src_link.id)
        )
        fp_new = FloodFootprint(
            footprint_code="FP-FK-NEW",
            event_id=ev_plain.id,
            source_id=src_fp.id,
            title="New FP",
            mapping_method="SAR_SATELLITE",
            evidence_class="SIMULATED_DEMO",
            confidence_tier="MODERATE",
            geometry_type="Polygon",
            geojson_geometry='{"type":"Polygon","coordinates":[[[73.8,18.5],[73.9,18.5],[73.9,18.6],[73.8,18.6],[73.8,18.5]]]}',
            bbox_min_lon=73.8,
            bbox_min_lat=18.5,
            bbox_max_lon=73.9,
            bbox_max_lat=18.6,
            is_simulated=True,
        )
        db.add(fp_new)
        db.flush()

        fp_old = FloodFootprint(
            footprint_code="FP-FK-OLD",
            event_id=ev_audited.id,
            source_id=src_fp.id,
            title="Old FP",
            mapping_method="REPORTED_APPROX_AREA",
            evidence_class="SIMULATED_DEMO",
            confidence_tier="LOW",
            geometry_type="Polygon",
            geojson_geometry='{"type":"Polygon","coordinates":[[[73.8,18.5],[73.9,18.5],[73.9,18.6],[73.8,18.6],[73.8,18.5]]]}',
            bbox_min_lon=73.8,
            bbox_min_lat=18.5,
            bbox_max_lon=73.9,
            bbox_max_lat=18.6,
            superseded_by_footprint_id=fp_new.id,
            is_simulated=True,
        )
        obs = EnvironmentalObservation(
            station_id=stn.id,
            event_id=ev_plain.id,
            source_id=src_obs.id,
            parameter="RIVER_LEVEL",
            value=214.5,
            unit="m",
            aggregation_period="INSTANTANEOUS",
            observed_at=datetime(2024, 7, 25, 9, 0, tzinfo=timezone.utc),
            evidence_class="DIRECT_OBSERVATION",
        )
        db.add_all(
            [
                fp_old,
                obs,
                EventComplaintLink(
                    event_id=ev_plain.id,
                    complaint_id=comp.id,
                    link_basis="MANUAL_CURATED",
                ),
                EventComplaintLink(
                    event_id=ev_audited.id,
                    complaint_id=comp.id,
                    link_basis="MANUAL_CURATED",
                ),
                EventRevisionHistory(
                    event_id=ev_audited.id,
                    revision_number=1,
                    change_type="CREATED",
                    changed_fields_json=["title"],
                    previous_snapshot_json=None,
                    new_snapshot_json={"title": ev_audited.title},
                ),
            ]
        )
        db.commit()
        ids = {
            "ev_plain": ev_plain.id,
            "ev_audited": ev_audited.id,
            "src_link": src_link.id,
            "src_fp": src_fp.id,
            "src_obs": src_obs.id,
            "stn": stn.id,
            "comp": comp.id,
            "obs": obs.id,
            "fp_old": fp_old.id,
        }

    with sqlite3.connect(db_file) as raw:
        raw.execute("PRAGMA foreign_keys=ON")

        # 1. RESTRICT: referenced sources, station, and event with revision history cannot be deleted
        for tbl, row_id in [
            ("event_sources", ids["src_link"]),
            ("event_sources", ids["src_fp"]),
            ("event_sources", ids["src_obs"]),
            ("environmental_stations", ids["stn"]),
            ("flood_events", ids["ev_audited"]),
        ]:
            with pytest.raises(sqlite3.IntegrityError):
                raw.execute(f"DELETE FROM {tbl} WHERE id = ?", (row_id,))

        # 2. CASCADE on complaint deletion removes event_complaint_links
        raw.execute("DELETE FROM complaints WHERE id = ?", (ids["comp"],))
        assert (
            raw.execute(
                "SELECT COUNT(*) FROM event_complaint_links WHERE complaint_id = ?",
                (ids["comp"],),
            ).fetchone()[0]
            == 0
        )

        # 3. Deleting event without revisions cascades links/footprints and SET NULLs observations + superseded FK
        raw.execute("DELETE FROM flood_events WHERE id = ?", (ids["ev_plain"],))
        assert (
            raw.execute(
                "SELECT COUNT(*) FROM event_source_links WHERE event_id = ?",
                (ids["ev_plain"],),
            ).fetchone()[0]
            == 0
        )
        assert (
            raw.execute(
                "SELECT COUNT(*) FROM flood_footprints WHERE event_id = ?",
                (ids["ev_plain"],),
            ).fetchone()[0]
            == 0
        )
        assert (
            raw.execute(
                "SELECT event_id FROM environmental_observations WHERE id = ?",
                (ids["obs"],),
            ).fetchone()[0]
            is None
        )
        assert (
            raw.execute(
                "SELECT superseded_by_footprint_id FROM flood_footprints WHERE id = ?",
                (ids["fp_old"],),
            ).fetchone()[0]
            is None
        )
        assert raw.execute("PRAGMA foreign_key_check").fetchall() == []
