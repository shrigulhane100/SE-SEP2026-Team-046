"""Pydantic schemas for relationship chat, scheduled meets, calendar, and support queries."""
from __future__ import annotations
from datetime import datetime
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from app.models import SessionMode, SessionStatus, SupportQueryCategory, SupportQueryStatus


def _valid_http_url(url: str | None) -> str | None:
    if not url:
        return None
    if not url.startswith(("http://", "https://", "/api/v1/files/")):
        raise ValueError("URL must start with http:// or https://")
    return url


class MessageCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    attachment_url: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None
    attachment_label: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None = None

    @model_validator(mode="after")
    def validate_attachment(self) -> MessageCreate:
        self.attachment_url = _valid_http_url(self.attachment_url)
        return self


class MessageResponse(BaseModel):
    id: int
    relationship_id: int
    sender_id: int
    sender_name: str
    sender_avatar_url: str | None = None
    body: str
    attachment_url: str | None = None
    attachment_label: str | None = None
    is_read: bool
    created_at: datetime


class SessionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=150)]
    agenda: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""
    mode: SessionMode = SessionMode.VIDEO
    starts_at: datetime
    ends_at: datetime
    custom_meeting_url: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None
    sync_google_calendar: bool = True

    @model_validator(mode="after")
    def validate_times_and_url(self) -> SessionCreate:
        if self.ends_at <= self.starts_at:
            raise ValueError("Session end time must be after start time")
        self.custom_meeting_url = _valid_http_url(self.custom_meeting_url)
        return self


class SessionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["confirm", "reschedule", "cancel", "complete", "update_notes"]
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    agenda: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None = None
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)] | None = None
    meeting_url: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None
    create_goal_title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)] | None = None

    @model_validator(mode="after")
    def validate_reschedule(self) -> SessionUpdate:
        if self.action == "reschedule":
            if self.starts_at is None or self.ends_at is None or self.ends_at <= self.starts_at:
                raise ValueError("Rescheduling requires ends_at after starts_at")
        if self.meeting_url is not None:
            self.meeting_url = _valid_http_url(self.meeting_url)
        return self


class SessionResponse(BaseModel):
    id: int
    relationship_id: int
    proposed_by: int
    proposer_name: str
    title: str
    agenda: str
    notes: str
    mode: SessionMode
    starts_at: datetime
    ends_at: datetime
    meeting_url: str | None = None
    google_calendar_url: str
    status: SessionStatus
    created_at: datetime
    updated_at: datetime


class CalendarEventItem(BaseModel):
    id: str
    kind: Literal["SESSION", "GOAL", "ACTIVITY", "REQUEST_EXPIRY"]
    title: str
    subtitle: str
    starts_at: datetime
    ends_at: datetime | None = None
    status: str
    relationship_id: int | None = None
    request_id: int | None = None
    meeting_url: str | None = None
    google_calendar_url: str | None = None


class SupportQueryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    category: SupportQueryCategory = SupportQueryCategory.OTHER
    subject: Annotated[str, StringConstraints(strip_whitespace=True, min_length=4, max_length=160)]
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=3000)]
    page_url: Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)] | None = None
    relationship_id: int | None = Field(default=None, gt=0, le=2147483647)
    attachment_url: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None
    attachment_label: Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)] | None = None

    @model_validator(mode="after")
    def validate_attachment(self) -> SupportQueryCreate:
        self.attachment_url = _valid_http_url(self.attachment_url)
        return self


class SupportQueryMessageCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    body: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""
    attachment_url: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None
    attachment_label: Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)] | None = None

    @model_validator(mode="after")
    def validate_message(self) -> SupportQueryMessageCreate:
        self.attachment_url = _valid_http_url(self.attachment_url)
        if not self.body and not self.attachment_url:
            raise ValueError("Enter a reply message or attach a file")
        return self


class SupportQueryMessageResponse(BaseModel):
    id: int
    query_id: int
    sender_id: int
    sender_name: str
    sender_role: str
    body: str
    attachment_url: str | None = None
    attachment_label: str | None = None
    created_at: datetime


class SupportQueryAdminUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: SupportQueryStatus
    admin_response: Annotated[str, StringConstraints(strip_whitespace=True, max_length=3000)] | None = None


class SupportQueryResponse(BaseModel):
    id: int
    user_id: int
    user_name: str
    user_email: str
    user_role: str
    relationship_id: int | None = None
    category: SupportQueryCategory
    subject: str
    description: str
    page_url: str | None = None
    attachment_url: str | None = None
    attachment_label: str | None = None
    status: SupportQueryStatus
    admin_response: str | None = None
    handled_by_name: str | None = None
    messages: list[SupportQueryMessageResponse] = []
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None = None
