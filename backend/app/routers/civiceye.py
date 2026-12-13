from datetime import datetime, timezone
import math
import re
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from ..config import (
    ALLOWED_IMAGE_MIME_EXT,
    CANONICAL_IMAGE_EXTS,
    IMAGE_EXT_TO_MIME,
    MAX_UPLOAD_BYTES,
    UPLOAD_DIR,
)
from ..db import get_db
from ..image_sanitiser import (
    ImageValidationError,
    normalize_declared_mime,
    read_bounded_upload,
    save_sanitised_attachment,
    validate_and_sanitise_image,
)
from ..models import Complaint, ComplaintStatusHistory, utc_now
from ..schemas import (
    ALLOWED_STATUS_TRANSITIONS,
    ComplaintDetailOut,
    ComplaintListOut,
    ComplaintStatus,
    ComplaintSummaryOut,
    IssueCategory,
    IssueSeverity,
    StatusHistoryOut,
    StatusUpdateIn,
)
from ..ward_lookup import WardResolver

router = APIRouter(prefix="/api/v1/civiceye", tags=["civiceye"])

_SAFE_ATTACHMENT_RE = re.compile(
    rf"^[a-f0-9]{{32}}\.({'|'.join(re.escape(ext) for ext in CANONICAL_IMAGE_EXTS)})$"
)
_ward_resolver: WardResolver | None = None


def set_ward_resolver(resolver: WardResolver) -> None:
    global _ward_resolver
    _ward_resolver = resolver


def get_ward_resolver() -> WardResolver:
    if _ward_resolver is None:
        raise RuntimeError("WardResolver has not been initialized.")
    return _ward_resolver


def _attachment_url(attachment_ref: str | None) -> str | None:
    if not attachment_ref:
        return None
    return f"/api/v1/civiceye/attachments/{attachment_ref}"


def _to_summary(row: Complaint) -> ComplaintSummaryOut:
    return ComplaintSummaryOut(
        id=row.id,
        reference_code=row.reference_code,
        category=IssueCategory(row.category),
        description=row.description,
        severity=IssueSeverity(row.severity),
        status=ComplaintStatus(row.status),
        latitude=row.latitude,
        longitude=row.longitude,
        jurisdiction=row.jurisdiction,
        ward_name=row.ward_name,
        assigned_to=row.assigned_to,
        attachment_ref=row.attachment_ref,
        attachment_url=_attachment_url(row.attachment_ref),
        submitted_at=row.submitted_at,
        updated_at=row.updated_at,
    )


def _to_detail(row: Complaint) -> ComplaintDetailOut:
    current = ComplaintStatus(row.status)
    allowed = sorted(
        ALLOWED_STATUS_TRANSITIONS.get(current, set()),
        key=lambda s: list(ComplaintStatus).index(s),
    )
    summary = _to_summary(row)
    return ComplaintDetailOut(
        **summary.model_dump(),
        status_history=[StatusHistoryOut.model_validate(h) for h in row.history],
        allowed_next_statuses=allowed,
    )


def _find_complaint(db: Session, identifier: str) -> Complaint | None:
    stmt = select(Complaint).options(selectinload(Complaint.history))
    if identifier.isdigit():
        stmt = stmt.where(Complaint.id == int(identifier))
    else:
        stmt = stmt.where(Complaint.reference_code == identifier.strip().upper())
    return db.scalars(stmt).first()


@router.post(
    "/complaints",
    response_model=ComplaintDetailOut,
    status_code=status.HTTP_201_CREATED,
)
def create_complaint(
    category: IssueCategory = Form(...),
    description: str = Form(...),
    severity: IssueSeverity = Form(...),
    latitude: float = Form(...),
    longitude: float = Form(...),
    submitted_at: str | None = Form(default=None),
    photo: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
    resolver: WardResolver = Depends(get_ward_resolver),
):
    cleaned_desc = description.strip()
    if len(cleaned_desc) < 10:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Description must be at least 10 characters.",
        )
    if len(cleaned_desc) > 2000:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Description must not exceed 2000 characters.",
        )

    if not (math.isfinite(latitude) and -90.0 <= latitude <= 90.0):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Latitude must be a finite number between -90 and 90.",
        )
    if not (math.isfinite(longitude) and -180.0 <= longitude <= 180.0):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Longitude must be a finite number between -180 and 180.",
        )

    parsed_submitted_at = utc_now()
    if submitted_at and submitted_at.strip():
        try:
            iso = submitted_at.strip().replace("Z", "+00:00")
            dt = datetime.fromisoformat(iso)
            parsed_submitted_at = dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="submitted_at must be a valid ISO-8601 timestamp.",
            ) from exc

    attachment_ref: str | None = None
    attachment_mime: str | None = None
    saved_path = None

    has_upload = False
    if photo is not None:
        if photo.filename:
            has_upload = True
        else:
            peek = photo.file.read(1)
            if peek:
                photo.file.seek(0)
                has_upload = True

    if has_upload and photo is not None:
        declared_mime = normalize_declared_mime(photo.content_type)
        if declared_mime not in ALLOWED_IMAGE_MIME_EXT:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported image format. Allowed types: JPEG, PNG, WebP.",
            )

        try:
            raw_bytes = read_bounded_upload(photo, max_bytes=MAX_UPLOAD_BYTES)
            sanitised = validate_and_sanitise_image(
                raw_bytes,
                declared_mime=declared_mime,
            )
        except ImageValidationError as exc:
            raise HTTPException(
                status_code=exc.status_code,
                detail=exc.detail,
            ) from exc

        attachment_ref, saved_path = save_sanitised_attachment(UPLOAD_DIR, sanitised)
        attachment_mime = sanitised.mime_type

    jurisdiction, ward_name = resolver.resolve(latitude, longitude)
    jur_code = jurisdiction if jurisdiction in ("PMC", "PCMC") else "PMR"
    year = parsed_submitted_at.astimezone(timezone.utc).year

    try:
        complaint = Complaint(
            reference_code=f"PENDING-{uuid4().hex[:12]}",
            category=category.value,
            description=cleaned_desc,
            severity=severity.value,
            status=ComplaintStatus.SUBMITTED.value,
            latitude=round(latitude, 6),
            longitude=round(longitude, 6),
            jurisdiction=jurisdiction,
            ward_name=ward_name,
            assigned_to=None,
            attachment_ref=attachment_ref,
            attachment_mime=attachment_mime,
            submitted_at=parsed_submitted_at,
            updated_at=parsed_submitted_at,
        )
        db.add(complaint)
        db.flush()

        complaint.reference_code = f"UE-{jur_code}-{year}-{complaint.id:04d}"

        history_entry = ComplaintStatusHistory(
            complaint_id=complaint.id,
            from_status=None,
            to_status=ComplaintStatus.SUBMITTED.value,
            assigned_to=None,
            note="Citizen report submitted.",
            changed_at=parsed_submitted_at,
        )
        db.add(history_entry)
        db.commit()
    except Exception:
        db.rollback()
        if saved_path is not None and saved_path.exists():
            saved_path.unlink(missing_ok=True)
        raise

    created = _find_complaint(db, str(complaint.id))
    assert created is not None
    return _to_detail(created)


