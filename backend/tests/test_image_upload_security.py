from fractions import Fraction
from io import BytesIO
import inspect
import os
from pathlib import Path
import random
import struct
from unittest.mock import patch
from uuid import UUID
import importlib
import sys
import warnings
import zlib

from alembic import command
from alembic.config import Config
import anyio
from fastapi.testclient import TestClient
import httpx
from PIL import Image, PngImagePlugin
import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


@pytest.fixture()
def isolated_civiceye(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_security.db"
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
            yield client, upload_dir
    finally:
        app_db.engine.dispose()


def _complaint_form_fields() -> dict[str, str]:
    return {
        "category": "waterlogging",
        "description": "Reported storm drain overflow near Shivajinagar junction.",
        "severity": "HIGH",
        "latitude": "18.5308",
        "longitude": "73.8475",
    }


def _make_image_bytes(
    fmt: str,
    *,
    mode: str = "RGB",
    size: tuple[int, int] = (32, 24),
    color: tuple[int, ...] | int = (20, 120, 210),
    **save_kwargs,
) -> bytes:
    buf = BytesIO()
    img = Image.new(mode, size, color)
    img.save(buf, format=fmt, **save_kwargs)
    return buf.getvalue()


def _make_exif_gps_oriented_jpeg() -> bytes:
    """Build an asymmetric 60x30 JPEG with Orientation=6 (90 CW) + GPS/device EXIF."""
    img = Image.new("RGB", (60, 30), (0, 0, 255))
    # Paint top-left (x=0..14, y=0..14) red so post-rotation position checks orientation
    for x in range(15):
        for y in range(15):
            img.putpixel((x, y), (255, 0, 0))

    exif = Image.Exif()
    exif[0x010F] = "UrbanEyeTestCam"  # Make
    exif[0x0110] = "Model-X9"  # Model
    exif[0x0112] = 6  # Orientation: Rotate 90 CW -> visual size becomes 30x60
    exif[0x0131] = "CameraFirmware 1.0"  # Software
    exif[0x010E] = "Sensitive home address note"  # ImageDescription
    exif[0x8825] = {
        1: "N",
        2: (Fraction(18, 1), Fraction(31, 1), Fraction(13, 1)),
        3: "E",
        4: (Fraction(73, 1), Fraction(51, 1), Fraction(24, 1)),
    }

    buf = BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes(), quality=95)
    raw = buf.getvalue()

    # Verify fixture actually contains EXIF + GPS before upload
    with Image.open(BytesIO(raw)) as check_img:
        parsed_exif = check_img.getexif()
        assert parsed_exif.get(0x0112) == 6
        assert parsed_exif.get(0x010F) == "UrbanEyeTestCam"
        assert parsed_exif.get_ifd(0x8825)

    return raw


@pytest.mark.parametrize(
    ("fmt", "filename", "declared_mime", "expected_ext", "mode", "color"),
    [
        ("JPEG", "road.jpg", "image/jpeg", ".jpg", "RGB", (210, 40, 40)),
        ("PNG", "drain.png", "image/png", ".png", "RGBA", (30, 140, 220, 128)),
        ("WEBP", "flood.webp", "image/webp", ".webp", "RGBA", (15, 190, 150, 160)),
    ],
)
def test_valid_image_formats_and_transparency_preserved(
    isolated_civiceye,
    fmt: str,
    filename: str,
    declared_mime: str,
    expected_ext: str,
    mode: str,
    color: tuple[int, ...],
):
    client, _ = isolated_civiceye
    raw = _make_image_bytes(fmt, mode=mode, size=(24, 24), color=color)

    resp = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": (filename, raw, declared_mime)},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["attachment_ref"].endswith(expected_ext)

    att = client.get(body["attachment_url"])
    assert att.status_code == 200
    assert att.headers["content-type"].startswith(declared_mime)
    assert att.headers.get("x-content-type-options") == "nosniff"
    assert att.content != raw  # Re-encoded into a fresh buffer, never copied raw

    with Image.open(BytesIO(att.content)) as stored:
        assert stored.format == fmt
        assert stored.size == (24, 24)
        if mode == "RGBA":
            assert stored.mode == "RGBA"
            assert stored.getpixel((12, 12))[3] == color[3]


def test_valid_palette_png_with_transparency_and_cmyk_jpeg(isolated_civiceye):
    client, _ = isolated_civiceye

    # Palette PNG with transparency chunk
    rgba = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    for x in range(8):
        for y in range(16):
            rgba.putpixel((x, y), (255, 80, 0, 255))
    pal = rgba.convert("P", palette=Image.Palette.ADAPTIVE)
    pal_buf = BytesIO()
    pal.save(pal_buf, format="PNG")

    r_pal = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("palette.png", pal_buf.getvalue(), "image/png")},
    )
    assert r_pal.status_code == 201, r_pal.text
    att_pal = client.get(r_pal.json()["attachment_url"])
    with Image.open(BytesIO(att_pal.content)) as stored_pal:
        assert stored_pal.format == "PNG"
        assert stored_pal.mode == "RGBA"
        assert stored_pal.getpixel((2, 2))[3] == 255
        assert stored_pal.getpixel((12, 2))[3] == 0

    # CMYK JPEG must convert cleanly to RGB
    cmyk_bytes = _make_image_bytes(
        "JPEG", mode="CMYK", size=(16, 16), color=(0, 255, 255, 0)
    )
    r_cmyk = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("print.jpg", cmyk_bytes, "image/jpeg")},
    )
    assert r_cmyk.status_code == 201, r_cmyk.text
    att_cmyk = client.get(r_cmyk.json()["attachment_url"])
    with Image.open(BytesIO(att_cmyk.content)) as stored_cmyk:
        assert stored_cmyk.format == "JPEG"
        assert stored_cmyk.mode == "RGB"


