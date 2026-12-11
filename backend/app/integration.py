"""Endpoints the React frontend needs on top of the Sprint 1 API.

Adds: account settings (PATCH /auth/me, POST /auth/change-password), role dashboards
(GET /dashboard), reports on mentoring advice, and the administrator overview
(stats, activity, requests, relationships, reports, user activation).
Administrator endpoints return aggregates only: no goal text, notes or messages.
"""

import csv
import io
from pathlib import PurePath
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal

import jwt
from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints, field_validator
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.auth import (
    AuthSettings,
    CurrentUser,
    Database,
    bearer,
    get_user_response,
    require_roles,
    unauthorized,
)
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
    PlatformExperience,
    RelationshipStatus,
    Report,
    RequestStatus,
    StudentProfile,
    SupportQuery,
    SupportQueryMessage,
    SupportQueryStatus,
    GuidanceArea,
    UploadedFile,
    User,
    UserRole,
)
from app.profiles import find_profile, profile_response
from app.schemas import DisplayName, ErrorResponse, UserResponse
from app.security import decode_access_token, hash_password, verify_password

integration_router = APIRouter(tags=["Frontend integration"])
Participant = Annotated[User, Depends(require_roles(UserRole.STUDENT, UserRole.MENTOR))]
Admin = Annotated[User, Depends(require_roles(UserRole.ADMIN))]
OPEN = (RelationshipStatus.ACTIVE, RelationshipStatus.PAUSED)


def _json(model: BaseModel) -> dict[str, Any]:
    return model.model_dump(mode="json")


# ---------------- account settings ----------------
class AccountUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: DisplayName | None = None
    settings: dict[str, Any] | None = None  # e.g. {"email_notifications": true}


class PasswordChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


@integration_router.patch("/auth/me")
def update_account(data: AccountUpdate, user: CurrentUser, db: Database) -> UserResponse:
    """Change the signed-in user's display name."""
    if data.name:
        user.name = data.name
    if data.settings is not None:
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
    model_config = ConfigDict(extra="forbid")

    reason: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1000)
    ]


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
class UserStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_active: StrictBool


@integration_router.patch("/admin/users/{user_id}", responses={409: {"model": ErrorResponse, "description": "Own account"}})
def set_user_active(user_id: int, data: UserStatusUpdate, admin: Admin, db: Database) -> UserResponse:
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(404, "User not found")
    if target.user_id == admin.user_id:
        raise HTTPException(409, "You cannot deactivate your own account")
    target.is_active = data.is_active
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
                   "open_reports": len(list(db.scalars(select(Report).where(Report.status == "OPEN")))),
                   "open_queries": len(list(db.scalars(select(SupportQuery).where(SupportQuery.status.in_((SupportQueryStatus.OPEN, SupportQueryStatus.IN_REVIEW)))))),
                   "total_requests": len(reqs)},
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
def admin_relationships(
    _: Admin,
    db: Database,
    status: RelationshipStatus | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
) -> list[dict[str, Any]]:
    """Relationship summaries (counts and progress only)."""
    query = relationship_query()
    if status:
        query = query.where(MentoringRelationship.status == status)
    out = []
    for rel in db.scalars(query):
        v = relationship_response(rel)
        if q and q.lower() not in (v.student.name + v.mentor.name + v.area).lower():
            continue
        out.append({"id": v.id, "status": v.status, "type": v.type, "started_at": v.started_at.isoformat(), "area": v.area,
                    "student": {"id": v.student.id, "name": v.student.name}, "mentor": {"id": v.mentor.id, "name": v.mentor.name},
                    "goals_total": len(v.goals), "progress": v.progress, "activities_count": len(v.activities)})
    return out


