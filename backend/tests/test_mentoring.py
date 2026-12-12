from datetime import UTC, datetime, timedelta
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.config import Settings
from app.db import get_session
from app.main import create_app
from app.models import (
    GuidanceArea,
    MentoringRelationship,
    MentoringRequest,
    MentoringType,
    MentorProfile,
    MentorVerification,
    RelationshipStatus,
    RequestStatus,
    User,
    UserRole,
)


@pytest.fixture
def api():
    app = create_app(
        Settings(
            database_url="postgresql+psycopg://localhost/rockstarz_test",
            jwt_secret="local-test-signing-key-for-mentoring-tests",
        )
    )
    db = Mock(spec=Session)
    user = User(user_id=1, name="Student", role=UserRole.STUDENT)
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_session] = lambda: db
    with TestClient(app) as client:
        yield client, db, user


@pytest.fixture
def request_record(api):
    _, _, student = api
    now = datetime.now(UTC)
    return MentoringRequest(
        request_id=7,
        student_id=1,
        mentor_id=2,
        area_id=3,
        student=student,
        mentor=User(user_id=2, name="Mentor", role=UserRole.MENTOR),
        area=GuidanceArea(area_id=3, name="Placements"),
        message="I would like advice on preparing for interviews.",
        objective="",
        type=MentoringType.LONG_TERM,
        status=RequestStatus.PENDING,
        created_at=now,
        expires_at=now + timedelta(hours=48),
    )


def test_request_validates_message_and_type(api):
    client, db, _ = api
    response = client.post(
        "/api/v1/requests",
        json={
            "mentor_id": 2,
            "area_id": 3,
            "message": "Short",
            "type": "INVALID",
        },
    )
    assert response.status_code == 422
    db.add.assert_not_called()


def test_student_cannot_reject_a_request(api):
    client, db, _ = api
    assert client.post("/api/v1/requests/7/reject").status_code == 403
    db.commit.assert_not_called()


def test_student_can_cancel_their_pending_request(api, request_record):
    client, db, _ = api
    db.scalar.return_value = request_record
    response = client.post("/api/v1/requests/7/cancel")
    assert response.status_code == 200
    assert response.json()["status"] == "CANCELLED"
    db.commit.assert_called_once()


def test_past_due_request_cannot_be_rejected(api, request_record):
    client, db, user = api
    user.role = UserRole.MENTOR
    request_record.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    db.scalar.return_value = request_record
    db.scalars.return_value = [request_record]
    response = client.post("/api/v1/requests/7/reject")
    assert response.status_code == 409
    assert response.json()["detail"] == "Request is already expired"
    db.commit.assert_called_once()


def test_completed_relationship_cannot_be_reopened(api, request_record):
    client, db, _ = api
    db.scalar.return_value = MentoringRelationship(
        relationship_id=10,
        request_id=7,
        request=request_record,
        status=RelationshipStatus.COMPLETED,
        started_at=request_record.created_at,
    )
    response = client.patch(
        "/api/v1/relationships/10/status", json={"status": "ACTIVE"}
    )
    assert response.status_code == 409
    db.commit.assert_not_called()


def test_student_cannot_complete_relationship(api, request_record):
    client, db, _ = api
    db.scalar.return_value = MentoringRelationship(
        relationship_id=10,
        request_id=7,
        request=request_record,
        status=RelationshipStatus.ACTIVE,
        started_at=request_record.created_at,
    )
    response = client.patch(
        "/api/v1/relationships/10/status", json={"status": "COMPLETED"}
    )
    assert response.status_code == 403
    db.commit.assert_not_called()


def test_student_can_leave_relationship(api, request_record):
    client, db, _ = api
    rel = MentoringRelationship(
        relationship_id=10,
        request_id=7,
        request=request_record,
        status=RelationshipStatus.ACTIVE,
        started_at=request_record.created_at,
    )
    db.scalar.return_value = rel
    response = client.patch(
        "/api/v1/relationships/10/status", json={"status": "CLOSED"}
    )
    assert response.status_code == 200
    assert response.json()["status"] == "CLOSED"
    assert rel.ended_at is not None
    db.commit.assert_called_once()