def test_jpeg_exif_gps_removed_and_orientation_applied(isolated_civiceye):
    client, _ = isolated_civiceye
    raw_exif_jpg = _make_exif_gps_oriented_jpeg()

    resp = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("../../untrusted_exif.jpg", raw_exif_jpg, "image/jpeg")},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert "/" not in body["attachment_ref"] and "\\" not in body["attachment_ref"]

    att = client.get(body["attachment_url"])
    assert att.status_code == 200
    assert att.headers["content-type"].startswith("image/jpeg")
    assert b"UrbanEyeTestCam" not in att.content
    assert b"Sensitive home address note" not in att.content
    assert b"Exif" not in att.content

    with Image.open(BytesIO(att.content)) as clean:
        assert clean.format == "JPEG"
        # 60x30 rotated 90 CW (Orientation=6) becomes 30x60 upright
        assert clean.size == (30, 60)
        assert len(clean.getexif()) == 0
        assert not clean.getexif().get_ifd(0x8825)
        assert "exif" not in clean.info
        assert "gps" not in clean.info
        # Original top-left red block moves to top-right after 90 CW rotation
        top_right = clean.getpixel((25, 5))
        bottom_left = clean.getpixel((5, 55))
        assert top_right[0] > 200 and top_right[2] < 50
        assert bottom_left[2] > 200 and bottom_left[0] < 50


def test_png_and_webp_metadata_stripped(isolated_civiceye):
    client, _ = isolated_civiceye

    png_info = PngImagePlugin.PngInfo()
    png_info.add_text("Author", "Private Citizen")
    png_info.add_text("GPS", "18.5204,73.8567")
    png_raw = _make_image_bytes(
        "PNG", mode="RGBA", size=(20, 20), color=(10, 200, 90, 200), pnginfo=png_info
    )
    r_png = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("meta.png", png_raw, "image/png")},
    )
    assert r_png.status_code == 201
    att_png = client.get(r_png.json()["attachment_url"])
    assert b"Private Citizen" not in att_png.content
    assert b"18.5204,73.8567" not in att_png.content
    with Image.open(BytesIO(att_png.content)) as clean_png:
        assert "Author" not in clean_png.info
        assert "GPS" not in clean_png.info
        assert len(clean_png.getexif()) == 0

    exif = Image.Exif()
    exif[0x010F] = "WebPCamera"
    exif[0x8825] = {1: "N", 2: (Fraction(18, 1), Fraction(30, 1), Fraction(0, 1))}
    webp_raw = _make_image_bytes(
        "WEBP", mode="RGB", size=(20, 20), color=(40, 80, 160), exif=exif.tobytes()
    )
    r_webp = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("meta.webp", webp_raw, "image/webp")},
    )
    assert r_webp.status_code == 201
    att_webp = client.get(r_webp.json()["attachment_url"])
    assert b"WebPCamera" not in att_webp.content
    with Image.open(BytesIO(att_webp.content)) as clean_webp:
        assert clean_webp.format == "WEBP"
        assert "exif" not in clean_webp.info
        assert len(clean_webp.getexif()) == 0


