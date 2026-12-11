from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe
from typing import Annotated

import jwt
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Query,
    Request,
    Response,
)
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import Settings
from app.db import get_session
from app.mailer import queue_email
from app.models import (
    AuthSession,
    MentorProfile,
    MentorVerification,
    StudentProfile,
    User,
    UserRole,
)
from app.schemas import (
    AdminCreateRequest,
    EmailVerifyRequest,
    ErrorResponse,
    ForgotPasswordRequest,
    LoginRequest,
    PublicSendVerificationRequest,
    PublicVerifyEmailRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserResponse,
)
from app.security import (
    decode_access_token,
    generate_verification_code,
    hash_password,
    hash_secret_token,
    issue_access_token,
    verify_password,
    verify_secret_token,
)

auth_router = APIRouter(prefix="/auth", tags=["Authentication"])
admin_router = APIRouter(prefix="/admin", tags=["Administration"])
bearer = HTTPBearer(auto_error=False)
Database = Annotated[Session, Depends(get_session)]


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


AuthSettings = Annotated[Settings, Depends(get_settings)]


def unauthorized(detail: str = "Invalid or expired access token") -> HTTPException:
    return HTTPException(
        status_code=401, detail=detail, headers={"WWW-Authenticate": "Bearer"}
    )


def get_active_session(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db: Database,
    settings: AuthSettings,
) -> tuple[AuthSession, User]:
    if credentials is None:
        raise unauthorized("Authentication required")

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
        raise HTTPException(status_code=403, detail="Your account has been deactivated")
    return row.AuthSession, row.User


ActiveSession = Annotated[tuple[AuthSession, User], Depends(get_active_session)]


def get_current_user(active_session: ActiveSession) -> User:
    return active_session[1]


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*allowed_roles: UserRole) -> Callable[[User], User]:
    def check_role(user: CurrentUser) -> User:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=403, detail="You do not have permission for this action"
            )
        return user

    return check_role


def user_response(
    user: User, verification_status: MentorVerification | None
) -> UserResponse:
    return UserResponse(
        id=user.user_id,
        name=user.name,
        email=user.email,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
        staff_type=user.staff_type,
        avatar_url=getattr(user, "avatar_url", None),
        verification_status=verification_status,
        email_verified=bool(getattr(user, "email_verified", False)),
        settings=user.settings or {},
    )


def get_user_response(user: User, db: Session) -> UserResponse:
    verification_status = None
    if user.role == UserRole.MENTOR:
        verification_status = db.scalar(
            select(MentorProfile.verification_status).where(
                MentorProfile.user_id == user.user_id
            )
        )
    return user_response(user, verification_status)


def _issue_verification_code(
    user: User, settings: Settings, background_tasks: BackgroundTasks
) -> None:
    code = generate_verification_code()
    user.email_verification_code_hash = hash_secret_token(code)
    user.email_verification_expires_at = datetime.now(UTC) + timedelta(minutes=30)
    queue_email(
        background_tasks,
        settings=settings,
        to_email=user.email,
        subject="Verify your Rock Starz email address",
        recipient_name=user.name,
        badge="Email Verification",
        heading="Verify your email address",
        body_text=(
            "Enter the verification code below on the Rock Starz verification screen "
            "or inside Settings -> Email Verification to activate your account."
        ),
        highlight_label="6-Digit Verification Code",
        highlight_value=code,
        highlight_hint="This code expires in 30 minutes.",
        cta_label="Open Rock Starz Portal",
        cta_url=f"{settings.frontend_url.rstrip('/')}/login",
    )


@auth_router.post(
    "/register",
    status_code=201,
    responses={
        403: {
            "model": ErrorResponse,
            "description": "Administrative accounts cannot self-register",
        },
        409: {
            "model": ErrorResponse,
            "description": "Email or roll number already registered",
        },
    },
)
def register(
    data: RegisterRequest,
    db: Database,
    settings: AuthSettings,
    background_tasks: BackgroundTasks,
) -> TokenResponse:
    """Create a student or mentor account and sign in."""
    if data.role == UserRole.ADMIN:
        raise HTTPException(
            status_code=403, detail="Only student and mentor accounts can self-register"
        )

    if (
        db.scalar(select(User.user_id).where(func.lower(User.email) == data.email))
        is not None
    ):
        raise HTTPException(
            status_code=409, detail="An account with this email already exists"
        )

    user = User(
        name=data.name,
        email=data.email,
        password_hash=hash_password(data.password.get_secret_value()),
        role=data.role,
    )
    _issue_verification_code(user, settings, background_tasks)
    db.add(user)
    try:
        db.flush()
        if data.role == UserRole.STUDENT:
            db.add(
                StudentProfile(
                    user_id=user.user_id,
                    roll_number=data.roll_number,
                    career_objective=data.career_objective,
                )
            )
        else:
            db.add(
                MentorProfile(
                    user_id=user.user_id,
                    mentor_type=data.mentor_type,
                    is_accepting=True,
                )
            )
        access_token = issue_access_token(db, user, settings)
        account = get_user_response(user, db)
        db.commit()
    except IntegrityError as error:
        db.rollback()
        constraint = error.orig.diag.constraint_name
        if constraint == "uq_users_email":
            raise HTTPException(
                status_code=409, detail="An account with this email already exists"
            ) from None
        if constraint == "uq_student_profiles_roll":
            raise HTTPException(
                status_code=409, detail="This roll number is already registered"
            ) from None
        raise
    return TokenResponse(access_token=access_token, user=account)


