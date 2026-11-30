"""Endpoints the React frontend needs on top of the Sprint 1 API.

Adds: account settings (PATCH /auth/me, POST /auth/change-password), role dashboards
(GET /dashboard), reports on mentoring advice, and the administrator overview
(stats, activity, requests, relationships, reports, user activation).
Administrator endpoints return aggregates only: no goal text, notes or messages.
"""

from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.auth import CurrentUser, Database, get_user_response, require_roles
from app.engagement_schemas import NotificationResponse
from app.mentoring import (
    get_relationship,
    relationship_query,
    relationship_response,
    request_owner,
    request_query,
    request_response,
)
from app.mentors import MentorFilters, find_mentors, student_area_ids
from app.models import (
    AuthSession,
    Feedback,
    MentorProfile,
    MentorVerification,
    MentoringRelationship,
    MentoringRequest,
    Notification,
    RelationshipStatus,
    Report,
    RequestStatus,
    GuidanceArea,
    User,
    UserRole,
)
from app.profiles import find_profile, profile_response
from app.schemas import DisplayName, ErrorResponse, UserResponse
from app.security import hash_password, verify_password

integration_router = APIRouter(tags=["Frontend integration"])
Participant = Annotated[User, Depends(require_roles(UserRole.STUDENT, UserRole.MENTOR))]
Admin = Annotated[User, Depends(require_roles(UserRole.ADMIN))]
OPEN = (RelationshipStatus.ACTIVE, RelationshipStatus.PAUSED)


def _json(model: BaseModel) -> dict[str, Any]:
    return model.model_dump(mode="json")


# ---------------- account settings ----------------
class AccountUpdate(BaseModel):
    name: DisplayName | None = None
    settings: dict[str, Any] | None = None  # e.g. {"email_notifications": true}