def test_invalid_uploads_rejected_and_no_files_persisted(isolated_civiceye):
    client, upload_dir = isolated_civiceye
    default_max_pixels = Image.MAX_IMAGE_PIXELS

    valid_png = _make_image_bytes("PNG", size=(12, 12))
    valid_jpg = _make_image_bytes("JPEG", size=(12, 12))

    # 1. Plain text renamed to .jpg
    r_txt_jpg = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("malicious.jpg", b"not really a jpeg file", "image/jpeg")},
    )
    assert r_txt_jpg.status_code == 400

    # 2. Valid image with misleading non-image MIME
    r_bad_mime = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("valid.png", valid_png, "text/plain")},
    )
    assert r_bad_mime.status_code == 400

    # 3. Valid PNG bytes claiming image/jpeg
    r_mismatch_mime = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("spoof.jpg", valid_png, "image/jpeg")},
    )
    assert r_mismatch_mime.status_code == 400

    # 4. Corrupted JPEG (magic header followed by garbage)
    r_corrupt_jpg = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("bad.jpg", b"\xff\xd8\xff\xe0corrupt-data", "image/jpeg")},
    )
    assert r_corrupt_jpg.status_code == 400

    # 5. Corrupted PNG (signature + broken payload)
    r_corrupt_png = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={
            "photo": (
                "bad.png",
                b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDRbroken",
                "image/png",
            )
        },
    )
    assert r_corrupt_png.status_code == 400

    # 6. Unsupported image format (BMP masquerading as JPEG)
    bmp_bytes = _make_image_bytes("BMP", size=(12, 12))
    r_bmp = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("image.bmp", bmp_bytes, "image/jpeg")},
    )
    assert r_bmp.status_code == 400

    # 7. Truncated JPEG & PNG
    r_trunc_jpg = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("half.jpg", valid_jpg[: len(valid_jpg) // 2], "image/jpeg")},
    )
    assert r_trunc_jpg.status_code == 400

    r_trunc_png = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("half.png", valid_png[: len(valid_png) // 2], "image/png")},
    )
    assert r_trunc_png.status_code == 400

    # 8. Exceeding 5 MB upload limit
    oversized = b"\x89PNG\r\n\x1a\n" + (b"\x00" * (5 * 1024 * 1024 + 128))
    r_size = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("toolarge.png", oversized, "image/png")},
    )
    assert r_size.status_code == 413

    # 9. Exceeding 25-megapixel decoded limit (5001 x 5001 solid PNG compresses < 150 KB)
    bomb_25mp = _make_image_bytes("PNG", mode="L", size=(5001, 5001), color=128)
    assert len(bomb_25mp) < 5 * 1024 * 1024
    r_25mp = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("bomb25mp.png", bomb_25mp, "image/png")},
    )
    assert r_25mp.status_code == 400

    # 10. Exceeding 10,000-pixel single dimension (10001 x 2 < 25 MP)
    wide_banner = _make_image_bytes("PNG", mode="L", size=(10001, 2), color=200)
    r_dim = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("wide.png", wide_banner, "image/png")},
    )
    assert r_dim.status_code == 400

    # 11. Animated WebP and APNG rejected
    f1 = Image.new("RGB", (8, 8), (255, 0, 0))
    f2 = Image.new("RGB", (8, 8), (0, 255, 0))
    anim_webp = BytesIO()
    f1.save(anim_webp, format="WEBP", save_all=True, append_images=[f2], duration=100)
    r_anim_webp = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("anim.webp", anim_webp.getvalue(), "image/webp")},
    )
    assert r_anim_webp.status_code == 400

    anim_png = BytesIO()
    f1.save(anim_png, format="PNG", save_all=True, append_images=[f2], duration=100)
    r_anim_png = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("anim.png", anim_png.getvalue(), "image/png")},
    )
    assert r_anim_png.status_code == 400

    # Confirm Pillow global config was not modified
    assert Image.MAX_IMAGE_PIXELS == default_max_pixels

    # Confirm failed uploads wrote zero files or temp files into upload_dir
    if upload_dir.exists():
        assert list(upload_dir.iterdir()) == []


def test_storage_does_not_overwrite_and_cleans_up_on_db_error(
    isolated_civiceye, monkeypatch: pytest.MonkeyPatch
):
    client, upload_dir = isolated_civiceye
    from app import image_sanitiser

    img_bytes = _make_image_bytes("PNG", size=(10, 10), color=(10, 20, 30))
    sanitised = image_sanitiser.validate_and_sanitise_image(
        img_bytes, declared_mime="image/png"
    )

    # Existing attachment file collision must fall back to another UUID without overwriting
    fixed_existing = UUID("11111111111111111111111111111111")
    fresh_uuid = UUID("22222222222222222222222222222222")
    upload_dir.mkdir(parents=True, exist_ok=True)
    sentinel_file = upload_dir / f"{fixed_existing.hex}.png"
    sentinel_file.write_bytes(b"existing-attachment-sentinel")

    with patch.object(image_sanitiser, "uuid4", side_effect=[fixed_existing, fresh_uuid]):
        ref, path = image_sanitiser.save_sanitised_attachment(upload_dir, sanitised)

    assert ref == f"{fresh_uuid.hex}.png"
    assert path.is_file()
    assert sentinel_file.read_bytes() == b"existing-attachment-sentinel"
    assert [p.name for p in upload_dir.iterdir() if p.name.startswith(".tmp_")] == []

    # Simulate DB commit failure during complaint creation -> uploaded attachment must be unlinked
    from sqlalchemy.orm import Session

    def failing_commit(_self):
        raise RuntimeError("Simulated DB commit failure")

    monkeypatch.setattr(Session, "commit", failing_commit)

    with pytest.raises(RuntimeError, match="Simulated DB commit failure"):
        client.post(
            "/api/v1/civiceye/complaints",
            data=_complaint_form_fields(),
            files={"photo": ("ok.png", img_bytes, "image/png")},
        )

    remaining_names = sorted(p.name for p in upload_dir.iterdir())
    assert remaining_names == sorted([sentinel_file.name, path.name])


def test_attachment_path_traversal_rejected(isolated_civiceye):
    client, _ = isolated_civiceye
    r = client.get("/api/v1/civiceye/attachments/..%2F..%2Fapp%2Fconfig.py")
    assert r.status_code in (400, 404)


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    return (
        struct.pack(">I", len(data))
        + chunk_type
        + data
        + struct.pack(">I", zlib.crc32(chunk_type + data) & 0xFFFFFFFF)
    )


