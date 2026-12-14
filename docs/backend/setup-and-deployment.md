# Backend Setup & Deployment Guide

Step-by-step instructions for configuring, deploying, and operating the **Rock Starz Backend** service.

---

## 1. Prerequisites

Before installing the backend, verify that your environment satisfies:

- **Python:** Version `3.12` or newer (`python --version`)
- **PostgreSQL Database:** PostgreSQL `14` or newer running locally or in Docker (`psql --version`)
- **Package Manager:** `pip` version `24+`

---

## 2. PostgreSQL Provisioning

Connect to PostgreSQL as a superuser (`postgres`) using `psql` or pgAdmin:

```sql
-- 1. Create a dedicated application role
CREATE ROLE rockstarz_app LOGIN PASSWORD 'StrongDbPassword#2026';

-- 2. Create the development database owned by the application role
CREATE DATABASE rockstarz_dev OWNER rockstarz_app;

-- 3. Grant schema permissions
GRANT ALL PRIVILEGES ON DATABASE rockstarz_dev TO rockstarz_app;
```

---

## 3. Environment Installation

From the repository root directory:

```bash
# Navigate to backend directory
cd backend

# Create isolated Python virtual environment
python -m venv .venv

# Activate virtual environment
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Windows Command Prompt:
# .venv\Scripts\activate.bat
# Linux / macOS:
# source .venv/bin/activate

# Install backend dependencies
pip install -r requirements-dev.txt
# Alternatively, from root: pip install -r ../requirements.txt
```

---

## 4. Environment Variables Configuration

Copy the example environment configuration to `.env`:

```bash
cp .env.example .env
```

Open `backend/.env` and configure the following parameters:

| Variable | Required | Example Value | Description |
|---|---|---|---|
| `DATABASE_URL` | **Yes** | `postgresql+psycopg://<db_user>:<db_password>@127.0.0.1:5432/<db_name>` | PostgreSQL connection string using the psycopg3 driver (append `?sslmode=require` for AWS RDS). Special characters in passwords must be URL-encoded. |
| `FALLBACK_DATABASE_URL` | No | *(empty on EC2)* | Optional local PostgreSQL URL used automatically if primary `DATABASE_URL` (e.g. AWS RDS) is unreachable during local development. |
| `DB_CONNECT_TIMEOUT` | No | `10` | Connection probe timeout in seconds before failing over (`15` recommended for cross-region RDS). |
| `JWT_SECRET` | **Yes** | `<min_32_byte_random_secret>` | Cryptographic secret key used to sign and verify HMAC-SHA256 JWT access tokens. |
| `JWT_EXPIRY_MINUTES` | No | `60` | Lifespan of access tokens in minutes (default is 60). |
| `CORS_ORIGINS` | **Yes** | `["http://localhost:5173","http://127.0.0.1:5173"]` | JSON array of permitted browser origin URLs allowed to make cross-origin requests. |
| `AUTO_BOOTSTRAP` | No | `true` | Automatically creates baseline guidance areas and configured default Admin users on startup. |
| `DEFAULT_ADMIN_EMAIL`, `DEFAULT_ADMIN_PASSWORD`, `DEFAULT_ADMIN_STAFF_TYPE` | No | *(set privately in `.env`)* | Primary administrator credentials (`PROGRAMME_ADMIN`, bootstrapped verified on startup). |
| `SECONDARY_ADMIN_EMAIL`, `SECONDARY_ADMIN_PASSWORD`, `SECONDARY_ADMIN_STAFF_TYPE` | No | *(set privately in `.env`)* | Secondary administrator credentials (`PROGRAMME_COORDINATOR`, bootstrapped verified on startup). |
| `EMAIL_VERIFICATION_REQUIRED` | No | `true` | Enforces 6-digit email OTP verification for all Student and Mentor logins (`false` recommended only for CI ephemeral test runs). |
| `MAIL_ENABLED` | No | `false` | Enables real SMTP delivery (`true`) or logs readable `[MAIL PREVIEW]` OTP/reset messages in server logs (`false`). |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM` | When mailing | `smtp.gmail.com`, `587` | SMTP credentials for branded HTML + CID logo emails (`OTP`, password resets, and `.ics` session invites). |
| `FRONTEND_URL`, `CONTACT_EMAIL` | No | `http://localhost:5173`, `contact@rockstarz.dev` | Public frontend base URL (inserted into email links/buttons) and fallback support email address. |

