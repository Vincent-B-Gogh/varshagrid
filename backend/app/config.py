from dataclasses import dataclass
from pathlib import Path
import os

BACKEND_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_ROOT.parent

DATA_DIR = Path(os.environ.get("CIVICEYE_DATA_DIR", str(BACKEND_ROOT / "data")))
UPLOAD_DIR = Path(os.environ.get("CIVICEYE_UPLOAD_DIR", str(BACKEND_ROOT / "uploads")))

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    f"sqlite:///{(DATA_DIR / 'civiceye.db').as_posix()}",
)

PMC_WARDS_GEOJSON = Path(
    os.environ.get(
        "PMC_WARDS_GEOJSON",
        str(REPO_ROOT / "frontend" / "public" / "data" / "pune-admin-wards.geojson"),
    )
)
PCMC_WARDS_GEOJSON = Path(
    os.environ.get(
        "PCMC_WARDS_GEOJSON",
        str(REPO_ROOT / "frontend" / "public" / "data" / "pcmc-electoral-wards.geojson"),
    )
)

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_SANITISED_OUTPUT_BYTES = MAX_UPLOAD_BYTES  # 5 MB max re-encoded attachment size
UPLOAD_READ_CHUNK_BYTES = 64 * 1024  # 64 KB bounded streaming chunks
MAX_IMAGE_PIXELS = 25_000_000  # 25 megapixels max decoded pixel count
MAX_IMAGE_DIMENSION = 10_000  # 10,000 px max width or height


@dataclass(frozen=True)
class ImageFormatSpec:
    pillow_format: str
    mime_type: str
    canonical_ext: str
    accepted_extensions: tuple[str, ...]


SUPPORTED_IMAGE_FORMATS: tuple[ImageFormatSpec, ...] = (
    ImageFormatSpec("JPEG", "image/jpeg", ".jpg", (".jpg", ".jpeg")),
    ImageFormatSpec("PNG", "image/png", ".png", (".png",)),
    ImageFormatSpec("WEBP", "image/webp", ".webp", (".webp",)),
)

SUPPORTED_PILLOW_FORMATS: tuple[str, ...] = tuple(
    spec.pillow_format for spec in SUPPORTED_IMAGE_FORMATS
)

PILLOW_FORMAT_META: dict[str, tuple[str, str]] = {
    spec.pillow_format: (spec.mime_type, spec.canonical_ext)
    for spec in SUPPORTED_IMAGE_FORMATS
}

ALLOWED_IMAGE_MIME_EXT: dict[str, str] = {
    spec.mime_type: spec.canonical_ext for spec in SUPPORTED_IMAGE_FORMATS
}

IMAGE_EXT_TO_MIME: dict[str, str] = {
    ext: spec.mime_type
    for spec in SUPPORTED_IMAGE_FORMATS
    for ext in spec.accepted_extensions
}

CANONICAL_IMAGE_EXTS: tuple[str, ...] = tuple(
    spec.canonical_ext.lstrip(".") for spec in SUPPORTED_IMAGE_FORMATS
)

# Local MVP CORS restriction — do not expose authority write endpoints publicly without auth
LOCAL_CORS_ORIGINS = [
    origin.strip()
    for origin in os.environ.get(
        "CIVICEYE_CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]