def _build_crafted_png_header(width: int, height: int) -> bytes:
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr) + _png_chunk(b"IEND", b"")


def _build_exact_size_png(target_bytes: int) -> bytes:
    base = _make_image_bytes("PNG", mode="RGB", size=(4, 4), color=(12, 34, 56))
    # Insert a tEXt chunk before the 12-byte IEND chunk so total file size equals target_bytes
    prefix = b"Pad\x00"
    overhead = 12 + len(prefix)  # length(4) + type(4) + crc(4) + keyword+NUL
    pad_len = target_bytes - len(base) - overhead
    assert pad_len >= 0
    padded = base[:-12] + _png_chunk(b"tEXt", prefix + (b"A" * pad_len)) + base[-12:]
    assert len(padded) == target_bytes
    return padded


def test_png_trns_and_la_transparency_preserved_pixel_accurate(isolated_civiceye):
    client, _ = isolated_civiceye

    # 1. RGB PNG with colour-key tRNS chunk
    rgb = Image.new("RGB", (20, 20), (10, 20, 30))
    for x in range(10):
        for y in range(20):
            rgb.putpixel((x, y), (220, 40, 60))
    rgb_buf = BytesIO()
    rgb.save(rgb_buf, format="PNG", transparency=(10, 20, 30))
    with Image.open(BytesIO(rgb_buf.getvalue())) as check_rgb:
        assert check_rgb.mode == "RGB"
        assert check_rgb.info.get("transparency") == (10, 20, 30)

    r_rgb = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("rgb_trns.png", rgb_buf.getvalue(), "image/png")},
    )
    assert r_rgb.status_code == 201, r_rgb.text
    att_rgb = client.get(r_rgb.json()["attachment_url"])
    assert att_rgb.status_code == 200
    with Image.open(BytesIO(att_rgb.content)) as stored_rgb:
        assert stored_rgb.format == "PNG"
        assert stored_rgb.mode == "RGBA"
        assert stored_rgb.size == (20, 20)
        assert "transparency" not in stored_rgb.info
        assert stored_rgb.getpixel((2, 2)) == (220, 40, 60, 255)
        assert stored_rgb.getpixel((15, 15))[3] == 0

    # 2. Grayscale L PNG with integer tRNS key
    gray = Image.new("L", (20, 20), 42)
    for x in range(10):
        for y in range(20):
            gray.putpixel((x, y), 180)
    gray_buf = BytesIO()
    gray.save(gray_buf, format="PNG", transparency=42)
    with Image.open(BytesIO(gray_buf.getvalue())) as check_gray:
        assert check_gray.mode == "L"
        assert check_gray.info.get("transparency") == 42

    r_gray = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("gray_trns.png", gray_buf.getvalue(), "image/png")},
    )
    assert r_gray.status_code == 201, r_gray.text
    att_gray = client.get(r_gray.json()["attachment_url"])
    assert att_gray.status_code == 200
    with Image.open(BytesIO(att_gray.content)) as stored_gray:
        assert stored_gray.format == "PNG"
        assert stored_gray.mode == "LA"
        assert stored_gray.size == (20, 20)
        assert "transparency" not in stored_gray.info
        assert stored_gray.getpixel((2, 2)) == (180, 255)
        assert stored_gray.getpixel((15, 15)) == (42, 0)

    # 3. Palette PNG with partial-alpha tRNS table
    pal = Image.new("P", (3, 2))
    pal.putpalette([255, 0, 0, 0, 255, 0, 0, 0, 255])
    pal.putdata([0, 1, 2, 0, 1, 2])
    pal_buf = BytesIO()
    pal.save(pal_buf, format="PNG", transparency=b"\xff\x80\x00")
    r_pal = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("pal_trns.png", pal_buf.getvalue(), "image/png")},
    )
    assert r_pal.status_code == 201, r_pal.text
    att_pal = client.get(r_pal.json()["attachment_url"])
    with Image.open(BytesIO(att_pal.content)) as stored_pal:
        assert stored_pal.format == "PNG"
        assert stored_pal.mode == "RGBA"
        assert "transparency" not in stored_pal.info
        assert stored_pal.getpixel((0, 0)) == (255, 0, 0, 255)
        assert stored_pal.getpixel((1, 0)) == (0, 255, 0, 128)
        assert stored_pal.getpixel((2, 0)) == (0, 0, 255, 0)

    # 4. LA PNG preservation
    la = Image.new("LA", (12, 12), (90, 140))
    la.putpixel((0, 0), (200, 255))
    la_buf = BytesIO()
    la.save(la_buf, format="PNG")
    r_la = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("la.png", la_buf.getvalue(), "image/png")},
    )
    assert r_la.status_code == 201, r_la.text
    att_la = client.get(r_la.json()["attachment_url"])
    with Image.open(BytesIO(att_la.content)) as stored_la:
        assert stored_la.format == "PNG"
        assert stored_la.mode == "LA"
        assert stored_la.getpixel((0, 0)) == (200, 255)
        assert stored_la.getpixel((6, 6)) == (90, 140)

    # 5. JPEG target composites alpha (RGBA, LA, RGB+tRNS, L+tRNS) onto white background
    from app import image_sanitiser

    with Image.open(BytesIO(rgb_buf.getvalue())) as rgb_trns_img:
        rgb_trns_img.load()
        norm_rgb = image_sanitiser._normalize_mode_for_output(rgb_trns_img, "JPEG")
        try:
            assert norm_rgb.mode == "RGB"
            assert norm_rgb.getpixel((2, 2)) == (220, 40, 60)
            assert norm_rgb.getpixel((15, 15)) == (255, 255, 255)
        finally:
            norm_rgb.close()

    with Image.open(BytesIO(gray_buf.getvalue())) as gray_trns_img:
        gray_trns_img.load()
        norm_gray = image_sanitiser._normalize_mode_for_output(gray_trns_img, "JPEG")
        try:
            assert norm_gray.mode == "RGB"
            assert norm_gray.getpixel((2, 2)) == (180, 180, 180)
            assert norm_gray.getpixel((15, 15)) == (255, 255, 255)
        finally:
            norm_gray.close()


