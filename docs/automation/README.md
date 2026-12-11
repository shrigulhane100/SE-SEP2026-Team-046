# Platform & Workflow Automation Guide

Documentation covering **Mailings & Email Verification**, **Calendar & Meet Scheduling**, **Background Workers**, **Streaming Exports**, and **GitHub Actions Automations** in **Rock Starz** (`SE-SEP2026-Team-046`).

---

## 1. Automated Mailings & Email Verification (`backend/app/mailer.py`, `auth.py`)

### How Mandatory Email Verification Works
1. When `EMAIL_VERIFICATION_REQUIRED=true` in `backend/.env`:
   - **Bootstrapped Administrators** (`DEFAULT_ADMIN_*` and `SECONDARY_ADMIN_*` configured privately in `backend/.env`) are automatically created with `email_verified=true` so programme governance is ready immediately, and additional admins can be added anytime via `POST /api/v1/admin/users`.
   - **Students & Mentors** receive a cryptographically random 6-digit OTP (stored hashed via SHA-256 with a 30-minute expiry window) upon `POST /auth/register`.
   - Unverified Student/Mentor accounts are routed cleanly to `/verify-email` (and blocked at `/auth/login` with HTTP `403` + direct redirect to `/verify-email?email=...` until verified via `POST /auth/verify-email` or `POST /auth/verify-email-code`).
2. **Forgot / Reset Password:** `POST /auth/forgot-password` emails a 30-minute recovery link (`/reset-password?token=...`); `POST /auth/reset-password` updates the Argon2 password hash and revokes all prior `auth_sessions`.
3. **Notification Emails:** Request events, scheduled meets (with `.ics` calendar attachments), and support updates check `should_email_user(user)` against `Settings → Email notifications`.

### Dev Preview vs. Live Branded HTML SMTP
- **`MAIL_ENABLED=false` (Local Dev Default):** No external SMTP server needed; full `[MAIL PREVIEW]` OTP codes and reset tokens print directly in the FastAPI Uvicorn terminal log.
- **`MAIL_ENABLED=true` (Live Mail / Gmail App Password / AWS SES):** Dispatches non-blocking multipart HTML + plain-text emails (`backend/app/templates/email.html`) with inline `cid:rockstarz-logo` PNG attachment, centered violet brand styling, dynamic `FRONTEND_URL` CTA buttons, and Programme Admin footer (`DEFAULT_ADMIN_EMAIL` / `CONTACT_EMAIL`).

---

## 2. Calendar Sync, Meets, `.ics` Invites & Session Reminders (`backend/app/communication.py`, `notifications.py`)

| Automation | Behaviour | Endpoint / UI |
|---|---|---|
| **Auto Video Room Generation** | `VIDEO` sessions scheduled by mentors without a `custom_meeting_url` receive a deterministic Jitsi Meet room (`https://meet.jit.si/rockstarz-rel...`). | `POST /relationships/{id}/sessions` |
| **RFC-5545 `.ics` Invite & Email** | Builds downloadable/attached `METHOD:REQUEST` / `METHOD:CANCEL` `.ics` payloads compatible with Google Calendar, Outlook, and Apple Calendar. | `GET /sessions/{id}/ics` |
| **Google Calendar 1-Click Link** | Generates a prefilled `calendar.google.com/calendar/render` template URL for every session, requiring zero OAuth setup. | Returned on every session card (`Relationship.jsx` & `CalendarPage.jsx`) |
| **Closest-First Session Ordering & Reminders** | Orders meets closest-upcoming first → past reverse, and fires deduplicated in-site notifications + live alerts **5 minutes before** and **at start time**. | `GET /relationships/{id}/sessions`, `POST /notifications/session-reminders` |
| **Unified Task & Meet Calendar** | Aggregates scheduled sessions, goal deadlines, activities, and request expiries into one monthly & agenda feed. | `GET /calendar/events` → `/student/calendar` & `/mentor/calendar` |

---

## 3. Background Request Expiry & Streaming Exports

- **48-Hour Request Expiry Worker ([request_expiry.py](../../backend/app/request_expiry.py)):** Asynchronous background task checks overdue `PENDING` mentoring requests, marks them `EXPIRED`, and dispatches expiry notifications to both participants.
- **Non-Blocking Streaming Exports:** Admin exports (`/admin/exports/{kind}`) and participant exports (`/exports/mentoring`) stream CSV chunks asynchronously without freezing browser tabs or Nginx proxies.

---

## 4. GitHub Actions CI & Repository Automations

- **PR & Push CI ([ci.yml](../../.github/workflows/ci.yml)):** Automated Vite production build, OpenAPI verification (`72` paths), `72` backend unit tests, Alembic single-head validation + migration (`0001`→`0011`), `323` API functional/independent/E2E tests with artifact uploads (`api-test-reports`), and Docker image build checks.
- **Weekly Maintenance ([nightly-maintenance.yml](../../.github/workflows/nightly-maintenance.yml)):** Automated weekly fresh-PostgreSQL Alembic `upgrade head → downgrade base → upgrade head` verification + Python/npm dependency hygiene checks.
- **Dependabot ([dependabot.yml](../../.github/dependabot.yml)):** Automated version updates for backend `pip`, frontend `npm`, Docker base images, and GitHub Actions.

---

## 5. Automation & Mail Evidence (`docs/automation/images/`)

![Email Verification & Branded HTML Mail Delivery](images/mail-preview-otp-log.png)
*Figure 1: Branded Rock Starz HTML OTP / notification email with embedded logo and admin contact footer.*

![Meet Scheduling, Jitsi, Google Calendar & .ics Export](images/meet-jitsi-gcal-ics.png)
*Figure 2: Scheduled mentoring session displaying Join Meet link, Google Calendar link, and `.ics` calendar download.*