class PasswordChange(BaseModel):
    current_password: str = Field(max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


@integration_router.patch("/auth/me")
def update_account(data: AccountUpdate, user: CurrentUser, db: Database) -> UserResponse:
    """Change the signed-in user's display name."""
    if data.name:
        user.name = data.name
    if data.settings:
        user.settings = {**(user.settings or {}), **data.settings}
    db.commit()
    return get_user_response(user, db)


@integration_router.post(
    "/auth/change-password",
    responses={400: {"model": ErrorResponse, "description": "Current password incorrect"}},
)
def change_password(data: PasswordChange, user: CurrentUser, db: Database) -> dict[str, bool]:
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(400, "Current password is incorrect")
    user.password_hash = hash_password(data.new_password)
    db.commit()
    return {"ok": True}


# ---------------- role dashboards ----------------
def _notes(db: Session, user: User) -> list[dict]:
    rows = db.scalars(
        select(Notification).where(Notification.user_id == user.user_id)
        .order_by(Notification.created_at.desc(), Notification.notification_id.desc()).limit(5)
    )
    return [_json(NotificationResponse.model_validate(n)) for n in rows]


@integration_router.get("/dashboard")
def dashboard(user: Participant, db: Database) -> dict[str, Any]:
    """Counts and previews for the student or mentor home page."""
    rels = [relationship_response(r) for r in db.scalars(relationship_query().where(request_owner(user)))]
    open_rels = [r for r in rels if r.status in OPEN]
    goals = [g for r in rels for g in r.goals]
    out: dict[str, Any] = {"recent_activity": _notes(db, user)}
    profile = find_profile(db, user)
    out["profile_completion"] = profile_response(user, profile).user.profile_completion if profile else 0
    if user.role == UserRole.STUDENT:
        mine = list(db.scalars(select(MentoringRequest).where(MentoringRequest.student_id == user.user_id)))
        areas = sorted(profile.guidance_areas, key=lambda a: a.area_id) if profile else []
        out.update(
            stats={"active_mentors": len(open_rels), "pending_requests": sum(r.status == RequestStatus.PENDING for r in mine),
                   "goals_completed": sum(g.status == "DONE" for g in goals), "goals_total": len(goals)},
            relationships=[_json(r) for r in open_rels],
            recommended=[_json(m) for m in find_mentors(db, MentorFilters(availability="available", limit=3), student_area_ids(db, user.user_id))],
            suggested_area=areas[0].name if areas else "Career Clarity", requests_total=len(mine))
        return out
    mp = db.scalar(select(MentorProfile).where(MentorProfile.user_id == user.user_id))
    pending = list(db.scalars(request_query().where(MentoringRequest.mentor_id == user.user_id, MentoringRequest.status == RequestStatus.PENDING)))
    ratings = [f.rating for f in db.scalars(select(Feedback).join(MentoringRelationship).join(MentoringRequest).where(
        MentoringRequest.mentor_id == user.user_id, Feedback.given_by != user.user_id))]
    acts = sorted(({**_json(a), "student": r.student.name} for r in rels for a in r.activities),
                  key=lambda a: str(a.get("created_at") or a.get("activity_date")), reverse=True)[:5]
    out.update(
        stats={"active_mentees": len(open_rels), "pending_requests": len(pending), "max_mentees": mp.max_mentees,
               "is_accepting": mp.is_accepting, "verification_status": mp.verification_status,
               "average_rating": round(sum(ratings) / len(ratings), 1) if ratings else None},
        inbox_preview=[_json(request_response(r)) for r in pending[:3]], recent_activities=acts,
        priorities=[{**_json(g), "student": r.student.name, "relationship_id": r.id}
                    for r in rels if r.status == RelationshipStatus.ACTIVE for g in r.goals if g.status != "DONE"][:5])
    return out


# ---------------- reports on mentoring advice ----------------
class ReportCreate(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)


@integration_router.post("/relationships/{relationship_id}/report", status_code=201,
                         responses={404: {"model": ErrorResponse, "description": "Relationship not found"}})
def report_relationship(relationship_id: int, data: ReportCreate, user: Participant, db: Database) -> dict[str, bool]:
    rel = get_relationship(db, relationship_id, user)
    db.add(Report(relationship_id=rel.relationship_id, reported_by=user.user_id, reason=data.reason.strip()))
    db.commit()
    return {"ok": True}


@integration_router.get("/admin/reports")
def list_reports(_: Admin, db: Database) -> list[dict[str, Any]]:
    rows = db.scalars(select(Report).order_by(Report.created_at.desc()))
    out = []
    for r in rows:
        req = r.relationship.request
        out.append({"id": r.report_id, "relationship_id": r.relationship_id, "reported_by": r.reported_by, "reason": r.reason,
                    "status": r.status, "created_at": r.created_at.isoformat(), "student": r.reporter.name, "mentor": req.mentor.name})
    return out


@integration_router.post("/admin/reports/{report_id}/review", responses={404: {"model": ErrorResponse, "description": "Report not found"}})
def review_report(report_id: int, _: Admin, db: Database) -> dict[str, bool]:
    r = db.get(Report, report_id)
    if r is None:
        raise HTTPException(404, "Report not found")
    r.status, r.reviewed_at = "REVIEWED", datetime.now(UTC)
    db.commit()
    return {"ok": True}


# ---------------- administrator overview (aggregate only) ----------------
@integration_router.patch("/admin/users/{user_id}", responses={409: {"model": ErrorResponse, "description": "Own account"}})
def set_user_active(user_id: int, data: dict[str, bool], admin: Admin, db: Database) -> UserResponse:
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(404, "User not found")
    if target.user_id == admin.user_id:
        raise HTTPException(409, "You cannot deactivate your own account")
    target.is_active = bool(data.get("is_active"))
    if not target.is_active:
        db.execute(delete(AuthSession).where(AuthSession.user_id == target.user_id))  # sign them out
    db.commit()
    return get_user_response(target, db)


@integration_router.get("/admin/stats")
def admin_stats(_: Admin, db: Database, days: Annotated[int | None, Query(ge=1, le=3650)] = None) -> dict[str, Any]:
    since = datetime.now(UTC) - timedelta(days=days) if days else None
    reqs = [r for r in db.scalars(select(MentoringRequest)) if since is None or r.created_at >= since]
    users = list(db.scalars(select(User)))
    profiles = list(db.scalars(select(MentorProfile)))
    rels = list(db.scalars(select(MentoringRelationship)))
    count = lambda s: sum(r.status == s for r in reqs)  # noqa: E731
    decided = count("ACCEPTED") + count("REJECTED") + count("EXPIRED")
    responded = [r for r in reqs if r.responded_at and r.status in ("ACCEPTED", "REJECTED")]
    now = datetime.now(UTC)
    months = []
    for i in range(5, -1, -1):
        y, m = divmod(now.year * 12 + now.month - 1 - i, 12)
        inm = lambda u, role: u.role == role and (u.created_at.year, u.created_at.month) == (y, m + 1)  # noqa: E731
        months.append({"month": datetime(y, m + 1, 1).strftime("%b"), "students": sum(inm(u, UserRole.STUDENT) for u in users), "mentors": sum(inm(u, UserRole.MENTOR) for u in users)})
    areas = list(db.scalars(select(GuidanceArea)))
    return {
        "totals": {"students": sum(u.role == UserRole.STUDENT for u in users), "mentors": sum(u.role == UserRole.MENTOR for u in users),
                   "active_relationships": sum(r.status == RelationshipStatus.ACTIVE for r in rels),
                   "pending_requests": sum(r.status == RequestStatus.PENDING for r in db.scalars(select(MentoringRequest))),
                   "pending_verifications": sum(p.verification_status == MentorVerification.PENDING for p in profiles),
                   "open_reports": len(list(db.scalars(select(Report).where(Report.status == "OPEN")))), "total_requests": len(reqs)},
        "acceptance_rate": round(100 * count("ACCEPTED") / decided) if decided else 0,
        "avg_response_hours": round(sum((r.responded_at - r.created_at).total_seconds() for r in responded) / 3600 / len(responded), 1) if responded else None,
        "request_status": [{"name": s, "value": count(s)} for s in ("PENDING", "ACCEPTED", "REJECTED", "EXPIRED", "CANCELLED")],
        "demand": sorted(({"name": a.name, "value": sum(r.area_id == a.area_id for r in reqs)} for a in areas), key=lambda d: -d["value"]),
        "registrations": months,
        "mentor_types": [{"name": t, "value": sum(p.mentor_type == t for p in profiles)} for t in ("Recent Graduate", "Industry Professional", "Research Mentor", "Entrepreneur", "Faculty")],
        "participation": {"students_with_request": len({r.student_id for r in db.scalars(select(MentoringRequest))}),
                          "mentors_with_mentee": len({r.request.mentor_id for r in rels if r.status in OPEN})},
    }


@integration_router.get("/admin/activity")
def admin_activity(_: Admin, db: Database) -> list[dict[str, Any]]:
    ev = [{"at": r.created_at.isoformat(), "text": f"{r.student.name} requested {r.mentor.name}", "kind": "REQUEST", "status": r.status}
          for r in db.scalars(request_query())]
    ev += [{"at": r.started_at.isoformat(), "text": f"Mentoring started: {r.request.student.name} with {r.request.mentor.name}", "kind": "RELATIONSHIP", "status": r.status}
           for r in db.scalars(relationship_query())]
    ev += [{"at": u.created_at.isoformat(), "text": f"{u.name} joined as {u.role.lower()}", "kind": "USER", "status": u.role}
           for u in db.scalars(select(User).where(User.role != UserRole.ADMIN))]
    return sorted(ev, key=lambda e: e["at"], reverse=True)[:8]


@integration_router.get("/admin/requests")
def admin_requests(_: Admin, db: Database, status: RequestStatus | None = None, q: Annotated[str | None, Query(max_length=100)] = None) -> list[dict]:
    """All requests with the private message text removed."""
    query = request_query().order_by(MentoringRequest.created_at.desc())
    if status:
        query = query.where(MentoringRequest.status == status)
    rows = [request_response(r) for r in db.scalars(query)]
    if q:
        rows = [r for r in rows if q.lower() in (r.student.name + r.mentor.name).lower()]
    return [{**_json(r), "message": "", "objective": "", "reject_reason": None} for r in rows]


@integration_router.get("/admin/relationships")
def admin_relationships(_: Admin, db: Database, status: RelationshipStatus | None = None) -> list[dict[str, Any]]:
    """Relationship summaries (counts and progress only)."""
    query = relationship_query()
    if status:
        query = query.where(MentoringRelationship.status == status)
    out = []
    for rel in db.scalars(query):
        v = relationship_response(rel)
        out.append({"id": v.id, "status": v.status, "type": v.type, "started_at": v.started_at.isoformat(), "area": v.area,
                    "student": {"id": v.student.id, "name": v.student.name}, "mentor": {"id": v.mentor.id, "name": v.mentor.name},
                    "goals_total": len(v.goals), "progress": v.progress, "activities_count": len(v.activities)})
    return out
