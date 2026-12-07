# Rock Starz – Student Mentoring and Career Support Platform

> **Team**: Team Rock Starz (`SE-SEP2026-Team-046`)  
> **Course Project**: Software Engineering (`SE-SEP2026`)  
> **Platform Target**: IITM BS Degree Students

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
┌────────────────────────────────────────────────────────┐
│                   Frontend (React 18)                  │
│       Vite 5 · Tailwind CSS 3 · React Router 6         │
│          React Hook Form · Zod · Sonner · Recharts     │
└───────────────────────────┬────────────────────────────┘
                            │ REST APIs (/api/v1)
                            │ Bearer JWT Authentication
┌───────────────────────────▼────────────────────────────┐
│                   Backend (FastAPI)                    │
│      Python 3.12 · Uvicorn · Pydantic v2 · PyJWT       │
│               SQLAlchemy 2.0 ORM · Alembic             │
└───────────────────────────┬────────────────────────────┘
                            │ psycopg (Connection Pooling)
┌───────────────────────────▼────────────────────────────┐
│                 PostgreSQL 14+ Database                │
│    Relational Schema · Constraints · Foreign Keys      │
└────────────────────────────────────────────────────────┘
```

### Component Architecture Overview

![Component Architecture](docs/component-architecture/component-architecture.png)
*Detailed architecture documentation: [`docs/component-architecture/component-architecture.md`](docs/component-architecture/component-architecture.md)*

### Technology Stack Summary

| Layer | Technologies | Key Highlights |
|---|---|---|
| **Frontend** | React 18, Vite 5, Tailwind CSS 3, React Router v6 | Single Page Application (SPA), role-based protected routes, accessible UI components, zero UI libraries (custom Tailwind), Recharts visualizations. |
| **Backend** | FastAPI, Python 3.12, Uvicorn, Pydantic v2 | High-performance asynchronous API, declarative schema validation, Argon2 password hashing, stateless JWT session tracking, background expiry worker. |
| **Database** | PostgreSQL 14+, SQLAlchemy 2.0, Alembic | Fully normalized relational ER schema (12 tables), database-level unique constraints, transaction-level capacity locks. |
| **Testing** | Pytest, HTTPX, Postman / Newman | Comprehensive functional, unit, RBAC matrix, and scenario-based multi-role integration test suites. |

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
3. **Structured Request Lifecycle (48h Auto-Expiry)**:
   - Students submit requests with a clear message and goal objective. Only one pending request is permitted per student-mentor pair.
   - Pending requests automatically expire after 48 hours if unanswered, freeing students to approach another mentor.
4. **Capacity Protection**:
   - Mentors configure a maximum mentee capacity (e.g. 2 or 3 mentees).
   - Both `ACTIVE` and `PAUSED` relationships consume capacity. The backend uses row-level locking (`with_for_update`) during request acceptance to prevent race conditions or overbooking.
5. **Goal Tracking & Activities**:
   - Mentors and students collaborate on goals (`TODO`, `IN_PROGRESS`, `DONE`) and log interactions (`MEETING`, `RESUME_REVIEW`, `MOCK_INTERVIEW`, `CHECK_IN`, `OTHER`).
6. **Privacy-First Administration**:
   - Administrators monitor aggregate trends (registrations, acceptance rate, area demand, capacity utilization) without access to private mentoring chat, notes, or goal titles.

---

## 5. Repository Structure & Documentation Map

```text
SE-SEP2026-Team-046/
├── backend/                  # FastAPI + SQLAlchemy backend service
│   ├── alembic/              # Database migration versions (0001 to 0006)
│   ├── app/                  # Application source code (auth, models, routers, seed)
│   ├── tests/                # Unit and mock tests
│   └── README.md             # Backend setup & API documentation
├── frontend/                 # React 18 + Vite frontend SPA
│   ├── src/                  # Components, pages, contexts, services, mock server
│   └── README.md             # Frontend prototype and run instructions
├── testing/                  # Centralized test suites & evidence
│   ├── api_functional/       # Functional test suite (95 tests)
│   ├── api_independent/      # Black-box, security, and edge-case tests
│   ├── images/               # Execution test run evidence
│   └── README.md             # Testing suite documentation
├── docs/                     # Project milestone documentation & design artifacts
│   ├── backend/              # API specifications and deployment guides
│   ├── component-architecture/
│   ├── database-design/
│   ├── frontend/             # Frontend design documentation
│   ├── gantt-chart/          # Project schedule and timeline
│   ├── kanban-board/         # Sprint planning and issue tracking boards
│   ├── scrum-planning/       # Sprint breakdowns and role responsibilities
│   ├── testing/              # Formal audit and test reports
│   └── uml-class-diagram/    # System domain and class models
├── CONTRIBUTING.md           # Contribution guidelines and branching strategy
├── DOCKER.md                 # Docker multi-container setup and guide
├── CI_CD.md                  # GitHub Actions CI pipeline and troubleshooting
└── CODEOWNERS                # Component ownership
```

### Key Documentation References
- **API Specification**: [`docs/backend/api-specification.md`](docs/backend/api-specification.md)
- **Backend Guide**: [`backend/README.md`](backend/README.md) & [`docs/backend/backend.md`](docs/backend/backend.md)
- **Frontend Guide**: [`frontend/README.md`](frontend/README.md) & [`docs/frontend/frontend.md`](docs/frontend/frontend.md)
- **Database & Schema**: [`docs/backend/database.md`](docs/backend/database.md) & [`docs/database-design/database-design.md`](docs/database-design/database-design.md)
- **Testing Reports**: [`testing/README.md`](testing/README.md) & [`docs/testing/api-testing-report.md`](docs/testing/api-testing-report.md)
- **Docker Guide**: [`DOCKER.md`](DOCKER.md)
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
