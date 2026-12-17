from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app import ai_features
from app.auth import get_current_user
from app.config import Settings
from app.db import get_session
from app.main import create_app
from app.models import (
    GuidanceArea,
    MentorProfile,
    MentorVerification,
    Notification,
    NotificationReference,
    NotificationType,
    StudentProfile,
    UploadedFile,
    User,
    UserRole,
)


def _sample_pdf_bytes(text: str) -> bytes:
    safe = text.replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({safe}) Tj ET".encode("latin-1")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream)} >> stream\n".encode("ascii") + stream + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref = len(out)
    out.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode("ascii"))
    return bytes(out)


@pytest.fixture
def ai_client():
    app = create_app(
        Settings(
            database_url="postgresql+psycopg://localhost/rockstarz_test",
            jwt_secret="local-test-signing-key-for-ai-features-1234",
        )
    )
    db = Mock(spec=Session)
    user = User(user_id=10, name="Student AI", email="s@test.com", role=UserRole.STUDENT)
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_session] = lambda: db
    with TestClient(app) as client:
        yield client, db, user


def test_intelligent_matching_reranks_and_explains(ai_client):
    client, db, _ = ai_client
    area = GuidanceArea(area_id=1, name="Data Science", is_active=True)
    m_ml = MentorProfile(
        profile_id=1,
        user_id=21,
        mentor_type="Industry Professional",
        industry="Data Science",
        current_role="ML Engineer",
        organisation="AI Labs",
        experience_years=7,
        bio="Mentoring students on Python, Machine Learning, FastAPI projects and interviews.",
        skills=["Python", "Machine Learning", "FastAPI"],
        preferred_modes=["Online"],
        max_mentees=4,
        is_accepting=True,
        verification_status=MentorVerification.VERIFIED,
        guidance_areas=[area],
    )
    m_other = MentorProfile(
        profile_id=2,
        user_id=22,
        mentor_type="Entrepreneur",
        industry="Finance",
        current_role="Founder",
        organisation="FinCo",
        experience_years=8,
        bio="Venture fundraising and retail banking leadership.",
        skills=["Financial Modeling"],
        preferred_modes=["Calls"],
        max_mentees=4,
        is_accepting=True,
        verification_status=MentorVerification.VERIFIED,
        guidance_areas=[area],
    )
    sp = StudentProfile(
        profile_id=10,
        user_id=10,
        career_stage="Undergraduation in progress",
        career_objective="PLACEMENT",
        skills=["Python", "FastAPI"],
        interests="Machine Learning Engineer",
        goals_summary="Build ML portfolio projects with Python and FastAPI.",
        preferred_mode="Online",
        guidance_areas=[area],
    )
    db.scalars.return_value = [1]
    db.execute.return_value = [(m_other, "Finance Mentor", 1, 0, 4.2, 2), (m_ml, "ML Mentor", 1, 0, 4.9, 5)]
    db.scalar.return_value = sp

    res = client.get("/api/v1/mentors?match_mode=intelligent")
    assert res.status_code == 200
    items = res.json()
    assert len(items) == 2
    assert items[0]["id"] == 21
    assert items[0]["match"] > items[1]["match"]
    assert items[0]["match_reason"] and "Python" in items[0]["match_reason"]


def test_invalid_match_mode_rejected(ai_client):
    client, db, _ = ai_client
    assert client.get("/api/v1/mentors?match_mode=invalid").status_code == 422
    db.execute.assert_not_called()


def test_analyze_resume_missing_returns_404(ai_client):
    client, db, _ = ai_client
    db.scalar.side_effect = [None, None]
    res = client.post("/api/v1/profile/resume/analyze")
    assert res.status_code == 404


def test_analyze_resume_extracts_skills_and_gaps(ai_client):
    client, db, _ = ai_client
    pdf = _sample_pdf_bytes(
        "IITM BS Student Resume. Projects: FastAPI backend with Python and PostgreSQL. "
        "Increased throughput by 30% across 500 users. github.com/rockstarz"
    )
    file_rec = UploadedFile(
        file_id=9,
        user_id=10,
        kind="RESUME",
        filename="cv.pdf",
        content_type="application/pdf",
        size_bytes=len(pdf),
        data=pdf,
    )
    area = GuidanceArea(area_id=1, name="Placements", is_active=True)
    sp = StudentProfile(
        profile_id=10,
        user_id=10,
        skills=["Python"],
        career_objective="PLACEMENT",
        guidance_areas=[area],
    )
    verified_mentor = MentorProfile(
        profile_id=30,
        user_id=99,
        verification_status=MentorVerification.VERIFIED,
        skills=["Python", "Docker", "System Design"],
        guidance_areas=[area],
    )
    db.scalar.side_effect = [sp, file_rec]
    db.scalars.return_value = [verified_mentor]

    res = client.post("/api/v1/profile/resume/analyze")
    assert res.status_code == 200
    body = res.json()
    assert "engine" not in body
    assert body["source"] == "Uploaded PDF"
    assert "Python" in body["detected_skills"]
    assert "FastAPI" in body["profile_skills_to_add"]
    assert "Docker" in body["missing_skills"]
    assert "Python" not in body["profile_skills_to_add"]


