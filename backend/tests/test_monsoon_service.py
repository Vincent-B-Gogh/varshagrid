"""Transactional service-layer domain tests for Monsoon Memory on isolated SQLite DBs."""

from datetime import date
from pathlib import Path
import sys
from unittest.mock import patch

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.models import Complaint, ComplaintStatusHistory  # noqa: E402
from app.monsoon_models import (  # noqa: E402
    EventRevisionHistory,
    FloodEvent,
    FloodFootprint,
)
from app.monsoon_schemas import (  # noqa: E402
    EventComplaintLinkCreateIn,
    EventSourceCreateIn,
    EventSourceLinkCreateIn,
    EventSourceLinkVerifyIn,
    FloodEventCreateIn,
    FloodEventSupersedeIn,
    FloodEventUpdateIn,
    FloodEventVerificationIn,
    FloodFootprintCreateIn,
)
from app.services import monsoon_service  # noqa: E402
from app.services.monsoon_validation import (  # noqa: E402
    MonsoonConflictError,
    MonsoonValidationError,
)


@pytest.fixture()
def svc_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "monsoon_services.db"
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
        yield SessionFactory
    finally:
        engine.dispose()


def _event_input(*, simulated: bool = False, evidence_class: str | None = None) -> FloodEventCreateIn:
    return FloodEventCreateIn(
        title="Synthetic Monsoon Episode",
        summary="Synthetic controlled service test record with documented metadata.",
        hazard_type="RIVERINE",
        severity="HIGH",
        state_name="Maharashtra",
        city_name="ExampleCity",
        authority_code="EXMC",
        primary_ward_name="Ward North",
        centroid_lat=18.5204,
        centroid_lon=73.8567,
        date_precision="EXACT_DATE",
        start_date=date(2024, 7, 25),
        end_date=date(2024, 7, 25),
        date_label="25 Jul 2024",
        evidence_class=evidence_class or ("SIMULATED_DEMO" if simulated else "HISTORICAL_DOCUMENTED"),
        is_simulated=simulated,
        created_by="curator_a",
    )


def test_event_creation_correction_revisions_and_noop_skip(svc_db):
    with svc_db() as db:
        ev = monsoon_service.create_flood_event(db, _event_input(), commit=True)
        assert ev.verification_status == "PENDING_VERIFICATION"
        assert ev.reference_code == f"MM-EXMC-2024-{ev.id:04d}"

        fetched = monsoon_service.get_flood_event(db, ev.reference_code)
        assert len(fetched.revisions) == 1
        assert fetched.revisions[0].revision_number == 1
        assert fetched.revisions[0].change_type == "CREATED"
        assert fetched.revisions[0].previous_snapshot_json is None

        # Correction updates field and records revision #2 with old/new snapshots
        updated = monsoon_service.update_flood_event(
            db,
            ev.id,
            FloodEventUpdateIn(
                severity="SEVERE",
                locality_text="Canal Bridge North",
                reason="Updated severity per primary ledger.",
                updated_by="curator_b",
            ),
            commit=True,
        )
        assert updated.severity == "SEVERE"
        assert updated.locality_text == "Canal Bridge North"

        reloaded = monsoon_service.get_flood_event(db, ev.id)
        assert [r.revision_number for r in reloaded.revisions] == [1, 2]
        rev2 = reloaded.revisions[1]
        assert rev2.change_type == "CORRECTION"
        assert set(rev2.changed_fields_json) == {"severity", "locality_text"}
        assert rev2.previous_snapshot_json["severity"] == "HIGH"
        assert rev2.new_snapshot_json["severity"] == "SEVERE"
        assert rev2.reason == "Updated severity per primary ledger."
        assert rev2.changed_by == "curator_b"

        # No-op update must NOT create revision #3
        monsoon_service.update_flood_event(
            db,
            ev.id,
            FloodEventUpdateIn(severity="SEVERE", reason="Accidental repeat save."),
            commit=True,
        )
        reloaded2 = monsoon_service.get_flood_event(db, ev.id)
        assert len(reloaded2.revisions) == 2

        # Changing start_date across years auto-syncs event_year when event_year is omitted
        monsoon_service.update_flood_event(
            db,
            ev.id,
            FloodEventUpdateIn(
                start_date=date(2023, 8, 12),
                end_date=date(2023, 8, 12),
                date_label="12 Aug 2023",
                reason="Archival year correction.",
            ),
            commit=True,
        )
        assert reloaded2.event_year == 2023

        # Transitioning to date_precision='UNKNOWN' clears stale date fields cleanly
        monsoon_service.update_flood_event(
            db,
            ev.id,
            FloodEventUpdateIn(
                date_precision="UNKNOWN",
                date_label="Unknown date (pending ledger check)",
                reason="Date provenance withdrawn.",
            ),
            commit=True,
        )
        assert reloaded2.start_date is None and reloaded2.end_date is None
        assert reloaded2.event_year is None
        assert len(monsoon_service.get_flood_event(db, ev.id).revisions) == 4


