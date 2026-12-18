"""M4.1 & M4.2: Communication, Meet sessions, Calendar, Shortlist, Support queries, Exports & AI extension slots."""
from datetime import UTC, datetime, timedelta
from conftest import make_mentor, new_relationship, rec, register, uid


def test_meta_and_public_verification_forgot_password(api):
    r = rec("meta", "GET /meta", "-", 200, api.call("GET", "/meta"))
    j = r.json()
    assert "career_stages" in j and "mentoring_modes" in j and "email_verification_required" in j
    assert "staff_types" in j and "contact_email" in j

    rec("request code", "POST /auth/request-verification-code", "unknown email", 200,
        api.call("POST", "/auth/request-verification-code", json={"email": f"nobody_{uid()}@test.com"}))
    rec("forgot password", "POST /auth/forgot-password", "unknown email", 200,
        api.call("POST", "/auth/forgot-password", json={"email": f"nobody_{uid()}@test.com"}))


def test_shortlist_flow_and_rbac(api, admin, areas):
    m = make_mentor(api, admin, [areas[0]], max_mentees=3)
    s = register(api, "STUDENT")

    rec("shortlist add", "POST /shortlist/{id}", m["id"], 201, api.call("POST", f"/shortlist/{m['id']}", s["token"]))
    r = rec("shortlist list", "GET /shortlist", "-", 200, api.call("GET", "/shortlist", s["token"]))
    assert m["id"] in r.json()
    rec("shortlist mentor forbidden", "POST /shortlist/{id}", "mentor", 403, api.call("POST", f"/shortlist/{m['id']}", m["token"]))
    rec("shortlist remove", "DELETE /shortlist/{id}", m["id"], 200, api.call("DELETE", f"/shortlist/{m['id']}", s["token"]))


def test_chat_meet_sessions_ics_and_calendar(api, admin, areas):
    m = make_mentor(api, admin, [areas[0]], max_mentees=5)
    s = register(api, "STUDENT")
    other = register(api, "STUDENT")
    rid, _ = new_relationship(api, s, m, areas[0])

    # Chat messages
    rec("send message", "POST /relationships/{id}/messages", "body", 201,
        api.call("POST", f"/relationships/{rid}/messages", s["token"], json={"body": "Hello mentor, sharing agenda."}))
    msgs = rec("list messages", "GET /relationships/{id}/messages", rid, 200,
               api.call("GET", f"/relationships/{rid}/messages", m["token"])).json()
    assert len(msgs) >= 1 and msgs[-1]["body"] == "Hello mentor, sharing agenda."
    rec("message stranger blocked", "GET /relationships/{id}/messages", "other", 404,
        api.call("GET", f"/relationships/{rid}/messages", other["token"]))

    # Meet scheduling with auto Jitsi link & shared notes
    starts_at = (datetime.now(UTC) + timedelta(days=2)).replace(microsecond=0)
    ends_at = (starts_at + timedelta(minutes=45))
    sr = rec("schedule session", "POST /relationships/{id}/sessions", "VIDEO", 201,
             api.call("POST", f"/relationships/{rid}/sessions", m["token"], json={
                 "title": "System Design Check-in",
                 "mode": "VIDEO",
                 "starts_at": starts_at.isoformat(),
                 "ends_at": ends_at.isoformat(),
                 "agenda": "Discuss roadmap",
             }))
    session_data = sr.json()
    sid = session_data["id"]
    assert session_data["meeting_url"].startswith("https://meet.jit.si/")
    assert "calendar.google.com/calendar/render" in session_data["google_calendar_url"]

    rec("update session notes", "PATCH /sessions/{id}", "update_notes", 200,
        api.call("PATCH", f"/sessions/{sid}", s["token"], json={
            "action": "update_notes",
            "notes": "Follow up on SQL indexing.",
        }))
    ics = rec("download ics", "GET /sessions/{id}/ics", sid, 200,
              api.call("GET", f"/sessions/{sid}/ics", s["token"]))
    assert "BEGIN:VCALENDAR" in ics.text

    # Unified calendar view
    cal = rec("calendar events", "GET /calendar/events", "-", 200, api.call("GET", "/calendar/events", s["token"])).json()
    assert any(ev["kind"] == "SESSION" and ev["relationship_id"] == rid for ev in cal)


