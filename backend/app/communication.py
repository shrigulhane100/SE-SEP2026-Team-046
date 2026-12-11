"""Router for in-app chat, session/meet scheduling, unified calendar, and support queries."""
from __future__ import annotations

import hashlib
import hmac
from datetime import UTC, datetime, time
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response
from sqlalchemy import or_, select, update
from sqlalchemy.orm import joinedload

from app.auth import AuthSettings, CurrentUser, Database, require_roles
from app.communication_schemas import (
    CalendarEventItem,
    MessageCreate,
    MessageResponse,
    SessionCreate,
    SessionResponse,
    SessionUpdate,
    SupportQueryAdminUpdate,
    SupportQueryCreate,
    SupportQueryMessageCreate,
    SupportQueryMessageResponse,
    SupportQueryResponse,
)
from app.config import Settings
from app.engagement import require_open
from app.mentoring_capacity import OPEN_RELATIONSHIP_STATUSES
from app.mailer import build_ics_invite
from app.mentoring import ROUTE_ERRORS, Mentor, get_relationship, other_participant, relationship_query, request_owner, request_query
from app.mentoring_schemas import ResourceId
from app.models import (
    Activity,
    ActivityType,
    Goal,
    MentoringRelationship,
    MentoringRequest,
    MentoringSession,
    MentoringType,
    NotificationType,
    RelationshipMessage,
    RelationshipStatus,
    RequestStatus,
    SessionMode,
    SessionStatus,
    SupportQuery,
    SupportQueryCategory,
    SupportQueryMessage,
    SupportQueryStatus,
    User,
    UserRole,
)
from app.notifications import notify
from app.schemas import ErrorResponse

communication_router = APIRouter(tags=["Communication & scheduling"])
Participant = Annotated[User, Depends(require_roles(UserRole.STUDENT, UserRole.MENTOR))]
Admin = Annotated[User, Depends(require_roles(UserRole.ADMIN))]


def build_google_calendar_template_url(
    *, title: str, description: str, starts_at: datetime, ends_at: datetime, location: str = "", attendee_emails: list[str] | None = None
) -> str:
    dates = f"{starts_at.astimezone(UTC).strftime('%Y%m%dT%H%M%SZ')}/{ends_at.astimezone(UTC).strftime('%Y%m%dT%H%M%SZ')}"
    params: list[tuple[str, str]] = [("action", "TEMPLATE"), ("text", title), ("dates", dates), ("details", description)]
    if location:
        params.append(("location", location))
    for addr in attendee_emails or []:
        if addr:
            params.append(("add", addr))
    return f"https://calendar.google.com/calendar/render?{urlencode(params)}"


def build_default_meet_url(relationship_id: int, session_id: int, settings: Settings) -> str:
    digest = hmac.new(settings.jwt_secret.get_secret_value().encode("utf-8"), f"jitsi:{relationship_id}:{session_id}".encode("utf-8"), hashlib.sha256).hexdigest()[:10]
    return f"{settings.meeting_base_url.rstrip('/')}/rockstarz-rel{relationship_id}-s{session_id}-{digest}"


def _session_options():
    return (
        joinedload(MentoringSession.proposer),
        joinedload(MentoringSession.relationship).joinedload(MentoringRelationship.request).joinedload(MentoringRequest.student),
        joinedload(MentoringSession.relationship).joinedload(MentoringRelationship.request).joinedload(MentoringRequest.mentor),
    )


def _session_attendees(s: MentoringSession) -> list[str]:
    return [s.relationship.request.student.email, s.relationship.request.mentor.email]


def _session_out(s: MentoringSession) -> SessionResponse:
    gcal_url = build_google_calendar_template_url(
        title=f"Rock Starz Mentoring: {s.title}",
        description=s.agenda or "Mentoring session scheduled via Rock Starz.",
        starts_at=s.starts_at,
        ends_at=s.ends_at,
        location=s.meeting_url or "",
        attendee_emails=_session_attendees(s),
    )
    return SessionResponse(
        id=s.session_id, relationship_id=s.relationship_id, proposed_by=s.proposed_by, proposer_name=s.proposer.name,
        title=s.title, agenda=s.agenda, notes=s.notes, mode=s.mode, starts_at=s.starts_at, ends_at=s.ends_at,
        meeting_url=s.meeting_url, google_calendar_url=gcal_url, status=s.status, created_at=s.created_at, updated_at=s.updated_at,
    )