def test_verification_workflow_guards_source_claims_and_supersession(svc_db):
    poly = {
        "type": "Polygon",
        "coordinates": [[[73.85, 18.52], [73.86, 18.52], [73.86, 18.53], [73.85, 18.53], [73.85, 18.52]]],
    }
    with svc_db() as db:
        ev_real = monsoon_service.create_flood_event(db, _event_input(simulated=False))
        ev_sim = monsoon_service.create_flood_event(db, _event_input(simulated=True))
        src_official = monsoon_service.register_event_source(
            db,
            EventSourceCreateIn(
                title="Synthetic Official Monsoon Dossier",
                publisher="Example Meteorological Department",
                source_type="OFFICIAL_REPORT",
                reliability_tier="PRIMARY_OFFICIAL",
                publication_date=date(2024, 8, 1),
                publication_date_precision="MONTH_YEAR",
            ),
        )
        fp = monsoon_service.create_flood_footprint(
            db,
            FloodFootprintCreateIn(
                event_id=ev_real.id,
                source_id=src_official.id,
                title="Approximate Synthetic Bounds",
                mapping_method="REPORTED_APPROX_AREA",
                evidence_class="HISTORICAL_DOCUMENTED",
                confidence_tier="MODERATE",
                geojson_geometry=poly,
                is_simulated=False,
            ),
        )
        db.commit()

        # Official source reliability alone does NOT allow verification without a VERIFIED link
        lnk1 = monsoon_service.link_source_to_event(
            db,
            ev_real.id,
            EventSourceLinkCreateIn(
                source_id=src_official.id,
                citation_role="PRIMARY_BASIS",
                page_or_section="p. 12",
                evidence_description="Episode water level table.",
            ),
            commit=True,
        )
        with pytest.raises(MonsoonValidationError, match="at least one verified event-source link"):
            monsoon_service.transition_event_verification(
                db,
                ev_real.id,
                FloodEventVerificationIn(
                    target_status="VERIFIED",
                    reason="Attempt verify with only PROPOSED link.",
                    changed_by="curator_1",
                ),
            )

        # Same source can link TWO distinct claims; identical repeat claim is rejected
        lnk2 = monsoon_service.link_source_to_event(
            db,
            ev_real.id,
            EventSourceLinkCreateIn(
                source_id=src_official.id,
                citation_role="CONTRADICTING",
                page_or_section="Appendix C",
                evidence_description="Different gauge estimate in appendix.",
            ),
            commit=True,
        )
        assert lnk2.id != lnk1.id
        with pytest.raises(MonsoonConflictError, match="identical citation claim"):
            monsoon_service.link_source_to_event(
                db,
                ev_real.id,
                EventSourceLinkCreateIn(
                    source_id=src_official.id,
                    citation_role="PRIMARY_BASIS",
                    page_or_section="p. 12",
                    evidence_description="Episode water level table.",
                ),
            )

        # Rejecting lnk1 still leaves event un-verifiable until a link is VERIFIED
        monsoon_service.verify_source_link(
            db, lnk1.id, EventSourceLinkVerifyIn(target_status="REJECTED"), commit=True
        )
        with pytest.raises(MonsoonValidationError, match="at least one verified"):
            monsoon_service.transition_event_verification(
                db,
                ev_real.id,
                FloodEventVerificationIn(target_status="VERIFIED", reason="Still rejected link."),
            )

        # Verifying lnk2 allows promoting event to VERIFIED, while child footprint stays PENDING
        monsoon_service.verify_source_link(
            db, lnk2.id, EventSourceLinkVerifyIn(target_status="VERIFIED"), commit=True
        )
        verified_ev = monsoon_service.transition_event_verification(
            db,
            ev_real.id,
            FloodEventVerificationIn(
                target_status="VERIFIED",
                reason="Citation confirmed against primary annex.",
                changed_by="curator_1",
            ),
            commit=True,
        )
        assert verified_ev.verification_status == "VERIFIED"
        db.refresh(fp)
        assert fp.verification_status == "PENDING_VERIFICATION"

        # Simulated events can NEVER be promoted to VERIFIED
        sim_src = monsoon_service.link_source_to_event(
            db,
            ev_sim.id,
            EventSourceLinkCreateIn(source_id=src_official.id, citation_role="CONTEXT_ONLY"),
            commit=True,
        )
        monsoon_service.verify_source_link(
            db, sim_src.id, EventSourceLinkVerifyIn(target_status="VERIFIED"), commit=True
        )
        with pytest.raises(MonsoonValidationError, match="Simulated events"):
            monsoon_service.transition_event_verification(
                db,
                ev_sim.id,
                FloodEventVerificationIn(target_status="VERIFIED", reason="Invalid promotion."),
            )

        # Rejected event cannot jump directly to VERIFIED; must go through PENDING_VERIFICATION
        monsoon_service.transition_event_verification(
            db,
            ev_sim.id,
            FloodEventVerificationIn(target_status="REJECTED", reason="Duplicate synthetic test."),
            commit=True,
        )
        with pytest.raises(MonsoonConflictError, match="Invalid verification transition"):
            monsoon_service.transition_event_verification(
                db,
                ev_sim.id,
                FloodEventVerificationIn(target_status="VERIFIED", reason="Skip review."),
            )

        # Supersede event & footprint without deleting records
        ev_replacement = monsoon_service.create_flood_event(db, _event_input(simulated=False), commit=True)
        sup_ev = monsoon_service.supersede_flood_event(
            db,
            verified_ev.id,
            FloodEventSupersedeIn(
                replacement_event_id=ev_replacement.id,
                reason="Consolidated duplicate episode.",
                changed_by="curator_1",
            ),
            commit=True,
        )
        assert sup_ev.verification_status == "SUPERSEDED"
        assert sup_ev.superseded_by_event_id == ev_replacement.id
        assert sup_ev.revisions[-1].change_type == "SUPERSEDED"

        with pytest.raises(MonsoonConflictError, match="Superseded flood events"):
            monsoon_service.update_flood_event(
                db, sup_ev.id, FloodEventUpdateIn(title="Illegal Edit", reason="Edit after supersede.")
            )

        fp_rep = monsoon_service.create_flood_footprint(
            db,
            FloodFootprintCreateIn(
                event_id=ev_replacement.id,
                title="Replacement Extent",
                mapping_method="SAR_SATELLITE",
                evidence_class="SATELLITE_DERIVED",
                confidence_tier="MODERATE",
                geojson_geometry=poly,
                is_simulated=False,
            ),
            commit=True,
        )
        fp_old = monsoon_service.supersede_flood_footprint(db, fp.id, fp_rep.id, commit=True)
        assert fp_old.verification_status == "SUPERSEDED"
        assert fp_old.superseded_by_footprint_id == fp_rep.id
        assert db.get(FloodFootprint, fp.id) is not None


