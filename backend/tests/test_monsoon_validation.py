"""Exhaustive validation tests for Monsoon Memory temporal, source, and spatial rules."""

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import sys

import pytest
from pydantic import ValidationError

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.monsoon_schemas import (  # noqa: E402
    EventSourceCreateIn,
    FloodEventCreateIn,
    FloodEventSummaryOut,
    FloodEventUpdateIn,
    FloodFootprintCreateIn,
)
from app.services.monsoon_validation import (  # noqa: E402
    MAX_GEOJSON_BYTES,
    MAX_GEOJSON_COORDINATES,
    MonsoonValidationError,
    estimate_wgs84_utm_crs_from_bounds,
    get_publication_date_bounds,
    validate_event_temporal,
    validate_geojson_footprint,
    validate_publication_date,
    validate_source_url,
)


def _valid_event_payload(**overrides) -> dict:
    base = {
        "title": "Synthetic Flood Episode",
        "summary": "Synthetic validation payload for temporal and schema checks.",
        "hazard_type": "PLUVIAL",
        "severity": "MODERATE",
        "state_name": "Maharashtra",
        "city_name": "ExampleCity",
        "authority_code": "EXAUTH",
        "date_precision": "EXACT_DATE",
        "start_date": date(2024, 7, 25),
        "end_date": date(2024, 7, 25),
        "event_year": 2024,
        "date_label": "25 Jul 2024",
        "evidence_class": "SIMULATED_DEMO",
        "is_simulated": True,
    }
    base.update(overrides)
    return base


def test_pydantic_schema_strictness_and_lightweight_summary():
    # Extra forbidden fields rejected (prevents sneaking verification_status on create)
    with pytest.raises(ValidationError):
        FloodEventCreateIn(**_valid_event_payload(verification_status="VERIFIED"))

    with pytest.raises(ValidationError):
        FloodEventUpdateIn(verification_status="VERIFIED", reason="Not allowed")

    with pytest.raises(ValidationError):
        FloodEventUpdateIn(title=None, reason="Cannot clear non-null title")

    # Concatenated authority codes rejected
    with pytest.raises(ValidationError):
        FloodEventCreateIn(**_valid_event_payload(authority_code="PMC+PCMC"))

    # Simulation designation required for SIMULATED_DEMO
    with pytest.raises(ValidationError):
        FloodEventCreateIn(**_valid_event_payload(is_simulated=False))

    # FloodEventSummaryOut must not carry footprint geometry fields
    assert "geojson_geometry" not in FloodEventSummaryOut.model_fields