def _message_out(m: RelationshipMessage) -> MessageResponse:
    return MessageResponse(
        id=m.message_id, relationship_id=m.relationship_id, sender_id=m.sender_id, sender_name=m.sender.name,
        sender_avatar_url=getattr(m.sender, "avatar_url", None), body=m.body, attachment_url=m.attachment_url,
        attachment_label=m.attachment_label, is_read=m.is_read, created_at=m.created_at,
    )


def _query_msg_out(m: SupportQueryMessage) -> SupportQueryMessageResponse:
    return SupportQueryMessageResponse(
        id=m.message_id, query_id=m.query_id, sender_id=m.sender_id, sender_name=m.sender.name,
        sender_role=m.sender.role, body=m.body, attachment_url=m.attachment_url,
        attachment_label=m.attachment_label, created_at=m.created_at,
    )


def _query_options():
    return (
        joinedload(SupportQuery.author),
        joinedload(SupportQuery.handler),
        joinedload(SupportQuery.messages).joinedload(SupportQueryMessage.sender),
    )


def _query_out(q: SupportQuery) -> SupportQueryResponse:
    msgs = [_query_msg_out(m) for m in (q.messages or [])]
    if not msgs and q.admin_response:
        msgs.append(SupportQueryMessageResponse(id=0, query_id=q.query_id, sender_id=q.handled_by or 0, sender_name=q.handler.name if q.handler else "Admin", sender_role="ADMIN", body=q.admin_response, created_at=q.updated_at or q.created_at))
    return SupportQueryResponse(
        id=q.query_id, user_id=q.user_id, user_name=q.author.name, user_email=q.author.email, user_role=q.author.role,
        relationship_id=q.relationship_id, category=q.category, subject=q.subject, description=q.description,
        page_url=q.page_url, attachment_url=q.attachment_url, attachment_label=q.attachment_label,
        status=q.status, admin_response=q.admin_response, handled_by_name=q.handler.name if q.handler else None,
        messages=msgs, created_at=q.created_at, updated_at=q.updated_at, resolved_at=q.resolved_at,
    )


@communication_router.get("/relationships/{relationship_id}/messages", responses=ROUTE_ERRORS)
def list_messages(relationship_id: ResourceId, user: Participant, db: Database) -> list[MessageResponse]:
    get_relationship(db, relationship_id, user)
    updated = db.execute(
        update(RelationshipMessage)
        .where(RelationshipMessage.relationship_id == relationship_id, RelationshipMessage.sender_id != user.user_id, RelationshipMessage.is_read.is_(False))
        .values(is_read=True)
    )
    if updated.rowcount:
        db.commit()
    rows = db.scalars(
        select(RelationshipMessage).options(joinedload(RelationshipMessage.sender))
        .where(RelationshipMessage.relationship_id == relationship_id)
        .order_by(RelationshipMessage.created_at.asc(), RelationshipMessage.message_id.asc())
    )
    return [_message_out(row) for row in rows]


@communication_router.post("/relationships/{relationship_id}/messages", status_code=201, responses={**ROUTE_ERRORS, 409: {"model": ErrorResponse}})
def send_message(relationship_id: ResourceId, data: MessageCreate, user: Participant, db: Database, settings: AuthSettings, background_tasks: BackgroundTasks) -> MessageResponse:
    rel = get_relationship(db, relationship_id, user, lock=True)
    require_open(rel)
    msg = RelationshipMessage(relationship_id=rel.relationship_id, sender_id=user.user_id, body=data.body, attachment_url=data.attachment_url, attachment_label=data.attachment_label, sender=user)
    db.add(msg)
    notify(db, other_participant(rel.request, user.user_id), NotificationType.NEW_MESSAGE, f"New message from {user.name}: {data.body[:90]}", rel, settings=settings, background_tasks=background_tasks, email_subject=f"New mentoring message from {user.name}")
    db.commit()
    db.refresh(msg)
    return _message_out(msg)


