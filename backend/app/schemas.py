from datetime import datetime
from enum import Enum
from pydantic import BaseModel, ConfigDict, Field


class IssueCategory(str, Enum):
    POTHOLE_ROAD_DAMAGE = "pothole_road_damage"
    BLOCKED_STORMWATER_DRAIN = "blocked_stormwater_drain"
    WATERLOGGING = "waterlogging"
    GARBAGE_ACCUMULATION = "garbage_accumulation"
    BROKEN_STREETLIGHT = "broken_streetlight"
    WATER_SUPPLY = "water_supply"
    FALLEN_TREE = "fallen_tree"
    OTHER_CIVIC_HAZARD = "other_civic_hazard"


class IssueSeverity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class ComplaintStatus(str, Enum):
    SUBMITTED = "SUBMITTED"
    UNDER_REVIEW = "UNDER_REVIEW"
    VERIFIED = "VERIFIED"
    ASSIGNED = "ASSIGNED"
    IN_PROGRESS = "IN_PROGRESS"
    RESOLVED = "RESOLVED"
    REJECTED = "REJECTED"


ALLOWED_STATUS_TRANSITIONS: dict[ComplaintStatus, set[ComplaintStatus]] = {
    ComplaintStatus.SUBMITTED: {
        ComplaintStatus.UNDER_REVIEW,
        ComplaintStatus.VERIFIED,
        ComplaintStatus.REJECTED,
    },
    ComplaintStatus.UNDER_REVIEW: {
        ComplaintStatus.VERIFIED,
        ComplaintStatus.ASSIGNED,
        ComplaintStatus.REJECTED,
    },
    ComplaintStatus.VERIFIED: {
        ComplaintStatus.ASSIGNED,
        ComplaintStatus.IN_PROGRESS,
        ComplaintStatus.REJECTED,
    },
    ComplaintStatus.ASSIGNED: {
        ComplaintStatus.IN_PROGRESS,
        ComplaintStatus.RESOLVED,
        ComplaintStatus.UNDER_REVIEW,
        ComplaintStatus.REJECTED,
    },
    ComplaintStatus.IN_PROGRESS: {
        ComplaintStatus.RESOLVED,
        ComplaintStatus.ASSIGNED,
        ComplaintStatus.UNDER_REVIEW,
        ComplaintStatus.REJECTED,
    },
    ComplaintStatus.RESOLVED: {
        ComplaintStatus.UNDER_REVIEW,
    },
    ComplaintStatus.REJECTED: {
        ComplaintStatus.UNDER_REVIEW,
    },
}


class StatusHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    from_status: ComplaintStatus | None
    to_status: ComplaintStatus
    assigned_to: str | None
    note: str | None
    changed_at: datetime


class ComplaintSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reference_code: str
    category: IssueCategory
    description: str
    severity: IssueSeverity
    status: ComplaintStatus
    latitude: float
    longitude: float
    jurisdiction: str
    ward_name: str | None
    assigned_to: str | None
    attachment_ref: str | None
    attachment_url: str | None = None
    submitted_at: datetime
    updated_at: datetime


class ComplaintDetailOut(ComplaintSummaryOut):
    status_history: list[StatusHistoryOut] = Field(default_factory=list)
    allowed_next_statuses: list[ComplaintStatus] = Field(default_factory=list)


class ComplaintListOut(BaseModel):
    items: list[ComplaintSummaryOut]
    total: int
    status_counts: dict[str, int]


class StatusUpdateIn(BaseModel):
    status: ComplaintStatus
    assigned_to: str | None = Field(default=None, max_length=120)
    note: str | None = Field(default=None, max_length=500)


class HealthOut(BaseModel):
    status: str
    database: str
    wards_loaded: dict[str, int]
    auth_mode: str
