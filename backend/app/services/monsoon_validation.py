"""Domain validation utilities for Monsoon Memory.

Pure validation helpers for historical temporal uncertainty, documentary sources,
GeoJSON flood footprints, and provenance consistency. Independent of FastAPI HTTP
transport and SQLAlchemy sessions.
"""

import calendar
from dataclasses import dataclass
from datetime import date, datetime, timezone
import json
import math
from typing import Any
from urllib.parse import urlsplit

import pyproj
from pyproj.aoi import AreaOfInterest
from pyproj.database import query_utm_crs_info
import shapely
from shapely.geometry import shape
from shapely.validation import explain_validity


class MonsoonError(Exception):
    """Base exception for Monsoon Memory domain operations."""


class MonsoonValidationError(MonsoonError):
    """Raised when domain invariants or input payloads fail validation."""


class MonsoonNotFoundError(MonsoonError):
    """Raised when a referenced Monsoon Memory or CivicEye record does not exist."""


class MonsoonConflictError(MonsoonError):
    """Raised on duplicate unique/claim constraints or invalid lifecycle transitions."""


HAZARD_TYPES: tuple[str, ...] = (
    "RIVERINE",
    "PLUVIAL",
    "RESERVOIR_RELEASE",
    "TIDAL_COASTAL",
    "MULTI_CAUSE",
    "UNKNOWN",
)

EVENT_SEVERITIES: tuple[str, ...] = (
    "LOW",
    "MODERATE",
    "HIGH",
    "SEVERE",
    "EXTREME",
    "UNKNOWN",
)

DATE_PRECISIONS: tuple[str, ...] = (
    "EXACT_DATE",
    "APPROXIMATE_DATE",
    "DATE_RANGE",
    "MONTH_YEAR",
    "YEAR_ONLY",
    "UNKNOWN",
)

EVENT_EVIDENCE_CLASSES: tuple[str, ...] = (
    "HISTORICAL_DOCUMENTED",
    "DIRECT_OBSERVATION",
    "SATELLITE_DERIVED",
    "ANALYTICAL_ESTIMATE",
    "SIMULATED_DEMO",
)

EVENT_VERIFICATION_STATUSES: tuple[str, ...] = (
    "PENDING_VERIFICATION",
    "PARTIALLY_VERIFIED",
    "VERIFIED",
    "DISPUTED",
    "REJECTED",
    "SUPERSEDED",
)

ALLOWED_EVENT_VERIFICATION_TRANSITIONS: dict[str, set[str]] = {
    "PENDING_VERIFICATION": {"PARTIALLY_VERIFIED", "VERIFIED", "DISPUTED", "REJECTED"},
    "PARTIALLY_VERIFIED": {"VERIFIED", "DISPUTED", "REJECTED", "PENDING_VERIFICATION"},
    "VERIFIED": {"DISPUTED", "PARTIALLY_VERIFIED"},
    "DISPUTED": {"PARTIALLY_VERIFIED", "VERIFIED", "REJECTED", "PENDING_VERIFICATION"},
    "REJECTED": {"PENDING_VERIFICATION"},
    "SUPERSEDED": set(),
}

SOURCE_TYPES: tuple[str, ...] = (
    "OFFICIAL_REPORT",
    "HYDROMET_BULLETIN",
    "PEER_REVIEWED_PAPER",
    "NEWS_REPORT",
    "ARCHIVAL_RECORD",
    "SATELLITE_CATALOG",
    "CITIZEN_ARCHIVE",
    "SIMULATED_FIXTURE",
)

RELIABILITY_TIERS: tuple[str, ...] = (
    "PRIMARY_OFFICIAL",
    "PEER_REVIEWED_RESEARCH",
    "SECONDARY_NEWS_ARCHIVE",
    "COMMUNITY_CROWD",
    "UNASSESSED",
)

