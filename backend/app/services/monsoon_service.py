"""Transactional domain service layer for Monsoon Memory.

Transaction contract:
    Service functions validate domain rules and flush ORM mutations + revision
    rows within the caller's ``Session`` transaction (``commit=False`` default)
    so callers compose multi-step workflows atomically without hidden commits.
    Passing ``commit=True`` explicitly commits the unit of work and rolls back
    on any failure.

SQLite concurrency note:
    ``SELECT ... FOR UPDATE`` is a no-op on SQLite, so SQLite relies on database
    write locks and ``uq_event_revision_history_event_rev`` to guard revision
    numbering; PostgreSQL uses row-level ``FOR UPDATE`` locks on ``flood_events``.
"""

from datetime import date, datetime, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from ..models import Complaint
from ..monsoon_models import (
    EventComplaintLink,
    EventRevisionHistory,
    EventSource,
    EventSourceLink,
    FloodEvent,
    FloodFootprint,
)
from ..monsoon_schemas import (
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
from .monsoon_validation import (
    ALLOWED_EVENT_VERIFICATION_TRANSITIONS,
    MonsoonConflictError,
    MonsoonNotFoundError,
    MonsoonValidationError,
    validate_event_temporal,
    validate_geojson_footprint,
    validate_simulation_consistency,
    validate_wgs84_pair,
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _finish_tx(db: Session, *, commit: bool) -> None:
    if commit:
        try:
            db.commit()
        except Exception:
            db.rollback()
            raise


def _event_snapshot(event: FloodEvent) -> dict[str, Any]:
    """Serialize trackable FloodEvent state into a JSON-safe revision snapshot."""
    return {
        "title": event.title,
        "summary": event.summary,
        "description": event.description,
        "hazard_type": event.hazard_type,
        "severity": event.severity,
        "country_code": event.country_code,
        "state_name": event.state_name,
        "city_name": event.city_name,
        "authority_code": event.authority_code,
        "primary_ward_name": event.primary_ward_name,
        "affected_wards_json": event.affected_wards_json,
        "locality_text": event.locality_text,
        "centroid_lat": event.centroid_lat,
        "centroid_lon": event.centroid_lon,
        "date_precision": event.date_precision,
        "start_date": event.start_date.isoformat() if event.start_date else None,
        "end_date": event.end_date.isoformat() if event.end_date else None,
        "event_year": event.event_year,
        "monsoon_year": event.monsoon_year,
        "date_label": event.date_label,
        "occurred_at_utc": (
            event.occurred_at_utc.isoformat() if event.occurred_at_utc else None
        ),
        "evidence_class": event.evidence_class,
        "verification_status": event.verification_status,
        "is_simulated": event.is_simulated,
        "superseded_by_event_id": event.superseded_by_event_id,
    }


def _next_revision_number(db: Session, event_id: int) -> int:
    current_max = db.execute(
        select(func.coalesce(func.max(EventRevisionHistory.revision_number), 0)).where(
            EventRevisionHistory.event_id == event_id
        )
    ).scalar_one()
    return int(current_max) + 1


def _append_revision(
    db: Session,
    *,
    event_id: int,
    change_type: str,
    changed_fields: list[str],
    previous_snapshot: dict[str, Any] | None,
    new_snapshot: dict[str, Any],
    reason: str | None,
    changed_by: str | None,
    changed_at: datetime,
) -> EventRevisionHistory:
    rev = EventRevisionHistory(
        event_id=event_id,
        revision_number=_next_revision_number(db, event_id),
        change_type=change_type,
        changed_fields_json=changed_fields,
        previous_snapshot_json=previous_snapshot,
        new_snapshot_json=new_snapshot,
        reason=reason,
        changed_by=changed_by,
        changed_at=changed_at,
    )
    db.add(rev)
    db.flush()
    return rev


def _lock_event_row(db: Session, identifier: int | str) -> FloodEvent:
    stmt = select(FloodEvent)
    if isinstance(identifier, int) or (isinstance(identifier, str) and identifier.isdigit()):
        stmt = stmt.where(FloodEvent.id == int(identifier))
    else:
        stmt = stmt.where(FloodEvent.reference_code == identifier.strip().upper())

    if db.bind is not None and db.bind.dialect.name != "sqlite":
        stmt = stmt.with_for_update()

    row = db.scalars(stmt).first()
    if row is None:
        raise MonsoonNotFoundError(f"Flood event {identifier!r} not found.")
    return row


# ---------------------------------------------------------------------------
# Flood Event Services
# ---------------------------------------------------------------------------


def create_flood_event(
    db: Session,
    payload: FloodEventCreateIn,
    *,
    commit: bool = False,
) -> FloodEvent:
    """Create a FloodEvent in PENDING_VERIFICATION and record initial CREATED revision."""
    if payload.reference_code is not None:
        existing = db.scalars(
            select(FloodEvent.id).where(FloodEvent.reference_code == payload.reference_code)
        ).first()
        if existing is not None:
            raise MonsoonConflictError(
                f"Flood event reference_code {payload.reference_code!r} already exists."
            )

    now = _utc_now()
    event = FloodEvent(
        reference_code=payload.reference_code or f"PENDING-{uuid4().hex[:12]}",
        title=payload.title,
        summary=payload.summary,
        description=payload.description,
        hazard_type=payload.hazard_type,
        severity=payload.severity,
        country_code=payload.country_code,
        state_name=payload.state_name,
        city_name=payload.city_name,
        authority_code=payload.authority_code,
        primary_ward_name=payload.primary_ward_name,
        affected_wards_json=payload.affected_wards,
        locality_text=payload.locality_text,
        centroid_lat=payload.centroid_lat,
        centroid_lon=payload.centroid_lon,
        date_precision=payload.date_precision,
        start_date=payload.start_date,
        end_date=payload.end_date,
        event_year=payload.event_year,
        monsoon_year=payload.monsoon_year,
        date_label=payload.date_label,
        occurred_at_utc=payload.occurred_at_utc,
        evidence_class=payload.evidence_class,
        verification_status="PENDING_VERIFICATION",
        is_simulated=payload.is_simulated,
        created_by=payload.created_by,
        updated_by=payload.created_by,
        created_at=now,
        updated_at=now,
    )
    db.add(event)
    try:
        db.flush()
    except IntegrityError as exc:
        raise MonsoonConflictError(f"Unable to create flood event: {exc}") from exc

    if payload.reference_code is None:
        yr_tag = str(event.event_year) if event.event_year is not None else "UNK"
        event.reference_code = f"MM-{event.authority_code}-{yr_tag}-{event.id:04d}"
        db.flush()

    snapshot = _event_snapshot(event)
    _append_revision(
        db,
        event_id=event.id,
        change_type="CREATED",
        changed_fields=sorted(snapshot.keys()),
        previous_snapshot=None,
        new_snapshot=snapshot,
        reason="Initial historical event registration.",
        changed_by=payload.created_by,
        changed_at=now,
    )
    _finish_tx(db, commit=commit)
    return event


def get_flood_event(db: Session, identifier: int | str) -> FloodEvent:
    """Fetch a FloodEvent by numeric id or reference_code with related evidence."""
    stmt = (
        select(FloodEvent)
        .options(
            selectinload(FloodEvent.source_links).selectinload(EventSourceLink.source),
            selectinload(FloodEvent.footprints),
            selectinload(FloodEvent.complaint_links),
            selectinload(FloodEvent.revisions),
        )
        .execution_options(populate_existing=True)
    )
    if isinstance(identifier, int) or (isinstance(identifier, str) and identifier.isdigit()):
        stmt = stmt.where(FloodEvent.id == int(identifier))
    else:
        stmt = stmt.where(FloodEvent.reference_code == identifier.strip().upper())

    row = db.scalars(stmt).first()
    if row is None:
        raise MonsoonNotFoundError(f"Flood event {identifier!r} not found.")
    return row


def update_flood_event(
    db: Session,
    identifier: int | str,
    payload: FloodEventUpdateIn,
    *,
    commit: bool = False,
) -> FloodEvent:
    """Apply a documented correction to a FloodEvent with atomic revision logging."""
    event = _lock_event_row(db, identifier)
    if event.verification_status == "SUPERSEDED":
        raise MonsoonConflictError(
            "Superseded flood events are immutable and cannot be updated directly."
        )

    old_snapshot = _event_snapshot(event)
    fields_set = payload.model_fields_set

    candidate_title = (
        payload.title.strip()
        if "title" in fields_set and payload.title is not None
        else event.title
    )
    candidate_summary = (
        payload.summary.strip()
        if "summary" in fields_set and payload.summary is not None
        else event.summary
    )
    candidate_desc = (
        (payload.description.strip() or None)
        if "description" in fields_set and payload.description is not None
        else (None if "description" in fields_set else event.description)
    )
    candidate_hazard = (
        payload.hazard_type
        if "hazard_type" in fields_set and payload.hazard_type is not None
        else event.hazard_type
    )
    candidate_severity = payload.severity if "severity" in fields_set else event.severity
    candidate_ward = (
        (payload.primary_ward_name.strip() or None)
        if "primary_ward_name" in fields_set and payload.primary_ward_name is not None
        else (None if "primary_ward_name" in fields_set else event.primary_ward_name)
    )
    candidate_wards = (
        [w.strip() for w in payload.affected_wards if w and w.strip()]
        if "affected_wards" in fields_set and payload.affected_wards is not None
        else (None if "affected_wards" in fields_set else event.affected_wards_json)
    )
    candidate_locality = (
        (payload.locality_text.strip() or None)
        if "locality_text" in fields_set and payload.locality_text is not None
        else (None if "locality_text" in fields_set else event.locality_text)
    )
    candidate_lat = payload.centroid_lat if "centroid_lat" in fields_set else event.centroid_lat
    candidate_lon = payload.centroid_lon if "centroid_lon" in fields_set else event.centroid_lon
    validate_wgs84_pair(candidate_lat, candidate_lon, required=False, label="centroid")

    candidate_precision = (
        payload.date_precision
        if "date_precision" in fields_set and payload.date_precision is not None
        else event.date_precision
    )
    if candidate_precision == "UNKNOWN" and "date_precision" in fields_set:
        candidate_start = payload.start_date if "start_date" in fields_set else None
        candidate_end = payload.end_date if "end_date" in fields_set else None
        candidate_year = payload.event_year if "event_year" in fields_set else None
        candidate_occ = payload.occurred_at_utc if "occurred_at_utc" in fields_set else None
    else:
        candidate_start = payload.start_date if "start_date" in fields_set else event.start_date
        candidate_end = payload.end_date if "end_date" in fields_set else event.end_date
        if "event_year" in fields_set:
            candidate_year = payload.event_year
        elif "start_date" in fields_set:
            candidate_year = candidate_start.year if candidate_start is not None else None
        else:
            candidate_year = event.event_year
        candidate_occ = (
            payload.occurred_at_utc
            if "occurred_at_utc" in fields_set
            else event.occurred_at_utc
        )
    candidate_monsoon_year = (
        payload.monsoon_year if "monsoon_year" in fields_set else event.monsoon_year
    )
    candidate_label = (
        payload.date_label.strip()
        if "date_label" in fields_set and payload.date_label is not None
        else event.date_label
    )

    if not candidate_title or not candidate_summary:
        raise MonsoonValidationError("title and summary must not be blank.")

    temporal = validate_event_temporal(
        date_precision=candidate_precision,
        start_date=candidate_start,
        end_date=candidate_end,
        event_year=candidate_year,
        monsoon_year=candidate_monsoon_year,
        date_label=candidate_label,
        occurred_at_utc=candidate_occ,
    )

    candidate_evidence = (
        payload.evidence_class
        if "evidence_class" in fields_set and payload.evidence_class is not None
        else event.evidence_class
    )
    validate_simulation_consistency(
        evidence_class=candidate_evidence, is_simulated=event.is_simulated
    )

    event.title = candidate_title
    event.summary = candidate_summary
    event.description = candidate_desc
    event.hazard_type = candidate_hazard
    event.severity = candidate_severity
    event.primary_ward_name = candidate_ward
    event.affected_wards_json = candidate_wards
    event.locality_text = candidate_locality
    event.centroid_lat = candidate_lat
    event.centroid_lon = candidate_lon
    event.date_precision = temporal.date_precision
    event.start_date = temporal.start_date
    event.end_date = temporal.end_date
    event.event_year = temporal.event_year
    event.monsoon_year = temporal.monsoon_year
    event.date_label = temporal.date_label
    event.occurred_at_utc = temporal.occurred_at_utc
    event.evidence_class = candidate_evidence

    new_snapshot = _event_snapshot(event)
    changed_fields = [
        k for k in new_snapshot.keys() if old_snapshot.get(k) != new_snapshot.get(k)
    ]

    # No-op updates must not create a misleading empty revision entry
    if not changed_fields:
        return event

    now = _utc_now()
    event.updated_at = now
    if payload.updated_by is not None:
        event.updated_by = payload.updated_by
    db.flush()

    _append_revision(
        db,
        event_id=event.id,
        change_type="CORRECTION",
        changed_fields=changed_fields,
        previous_snapshot=old_snapshot,
        new_snapshot=new_snapshot,
        reason=payload.reason,
        changed_by=payload.updated_by,
        changed_at=now,
    )
    _finish_tx(db, commit=commit)
    return event


def transition_event_verification(
    db: Session,
    identifier: int | str,
    payload: FloodEventVerificationIn,
    *,
    commit: bool = False,
) -> FloodEvent:
    """Explicit verification workflow transition with evidence-link & simulation guards."""
    event = _lock_event_row(db, identifier)
    current = event.verification_status
    target = payload.target_status

    if target == current:
        raise MonsoonValidationError(
            f"Flood event is already in verification_status={current!r}."
        )

    allowed = ALLOWED_EVENT_VERIFICATION_TRANSITIONS.get(current, set())
    if target not in allowed:
        raise MonsoonConflictError(
            f"Invalid verification transition from {current!r} to {target!r}."
        )

    if target == "VERIFIED":
        if event.is_simulated or event.evidence_class == "SIMULATED_DEMO":
            raise MonsoonValidationError(
                "Simulated events or SIMULATED_DEMO evidence cannot be promoted to VERIFIED."
            )
        verified_link_count = db.execute(
            select(func.count(EventSourceLink.id)).where(
                EventSourceLink.event_id == event.id,
                EventSourceLink.link_verification_status == "VERIFIED",
            )
        ).scalar_one()
        if int(verified_link_count) < 1:
            raise MonsoonValidationError(
                "Promoting an event to VERIFIED requires at least one verified event-source link."
            )

    old_snapshot = _event_snapshot(event)
    now = _utc_now()
    event.verification_status = target
    event.updated_at = now
    if payload.changed_by is not None:
        event.updated_by = payload.changed_by
    db.flush()

    new_snapshot = _event_snapshot(event)
    _append_revision(
        db,
        event_id=event.id,
        change_type="VERIFICATION_CHANGE",
        changed_fields=["verification_status"],
        previous_snapshot=old_snapshot,
        new_snapshot=new_snapshot,
        reason=payload.reason,
        changed_by=payload.changed_by,
        changed_at=now,
    )
    _finish_tx(db, commit=commit)
    return event


def supersede_flood_event(
    db: Session,
    identifier: int | str,
    payload: FloodEventSupersedeIn,
    *,
    commit: bool = False,
) -> FloodEvent:
    """Mark an event SUPERSEDED in favor of a replacement event without deleting history."""
    event = _lock_event_row(db, identifier)
    if event.id == payload.replacement_event_id:
        raise MonsoonValidationError("An event cannot supersede itself.")
    if event.verification_status == "SUPERSEDED":
        raise MonsoonConflictError("Event is already marked SUPERSEDED.")

    replacement = db.get(FloodEvent, payload.replacement_event_id)
    if replacement is None:
        raise MonsoonNotFoundError(
            f"Replacement flood event {payload.replacement_event_id} not found."
        )
    if replacement.verification_status == "SUPERSEDED":
        raise MonsoonConflictError(
            "Replacement event is itself SUPERSEDED and cannot be targeted."
        )

    old_snapshot = _event_snapshot(event)
    now = _utc_now()
    event.verification_status = "SUPERSEDED"
    event.superseded_by_event_id = replacement.id
    event.updated_at = now
    if payload.changed_by is not None:
        event.updated_by = payload.changed_by
    db.flush()

    new_snapshot = _event_snapshot(event)
    _append_revision(
        db,
        event_id=event.id,
        change_type="SUPERSEDED",
        changed_fields=["verification_status", "superseded_by_event_id"],
        previous_snapshot=old_snapshot,
        new_snapshot=new_snapshot,
        reason=payload.reason,
        changed_by=payload.changed_by,
        changed_at=now,
    )
    _finish_tx(db, commit=commit)
    return event


# ---------------------------------------------------------------------------
# Source & Citation Link Services
# ---------------------------------------------------------------------------


def register_event_source(
    db: Session,
    payload: EventSourceCreateIn,
    *,
    commit: bool = False,
) -> EventSource:
    """Register a documentary or institutional source without auto-verifying linked events."""
    if payload.source_code is not None:
        existing = db.scalars(
            select(EventSource.id).where(EventSource.source_code == payload.source_code)
        ).first()
        if existing is not None:
            raise MonsoonConflictError(
                f"Source code {payload.source_code!r} already exists."
            )

    now = _utc_now()
    retrieved_utc = (
        payload.retrieved_at.astimezone(timezone.utc)
        if payload.retrieved_at is not None
        else None
    )
    source = EventSource(
        source_code=payload.source_code or f"PENDING-{uuid4().hex[:12]}",
        title=payload.title,
        publisher=payload.publisher,
        source_type=payload.source_type,
        url=payload.url,
        document_ref=payload.document_ref,
        publication_date=payload.publication_date,
        publication_date_precision=payload.publication_date_precision,
        retrieved_at=retrieved_utc,
        reliability_tier=payload.reliability_tier,
        verification_status="CATALOGED_UNREVIEWED",
        access_restriction=payload.access_restriction,
        copyright_note=payload.copyright_note,
        created_at=now,
        updated_at=now,
    )
    db.add(source)
    try:
        db.flush()
    except IntegrityError as exc:
        raise MonsoonConflictError(f"Unable to register source: {exc}") from exc

    if payload.source_code is None:
        yr_tag = (
            str(source.publication_date.year) if source.publication_date else "GEN"
        )
        source.source_code = f"SRC-{yr_tag}-{source.id:04d}"
        db.flush()

    _finish_tx(db, commit=commit)
    return source


def _claim_fingerprint(
    citation_role: str,
    page_or_section: str | None,
    evidence_description: str | None,
) -> tuple[str, str, str]:
    return (
        citation_role,
        (page_or_section or "").strip().lower(),
        " ".join((evidence_description or "").strip().lower().split()),
    )


def link_source_to_event(
    db: Session,
    event_identifier: int | str,
    payload: EventSourceLinkCreateIn,
    *,
    commit: bool = False,
) -> EventSourceLink:
    """Associate a source with an event while preserving distinct claims and blocking identical repeats."""
    event = _lock_event_row(db, event_identifier)
    source = db.get(EventSource, payload.source_id)
    if source is None:
        raise MonsoonNotFoundError(f"EventSource {payload.source_id} not found.")

    candidate_fp = _claim_fingerprint(
        payload.citation_role,
        payload.page_or_section,
        payload.evidence_description,
    )
    existing_links = db.scalars(
        select(EventSourceLink).where(
            EventSourceLink.event_id == event.id,
            EventSourceLink.source_id == source.id,
        )
    ).all()
    for link in existing_links:
        if link.link_verification_status == "REJECTED":
            continue
        if (
            _claim_fingerprint(
                link.citation_role,
                link.page_or_section,
                link.evidence_description,
            )
            == candidate_fp
        ):
            raise MonsoonConflictError(
                "An active identical citation claim from this source already exists on this event."
            )

    link = EventSourceLink(
        event_id=event.id,
        source_id=source.id,
        citation_role=payload.citation_role,
        page_or_section=payload.page_or_section,
        evidence_description=payload.evidence_description,
        link_verification_status="PROPOSED",
        created_by=payload.created_by,
        created_at=_utc_now(),
    )
    db.add(link)
    db.flush()
    _finish_tx(db, commit=commit)
    return link


def verify_source_link(
    db: Session,
    link_id: int,
    payload: EventSourceLinkVerifyIn,
    *,
    commit: bool = False,
) -> EventSourceLink:
    """Update curator verification state of an event-source citation link."""
    link = db.get(EventSourceLink, link_id)
    if link is None:
        raise MonsoonNotFoundError(f"EventSourceLink {link_id} not found.")
    link.link_verification_status = payload.target_status
    db.flush()
    _finish_tx(db, commit=commit)
    return link


# ---------------------------------------------------------------------------
# Flood Footprint Services & FloodVision Adapter
# ---------------------------------------------------------------------------


def create_flood_footprint(
    db: Session,
    payload: FloodFootprintCreateIn,
    *,
    commit: bool = False,
) -> FloodFootprint:
    """Validate geometry server-side, compute bbox & UTM area, and create FloodFootprint."""
    event = db.get(FloodEvent, payload.event_id)
    if event is None:
        raise MonsoonNotFoundError(f"FloodEvent {payload.event_id} not found.")
    if payload.source_id is not None and db.get(EventSource, payload.source_id) is None:
        raise MonsoonNotFoundError(f"EventSource {payload.source_id} not found.")

    if payload.footprint_code is not None:
        existing = db.scalars(
            select(FloodFootprint.id).where(
                FloodFootprint.footprint_code == payload.footprint_code
            )
        ).first()
        if existing is not None:
            raise MonsoonConflictError(
                f"Footprint code {payload.footprint_code!r} already exists."
            )

    validate_simulation_consistency(
        evidence_class=payload.evidence_class, is_simulated=payload.is_simulated
    )
    geom_metrics = validate_geojson_footprint(
        payload.geojson_geometry,
        expected_geometry_type=payload.declared_geometry_type,
    )

    now = _utc_now()
    fp = FloodFootprint(
        footprint_code=payload.footprint_code or f"PENDING-{uuid4().hex[:12]}",
        event_id=event.id,
        source_id=payload.source_id,
        title=payload.title,
        mapping_method=payload.mapping_method,
        evidence_class=payload.evidence_class,
        confidence_tier=payload.confidence_tier,
        verification_status="PENDING_VERIFICATION",
        spatial_accuracy_desc=payload.spatial_accuracy_desc,
        source_crs_text=payload.source_crs_text,
        geometry_type=geom_metrics.geometry_type,
        geojson_geometry=geom_metrics.canonical_geojson,
        bbox_min_lon=geom_metrics.bbox_min_lon,
        bbox_min_lat=geom_metrics.bbox_min_lat,
        bbox_max_lon=geom_metrics.bbox_max_lon,
        bbox_max_lat=geom_metrics.bbox_max_lat,
        area_km2=geom_metrics.area_km2,
        observation_start_date=payload.observation_start_date,
        observation_end_date=payload.observation_end_date,
        floodvision_job_ref=payload.floodvision_job_ref,
        is_simulated=payload.is_simulated,
        created_at=now,
        updated_at=now,
    )
    db.add(fp)
    try:
        db.flush()
    except IntegrityError as exc:
        raise MonsoonConflictError(f"Unable to create flood footprint: {exc}") from exc

    if payload.footprint_code is None:
        fp.footprint_code = f"FP-{event.id:04d}-{fp.id:04d}"
        db.flush()

    _finish_tx(db, commit=commit)
    return fp


def supersede_flood_footprint(
    db: Session,
    footprint_id: int,
    replacement_footprint_id: int,
    *,
    commit: bool = False,
) -> FloodFootprint:
    """Mark a historical footprint SUPERSEDED without deleting it."""
    if footprint_id == replacement_footprint_id:
        raise MonsoonValidationError("A footprint cannot supersede itself.")
    fp = db.get(FloodFootprint, footprint_id)
    if fp is None:
        raise MonsoonNotFoundError(f"FloodFootprint {footprint_id} not found.")
    if fp.verification_status == "SUPERSEDED":
        raise MonsoonConflictError("FloodFootprint is already SUPERSEDED.")

    replacement = db.get(FloodFootprint, replacement_footprint_id)
    if replacement is None:
        raise MonsoonNotFoundError(
            f"Replacement FloodFootprint {replacement_footprint_id} not found."
        )
    if replacement.verification_status == "SUPERSEDED":
        raise MonsoonConflictError("Replacement FloodFootprint is itself SUPERSEDED.")

    fp.verification_status = "SUPERSEDED"
    fp.superseded_by_footprint_id = replacement.id
    fp.updated_at = _utc_now()
    db.flush()
    _finish_tx(db, commit=commit)
    return fp


# ---------------------------------------------------------------------------
# CivicEye Complaint Association Services
# ---------------------------------------------------------------------------


def link_complaint_to_event(
    db: Session,
    payload: EventComplaintLinkCreateIn,
    *,
    commit: bool = False,
) -> EventComplaintLink:
    """Explicitly link a CivicEye Complaint to a FloodEvent as PROPOSED (never auto-verified)."""
    if db.get(FloodEvent, payload.event_id) is None:
        raise MonsoonNotFoundError(f"FloodEvent {payload.event_id} not found.")
    if db.get(Complaint, payload.complaint_id) is None:
        raise MonsoonNotFoundError(f"Complaint {payload.complaint_id} not found.")

    existing = db.scalars(
        select(EventComplaintLink.id).where(
            EventComplaintLink.event_id == payload.event_id,
            EventComplaintLink.complaint_id == payload.complaint_id,
        )
    ).first()
    if existing is not None:
        raise MonsoonConflictError(
            f"Complaint {payload.complaint_id} is already linked to FloodEvent {payload.event_id}."
        )

    link = EventComplaintLink(
        event_id=payload.event_id,
        complaint_id=payload.complaint_id,
        link_basis=payload.link_basis,
        verification_status="PROPOSED",
        rationale=payload.rationale,
        linked_by=payload.linked_by,
        created_at=_utc_now(),
    )
    db.add(link)
    db.flush()
    _finish_tx(db, commit=commit)
    return link
