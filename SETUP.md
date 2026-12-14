# Rock Starz — Complete Setup & Run Guide

Step-by-step instructions to set up and run the **Rock Starz** full-stack platform locally (PostgreSQL + FastAPI + React/Vite) or with Docker Compose, run automated tests, and collaborate via GitHub forks and pull requests.

> **Important (Public Repository Notice):** Real database credentials, JWT signing secrets, SMTP/OAuth keys, and default administrator emails/passwords are intentionally excluded from this public repository. Obtain the exact `backend/.env` and `frontend/.env` values directly from your team maintainer before running Step 2 and Step 4.

---

## 1. Prerequisites

| Tool | Required Version | Purpose |
|---|---|---|
| **Python** | `3.12+` | FastAPI backend, Alembic migrations, Pytest suite |
| **Node.js & npm** | `20+` | React 18 + Vite 5 frontend SPA |
| **PostgreSQL** | `14+` | Relational database (`DATABASE_URL` in `backend/.env`) |
| **Docker & Docker Compose** | Optional (`v2+`) | Containerized full stack (`DOCKER.md`) |

---

## 2. Local Full-Stack Setup (Windows / macOS / Linux)

### Step 1 — Prepare a Local PostgreSQL Database

Create a dedicated PostgreSQL user and database (replace `<db_user>`, `<db_password>`, and `<db_name>` to match your `DATABASE_URL`):

```sql
CREATE ROLE <db_user> WITH LOGIN PASSWORD '<db_password>';
CREATE DATABASE <db_name> OWNER <db_user>;
```

### Step 2 — Create `backend/.env` (Private Team Configuration)

Copy `backend/.env.example` to `backend/.env` and populate it with the configuration shared by the team maintainer (do **not** commit `.env` files to Git):

```env
DATABASE_URL=postgresql+psycopg://<db_user>:<db_password>@127.0.0.1:5432/<db_name>
# Optional local PostgreSQL fallback when primary DATABASE_URL (e.g. AWS RDS) is unreachable
FALLBACK_DATABASE_URL=
CORS_ORIGINS=["http://localhost:5173","http://127.0.0.1:5173"]
JWT_SECRET=<min_32_byte_secret>
JWT_EXPIRY_MINUTES=60

# Initial Verified Administrator Accounts (configured privately via .env)
AUTO_BOOTSTRAP=true
DEFAULT_ADMIN_NAME=Programme Admin
DEFAULT_ADMIN_EMAIL=<primary_admin_email>
DEFAULT_ADMIN_PASSWORD=<primary_admin_password>
DEFAULT_ADMIN_STAFF_TYPE=PROGRAMME_ADMIN

SECONDARY_ADMIN_NAME=Programme Coordinator
SECONDARY_ADMIN_EMAIL=<secondary_admin_email>
SECONDARY_ADMIN_PASSWORD=<secondary_admin_password>
SECONDARY_ADMIN_STAFF_TYPE=PROGRAMME_COORDINATOR

FRONTEND_URL=http://localhost:5173
CONTACT_EMAIL=contact@rockstarz.dev
MEETING_BASE_URL=https://meet.jit.si
CALENDAR_UID_DOMAIN=rockstarz.dev
EMAIL_VERIFICATION_REQUIRED=true
```

Optional keys in `backend/.env.example` configure live HTML + embedded-logo SMTP email delivery (`MAIL_ENABLED=true`, `SMTP_*` via Gmail App Password or AWS SES).

### Step 3 — Install Backend Dependencies, Migrate & Seed Reference Data

```bash
cd backend
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS / Linux:      source .venv/bin/activate

pip install -r requirements.txt
pip install -r requirements-dev.txt   # required for running pytest

alembic upgrade head
python -m app.seed
```

`python -m app.seed` inserts **only**:
- The baseline `guidance_areas` catalog (`Career Clarity`, `Entrepreneurship`, `Higher Studies`, `Placements`, `Presenting an Online Degree`, `Research`)
- The configured verified Administrator accounts from `backend/.env` (`DEFAULT_ADMIN_*` and `SECONDARY_ADMIN_*`)