@integration_router.get(
    "/admin/users/{user_id}",
    responses={404: {"model": ErrorResponse, "description": "User not found"}},
)
def get_user_detail(user_id: int, _: Admin, db: Database) -> dict[str, Any]:
    """Return full account and profile details for administrator review."""
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(404, "User not found")
    if target.role in (UserRole.STUDENT, UserRole.MENTOR):
        profile = find_profile(db, target)
        if profile is not None:
            resp = _json(profile_response(target, profile))
            resp["areas"] = [
                a.name for a in sorted(profile.guidance_areas, key=lambda x: x.area_id)
            ]
        else:
            resp = {
                "user": _json(get_user_response(target, db)),
                "profile": None,
                "area_ids": [],
                "areas": [],
            }
    else:
        resp = {
            "user": _json(get_user_response(target, db)),
            "profile": None,
            "area_ids": [],
            "areas": [],
        }

    if target.role == UserRole.STUDENT:
        req_count = db.scalar(
            select(func.count()).select_from(MentoringRequest).where(
                MentoringRequest.student_id == target.user_id
            )
        ) or 0
        active_rel = db.scalar(
            select(func.count())
            .select_from(MentoringRelationship)
            .join(MentoringRequest)
            .where(
                MentoringRequest.student_id == target.user_id,
                MentoringRelationship.status.in_(OPEN),
            )
        ) or 0
        completed_rel = db.scalar(
            select(func.count())
            .select_from(MentoringRelationship)
            .join(MentoringRequest)
            .where(
                MentoringRequest.student_id == target.user_id,
                MentoringRelationship.status == RelationshipStatus.COMPLETED,
            )
        ) or 0
    elif target.role == UserRole.MENTOR:
        req_count = db.scalar(
            select(func.count()).select_from(MentoringRequest).where(
                MentoringRequest.mentor_id == target.user_id
            )
        ) or 0
        active_rel = db.scalar(
            select(func.count())
            .select_from(MentoringRelationship)
            .join(MentoringRequest)
            .where(
                MentoringRequest.mentor_id == target.user_id,
                MentoringRelationship.status.in_(OPEN),
            )
        ) or 0
        completed_rel = db.scalar(
            select(func.count())
            .select_from(MentoringRelationship)
            .join(MentoringRequest)
            .where(
                MentoringRequest.mentor_id == target.user_id,
                MentoringRelationship.status == RelationshipStatus.COMPLETED,
            )
        ) or 0
    else:
        req_count = active_rel = completed_rel = 0

    resp["stats"] = {
        "requests_count": req_count,
        "active_relationships": active_rel,
        "completed_relationships": completed_rel,
    }
    return resp


# ---------------- profile media uploads (avatar + resume PDF) ----------------
ALLOWED_AVATAR_TYPES = {
    "image/png": b"\x89PNG\r\n\x1a\n",
    "image/jpeg": b"\xff\xd8\xff",
    "image/webp": b"RIFF",
}
MAX_AVATAR_BYTES = 2 * 1024 * 1024
MAX_RESUME_BYTES = 5 * 1024 * 1024


def _safe_filename(raw: str | None, fallback: str) -> str:
    name = PurePath(raw or fallback).name.replace('"', "").strip()
    return name[:200] or fallback


@integration_router.post("/profile/avatar")
async def upload_avatar(
    user: CurrentUser,
    db: Database,
    file: UploadFile = File(...),
) -> UserResponse:
    content = await file.read(MAX_AVATAR_BYTES + 1)
    if len(content) > MAX_AVATAR_BYTES:
        raise HTTPException(413, "Profile picture must be 2 MB or smaller")
    ctype = (file.content_type or "").lower()
    if ctype == "image/jpg":
        ctype = "image/jpeg"
    magic = ALLOWED_AVATAR_TYPES.get(ctype)
    if not magic or not content.startswith(magic):
        raise HTTPException(422, "Upload a valid PNG, JPEG, or WEBP image")

    db.execute(
        delete(UploadedFile).where(
            UploadedFile.user_id == user.user_id, UploadedFile.kind == "AVATAR"
        )
    )
    record = UploadedFile(
        user_id=user.user_id,
        kind="AVATAR",
        filename=_safe_filename(file.filename, "avatar.png"),
        content_type=ctype,
        size_bytes=len(content),
        data=content,
    )
    db.add(record)
    db.flush()
    user.avatar_url = f"/api/v1/files/{record.file_id}"
    db.commit()
    return get_user_response(user, db)


@integration_router.delete("/profile/avatar")
def delete_avatar(user: CurrentUser, db: Database) -> UserResponse:
    db.execute(
        delete(UploadedFile).where(
            UploadedFile.user_id == user.user_id, UploadedFile.kind == "AVATAR"
        )
    )
    user.avatar_url = None
    db.commit()
    return get_user_response(user, db)


