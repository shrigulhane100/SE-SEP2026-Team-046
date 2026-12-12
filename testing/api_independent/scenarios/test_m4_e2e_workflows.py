"""M4.6 End-to-End Workflows: ONE_TIME vs LONG_TERM, single mentor/request rules, session order & reminders, support chat, and exports."""
from datetime import UTC, datetime, timedelta

from .helpers import MSG, fail, ok


def test_one_time_exempt_from_capacity_and_auto_completes_on_session_end(
    new_student, new_mentor, send_request, areas
):
    m = new_mentor(max_mentees=1, area_ids=[areas[0]["id"]])
    s_lt = new_student(area_ids=[areas[0]["id"]])
    s_ot = new_student(area_ids=[areas[0]["id"]])

    # Long-term mentee fills the mentor's 1 slot
    lt_req = send_request(s_lt, m, type="LONG_TERM")
    lt_rel = ok(m.api.post(f"/requests/{lt_req['id']}/accept"))["relationship"]
    assert ok(s_ot.api.get(f"/mentors/{m.id}"))["available"] is False

    # Student s_ot is still allowed a ONE_TIME conversation even when long-term slots are full
    ot_req = ok(
        s_ot.api.post(
            "/requests",
            {
                "mentor_id": m.id,
                "area_id": areas[0]["id"],
                "message": MSG,
                "objective": "Portfolio feedback",
                "type": "ONE_TIME",
            },
        ),
        201,
    )
    ot_rel = ok(m.api.post(f"/requests/{ot_req['id']}/accept"))["relationship"]
    assert ot_rel["status"] == "ACTIVE" and ot_rel["type"] == "ONE_TIME"

    # Mentor schedules the meet; student cannot schedule meets or add goals/tasks
    start = (datetime.now(UTC) + timedelta(minutes=3)).replace(microsecond=0)
    end = start + timedelta(minutes=30)
    fail(
        s_ot.api.post(
            f"/relationships/{ot_rel['id']}/sessions",
            {
                "title": "Student Meet Attempt",
                "mode": "VIDEO",
                "starts_at": start.isoformat(),
                "ends_at": end.isoformat(),
            },
        ),
        403,
    )
    sess = ok(
        m.api.post(
            f"/relationships/{ot_rel['id']}/sessions",
            {
                "title": "Resume Review Meet",
                "agenda": "Review CV bullets",
                "mode": "VIDEO",
                "starts_at": start.isoformat(),
                "ends_at": end.isoformat(),
            },
        ),
        201,
    )
    assert sess["meeting_url"].startswith("https://")
    assert "calendar.google.com/calendar/render" in sess["google_calendar_url"]

    # 5-minute reminder triggers cleanly via session-reminders endpoint
    rem = ok(s_ot.api.post("/notifications/session-reminders"))
    assert any("Starting in 5 minutes:" in n["message"] for n in rem["items"])

    # Agenda-tagged message from student & mentor reply
    ok(
        s_ot.api.post(
            f"/relationships/{ot_rel['id']}/messages",
            {"body": "[Agenda: Resume Review Meet]\nUploaded latest CV draft."},
        ),
        201,
    )
    msgs = ok(m.api.get(f"/relationships/{ot_rel['id']}/messages"))
    assert msgs[-1]["body"].startswith("[Agenda: Resume Review Meet]")

    # Completing the first session auto-completes ONE_TIME relationship & frees long-term mentor unchanged
    ok(m.api.patch(f"/sessions/{sess['id']}", {"action": "complete"}))
    done_rel = ok(s_ot.api.get(f"/relationships/{ot_rel['id']}"))
    assert done_rel["status"] == "COMPLETED" and done_rel["ended_at"] is not None
    assert ok(m.api.get(f"/relationships/{lt_rel['id']}"))["status"] == "ACTIVE"

    # Student s_ot can now send a new request; clean up lt_rel by mentor completion
    assert ok(m.api.patch(f"/relationships/{lt_rel['id']}/status", {"status": "COMPLETED"}))["status"] == "COMPLETED"


def test_session_ordering_closest_upcoming_then_recent_past(new_student, new_mentor, send_request):
    s, m = new_student(), new_mentor()
    req = send_request(s, m)
    rel = ok(m.api.post(f"/requests/{req['id']}/accept"))["relationship"]
    now = datetime.now(UTC).replace(microsecond=0)

    def add_sess(title, delta_mins):
        st = now + timedelta(minutes=delta_mins)
        return ok(
            m.api.post(
                f"/relationships/{rel['id']}/sessions",
                {
                    "title": title,
                    "mode": "CALL",
                    "starts_at": st.isoformat(),
                    "ends_at": (st + timedelta(minutes=30)).isoformat(),
                },
            ),
            201,
        )

    s_far = add_sess("Far Future", 180)
    s_soon = add_sess("Soon Upcoming", 20)
    s_done = add_sess("Done Session", 60)
    ok(m.api.patch(f"/sessions/{s_done['id']}", {"action": "complete"}))
    s_cancel = add_sess("Cancelled Session", 10)
    ok(m.api.patch(f"/sessions/{s_cancel['id']}", {"action": "cancel"}))

    ordered_ids = [x["id"] for x in ok(s.api.get(f"/relationships/{rel['id']}/sessions"))]
    # Active upcoming soonest-first (s_soon=20m, s_far=180m), then completed/cancelled newest-first (s_done=60m, s_cancel=10m)
    assert ordered_ids == [s_soon["id"], s_far["id"], s_done["id"], s_cancel["id"]]


def test_support_chat_reopen_on_resolved_and_lock_on_closed(new_student, admin):
    s = new_student()
    q = ok(
        s.api.post(
            "/support/queries",
            {
                "category": "SCHEDULING",
                "subject": "Calendar invite sync check",
                "description": "Checking two-way query chat and closure rules end-to-end.",
            },
        ),
        201,
    )
    qid = q["id"]
    ok(admin.api.patch(f"/admin/support/queries/{qid}", {"status": "RESOLVED", "admin_response": "Please verify again."}))
    # User reply reopens RESOLVED -> OPEN
    ok(s.api.post(f"/support/queries/{qid}/messages", {"body": "Still seeing an issue"}), 201)
    mine = next(x for x in ok(s.api.get("/support/queries/me")) if x["id"] == qid)
    assert mine["status"] == "OPEN"

    # Admin closes -> further replies blocked with 409 Conflict
    ok(admin.api.patch(f"/admin/support/queries/{qid}", {"status": "CLOSED", "admin_response": "Closing ticket."}))
    fail(s.api.post(f"/support/queries/{qid}/messages", {"body": "Cannot reopen closed"}), 409, "closed")


def test_experiences_and_exports_end_to_end(new_student, new_mentor, admin):
    s = new_student()
    m = new_mentor()
    ok(s.api.post("/experiences", {"rating": 4.5, "comment": "Very structured and helpful mentoring flow!"}), 201)
    ok(m.api.post("/experiences", {"rating": 2.0, "comment": "Internal only feedback score below threshold."}), 201)

    pub = ok(s.api.get("/public/experiences"))
    assert any("Very structured" in item["comment"] for item in pub)
    assert not any("Internal only feedback" in item["comment"] for item in pub)

    # Non-blocking exports for participant and admin
    exp = s.api.get("/exports/mentoring")
    assert exp.status_code == 200 and "relationship_id,partner" in exp.text
    csv_adm = admin.api.get("/admin/exports/relationships")
    assert csv_adm.status_code == 200 and "id,student,mentor" in csv_adm.text