def _mentor_profile(mentor_id: int = 2) -> MentorProfile:
    return MentorProfile(
        profile_id=20,
        user_id=mentor_id,
        mentor_type="Industry",
        current_role="Engineer",
        organisation="Acme",
        industry="Tech",
        experience_years=5,
        bio="Mentoring",
        skills=[],
        max_mentees=3,
        is_accepting=True,
        verification_status=MentorVerification.VERIFIED,
    )


def test_student_cannot_request_second_mentor_while_pending_another(api):
    client, db, _ = api
    db.scalars.return_value = []
    db.scalar.side_effect = [
        3,
        _mentor_profile(3),
        0,
        GuidanceArea(area_id=5, name="Career Clarity", is_active=True),
        None,  # no open mentoring relationship
        2,     # existing PENDING request to mentor 2
    ]
    response = client.post(
        "/api/v1/requests",
        json={
            "mentor_id": 3,
            "area_id": 5,
            "message": "Looking for mentoring advice on career planning.",
            "type": "LONG_TERM",
        },
    )
    assert response.status_code == 409
    assert "pending request to another mentor" in response.json()["detail"].lower()
    db.add.assert_not_called()


def test_student_with_active_mentor_cannot_send_new_request(api):
    client, db, _ = api
    db.scalars.return_value = []
    db.scalar.side_effect = [
        3,
        _mentor_profile(3),
        0,
        GuidanceArea(area_id=5, name="Career Clarity", is_active=True),
        10,  # existing ACTIVE or PAUSED relationship_id
    ]
    response = client.post(
        "/api/v1/requests",
        json={
            "mentor_id": 3,
            "area_id": 5,
            "message": "Looking for mentoring advice on career planning.",
            "type": "LONG_TERM",
        },
    )
    assert response.status_code == 409
    assert "already have an active mentor" in response.json()["detail"].lower()
    db.add.assert_not_called()


def test_mentor_cannot_accept_if_student_already_has_active_mentor(api, request_record):
    client, db, user = api
    user.user_id = 2
    user.role = UserRole.MENTOR
    db.scalars.return_value = []
    db.scalar.side_effect = [
        1,                   # student_id from MentoringRequest
        2,                   # lock_mentor account
        _mentor_profile(2),  # lock_mentor profile
        request_record,      # pending_request
        0,                   # occupied mentees
        10,                  # student's existing ACTIVE relationship_id
    ]
    response = client.post("/api/v1/requests/7/accept")
    assert response.status_code == 409
    assert "already has an active mentor" in response.json()["detail"].lower()
    db.commit.assert_not_called()


def test_long_term_request_blocked_at_full_capacity_while_one_time_allowed(api):
    client, db, _ = api
    db.scalars.return_value = []
    full_profile = _mentor_profile(3)
    full_profile.max_mentees = 1

    # LONG_TERM hits full capacity -> 409
    db.scalar.side_effect = [
        3,
        full_profile,
        1,  # 1 occupied LONG_TERM slot >= max_mentees(1)
    ]
    lt_resp = client.post(
        "/api/v1/requests",
        json={
            "mentor_id": 3,
            "area_id": 5,
            "message": "Seeking long term mentoring across interviews.",
            "type": "LONG_TERM",
        },
    )
    assert lt_resp.status_code == 409
    assert "full capacity" in lt_resp.json()["detail"].lower()

    # ONE_TIME bypasses occupied capacity check (still validates offered area & student checks)
    db.scalar.side_effect = [
        3,
        full_profile,
        None,  # offered_area missing -> proves check_capacity was skipped for ONE_TIME
    ]
    ot_resp = client.post(
        "/api/v1/requests",
        json={
            "mentor_id": 3,
            "area_id": 5,
            "message": "Quick one-time portfolio check before Friday.",
            "type": "ONE_TIME",
        },
    )
    assert ot_resp.status_code == 422
    assert "guidance area" in ot_resp.json()["detail"].lower()