@integration_router.post("/profile/resume")
async def upload_resume(
    user: Participant,
    db: Database,
    file: UploadFile = File(...),
) -> dict[str, Any]:
    content = await file.read(MAX_RESUME_BYTES + 1)
    if len(content) > MAX_RESUME_BYTES:
        raise HTTPException(413, "Resume PDF must be 5 MB or smaller")
    if not content.startswith(b"%PDF-"):
        raise HTTPException(422, "Please upload a valid PDF resume")

    profile = find_profile(db, user)
    if profile is None:
        raise HTTPException(404, "Profile not found")

    safe_name = _safe_filename(file.filename, "resume.pdf")
    db.execute(
        delete(UploadedFile).where(
            UploadedFile.user_id == user.user_id, UploadedFile.kind == "RESUME"
        )
    )
    record = UploadedFile(
        user_id=user.user_id,
        kind="RESUME",
        filename=safe_name,
        content_type="application/pdf",
        size_bytes=len(content),
        data=content,
    )
    db.add(record)
    db.flush()
    profile.resume_url = f"/api/v1/files/{record.file_id}"
    profile.resume_filename = safe_name
    db.commit()
    return _json(profile_response(user, profile))


@integration_router.post("/support/attachments")
async def upload_support_attachment(
    user: CurrentUser,
    db: Database,
    file: UploadFile = File(...),
) -> dict[str, str]:
    content = await file.read(MAX_RESUME_BYTES + 1)
    if len(content) > MAX_RESUME_BYTES:
        raise HTTPException(413, "Attachment must be 5 MB or smaller")
    ctype = (file.content_type or "").lower()
    if ctype == "image/jpg":
        ctype = "image/jpeg"
    allowed = {**ALLOWED_AVATAR_TYPES, "application/pdf": b"%PDF-"}
    magic = allowed.get(ctype)
    if not magic or not content.startswith(magic):
        raise HTTPException(422, "Upload a valid PNG, JPEG, WEBP image or PDF file")

    safe_name = _safe_filename(file.filename, "attachment.pdf" if ctype == "application/pdf" else "screenshot.png")
    record = UploadedFile(
        user_id=user.user_id,
        kind="SUPPORT",
        filename=safe_name,
        content_type=ctype,
        size_bytes=len(content),
        data=content,
    )
    db.add(record)
    db.commit()
    return {"url": f"/api/v1/files/{record.file_id}", "filename": safe_name}


@integration_router.delete("/profile/resume")
def delete_resume(user: Participant, db: Database) -> dict[str, Any]:
    profile = find_profile(db, user)
    if profile is None:
        raise HTTPException(404, "Profile not found")
    db.execute(
        delete(UploadedFile).where(
            UploadedFile.user_id == user.user_id, UploadedFile.kind == "RESUME"
        )
    )
    profile.resume_url = None
    profile.resume_filename = None
    db.commit()
    return _json(profile_response(user, profile))


def _optional_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db: Database,
    settings: AuthSettings,
) -> User | None:
    if credentials is None:
        return None
    try:
        subject, session_id = decode_access_token(credentials.credentials, settings)
    except (jwt.InvalidTokenError, ValueError):
        raise unauthorized() from None
    row = db.execute(
        select(AuthSession, User)
        .join(User, User.user_id == AuthSession.user_id)
        .where(
            AuthSession.session_id == session_id,
            AuthSession.expires_at > datetime.now(UTC),
        )
    ).one_or_none()
    if row is None or str(row.User.user_id) != subject:
        raise unauthorized()
    if not row.User.is_active:
        raise HTTPException(403, "Your account has been deactivated")
    return row.User