def test_decompression_bomb_crafted_header_rejected_before_decode_and_globals_untouched(
    isolated_civiceye, monkeypatch: pytest.MonkeyPatch
):
    client, upload_dir = isolated_civiceye
    before_filters = list(warnings.filters)
    before_max_pixels = Image.MAX_IMAGE_PIXELS

    load_calls = 0
    orig_image_load = Image.Image.load
    orig_png_load = PngImagePlugin.PngImageFile.load

    def spy_image_load(self, *args, **kwargs):
        nonlocal load_calls
        load_calls += 1
        return orig_image_load(self, *args, **kwargs)

    def spy_png_load(self, *args, **kwargs):
        nonlocal load_calls
        load_calls += 1
        return orig_png_load(self, *args, **kwargs)

    monkeypatch.setattr(Image.Image, "load", spy_image_load)
    monkeypatch.setattr(PngImagePlugin.PngImageFile, "load", spy_png_load)

    # 10,000 x 10,000 = 100 MP > Pillow's MAX_IMAGE_PIXELS warning threshold (~89.48 MP) and > 25 MP limit
    crafted_100mp = _build_crafted_png_header(10_000, 10_000)
    r_warn = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("bomb_100mp.png", crafted_100mp, "image/png")},
    )
    assert r_warn.status_code == 400
    assert load_calls == 0

    # 15,000 x 15,000 = 225 MP > 2 * Pillow MAX_IMAGE_PIXELS (triggers DecompressionBombError)
    crafted_225mp = _build_crafted_png_header(15_000, 15_000)
    r_err = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("bomb_225mp.png", crafted_225mp, "image/png")},
    )
    assert r_err.status_code == 400
    assert load_calls == 0

    assert list(warnings.filters) == before_filters
    assert Image.MAX_IMAGE_PIXELS == before_max_pixels
    if upload_dir.exists():
        assert list(upload_dir.iterdir()) == []


def test_boundary_exact_limits_and_output_size_rejection(isolated_civiceye):
    client, upload_dir = isolated_civiceye
    from app import config as app_config
    from app import image_sanitiser

    # 1. Exact 5 MB input size accepted and stripped cleanly
    exact_5mb = _build_exact_size_png(app_config.MAX_UPLOAD_BYTES)
    r_5mb = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("exact5mb.png", exact_5mb, "image/png")},
    )
    assert r_5mb.status_code == 201, r_5mb.text
    att_5mb = client.get(r_5mb.json()["attachment_url"])
    assert att_5mb.status_code == 200
    assert len(att_5mb.content) < 1024

    # 2. Exact 25,000,000 pixel boundary (5000 x 5000 1-bit PNG) accepted
    exact_25mp = _make_image_bytes("PNG", mode="1", size=(5000, 5000), color=1)
    r_25mp = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("exact25mp.png", exact_25mp, "image/png")},
    )
    assert r_25mp.status_code == 201, r_25mp.text
    att_25mp = client.get(r_25mp.json()["attachment_url"])
    with Image.open(BytesIO(att_25mp.content)) as stored_25mp:
        assert stored_25mp.size == (5000, 5000)

    # 3. Exact 10,000 dimension boundary (10000 x 1 and 1 x 10000) accepted
    for dims in ((10_000, 1), (1, 10_000)):
        edge_img = _make_image_bytes("PNG", mode="L", size=dims, color=120)
        r_edge = client.post(
            "/api/v1/civiceye/complaints",
            data=_complaint_form_fields(),
            files={"photo": ("edge.png", edge_img, "image/png")},
        )
        assert r_edge.status_code == 201, r_edge.text
        att_edge = client.get(r_edge.json()["attachment_url"])
        with Image.open(BytesIO(att_edge.content)) as stored_edge:
            assert stored_edge.size == dims

    # 4. Bounded writer unit check aborts immediately on small max_output_bytes
    sample_rgb = _make_image_bytes("JPEG", mode="RGB", size=(256, 256), color=(90, 120, 150))
    with pytest.raises(image_sanitiser.ImageValidationError) as exc_info:
        image_sanitiser.validate_and_sanitise_image(
            sample_rgb, declared_mime="image/jpeg", max_output_bytes=128
        )
    assert exc_info.value.status_code == 413

    # 5. Real < 5 MB JPEG whose re-encoded output exceeds 5 MB must fail with 413 and leave no files
    rng = random.Random(42)
    noisy = Image.frombytes("RGB", (3500, 3500), rng.randbytes(3500 * 3500 * 3))
    noisy_buf = BytesIO()
    noisy.save(noisy_buf, format="JPEG", quality=35)
    noisy.close()
    noisy_bytes = noisy_buf.getvalue()
    assert len(noisy_bytes) < app_config.MAX_UPLOAD_BYTES

    before_files = set(p.name for p in upload_dir.iterdir())
    r_out_limit = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("expands.jpg", noisy_bytes, "image/jpeg")},
    )
    assert r_out_limit.status_code == 413
    assert "output size limit" in r_out_limit.json()["detail"].lower()
    after_files = set(p.name for p in upload_dir.iterdir())
    assert after_files == before_files