def test_civiceye_complaint_associations_and_duplicate_prevention(svc_db):
    with svc_db() as db:
        # CivicEye complaint link starts PROPOSED and prevents duplicates without mutating Complaint
        ev = monsoon_service.create_flood_event(db, _event_input())
        complaint = Complaint(
            reference_code="UE-PMC-2026-0901",
            category="waterlogging",
            description="Synthetic CivicEye record for service association test.",
            severity="HIGH",
            status="SUBMITTED",
            latitude=18.52,
            longitude=73.85,
            jurisdiction="PMC",
        )
        db.add(complaint)
        db.flush()
        db.add(
            ComplaintStatusHistory(
                complaint_id=complaint.id,
                from_status=None,
                to_status="SUBMITTED",
                note="Initial citizen submission.",
            )
        )
        db.commit()

        link = monsoon_service.link_complaint_to_event(
            db,
            EventComplaintLinkCreateIn(
                event_id=ev.id,
                complaint_id=complaint.id,
                link_basis="SPATIOTEMPORAL_CANDIDATE",
                rationale="Within 24h and ward boundary; awaiting curator check.",
            ),
            commit=True,
        )
        assert link.verification_status == "PROPOSED"

        with pytest.raises(MonsoonConflictError, match="already linked"):
            monsoon_service.link_complaint_to_event(
                db,
                EventComplaintLinkCreateIn(
                    event_id=ev.id,
                    complaint_id=complaint.id,
                    link_basis="MANUAL_CURATED",
                ),
            )
        db.rollback()
        db.refresh(complaint)
        assert complaint.status == "SUBMITTED"
        assert len(complaint.history) == 1