def _session_sort_key(starts_at: datetime, ends_at: datetime | None, status_val: str, item_id: int | str, now: datetime) -> tuple[int, float, str]:
    """Order upcoming/active items soonest first, followed by past/done items newest first."""
    end_ref = ends_at or starts_at
    is_finished = str(status_val) in ("CANCELLED", "COMPLETED", "DONE", "LOGGED")
    if end_ref >= now and not is_finished:
        return (0, starts_at.timestamp(), str(item_id))
    return (1, -starts_at.timestamp(), str(item_id))


@communication_router.get("/relationships/{relationship_id}/sessions", responses=ROUTE_ERRORS)
def list_sessions(relationship_id: ResourceId, user: Participant, db: Database) -> list[SessionResponse]:
    get_relationship(db, relationship_id, user)
    now = datetime.now(UTC)
    rows = sorted(
        db.scalars(select(MentoringSession).options(*_session_options()).where(MentoringSession.relationship_id == relationship_id)),
        key=lambda row: _session_sort_key(row.starts_at, row.ends_at, row.status.value, row.session_id, now),
    )
    return [_session_out(row) for row in rows]


@communication_router.post("/relationships/{relationship_id}/sessions", status_code=201, responses={**ROUTE_ERRORS, 409: {"model": ErrorResponse}})
def create_session(relationship_id: ResourceId, data: SessionCreate, user: Mentor, db: Database, settings: AuthSettings, background_tasks: BackgroundTasks) -> SessionResponse:
    rel = get_relationship(db, relationship_id, user, lock=True)
    require_open(rel)
    session = MentoringSession(relationship_id=rel.relationship_id, proposed_by=user.user_id, title=data.title, agenda=data.agenda, mode=data.mode, starts_at=data.starts_at, ends_at=data.ends_at, meeting_url=data.custom_meeting_url, status=SessionStatus.PROPOSED, proposer=user, relationship=rel)
    db.add(session)
    db.flush()
    if session.mode == SessionMode.VIDEO and not session.meeting_url:
        session.meeting_url = build_default_meet_url(rel.relationship_id, session.session_id, settings)
    ics = build_ics_invite(uid=f"rockstarz-session-{session.session_id}@{settings.calendar_uid_domain}", title=f"Rock Starz Mentoring: {session.title}", description=f"{session.agenda}\nJoin link: {session.meeting_url or 'In-app / Call'}", starts_at=session.starts_at, ends_at=session.ends_at, organizer_email=user.email, attendee_emails=_session_attendees(session), location=session.meeting_url or "")
    notify(db, other_participant(rel.request, user.user_id), NotificationType.SESSION_PROPOSED, f"{user.name} proposed a mentoring session '{session.title}' on {session.starts_at.astimezone(UTC).strftime('%d %b %Y %H:%M UTC')}.", session, settings=settings, background_tasks=background_tasks, email_subject=f"Session invite: {session.title}", ics_content=ics)
    db.commit()
    db.refresh(session)
    return _session_out(session)


