<p align="center">
  <img src="logo-with-tagline.png" alt="Rock Starz — Dazzling Towards Destiny" width="380" />
</p>

# Rock Starz – Student Mentoring and Career Support Platform

> **Team**: Team Rock Starz (`SE-SEP2026-Team-046`)  
> **Course Project**: Software Engineering (`SE-SEP2026`)  
> **Version / Release**: `v1.0.0` | **Live Deployed Platform**: [`https://rockstarz.tech`](https://rockstarz.tech)  
> **Platform Target**: IITM BS Degree Students  
> **Quick Setup & Run Guide**: [`SETUP.md`](SETUP.md) | **Docker**: [`DOCKER.md`](DOCKER.md) | **CI/CD**: [`CI_CD.md`](CI_CD.md) | **User Guide**: [`docs/user-guide/README.md`](docs/user-guide/README.md)

---

## 1. Executive Summary

**Rock Starz** is an end-to-end web platform designed to bridge the guidance gap for online learners in the IITM BS degree programme. Because students study remotely from all over India and the world, they often lack direct access to alumni, senior professionals, researchers, and mentors with relevant career experience.

Rock Starz complements academic learning with structured, purpose-driven career support:
- **Students** discover vetted mentors, send bounded 48-hour mentoring requests, track goal milestones, and log engagement activities.
- **Mentors** (alumni, industry professionals, research scholars, entrepreneurs, faculty) define their capacity limits, accept mentees, and provide guidance without risk of meeting fatigue.
- **Administrators** monitor system-wide aggregate health, verify mentor credentials, manage guidance areas, and resolve reports—while respecting privacy by never viewing private mentoring dialogue.

---

## 2. System Architecture & Tech Stack

The platform is designed around a decoupled, modern client-server architecture:

```
┌─────────────────────────────────────────────────────────────┐
│                    Frontend (React 18.3)                    │
│     Vite 5 · Tailwind CSS 3 · React Router 6 · Motion 11    │
│   React Hook Form · Zod · Lucide React · Sonner · Recharts  │
└──────────────────────────────┬──────────────────────────────┘
                               │ REST APIs (/api/v1)
                               │ Bearer JWT Authentication
┌──────────────────────────────▼──────────────────────────────┐
│                   Backend (FastAPI 0.163)                   │
│     Python 3.12 · Uvicorn · Pydantic v2 · PyJWT · Argon2    │
│    SQLAlchemy 2.0 · Alembic · SMTP HTML Mailer · Jitsi/ICS  │
└──────────────────────────────┬──────────────────────────────┘
                               │ psycopg 3 (Connection Pooling)
┌──────────────────────────────▼──────────────────────────────┐
│                 PostgreSQL 16-alpine Database               │
│   19 Relational Tables · JSONB & Binary Media · Row Locks   │
└─────────────────────────────────────────────────────────────┘
```

### Component Architecture Overview

![Component Architecture](docs/component-architecture/component-architecture.png)
*Detailed architecture documentation: [`docs/component-architecture/component-architecture.md`](docs/component-architecture/component-architecture.md)*

### Technology Stack Summary

| Layer | Technologies | Key Highlights |
|---|---|---|
| **Frontend** | React 18.3, Vite 5.4, Tailwind CSS 3.4, React Router 6.28, Motion 11.15, Lucide React, React Hook Form + Zod, Recharts 2.13, Sonner, date-fns | Single Page Application (SPA), role-based protected routes, logo-branded animated page transitions, dual matching toggle, resume analyzer UI, admin insights & announcements, error-boundary & 404 fail-safes. |
| **Backend** | FastAPI 0.163, Python 3.12, Uvicorn 0.54, Pydantic v2, Pydantic Settings, PyJWT 2.15, `pwdlib[argon2]`, `python-multipart`, `email-validator`, `pypdf` 7.0 | Asynchronous REST API, strict schema validation, Argon2 password hashing, TF-IDF intelligent mentor matching, PDF/URL resume skill-gap analyzer, statistical admin insights, broadcast announcements, and streaming CSV exports. |
| **Communication & Scheduling** | Python `smtplib` (TLS), `email.mime` HTML/CID Templates, Jitsi Meet (`meet.jit.si`), Google Calendar Intent URLs, RFC-5545 `.ics` invites | Centered violet-themed HTML emails with inline `logo.png` (`cid:rockstarz-logo`), 6-digit OTP email verification & password resets, instant `.ics` calendar attachments, and dynamic `FRONTEND_URL` / `CONTACT_EMAIL` links. |
| **Database** | PostgreSQL 16, SQLAlchemy 2.0, `psycopg` 3.3, Alembic 1.20 | Normalized relational ER schema (**19 tables**, migrations `0001`–`0012`), binary media storage (`uploaded_files`), `JSONB` multi-degree & social links, and row-level capacity/single-mentor locks. |
| **Containerization & CI/CD** | Docker (multi-stage Python 3.12 & Nginx/Node 20), Docker Compose, GitHub Actions, Dependabot | Reproducible multi-service Compose stack with healthchecks, automated CI frontend build, backend unit tests, live Postgres API integration pipeline, nightly Alembic/CI maintenance, and automated dependency updates. |
| **Testing** | Pytest 9.2, HTTPX 0.29, Postman / Newman, Schema Contract Check | **81** backend unit/regression tests (`backend/tests/`), **323** live API functional, security & independent E2E scenarios (`testing/`), plus frontend/backend schema contract verification. |

---

## 3. Database Design & Entity Relationship

The database enforces integrity through relational constraints, foreign keys, and enumerated domain types.

![Database Design](docs/database-design/database-design.png)
*Detailed database documentation: [`docs/database-design/database-design.md`](docs/database-design/database-design.md)*  
*SQL constraint specifications: [`docs/database-design/postgresql-constraints.sql`](docs/database-design/postgresql-constraints.sql)*

### UML Class Diagram
![UML Class Diagram](docs/uml-class-diagram/uml-class-diagram.png)
*Detailed class structure: [`docs/uml-class-diagram/uml-class-diagram.md`](docs/uml-class-diagram/uml-class-diagram.md)*

---

## 4. Key User Journeys & Business Rules

1. **Mentor Verification**:
   - Mentors self-register and populate professional credentials.
   - Mentor profiles remain `PENDING` and hidden from public/student search until reviewed and approved by an administrator.
2. **Discovery & Smart Matching**:
   - Students filter mentors by guidance area, industry, experience, and current availability.
   - Relevance ranking compares the student's guidance preferences with the mentor's expertise.
3. **Structured Request Lifecycle & Single Active Mentor (48h Auto-Expiry)**:
   - Students may hold at most **one `PENDING` request across all mentors** at a time and at most **one open (`ACTIVE` or `PAUSED`) mentor**, enforced with student/mentor row locks.
   - Pending requests automatically expire after 48 hours if unanswered (or when rejected/cancelled), freeing the student to approach another mentor.
4. **Long-Term Capacity vs. One-Time Conversations (`ONE_TIME` vs `LONG_TERM`)**:
   - Mentors configure a maximum long-term mentee capacity (`max_mentees`), verified via row-level locking (`with_for_update`).
   - **`LONG_TERM`** mentoring occupies a capacity slot and supports full mentor-managed Goal milestones; **`ONE_TIME`** conversations are exempt from `max_mentees` slots, hide multi-step goal tracking, and automatically mark `COMPLETED` once the first session finishes.
   - Only mentors can create/update Goals, schedule Meets, or mark a relationship `COMPLETED`; students can leave an open relationship early (`CLOSED`).
5. **Communication, Agenda Chat, Meet Scheduling & Reminders**:
   - Active/paused mentoring pairs use a floating **Agenda Chat Popup** (alongside workspace chat), mentor-scheduled `VIDEO`, `CALL`, or `CHAT` sessions sorted closest-upcoming first → recent-past in reverse (with Jitsi Meet rooms, 1-click Google Calendar template links, downloadable `.ics` invites, and shared session notes), in-site toast + DB reminders **5 minutes before and at session start**, and a unified monthly Calendar with direct workspace navigation.
   - Branded HTML emails (with centered Rock Starz violet layout, inline `cid:rockstarz-logo`, `.ics` attachment, dynamic `FRONTEND_URL` links, and Admin support footer) dispatch via SMTP (`MAIL_ENABLED=true`).
6. **Privacy-First Administration, Staff Onboarding & Support Chat**:
   - Administrators monitor aggregate trends, export non-blocking CSV reports, collaborate on 2-way **Support Queries** (user replies reopen `RESOLVED` tickets to `OPEN`, while `CLOSED` tickets lock with HTTP `409`), and add verified Admin staff accounts (`PROGRAMME_ADMIN`, `PROGRAMME_COORDINATOR`, `PLACEMENT_TEAM`, `FACULTY_ADVISOR`, `SYSTEM_ADMIN`), without reading private mentoring chats or goal notes.

---

## 5. Repository Structure & Documentation Map

```text
SE-SEP2026-Team-046/
├── backend/                  # FastAPI + SQLAlchemy backend service
│   ├── alembic/              # Database migration versions (0001 to 0012)
│   ├── app/                  # Application source code (auth, models, communication, mailer, ai_features, seed)
│   ├── tests/                # Unit, security, and verification tests
│   └── README.md             # Backend setup & API documentation
├── frontend/                 # React 18 + Vite frontend SPA
│   ├── public/               # Brand symbols and tagline assets
│   ├── src/                  # Components, pages, contexts, services, optional offline mock server
│   └── README.md             # Frontend application and run instructions
├── testing/                  # Centralized test suites & evidence
│   ├── api_functional/       # Functional & end-to-end API suites (M1–M4)
│   ├── api_independent/      # Black-box, security, and edge-case tests
│   ├── images/               # Execution test run evidence
│   └── README.md             # Testing suite documentation
├── docs/                     # Project milestone documentation & design artifacts
│   ├── automation/           # Email OTP, SMTP, Jitsi Meet, .ics & GitHub Actions docs
│   ├── backend/              # API specifications, DB schema, and deployment guides
│   ├── component-architecture/
│   ├── database-design/
│   ├── deployment/           # Docker & CI/CD operational guides
│   ├── frontend/             # Frontend design & integration documentation
│   ├── intelligent-features/ # Dual TF-IDF matching, resume analyzer, admin advisor & announcements
│   ├── gantt-chart/          # Project schedule and timeline
│   ├── kanban-board/         # Sprint planning and issue tracking boards
│   ├── scrum-planning/       # Sprint breakdowns and role responsibilities
│   ├── testing/              # Formal audit and M4.1–M4.2 integration reports
│   ├── uml-class-diagram/    # System domain and class models
│   └── user-guide/           # End-user guides for Students, Mentors & Administrators
├── CONTRIBUTING.md           # Contribution guidelines and fork/PR branching strategy
├── SETUP.md                  # Full local, Docker, Admin & Email OTP setup instructions
├── DOCKER.md                 # Docker multi-container setup and guide
├── CI_CD.md                  # GitHub Actions CI pipeline and troubleshooting
├── CODEOWNERS                # Component ownership
├── logo-with-tagline.png     # Full Rock Starz brand logo with tagline (README banner)
└── logo-symbol.png           # Rock Starz symbol icon asset
```

### Key Documentation References
- **Setup & Run Guide**: [`SETUP.md`](SETUP.md)
- **Role-Based User Guide (Student / Mentor / Admin)**: [`docs/user-guide/README.md`](docs/user-guide/README.md)
- **API Specification**: [`docs/backend/api-specification.md`](docs/backend/api-specification.md)
- **Backend Guide**: [`backend/README.md`](backend/README.md) & [`docs/backend/README.md`](docs/backend/README.md)
- **Frontend Guide**: [`frontend/README.md`](frontend/README.md) & [`docs/frontend/README.md`](docs/frontend/README.md)
- **Database & Schema**: [`docs/backend/database.md`](docs/backend/database.md) & [`docs/database-design/database-design.md`](docs/database-design/database-design.md)
- **Automation (Mail, OTP, Meet & Calendar)**: [`docs/automation/README.md`](docs/automation/README.md)
- **Intelligent Features & Announcements**: [`docs/intelligent-features/README.md`](docs/intelligent-features/README.md)
- **Testing & Integration Reports**: [`testing/README.md`](testing/README.md) & [`docs/testing/m4-1-and-m4-2-integration-report.md`](docs/testing/m4-1-and-m4-2-integration-report.md)
- **Docker & Deployment Guide**: [`DOCKER.md`](DOCKER.md) & [`docs/deployment/README.md`](docs/deployment/README.md)
- **CI/CD Pipeline**: [`CI_CD.md`](CI_CD.md)
- **Scrum & Sprint Planning**: [`docs/scrum-planning/scrum-planning.md`](docs/scrum-planning/scrum-planning.md) & [`docs/kanban-board/kanban-board.md`](docs/kanban-board/kanban-board.md)

---

## 6. Testing Suite & Quality Evidence

The test suite validates compliance with functional requirements, state transitions, capacity constraints, and RBAC rules:

![Authentication & Setup Test Run](testing/images/health_auth_img1.png)
*Figure: Health check and user registration functional test suite execution.*

![RBAC Authorization Validation](testing/images/rbac_auth_img1.png)
*Figure: Comprehensive RBAC matrix validation across Anonymous, Student, Mentor, and Admin roles.*

---

## 7. Team Roles & Ownership

| Name | Role | Core Ownership |
|---|---|---|
| **Lalithkishore** | Frontend Developer | React application, UI integration, client-side routing & state, integration bugfixes. |
| **Yash** | Backend Developer | FastAPI endpoints, SQLAlchemy ORM models, Alembic migrations, database tuning. |
| **Lalithya** | Tester | Automated test suites, integration test verification, contract testing, quality audits. |
| **Shriyash** | Code Reviewer & DevOps | Docker containerization, GitHub Actions CI/CD pipelines, AWS infrastructure, code review. |
| **Gautham R.** | Product Manager & Scrum Master | Milestones coordination, acceptance criteria validation, end-to-end user acceptance testing, AWS deployment planning. |
