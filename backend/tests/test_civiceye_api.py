from io import BytesIO
from pathlib import Path
import importlib
import sys

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from PIL import Image
import pytest
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

def _build_valid_png_bytes() -> bytes:
    buf = BytesIO()
    Image.new("RGB", (1, 1), (255, 255, 255)).save(buf, format="PNG")
    return buf.getvalue()


VALID_PNG_BYTES = _build_valid_png_bytes()


@pytest.fixture()
def civiceye_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_civiceye.db"
    upload_dir = tmp_path / "uploads"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("CIVICEYE_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("CIVICEYE_UPLOAD_DIR", str(upload_dir))

    for mod_name in (
        "app.config",
        "app.db",
        "app.image_sanitiser",
        "app.routers.civiceye",
        "app.main",
    ):
        if mod_name in sys.modules:
            importlib.reload(sys.modules[mod_name])

    from app import db as app_db
    from app import main as app_main

    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file.as_posix()}")
    command.upgrade(alembic_cfg, "head")

    try:
        with TestClient(app_main.app) as client:
            yield client, db_file, app_db
    finally:
        app_db.engine.dispose()


def test_health_and_ward_loading(civiceye_client):
    client, _, _ = civiceye_client
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database"] == "sqlite"
    assert body["wards_loaded"]["pmc"] == 15
    assert body["wards_loaded"]["pcmc"] == 66
    assert body["auth_mode"] == "none-local-mvp-only"


def test_submit_pmc_and_pcmc_complaints_with_photo_and_persistence(civiceye_client):
    client, db_file, app_db = civiceye_client

    # 1. PMC location (Pune central)
    resp_pmc = client.post(
        "/api/v1/civiceye/complaints",
        data={
            "category": "blocked_stormwater_drain",
            "description": "Stormwater grate choked with silt near Deccan bus stop.",
            "severity": "HIGH",
            "latitude": "18.5196",
            "longitude": "73.8453",
        },
        files={"photo": ("drain.png", VALID_PNG_BYTES, "image/png")},
    )
    assert resp_pmc.status_code == 201, resp_pmc.text
    pmc_body = resp_pmc.json()
    assert pmc_body["reference_code"].startswith("UE-PMC-")
    assert pmc_body["jurisdiction"] == "PMC"
    assert pmc_body["ward_name"] is not None
    assert pmc_body["status"] == "SUBMITTED"
    assert pmc_body["attachment_ref"].endswith(".png")
    assert len(pmc_body["status_history"]) == 1
    assert pmc_body["status_history"][0]["to_status"] == "SUBMITTED"

    # Attachment can be retrieved as a re-encoded sanitised PNG (never raw original bytes)
    att_resp = client.get(pmc_body["attachment_url"])
    assert att_resp.status_code == 200
    assert att_resp.headers["content-type"].startswith("image/png")
    assert att_resp.content != VALID_PNG_BYTES
    with Image.open(BytesIO(att_resp.content)) as stored_img:
        assert stored_img.format == "PNG"
        assert stored_img.size == (1, 1)

    # 2. PCMC location (Pimpri-Chinchwad)
    resp_pcmc = client.post(
        "/api/v1/civiceye/complaints",
        data={
            "category": "waterlogging",
            "description": "Knee-deep waterlogging blocking service lane near Pimpri.",
            "severity": "CRITICAL",
            "latitude": "18.6298",
            "longitude": "73.7997",
        },
    )
    assert resp_pcmc.status_code == 201, resp_pcmc.text
    pcmc_body = resp_pcmc.json()
    assert pcmc_body["reference_code"].startswith("UE-PCMC-")
    assert pcmc_body["jurisdiction"] == "PCMC"
    assert pcmc_body["ward_name"] is not None

    # 3. Verify persistence via a brand-new SQLAlchemy session against the SQLite file
    fresh_engine = app_db.create_db_engine(f"sqlite:///{db_file.as_posix()}")
    FreshSession = sessionmaker(bind=fresh_engine)
    from app.models import Complaint

    with FreshSession() as session:
        stored = session.query(Complaint).order_by(Complaint.id).all()
        assert len(stored) == 2
        assert stored[0].reference_code == pmc_body["reference_code"]
        assert stored[1].reference_code == pcmc_body["reference_code"]
    fresh_engine.dispose()


