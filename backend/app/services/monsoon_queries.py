"""Read-only SQL query services for the Pune Monsoon Memory API.

All queries enforce the public Pune scope (``city_name='Pune'``,
``is_simulated=False``, ``verification_status!='REJECTED'``), avoid loading
heavy footprint GeoJSON geometry on list/timeline projections, and strip internal
curator/revision/restricted-source/citizen-PII attributes from API DTOs.
"""

from datetime import date
import json

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session, selectinload

from ..monsoon_models import (
    EventComplaintLink,
    EventSourceLink,
    FloodEvent,
    FloodFootprint,
)
from ..monsoon_schemas import (
    PublicEventDetailOut,
    PublicEventListItemOut,
    PublicEventListOut,
    PublicFootprintFeatureCollectionOut,
    PublicFootprintFeatureOut,
    PublicFootprintFeaturePropertiesOut,
    PublicFootprintMetaOut,
    PublicSourceSummaryOut,
    PublicTimelineItemOut,
)
from .monsoon_validation import MonsoonNotFoundError, MonsoonValidationError

_PUBLIC_CITY = "Pune"
_PUBLIC_ACCESS_RESTRICTIONS = ("PUBLIC", "COPYRIGHT_CITATION_ONLY")

_EVIDENCE_LABELS: dict[str, str] = {
    "HISTORICAL_DOCUMENTED": "Documented Historical Record",
    "DIRECT_OBSERVATION": "Direct Observation",
    "SATELLITE_DERIVED": "Satellite-Derived Evidence",
    "ANALYTICAL_ESTIMATE": "Analytical Estimate",
    "SIMULATED_DEMO": "Simulated Demo",
}

_VERIFICATION_LABELS: dict[str, str] = {
    "PENDING_VERIFICATION": "Pending Verification",
    "PARTIALLY_VERIFIED": "Partially Verified",
    "VERIFIED": "Verified",
    "DISPUTED": "Disputed",
    "REJECTED": "Rejected",
    "SUPERSEDED": "Superseded",
}


def _public_event_predicates():
    return (
        FloodEvent.city_name == _PUBLIC_CITY,
        FloodEvent.is_simulated.is_(False),
        FloodEvent.verification_status != "REJECTED",
    )


def _verified_footprint_exists_expr():
    return exists(
        select(FloodFootprint.id).where(
            FloodFootprint.event_id == FloodEvent.id,
            FloodFootprint.is_simulated.is_(False),
            FloodFootprint.verification_status == "VERIFIED",
        )
    )


def _format_provenance_summary(
    *,
    evidence_class: str,
    verification_status: str,
    has_verified_footprint: bool,
    footprint_count: int | None = None,
    verified_source_count: int | None = None,
) -> str:
    ev_label = _EVIDENCE_LABELS.get(evidence_class, evidence_class)
    ver_label = _VERIFICATION_LABELS.get(verification_status, verification_status)
    fp_note = (
        "Verified footprint available"
        if has_verified_footprint
        else (
            f"{footprint_count} unverified footprint(s)"
            if footprint_count
            else "No footprint ingested"
        )
    )
    parts = [ev_label, f"Status: {ver_label}", fp_note]
    if verified_source_count is not None:
        parts.append(f"Verified citations: {verified_source_count}")
    return " · ".join(parts)


def _build_location_label(
    *,
    locality_text: str | None,
    primary_ward_name: str | None,
    authority_code: str,
    city_name: str,
) -> str:
    place = locality_text or primary_ward_name or city_name
    return f"{place} ({authority_code})"


def _get_public_pune_event_row(db: Session, reference_code: str) -> FloodEvent:
    ref = reference_code.strip().upper()
    row = db.scalars(
        select(FloodEvent)
        .options(
            selectinload(FloodEvent.source_links).selectinload(EventSourceLink.source)
        )
        .where(
            FloodEvent.reference_code == ref,
            *_public_event_predicates(),
        )
    ).first()
    if row is None:
        raise MonsoonNotFoundError(
            f"Public Pune flood event {reference_code!r} not found."
        )
    return row