def test_temporal_validation_precisions_and_leap_year_boundaries():
    # EXACT_DATE: equal bounds allowed; unequal rejected; monsoon_year stays None unless set
    exact = validate_event_temporal(
        date_precision="EXACT_DATE",
        start_date=date(2024, 7, 25),
        end_date=date(2024, 7, 25),
        event_year=None,
        monsoon_year=None,
        date_label="25 Jul 2024",
    )
    assert exact.event_year == 2024
    assert exact.monsoon_year is None
    assert exact.occurred_at_utc is None

    with pytest.raises(MonsoonValidationError, match="start_date == end_date"):
        validate_event_temporal(
            date_precision="EXACT_DATE",
            start_date=date(2024, 7, 25),
            end_date=date(2024, 7, 26),
            event_year=2024,
            monsoon_year=None,
            date_label="25 Jul 2024",
        )

    # MONTH_YEAR: leap Feb 2024 (29 days) vs non-leap Feb 2023 (28 days)
    feb_leap = validate_event_temporal(
        date_precision="MONTH_YEAR",
        start_date=date(2024, 2, 1),
        end_date=date(2024, 2, 29),
        event_year=2024,
        monsoon_year=None,
        date_label="Feb 2024",
    )
    assert feb_leap.end_date == date(2024, 2, 29)

    with pytest.raises(MonsoonValidationError, match="final calendar day"):
        validate_event_temporal(
            date_precision="MONTH_YEAR",
            start_date=date(2024, 2, 1),
            end_date=date(2024, 2, 28),
            event_year=2024,
            monsoon_year=None,
            date_label="Feb 2024",
        )

    with pytest.raises(MonsoonValidationError, match="final calendar day"):
        validate_event_temporal(
            date_precision="MONTH_YEAR",
            start_date=date(2023, 2, 1),
            end_date=date(2023, 2, 27),
            event_year=2023,
            monsoon_year=None,
            date_label="Feb 2023",
        )

    # YEAR_ONLY: must span Jan 1 to Dec 31
    yr = validate_event_temporal(
        date_precision="YEAR_ONLY",
        start_date=date(2019, 1, 1),
        end_date=date(2019, 12, 31),
        event_year=None,
        monsoon_year=2019,
        date_label="2019 (Year only)",
    )
    assert yr.event_year == 2019 and yr.monsoon_year == 2019

    with pytest.raises(MonsoonValidationError, match="YYYY-01-01"):
        validate_event_temporal(
            date_precision="YEAR_ONLY",
            start_date=date(2019, 1, 2),
            end_date=date(2019, 12, 31),
            event_year=2019,
            monsoon_year=None,
            date_label="2019",
        )

    # DATE_RANGE across year boundary uses start_date.year; mismatched event_year fails
    cross_yr = validate_event_temporal(
        date_precision="DATE_RANGE",
        start_date=date(2020, 12, 30),
        end_date=date(2021, 1, 2),
        event_year=None,
        monsoon_year=None,
        date_label="30 Dec 2020 - 02 Jan 2021",
    )
    assert cross_yr.event_year == 2020

    with pytest.raises(MonsoonValidationError, match="must equal start_date.year"):
        validate_event_temporal(
            date_precision="DATE_RANGE",
            start_date=date(2020, 12, 30),
            end_date=date(2021, 1, 2),
            event_year=2021,
            monsoon_year=None,
            date_label="Dec 2020 - Jan 2021",
        )

    # APPROXIMATE_DATE allows range and preserves uncertainty label
    approx = validate_event_temporal(
        date_precision="APPROXIMATE_DATE",
        start_date=date(2021, 7, 10),
        end_date=date(2021, 7, 15),
        event_year=2021,
        monsoon_year=None,
        date_label="~Mid July 2021",
    )
    assert approx.date_label == "~Mid July 2021"

    # UNKNOWN rejects dates, year, occurred_at_utc, and non-unknown labels
    unk = validate_event_temporal(
        date_precision="UNKNOWN",
        start_date=None,
        end_date=None,
        event_year=None,
        monsoon_year=None,
        date_label="Unknown date (unlabelled archive)",
    )
    assert unk.start_date is None and unk.event_year is None

    with pytest.raises(MonsoonValidationError, match="explicit unknown-date label"):
        validate_event_temporal(
            date_precision="UNKNOWN",
            start_date=None,
            end_date=None,
            event_year=None,
            monsoon_year=None,
            date_label="2024-07-25",
        )

    # occurred_at_utc must be tz-aware and normalizes to UTC; naive rejected
    ist = timezone(timedelta(hours=5, minutes=30))
    aware_res = validate_event_temporal(
        date_precision="EXACT_DATE",
        start_date=date(2024, 7, 25),
        end_date=date(2024, 7, 25),
        event_year=2024,
        monsoon_year=None,
        date_label="25 Jul 2024",
        occurred_at_utc=datetime(2024, 7, 25, 8, 30, tzinfo=ist),
    )
    assert aware_res.occurred_at_utc == datetime(2024, 7, 25, 3, 0, tzinfo=timezone.utc)

    with pytest.raises(MonsoonValidationError, match="timezone-aware"):
        validate_event_temporal(
            date_precision="EXACT_DATE",
            start_date=date(2024, 7, 25),
            end_date=date(2024, 7, 25),
            event_year=2024,
            monsoon_year=None,
            date_label="25 Jul 2024",
            occurred_at_utc=datetime(2024, 7, 25, 8, 30),
        )


def test_source_url_and_publication_date_precision_validation():
    assert validate_source_url(None) is None
    assert validate_source_url("https://example.org/report.pdf") == "https://example.org/report.pdf"

    for bad_url in (
        "ftp://example.org/doc.pdf",
        "javascript:alert(1)",
        "file:///etc/passwd",
        "https:///missing-host",
        "https://user:secret@example.org/doc",
        "https://example.org/has space",
    ):
        with pytest.raises(MonsoonValidationError):
            validate_source_url(bad_url)

    # Offline archival source without URL succeeds
    offline_src = EventSourceCreateIn(
        title="Municipal Ledger Volume IV",
        publisher="City Archive",
        source_type="ARCHIVAL_RECORD",
        url=None,
        document_ref="ARC-1997-04",
        publication_date=date(1997, 1, 1),
        publication_date_precision="YEAR_ONLY",
        reliability_tier="PRIMARY_OFFICIAL",
    )
    assert offline_src.url is None
    assert get_publication_date_bounds(
        offline_src.publication_date, offline_src.publication_date_precision
    ) == (date(1997, 1, 1), date(1997, 12, 31))

    assert get_publication_date_bounds(date(2024, 2, 1), "MONTH_YEAR") == (
        date(2024, 2, 1),
        date(2024, 2, 29),
    )

    with pytest.raises(MonsoonValidationError, match="1st day"):
        validate_publication_date(date(2024, 2, 15), "MONTH_YEAR")

    with pytest.raises(MonsoonValidationError, match="must be null"):
        validate_publication_date(date(2024, 1, 1), "UNKNOWN")