@integration_router.get("/files/{file_id}")
def read_uploaded_file(
    file_id: int,
    db: Database,
    viewer: Annotated[User | None, Depends(_optional_user)],
) -> Response:
    record = db.get(UploadedFile, file_id)
    if record is None:
        raise HTTPException(404, "File not found")

    if record.kind == "AVATAR":
        return Response(
            content=record.data,
            media_type=record.content_type,
            headers={"Cache-Control": "public, max-age=3600"},
        )

    if viewer is None:
        raise unauthorized("Authentication required")

    allowed = viewer.user_id == record.user_id or viewer.role == UserRole.ADMIN
    if record.kind == "SUPPORT":
        if not allowed:
            file_url = f"/api/v1/files/{record.file_id}"
            allowed = (
                db.scalar(
                    select(SupportQuery.query_id)
                    .outerjoin(SupportQueryMessage, SupportQueryMessage.query_id == SupportQuery.query_id)
                    .where(
                        SupportQuery.user_id == viewer.user_id,
                        or_(SupportQuery.attachment_url == file_url, SupportQueryMessage.attachment_url == file_url),
                    )
                    .limit(1)
                )
                is not None
            )
    elif not allowed and viewer.role == UserRole.STUDENT:
        allowed = (
            db.scalar(
                select(MentorProfile.profile_id)
                .join(User, User.user_id == MentorProfile.user_id)
                .where(
                    MentorProfile.user_id == record.user_id,
                    User.is_active.is_(True),
                    MentorProfile.verification_status == MentorVerification.VERIFIED,
                )
            )
            is not None
        )
    if not allowed and viewer.role == UserRole.MENTOR:
        allowed = (
            db.scalar(
                select(MentoringRequest.request_id).where(
                    MentoringRequest.student_id == record.user_id,
                    MentoringRequest.mentor_id == viewer.user_id,
                ).limit(1)
            )
            is not None
        )
    if not allowed:
        raise HTTPException(403, "You do not have permission to view this file")

    return Response(
        content=record.data,
        media_type=record.content_type,
        headers={"Content-Disposition": f'inline; filename="{record.filename}"'},
    )


# ---------------- platform experiences (public testimonials >= 3.0) ----------------
class ExperienceWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rating: float = Field(ge=1.0, le=5.0)
    comment: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=10, max_length=1000)
    ]

    @field_validator("rating")
    @classmethod
    def validate_half_step(cls, value: float) -> float:
        rounded = round(value * 2) / 2
        if abs(value - rounded) > 1e-6:
            raise ValueError("Rating must be in 0.5 increments between 1.0 and 5.0")
        return rounded


def _experience_dict(exp: PlatformExperience) -> dict[str, Any]:
    rating_val = float(exp.rating)
    return {
        "id": exp.experience_id,
        "user_id": exp.user_id,
        "author_name": exp.author.name,
        "author_role": exp.author.role,
        "rating": rating_val,
        "comment": exp.comment,
        "is_published": rating_val >= 3.0,
        "created_at": exp.created_at.isoformat(),
        "updated_at": exp.updated_at.isoformat(),
    }


@integration_router.get("/public/experiences")
def list_public_experiences(
    db: Database, limit: Annotated[int, Query(ge=1, le=50)] = 20
) -> list[dict[str, Any]]:
    """Return platform experiences with rating >= 3.0 for display on the landing page."""
    rows = db.scalars(
        select(PlatformExperience)
        .join(User, User.user_id == PlatformExperience.user_id)
        .options(selectinload(PlatformExperience.author))
        .where(PlatformExperience.rating >= 3.0, User.is_active.is_(True))
        .order_by(PlatformExperience.updated_at.desc(), PlatformExperience.experience_id.desc())
        .limit(limit)
    )
    return [_experience_dict(row) for row in rows]


@integration_router.get("/experiences/me")
def my_experience(user: Participant, db: Database) -> dict[str, Any] | None:
    """Return the signed-in student or mentor's own platform experience, if any."""
    exp = db.scalar(
        select(PlatformExperience)
        .options(selectinload(PlatformExperience.author))
        .where(PlatformExperience.user_id == user.user_id)
    )
    return _experience_dict(exp) if exp is not None else None


@integration_router.post("/experiences", status_code=201)
def save_experience(
    data: ExperienceWrite, user: Participant, db: Database
) -> dict[str, Any]:
    """Create or update the signed-in student or mentor's platform experience."""
    exp = db.scalar(
        select(PlatformExperience)
        .options(selectinload(PlatformExperience.author))
        .where(PlatformExperience.user_id == user.user_id)
    )
    if exp is None:
        exp = PlatformExperience(
            user_id=user.user_id,
            rating=data.rating,
            comment=data.comment,
        )
        db.add(exp)
    else:
        exp.rating = data.rating
        exp.comment = data.comment
    db.commit()
    db.refresh(exp)
    _ = exp.author
    return _experience_dict(exp)


