# Milestones 4.1 & 4.2 — Frontend–Backend Integration & Defect Resolution Report

**Branch:** `feature/frontend-backend-integration` (synced with upstream `main` M4.3 Docker & M4.4 GitHub Actions)  
**Date:** 10 December 2026  

---

## 1. Integration Configuration Summary

| Component | Configuration & Integration Mechanism |
| --- | --- |
| **Frontend API Client** (`frontend/src/api/client.js`, `frontend/.env`) | `VITE_USE_MOCK=false`, `VITE_API_URL=http://127.0.0.1:8000/api/v1` (in Docker/Nginx: reverse-proxied via `/api/` with `client_max_body_size 10m;`). Attaches JWT Bearer token and exposes non-blocking `downloadProtectedFile` & `openProtectedFile`. |
| **Authentication & Security** (`backend/app/auth.py`, `backend/app/config.py`) | JWT Bearer sessions backed by `auth_sessions` in PostgreSQL; email OTP verification (`/auth/send-verification`, `/auth/verify-email`), forgot/reset password (`/auth/forgot-password`, `/auth/reset-password`), and `.env`-driven optional admin bootstrap (`AUTO_BOOTSTRAP`, `DEFAULT_ADMIN_*`). |
| **PostgreSQL Database** | Local PostgreSQL 16 (`rockstarz_dev`) & Docker Compose (`postgres:16-alpine`), migrated via Alembic `0001` through `0011 (head)`. |
| **Email & Calendar Sync** (`backend/app/mailer.py`, `backend/app/communication.py`) | Non-blocking background HTML + embedded-logo SMTP mailer + RFC-5545 `.ics` calendar invites (`MAIL_ENABLED=false` safely previews in server logs when SMTP is unset), 1-click Google Calendar template links, session start reminders, and deterministic Jitsi video rooms. |
| **Scope Cleanup** | Experimental AI/ML draft endpoints and complex Google Cloud OAuth were removed prior to finalization to keep deployment simple via AWS/Gmail SMTP and `.ics`/Jitsi links. |

---

## 2. Defects Identified & Resolved (M4.1 & M4.2)

| ID | Defect / Gap Found During Integration | Root Cause | Resolution |
| --- | --- | --- | --- |
| **D1** | Mentor signup returned HTTP `422` (`roll_number` too short) | Frontend always included `roll_number: ""` in `/auth/register` body for mentors | Frontend sends role-specific registration payloads |
| **D2** | Login returned HTTP `422` (`email` invalid string, `password` required) | Form passed the entire object as the first argument to `login(d)` | Updated call to `login(d.email, d.password)` |
| **D3** | Notification types/references added in `0009` (`SUPPORT_QUERY_UPDATED`, `SUPPORT_QUERY`) failed in PostgreSQL with `StringDataRightTruncation` (`500`) | `0005` `sa.Enum(..., native_enum=False)` sized `notification_type` to `VARCHAR(20)` and `reference_type` to `VARCHAR(12)` | Added migration `0010` widening `notification_type` and `reference_type` to `VARCHAR(50)` |
| **D4** | Missing `python-multipart` in repo root `requirements.txt` & mismatched `frontend/package-lock.json` vs upstream `main` CI | Local M4.2 added `UploadFile` (`python-multipart==0.0.34`) and `motion` while root files tracked Sprint 1/M4.4 baseline | Aligned root `requirements.txt`, `backend/requirements-dev.txt`, `frontend/package-lock.json`, and added `client_max_body_size 10m;` to `frontend/nginx.conf` |
| **D5** | Clicking notifications did not navigate; Settings email toggle had no backend email handler; transient network errors could wipe auth state | `NotificationBell`/`Notifications` ignored `reference_type`/`reference_id`; backend lacked mailer; `AuthContext.refresh()` cleared tokens on all errors | Added notification routing, SMTP/`.ics` mailer, cross-tab token sync, `ErrorBoundary`, `NotFound` route, and `401/403`-only token clearing |
| **D6** | `mockServer.js` lacked handlers for shortlist, chat, sessions, calendar, support queries, and insights | Routes added in M4.2 integration backend were missing from mock fallback | Added matching mock fallback routes to `frontend/src/api/mockServer.js` |

---

## 3. Regression & Verification Evidence (Updated 11 Dec 2026)

- **Backend Unit Suite (`cd backend && python -m pytest -v`):** `72 passed` (includes `test_auth.py`, `test_health.py`, `test_mentor_discovery.py`, `test_mentoring.py`, `test_mentoring_engagement.py`, `test_profiles_and_guidance.py`, `test_communication_and_verification.py`).
- **Live PostgreSQL Testing Suites (`cd testing && pytest -v --tb=short`):** `323 passed` (`100` checks in `testing/api_functional/`, `10` root security/transition checks in `testing/api_independent/`, and `213` end-to-end scenario checks in `testing/api_independent/scenarios/` including `test_m4_e2e_workflows.py`).
- **Email OTP Gate & Default Admins Check:** Confirmed bootstrapped Admin accounts (`PROGRAMME_ADMIN` and `PROGRAMME_COORDINATOR` from `backend/.env`) sign in (`200 OK`, `email_verified: true`), and `/meta` reports `email_verification_required: true`.
- **M4.2 End-to-End Live PostgreSQL Smoke Check:** Verified `shortlist`, `relationships/{id}/messages`, `relationships/{id}/sessions`, Jitsi URL fallback, `PATCH /sessions/{id}`, `/sessions/{id}/ics` (`BEGIN:VCALENDAR`), `/calendar/events`, `/notifications/session-reminders`, `POST /support/queries` & 2-way query chat, `/admin/exports/relationships`, `/exports/mentoring`, `/auth/forgot-password`, and `POST /admin/users` (`200`/`201`).
- **Frontend Production Build (`cd frontend && VITE_USE_MOCK=false npm run build`):** Built cleanly into `frontend/dist/`.

---

## 4. Recorded Unresolved / Deferred Limitations

1. **AI/ML/DL/LLM Features (Excluded by Scope):** Semantic transformer matching, RAG assistant, resume skill-gap extraction, and LLM advisory prose were omitted to avoid unnecessary complexity before AWS deployment.
2. **Production Deployment Environment:** Production AWS RDS, AWS SES/SMTP credentials (`MAIL_ENABLED=true`), and public HTTPS domain (`FRONTEND_URL`) activate in Milestone 4.5. Locally, Gmail App Password SMTP, `.ics` calendar downloads, prefilled 1-click Google Calendar links, Jitsi Meet URLs, and server-log email previews work out-of-the-box.
3. **Local Docker Engine Check:** Docker files (`Dockerfile`, `docker-compose.yml`, `DOCKER.md`, `CI_CD.md`) were synced and aligned for CI; local Docker Desktop/Engine was not installed on the verification Windows host, so container runtime validation happens on GitHub Actions (`ubuntu-latest`) and AWS in M4.5.
