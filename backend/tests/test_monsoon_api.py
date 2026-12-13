"""Isolated FastAPI integration tests for the read-only Pune Monsoon Memory API."""

from datetime import date
import importlib
from pathlib import Path
import sys

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import event

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.models import Complaint  # noqa: E402
from app.monsoon_schemas import (  # noqa: E402
    EventComplaintLinkCreateIn,
    EventSourceCreateIn,
    EventSourceLinkCreateIn,
    EventSourceLinkVerifyIn,
    FloodEventCreateIn,
    FloodEventVerificationIn,
    FloodFootprintCreateIn,
)
from app.services import monsoon_service  # noqa: E402

_SAMPLE_POLY_A = {
    "type": "Polygon",
    "coordinates": [
        [
            [73.840, 18.510],
            [73.850, 18.510],
            [73.850, 18.520],
            [73.840, 18.520],
            [73.840, 18.510],
        ]
    ],
}

_SAMPLE_POLY_B = {
    "type": "Polygon",
    "coordinates": [
        [
            [73.790, 18.620],
            [73.800, 18.620],
            [73.800, 18.630],
            [73.790, 18.630],
            [73.790, 18.620],
        ]
    ],
}


@pytest.fixture()
def monsoon_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_monsoon_api.db"
    upload_dir = tmp_path / "uploads"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("CIVICEYE_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("CIVICEYE_UPLOAD_DIR", str(upload_dir))

    for mod_name in (
        "app.config",
        "app.db",
        "app.image_sanitiser",
        "app.routers.civiceye",
        "app.routers.monsoon",
        "app.main",
    ):
        if mod_name in sys.modules:
            importlib.reload(sys.modules[mod_name])

    from app import db as app_db
    from app import main as app_main

    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(alembic_cfg, "head")

    try:
        with TestClient(app_main.app) as client:
            yield client, app_db.SessionLocal
    finally:
        app_db.engine.dispose()


def _seed_synthetic_dataset(SessionLocal) -> dict[str, str]:
    """Insert synthetic multi-city, verified, pending, simulated, and restricted fixtures."""
    with SessionLocal() as db:
        # 1. Public Pune event (PMC, verified, 2024 range, verified + unverified footprints)
        ev_pmc_verified = monsoon_service.create_flood_event(
            db,
            FloodEventCreateIn(
                reference_code="MM-PMC-2024-0001",
                title="Synthetic Pune Mutha Episode",
                summary="Synthetic documented PMC flood episode for API verification.",
                description="Detailed narrative kept for detail endpoint testing.",
                hazard_type="RIVERINE",
                severity="HIGH",
                state_name="Maharashtra",
                city_name="Pune",
                authority_code="PMC",
                primary_ward_name="Sinhagad Road",
                affected_wards=["Sinhagad Road", "Warje Karvenagar"],
                locality_text="Mutha Corridor Test Zone",
                centroid_lat=18.515,
                centroid_lon=73.845,
                date_precision="DATE_RANGE",
                start_date=date(2024, 7, 25),
                end_date=date(2024, 7, 27),
                monsoon_year=2024,
                date_label="25-27 Jul 2024",
                evidence_class="HISTORICAL_DOCUMENTED",
                is_simulated=False,
                created_by="secret_curator_alice",
            ),
        )

        # 2. Public Pune event (PCMC, DISPUTED, month-year precision, high-confidence unverified FP)
        ev_pcmc_disputed = monsoon_service.create_flood_event(
            db,
            FloodEventCreateIn(
                reference_code="MM-PCMC-2019-0002",
                title="Synthetic PCMC Pavana Waterlogging",
                summary="Synthetic disputed PCMC flood episode with month-level uncertainty.",
                hazard_type="PLUVIAL",
                severity="MODERATE",
                state_name="Maharashtra",
                city_name="Pune",
                authority_code="PCMC",
                primary_ward_name="Chinchwad",
                date_precision="MONTH_YEAR",
                start_date=date(2019, 9, 1),
                end_date=date(2019, 9, 30),
                date_label="Sep 2019 (Month only)",
                evidence_class="HISTORICAL_DOCUMENTED",
                is_simulated=False,
                created_by="secret_curator_bob",
            ),
        )

        # 3. Public Pune event with UNKNOWN date precision (PENDING_VERIFICATION)
        ev_pune_unknown = monsoon_service.create_flood_event(
            db,
            FloodEventCreateIn(
                reference_code="MM-PMC-UNK-0003",
                title="Synthetic Undated Nallah Overflow",
                summary="Synthetic undated archival note retained visibly as unknown date.",
                hazard_type="PLUVIAL",
                severity="UNKNOWN",
                state_name="Maharashtra",
                city_name="Pune",
                authority_code="PMC",
                date_precision="UNKNOWN",
                start_date=None,
                end_date=None,
                event_year=None,
                date_label="Unknown date (archive fragment)",
                evidence_class="HISTORICAL_DOCUMENTED",
                is_simulated=False,
            ),
        )

        # 4. Excluded Pune events: SIMULATED and REJECTED
        ev_pune_sim = monsoon_service.create_flood_event(
            db,
            FloodEventCreateIn(
                reference_code="MM-PMC-2024-SIM9",
                title="Synthetic Simulated Stress Scenario",
                summary="Must never appear on public read endpoints.",
                hazard_type="RESERVOIR_RELEASE",
                state_name="Maharashtra",
                city_name="Pune",
                authority_code="PMC",
                date_precision="EXACT_DATE",
                start_date=date(2024, 8, 1),
                end_date=date(2024, 8, 1),
                date_label="01 Aug 2024",
                evidence_class="SIMULATED_DEMO",
                is_simulated=True,
            ),
        )
        ev_pune_rejected = monsoon_service.create_flood_event(
            db,
            FloodEventCreateIn(
                reference_code="MM-PMC-2022-REJ9",
                title="Synthetic Rejected Duplicate",
                summary="Rejected duplicate entry that must stay hidden publicly.",
                hazard_type="PLUVIAL",
                state_name="Maharashtra",
                city_name="Pune",
                authority_code="PMC",
                date_precision="EXACT_DATE",
                start_date=date(2022, 7, 10),
                end_date=date(2022, 7, 10),
                date_label="10 Jul 2022",
                evidence_class="HISTORICAL_DOCUMENTED",
                is_simulated=False,
            ),
        )
        monsoon_service.transition_event_verification(
            db,
            ev_pune_rejected.id,
            FloodEventVerificationIn(target_status="REJECTED", reason="Duplicate report."),
        )

        # 5. Excluded Non-Pune event
        ev_other_city = monsoon_service.create_flood_event(
            db,
            FloodEventCreateIn(
                reference_code="MM-OTHER-2024-0001",
                title="Synthetic Outside-Pune Event",
                summary="Non-Pune event must stay excluded from Pune MVP endpoints.",
                hazard_type="RIVERINE",
                state_name="Maharashtra",
                city_name="Nashik",
                authority_code="NMC",
                date_precision="EXACT_DATE",
                start_date=date(2024, 7, 25),
                end_date=date(2024, 7, 25),
                date_label="25 Jul 2024",
                evidence_class="HISTORICAL_DOCUMENTED",
                is_simulated=False,
            ),
        )

        # Register Public, Copyright-Citation-Only, Restricted-MoU, and Internal sources
        src_public = monsoon_service.register_event_source(
            db,
            EventSourceCreateIn(
                source_code="SRC-PUB-001",
                title="Public Municipal Flood Bulletin",
                publisher="Example Public Portal",
                source_type="OFFICIAL_REPORT",
                url="https://example.org/public-bulletin",
                reliability_tier="PRIMARY_OFFICIAL",
                access_restriction="PUBLIC",
                copyright_note="CC BY 4.0 Attribution",
            ),
        )
        src_copyright = monsoon_service.register_event_source(
            db,
            EventSourceCreateIn(
                source_code="SRC-COPY-002",
                title="Newspaper Flood Archive Clipping",
                publisher="Pune Daily Archive",
                source_type="NEWS_REPORT",
                document_ref="ARCHIVE-BOX-12",
                reliability_tier="SECONDARY_NEWS_ARCHIVE",
                access_restriction="COPYRIGHT_CITATION_ONLY",
                copyright_note="Citation only - all rights reserved",
            ),
        )
        src_restricted = monsoon_service.register_event_source(
            db,
            EventSourceCreateIn(
                source_code="SRC-MOU-003",
                title="Confidential Dam Gate SCADA Log",
                publisher="State Irrigation Dept",
                source_type="HYDROMET_BULLETIN",
                document_ref="MOU-RESTRICTED-88",
                reliability_tier="PRIMARY_OFFICIAL",
                access_restriction="RESTRICTED_MOU",
            ),
        )
        src_internal = monsoon_service.register_event_source(
            db,
            EventSourceCreateIn(
                source_code="SRC-INT-004",
                title="Internal Curator Triage Worksheet",
                publisher="Internal Team",
                source_type="ARCHIVAL_RECORD",
                document_ref="INT-NOTE-99",
                reliability_tier="UNASSESSED",
                access_restriction="INTERNAL",
            ),
        )

        lnk_pub = monsoon_service.link_source_to_event(
            db,
            ev_pmc_verified.id,
            EventSourceLinkCreateIn(
                source_id=src_public.id,
                citation_role="PRIMARY_BASIS",
                page_or_section="p. 4",
                evidence_description="Primary bulletin summary.",
                created_by="secret_curator_alice",
            ),
        )
        monsoon_service.link_source_to_event(
            db,
            ev_pmc_verified.id,
            EventSourceLinkCreateIn(
                source_id=src_copyright.id,
                citation_role="CORROBORATING",
                page_or_section="Col. 2",
                evidence_description="Press corroboration.",
            ),
        )
        monsoon_service.link_source_to_event(
            db,
            ev_pmc_verified.id,
            EventSourceLinkCreateIn(
                source_id=src_restricted.id,
                citation_role="SUPPORTING",
                evidence_description="Confidential SCADA figure.",
            ),
        )
        monsoon_service.link_source_to_event(
            db,
            ev_pmc_verified.id,
            EventSourceLinkCreateIn(
                source_id=src_internal.id,
                citation_role="CONTEXT_ONLY",
                evidence_description="Internal reviewer note.",
            ),
        )
        monsoon_service.verify_source_link(
            db, lnk_pub.id, EventSourceLinkVerifyIn(target_status="VERIFIED")
        )
        monsoon_service.transition_event_verification(
            db,
            ev_pmc_verified.id,
            FloodEventVerificationIn(
                target_status="VERIFIED",
                reason="Verified with public bulletin citation.",
                changed_by="secret_curator_alice",
            ),
        )
        monsoon_service.transition_event_verification(
            db,
            ev_pcmc_disputed.id,
            FloodEventVerificationIn(
                target_status="DISPUTED",
                reason="Dates conflict across news clippings.",
                changed_by="secret_curator_bob",
            ),
        )

        # Footprints on ev_pmc_verified: 1 VERIFIED, 1 PENDING_VERIFICATION, 1 REJECTED, 1 SIMULATED
        fp_verified = monsoon_service.create_flood_footprint(
            db,
            FloodFootprintCreateIn(
                footprint_code="FP-PMC-2024-VER1",
                event_id=ev_pmc_verified.id,
                source_id=src_public.id,
                title="Verified Extent Polygon",
                mapping_method="OFFICIAL_SURVEY",
                evidence_class="HISTORICAL_DOCUMENTED",
                confidence_tier="HIGH",
                spatial_accuracy_desc="Municipal field survey ~10m",
                geojson_geometry=_SAMPLE_POLY_A,
                observation_start_date=date(2024, 7, 26),
                observation_end_date=date(2024, 7, 26),
                is_simulated=False,
            ),
        )
        fp_verified.verification_status = "VERIFIED"

        monsoon_service.create_flood_footprint(
            db,
            FloodFootprintCreateIn(
                footprint_code="FP-PMC-2024-PEN2",
                event_id=ev_pmc_verified.id,
                source_id=src_public.id,
                title="Secondary SAR Candidate Extent",
                mapping_method="SAR_SATELLITE",
                evidence_class="SATELLITE_DERIVED",
                confidence_tier="MODERATE",
                spatial_accuracy_desc="Sentinel-1 IW 20m",
                geojson_geometry=_SAMPLE_POLY_B,
                is_simulated=False,
            ),
        )
        fp_rejected = monsoon_service.create_flood_footprint(
            db,
            FloodFootprintCreateIn(
                footprint_code="FP-PMC-2024-REJ3",
                event_id=ev_pmc_verified.id,
                title="Rejected Cloud Shadow Artifact",
                mapping_method="OPTICAL_SATELLITE",
                evidence_class="SATELLITE_DERIVED",
                confidence_tier="LOW",
                geojson_geometry=_SAMPLE_POLY_A,
                is_simulated=False,
            ),
        )
        fp_rejected.verification_status = "REJECTED"

        monsoon_service.create_flood_footprint(
            db,
            FloodFootprintCreateIn(
                footprint_code="FP-PMC-2024-SIM4",
                event_id=ev_pmc_verified.id,
                title="Simulated Runoff Envelope",
                mapping_method="SIMULATED_MODEL",
                evidence_class="SIMULATED_DEMO",
                confidence_tier="UNKNOWN",
                geojson_geometry=_SAMPLE_POLY_B,
                is_simulated=True,
            ),
        )

        # Footprint on ev_pcmc_disputed: HIGH analytical confidence but still PENDING_VERIFICATION
        monsoon_service.create_flood_footprint(
            db,
            FloodFootprintCreateIn(
                footprint_code="FP-PCMC-2019-HIGHPEN",
                event_id=ev_pcmc_disputed.id,
                title="High-Confidence Unverified SAR Polygon",
                mapping_method="SAR_SATELLITE",
                evidence_class="SATELLITE_DERIVED",
                confidence_tier="HIGH",
                geojson_geometry=_SAMPLE_POLY_B,
                is_simulated=False,
            ),
        )

        # Linked CivicEye complaint (must ONLY appear as count, never PII)
        complaint = Complaint(
            reference_code="UE-PMC-2024-0077",
            category="waterlogging",
            description="PRIVATE CITIZEN NOTE DO NOT LEAK IN MONSOON DETAIL",
            severity="HIGH",
            status="SUBMITTED",
            latitude=18.515,
            longitude=73.845,
            jurisdiction="PMC",
        )
        db.add(complaint)
        db.flush()
        monsoon_service.link_complaint_to_event(
            db,
            EventComplaintLinkCreateIn(
                event_id=ev_pmc_verified.id,
                complaint_id=complaint.id,
                link_basis="MANUAL_CURATED",
                rationale="Curated test association.",
                linked_by="secret_curator_alice",
            ),
        )
        db.commit()

        return {
            "verified": ev_pmc_verified.reference_code,
            "disputed": ev_pcmc_disputed.reference_code,
            "unknown": ev_pune_unknown.reference_code,
            "simulated": ev_pune_sim.reference_code,
            "rejected": ev_pune_rejected.reference_code,
            "non_pune": ev_other_city.reference_code,
        }


def test_events_list_empty_filtering_pagination_and_validation(monsoon_client):
    client, SessionLocal = monsoon_client

    # Empty DB returns empty envelope
    empty_resp = client.get("/api/v1/monsoon/events")
    assert empty_resp.status_code == 200
    assert empty_resp.json() == {"items": [], "total": 0, "limit": 50, "offset": 0}

    refs = _seed_synthetic_dataset(SessionLocal)

    # Default list returns ONLY the 3 public Pune events (no simulated, rejected, or Nashik)
    resp = client.get("/api/v1/monsoon/events")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 3
    got_refs = [item["reference_code"] for item in body["items"]]
    assert got_refs == [refs["verified"], refs["disputed"], refs["unknown"]]
    assert refs["simulated"] not in got_refs
    assert refs["rejected"] not in got_refs
    assert refs["non_pune"] not in got_refs

    # No heavy geometry or curator fields in summary list
    for item in body["items"]:
        assert "geojson_geometry" not in item
        assert "geometry" not in item
        assert "created_by" not in item
        assert "updated_by" not in item

    # Verified footprint flag distinction
    by_ref = {i["reference_code"]: i for i in body["items"]}
    assert by_ref[refs["verified"]]["has_verified_footprint"] is True
    assert by_ref[refs["disputed"]]["has_verified_footprint"] is False
    assert by_ref[refs["disputed"]]["verification_status"] == "DISPUTED"

    # Authority and hazard filters
    pmc_resp = client.get("/api/v1/monsoon/events", params={"authority_code": "pmc"})
    assert pmc_resp.status_code == 200
    assert [i["reference_code"] for i in pmc_resp.json()["items"]] == [
        refs["verified"],
        refs["unknown"],
    ]

    riv_resp = client.get("/api/v1/monsoon/events", params={"hazard_type": "RIVERINE"})
    assert riv_resp.status_code == 200
    assert [i["reference_code"] for i in riv_resp.json()["items"]] == [refs["verified"]]

    # Date interval overlap (2024-07-26 overlaps 2024-07-25..27) and excludes UNKNOWN
    overlap_resp = client.get(
        "/api/v1/monsoon/events",
        params={"from_date": "2024-07-26", "to_date": "2024-07-26"},
    )
    assert overlap_resp.status_code == 200
    assert [i["reference_code"] for i in overlap_resp.json()["items"]] == [refs["verified"]]

    # Verification status filter exposes DISPUTED, while REJECTED returns empty
    disp_resp = client.get(
        "/api/v1/monsoon/events", params={"verification_status": "DISPUTED"}
    )
    assert disp_resp.status_code == 200
    assert [i["reference_code"] for i in disp_resp.json()["items"]] == [refs["disputed"]]

    rej_resp = client.get(
        "/api/v1/monsoon/events", params={"verification_status": "REJECTED"}
    )
    assert rej_resp.status_code == 200
    assert rej_resp.json()["total"] == 0

    # Pagination
    page = client.get("/api/v1/monsoon/events", params={"limit": 1, "offset": 1})
    assert page.status_code == 200
    assert page.json()["total"] == 3
    assert [i["reference_code"] for i in page.json()["items"]] == [refs["disputed"]]

    # Validation errors (422)
    assert (
        client.get(
            "/api/v1/monsoon/events",
            params={"from_date": "2024-08-01", "to_date": "2024-07-01"},
        ).status_code
        == 422
    )
    assert client.get("/api/v1/monsoon/events", params={"limit": 101}).status_code == 422
    assert client.get("/api/v1/monsoon/events", params={"limit": 0}).status_code == 422
    assert client.get("/api/v1/monsoon/events", params={"offset": -1}).status_code == 422
    assert (
        client.get("/api/v1/monsoon/events", params={"hazard_type": "INVALID"}).status_code
        == 422
    )


def test_event_detail_privacy_and_scope_protection(monsoon_client):
    client, SessionLocal = monsoon_client
    refs = _seed_synthetic_dataset(SessionLocal)

    resp = client.get(f"/api/v1/monsoon/events/{refs['verified'].lower()}")
    assert resp.status_code == 200
    detail = resp.json()
    assert detail["reference_code"] == refs["verified"]
    assert detail["footprint_count"] == 2  # VERIFIED + PENDING_VERIFICATION only
    assert detail["has_verified_footprint"] is True
    assert detail["linked_complaints_count"] == 1

    # Public & COPYRIGHT_CITATION_ONLY sources included; RESTRICTED_MOU & INTERNAL stripped
    src_codes = {s["source_code"] for s in detail["sources"]}
    assert src_codes == {"SRC-PUB-001", "SRC-COPY-002"}

    # Ensure zero leaks of restricted sources, curator identities, revisions, PII, or raw geometry
    raw_text = resp.text
    for forbidden in (
        "SRC-MOU-003",
        "SRC-INT-004",
        "MOU-RESTRICTED-88",
        "INT-NOTE-99",
        "Confidential SCADA",
        "Internal reviewer",
        "secret_curator_alice",
        "PRIVATE CITIZEN NOTE DO NOT LEAK",
        "UE-PMC-2024-0077",
        "previous_snapshot",
        "revisions",
        "coordinates",
    ):
        assert forbidden not in raw_text

    # Non-existent, non-Pune, simulated, and rejected events return 404
    for hidden_ref in ("MM-NOPE-9999", refs["non_pune"], refs["simulated"], refs["rejected"]):
        assert client.get(f"/api/v1/monsoon/events/{hidden_ref}").status_code == 404


def test_event_footprints_geojson_and_filtering(monsoon_client):
    client, SessionLocal = monsoon_client
    refs = _seed_synthetic_dataset(SessionLocal)

    resp = client.get(f"/api/v1/monsoon/events/{refs['verified']}/footprints")
    assert resp.status_code == 200
    fc = resp.json()
    assert fc["type"] == "FeatureCollection"
    assert len(fc["features"]) == 2
    fp_codes = [f["properties"]["footprint_code"] for f in fc["features"]]
    assert fp_codes == ["FP-PMC-2024-VER1", "FP-PMC-2024-PEN2"]

    # Rejected and simulated footprints must never appear
    assert "FP-PMC-2024-REJ3" not in fp_codes
    assert "FP-PMC-2024-SIM4" not in fp_codes

    # Confidence and verification remain independent in Disputed event's footprint
    disp_fp_resp = client.get(f"/api/v1/monsoon/events/{refs['disputed']}/footprints")
    assert disp_fp_resp.status_code == 200
    props = disp_fp_resp.json()["features"][0]["properties"]
    assert props["confidence_tier"] == "HIGH"
    assert props["verification_status"] == "PENDING_VERIFICATION"

    for hidden_ref in ("MM-UNKNOWN-99", refs["non_pune"], refs["simulated"], refs["rejected"]):
        assert (
            client.get(f"/api/v1/monsoon/events/{hidden_ref}/footprints").status_code
            == 404
        )


def test_timeline_ordering_unknown_dates_and_empty_state(monsoon_client):
    client, SessionLocal = monsoon_client

    # Empty DB returns []
    empty_resp = client.get("/api/v1/monsoon/timeline")
    assert empty_resp.status_code == 200
    assert empty_resp.json() == []

    refs = _seed_synthetic_dataset(SessionLocal)

    resp = client.get("/api/v1/monsoon/timeline")
    assert resp.status_code == 200
    timeline = resp.json()
    assert [slot["reference_code"] for slot in timeline] == [
        refs["disputed"],
        refs["verified"],
        refs["unknown"],
    ]

    # Unknown date remains visibly unknown and does not leak geometry
    unk_slot = timeline[2]
    assert unk_slot["date_precision"] == "UNKNOWN"
    assert "Unknown date" in unk_slot["date_label"]
    assert unk_slot["event_year"] is None

    # Disputed event with HIGH-confidence unverified footprint stays unverified in timeline
    disp_slot = timeline[0]
    assert disp_slot["verification_status"] == "DISPUTED"
    assert disp_slot["has_verified_footprint"] is False
    assert "Status: Disputed" in disp_slot["provenance_summary"]
    assert "Verified footprint" not in disp_slot["provenance_summary"]
    assert "coordinates" not in resp.text


def test_read_only_routes_forbid_mutations_and_preserve_civiceye_health(monsoon_client):
    client, SessionLocal = monsoon_client
    refs = _seed_synthetic_dataset(SessionLocal)

    assert client.post("/api/v1/monsoon/events", json={}).status_code == 405
    assert client.put(f"/api/v1/monsoon/events/{refs['verified']}", json={}).status_code == 405
    assert client.patch(f"/api/v1/monsoon/events/{refs['verified']}", json={}).status_code == 405
    assert client.delete(f"/api/v1/monsoon/events/{refs['verified']}").status_code == 405

    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert health.json()["auth_mode"] == "none-local-mvp-only"