### Generating a Secure JWT Secret
Execute the following Python snippet in your terminal:
```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```
Paste the generated output as the value for `JWT_SECRET` in `.env`.

---

## 5. Applying Database Migrations

Apply the complete schema versioning history using Alembic:

```bash
# Execute from backend directory with virtual environment active
alembic upgrade head
```

Verify successful execution:
```bash
alembic current
# Expected output: 0011 (head)
```

![Clean PostgreSQL Seed State](images/postgres-clean-seed.png)
*Figure 1: PostgreSQL tables after clean migration and admin-only seed bootstrap.*

---

## 6. Creating the First Administrator Account

Because public registration for the `ADMIN` role is blocked by design, the initial administrator must be seeded using the interactive CLI utility:

```bash
python -m app.create_admin
```

Follow the interactive prompts:
```text
Enter Administrator Name: Super Admin
Enter Administrator Email: admin@rockstarz.iitm.ac.in
Enter Administrator Password: [hidden]
Confirm Administrator Password: [hidden]
Staff Type [PROGRAMME_COORDINATOR / PLACEMENT_TEAM / FACULTY_ADVISOR / SYSTEM_ADMIN]: SYSTEM_ADMIN
[SUCCESS] Administrator account successfully created.
```

---

## 7. Running the Server

### Development Mode (with Live Hot-Reload)
```bash
uvicorn app.main:create_app --factory --reload --port 8000
```

### Production Mode
```bash
uvicorn app.main:create_app --factory --workers 4 --host 0.0.0.0 --port 8000
```

### Verification & Documentation Links
Once started, verify service availability:
- **Health Check:** [http://localhost:8000/api/v1/health](http://localhost:8000/api/v1/health)
- **Interactive Swagger UI:** [http://localhost:8000/docs](http://localhost:8000/docs)
- **ReDoc Interactive Reference:** [http://localhost:8000/redoc](http://localhost:8000/redoc)
- **OpenAPI Schema Specification:** [http://localhost:8000/openapi.json](http://localhost:8000/openapi.json)

### 7.1 Clean Database Reset (Testing from Scratch)
To wipe all test records while keeping schema migrations (`alembic_version`) intact, then re-create only guidance areas and the configured administrator:

```bash
cd backend
python -m app.seed   # ensures guidance areas + configured .env admin only
```
Run `TRUNCATE TABLE ... RESTART IDENTITY CASCADE` against application tables (excluding `alembic_version`) before `python -m app.seed` when resetting from a dirty local database.

---

## 8. Common Troubleshooting

| Issue | Root Cause | Solution |
|---|---|---|
| `503 Service Unavailable` on `/health` | Database is unreachable or `DATABASE_URL` is misconfigured. | Check PostgreSQL service status with `pg_isready`. Verify credentials and host in `.env`. |
| `CORS Preflight Error` in browser console | Origin not present in `CORS_ORIGINS`. | Add frontend URL (e.g. `http://localhost:5173`) to `CORS_ORIGINS` in `.env`. |
| `401 Unauthorized` on valid token | Token expired, signed with outdated secret, or session was revoked. | Login via `/api/v1/auth/login` to obtain a fresh active token. |
| `psycopg.OperationalError: password authentication failed` | Password contains reserved URL characters (`#`, `@`, `%`). | URL-encode password in `DATABASE_URL` (e.g. replace `#` with `%23`). |
