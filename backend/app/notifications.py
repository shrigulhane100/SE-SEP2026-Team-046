from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session, joinedload

from app.auth import AuthSettings, CurrentUser, Database, require_roles
from app.config import Settings
from app.engagement_schemas import (
    NotificationList,
    NotificationReadResult,
    NotificationResponse,
)
from app.mailer import queue_email, should_email_user
from app.mentoring_schemas import ResourceId
from app.models import (
    MentoringRelationship,
    MentoringRequest,
    MentoringSession,
    Notification,
    NotificationReference,
    NotificationType,
    SessionStatus,
    SupportQuery,
    User,
    UserRole,
)
from app.schemas import ErrorResponse

notification_router = APIRouter(
    prefix="/notifications",
    tags=["Notifications"],
    responses={401: {"model": ErrorResponse, "description": "Authentication required"}},
)


def _notification_cta_url(
    settings: Settings,
    recipient: User,
    reference: MentoringRequest | MentoringRelationship | MentoringSession | SupportQuery,
) -> str:
    base = settings.frontend_url.rstrip("/")
    role_prefix = (
        "admin"
        if recipient.role == UserRole.ADMIN
        else "mentor"
        if recipient.role == UserRole.MENTOR
        else "student"
    )
    if isinstance(reference, MentoringRequest):
        return f"{base}/{role_prefix}/requests"
    if isinstance(reference, MentoringSession):
        return f"{base}/{role_prefix}/calendar"
    if isinstance(reference, SupportQuery):
        return f"{base}/{role_prefix}/support"
    return (
        f"{base}/mentor/mentees/{reference.relationship_id}"
        if recipient.role == UserRole.MENTOR
        else f"{base}/student/mentoring/{reference.relationship_id}"
    )


def notify(
    db: Session,
    recipient: int,
    event: NotificationType,
    message: str,
    reference: MentoringRequest | MentoringRelationship | MentoringSession | SupportQuery,
    *,
    settings: Settings | None = None,
    background_tasks: BackgroundTasks | None = None,
    email_subject: str | None = None,
    ics_content: str | None = None,
) -> None:
    if isinstance(reference, MentoringRequest):
        reference_type = NotificationReference.REQUEST
        reference_id = reference.request_id
    elif isinstance(reference, MentoringSession):
        reference_type = NotificationReference.SESSION
        reference_id = reference.session_id
    elif isinstance(reference, SupportQuery):
        reference_type = NotificationReference.SUPPORT_QUERY
        reference_id = reference.query_id
    else:
        reference_type = NotificationReference.RELATIONSHIP
        reference_id = reference.relationship_id
    db.add(
        Notification(
            user_id=recipient,
            type=event,
            message=message,
            reference_type=reference_type,
            reference_id=reference_id,
        )
    )
    if settings is not None and settings.mail_enabled:
        recipient_user = db.get(User, recipient)
        if should_email_user(recipient_user):
            event_title = event.replace("_", " ").title()
            cta_url = _notification_cta_url(settings, recipient_user, reference)
            queue_email(
                background_tasks,
                settings=settings,
                to_email=recipient_user.email,
                subject=email_subject or f"Rock Starz Update: {event_title}",
                recipient_name=recipient_user.name,
                badge=event_title,
                heading=email_subject or event_title,
                body_text=message,
                cta_label="View on Rock Starz",
                cta_url=cta_url,
                ics_content=ics_content,
            )


def _user_notification_list(db: Session, user_id: int) -> NotificationList:
    items = [
        NotificationResponse.model_validate(row)
        for row in db.scalars(
            select(Notification)
            .where(Notification.user_id == user_id)
            .order_by(
                Notification.created_at.desc(), Notification.notification_id.desc()
            )
        )
    ]
    return NotificationList(items=items, unread=sum(not item.is_read for item in items))


@notification_router.get("")
def list_notifications(user: CurrentUser, db: Database) -> NotificationList:
    return _user_notification_list(db, user.user_id)