def test_untrusted_extension_mime_parameters_and_truncated_webp(isolated_civiceye):
    client, upload_dir = isolated_civiceye
    valid_jpg = _make_image_bytes("JPEG", size=(24, 24), color=(80, 140, 200))

    # 1. Untrusted .txt extension with valid JPEG bytes and matching image/jpeg MIME
    r_txt_ext = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("untrusted.txt", valid_jpg, "image/jpeg")},
    )
    assert r_txt_ext.status_code == 201, r_txt_ext.text
    assert r_txt_ext.json()["attachment_ref"].endswith(".jpg")

    # 2. Valid MIME with standard parameter (charset=utf-8)
    r_param_mime = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("photo.jpeg", valid_jpg, "image/jpeg; charset=utf-8")},
    )
    assert r_param_mime.status_code == 201, r_param_mime.text
    assert r_param_mime.json()["attachment_ref"].endswith(".jpg")

    # 3. Truncated WebP rejected without saving files
    valid_webp = _make_image_bytes("WEBP", size=(48, 48), color=(30, 90, 150))
    before = set(p.name for p in upload_dir.iterdir())
    r_trunc_webp = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("half.webp", valid_webp[: len(valid_webp) // 2], "image/webp")},
    )
    assert r_trunc_webp.status_code == 400
    assert set(p.name for p in upload_dir.iterdir()) == before


def test_optional_and_empty_upload_handling(isolated_civiceye):
    client, upload_dir = isolated_civiceye

    # 1. Optional upload omitted completely
    r_omitted = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
    )
    assert r_omitted.status_code == 201, r_omitted.text
    assert r_omitted.json()["attachment_ref"] is None
    assert r_omitted.json()["attachment_url"] is None

    # 2. Empty browser file input (empty filename + zero bytes)
    r_empty_browser = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("", b"", "application/octet-stream")},
    )
    assert r_empty_browser.status_code == 201, r_empty_browser.text
    assert r_empty_browser.json()["attachment_ref"] is None
    assert r_empty_browser.json()["attachment_url"] is None

    # 3. Named empty image file with zero bytes must fail with 400
    r_named_empty = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("empty.jpg", b"", "image/jpeg")},
    )
    assert r_named_empty.status_code == 400
    if upload_dir.exists():
        assert list(upload_dir.iterdir()) == []


