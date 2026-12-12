# CI/CD Pipeline Guide – Rock Starz Platform

This document describes the automated Continuous Integration (CI) pipeline configured in [`.github/workflows/ci.yml`](.github/workflows/ci.yml) using GitHub Actions. The pipeline automates dependency installation, frontend production builds, backend unit tests, full API functional and independent integration tests, and Docker image build verification without performing automated deployment.

---

## 1. Triggers & Reviewer Gate Workflow

The workflow runs automatically on:

- **Pull requests targeting `main`:** `opened`, `synchronize`, `reopened`, and `ready_for_review`.
  - Checks start as soon as a pull request is created or updated so failures are visible **before** reviewer checks and approval.
- **Commits on `main`:** `push` events to `main`.
- **Manual execution:** `workflow_dispatch` from the GitHub **Actions** tab.

Stale runs on the same pull request are cancelled automatically via `concurrency` when new commits are pushed, while `main` branch runs are never cancelled mid-flight.

### Recommended Branch Protection Settings (`main`)

In **Settings → Branches → Branch protection rules** for `main`, enable **Require status checks to pass before merging** and mark all four job checks as required:

1. `Frontend Install & Build`
2. `Backend Unit Tests`
3. `API Functional & Independent Tests`
4. `Docker Image Build Validation`

---

## 2. Pipeline Jobs & Runner Images

| Job ID | Status Check Name | Runner / Container Images | Scope |
| --- | --- | --- | --- |
| `frontend-build` | `Frontend Install & Build` | `ubuntu-slim`, Node.js `20` | Runs `npm ci` and `npm run build` in `frontend/` and checks `dist/index.html`. |
| `backend-unit-tests` | `Backend Unit Tests` | `ubuntu-slim`, Python `3.12` | Installs `backend/requirements-dev.txt` and runs all tests in `backend/tests` via `python -m pytest -v`. |
| `api-integration-tests` | `API Functional & Independent Tests` | `ubuntu-latest`, `postgres:16-alpine`, Python `3.12` | Installs root `requirements.txt`, applies Alembic migrations, seeds a CI admin user, starts `uvicorn`, and runs all tests in `testing/api_functional` and `testing/api_independent`. |
| `docker-build` | `Docker Image Build Validation` | `ubuntu-latest`, Docker Buildx (`python:3.12-slim`, `node:20-alpine`, `nginx:alpine`) | Validates `docker-compose.yml` (`docker compose config -q`) and builds both `backend/Dockerfile` and `frontend/Dockerfile` (`push: false`). |

> **Why both `ubuntu-slim` and `ubuntu-latest`?**  
> Lightweight build and unit-test jobs (`frontend-build`, `backend-unit-tests`) run on `ubuntu-slim`. Jobs that require a container runtime (`services: postgres` in `api-integration-tests` and Docker Buildx in `docker-build`) run on `ubuntu-latest`.

---

## 3. Environment Variables & Secrets

The workflow reads non-sensitive configuration from GitHub **Repository Variables** (`vars`, with defaults) and uses GitHub **Repository Secrets** (`secrets`) when configured. For pull requests where secrets are unavailable, the API integration job uses per-run fallback credentials that are isolated to the ephemeral CI database and test account; they must never be used outside this job.

Configure these secrets in **Settings → Secrets and variables → Actions → Secrets** to use repository-managed credentials for `api-integration-tests`:

| Name | Type | Default / Requirement | Purpose |
| --- | --- | --- | --- |
| `CI_POSTGRES_USER` | Variable | Default: `rockstarz_app` | PostgreSQL role used by the `postgres:16-alpine` service container. |
| `CI_POSTGRES_DB` | Variable | Default: `rockstarz_test` | PostgreSQL database name for integration tests. |
| `CI_ADMIN_EMAIL` | Variable | Default: `ci-admin@example.com` | Email of the seeded administrator account used by `testing/api_functional` and `testing/api_independent`. |
| `VITE_API_URL` | Variable | Default: `http://localhost:8000/api/v1` | API base URL baked into the Vite production build. |
| `CI_POSTGRES_PASSWORD` | Secret | Optional; per-run CI-only fallback | PostgreSQL password for the CI test database. |
| `CI_JWT_SECRET` | Secret | Optional; per-run CI-only fallback | JWT signing key (must be at least 32 bytes and not `replace_me`). |
| `CI_ADMIN_PASSWORD` | Secret | Optional; per-run CI-only fallback | Password for the seeded CI administrator account. |

### Secret-Exposure Safeguards