def test_transaction_rollback_when_revision_creation_fails(svc_db):
    with svc_db() as db:
        ev = monsoon_service.create_flood_event(db, _event_input(), commit=True)
        ev_id = ev.id

    with svc_db() as db:
        with patch.object(
            monsoon_service,
            "_append_revision",
            side_effect=RuntimeError("Simulated revision write failure"),
        ):
            with pytest.raises(RuntimeError, match="Simulated revision write failure"):
                monsoon_service.update_flood_event(
                    db,
                    ev_id,
                    FloodEventUpdateIn(
                        title="Should Roll Back Completely",
                        reason="Testing atomic rollback.",
                    ),
                    commit=True,
                )

    with svc_db() as db:
        persisted = db.get(FloodEvent, ev_id)
        assert persisted is not None
        assert persisted.title == "Synthetic Monsoon Episode"
        revs = db.scalars(
            select(EventRevisionHistory).where(EventRevisionHistory.event_id == ev_id)
        ).all()
        assert len(revs) == 1


def test_create_and_supersede_multipolygon_footprint_independently(svc_db):
    multi_poly = {
        "type": "MultiPolygon",
        "coordinates": [
            [[[73.840, 18.510], [73.845, 18.510], [73.845, 18.515], [73.840, 18.515], [73.840, 18.510]]],
            [[[73.850, 18.520], [73.855, 18.520], [73.855, 18.525], [73.850, 18.525], [73.850, 18.520]]],
        ],
    }

    with svc_db() as db:
        ev = monsoon_service.create_flood_event(db, _event_input(simulated=True), commit=True)
        fp_in = FloodFootprintCreateIn(
            event_id=ev.id,
            title="Synthetic Dual-Patch GeoJSON Footprint",
            mapping_method="SIMULATED_MODEL",
            evidence_class="SIMULATED_DEMO",
            confidence_tier="MODERATE",
            declared_geometry_type="MultiPolygon",
            geojson_geometry=multi_poly,
            is_simulated=True,
        )
        fp1 = monsoon_service.create_flood_footprint(db, fp_in, commit=True)
        assert fp1.geometry_type == "MultiPolygon"
        assert fp1.verification_status == "PENDING_VERIFICATION"
        assert 0.5 < fp1.area_km2 < 0.7
        assert (fp1.bbox_min_lon, fp1.bbox_min_lat, fp1.bbox_max_lon, fp1.bbox_max_lat) == (
            73.840,
            18.510,
            73.855,
            18.525,
        )

        fp2 = monsoon_service.create_flood_footprint(
            db,
            FloodFootprintCreateIn(
                event_id=ev.id,
                title="Updated Dual-Patch GeoJSON Footprint",
                mapping_method="SIMULATED_MODEL",
                evidence_class="SIMULATED_DEMO",
                confidence_tier="HIGH",
                declared_geometry_type="MultiPolygon",
                geojson_geometry=multi_poly,
                is_simulated=True,
            ),
            commit=True,
        )
        superseded = monsoon_service.supersede_flood_footprint(db, fp1.id, fp2.id, commit=True)
        assert superseded.verification_status == "SUPERSEDED"
        assert superseded.superseded_by_footprint_id == fp2.id
        assert db.query(FloodFootprint).count() == 2