SOURCE_VERIFICATION_STATUSES: tuple[str, ...] = (
    "CATALOGED_UNREVIEWED",
    "ACCESS_VERIFIED",
    "RETRACTED_OR_BROKEN",
    "ARCHIVED",
)

ACCESS_RESTRICTIONS: tuple[str, ...] = (
    "PUBLIC",
    "RESTRICTED_MOU",
    "COPYRIGHT_CITATION_ONLY",
    "INTERNAL",
)

CITATION_ROLES: tuple[str, ...] = (
    "PRIMARY_BASIS",
    "SUPPORTING",
    "CORROBORATING",
    "CONTRADICTING",
    "CONTEXT_ONLY",
)

LINK_VERIFICATION_STATUSES: tuple[str, ...] = (
    "PROPOSED",
    "VERIFIED",
    "DISPUTED",
    "REJECTED",
)

FOOTPRINT_MAPPING_METHODS: tuple[str, ...] = (
    "OFFICIAL_SURVEY",
    "SAR_SATELLITE",
    "OPTICAL_SATELLITE",
    "REPORTED_APPROX_AREA",
    "DIGITIZED_ARCHIVE",
    "SIMULATED_MODEL",
)

FOOTPRINT_EVIDENCE_CLASSES: tuple[str, ...] = (
    "HISTORICAL_DOCUMENTED",
    "SATELLITE_DERIVED",
    "ANALYTICAL_ESTIMATE",
    "SIMULATED_DEMO",
)

CONFIDENCE_TIERS: tuple[str, ...] = ("HIGH", "MODERATE", "LOW", "UNKNOWN")

FOOTPRINT_VERIFICATION_STATUSES: tuple[str, ...] = (
    "PENDING_VERIFICATION",
    "VERIFIED",
    "APPROXIMATE_REFERENCE",
    "DISPUTED",
    "REJECTED",
    "SUPERSEDED",
)

COMPLAINT_LINK_BASES: tuple[str, ...] = (
    "MANUAL_CURATED",
    "CITIZEN_REFERENCED",
    "AUTHORITY_TRIAGED",
    "SPATIOTEMPORAL_CANDIDATE",
)

MAX_GEOJSON_BYTES = 2 * 1024 * 1024  # 2 MiB serialized geometry cap
MAX_GEOJSON_COORDINATES = 100_000
MAX_PROJECTION_LON_SPAN_DEG = 18.0
MAX_PROJECTION_LAT_SPAN_DEG = 15.0

_ALLOWED_GEOJSON_CRS_NAMES = {
    "EPSG:4326",
    "URN:OGC:DEF:CRS:OGC:1.3:CRS84",
    "URN:OGC:DEF:CRS:EPSG::4326",
    "OGC:CRS84",
}

_UNKNOWN_DATE_KEYWORDS = ("unknown", "undated", "unconfirmed", "unspecified", "uncertain")


@dataclass(frozen=True)
class ValidatedTemporalFields:
    """Normalized temporal bounds and year fields for a flood event."""

    date_precision: str
    start_date: date | None
    end_date: date | None
    event_year: int | None
    monsoon_year: int | None
    date_label: str
    occurred_at_utc: datetime | None


@dataclass(frozen=True)
class ValidatedFootprintGeometry:
    """Validated WGS84 GeoJSON geometry with derived spatial metrics."""

    geometry_type: str
    canonical_geojson: str
    bbox_min_lon: float
    bbox_min_lat: float
    bbox_max_lon: float
    bbox_max_lat: float
    area_km2: float
    coordinate_count: int


def normalize_utc_datetime(
    dt: datetime | None, *, field_name: str = "timestamp"
) -> datetime | None:
    """Validate timezone-awareness and convert a datetime to UTC."""
    if dt is None:
        return None
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise MonsoonValidationError(
            f"{field_name} must be timezone-aware (naive timestamps are rejected)."
        )
    return dt.astimezone(timezone.utc)