def test_support_queries_exports_insights_and_ai_slots(api, admin):
    s = register(api, "STUDENT")
    qr = rec("create support query", "POST /support/queries", "BUG", 201,
             api.call("POST", "/support/queries", s["token"], json={
                 "category": "BUG",
                 "subject": "Calendar export check",
                 "description": "Testing support query lifecycle and admin triage.",
             }))
    qid = qr.json()["id"]

    rec("my support queries", "GET /support/queries/me", "-", 200, api.call("GET", "/support/queries/me", s["token"]))
    rec("student admin support forbidden", "GET /admin/support/queries", "student", 403,
        api.call("GET", "/admin/support/queries", s["token"]))
    rec("admin list queries", "GET /admin/support/queries", "-", 200, api.call("GET", "/admin/support/queries", admin["token"]))
    upd = rec("admin resolve query", "PATCH /admin/support/queries/{id}", "RESOLVED", 200,
              api.call("PATCH", f"/admin/support/queries/{qid}", admin["token"], json={
                  "status": "RESOLVED",
                  "admin_response": "Verified and documented.",
              })).json()
    assert upd["status"] == "RESOLVED"

    # Two-way support chat + PNG attachment upload
    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    att = rec(
        "upload support attachment",
        "POST /support/attachments",
        "screenshot.png",
        200,
        api.call("POST", "/support/attachments", s["token"], files={"file": ("screenshot.png", png_bytes, "image/png")}),
    ).json()
    rep = rec(
        "student reply query",
        "POST /support/queries/{id}/messages",
        qid,
        201,
        api.call(
            "POST",
            f"/support/queries/{qid}/messages",
            s["token"],
            json={"body": "Following up with a screenshot.", "attachment_url": att["url"], "attachment_label": att["filename"]},
        ),
    ).json()
    assert rep["attachment_url"] == att["url"]
    mine_after = api.call("GET", "/support/queries/me", s["token"]).json()
    match_q = [x for x in mine_after if x["id"] == qid][0]
    assert match_q["status"] == "OPEN" and len(match_q["messages"]) >= 2

    # Once admin closes query, further replies are rejected with 409
    rec("admin close query", "PATCH /admin/support/queries/{id}", "CLOSED", 200,
        api.call("PATCH", f"/admin/support/queries/{qid}", admin["token"], json={"status": "CLOSED"}))
    rec("reply closed query blocked", "POST /support/queries/{id}/messages", "closed", 409,
        api.call("POST", f"/support/queries/{qid}/messages", s["token"], json={"body": "Should fail"}))

    # Non-blocking CSV exports
    exp_u = rec("export users csv", "GET /admin/exports/users", "-", 200, api.call("GET", "/admin/exports/users", admin["token"]))
    assert "text/csv" in exp_u.headers.get("content-type", "")
    exp_m = rec("export my mentoring csv", "GET /exports/mentoring", "-", 200, api.call("GET", "/exports/mentoring", s["token"]))
    assert "text/csv" in exp_m.headers.get("content-type", "")


def test_admin_create_admin_and_duplicate_conflict(api, admin):
    email = f"staff_{uid()}@test.com"
    created = rec(
        "create admin user",
        "POST /admin/users",
        email,
        201,
        api.call(
            "POST",
            "/admin/users",
            admin["token"],
            json={
                "name": "Coordinator Staff",
                "email": email,
                "password": "AdminPass@123",
                "staff_type": "PROGRAMME_COORDINATOR",
            },
        ),
    ).json()
    assert created["role"] == "ADMIN"
    assert created["staff_type"] == "PROGRAMME_COORDINATOR"
    assert created["email_verified"] is True

    # Newly created admin can log in directly even with EMAIL_VERIFICATION_REQUIRED=true
    login_res = rec(
        "new admin login",
        "POST /auth/login",
        email,
        200,
        api.call("POST", "/auth/login", json={"email": email, "password": "AdminPass@123"}),
    ).json()
    assert login_res["user"]["role"] == "ADMIN"

    # Duplicate email returns 409
    rec(
        "duplicate admin email",
        "POST /admin/users",
        "duplicate",
        409,
        api.call(
            "POST",
            "/admin/users",
            admin["token"],
            json={
                "name": "Duplicate",
                "email": email,
                "password": "AdminPass@123",
                "staff_type": "SYSTEM_ADMIN",
            },
        ),
    )

    # Non-admin student gets 403
    s = register(api, "STUDENT")
    rec(
        "student create admin forbidden",
        "POST /admin/users",
        "student",
        403,
        api.call(
            "POST",
            "/admin/users",
            s["token"],
            json={
                "name": "Hacker",
                "email": f"h_{uid()}@test.com",
                "password": "AdminPass@123",
                "staff_type": "SYSTEM_ADMIN",
            },
        ),
    )