def test_comprehensive_metadata_removal_jpeg_png_webp(isolated_civiceye):
    client, _ = isolated_civiceye

    # 1. JPEG: EXIF + GPS + XMP + IPTC/APP13 + COM comment + ICC profile
    exif = Image.Exif()
    exif[0x010F] = "SecretJpegMake"
    exif[0x8825] = {1: "N", 2: (Fraction(18, 1), Fraction(31, 1), Fraction(0, 1))}
    jpg_buf = BytesIO()
    Image.new("RGB", (24, 24), (20, 60, 120)).save(
        jpg_buf,
        format="JPEG",
        exif=exif.tobytes(),
        icc_profile=b"SECRET_JPEG_ICC_PROFILE" * 4,
        comment=b"SECRET_JPEG_COMMENT",
        xmp=b'<x:xmpmeta xmlns:x="adobe:ns:meta/">SECRET_JPEG_XMP</x:xmpmeta>',
    )
    app13_payload = b"Photoshop 3.0\x008BIM\x04\x04\x00\x00\x00\x00\x00\x10SECRET_IPTC_TAG"
    app13_seg = b"\xff\xed" + struct.pack(">H", len(app13_payload) + 2) + app13_payload
    raw_jpg = jpg_buf.getvalue()[:2] + app13_seg + jpg_buf.getvalue()[2:]
    with Image.open(BytesIO(raw_jpg)) as in_jpg:
        assert "exif" in in_jpg.info
        assert "xmp" in in_jpg.info
        assert "photoshop" in in_jpg.info
        assert "comment" in in_jpg.info
        assert "icc_profile" in in_jpg.info

    r_jpg = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("full_meta.jpg", raw_jpg, "image/jpeg")},
    )
    assert r_jpg.status_code == 201, r_jpg.text
    att_jpg = client.get(r_jpg.json()["attachment_url"])
    for secret in (
        b"SecretJpegMake",
        b"SECRET_JPEG_ICC_PROFILE",
        b"SECRET_JPEG_COMMENT",
        b"SECRET_JPEG_XMP",
        b"SECRET_IPTC_TAG",
        b"Photoshop 3.0",
        b"http://ns.adobe.com/xap/",
        b"Exif",
    ):
        assert secret not in att_jpg.content
    with Image.open(BytesIO(att_jpg.content)) as clean_jpg:
        assert len(clean_jpg.getexif()) == 0
        for key in ("exif", "xmp", "photoshop", "comment", "icc_profile"):
            assert key not in clean_jpg.info

    # 2. PNG: tEXt + zTXt + iTXt + eXIf + iCCP
    png_info = PngImagePlugin.PngInfo()
    png_info.add_text("Author", "SECRET_PNG_TEXT")
    png_info.add_text("ZipNote", "SECRET_PNG_ZTXT", zip=True)
    png_info.add_itxt("IntlNote", "SECRET_PNG_ITXT", lang="en", tkey="IntlNote")
    png_exif = Image.Exif()
    png_exif[0x010F] = "SecretPngMake"
    png_raw = _make_image_bytes(
        "PNG",
        mode="RGBA",
        size=(24, 24),
        color=(50, 150, 200, 180),
        pnginfo=png_info,
        exif=png_exif.tobytes(),
        icc_profile=b"SECRET_PNG_ICC" * 4,
    )
    for chunk_sig in (b"tEXt", b"zTXt", b"iTXt", b"eXIf", b"iCCP"):
        assert chunk_sig in png_raw

    r_png = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("full_meta.png", png_raw, "image/png")},
    )
    assert r_png.status_code == 201, r_png.text
    att_png = client.get(r_png.json()["attachment_url"])
    for chunk_sig in (b"tEXt", b"zTXt", b"iTXt", b"eXIf", b"iCCP", b"SECRET_PNG"):
        assert chunk_sig not in att_png.content
    with Image.open(BytesIO(att_png.content)) as clean_png:
        assert len(clean_png.getexif()) == 0
        assert clean_png.info == {}

    # 3. WebP: EXIF/GPS + XMP + ICC profile
    webp_exif = Image.Exif()
    webp_exif[0x010F] = "SecretWebpMake"
    webp_exif[0x8825] = {1: "N", 2: (Fraction(18, 1), Fraction(30, 1), Fraction(0, 1))}
    webp_raw = _make_image_bytes(
        "WEBP",
        mode="RGB",
        size=(24, 24),
        color=(90, 120, 180),
        exif=webp_exif.tobytes(),
        xmp=b"<x:xmpmeta>SECRET_WEBP_XMP</x:xmpmeta>",
        icc_profile=b"SECRET_WEBP_ICC" * 4,
    )
    assert b"SecretWebpMake" in webp_raw
    assert b"SECRET_WEBP_XMP" in webp_raw
    assert b"SECRET_WEBP_ICC" in webp_raw

    r_webp = client.post(
        "/api/v1/civiceye/complaints",
        data=_complaint_form_fields(),
        files={"photo": ("full_meta.webp", webp_raw, "image/webp")},
    )
    assert r_webp.status_code == 201, r_webp.text
    att_webp = client.get(r_webp.json()["attachment_url"])
    for secret in (b"SecretWebpMake", b"SECRET_WEBP_XMP", b"SECRET_WEBP_ICC"):
        assert secret not in att_webp.content
    with Image.open(BytesIO(att_webp.content)) as clean_webp:
        assert len(clean_webp.getexif()) == 0
        for key in ("exif", "xmp", "icc_profile"):
            assert key not in clean_webp.info


def test_attachment_retrieval_errors_without_path_disclosure(isolated_civiceye):
    client, upload_dir = isolated_civiceye

    cases = [
        ("not-a-valid-ref.jpg", 400),
        ("0123456789abcdef0123456789abcdef.gif", 400),
        ("A" * 32 + ".jpg", 400),  # uppercase UUID intentionally rejected
        ("0" * 32 + ".jpg", 404),  # valid format, missing file
    ]
    for ref, expected_status in cases:
        resp = client.get(f"/api/v1/civiceye/attachments/{ref}")
        assert resp.status_code == expected_status
        body_text = resp.text
        assert str(upload_dir) not in body_text
        assert "uploads" not in body_text.lower()
        assert "\\" not in body_text