def validate_wgs84_pair(
    latitude: float | None,
    longitude: float | None,
    *,
    required: bool = False,
    label: str = "coordinates",
) -> tuple[float | None, float | None]:
    """Validate paired WGS84 coordinates."""
    if latitude is None and longitude is None:
        if required:
            raise MonsoonValidationError(f"{label} are required.")
        return None, None
    if latitude is None or longitude is None:
        raise MonsoonValidationError(
            f"{label}: latitude and longitude must either both be provided or both be null."
        )
    if not (math.isfinite(latitude) and -90.0 <= latitude <= 90.0):
        raise MonsoonValidationError(
            f"{label}: latitude must be finite and between -90 and 90 degrees."
        )
    if not (math.isfinite(longitude) and -180.0 <= longitude <= 180.0):
        raise MonsoonValidationError(
            f"{label}: longitude must be finite and between -180 and 180 degrees."
        )
    return float(latitude), float(longitude)


def validate_event_temporal(
    *,
    date_precision: str,
    start_date: date | None,
    end_date: date | None,
    event_year: int | None,
    monsoon_year: int | None,
    date_label: str,
    occurred_at_utc: datetime | None = None,
) -> ValidatedTemporalFields:
    """Validate event calendar bounds, precision semantics, and uncertainty labels."""
    if date_precision not in DATE_PRECISIONS:
        raise MonsoonValidationError(f"Unsupported date_precision: {date_precision!r}.")

    cleaned_label = date_label.strip()
    if not cleaned_label:
        raise MonsoonValidationError("date_label must not be blank.")

    normalized_ts = normalize_utc_datetime(
        occurred_at_utc, field_name="occurred_at_utc"
    )

    if monsoon_year is not None and not (1800 <= monsoon_year <= 2100):
        raise MonsoonValidationError("monsoon_year must be between 1800 and 2100.")

    if date_precision == "UNKNOWN":
        if start_date is not None or end_date is not None:
            raise MonsoonValidationError(
                "date_precision='UNKNOWN' requires start_date and end_date to be null."
            )
        if event_year is not None:
            raise MonsoonValidationError(
                "date_precision='UNKNOWN' requires event_year to be null."
            )
        if normalized_ts is not None:
            raise MonsoonValidationError(
                "date_precision='UNKNOWN' cannot carry an occurred_at_utc timestamp."
            )
        lower_lbl = cleaned_label.lower()
        if not any(tok in lower_lbl for tok in _UNKNOWN_DATE_KEYWORDS):
            raise MonsoonValidationError(
                "date_precision='UNKNOWN' requires an explicit unknown-date label "
                "(for example, 'Unknown date')."
            )
        return ValidatedTemporalFields(
            date_precision="UNKNOWN",
            start_date=None,
            end_date=None,
            event_year=None,
            monsoon_year=monsoon_year,
            date_label=cleaned_label,
            occurred_at_utc=None,
        )

    if start_date is None or end_date is None:
        raise MonsoonValidationError(
            f"date_precision='{date_precision}' requires both start_date and end_date."
        )
    if end_date < start_date:
        raise MonsoonValidationError("end_date cannot be earlier than start_date.")

    derived_year = start_date.year
    if event_year is not None and event_year != derived_year:
        raise MonsoonValidationError(
            f"event_year ({event_year}) must equal start_date.year ({derived_year})."
        )
    resolved_year = derived_year

    if date_precision == "EXACT_DATE":
        if start_date != end_date:
            raise MonsoonValidationError(
                "date_precision='EXACT_DATE' requires start_date == end_date."
            )
    elif date_precision == "MONTH_YEAR":
        last_day = calendar.monthrange(start_date.year, start_date.month)[1]
        expected_start = date(start_date.year, start_date.month, 1)
        expected_end = date(start_date.year, start_date.month, last_day)
        if start_date != expected_start or end_date != expected_end:
            raise MonsoonValidationError(
                "date_precision='MONTH_YEAR' requires start_date to be the 1st and "
                "end_date to be the final calendar day of that same month."
            )
    elif date_precision == "YEAR_ONLY":
        expected_start = date(start_date.year, 1, 1)
        expected_end = date(start_date.year, 12, 31)
        if start_date != expected_start or end_date != expected_end:
            raise MonsoonValidationError(
                "date_precision='YEAR_ONLY' requires start_date=YYYY-01-01 and "
                "end_date=YYYY-12-31 of the same year."
            )

    return ValidatedTemporalFields(
        date_precision=date_precision,
        start_date=start_date,
        end_date=end_date,
        event_year=resolved_year,
        monsoon_year=monsoon_year,
        date_label=cleaned_label,
        occurred_at_utc=normalized_ts,
    )


