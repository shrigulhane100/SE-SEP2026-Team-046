from datetime import UTC, datetime, timedelta
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.communication import build_default_meet_url, build_google_calendar_template_url
from app.config import Settings
from app.db import get_session
from app.mailer import build_ics_invite
from app.main import create_app
from app.models import SupportQuery, SupportQueryCategory, SupportQueryStatus, User, UserRole
from app.security import generate_verification_code, hash_secret_token, verify_secret_token


@pytest.fixture
def settings():
    return Settings(
        database_url="postgresql+psycopg://localhost/rockstarz_test",
        jwt_secret="local-test-signing-key-for-communication-suite",
        auto_bootstrap=False,
        email_verification_required=False,
        mail_enabled=False,
    )


def test_verification_code_and_secret_token_hashing():
    code = generate_verification_code()
    assert len(code) == 6
    assert code.isdigit()
    hashed = hash_secret_token(code)
    assert verify_secret_token(code, hashed) is True
    assert verify_secret_token("000000" if code != "000000" else "999999", hashed) is False


def test_verify_email_endpoint_marks_user_verified(settings):
    app = create_app(settings)
    db = Mock(spec=Session)
    code = "123456"
    user = User(
        user_id=7,
        name="Student One",
        email="student1@example.com",
        role=UserRole.STUDENT,
        is_active=True,
        created_at=datetime.now(UTC),
        email_verified=False,
        email_verification_code_hash=hash_secret_token(code),
        email_verification_expires_at=datetime.now(UTC) + timedelta(minutes=15),
    )
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_session] = lambda: db

    with TestClient(app) as client:
        bad = client.post("/api/v1/auth/verify-email", json={"code": "999999"})
        assert bad.status_code == 400
        ok = client.post("/api/v1/auth/verify-email", json={"code": code})
        assert ok.status_code == 200
        assert ok.json()["email_verified"] is True
        assert user.email_verified is True


def test_ics_invite_and_google_calendar_links(settings):
    start = datetime(2026, 12, 12, 10, 0, tzinfo=UTC)
    end = datetime(2026, 12, 12, 10, 45, tzinfo=UTC)
    meet_url = build_default_meet_url(12, 4, settings)
    assert meet_url.startswith("https://meet.jit.si/rockstarz-rel12-s4-")

    gcal = build_google_calendar_template_url(
        title="Mock Interview",
        description="System design prep",
        starts_at=start,
        ends_at=end,
        location=meet_url,
        attendee_emails=["student@x.com", "mentor@x.com"],
    )
    assert "calendar.google.com/calendar/render" in gcal
    assert "student%40x.com" in gcal
    assert "mentor%40x.com" in gcal

    ics = build_ics_invite(
        uid="session-4@rockstarz.dev",
        title="Mock Interview",
        description="System design prep",
        starts_at=start,
        ends_at=end,
        organizer_email="mentor@x.com",
        attendee_emails=["student@x.com", "mentor@x.com"],
        location=meet_url,
    )
    assert "BEGIN:VCALENDAR" in ics
    assert "METHOD:REQUEST" in ics
    assert "ATTENDEE" in ics
    assert meet_url in ics