def list_public_pune_events(
    db: Session,
    *,
    authority_code: str | None = None,
    hazard_type: str | None = None,
    verification_status: str | None = None,
    year: int | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    limit: int = 50,
    offset: int = 0,
) -> PublicEventListOut:
    """List public Pune events with SQL-level filtering, counts, and pagination."""
    if from_date is not None and to_date is not None and from_date > to_date:
        raise MonsoonValidationError("from_date cannot be later than to_date.")

    filters = list(_public_event_predicates())
    if authority_code and authority_code.strip():
        filters.append(FloodEvent.authority_code == authority_code.strip().upper())
    if hazard_type is not None:
        filters.append(FloodEvent.hazard_type == hazard_type)
    if verification_status is not None:
        filters.append(FloodEvent.verification_status == verification_status)
    if year is not None:
        filters.append(FloodEvent.event_year == year)
    if from_date is not None or to_date is not None:
        # Interval overlap strictly excludes UNKNOWN events lacking calendar bounds
        filters.append(FloodEvent.date_precision != "UNKNOWN")
        filters.append(FloodEvent.start_date.is_not(None))
        filters.append(FloodEvent.end_date.is_not(None))
        if from_date is not None:
            filters.append(FloodEvent.end_date >= from_date)
        if to_date is not None:
            filters.append(FloodEvent.start_date <= to_date)

    total = int(
        db.execute(select(func.count(FloodEvent.id)).where(*filters)).scalar_one()
    )

    has_verified_fp = _verified_footprint_exists_expr().label("has_verified_footprint")
    stmt = (
        select(
            FloodEvent.id,
            FloodEvent.reference_code,
            FloodEvent.title,
            FloodEvent.summary,
            FloodEvent.hazard_type,
            FloodEvent.severity,
            FloodEvent.authority_code,
            FloodEvent.primary_ward_name,
            FloodEvent.date_precision,
            FloodEvent.start_date,
            FloodEvent.end_date,
            FloodEvent.date_label,
            FloodEvent.event_year,
            FloodEvent.evidence_class,
            FloodEvent.verification_status,
            has_verified_fp,
            FloodEvent.created_at,
        )
        .where(*filters)
        .order_by(FloodEvent.start_date.desc().nullslast(), FloodEvent.id.desc())
        .limit(limit)
        .offset(offset)
    )
    rows = db.execute(stmt).mappings().all()
    items = [
        PublicEventListItemOut(
            id=r["id"],
            reference_code=r["reference_code"],
            title=r["title"],
            summary=r["summary"],
            hazard_type=r["hazard_type"],
            severity=r["severity"],
            authority_code=r["authority_code"],
            primary_ward_name=r["primary_ward_name"],
            date_precision=r["date_precision"],
            start_date=r["start_date"],
            end_date=r["end_date"],
            date_label=r["date_label"],
            event_year=r["event_year"],
            evidence_class=r["evidence_class"],
            verification_status=r["verification_status"],
            has_verified_footprint=bool(r["has_verified_footprint"]),
            created_at=r["created_at"],
        )
        for r in rows
    ]
    return PublicEventListOut(items=items, total=total, limit=limit, offset=offset)