Start the backend API server:

```bash
uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 --reload
```

API health check: `http://127.0.0.1:8000/api/v1/health` · Interactive API docs: `http://127.0.0.1:8000/docs`.

### Step 4 — Configure & Run Frontend (`frontend/.env`)

Copy `frontend/.env.example` to `frontend/.env` (or paste the `.env` snippet provided by your maintainer):

```env
VITE_USE_MOCK=false
VITE_API_URL=http://localhost:8000/api/v1
```

Install dependencies and start Vite:

```bash
cd frontend
npm install
npm run dev
```

Open the local frontend URL printed by Vite (`http://localhost:5173`).

---

## 3. Option B: Docker Compose Setup

Copy `.env.example` to `.env` in the repository root and configure your database and application variables:

```bash
cp .env.example .env

# External PostgreSQL / AWS RDS (starts backend + frontend only, no local db container):
docker compose up -d --build

# Local development with containerized PostgreSQL (starts db + backend + frontend):
docker compose --profile local-db up -d --build
```

See [`DOCKER.md`](DOCKER.md) and [`docs/deployment/README.md`](docs/deployment/README.md) for container networking, AWS EC2 + RDS deployment, persistence, and troubleshooting.

---

## 4. First Login, Email OTP Verification & Adding Admins

1. **Default Administrators:** Sign in at `/login` using either administrator email and password configured in your local `backend/.env` (`Programme Admin` or `Programme Coordinator`). Default and admin-created accounts are marked `email_verified = true` automatically.
2. **Adding Additional Admins:** Signed-in Admins can open **User Management** (`/admin/users`) and click **Add Admin** to create extra verified staff accounts (`PROGRAMME_ADMIN`, `PROGRAMME_COORDINATOR`, `PLACEMENT_TEAM`, `FACULTY_ADVISOR`, or `SYSTEM_ADMIN`).
3. **Student & Mentor Registration (Email OTP):** When `EMAIL_VERIFICATION_REQUIRED=true`, new Students and Mentors are redirected to `/verify-email` to confirm a 6-digit OTP code.
   - With `MAIL_ENABLED=false` locally, copy the 6-digit code from the `[MAIL PREVIEW]` log line in the `uvicorn` terminal.
   - With `MAIL_ENABLED=true`, the OTP arrives via your configured SMTP server.
4. **Resetting the Local Database to Clean Scratch State (PowerShell):**

```powershell
python -c "from pathlib import Path; import psycopg; env = dict(l.split('=',1) for l in Path('backend/.env').read_text().splitlines() if '=' in l and not l.startswith('#')); c = psycopg.connect(env['DATABASE_URL'].replace('postgresql+psycopg://','postgresql://')); tbls = [r[0] for r in c.execute(\"SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename != 'alembic_version'\").fetchall()]; c.execute(f'TRUNCATE TABLE {\", \".join(tbls)} RESTART IDENTITY CASCADE'); c.commit()"
cd backend; python -m app.seed
```

---

## 5. Running Automated Test Suites

### Backend Unit & Contract Tests

```bash
cd backend
pytest -v
```

### Live Integration Tests (`testing/`)

Stop any manually running server (or ensure `BASE_URL`, `ADMIN_EMAIL`, and `ADMIN_PASSWORD` target your running test backend with `EMAIL_VERIFICATION_REQUIRED=false` for legacy registration tests):

```bash
cd testing
pytest -v
```

### Frontend Production Build Check

```bash
cd frontend
# Bash:       VITE_USE_MOCK=false npm run build
# PowerShell: $env:VITE_USE_MOCK='false'; npm run build
```

---

## 6. Fork & Pull Request Workflow

1. Keep `origin` pointed at your personal fork and `upstream` pointed at the team repository.
2. Branch off `upstream/main`, test locally, push to `origin`, and open a Pull Request targeting `upstream`'s `main` branch.
3. Never commit `backend/.env`, `frontend/.env`, database dumps, or real credentials. See [`CONTRIBUTING.md`](CONTRIBUTING.md) and [`CI_CD.md`](CI_CD.md) for branch naming and CI workflow checks.