def validate_publication_date(
    publication_date: date | None,
    publication_date_precision: str,
) -> tuple[date | None, str]:
    """Validate source publication_date against its stated temporal precision."""
    if publication_date_precision not in DATE_PRECISIONS:
        raise MonsoonValidationError(
            f"Unsupported publication_date_precision: {publication_date_precision!r}."
        )
    if publication_date is None:
        return None, publication_date_precision
    if publication_date_precision == "UNKNOWN":
        raise MonsoonValidationError(
            "publication_date must be null when publication_date_precision='UNKNOWN'."
        )
    if publication_date_precision == "MONTH_YEAR" and publication_date.day != 1:
        raise MonsoonValidationError(
            "Month-precision publication_date must be anchored on the 1st day of the month."
        )
    if publication_date_precision == "YEAR_ONLY" and (
        publication_date.month != 1 or publication_date.day != 1
    ):
        raise MonsoonValidationError(
            "Year-only publication_date must be anchored on YYYY-01-01."
        )
    return publication_date, publication_date_precision


def get_publication_date_bounds(
    publication_date: date | None,
    publication_date_precision: str,
) -> tuple[date | None, date | None]:
    """Interpret a source publication date as inclusive calendar bounds."""
    if publication_date is None or publication_date_precision == "UNKNOWN":
        return None, None
    if publication_date_precision == "MONTH_YEAR":
        last_day = calendar.monthrange(publication_date.year, publication_date.month)[1]
        return publication_date, date(
            publication_date.year, publication_date.month, last_day
        )
    if publication_date_precision == "YEAR_ONLY":
        return publication_date, date(publication_date.year, 12, 31)
    return publication_date, publication_date


def validate_source_url(url: str | None) -> str | None:
    """Validate an optional documentary source URL without fetching it."""
    if url is None:
        return None
    cleaned = url.strip()
    if not cleaned:
        return None
    if any(ch.isspace() or ord(ch) < 32 for ch in cleaned):
        raise MonsoonValidationError("Source URL must not contain whitespace or control characters.")
    try:
        parsed = urlsplit(cleaned)
        port = parsed.port
    except ValueError as exc:
        raise MonsoonValidationError(f"Malformed source URL: {exc}") from exc

    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https"):
        raise MonsoonValidationError(
            "Source URL scheme must be 'http' or 'https'."
        )
    if not parsed.hostname:
        raise MonsoonValidationError("Source URL must include a valid host.")
    if parsed.username is not None or parsed.password is not None:
        raise MonsoonValidationError(
            "Source URL must not contain embedded credentials."
        )
    if port is not None and not (1 <= port <= 65535):
        raise MonsoonValidationError("Source URL port out of range.")
    return cleaned


def validate_simulation_consistency(
    *, evidence_class: str, is_simulated: bool
) -> None:
    """Enforce provenance/simulation consistency."""
    if evidence_class == "SIMULATED_DEMO" and not is_simulated:
        raise MonsoonValidationError(
            "evidence_class='SIMULATED_DEMO' requires is_simulated=True."
        )