@communication_router.patch("/sessions/{session_id}", responses={**ROUTE_ERRORS, 404: {"model": ErrorResponse}})
def update_session(session_id: ResourceId, data: SessionUpdate, user: Participant, db: Database, settings: AuthSettings, background_tasks: BackgroundTasks) -> SessionResponse:
    session = db.scalar(select(MentoringSession).join(MentoringSession.relationship).join(MentoringRelationship.request).options(*_session_options()).where(MentoringSession.session_id == session_id, request_owner(user)))
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    if data.action == "reschedule" and user.role != UserRole.MENTOR:
        raise HTTPException(status_code=403, detail="Only the mentor can reschedule a session")
    if data.create_goal_title and user.role != UserRole.MENTOR:
        raise HTTPException(status_code=403, detail="Only the mentor can create goals or tasks")
    if data.agenda is not None:
        session.agenda = data.agenda
    if data.notes is not None:
        session.notes = data.notes
    if data.meeting_url is not None:
        session.meeting_url = data.meeting_url

    note_msg: str | None = None
    if data.action == "confirm":
        session.status, note_msg = SessionStatus.CONFIRMED, f"{user.name} confirmed the session '{session.title}'."
    elif data.action == "reschedule":
        session.starts_at, session.ends_at, session.status = data.starts_at, data.ends_at, SessionStatus.RESCHEDULE_REQUESTED
        note_msg = f"{user.name} suggested a new time for '{session.title}'."
    elif data.action == "cancel":
        session.status, note_msg = SessionStatus.CANCELLED, f"{user.name} cancelled the session '{session.title}'."
    elif data.action == "complete":
        session.status = SessionStatus.COMPLETED
        act_type = ActivityType.MEETING if session.mode in (SessionMode.VIDEO, SessionMode.CALL) else ActivityType.CHECK_IN
        db.add(Activity(relationship_id=session.relationship_id, created_by=user.user_id, activity_type=act_type, notes=session.notes or session.agenda or session.title, activity_date=min(session.starts_at.date(), datetime.now(UTC).date())))
        rel = session.relationship
        if rel.request.type == MentoringType.ONE_TIME and rel.status in OPEN_RELATIONSHIP_STATUSES:
            rel.status = RelationshipStatus.COMPLETED
            rel.ended_at = datetime.now(UTC)
            note_msg = f"{user.name} completed session '{session.title}'. The one-time conversation is now marked completed."
        else:
            note_msg = f"{user.name} marked session '{session.title}' as completed."

    if data.create_goal_title:
        db.add(Goal(relationship_id=session.relationship_id, created_by=user.user_id, title=data.create_goal_title))
    if note_msg:
        ics = build_ics_invite(uid=f"rockstarz-session-{session.session_id}@{settings.calendar_uid_domain}", title=f"Rock Starz Mentoring: {session.title}", description=f"{session.agenda}\nJoin link: {session.meeting_url or 'In-app'}", starts_at=session.starts_at, ends_at=session.ends_at, organizer_email=user.email, attendee_emails=_session_attendees(session), location=session.meeting_url or "", method="CANCEL" if data.action == "cancel" else "REQUEST") if data.action in ("confirm", "reschedule", "cancel") else None
        notify(db, other_participant(session.relationship.request, user.user_id), NotificationType.SESSION_UPDATED, note_msg, session, settings=settings, background_tasks=background_tasks, email_subject=f"Session update: {session.title}", ics_content=ics)
    db.commit()
    db.refresh(session)
    return _session_out(session)