def get_public_pune_event_detail(
    db: Session, reference_code: str
) -> PublicEventDetailOut:
    """Fetch public Pune event detail with privacy-filtered evidence and metadata."""
    event = _get_public_pune_event_row(db, reference_code)

    # Filter out RESTRICTED_MOU / INTERNAL sources, REJECTED citation links, and curator IDs
    public_sources: list[PublicSourceSummaryOut] = []
    verified_citation_count = 0
    for link in event.source_links:
        src = link.source
        if src is None or link.link_verification_status == "REJECTED":
            continue
        if src.access_restriction not in _PUBLIC_ACCESS_RESTRICTIONS:
            continue
        if link.link_verification_status == "VERIFIED":
            verified_citation_count += 1
        public_sources.append(
            PublicSourceSummaryOut(
                source_code=src.source_code,
                title=src.title,
                publisher=src.publisher,
                source_type=src.source_type,
                url=src.url,
                document_ref=src.document_ref,
                publication_date=src.publication_date,
                publication_date_precision=src.publication_date_precision,
                reliability_tier=src.reliability_tier,
                access_restriction=src.access_restriction,  # type: ignore[arg-type]
                copyright_note=src.copyright_note,
                citation_role=link.citation_role,  # type: ignore[arg-type]
                page_or_section=link.page_or_section,
                evidence_description=link.evidence_description,
                link_verification_status=link.link_verification_status,  # type: ignore[arg-type]
            )
        )

    # Fetch footprint metadata ONLY without loading heavy geojson_geometry text
    fp_rows = (
        db.execute(
            select(
                FloodFootprint.footprint_code,
                FloodFootprint.title,
                FloodFootprint.mapping_method,
                FloodFootprint.evidence_class,
                FloodFootprint.confidence_tier,
                FloodFootprint.verification_status,
                FloodFootprint.spatial_accuracy_desc,
                FloodFootprint.source_crs_text,
                FloodFootprint.geometry_type,
                FloodFootprint.area_km2,
                FloodFootprint.observation_start_date,
                FloodFootprint.observation_end_date,
            )
            .where(
                FloodFootprint.event_id == event.id,
                FloodFootprint.is_simulated.is_(False),
                FloodFootprint.verification_status != "REJECTED",
            )
            .order_by(FloodFootprint.id.asc())
        )
        .mappings()
        .all()
    )
    footprints = [
        PublicFootprintMetaOut(
            footprint_code=r["footprint_code"],
            title=r["title"],
            mapping_method=r["mapping_method"],
            evidence_class=r["evidence_class"],
            confidence_tier=r["confidence_tier"],
            verification_status=r["verification_status"],
            spatial_accuracy_desc=r["spatial_accuracy_desc"],
            source_crs_text=r["source_crs_text"],
            geometry_type=r["geometry_type"],
            area_km2=r["area_km2"],
            observation_start_date=r["observation_start_date"],
            observation_end_date=r["observation_end_date"],
        )
        for r in fp_rows
    ]
    has_verified_fp = any(fp.verification_status == "VERIFIED" for fp in footprints)

    # Aggregate verified/proposed complaint links without exposing PII or complaint rows
    linked_complaints_count = int(
        db.execute(
            select(func.count(EventComplaintLink.id)).where(
                EventComplaintLink.event_id == event.id,
                EventComplaintLink.verification_status != "REJECTED",
            )
        ).scalar_one()
    )

    provenance_summary = _format_provenance_summary(
        evidence_class=event.evidence_class,
        verification_status=event.verification_status,
        has_verified_footprint=has_verified_fp,
        footprint_count=len(footprints),
        verified_source_count=verified_citation_count,
    )

    return PublicEventDetailOut(
        id=event.id,
        reference_code=event.reference_code,
        title=event.title,
        summary=event.summary,
        description=event.description,
        hazard_type=event.hazard_type,  # type: ignore[arg-type]
        severity=event.severity,  # type: ignore[arg-type]
        country_code=event.country_code,
        state_name=event.state_name,
        city_name=event.city_name,
        authority_code=event.authority_code,
        primary_ward_name=event.primary_ward_name,
        affected_wards=list(event.affected_wards_json or []),
        locality_text=event.locality_text,
        centroid_lat=event.centroid_lat,
        centroid_lon=event.centroid_lon,
        date_precision=event.date_precision,  # type: ignore[arg-type]
        start_date=event.start_date,
        end_date=event.end_date,
        event_year=event.event_year,
        monsoon_year=event.monsoon_year,
        date_label=event.date_label,
        occurred_at_utc=event.occurred_at_utc,
        evidence_class=event.evidence_class,  # type: ignore[arg-type]
        verification_status=event.verification_status,  # type: ignore[arg-type]
        superseded_by_event_id=event.superseded_by_event_id,
        sources=public_sources,
        footprints=footprints,
        footprint_count=len(footprints),
        has_verified_footprint=has_verified_fp,
        linked_complaints_count=linked_complaints_count,
        provenance_summary=provenance_summary,
        created_at=event.created_at,
        updated_at=event.updated_at,
    )