def _count_and_validate_rings(rings: Any) -> int:
    """Iteratively validate polygon rings as finite WGS84 coordinates (no recursion)."""
    if not isinstance(rings, list) or not rings:
        raise MonsoonValidationError("Polygon coordinates must be a non-empty list of rings.")

    coord_count = 0
    for ring in rings:
        if not isinstance(ring, list) or len(ring) < 4:
            raise MonsoonValidationError(
                "Each polygon ring must contain at least 4 coordinate positions."
            )
        prev_lon: float | None = None
        for pos in ring:
            if not isinstance(pos, (list, tuple)) or len(pos) < 2 or len(pos) > 3:
                raise MonsoonValidationError(
                    "Each coordinate position must be [longitude, latitude] (or with z)."
                )
            lon_raw, lat_raw = pos[0], pos[1]
            if (
                isinstance(lon_raw, bool)
                or isinstance(lat_raw, bool)
                or not isinstance(lon_raw, (int, float))
                or not isinstance(lat_raw, (int, float))
            ):
                raise MonsoonValidationError("Coordinates must be numeric values.")
            lon = float(lon_raw)
            lat = float(lat_raw)
            if not (math.isfinite(lon) and -180.0 <= lon <= 180.0):
                raise MonsoonValidationError(
                    f"Longitude {lon!r} out of valid WGS84 bounds [-180, 180]."
                )
            if not (math.isfinite(lat) and -90.0 <= lat <= 90.0):
                raise MonsoonValidationError(
                    f"Latitude {lat!r} out of valid WGS84 bounds [-90, 90]."
                )
            if prev_lon is not None and abs(lon - prev_lon) > 180.0:
                raise MonsoonValidationError(
                    "Antimeridian-crossing or >180-degree longitude jump geometries are rejected."
                )
            prev_lon = lon
            coord_count += 1
            if coord_count > MAX_GEOJSON_COORDINATES:
                raise MonsoonValidationError(
                    f"Geometry exceeds maximum {MAX_GEOJSON_COORDINATES} coordinate positions."
                )
    return coord_count


def _inspect_geojson_coordinates(geom_type: str, coordinates: Any) -> int:
    """Iteratively validate coordinate nesting and limits for Polygon / MultiPolygon."""
    if geom_type == "Polygon":
        return _count_and_validate_rings(coordinates)
    if geom_type == "MultiPolygon":
        if not isinstance(coordinates, list) or not coordinates:
            raise MonsoonValidationError(
                "MultiPolygon coordinates must be a non-empty list of polygons."
            )
        total = 0
        for poly_rings in coordinates:
            total += _count_and_validate_rings(poly_rings)
            if total > MAX_GEOJSON_COORDINATES:
                raise MonsoonValidationError(
                    f"Geometry exceeds maximum {MAX_GEOJSON_COORDINATES} coordinate positions."
                )
        return total
    raise MonsoonValidationError(
        f"Unsupported GeoJSON geometry type {geom_type!r}. "
        "Only 'Polygon' and 'MultiPolygon' are allowed."
    )


