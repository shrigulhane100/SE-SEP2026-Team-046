# Rock Starz Frontend Documentation & Integration Guide

Frontend documentation for the **Student Mentoring and Career Support Platform** (`SE-SEP2026-Team-046`), built with **React 18**, **Vite 5**, **Tailwind CSS 3**, **React Router 6**, and **Motion**.

---

## 1. Documentation Index

- [Complete Frontend Architecture & Modules](frontend.md): Design system, routing map, component inventory, and API contracts.
- [Backend REST API Specification](../backend/api-specification.md): Real backend endpoints consumed when `VITE_USE_MOCK=false`.
- [Automation (Mail, OTP, Meet & Calendar)](../automation/README.md): Frontend flows wired to verification OTPs, Google Calendar / `.ics` sync, and Jitsi sessions.

---

## 2. Live Backend Mode vs. Fallback Mode

| Variable | Default (`frontend/.env`) | Purpose |
|---|---|---|
| `VITE_USE_MOCK` | `false` | Connects directly to the FastAPI backend (`true` only enables offline in-browser demo mode). |
| `VITE_API_URL` | `http://127.0.0.1:8000/api/v1` | FastAPI API root URL (in Docker Nginx, proxied seamlessly via `/api/v1`). |

---

## 3. Integrated Portals & User Flows (M4.1–M4.2)

- **Public & Brand Experience:** Full Rock Starz hero landing banner, branded symbol/tagline page transitions ([PageTransition.jsx](../../frontend/src/components/common/PageTransition.jsx)), half-star (`0.5`) community experience ratings, and mentor directory (`Explore`).
- **Mandatory Email Verification Gate (`/verify-email`):** When `EMAIL_VERIFICATION_REQUIRED=true`, non-admin users who register or attempt login before verifying are routed cleanly to `/verify-email` to submit their 6-digit OTP code.
- **Single Request & Active Mentor Enforcement:** Discover & MentorDetail check active/paused relationships and pending requests so students hold at most one pending request across mentors and one open mentor at a time; `ONE_TIME` chats remain bookable even when long-term slots are full, focus on Meet + Chat + Feedback, and auto-complete after the first completed session.
- **Student & Mentor Communication Hub ([Relationship.jsx](../../frontend/src/pages/shared/Relationship.jsx), [AgendaChatPopup.jsx](../../frontend/src/components/common/AgendaChatPopup.jsx)):** Floating Agenda Chat popup window with topic tagging/filtering, mentor-only Meet & Goal/Task scheduling with a 3-state To Do/In Progress/Done toggle, closest-upcoming session ordering, Jitsi Meet rooms, 1-click Google Calendar link, `.ics` download, shared meeting notes, mentor-only completion vs. student early leave (`CLOSED`), and feedback.
- **Unified Task Calendar & Live Session Reminders ([CalendarPage.jsx](../../frontend/src/pages/shared/CalendarPage.jsx), [SessionReminderMonitor.jsx](../../frontend/src/components/common/SessionReminderMonitor.jsx)):** Interactive 4-tab monthly grid & list (with local timezone matching and direct workspace/request click navigation) plus automatic 5-minute-before and start-time in-site notifications.
- **2-Way Helpdesk & Collapsible Admin Triage ([Support.jsx](../../frontend/src/pages/shared/Support.jsx), [SupportAdmin.jsx](../../frontend/src/pages/admin/SupportAdmin.jsx)):** Expand/collapse issue cards, threaded chat with file/URL attachments, reopen on `RESOLVED` reply, and locked `CLOSED` tickets.
- **Resilience & Failsafes:** Global React [ErrorBoundary.jsx](../../frontend/src/components/common/ErrorBoundary.jsx), custom [NotFound.jsx](../../frontend/src/pages/public/NotFound.jsx), cross-tab `storage` token sync, and non-blocking authenticated CSV downloads ([client.js](../../frontend/src/api/client.js)).

---

## 4. Visual Evidence & UI Walkthroughs (`docs/frontend/images/`)

![Landing Hero & Platform Experiences](images/landing-and-experiences.png)
*Figure 1: Full-screen Rock Starz landing banner and half-star community experience ratings.*

![Registration & Email OTP Verification](images/register-and-email-otp.png)
*Figure 2: Account registration and 6-digit `/verify-email` OTP verification flow.*

![Student Mentor Discovery & Shortlist](images/student-discovery-and-shortlist.png)
*Figure 3: Student mentor discovery filters, match score, availability/one-time actions, and shortlist bookmarking.*

![Mentoring Workspace, Session Scheduling & Agenda Chat](images/relationship-chat-and-meet.png)
*Figure 4: Mentoring workspace showing Meet scheduling, mentor goal progress controls, and Agenda Chat popup.*

![Calendar & Tasks Monthly Grid](images/calendar-monthly-agenda.png)
*Figure 5: Unified interactive monthly calendar and filtered upcoming/session agenda view.*

![Admin Reports, Insights & Support Triage](images/admin-insights-and-support.png)
*Figure 6: Admin analytics insights, CSV exports, and collapsible 2-way support query triage.*