def test_support_query_rbac_and_admin_update(settings):
    app = create_app(settings)
    db = Mock(spec=Session)
    student = User(
        user_id=2,
        name="Student",
        email="s@x.com",
        role=UserRole.STUDENT,
        is_active=True,
        created_at=datetime.now(UTC),
    )
    admin = User(
        user_id=1,
        name="Admin",
        email="a@x.com",
        role=UserRole.ADMIN,
        is_active=True,
        created_at=datetime.now(UTC),
    )
    app.dependency_overrides[get_session] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: student

    with TestClient(app) as client:
        # Student cannot view all admin support queries
        assert client.get("/api/v1/admin/support/queries").status_code == 403

        # Admin can update a query
        app.dependency_overrides[get_current_user] = lambda: admin
        qrow = SupportQuery(
            query_id=5,
            user_id=2,
            category=SupportQueryCategory.BUG,
            subject="Broken button",
            description="Details of the bug on mobile",
            status=SupportQueryStatus.OPEN,
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
            author=student,
        )
        db.scalar.return_value = qrow
        res = client.patch(
            "/api/v1/admin/support/queries/5",
            json={"status": "RESOLVED", "admin_response": "Fixed in latest build."},
        )
        assert res.status_code == 200
        assert res.json()["status"] == "RESOLVED"
        assert res.json()["admin_response"] == "Fixed in latest build."

        # Student can reply with attachment on the same support thread (and reopens RESOLVED -> OPEN)
        app.dependency_overrides[get_current_user] = lambda: student

        def assign_msg_defaults():
            added = [c.args[0] for c in db.add.call_args_list if getattr(c.args[0], "__tablename__", "") == "support_query_messages"]
            if added:
                added[-1].message_id = 91
                added[-1].created_at = datetime.now(UTC)

        db.flush.side_effect = assign_msg_defaults
        db.commit.side_effect = assign_msg_defaults
        reply = client.post(
            "/api/v1/support/queries/5/messages",
            json={
                "body": "Still seeing it on mobile Chrome.",
                "attachment_url": "/api/v1/files/12",
                "attachment_label": "screenshot.png",
            },
        )
        assert reply.status_code == 201
        assert reply.json()["sender_role"] == "STUDENT"
        assert reply.json()["attachment_url"] == "/api/v1/files/12"
        assert qrow.status == SupportQueryStatus.OPEN

        # Once CLOSED, replies are rejected with 409 Conflict
        qrow.status = SupportQueryStatus.CLOSED
        closed_reply = client.post(
            "/api/v1/support/queries/5/messages",
            json={"body": "Trying to reply after closure"},
        )
        assert closed_reply.status_code == 409


def test_public_verify_email_code_and_admin_bypass_when_required():
    req_settings = Settings(
        database_url="postgresql+psycopg://localhost/rockstarz_test",
        jwt_secret="local-test-signing-key-for-communication-suite",
        auto_bootstrap=False,
        email_verification_required=True,
        mail_enabled=False,
    )
    app = create_app(req_settings)
    db = Mock(spec=Session)
    code = "654321"
    unverified_student = User(
        user_id=10,
        name="Unverified Student",
        email="unv@example.com",
        role=UserRole.STUDENT,
        is_active=True,
        created_at=datetime.now(UTC),
        email_verified=False,
        email_verification_code_hash=hash_secret_token(code),
        email_verification_expires_at=datetime.now(UTC) + timedelta(minutes=15),
    )
    db.scalar.return_value = unverified_student
    app.dependency_overrides[get_session] = lambda: db

    with TestClient(app) as client:
        # Bad code returns 400
        bad = client.post("/api/v1/auth/verify-email-code", json={"email": "unv@example.com", "code": "000000"})
        assert bad.status_code == 400
        # Good code verifies email and returns bearer token
        ok = client.post("/api/v1/auth/verify-email-code", json={"email": "unv@example.com", "code": code})
        assert ok.status_code == 200
        body = ok.json()
        assert body["token_type"] == "bearer"
        assert body["user"]["email_verified"] is True
        assert unverified_student.email_verified is True


def test_admin_can_create_other_admin_accounts(settings):
    app = create_app(settings)
    db = Mock(spec=Session)
    db.scalar.return_value = None

    def assign_defaults():
        created = db.add.call_args.args[0]
        created.user_id = 77
        created.is_active = True
        created.created_at = datetime.now(UTC)

    db.flush.side_effect = assign_defaults

    acting_admin = User(
        user_id=1,
        name="Primary Admin",
        email="primary@example.com",
        role=UserRole.ADMIN,
        staff_type="PROGRAMME_ADMIN",
        is_active=True,
        email_verified=True,
        created_at=datetime.now(UTC),
    )
    app.dependency_overrides[get_session] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: acting_admin

    with TestClient(app) as client:
        res = client.post(
            "/api/v1/admin/users",
            json={
                "name": "Placement Lead",
                "email": "placement@example.com",
                "password": "Password@123",
                "staff_type": "PLACEMENT_TEAM",
            },
        )
        assert res.status_code == 201
        data = res.json()
        assert data["role"] == "ADMIN"
        assert data["staff_type"] == "PLACEMENT_TEAM"
        assert data["email_verified"] is True
        assert data["email"] == "placement@example.com"

        # Student cannot create admins
        student = User(
            user_id=2,
            name="Student",
            email="stu@example.com",
            role=UserRole.STUDENT,
            is_active=True,
            email_verified=True,
            created_at=datetime.now(UTC),
        )
        app.dependency_overrides[get_current_user] = lambda: student
        forbidden = client.post(
            "/api/v1/admin/users",
            json={
                "name": "Unauth",
                "email": "unauth@example.com",
                "password": "Password@123",
                "staff_type": "PROGRAMME_ADMIN",
            },
        )
        assert forbidden.status_code == 403