def validate_geojson_footprint(
    geojson_input: dict[str, Any] | str,
    *,
    expected_geometry_type: str | None = None,
) -> ValidatedFootprintGeometry:
    """Validate a GeoJSON Geometry object and compute canonical GeoJSON, bbox, and UTM area."""
    if isinstance(geojson_input, str):
        raw_bytes = geojson_input.encode("utf-8")
        if len(raw_bytes) > MAX_GEOJSON_BYTES:
            raise MonsoonValidationError(
                f"Serialized GeoJSON geometry exceeds {MAX_GEOJSON_BYTES} bytes (2 MiB) limit."
            )
        try:
            geom_obj = json.loads(
                geojson_input,
                parse_constant=lambda c: (_ for _ in ()).throw(
                    ValueError(f"Invalid non-finite JSON constant: {c}")
                ),
            )
        except (json.JSONDecodeError, ValueError) as exc:
            raise MonsoonValidationError(f"Malformed GeoJSON JSON: {exc}") from exc
    elif isinstance(geojson_input, dict):
        try:
            serialized = json.dumps(
                geojson_input, separators=(",", ":"), allow_nan=False
            )
        except (TypeError, ValueError) as exc:
            raise MonsoonValidationError(f"Invalid GeoJSON object: {exc}") from exc
        if len(serialized.encode("utf-8")) > MAX_GEOJSON_BYTES:
            raise MonsoonValidationError(
                f"Serialized GeoJSON geometry exceeds {MAX_GEOJSON_BYTES} bytes (2 MiB) limit."
            )
        geom_obj = geojson_input
    else:
        raise MonsoonValidationError("GeoJSON geometry must be a JSON object or string.")

    if not isinstance(geom_obj, dict):
        raise MonsoonValidationError("GeoJSON geometry must decode to a JSON object.")

    geom_type = geom_obj.get("type")
    if geom_type in ("Feature", "FeatureCollection"):
        raise MonsoonValidationError(
            f"Expected a GeoJSON Geometry ('Polygon' or 'MultiPolygon'), got {geom_type!r}."
        )
    if geom_type not in ("Polygon", "MultiPolygon"):
        raise MonsoonValidationError(
            f"Unsupported GeoJSON geometry type {geom_type!r}. "
            "Only 'Polygon' and 'MultiPolygon' are allowed."
        )
    if expected_geometry_type is not None and geom_type != expected_geometry_type:
        raise MonsoonValidationError(
            f"Declared geometry_type {expected_geometry_type!r} does not match "
            f"GeoJSON geometry type {geom_type!r}."
        )

    if "crs" in geom_obj and geom_obj["crs"] is not None:
        crs_val = geom_obj["crs"]
        crs_name: str | None = None
        if isinstance(crs_val, dict):
            props = crs_val.get("properties")
            if isinstance(props, dict) and isinstance(props.get("name"), str):
                crs_name = props["name"].strip().upper()
        if crs_name not in _ALLOWED_GEOJSON_CRS_NAMES:
            raise MonsoonValidationError(
                "Unsupported GeoJSON CRS declaration; coordinates must be canonical WGS84 (EPSG:4326)."
            )

    coordinates = geom_obj.get("coordinates")
    coord_count = _inspect_geojson_coordinates(geom_type, coordinates)

    canonical_obj = {"type": geom_type, "coordinates": coordinates}
    canonical_geojson = json.dumps(
        canonical_obj, separators=(",", ":"), allow_nan=False
    )
    if len(canonical_geojson.encode("utf-8")) > MAX_GEOJSON_BYTES:
        raise MonsoonValidationError(
            f"Canonical GeoJSON geometry exceeds {MAX_GEOJSON_BYTES} bytes (2 MiB) limit."
        )

    try:
        geom = shape(canonical_obj)
    except Exception as exc:
        raise MonsoonValidationError(f"Unable to parse GeoJSON geometry: {exc}") from exc

    if geom.is_empty:
        raise MonsoonValidationError("Flood footprint geometry must not be empty.")
    if not geom.is_valid:
        raise MonsoonValidationError(
            f"Invalid GeoJSON geometry (self-repair disabled): {explain_validity(geom)}"
        )

    min_lon, min_lat, max_lon, max_lat = (float(v) for v in geom.bounds)
    if not (
        math.isfinite(min_lon)
        and math.isfinite(min_lat)
        and math.isfinite(max_lon)
        and math.isfinite(max_lat)
    ):
        raise MonsoonValidationError("Geometry bounds must be finite.")
    if min_lat < -80.0 or max_lat > 84.0:
        raise MonsoonValidationError(
            "Geometry extends outside UTM projection bounds [-80, 84] degrees latitude."
        )
    if (max_lon - min_lon) > MAX_PROJECTION_LON_SPAN_DEG or (
        max_lat - min_lat
    ) > MAX_PROJECTION_LAT_SPAN_DEG:
        raise MonsoonValidationError(
            "Geometry spatial extent exceeds single local UTM zone accuracy limits."
        )

    try:
        utm_crs = estimate_wgs84_utm_crs_from_bounds((min_lon, min_lat, max_lon, max_lat))
        transformer = pyproj.Transformer.from_crs("EPSG:4326", utm_crs, always_xy=True)
        geom_utm = shapely.transform(
            geom,
            lambda pts: _transform_coords_array(pts, transformer),
        )
    except MonsoonValidationError:
        raise
    except Exception as exc:
        raise MonsoonValidationError(
            f"Metric projection failed for footprint geometry: {exc}"
        ) from exc

    area_m2 = float(geom_utm.area)
    if not math.isfinite(area_m2) or area_m2 <= 0.0:
        raise MonsoonValidationError(
            "Projected geometry yielded a non-positive or non-finite area."
        )

    return ValidatedFootprintGeometry(
        geometry_type=geom_type,
        canonical_geojson=canonical_geojson,
        bbox_min_lon=min_lon,
        bbox_min_lat=min_lat,
        bbox_max_lon=max_lon,
        bbox_max_lat=max_lat,
        area_km2=round(area_m2 / 1_000_000.0, 6),
        coordinate_count=coord_count,
    )