@auth_router.post(
    "/login",
    responses={
        401: {"model": ErrorResponse, "description": "Incorrect email or password"},
        403: {"model": ErrorResponse, "description": "Account deactivated"},
    },
)
def login(data: LoginRequest, db: Database, settings: AuthSettings) -> TokenResponse:
    """Sign in with a JSON email and password."""
    user = db.scalar(select(User).where(func.lower(User.email) == data.email))
    stored_hash = user.password_hash if user else None
    if (
        not verify_password(data.password.get_secret_value(), stored_hash)
        or user is None
    ):
        raise unauthorized("Incorrect email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Your account has been deactivated")
    if (
        settings.email_verification_required
        and user.role != UserRole.ADMIN
        and not getattr(user, "email_verified", False)
    ):
        raise HTTPException(
            status_code=403,
            detail="Please verify your email address before logging in",
        )
    token = issue_access_token(db, user, settings)
    account = get_user_response(user, db)
    db.commit()
    return TokenResponse(access_token=token, user=account)


@auth_router.post("/send-verification")
def send_verification(
    user: CurrentUser,
    db: Database,
    settings: AuthSettings,
    background_tasks: BackgroundTasks,
) -> dict[str, bool]:
    """Send a fresh 6-digit email verification code to the signed-in user."""
    if user.email_verified:
        return {"ok": True, "already_verified": True}
    _issue_verification_code(user, settings, background_tasks)
    db.commit()
    return {"ok": True, "already_verified": False}


@auth_router.post(
    "/verify-email",
    responses={400: {"model": ErrorResponse, "description": "Invalid or expired code"}},
)
def verify_email(
    data: EmailVerifyRequest, user: CurrentUser, db: Database
) -> UserResponse:
    """Verify the signed-in user's email address with their 6-digit code."""
    if user.email_verified:
        return get_user_response(user, db)
    now = datetime.now(UTC)
    if (
        user.email_verification_expires_at is None
        or user.email_verification_expires_at <= now
        or not verify_secret_token(data.code, user.email_verification_code_hash)
    ):
        raise HTTPException(status_code=400, detail="Verification code is invalid or expired")
    user.email_verified = True
    user.email_verification_code_hash = None
    user.email_verification_expires_at = None
    db.commit()
    return get_user_response(user, db)


@auth_router.post("/request-verification-code")
def request_verification_code(
    data: PublicSendVerificationRequest,
    db: Database,
    settings: AuthSettings,
    background_tasks: BackgroundTasks,
) -> dict[str, bool]:
    """Send a fresh verification OTP to an unverified account by email."""
    user = db.scalar(select(User).where(func.lower(User.email) == data.email))
    if user is not None and user.is_active and not user.email_verified:
        _issue_verification_code(user, settings, background_tasks)
        db.commit()
    return {"ok": True}


@auth_router.post(
    "/verify-email-code",
    responses={
        400: {"model": ErrorResponse, "description": "Invalid or expired code"},
        403: {"model": ErrorResponse, "description": "Account deactivated"},
    },
)
def verify_email_code(
    data: PublicVerifyEmailRequest,
    db: Database,
    settings: AuthSettings,
) -> TokenResponse:
    """Verify an account's email address with its OTP code and issue a session token."""
    user = db.scalar(select(User).where(func.lower(User.email) == data.email))
    now = datetime.now(UTC)
    if (
        user is None
        or user.email_verification_expires_at is None
        or user.email_verification_expires_at <= now
        or not verify_secret_token(data.code, user.email_verification_code_hash)
    ):
        raise HTTPException(status_code=400, detail="Verification code is invalid or expired")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Your account has been deactivated")
    user.email_verified = True
    user.email_verification_code_hash = None
    user.email_verification_expires_at = None
    token = issue_access_token(db, user, settings)
    account = get_user_response(user, db)
    db.commit()
    return TokenResponse(access_token=token, user=account)


@auth_router.post("/forgot-password")
def forgot_password(
    data: ForgotPasswordRequest,
    db: Database,
    settings: AuthSettings,
    background_tasks: BackgroundTasks,
) -> dict[str, bool]:
    """Initiate password recovery by emailing a time-limited reset link."""
    user = db.scalar(select(User).where(func.lower(User.email) == data.email))
    if user is not None and user.is_active:
        raw_token = token_urlsafe(32)
        user.password_reset_token_hash = hash_secret_token(raw_token)
        user.password_reset_expires_at = datetime.now(UTC) + timedelta(minutes=30)
        db.commit()
        reset_link = f"{settings.frontend_url.rstrip('/')}/reset-password?token={raw_token}"
        queue_email(
            background_tasks,
            settings=settings,
            to_email=user.email,
            subject="Reset your Rock Starz password",
            recipient_name=user.name,
            badge="Password Reset",
            heading="Reset your password",
            body_text=(
                "We received a request to reset your Rock Starz password. "
                "Click the button below to choose a new password (valid for 30 minutes). "
                "If you did not request this, you can safely ignore this email."
            ),
            cta_label="Reset Password",
            cta_url=reset_link,
        )
    return {"ok": True}