@notification_router.post("/session-reminders")
def check_session_reminders(user: CurrentUser, db: Database) -> NotificationList:
    """Create in-site notifications 5 minutes before and when scheduled sessions start."""
    if user.role in (UserRole.STUDENT, UserRole.MENTOR):
        now = datetime.now(UTC)
        sessions = list(
            db.scalars(
                select(MentoringSession)
                .join(MentoringSession.relationship)
                .join(MentoringRelationship.request)
                .options(
                    joinedload(MentoringSession.relationship)
                    .joinedload(MentoringRelationship.request)
                    .joinedload(MentoringRequest.student),
                    joinedload(MentoringSession.relationship)
                    .joinedload(MentoringRelationship.request)
                    .joinedload(MentoringRequest.mentor),
                )
                .where(
                    or_(
                        MentoringRequest.student_id == user.user_id,
                        MentoringRequest.mentor_id == user.user_id,
                    ),
                    MentoringSession.status.in_(
                        (
                            SessionStatus.PROPOSED,
                            SessionStatus.CONFIRMED,
                            SessionStatus.RESCHEDULE_REQUESTED,
                        )
                    ),
                    MentoringSession.starts_at >= now - timedelta(minutes=15),
                    MentoringSession.starts_at <= now + timedelta(minutes=5),
                )
            )
        )
        created = False
        for session in sessions:
            req = session.relationship.request
            partner = req.mentor.name if user.user_id == req.student_id else req.student.name
            diff_sec = (session.starts_at - now).total_seconds()
            when_str = session.starts_at.astimezone(UTC).strftime("%d %b %H:%M UTC")
            if 0 < diff_sec <= 300:
                msg = f"Starting in 5 minutes: '{session.title}' ({session.mode.value.title()}) with {partner} ({when_str})."
            elif -900 <= diff_sec <= 0:
                msg = f"Starting now: '{session.title}' ({session.mode.value.title()}) with {partner} ({when_str})."
            else:
                continue
            exists = db.scalar(
                select(Notification.notification_id).where(
                    Notification.user_id == user.user_id,
                    Notification.reference_type == NotificationReference.SESSION,
                    Notification.reference_id == session.session_id,
                    Notification.message == msg,
                )
            )
            if exists is None:
                notify(db, user.user_id, NotificationType.SESSION_UPDATED, msg, session)
                created = True
        if created:
            db.commit()
    return _user_notification_list(db, user.user_id)


@notification_router.post("/read-all")
def mark_all_read(user: CurrentUser, db: Database) -> NotificationReadResult:
    db.execute(
        update(Notification)
        .where(Notification.user_id == user.user_id, Notification.is_read.is_(False))
        .values(is_read=True)
    )
    db.commit()
    return NotificationReadResult()


@notification_router.post(
    "/{notification_id}/read",
    responses={404: {"model": ErrorResponse, "description": "Notification not found"}},
)
def mark_read(
    notification_id: ResourceId, user: CurrentUser, db: Database
) -> NotificationReadResult:
    updated = db.scalar(
        update(Notification)
        .where(
            Notification.notification_id == notification_id,
            Notification.user_id == user.user_id,
        )
        .values(is_read=True)
        .returning(Notification.notification_id)
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="Notification not found")
    db.commit()
    return NotificationReadResult()


class BroadcastAnnouncement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)]
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=1000)]
    target_role: Literal["ALL", "STUDENT", "MENTOR"] = "ALL"
    send_email: bool = False


class BroadcastResult(BaseModel):
    sent_count: int
    target_role: str


@notification_router.post(
    "/broadcast",
    status_code=201,
    responses={403: {"model": ErrorResponse, "description": "Administrator access required"}},
)
def broadcast_announcement(
    data: BroadcastAnnouncement,
    admin: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Database,
    settings: AuthSettings,
    background_tasks: BackgroundTasks,
) -> BroadcastResult:
    """Allow administrators to broadcast platform announcements to active users."""
    query = select(User).where(User.is_active.is_(True))
    if data.target_role == "STUDENT":
        query = query.where(User.role == UserRole.STUDENT)
    elif data.target_role == "MENTOR":
        query = query.where(User.role == UserRole.MENTOR)

    recipients = list(db.scalars(query.order_by(User.user_id)))
    full_message = f"[{data.title}] {data.message}"
    base = settings.frontend_url.rstrip("/")

    for recipient in recipients:
        db.add(
            Notification(
                user_id=recipient.user_id,
                type=NotificationType.ANNOUNCEMENT,
                message=full_message,
                reference_type=NotificationReference.ANNOUNCEMENT,
                reference_id=admin.user_id,
            )
        )
        if data.send_email and settings.mail_enabled and should_email_user(recipient):
            prefix = (
                "admin"
                if recipient.role == UserRole.ADMIN
                else "mentor"
                if recipient.role == UserRole.MENTOR
                else "student"
            )
            queue_email(
                background_tasks,
                settings=settings,
                to_email=recipient.email,
                subject=f"Rock Starz Announcement: {data.title}",
                recipient_name=recipient.name,
                badge="Announcement",
                heading=data.title,
                body_text=data.message,
                cta_label="Open Notifications",
                cta_url=f"{base}/{prefix}/notifications",
            )

    db.commit()
    return BroadcastResult(sent_count=len(recipients), target_role=data.target_role)