def test_seed_bootstraps_two_default_admins():
    from app.seed import ensure_bootstrap_data

    db = Mock(spec=Session)
    db.scalar.return_value = None

    ensure_bootstrap_data(
        db,
        admin_name="Primary Admin",
        admin_email="primary_admin@example.com",
        admin_password="StrongPass#123",
        admin_staff_type="PROGRAMME_ADMIN",
        secondary_admin_name="Programme Coordinator",
        secondary_admin_email="coord_admin@example.com",
        secondary_admin_password="StrongPass#456",
        secondary_admin_staff_type="PROGRAMME_COORDINATOR",
    )
    created_users = [c.args[0] for c in db.add.call_args_list if isinstance(c.args[0], User)]
    assert [(u.email, u.role, u.staff_type, u.email_verified) for u in created_users] == [
        ("primary_admin@example.com", UserRole.ADMIN, "PROGRAMME_ADMIN", True),
        ("coord_admin@example.com", UserRole.ADMIN, "PROGRAMME_COORDINATOR", True),
    ]


def test_sessions_ordered_closest_upcoming_then_recent_past_and_reminders_trigger():
    from app.models import MentoringRelationship, MentoringRequest, MentoringSession, SessionMode, SessionStatus

    now = datetime.now(UTC)
    student = User(user_id=1, name="Student A", email="s@example.com", role=UserRole.STUDENT, is_active=True, email_verified=True, created_at=now)
    mentor = User(user_id=2, name="Mentor B", email="m@example.com", role=UserRole.MENTOR, is_active=True, email_verified=True, created_at=now)
    req = MentoringRequest(request_id=10, student_id=1, mentor_id=2, student=student, mentor=mentor)
    rel = MentoringRelationship(relationship_id=20, request_id=10, request=req, status="ACTIVE", started_at=now)

    def mk_sess(sid, delta_mins, status=SessionStatus.CONFIRMED):
        start = now + timedelta(minutes=delta_mins)
        return MentoringSession(
            session_id=sid, relationship_id=20, proposed_by=2, proposer=mentor, relationship=rel,
            title=f"Session {sid}", agenda="Agenda", notes="", mode=SessionMode.VIDEO,
            starts_at=start, ends_at=start + timedelta(minutes=30), status=status, created_at=now, updated_at=now,
        )

    s_later = mk_sess(1, 120)     # +2h
    s_soon = mk_sess(2, 4)        # +4m (triggers 5-min reminder)
    s_started = mk_sess(3, -1)    # -1m (still live, triggers starting now)
    s_old_past = mk_sess(4, -200)
    s_recent_past = mk_sess(5, -60)

    settings = Settings(database_url="postgresql+psycopg://localhost/rockstarz_test", jwt_secret="local-test-signing-key-for-communication-suite", auto_bootstrap=False, mail_enabled=False)
    app = create_app(settings)
    db = Mock(spec=Session)
    app.dependency_overrides[get_current_user] = lambda: student
    app.dependency_overrides[get_session] = lambda: db

    with TestClient(app) as client:
        db.scalar.return_value = rel
        db.scalars.return_value = [s_old_past, s_later, s_recent_past, s_soon, s_started]
        res = client.get("/api/v1/relationships/20/sessions")
        assert res.status_code == 200
        # Upcoming/live closest first (s_started=-1m, s_soon=+4m, s_later=+120m), then past most-recent-first (s_recent_past=-60m, s_old_past=-200m)
        assert [row["id"] for row in res.json()] == [3, 2, 1, 5, 4]

        # Test 5-min before & starting-now session reminders endpoint
        db.scalars.side_effect = [[s_soon, s_started], []]
        db.scalar.side_effect = [None, None]
        rem = client.post("/api/v1/notifications/session-reminders")
        assert rem.status_code == 200
        added_notes = [c.args[0] for c in db.add.call_args_list]
        assert any("Starting in 5 minutes:" in n.message for n in added_notes)
        assert any("Starting now:" in n.message for n in added_notes)
        db.commit.assert_called_once()