@auth_router.post(
    "/reset-password",
    responses={400: {"model": ErrorResponse, "description": "Invalid or expired token"}},
)
def reset_password(data: ResetPasswordRequest, db: Database) -> dict[str, bool]:
    """Reset a user's password using a valid reset token and revoke old sessions."""
    now = datetime.now(UTC)
    token_hash = hash_secret_token(data.token)
    user = db.scalar(
        select(User).where(
            User.password_reset_token_hash == token_hash,
            User.password_reset_expires_at > now,
        )
    )
    if user is None:
        raise HTTPException(status_code=400, detail="Reset token is invalid or expired")
    user.password_hash = hash_password(data.new_password)
    user.password_reset_token_hash = None
    user.password_reset_expires_at = None
    db.execute(delete(AuthSession).where(AuthSession.user_id == user.user_id))
    db.commit()
    return {"ok": True}


@auth_router.get(
    "/me",
    responses={
        401: {
            "model": ErrorResponse,
            "description": "Missing, expired or revoked token",
        },
        403: {"model": ErrorResponse, "description": "Account deactivated"},
    },
)
def me(user: CurrentUser, db: Database) -> UserResponse:
    return get_user_response(user, db)


@auth_router.post(
    "/logout",
    status_code=204,
    responses={
        401: {
            "model": ErrorResponse,
            "description": "Missing, expired or revoked token",
        },
        403: {"model": ErrorResponse, "description": "Account deactivated"},
    },
)
def logout(active_session: ActiveSession, db: Database) -> Response:
    """Revoke the session associated with this bearer token."""
    session, _ = active_session
    db.delete(session)
    db.commit()
    return Response(status_code=204)


@admin_router.get(
    "/users",
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
    responses={
        401: {
            "model": ErrorResponse,
            "description": "Missing, expired or revoked token",
        },
        403: {"model": ErrorResponse, "description": "Administrator access required"},
    },
)
def list_users(
    db: Database,
    role: UserRole | None = None,
    q: Annotated[str | None, Query(max_length=320)] = None,
    is_active: bool | None = None,
) -> list[UserResponse]:
    """List accounts for the administrator's user-management screen."""
    query = select(User, MentorProfile.verification_status).outerjoin(
        MentorProfile, User.user_id == MentorProfile.user_id
    )
    if role is not None:
        query = query.where(User.role == role)
    if is_active is not None:
        query = query.where(User.is_active.is_(is_active))
    if q:
        query = query.where(
            or_(
                User.name.icontains(q, autoescape=True),
                User.email.icontains(q, autoescape=True),
            )
        )
    return [
        user_response(user, verification_status)
        for user, verification_status in db.execute(query.order_by(User.user_id))
    ]


@admin_router.post(
    "/users",
    status_code=201,
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
    responses={
        401: {
            "model": ErrorResponse,
            "description": "Missing, expired or revoked token",
        },
        403: {"model": ErrorResponse, "description": "Administrator access required"},
        409: {"model": ErrorResponse, "description": "Email already registered"},
    },
)
def create_admin_user(
    data: AdminCreateRequest,
    db: Database,
    settings: AuthSettings,
    background_tasks: BackgroundTasks,
    acting_admin: CurrentUser,
) -> UserResponse:
    """Create a new administrator / staff account from the admin portal."""
    if db.scalar(select(User.user_id).where(func.lower(User.email) == data.email)) is not None:
        raise HTTPException(
            status_code=409, detail="An account with this email already exists"
        )

    new_admin = User(
        name=data.name,
        email=data.email,
        password_hash=hash_password(data.password.get_secret_value()),
        role=UserRole.ADMIN,
        staff_type=data.staff_type,
        email_verified=True,
        is_active=True,
    )
    db.add(new_admin)
    try:
        db.flush()
        response = user_response(new_admin, None)
        db.commit()
    except IntegrityError as error:
        db.rollback()
        if error.orig.diag.constraint_name == "uq_users_email":
            raise HTTPException(
                status_code=409, detail="An account with this email already exists"
            ) from None
        raise

    queue_email(
        background_tasks,
        settings=settings,
        to_email=new_admin.email,
        subject="Your Rock Starz Administrator Account",
        recipient_name=new_admin.name,
        badge="Admin Access",
        heading="Welcome to the Rock Starz Programme Team",
        body_text=(
            f"{acting_admin.name} added you as an administrator "
            f"({new_admin.staff_type.replace('_', ' ').title()}) on Rock Starz. "
            "Sign in with your email and temporary password, then change your password in Settings."
        ),
        cta_label="Sign In to Admin Portal",
        cta_url=f"{settings.frontend_url.rstrip('/')}/login",
    )
    return response