def estimate_wgs84_utm_crs_from_bounds(
    bounds: tuple[float, float, float, float],
) -> str:
    """Resolve a local WGS84 UTM EPSG code from ``(min_lon, min_lat, max_lon, max_lat)`` bounds."""
    if len(bounds) != 4:
        raise MonsoonValidationError(
            "Geographic bounds must contain 4 values (min_lon, min_lat, max_lon, max_lat)."
        )

    min_lon, min_lat, max_lon, max_lat = (float(v) for v in bounds)
    if not (
        math.isfinite(min_lon)
        and math.isfinite(min_lat)
        and math.isfinite(max_lon)
        and math.isfinite(max_lat)
    ):
        raise MonsoonValidationError("Geographic bounds must contain finite numeric coordinates.")
    if not (-180.0 <= min_lon <= 180.0 and -180.0 <= max_lon <= 180.0):
        raise MonsoonValidationError("Longitude bounds must fall within [-180, 180] degrees.")
    if not (-80.0 <= min_lat <= 84.0 and -80.0 <= max_lat <= 84.0):
        raise MonsoonValidationError("Latitude bounds must fall within UTM limits [-80, 84] degrees.")
    if min_lon > max_lon or min_lat > max_lat:
        raise MonsoonValidationError("Bounds must satisfy min_lon <= max_lon and min_lat <= max_lat.")

    utm_infos = query_utm_crs_info(
        datum_name="WGS 84",
        area_of_interest=AreaOfInterest(
            west_lon_degree=min_lon,
            south_lat_degree=min_lat,
            east_lon_degree=max_lon,
            north_lat_degree=max_lat,
        ),
    )
    if utm_infos:
        return f"{utm_infos[0].auth_name}:{utm_infos[0].code}"

    # Deterministic fallback when AOI straddles a 6-degree UTM zone boundary
    mid_lon = (min_lon + max_lon) / 2.0
    mid_lat = (min_lat + max_lat) / 2.0
    zone = min(60, max(1, int(math.floor((mid_lon + 180.0) / 6.0)) + 1))
    epsg = (32600 if mid_lat >= 0.0 else 32700) + zone
    return f"EPSG:{epsg}"


def _transform_coords_array(pts: Any, transformer: pyproj.Transformer):
    import numpy as np

    xs, ys = transformer.transform(pts[:, 0], pts[:, 1])
    arr = np.column_stack((xs, ys))
    if not np.isfinite(arr).all():
        raise MonsoonValidationError("Projection produced non-finite metric coordinates.")
    return arr
