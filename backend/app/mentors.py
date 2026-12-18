from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints
from sqlalchemy import Select, and_, func, literal, or_, select
from sqlalchemy.orm import Session, selectinload

from app.ai_features import score_mentors_intelligent
from app.auth import Database, require_roles
from app.mentoring_capacity import occupied_mentees
from app.models import (
    Feedback,
    GuidanceArea,
    MentoringRelationship,
    MentoringRequest,
    MentorProfile,
    MentorVerification,
    StudentProfile,
    StudentShortlist,
    User,
    UserRole,
    mentor_guidance_areas,
    student_guidance_areas,
)
from app.profile_schemas import MentorProfileData, ProfileLink
from app.schemas import ErrorResponse

mentor_router = APIRouter(tags=["Mentor discovery"])
student_mentor_router = APIRouter(
    prefix="/mentors",
    tags=["Mentor discovery"],
    responses={
        401: {"model": ErrorResponse, "description": "Authentication required"},
        403: {"model": ErrorResponse, "description": "Student account required"},
    },
)
verification_router = APIRouter(
    prefix="/admin",
    tags=["Mentor verification"],
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
    responses={
        401: {"model": ErrorResponse, "description": "Authentication required"},
        403: {"model": ErrorResponse, "description": "Administrator access required"},
    },
)
Student = Annotated[User, Depends(require_roles(UserRole.STUDENT))]
MentorId = Annotated[int, Path(gt=0, le=2147483647)]
MENTOR_LOAD = (
    occupied_mentees(MentorProfile.user_id)
    .correlate(MentorProfile)
    .scalar_subquery()
    .label("active_mentees")
)
MENTOR_AVG_RATING = (
    select(func.round(func.avg(Feedback.rating), 1))
    .select_from(Feedback)
    .join(
        MentoringRelationship,
        Feedback.relationship_id == MentoringRelationship.relationship_id,
    )
    .join(
        MentoringRequest,
        MentoringRelationship.request_id == MentoringRequest.request_id,
    )
    .where(
        MentoringRequest.mentor_id == MentorProfile.user_id,
        Feedback.given_by != MentorProfile.user_id,
    )
    .correlate(MentorProfile)
    .scalar_subquery()
    .label("average_rating")
)
MENTOR_RATING_COUNT = (
    select(func.count(Feedback.feedback_id))
    .select_from(Feedback)
    .join(
        MentoringRelationship,
        Feedback.relationship_id == MentoringRelationship.relationship_id,
    )
    .join(
        MentoringRequest,
        MentoringRelationship.request_id == MentoringRequest.request_id,
    )
    .where(
        MentoringRequest.mentor_id == MentorProfile.user_id,
        Feedback.given_by != MentorProfile.user_id,
    )
    .correlate(MentorProfile)
    .scalar_subquery()
    .label("rating_count")
)
FilterText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)]


class MentorFilters(BaseModel):
    model_config = ConfigDict(extra="forbid")

    q: FilterText | None = None
    area_id: int | None = Field(default=None, gt=0, le=2147483647)
    industry: FilterText | None = None
    mentor_type: FilterText | None = None
    availability: Literal["all", "available", "unavailable"] = "all"
    mode: Literal["Online", "Chat", "Calls"] | None = None
    min_rating: float = Field(default=0.0, ge=0.0, le=5.0)
    min_experience: int = Field(default=0, ge=0, le=60)
    sort: Literal["relevance", "experience", "rating"] = "relevance"
    match_mode: Literal["skill", "intelligent"] = "skill"
    limit: int = Field(default=50, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=2147483647)


class MentorResponse(BaseModel):
    id: int
    name: str
    mentor_type: str
    industry: str
    current_role: str
    organisation: str
    experience_years: int
    bio: str
    skills: list[str]
    past_roles: list[str]
    education: str
    avatar_url: str | None = None
    resume_url: str | None = None
    resume_filename: str | None = None
    links: list[ProfileLink] = Field(default_factory=list)
    preferred_modes: list[str] = Field(default_factory=list)
    availability_slots: list[dict] = Field(default_factory=list)
    area_ids: list[int]
    areas: list[str]
    max_mentees: int
    active_mentees: int
    is_accepting: bool
    verification_status: MentorVerification
    available: bool
    average_rating: float | None = None
    rating_count: int = 0
    match: int | None = Field(ge=0, le=100)
    match_reason: str | None = None


class MentorVerificationResponse(MentorResponse):
    email: str
    registered_at: datetime


class VerificationDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approve: StrictBool


class VerificationResult(BaseModel):
    ok: Literal[True] = True


def student_area_ids(db: Session, student_id: int) -> list[int]:
    return list(
        db.scalars(
            select(student_guidance_areas.c.area_id)
            .join(StudentProfile)
            .join(GuidanceArea)
            .where(StudentProfile.user_id == student_id, GuidanceArea.is_active)
        )
    )