@communication_router.get("/sessions/{session_id}/ics", responses={**ROUTE_ERRORS, 404: {"model": ErrorResponse}})
def download_session_ics(session_id: ResourceId, user: Participant, db: Database, settings: AuthSettings) -> Response:
    session = db.scalar(select(MentoringSession).join(MentoringSession.relationship).join(MentoringRelationship.request).options(*_session_options()).where(MentoringSession.session_id == session_id, request_owner(user)))
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    ics = build_ics_invite(uid=f"rockstarz-session-{session.session_id}@{settings.calendar_uid_domain}", title=f"Rock Starz Mentoring: {session.title}", description=f"{session.agenda}\nLink: {session.meeting_url or 'In-app'}", starts_at=session.starts_at, ends_at=session.ends_at, organizer_email=session.proposer.email, attendee_emails=_session_attendees(session), location=session.meeting_url or "", method="CANCEL" if session.status == SessionStatus.CANCELLED else "REQUEST")
    return Response(content=ics, media_type="text/calendar; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="rockstarz-session-{session.session_id}.ics"'})


@communication_router.get("/calendar/events", responses=ROUTE_ERRORS)
def calendar_events(user: Participant, db: Database) -> list[CalendarEventItem]:
    items: list[CalendarEventItem] = []
    rels = list(db.scalars(relationship_query().where(request_owner(user))))
    rel_ids = [r.relationship_id for r in rels]
    if rel_ids:
        for s in db.scalars(select(MentoringSession).options(*_session_options()).where(MentoringSession.relationship_id.in_(rel_ids))):
            partner = s.relationship.request.mentor.name if user.user_id == s.relationship.request.student_id else s.relationship.request.student.name
            items.append(CalendarEventItem(id=f"session-{s.session_id}", kind="SESSION", title=s.title, subtitle=f"{s.mode.value} with {partner}", starts_at=s.starts_at, ends_at=s.ends_at, status=s.status.value, relationship_id=s.relationship_id, meeting_url=s.meeting_url, google_calendar_url=_session_out(s).google_calendar_url))
    for rel in rels:
        partner = rel.request.mentor.name if user.user_id == rel.request.student_id else rel.request.student.name
        for g in rel.goals:
            if g.target_date is not None:
                items.append(CalendarEventItem(id=f"goal-{g.goal_id}", kind="GOAL", title=f"Goal due: {g.title}", subtitle=f"Mentoring with {partner}", starts_at=datetime.combine(g.target_date, time(9, 0), tzinfo=UTC), status=g.status.value, relationship_id=rel.relationship_id))
        for a in rel.activities:
            items.append(CalendarEventItem(id=f"activity-{a.activity_id}", kind="ACTIVITY", title=a.activity_type.value.replace("_", " ").title(), subtitle=f"With {partner}: {a.notes[:80]}", starts_at=datetime.combine(a.activity_date, time(10, 0), tzinfo=UTC), status="LOGGED", relationship_id=rel.relationship_id))
    for r in db.scalars(request_query().where(request_owner(user), MentoringRequest.status == RequestStatus.PENDING)):
        partner = r.mentor.name if user.user_id == r.student_id else r.student.name
        items.append(CalendarEventItem(id=f"req-{r.request_id}", kind="REQUEST_EXPIRY", title=f"Request deadline: {r.area.name}", subtitle=f"Pending with {partner}", starts_at=r.expires_at, status=r.status.value, request_id=r.request_id))
    now = datetime.now(UTC)
    items.sort(key=lambda x: _session_sort_key(x.starts_at, x.ends_at, x.status, x.id, now))
    return items


@communication_router.post("/support/queries", status_code=201, responses=ROUTE_ERRORS)
def create_support_query(data: SupportQueryCreate, user: Participant, db: Database, settings: AuthSettings, background_tasks: BackgroundTasks) -> SupportQueryResponse:
    if data.relationship_id is not None:
        get_relationship(db, data.relationship_id, user)
    q = SupportQuery(user_id=user.user_id, relationship_id=data.relationship_id, category=data.category, subject=data.subject, description=data.description, page_url=data.page_url, attachment_url=data.attachment_url, attachment_label=data.attachment_label, status=SupportQueryStatus.OPEN, author=user)
    db.add(q)
    db.flush()
    for adm_id in db.scalars(select(User.user_id).where(User.role == UserRole.ADMIN, User.is_active.is_(True))):
        notify(db, adm_id, NotificationType.SUPPORT_QUERY_UPDATED, f"New support query #{q.query_id} from {user.name}: {q.subject}", q, settings=settings, background_tasks=background_tasks, email_subject=f"New Rock Starz support query #{q.query_id}: {q.subject}")
    db.commit()
    return _query_out(db.scalar(select(SupportQuery).options(*_query_options()).where(SupportQuery.query_id == q.query_id)))


@communication_router.get("/support/queries/me", responses=ROUTE_ERRORS)
def list_my_support_queries(user: Participant, db: Database) -> list[SupportQueryResponse]:
    rows = db.scalars(select(SupportQuery).options(*_query_options()).where(SupportQuery.user_id == user.user_id).order_by(SupportQuery.created_at.desc(), SupportQuery.query_id.desc())).unique()
    return [_query_out(row) for row in rows]


@communication_router.get("/admin/support/queries")
def admin_list_support_queries(_: Admin, db: Database, status: SupportQueryStatus | None = None, category: SupportQueryCategory | None = None, q: Annotated[str | None, Query(max_length=120)] = None) -> list[SupportQueryResponse]:
    query = select(SupportQuery).join(SupportQuery.author).options(*_query_options()).order_by(SupportQuery.created_at.desc(), SupportQuery.query_id.desc())
    if status is not None:
        query = query.where(SupportQuery.status == status)
    if category is not None:
        query = query.where(SupportQuery.category == category)
    if q:
        query = query.where(or_(SupportQuery.subject.icontains(q, autoescape=True), SupportQuery.description.icontains(q, autoescape=True), User.name.icontains(q, autoescape=True), User.email.icontains(q, autoescape=True)))
    return [_query_out(row) for row in db.scalars(query).unique()]


@communication_router.post("/support/queries/{query_id}/messages", status_code=201, responses={**ROUTE_ERRORS, 404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}})
def reply_support_query(query_id: ResourceId, data: SupportQueryMessageCreate, user: CurrentUser, db: Database, settings: AuthSettings, background_tasks: BackgroundTasks) -> SupportQueryMessageResponse:
    row = db.scalar(select(SupportQuery).options(*_query_options()).where(SupportQuery.query_id == query_id))
    if row is None or (user.role != UserRole.ADMIN and row.user_id != user.user_id):
        raise HTTPException(status_code=404 if row is None else 403, detail="Support query not found" if row is None else "Not allowed")
    if row.status == SupportQueryStatus.CLOSED:
        raise HTTPException(status_code=409, detail="This support query is closed. Please raise a new query if you need further help.")
    msg = SupportQueryMessage(query_id=row.query_id, sender_id=user.user_id, body=data.body or (f"Attached {data.attachment_label or 'file'}"), attachment_url=data.attachment_url, attachment_label=data.attachment_label, sender=user)
    db.add(msg)
    if user.role == UserRole.ADMIN:
        row.handled_by, row.handler = user.user_id, user
        if data.body:
            row.admin_response = data.body
        if row.status == SupportQueryStatus.OPEN:
            row.status = SupportQueryStatus.IN_REVIEW
        notify(db, row.user_id, NotificationType.SUPPORT_QUERY_UPDATED, f"{user.name} replied on support query '#{row.query_id} {row.subject}'.", row, settings=settings, background_tasks=background_tasks, email_subject=f"Reply on your Rock Starz support query: {row.subject}")
    else:
        if row.status == SupportQueryStatus.RESOLVED:
            row.status, row.resolved_at = SupportQueryStatus.OPEN, None
        targets = [row.handled_by] if row.handled_by else list(db.scalars(select(User.user_id).where(User.role == UserRole.ADMIN, User.is_active.is_(True))))
        for adm_id in targets:
            notify(db, adm_id, NotificationType.SUPPORT_QUERY_UPDATED, f"{user.name} replied on support query '#{row.query_id} {row.subject}'.", row, settings=settings, background_tasks=background_tasks, email_subject=f"User reply on support query #{row.query_id}: {row.subject}")
    db.commit()
    db.refresh(msg)
    return _query_msg_out(msg)


