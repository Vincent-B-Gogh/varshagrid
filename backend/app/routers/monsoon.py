"""Read-only FastAPI router for the Pune Monsoon Memory API."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ..db import get_db
from ..monsoon_schemas import (
    EventVerificationStatusLiteral,
    HazardTypeLiteral,
    PublicEventDetailOut,
    PublicEventListOut,
    PublicFootprintFeatureCollectionOut,
    PublicTimelineItemOut,
)
from ..services.monsoon_queries import (
    get_public_pune_event_detail,
    get_public_pune_event_footprints,
    list_public_pune_events,
    list_public_pune_timeline,
)
from ..services.monsoon_validation import (
    MonsoonNotFoundError,
    MonsoonValidationError,
)

router = APIRouter(prefix="/api/v1/monsoon", tags=["monsoon"])


@router.get("/events", response_model=PublicEventListOut)
def list_events(
    authority_code: str | None = Query(default=None, min_length=1, max_length=32),
    hazard_type: HazardTypeLiteral | None = Query(default=None),
    verification_status: EventVerificationStatusLiteral | None = Query(default=None),
    year: int | None = Query(default=None, ge=1800, le=2100),
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    """List documented Pune flood events (excludes simulated and rejected records)."""
    try:
        return list_public_pune_events(
            db,
            authority_code=authority_code,
            hazard_type=hazard_type,
            verification_status=verification_status,
            year=year,
            from_date=from_date,
            to_date=to_date,
            limit=limit,
            offset=offset,
        )
    except MonsoonValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc


@router.get("/events/{reference_code}", response_model=PublicEventDetailOut)
def get_event_detail(
    reference_code: str,
    db: Session = Depends(get_db),
):
    """Retrieve public Pune flood event detail with provenance and public citations."""
    try:
        return get_public_pune_event_detail(db, reference_code)
    except MonsoonNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.get(
    "/events/{reference_code}/footprints",
    response_model=PublicFootprintFeatureCollectionOut,
)
def get_event_footprints(
    reference_code: str,
    db: Session = Depends(get_db),
):
    """Return validated WGS84 flood footprints for a public Pune event as GeoJSON."""
    try:
        return get_public_pune_event_footprints(db, reference_code)
    except MonsoonNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.get("/timeline", response_model=list[PublicTimelineItemOut])
def get_timeline(db: Session = Depends(get_db)):
    """Return ordered lightweight timeline metadata for Pune historical flood events."""
    return list_public_pune_timeline(db)