def _sample_pdf(text: str) -> bytes:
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


def test_intelligent_matching_resume_insights_and_broadcast(api, admin, areas):
    m = make_mentor(api, admin, [areas[0]], max_mentees=3)
    s = register(api, "STUDENT")

    # 1. Dual matching toggle (skill vs intelligent)
    rec(
        "intelligent discovery",
        "GET /mentors?match_mode=intelligent",
        "intelligent",
        200,
        api.call("GET", "/mentors", s["token"], params={"match_mode": "intelligent", "limit": 20}),
    )
    r_int = api.call("GET", "/mentors", s["token"], params={"match_mode": "intelligent", "limit": 20}).json()
    found = next(x for x in r_int if x["id"] == m["id"])
    assert found["match_reason"] and "Intelligent match" in found["match_reason"]

    rec(
        "bad match mode",
        "GET /mentors?match_mode=other",
        "other",
        422,
        api.call("GET", "/mentors", s["token"], params={"match_mode": "other"}),
    )

    # 2. Resume upload & analyzer + SSRF guard
    rec(
        "analyze missing resume",
        "POST /profile/resume/analyze",
        "none",
        404,
        api.call("POST", "/profile/resume/analyze", s["token"]),
    )
    rec(
        "analyze ssrf blocked",
        "POST /profile/resume/analyze",
        "localhost link",
        422,
        api.call("POST", "/profile/resume/analyze", s["token"], json={"resume_url": "http://127.0.0.1:8000/test.pdf"}),
    )
    pdf = _sample_pdf("Projects: FastAPI Python PostgreSQL Docker dashboard across 300 students. github.com/demo")
    up = api.call(
        "POST",
        "/profile/resume",
        s["token"],
        files={"file": ("cv.pdf", pdf, "application/pdf")},
    )
    assert up.status_code == 200, up.text
    an = rec(
        "analyze uploaded pdf",
        "POST /profile/resume/analyze",
        "pdf",
        200,
        api.call("POST", "/profile/resume/analyze", s["token"]),
    ).json()
    assert "Python" in an["detected_skills"] and "FastAPI" in an["detected_skills"]

    # 3. Admin insights RBAC & response shape
    rec("insights student forbidden", "GET /admin/insights", "student", 403, api.call("GET", "/admin/insights", s["token"]))
    ins = rec("admin insights", "GET /admin/insights", "admin", 200, api.call("GET", "/admin/insights", admin["token"])).json()
    assert "area_gaps" in ins and "utilization_pct" in ins and "underserved_skills" in ins

    # 4. Admin broadcast notification + RBAC
    rec(
        "broadcast student forbidden",
        "POST /notifications/broadcast",
        "student",
        403,
        api.call("POST", "/notifications/broadcast", s["token"], json={"title": "Hi", "message": "Hello users"}),
    )
    bcast = rec(
        "admin broadcast",
        "POST /notifications/broadcast",
        "STUDENT",
        201,
        api.call(
            "POST",
            "/notifications/broadcast",
            admin["token"],
            json={"title": "Mock Week", "message": "Sign up by Friday.", "target_role": "STUDENT", "send_email": False},
        ),
    ).json()
    assert bcast["sent_count"] >= 1
    notes = api.call("GET", "/notifications", s["token"]).json()["items"]
    assert any(n["type"] == "ANNOUNCEMENT" and "[Mock Week]" in n["message"] for n in notes)