def test_geojson_footprint_validation_area_and_resource_limits():
    # Valid ~1.1km x 1.1km square near Pune (73.85..73.86, 18.52..18.53) -> ~1.16 km^2
    poly = {
        "type": "Polygon",
        "coordinates": [
            [
                [73.85, 18.52],
                [73.86, 18.52],
                [73.86, 18.53],
                [73.85, 18.53],
                [73.85, 18.52],
            ]
        ],
    }
    res = validate_geojson_footprint(poly)
    assert res.geometry_type == "Polygon"
    assert (res.bbox_min_lon, res.bbox_min_lat, res.bbox_max_lon, res.bbox_max_lat) == (
        73.85,
        18.52,
        73.86,
        18.53,
    )
    # Metric area in UTM 43N must be ~1.17 km^2 (NOT 0.0001 deg^2)
    assert 1.10 < res.area_km2 < 1.25
    assert res.coordinate_count == 5

    # Reject Feature, FeatureCollection, GeometryCollection, Point
    for bad_geo in (
        {"type": "Feature", "geometry": poly, "properties": {}},
        {"type": "FeatureCollection", "features": []},
        {"type": "GeometryCollection", "geometries": [poly]},
        {"type": "Point", "coordinates": [73.85, 18.52]},
    ):
        with pytest.raises(MonsoonValidationError):
            validate_geojson_footprint(bad_geo)

    # Reject self-intersecting bowtie polygon (must NOT silently repair)
    bowtie = {
        "type": "Polygon",
        "coordinates": [[[73.85, 18.52], [73.86, 18.53], [73.86, 18.52], [73.85, 18.53], [73.85, 18.52]]],
    }
    with pytest.raises(MonsoonValidationError, match="self-repair disabled"):
        validate_geojson_footprint(bowtie)

    # Reject out-of-range coords, unsupported CRS, antimeridian jump, malformed JSON, NaN
    with pytest.raises(MonsoonValidationError, match="out of valid WGS84 bounds"):
        validate_geojson_footprint(
            {"type": "Polygon", "coordinates": [[[181.0, 18.5], [182.0, 18.5], [182.0, 18.6], [181.0, 18.5]]]}
        )

    with pytest.raises(MonsoonValidationError, match="Unsupported GeoJSON CRS"):
        validate_geojson_footprint(
            {**poly, "crs": {"type": "name", "properties": {"name": "EPSG:32643"}}}
        )

    with pytest.raises(MonsoonValidationError, match="Antimeridian"):
        validate_geojson_footprint(
            {"type": "Polygon", "coordinates": [[[179.0, 10.0], [-179.0, 10.0], [-179.0, 11.0], [179.0, 10.0]]]}
        )

    with pytest.raises(MonsoonValidationError, match="Malformed GeoJSON JSON"):
        validate_geojson_footprint('{"type":"Polygon","coordinates":[[[NaN,18.5],[73.86,18.5],[73.86,18.6],[NaN,18.5]]]}')

    # Reject > 2 MiB serialized payload BEFORE geometry parsing
    oversized_str = " " * (MAX_GEOJSON_BYTES + 10)
    with pytest.raises(MonsoonValidationError, match="2 MiB"):
        validate_geojson_footprint(oversized_str)

    # Reject > 100,000 coordinate positions
    huge_ring = [[73.85, 18.52]] * (MAX_GEOJSON_COORDINATES + 2)
    with pytest.raises(MonsoonValidationError, match="100000 coordinate positions"):
        validate_geojson_footprint({"type": "Polygon", "coordinates": [huge_ring]})

    # FloodFootprintCreateIn forbids client-supplied bbox or area_km2
    with pytest.raises(ValidationError):
        FloodFootprintCreateIn(
            event_id=1,
            title="Spoofed Area",
            mapping_method="SAR_SATELLITE",
            evidence_class="SIMULATED_DEMO",
            geojson_geometry=poly,
            area_km2=999.0,
            is_simulated=True,
        )


def test_estimate_wgs84_utm_crs_from_bounds_pune_and_edge_cases():
    # Pune bounds resolve cleanly to UTM zone 43N (EPSG:32643)
    assert estimate_wgs84_utm_crs_from_bounds((73.85, 18.52, 73.86, 18.53)) == "EPSG:32643"
    # Southern hemisphere resolves to southern UTM EPSG (327xx)
    assert estimate_wgs84_utm_crs_from_bounds((73.80, -18.55, 73.90, -18.45)) == "EPSG:32743"
    # Zone-boundary spanning bounds fall back deterministically without raising
    zone_edge = estimate_wgs84_utm_crs_from_bounds((71.9, 18.5, 72.1, 18.6))
    assert zone_edge in {"EPSG:32642", "EPSG:32643"}

    for bad_bounds in (
        (73.85, 18.52, 73.86),  # wrong length
        (float("nan"), 18.52, 73.86, 18.53),  # non-finite
        (-181.0, 18.52, 73.86, 18.53),  # longitude out of range
        (73.85, -81.0, 73.86, 18.53),  # latitude outside UTM [-80, 84]
        (73.85, 18.52, 73.86, 85.0),  # latitude > 84
        (73.90, 18.52, 73.80, 18.53),  # inverted lon
        (73.85, 18.60, 73.86, 18.50),  # inverted lat
    ):
        with pytest.raises(MonsoonValidationError):
            estimate_wgs84_utm_crs_from_bounds(bad_bounds)  # type: ignore[arg-type]