def get_public_pune_event_footprints(
    db: Session, reference_code: str
) -> PublicFootprintFeatureCollectionOut:
    """Return validated stored WGS84 footprints for a public Pune event as RFC 7946 GeoJSON."""
    ref = reference_code.strip().upper()
    event_id = db.scalars(
        select(FloodEvent.id).where(
            FloodEvent.reference_code == ref,
            *_public_event_predicates(),
        )
    ).first()
    if event_id is None:
        raise MonsoonNotFoundError(
            f"Public Pune flood event {reference_code!r} not found."
        )

    rows = (
        db.execute(
            select(
                FloodFootprint.footprint_code,
                FloodFootprint.title,
                FloodFootprint.mapping_method,
                FloodFootprint.evidence_class,
                FloodFootprint.confidence_tier,
                FloodFootprint.verification_status,
                FloodFootprint.spatial_accuracy_desc,
                FloodFootprint.area_km2,
                FloodFootprint.observation_start_date,
                FloodFootprint.observation_end_date,
                FloodFootprint.geojson_geometry,
            )
            .where(
                FloodFootprint.event_id == event_id,
                FloodFootprint.is_simulated.is_(False),
                FloodFootprint.verification_status != "REJECTED",
            )
            .order_by(FloodFootprint.id.asc())
        )
        .mappings()
        .all()
    )

    features = [
        PublicFootprintFeatureOut(
            type="Feature",
            id=r["footprint_code"],
            geometry=json.loads(r["geojson_geometry"]),
            properties=PublicFootprintFeaturePropertiesOut(
                footprint_code=r["footprint_code"],
                title=r["title"],
                mapping_method=r["mapping_method"],
                evidence_class=r["evidence_class"],
                confidence_tier=r["confidence_tier"],
                verification_status=r["verification_status"],
                spatial_accuracy_desc=r["spatial_accuracy_desc"],
                area_km2=r["area_km2"],
                observation_start_date=r["observation_start_date"],
                observation_end_date=r["observation_end_date"],
            ),
        )
        for r in rows
    ]
    return PublicFootprintFeatureCollectionOut(type="FeatureCollection", features=features)


def list_public_pune_timeline(db: Session) -> list[PublicTimelineItemOut]:
    """Return ordered lightweight timeline entries for Pune without loading geometries."""
    has_verified_fp = _verified_footprint_exists_expr().label("has_verified_footprint")
    fp_count_sq = (
        select(func.count(FloodFootprint.id))
        .where(
            FloodFootprint.event_id == FloodEvent.id,
            FloodFootprint.is_simulated.is_(False),
            FloodFootprint.verification_status != "REJECTED",
        )
        .correlate(FloodEvent)
        .scalar_subquery()
        .label("footprint_count")
    )

    stmt = (
        select(
            FloodEvent.id,
            FloodEvent.reference_code,
            FloodEvent.date_precision,
            FloodEvent.date_label,
            FloodEvent.title,
            FloodEvent.locality_text,
            FloodEvent.primary_ward_name,
            FloodEvent.authority_code,
            FloodEvent.city_name,
            FloodEvent.hazard_type,
            FloodEvent.event_year,
            FloodEvent.verification_status,
            FloodEvent.evidence_class,
            has_verified_fp,
            fp_count_sq,
        )
        .where(*_public_event_predicates())
        .order_by(
            FloodEvent.start_date.asc().nullslast(),
            FloodEvent.end_date.asc().nullslast(),
            FloodEvent.id.asc(),
        )
    )
    rows = db.execute(stmt).mappings().all()
    return [
        PublicTimelineItemOut(
            id=r["id"],
            reference_code=r["reference_code"],
            date_precision=r["date_precision"],
            date_label=r["date_label"],
            title=r["title"],
            location_label=_build_location_label(
                locality_text=r["locality_text"],
                primary_ward_name=r["primary_ward_name"],
                authority_code=r["authority_code"],
                city_name=r["city_name"],
            ),
            hazard_type=r["hazard_type"],
            authority_code=r["authority_code"],
            event_year=r["event_year"],
            verification_status=r["verification_status"],
            evidence_class=r["evidence_class"],
            has_verified_footprint=bool(r["has_verified_footprint"]),
            provenance_summary=_format_provenance_summary(
                evidence_class=r["evidence_class"],
                verification_status=r["verification_status"],
                has_verified_footprint=bool(r["has_verified_footprint"]),
                footprint_count=int(r["footprint_count"] or 0),
            ),
        )
        for r in rows
    ]
