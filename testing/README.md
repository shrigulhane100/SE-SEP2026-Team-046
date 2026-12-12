# Rock Starz Backend & API Testing Suite

Testing codebase for the **Student Mentoring and Career Support Platform** (`SE-SEP2026-Team-046`).
Contains functional API tests, edge-case validation, Postman verification records, and multi-role scenario tests.

Formal documentation, acceptance criteria, and audit reports are maintained in `docs/testing/`.

---

## 1. Directory Structure

```text
testing/
├── conftest.py                   # Pytest fixtures and HTTP client for live API testing
├── pytest.ini                    # Pytest configuration
├── requirements-tester.txt       # Dependencies for API testing
├── README.md                     # Tester guide and visual evidence gallery
├── images/                       # Execution screenshots and test evidence
├── api_functional/               # Functional API validation suite (100 tests)
│   ├── test_setup_health.py
│   ├── test_authentication_rbac.py
│   ├── test_profiles_guidance_areas.py
│   ├── test_mentor_discovery_matching.py
│   ├── test_requests_relationships.py
│   ├── test_goals_activities_feedback_notifications.py
│   └── test_m4_communication_calendar_support.py  # Chat, Meet/Jitsi, .ics, Calendar, Shortlist, Support, CSV exports
└── api_independent/              # Independent black-box and scenario testing
    ├── postman_results/          # Postman collection & execution records (231 assertions)
    │   ├── rockstarz_api_collection.postman_collection.json
    │   └── README.md
    ├── test_edge_cases_security.py  # SQLi, security, pagination tests
    ├── test_state_transitions.py    # Request/relationship state machines
    └── scenarios/                   # End-to-end multi-role journeys (213 tests)
        ├── conftest.py
        ├── helpers.py
        ├── __init__.py
        ├── test_public_and_auth.py
        ├── test_rbac_matrix.py
        ├── test_admin_portal.py
        ├── test_profiles.py
        ├── test_mentor_discovery.py
        ├── test_requests.py
        ├── test_capacity_and_lifecycle.py
        ├── test_goals_activities_feedback.py
        ├── test_m4_e2e_workflows.py
        ├── test_notifications.py
        └── test_concurrency_and_journeys.py
```

---

## 2. Test Execution Guide

### Prerequisites
1. PostgreSQL is running with migrations applied (`alembic upgrade head`).
2. Admin account bootstrapped (`python -m app.seed` or `python -m app.create_admin`).
3. FastAPI backend server running on `http://127.0.0.1:8000` (with `EMAIL_VERIFICATION_REQUIRED=false` during automated multi-actor test runs so ephemeral test accounts can log in directly):
   ```bash
   uvicorn app.main:create_app --factory --port 8000
   ```

### Running Tests
From this `testing/` directory:

```bash
# Install dependencies (or pip install -r ../requirements.txt)
pip install -r requirements-tester.txt

# Run all API tests (functional + independent)
pytest -v --tb=short

# Run functional test suite only
pytest api_functional/ -v

# Run independent edge case and state transition tests
pytest api_independent/test_edge_cases_security.py api_independent/test_state_transitions.py -v

# Run multi-role end-to-end scenarios (213 tests)
pytest api_independent/scenarios/ -v
```

### Running Postman Verification
```bash
newman run api_independent/postman_results/rockstarz_api_collection.postman_collection.json
```

---

## 3. Test Suites & Visual Evidence

### 3.1 Setup, Health & Authentication
![Health and Setup Test Evidence 1](images/health_auth_img1.png)
*Figure 1: Health check and registration API testing.*

![Health and Setup Test Evidence 2](images/health_auth_img2.png)
*Figure 2: Session management, token authentication, and bearer validations.*

---

### 3.2 Role-Based Access Control (RBAC) Matrix
![RBAC Test Evidence 1](images/rbac_auth_img1.png)
*Figure 3: RBAC permission matrix checks across anonymous, student, mentor, and admin.*

![RBAC Test Evidence 2](images/rbac_auth_img2.png)
*Figure 4: Role boundary enforcement across all endpoints.*

---

### 3.3 Profiles & Guidance Areas
![Profiles Test Evidence 1](images/profile_test_img1.png)
*Figure 5: Profile creation, validation, and update handling.*

![Profiles Test Evidence 2](images/profile_test_img2.png)
*Figure 6: Guidance area mappings and admin verification workflow.*

---

### 3.4 Mentor Discovery & Matching
![Mentor Discovery Evidence 1](images/mentor_test_img1.png)
*Figure 7: Filtered mentor search and availability sorting.*

![Mentor Discovery Evidence 2](images/mentor_test_img2.png)
*Figure 8: Guidance overlap match score calculation.*

---

### 3.5 Mentoring Requests & Relationship Lifecycle
![Relationships Test Evidence 1](images/relationships_img1.png)
*Figure 9: Request creation, duplicate prevention, and accept/reject flows.*

![Relationships Test Evidence 2](images/relationships_img2.png)
*Figure 10: Mentoring relationship lifecycle and capacity management.*

---

### 3.6 Goals, Activities, Feedback & Notifications
![Goals and Engagement Evidence 1](images/goals_test_img1.png)
*Figure 11: Collaborative goal creation and activity logging.*

![Goals and Engagement Evidence 2](images/goals_test_img2.png)
*Figure 12: Feedback exchange, rating enforcement (1-5), and notifications.*

---

### 3.7 End-to-End Multi-Role Scenarios
![Scenario Test Evidence 1](images/scenario_screenshot0.png)
*Figure 13: End-to-end scenario test suite execution.*

![Scenario Test Evidence 2](images/scenario_screenshot1.png)
*Figure 14: Comprehensive scenario pass results.*

![Scenario Test Evidence 3](images/scenario_screenshot2.png)
*Figure 15: Concurrency, capacity limits, and multi-role journeys.*

---

### 3.8 M4.1–M4.6 Communication, Calendar, Verification, Support & E2E Extensions

Additional integration and regression suites added and verified (`323 passed` across `testing/api_functional/` and `testing/api_independent/`):
- `testing/api_functional/test_m4_communication_calendar_support.py` (`5` tests): participant messaging, Jitsi/Google Calendar/`.ics` session scheduling, unified calendar, student shortlisting, support query lifecycle + `CLOSED` lock, streaming CSV exports, community experiences, forgot/reset password, and multi-admin creation.
- `testing/api_independent/scenarios/test_m4_e2e_workflows.py` (`4` E2E tests): `ONE_TIME` capacity exemption + auto-completion after first session, closest-upcoming session ordering + 5-min reminder triggers, agenda chat tagging, mentor-only goal/meet controls, 2-way support chat reopen (`RESOLVED -> OPEN`) & `CLOSED` lock, public experience `>= 3.0` filter, and CSV export verification.
- Updated regression suites (`test_requests.py`, `test_capacity_and_lifecycle.py`, `test_rbac_matrix.py`, `test_goals_activities_feedback.py`, `test_goals_activities_feedback_notifications.py`, `test_state_transitions.py`) validating single active mentor/request enforcement, mentor-only completion vs. student early leave, and mentor-only goal/session scheduling.