@router.get("/complaints", response_model=ComplaintListOut)
def list_complaints(
    search: str | None = Query(default=None, max_length=120),
    category: IssueCategory | None = Query(default=None),
    severity: IssueSeverity | None = Query(default=None),
    status_filter: ComplaintStatus | None = Query(default=None, alias="status"),
    jurisdiction: str | None = Query(default=None, max_length=16),
    db: Session = Depends(get_db),
):
    stmt = select(Complaint)

    if search and search.strip():
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Complaint.reference_code.ilike(term),
                Complaint.description.ilike(term),
                Complaint.ward_name.ilike(term),
                Complaint.assigned_to.ilike(term),
            )
        )
    if category is not None:
        stmt = stmt.where(Complaint.category == category.value)
    if severity is not None:
        stmt = stmt.where(Complaint.severity == severity.value)
    if status_filter is not None:
        stmt = stmt.where(Complaint.status == status_filter.value)
    if jurisdiction and jurisdiction.upper() in ("PMC", "PCMC", "OUTSIDE_WARD"):
        stmt = stmt.where(Complaint.jurisdiction == jurisdiction.upper())

    stmt = stmt.order_by(Complaint.submitted_at.desc(), Complaint.id.desc())
    rows = list(db.scalars(stmt).all())

    counts_rows = db.execute(
        select(Complaint.status, func.count(Complaint.id)).group_by(Complaint.status)
    ).all()
    status_counts = {s.value: 0 for s in ComplaintStatus}
    for st_val, cnt in counts_rows:
        status_counts[st_val] = int(cnt)

    return ComplaintListOut(
        items=[_to_summary(r) for r in rows],
        total=len(rows),
        status_counts=status_counts,
    )


@router.get("/complaints/{identifier}", response_model=ComplaintDetailOut)
def get_complaint(identifier: str, db: Session = Depends(get_db)):
    row = _find_complaint(db, identifier)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
        )
    return _to_detail(row)


@router.patch("/complaints/{identifier}/status", response_model=ComplaintDetailOut)
def update_complaint_status(
    identifier: str,
    payload: StatusUpdateIn,
    db: Session = Depends(get_db),
):
    row = _find_complaint(db, identifier)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
        )

    current_status = ComplaintStatus(row.status)
    target_status = payload.status
    cleaned_assignee = (
        payload.assigned_to.strip() if payload.assigned_to is not None else row.assigned_to
    )
    if cleaned_assignee == "":
        cleaned_assignee = None
    cleaned_note = payload.note.strip() if payload.note else None

    if target_status != current_status:
        allowed = ALLOWED_STATUS_TRANSITIONS.get(current_status, set())
        if target_status not in allowed:
            allowed_labels = ", ".join(s.value for s in sorted(allowed, key=lambda x: x.value))
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    f"Invalid status transition from {current_status.value} to "
                    f"{target_status.value}. Allowed next statuses: {allowed_labels or 'none'}."
                ),
            )
    else:
        assignee_changed = cleaned_assignee != row.assigned_to
        if not assignee_changed and not cleaned_note:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Provide a new status, assignment update, or review note.",
            )

    now = utc_now()
    row.status = target_status.value
    row.assigned_to = cleaned_assignee
    row.updated_at = now

    history_entry = ComplaintStatusHistory(
        complaint_id=row.id,
        from_status=current_status.value,
        to_status=target_status.value,
        assigned_to=cleaned_assignee,
        note=cleaned_note,
        changed_at=now,
    )
    db.add(history_entry)
    db.commit()

    updated = _find_complaint(db, str(row.id))
    assert updated is not None
    return _to_detail(updated)


@router.get("/attachments/{attachment_ref}")
def get_attachment(attachment_ref: str):
    if not _SAFE_ATTACHMENT_RE.match(attachment_ref):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid attachment reference.",
        )
    target = (UPLOAD_DIR / attachment_ref).resolve()
    upload_root = UPLOAD_DIR.resolve()
    if target.parent != upload_root or not target.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attachment not found.",
        )
    media_type = IMAGE_EXT_TO_MIME.get(target.suffix.lower())
    return FileResponse(
        path=target,
        media_type=media_type,
        headers={"X-Content-Type-Options": "nosniff"},
    )