@communication_router.patch("/admin/support/queries/{query_id}", responses={404: {"model": ErrorResponse}})
def admin_update_support_query(query_id: ResourceId, data: SupportQueryAdminUpdate, admin: Admin, db: Database, settings: AuthSettings, background_tasks: BackgroundTasks) -> SupportQueryResponse:
    row = db.scalar(select(SupportQuery).options(*_query_options()).where(SupportQuery.query_id == query_id))
    if row is None:
        raise HTTPException(status_code=404, detail="Support query not found")
    row.status, row.handled_by, row.handler = data.status, admin.user_id, admin
    if data.admin_response:
        row.admin_response = data.admin_response
        if not row.messages or row.messages[-1].body != data.admin_response:
            db.add(SupportQueryMessage(query_id=row.query_id, sender_id=admin.user_id, body=data.admin_response, sender=admin))
    if data.status in (SupportQueryStatus.RESOLVED, SupportQueryStatus.CLOSED):
        row.resolved_at = datetime.now(UTC)
    notify(db, row.user_id, NotificationType.SUPPORT_QUERY_UPDATED, f"Admin updated your issue '#{row.query_id} {row.subject}' to {row.status.value.replace('_', ' ').lower()}.", row, settings=settings, background_tasks=background_tasks, email_subject=f"Update on your Rock Starz support query: {row.subject}")
    db.commit()
    return _query_out(db.scalar(select(SupportQuery).options(*_query_options()).where(SupportQuery.query_id == query_id)))