def test_validation_rejects_bad_inputs_and_spoofed_images(civiceye_client):
    client, _, _ = civiceye_client

    # Short description
    r1 = client.post(
        "/api/v1/civiceye/complaints",
        data={
            "category": "waterlogging",
            "description": "Too short",
            "severity": "LOW",
            "latitude": "18.52",
            "longitude": "73.85",
        },
    )
    assert r1.status_code == 422

    # Out-of-bounds latitude
    r2 = client.post(
        "/api/v1/civiceye/complaints",
        data={
            "category": "waterlogging",
            "description": "Valid description length for coordinate check.",
            "severity": "LOW",
            "latitude": "120.0",
            "longitude": "73.85",
        },
    )
    assert r2.status_code == 422

    # Disallowed MIME type
    r3 = client.post(
        "/api/v1/civiceye/complaints",
        data={
            "category": "waterlogging",
            "description": "Valid description length for text upload check.",
            "severity": "MEDIUM",
            "latitude": "18.52",
            "longitude": "73.85",
        },
        files={"photo": ("notes.txt", b"not an image", "text/plain")},
    )
    assert r3.status_code == 400

    # Spoofed PNG MIME with non-PNG bytes
    r4 = client.post(
        "/api/v1/civiceye/complaints",
        data={
            "category": "waterlogging",
            "description": "Valid description length for spoofed magic bytes.",
            "severity": "MEDIUM",
            "latitude": "18.52",
            "longitude": "73.85",
        },
        files={"photo": ("fake.png", b"MZ-not-a-png", "image/png")},
    )
    assert r4.status_code == 400

    # Oversized file (> 5 MB)
    oversized = VALID_PNG_BYTES + (b"\x00" * (5 * 1024 * 1024 + 64))
    r5 = client.post(
        "/api/v1/civiceye/complaints",
        data={
            "category": "waterlogging",
            "description": "Valid description length for file size limit test.",
            "severity": "HIGH",
            "latitude": "18.52",
            "longitude": "73.85",
        },
        files={"photo": ("huge.png", oversized, "image/png")},
    )
    assert r5.status_code == 413


def test_status_transitions_history_and_filtering(civiceye_client):
    client, _, _ = civiceye_client

    create_resp = client.post(
        "/api/v1/civiceye/complaints",
        data={
            "category": "pothole_road_damage",
            "description": "Deep pothole near bridge approach causing severe slowing.",
            "severity": "HIGH",
            "latitude": "18.5204",
            "longitude": "73.8567",
        },
    )
    assert create_resp.status_code == 201
    ref = create_resp.json()["reference_code"]

    # Invalid jump: SUBMITTED -> RESOLVED must fail
    bad_jump = client.patch(
        f"/api/v1/civiceye/complaints/{ref}/status",
        json={"status": "RESOLVED", "note": "Skipping review"},
    )
    assert bad_jump.status_code == 422

    # Valid workflow chain
    steps = [
        ("UNDER_REVIEW", None, "Triaged by desk operator"),
        ("VERIFIED", None, "Confirmed via submitted photo"),
        ("ASSIGNED", "PMC Road Maintenance Dept", "Assigned to ward road crew"),
        ("IN_PROGRESS", "PMC Road Maintenance Dept", "Patching team dispatched"),
        ("RESOLVED", "PMC Road Maintenance Dept", "Surface patched and cleared"),
    ]
    for status_val, assignee, note in steps:
        r = client.patch(
            f"/api/v1/civiceye/complaints/{ref}/status",
            json={"status": status_val, "assigned_to": assignee, "note": note},
        )
        assert r.status_code == 200, r.text

    detail = client.get(f"/api/v1/civiceye/complaints/{ref}").json()
    assert detail["status"] == "RESOLVED"
    assert detail["assigned_to"] == "PMC Road Maintenance Dept"
    assert [h["to_status"] for h in detail["status_history"]] == [
        "SUBMITTED",
        "UNDER_REVIEW",
        "VERIFIED",
        "ASSIGNED",
        "IN_PROGRESS",
        "RESOLVED",
    ]

    # Queue filtering
    by_status = client.get("/api/v1/civiceye/complaints", params={"status": "RESOLVED"}).json()
    assert by_status["total"] == 1
    assert by_status["items"][0]["reference_code"] == ref

    by_search = client.get("/api/v1/civiceye/complaints", params={"search": "bridge approach"}).json()
    assert by_search["total"] == 1

    by_wrong_cat = client.get(
        "/api/v1/civiceye/complaints",
        params={"category": "fallen_tree"},
    ).json()
    assert by_wrong_cat["total"] == 0