def test_completing_one_time_session_auto_completes_relationship():
    from app.models import (
        MentoringRelationship,
        MentoringRequest,
        MentoringSession,
        MentoringType,
        RelationshipStatus,
        SessionMode,
        SessionStatus,
    )

    now = datetime.now(UTC)
    student = User(user_id=1, name="Student A", email="s@example.com", role=UserRole.STUDENT, is_active=True, email_verified=True, created_at=now)
    mentor = User(user_id=2, name="Mentor B", email="m@example.com", role=UserRole.MENTOR, is_active=True, email_verified=True, created_at=now)
    req = MentoringRequest(request_id=10, student_id=1, mentor_id=2, student=student, mentor=mentor, type=MentoringType.ONE_TIME)
    rel = MentoringRelationship(relationship_id=20, request_id=10, request=req, status=RelationshipStatus.ACTIVE, started_at=now)
    sess = MentoringSession(
        session_id=7, relationship_id=20, proposed_by=2, proposer=mentor, relationship=rel,
        title="Quick Resume Call", agenda="Resume", notes="", mode=SessionMode.VIDEO,
        starts_at=now, ends_at=now + timedelta(minutes=30), status=SessionStatus.CONFIRMED, created_at=now, updated_at=now,
    )

    settings = Settings(database_url="postgresql+psycopg://localhost/rockstarz_test", jwt_secret="local-test-signing-key-for-communication-suite", auto_bootstrap=False, mail_enabled=False)
    app = create_app(settings)
    db = Mock(spec=Session)
    app.dependency_overrides[get_current_user] = lambda: mentor
    app.dependency_overrides[get_session] = lambda: db

    with TestClient(app) as client:
        db.scalar.return_value = sess
        res = client.patch("/api/v1/sessions/7", json={"action": "complete"})
        assert res.status_code == 200
        assert res.json()["status"] == "COMPLETED"
        assert rel.status == RelationshipStatus.COMPLETED
        assert rel.ended_at is not None

        # LONG_TERM session completion leaves relationship ACTIVE
        req.type = MentoringType.LONG_TERM
        rel.status = RelationshipStatus.ACTIVE
        rel.ended_at = None
        sess.status = SessionStatus.CONFIRMED
        res2 = client.patch("/api/v1/sessions/7", json={"action": "complete"})
        assert res2.status_code == 200
        assert rel.status == RelationshipStatus.ACTIVE
        assert rel.ended_at is None

        # Student cannot schedule or reschedule sessions or create tasks via session notes
        app.dependency_overrides[get_current_user] = lambda: student
        sched_forbidden = client.post(
            "/api/v1/relationships/20/sessions",
            json={
                "title": "Student Meet Attempt",
                "mode": "VIDEO",
                "starts_at": (now + timedelta(days=1)).isoformat(),
                "ends_at": (now + timedelta(days=1, minutes=30)).isoformat(),
            },
        )
        assert sched_forbidden.status_code == 403
        task_forbidden = client.patch(
            "/api/v1/sessions/7",
            json={"action": "update_notes", "notes": "Note", "create_goal_title": "Task by student"},
        )
        assert task_forbidden.status_code == 403


def test_html_email_embeds_logo_uses_frontend_url_and_includes_admin_footer():
    from app.mailer import build_email_message

    settings = Settings(
        database_url="postgresql+psycopg://localhost/rockstarz_test",
        jwt_secret="local-test-signing-key-for-communication-suite",
        frontend_url="https://mentoring.rockstarz.example.com",
        default_admin_email="admin@rockstarz.example.com",
        smtp_from="no-reply@rockstarz.example.com",
        auto_bootstrap=False,
        mail_enabled=False,
    )
    msg = build_email_message(
        settings=settings,
        to_email="student@example.com",
        subject="Verify your Rock Starz email address",
        recipient_name="Gautham R",
        badge="Email Verification",
        heading="Verify your email address",
        body_text="Enter the verification code below to activate your account.",
        highlight_label="6-Digit Verification Code",
        highlight_value="482910",
        cta_label="Open Rock Starz Portal",
        cta_url="https://mentoring.rockstarz.example.com/login",
        ics_content="BEGIN:VCALENDAR\r\nVERSION:2.0\r\nEND:VCALENDAR\r\n",
    )
    raw = msg.as_string()
    assert "admin@rockstarz.example.com" in raw
    assert "https://mentoring.rockstarz.example.com" in raw
    assert "cid:rockstarz-logo" in raw
    assert "482910" in raw
    content_types = [part.get_content_type() for part in msg.walk()]
    assert "text/plain" in content_types
    assert "text/html" in content_types
    assert "image/png" in content_types
    assert "text/calendar" in content_types