# ---------------- admin experience moderation ----------------
@integration_router.get("/admin/experiences")
def admin_list_experiences(_: Admin, db: Database) -> list[dict[str, Any]]:
    """List all platform experiences (both published and low-rated internal feedback)."""
    rows = db.scalars(
        select(PlatformExperience)
        .options(selectinload(PlatformExperience.author))
        .order_by(PlatformExperience.updated_at.desc(), PlatformExperience.experience_id.desc())
    )
    return [_experience_dict(row) for row in rows]


@integration_router.delete(
    "/admin/experiences/{experience_id}",
    responses={404: {"model": ErrorResponse, "description": "Experience not found"}},
)
def admin_delete_experience(experience_id: int, _: Admin, db: Database) -> dict[str, bool]:
    row = db.get(PlatformExperience, experience_id)
    if row is None:
        raise HTTPException(404, "Experience not found")
    db.delete(row)
    db.commit()
    return {"ok": True}


# ---------------- non-blocking CSV / JSON exports ----------------
def _csv_response(filename: str, headers: list[str], rows: list[list[Any]]) -> StreamingResponse:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@integration_router.get("/admin/exports/{kind}")
def admin_export(
    kind: Literal["users", "requests", "relationships", "queries"],
    _: Admin,
    db: Database,
) -> StreamingResponse:
    """Download redacted CSV summaries without exposing private message or goal content."""
    if kind == "users":
        rows = [
            [u.user_id, u.name, u.email, u.role, u.is_active, bool(getattr(u, "email_verified", False)), u.created_at.isoformat()]
            for u in db.scalars(select(User).order_by(User.user_id))
        ]
        return _csv_response(
            "rockstarz-users.csv",
            ["id", "name", "email", "role", "is_active", "email_verified", "created_at"],
            rows,
        )
    if kind == "requests":
        rows = [
            [r.request_id, r.student.name, r.mentor.name, r.area.name, r.type, r.status, r.created_at.isoformat()]
            for r in db.scalars(request_query().order_by(MentoringRequest.created_at.desc()))
        ]
        return _csv_response(
            "rockstarz-requests-redacted.csv",
            ["id", "student", "mentor", "area", "type", "status", "created_at"],
            rows,
        )
    if kind == "relationships":
        rels = [relationship_response(r) for r in db.scalars(relationship_query())]
        rows = [
            [v.id, v.student.name, v.mentor.name, v.area, v.type, v.status, v.progress, len(v.goals), len(v.activities)]
            for v in rels
        ]
        return _csv_response(
            "rockstarz-relationships-summary.csv",
            ["id", "student", "mentor", "area", "type", "status", "progress_pct", "goals_total", "activities_count"],
            rows,
        )
    qrows = [
        [q.query_id, q.author.name, q.author.role, q.category, q.subject, q.status, q.created_at.isoformat()]
        for q in db.scalars(select(SupportQuery).options(selectinload(SupportQuery.author)).order_by(SupportQuery.created_at.desc()))
    ]
    return _csv_response(
        "rockstarz-support-queries.csv",
        ["id", "user", "role", "category", "subject", "status", "created_at"],
        qrows,
    )


@integration_router.get("/exports/mentoring")
def export_my_mentoring(user: Participant, db: Database) -> StreamingResponse:
    """Export the signed-in student or mentor's own mentoring goals, activities, and ratings."""
    rels = [relationship_response(r) for r in db.scalars(relationship_query().where(request_owner(user)))]
    rows: list[list[Any]] = []
    for rel in rels:
        partner = rel.mentor.name if user.role == UserRole.STUDENT else rel.student.name
        for g in rel.goals:
            rows.append([rel.id, partner, rel.area, "GOAL", g.status, g.title, str(g.target_date or ""), g.created_at.isoformat()])
        for a in rel.activities:
            rows.append([rel.id, partner, rel.area, a.activity_type, "LOGGED", a.notes, str(a.activity_date), a.created_at.isoformat()])
        if not rel.goals and not rel.activities:
            rows.append([rel.id, partner, rel.area, "RELATIONSHIP", rel.status, f"Progress {rel.progress}%", "", rel.started_at.isoformat()])
    return _csv_response(
        "rockstarz-my-mentoring.csv",
        ["relationship_id", "partner", "area", "item_type", "status", "details", "target_or_activity_date", "created_at"],
        rows,
    )