def test_analyze_resume_external_link_and_ssrf_guard(ai_client, monkeypatch):
    client, db, _ = ai_client
    area = GuidanceArea(area_id=1, name="Placements", is_active=True)
    sp = StudentProfile(profile_id=10, user_id=10, skills=["Python"], career_objective="PLACEMENT", guidance_areas=[area])
    db.scalar.return_value = sp

    # Localhost / private URLs must be rejected
    bad = client.post("/api/v1/profile/resume/analyze", json={"resume_url": "http://127.0.0.1:8000/secret.pdf"})
    assert bad.status_code == 422

    # Google Drive link rewrite & extraction works cleanly
    captured = {}

    def fake_extract(url: str):
        captured["url"] = url
        return (
            "Projects: Built React and Docker dashboard with PostgreSQL and Python across 200 students. linkedin.com/in/demo",
            "drive.google.com",
        )

    monkeypatch.setattr(ai_features, "_extract_text_from_external_url", fake_extract)
    db.scalars.return_value = []
    ok_res = client.post(
        "/api/v1/profile/resume/analyze",
        json={"resume_url": "https://drive.google.com/file/d/abc123XYZ/view?usp=sharing"},
    )
    assert ok_res.status_code == 200
    body = ok_res.json()
    assert body["source"] == "drive.google.com"
    assert "React" in body["detected_skills"]
    assert "Docker" in body["profile_skills_to_add"]
    assert ai_features._rewrite_cloud_resume_url("https://drive.google.com/file/d/abc123XYZ/view") == (
        "https://drive.google.com/uc?export=download&id=abc123XYZ"
    )


def test_admin_insights_offline_analytics_and_rbac(ai_client):
    client, db, user = ai_client
    assert client.get("/api/v1/admin/insights").status_code == 403

    user.role = UserRole.ADMIN
    area = SimpleNamespace(area_id=1, name="Research", category="HIGHER_STUDIES")
    db.scalars.side_effect = [[area], [], [["Python", "Docker"], ["Docker"]]]
    db.execute.side_effect = [
        SimpleNamespace(all=lambda: [(1, 2)]),
        SimpleNamespace(all=lambda: []),
        SimpleNamespace(all=lambda: [(1, "EXPIRED", 3)]),
        SimpleNamespace(all=lambda: [("SCHEDULING", 2)]),
    ]
    db.scalar.side_effect = [5, 2, 4.5, 4, 1]

    res = client.get("/api/v1/admin/insights")
    assert res.status_code == 200
    body = res.json()
    assert "engine" not in body
    assert body["area_gaps"][0]["gap_level"] == "HIGH"
    assert body["area_gaps"][0]["expiry_risk_pct"] == 100
    assert body["growth_pct_30d"] == 150
    assert body["underserved_skills"][0]["skill"] == "Docker"
    assert body["pending_verifications"] == 1
    assert any("Docker" in r for r in body["recommendations"])


def test_admin_broadcast_announcement_and_rbac(ai_client):
    client, db, user = ai_client
    assert (
        client.post(
            "/api/v1/notifications/broadcast",
            json={"title": "Update", "message": "Hello everyone"},
        ).status_code
        == 403
    )

    user.role = UserRole.ADMIN
    user.user_id = 1
    added = []
    db.add.side_effect = added.append
    db.scalars.return_value = [
        User(user_id=1, name="Admin", email="a@test.com", role=UserRole.ADMIN),
        User(user_id=2, name="Stu", email="s@test.com", role=UserRole.STUDENT),
        User(user_id=3, name="Men", email="m@test.com", role=UserRole.MENTOR),
    ]

    res = client.post(
        "/api/v1/notifications/broadcast",
        json={
            "title": "Placement Drive",
            "message": "Mock interviews open this Friday at 5 PM.",
            "target_role": "ALL",
            "send_email": False,
        },
    )
    assert res.status_code == 201
    assert res.json() == {"sent_count": 3, "target_role": "ALL"}
    assert len(added) == 3
    assert all(isinstance(n, Notification) for n in added)
    assert all(n.type == NotificationType.ANNOUNCEMENT for n in added)
    assert all(n.reference_type == NotificationReference.ANNOUNCEMENT for n in added)
    assert added[0].message == "[Placement Drive] Mock interviews open this Friday at 5 PM."