- No static plaintext passwords or signing keys are stored in `.github/workflows/ci.yml`; missing secrets use per-run values only for the isolated integration-test job.
- GitHub Actions automatically masks all `secrets.*` values in workflow logs.
- The dynamically constructed `DATABASE_URL` (which embeds `POSTGRES_PASSWORD`) is explicitly masked with `::add-mask::` before being written to `$GITHUB_ENV`.
- Workflow steps never print `env`, `DATABASE_URL`, `JWT_SECRET`, or `ADMIN_PASSWORD` to logs.
- Workflow `permissions` are restricted to `contents: read`.

---

## 4. Failure Visibility & Verification

- **Pull request checks:** Each job reports pass/fail status independently on the pull request before reviewer approval.
- **Test output:** `pytest` runs with `-v --tb=short` (and `backend` unit tests with `-v`), making failing assertions and tracebacks immediately visible in job logs.
- **Diagnostic server logs:** If `api-integration-tests` fails, the workflow prints `/tmp/uvicorn.log` (which contains FastAPI HTTP/startup logs without secrets).

### Verifying Success & Failure Behavior

1. **Success path:** Open a pull request against `main` (or trigger `workflow_dispatch`). All 4 jobs run in parallel and report green checkmarks.
2. **Failure path:** Introduce a failing assertion (or syntax/build error in `frontend/src` or a test in `backend/tests` / `testing/`) on a branch and open/update a PR. The corresponding job fails with a red check on the PR, highlights the failing step and traceback in logs, and blocks merge when branch protection is enabled. Revert the test failure and push to confirm the check turns green again.

---

## 5. Reproducing the Pipeline Locally

### Frontend Build

```bash
cd frontend
npm ci
VITE_API_URL=http://localhost:8000/api/v1 VITE_USE_MOCK=false npm run build
```

### Backend Unit Tests (`backend/tests`)

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest -v
```

### API Functional & Independent Suites (`testing/api_functional` + `testing/api_independent`)

With PostgreSQL running locally:

```bash
pip install -r requirements.txt

export DATABASE_URL="postgresql+psycopg://rockstarz_app:rockstarz_password@127.0.0.1:5432/rockstarz_test"
export JWT_SECRET="local-dev-jwt-secret-key-with-at-least-32-bytes"
export CORS_ORIGINS='["http://localhost:5173","http://127.0.0.1:5173"]'
export BASE_URL="http://127.0.0.1:8000/api/v1"
export E2E_BASE_URL="http://127.0.0.1:8000"
export ADMIN_EMAIL="ci-admin@example.com"
export ADMIN_PASSWORD="CiAdminPass#2026"
export E2E_ADMIN_EMAIL="$ADMIN_EMAIL"
export E2E_ADMIN_PASSWORD="$ADMIN_PASSWORD"

cd backend
alembic upgrade head
python -m app.create_admin --name "CI Administrator" --email "$ADMIN_EMAIL"
uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 &

cd ../testing
pytest -v --tb=short
```

### Docker Image Builds

```bash
docker compose config -q
docker build -t rockstarz-backend:ci ./backend
docker build -t rockstarz-frontend:ci --build-arg VITE_API_URL=http://localhost:8000/api/v1 --build-arg VITE_USE_MOCK=false ./frontend
```

---

## 6. Troubleshooting

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| `Database is uninitialized and superuser password is not specified` or `Missing API integration test credential` | The workflow could not resolve an integration-test credential, or its fallback environment was overridden. | Check the API integration job's credential environment and configure `CI_POSTGRES_PASSWORD`, `CI_JWT_SECRET`, and `CI_ADMIN_PASSWORD` under **Settings → Secrets and variables → Actions → Secrets** if repository-managed credentials are required. |
| `ModuleNotFoundError: No module named 'app'` in `backend/` | Running `pytest` directly instead of `python -m pytest`. | Run `python -m pytest` from `backend/` so `.` is added to `sys.path`. |
| `JWT_SECRET must contain at least 32 bytes` | `CI_JWT_SECRET` secret is shorter than 32 bytes or set to `replace_me`. | Update `CI_JWT_SECRET` in GitHub Secrets to a random string of 32+ bytes. |
| `DATABASE_URL must use postgresql+psycopg` | Missing `+psycopg` driver scheme in connection string. | Ensure `DATABASE_URL` starts with `postgresql+psycopg://`. |
| `Backend not reachable at http://127.0.0.1:8000` in `testing/` | `uvicorn` failed to start or PostgreSQL wasn't ready before migrations. | Check the `Show backend server log on failure` step output in `api-integration-tests`. |
| `Set ADMIN_EMAIL and ADMIN_PASSWORD` from `testing/conftest.py` | Missing admin credentials or unseeded admin user. | Confirm `ADMIN_EMAIL`, `ADMIN_PASSWORD`, and the `Seed CI administrator account` step completed. |
| Docker job fails on `ubuntu-slim` | `ubuntu-slim` does not include a Docker daemon or service-container support. | Keep `api-integration-tests` and `docker-build` on `ubuntu-latest`. |