def mentor_query(area_ids: list[int]) -> Select:
    if area_ids:
        matched = (
            select(func.count())
            .select_from(mentor_guidance_areas)
            .where(
                mentor_guidance_areas.c.mentor_profile_id == MentorProfile.profile_id,
                mentor_guidance_areas.c.area_id.in_(area_ids),
            )
            .correlate(MentorProfile)
            .scalar_subquery()
        )
    else:
        matched = literal(0)
    return (
        select(
            MentorProfile,
            User.name,
            matched.label("matched_areas"),
            MENTOR_LOAD,
            MENTOR_AVG_RATING,
            MENTOR_RATING_COUNT,
        )
        .join(User, User.user_id == MentorProfile.user_id)
        .where(
            User.role == UserRole.MENTOR,
            User.is_active,
            MentorProfile.verification_status == MentorVerification.VERIFIED,
        )
        .options(
            selectinload(MentorProfile.guidance_areas.and_(GuidanceArea.is_active)),
            selectinload(MentorProfile.user),
        )
    )


def apply_filters(query: Select, filters: MentorFilters) -> Select:
    if filters.q:
        query = query.where(
            or_(
                User.name.icontains(filters.q, autoescape=True),
                MentorProfile.current_role.icontains(filters.q, autoescape=True),
                MentorProfile.organisation.icontains(filters.q, autoescape=True),
                func.array_to_string(MentorProfile.skills, " ").icontains(
                    filters.q, autoescape=True
                ),
            )
        )
    if filters.area_id is not None:
        query = query.where(
            MentorProfile.guidance_areas.any(
                and_(GuidanceArea.area_id == filters.area_id, GuidanceArea.is_active)
            )
        )
    if filters.industry:
        query = query.where(
            func.lower(MentorProfile.industry) == filters.industry.lower()
        )
    if filters.mentor_type:
        query = query.where(
            func.lower(MentorProfile.mentor_type) == filters.mentor_type.lower()
        )
    available = and_(
        MentorProfile.is_accepting, MENTOR_LOAD < MentorProfile.max_mentees
    )
    if filters.availability != "all":
        query = query.where(
            available if filters.availability == "available" else ~available
        )
    if filters.min_experience:
        query = query.where(MentorProfile.experience_years >= filters.min_experience)
    if filters.mode:
        query = query.where(MentorProfile.preferred_modes.any(filters.mode))
    if filters.min_rating:
        query = query.where(func.coalesce(MENTOR_AVG_RATING, 0) >= filters.min_rating)

    if filters.sort == "relevance":
        query = query.order_by(
            available.desc(),
            query.selected_columns.matched_areas.desc(),
        )
    elif filters.sort == "rating":
        query = query.order_by(
            func.coalesce(MENTOR_AVG_RATING, 0).desc(),
            MENTOR_RATING_COUNT.desc(),
        )
    return (
        query.order_by(MentorProfile.experience_years.desc(), User.user_id)
        .offset(filters.offset)
        .limit(filters.limit)
    )