def test_read_bounded_upload_stops_early():
    from app import image_sanitiser

    class _GiantStream:
        def __init__(self, total_bytes: int, hard_stop_after: int) -> None:
            self.remaining = total_bytes
            self.hard_stop_after = hard_stop_after
            self.bytes_read = 0

        def read(self, n: int = -1) -> bytes:
            if self.bytes_read > self.hard_stop_after:
                raise AssertionError(
                    f"Stream consumed past limit ({self.bytes_read} > {self.hard_stop_after})"
                )
            if self.remaining <= 0:
                return b""
            take = min(n if n >= 0 else self.remaining, self.remaining)
            self.remaining -= take
            self.bytes_read += take
            return b"x" * take

    stream = _GiantStream(total_bytes=100 * 1024 * 1024, hard_stop_after=1024 + 256)
    with pytest.raises(image_sanitiser.ImageValidationError) as exc_info:
        image_sanitiser.read_bounded_upload(stream, max_bytes=1024, chunk_size=256)
    assert exc_info.value.status_code == 413
    assert stream.bytes_read == 1025


def test_storage_fallback_exclusive_create_collision_and_partial_cleanup(
    isolated_civiceye, monkeypatch: pytest.MonkeyPatch
):
    _, upload_dir = isolated_civiceye
    from app import image_sanitiser

    img_bytes = _make_image_bytes("PNG", size=(10, 10), color=(40, 80, 120))
    sanitised = image_sanitiser.validate_and_sanitise_image(img_bytes, declared_mime="image/png")

    def fail_hard_link(_src, _dst):
        raise OSError("Simulated filesystem without hard link support")

    monkeypatch.setattr(os, "link", fail_hard_link)

    # 1. Collision in fallback mode must not overwrite existing attachment
    existing_uuid = UUID("aaaaaaaaaaaa4aaa8aaaaaaaaaaaaaaa")
    next_uuid = UUID("bbbbbbbbbbbb4bbb8bbbbbbbbbbbbbbb")
    upload_dir.mkdir(parents=True, exist_ok=True)
    sentinel = upload_dir / f"{existing_uuid.hex}.png"
    sentinel.write_bytes(b"keep-me-intact")

    with patch.object(image_sanitiser, "uuid4", side_effect=[existing_uuid, next_uuid]):
        ref, target = image_sanitiser.save_sanitised_attachment(upload_dir, sanitised)

    assert ref == f"{next_uuid.hex}.png"
    assert target.read_bytes() == sanitised.data
    assert sentinel.read_bytes() == b"keep-me-intact"
    assert [p.name for p in upload_dir.iterdir() if p.name.startswith(".tmp_")] == []

    # 2. Failure during fallback fsync must remove partial target file and temp file
    real_fsync = os.fsync
    fsync_calls = 0

    def fail_second_fsync(fd: int) -> None:
        nonlocal fsync_calls
        fsync_calls += 1
        if fsync_calls == 2:
            raise OSError("Simulated disk full during fallback fsync")
        real_fsync(fd)

    monkeypatch.setattr(os, "fsync", fail_second_fsync)
    failing_uuid = UUID("cccccccccccc4ccc8ccccccccccccccc")
    with patch.object(image_sanitiser, "uuid4", return_value=failing_uuid):
        with pytest.raises(OSError, match="Simulated disk full"):
            image_sanitiser.save_sanitised_attachment(upload_dir, sanitised)

    assert sorted(p.name for p in upload_dir.iterdir()) == sorted([sentinel.name, target.name])


def test_complaint_upload_nonblocking_and_no_tobytes_copy(
    isolated_civiceye, monkeypatch: pytest.MonkeyPatch
):
    _, _ = isolated_civiceye
    from app import main as app_main
    from app.routers import civiceye as civiceye_router
    from app import image_sanitiser

    # 1. Endpoint must be a sync `def` handler so FastAPI offloads CPU/disk/DB work to threadpool
    assert not inspect.iscoroutinefunction(civiceye_router.create_complaint)

    # 2. Confirm validate_and_sanitise_image does not invoke Image.tobytes()
    def fail_tobytes(self, *args, **kwargs):
        raise AssertionError("Image.tobytes() must not be called during sanitisation")

    monkeypatch.setattr(Image.Image, "tobytes", fail_tobytes)
    img_bytes = _make_image_bytes("PNG", mode="RGBA", size=(32, 32), color=(10, 20, 30, 128))
    sanitised = image_sanitiser.validate_and_sanitise_image(img_bytes, declared_mime="image/png")
    assert sanitised.width == 32 and sanitised.height == 32

    # 3. Verify concurrent async requests + health check run cleanly without blocking the event loop
    async def run_concurrent():
        transport = httpx.ASGITransport(app=app_main.app)
        results: list[int] = []
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as ac:
            async def submit_one(idx: int) -> None:
                resp = await ac.post(
                    "/api/v1/civiceye/complaints",
                    data=_complaint_form_fields(),
                    files={"photo": (f"c{idx}.png", img_bytes, "image/png")},
                )
                results.append(resp.status_code)

            async def health_ping() -> None:
                resp = await ac.get("/api/v1/health")
                results.append(resp.status_code)

            async with anyio.create_task_group() as tg:
                for i in range(4):
                    tg.start_soon(submit_one, i)
                tg.start_soon(health_ping)
        return results

    statuses = anyio.run(run_concurrent)
    assert sorted(statuses) == [200, 201, 201, 201, 201]