def mentor_response(
    profile: MentorProfile,
    name: str,
    *,
    matches: int = 0,
    student_area_count: int = 0,
    account_active: bool = True,
    active_mentees: int,
    average_rating: float | None = None,
    rating_count: int = 0,
) -> MentorResponse:
    fields = MentorProfileData.model_validate(profile).model_dump(
        exclude={"id", "user_id"}
    )
    areas = sorted(
        (area for area in profile.guidance_areas if area.is_active),
        key=lambda area: area.area_id,
    )
    is_available = (
        account_active
        and profile.verification_status == MentorVerification.VERIFIED
        and profile.is_accepting
        and active_mentees < profile.max_mentees
    )
    avg_val = float(average_rating) if average_rating is not None else None
    match = (
        (100 * matches + student_area_count // 2) // student_area_count
        if student_area_count
        else None
    )
    return MentorResponse(
        **fields,
        id=profile.user_id,
        name=name,
        avatar_url=getattr(getattr(profile, "user", None), "avatar_url", None),
        area_ids=[area.area_id for area in areas],
        areas=[area.name for area in areas],
        active_mentees=active_mentees,
        available=is_available,
        average_rating=avg_val,
        rating_count=int(rating_count or 0),
        match=match,
    )


def find_mentors(
    db: Session,
    filters: MentorFilters,
    preferences: list[int],
) -> list[MentorResponse]:
    rows = db.execute(apply_filters(mentor_query(preferences), filters))
    out: list[MentorResponse] = []
    for row in rows:
        profile, name, matches, load = row[:4]
        avg_rating = row[4] if len(row) >= 6 else None
        rating_cnt = row[5] if len(row) >= 6 else 0
        out.append(
            mentor_response(
                profile,
                name,
                matches=matches,
                student_area_count=len(preferences),
                active_mentees=load,
                average_rating=avg_rating,
                rating_count=rating_cnt,
            )
        )
    return out


@mentor_router.get("/public/mentors")
def list_public_mentors(
    filters: Annotated[MentorFilters, Query()], db: Database
) -> list[MentorResponse]:
    """List public profiles for active, verified mentors."""
    return find_mentors(db, filters, [])


@student_mentor_router.get("")
def list_mentors(
    filters: Annotated[MentorFilters, Query()],
    student: Student,
    db: Database,
) -> list[MentorResponse]:
    """Search, filter and rank mentors for the signed-in student."""
    preferences = student_area_ids(db, student.user_id)
    results = find_mentors(db, filters, preferences)
    if filters.match_mode == "intelligent":
        student_profile = db.scalar(
            select(StudentProfile)
            .options(selectinload(StudentProfile.guidance_areas.and_(GuidanceArea.is_active)))
            .where(StudentProfile.user_id == student.user_id)
        )
        results = score_mentors_intelligent(
            results, student_profile, preferences, filters.sort
        )
    return results


@student_mentor_router.get(
    "/{mentor_id}",
    responses={404: {"model": ErrorResponse, "description": "Mentor not found"}},
)
def get_mentor(mentor_id: MentorId, student: Student, db: Database) -> MentorResponse:
    """Get a verified mentor and their match score for the signed-in student."""
    preferences = student_area_ids(db, student.user_id)
    row = db.execute(
        mentor_query(preferences).where(User.user_id == mentor_id)
    ).one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Mentor not found")
    profile, name, matches, load = row[:4]
    avg_rating = row[4] if len(row) >= 6 else None
    rating_cnt = row[5] if len(row) >= 6 else 0
    return mentor_response(
        profile,
        name,
        matches=matches,
        student_area_count=len(preferences),
        active_mentees=load,
        average_rating=avg_rating,
        rating_count=rating_cnt,
    )


@mentor_router.get("/shortlist")
def list_shortlist(student: Student, db: Database) -> list[int]:
    """Return mentor user IDs shortlisted by the signed-in student."""
    return list(
        db.scalars(
            select(StudentShortlist.mentor_id)
            .where(StudentShortlist.student_id == student.user_id)
            .order_by(StudentShortlist.created_at.desc())
        )
    )


@mentor_router.post(
    "/shortlist/{mentor_id}",
    status_code=201,
    responses={404: {"model": ErrorResponse, "description": "Mentor not found"}},
)
def add_shortlist(mentor_id: MentorId, student: Student, db: Database) -> dict[str, bool]:
    exists = db.scalar(
        select(MentorProfile.profile_id)
        .join(User, User.user_id == MentorProfile.user_id)
        .where(
            MentorProfile.user_id == mentor_id,
            User.is_active.is_(True),
            MentorProfile.verification_status == MentorVerification.VERIFIED,
        )
    )
    if exists is None:
        raise HTTPException(status_code=404, detail="Mentor not found")
    row = db.get(StudentShortlist, (student.user_id, mentor_id))
    if row is None:
        db.add(StudentShortlist(student_id=student.user_id, mentor_id=mentor_id))
        db.commit()
    return {"ok": True}


@mentor_router.delete("/shortlist/{mentor_id}")
def remove_shortlist(
    mentor_id: MentorId, student: Student, db: Database
) -> dict[str, bool]:
    row = db.get(StudentShortlist, (student.user_id, mentor_id))
    if row is not None:
        db.delete(row)
        db.commit()
    return {"ok": True}


@verification_router.get("/mentor-verifications")
def list_mentor_verifications(db: Database) -> list[MentorVerificationResponse]:
    """List mentor profiles for the administrator's verification screen."""
    rows = db.execute(
        select(
            MentorProfile,
            User.name,
            User.email,
            User.created_at,
            User.is_active,
            MENTOR_LOAD,
        )
        .join(User, User.user_id == MentorProfile.user_id)
        .where(User.role == UserRole.MENTOR)
        .options(
            selectinload(MentorProfile.guidance_areas.and_(GuidanceArea.is_active)),
            selectinload(MentorProfile.user),
        )
        .order_by(
            (MentorProfile.verification_status == MentorVerification.PENDING).desc(),
            User.user_id,
        )
    )
    return [
        MentorVerificationResponse(
            **mentor_response(
                profile, name, account_active=is_active, active_mentees=load
            ).model_dump(),
            email=email,
            registered_at=created_at,
        )
        for profile, name, email, created_at, is_active, load in rows
    ]


@verification_router.post(
    "/mentors/{mentor_id}/verify",
    responses={404: {"model": ErrorResponse, "description": "Mentor not found"}},
)
def verify_mentor(
    mentor_id: MentorId, decision: VerificationDecision, db: Database
) -> VerificationResult:
    """Approve a mentor or revoke their visibility in discovery."""
    profile = db.scalar(
        select(MentorProfile)
        .join(User, User.user_id == MentorProfile.user_id)
        .where(User.user_id == mentor_id, User.role == UserRole.MENTOR)
        .with_for_update(of=MentorProfile)
    )
    if profile is None:
        raise HTTPException(status_code=404, detail="Mentor not found")
    profile.verification_status = (
        MentorVerification.VERIFIED if decision.approve else MentorVerification.REJECTED
    )
    db.commit()
    return VerificationResult()
