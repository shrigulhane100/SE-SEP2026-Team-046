# Testing Documentation & Deliverables

Master index of testing reports, validation evidence, and quality audit records for the **Student Mentoring and Career Support Platform** (`SE-SEP2026-Team-046`).

---

## 1. Documentation Index

- [Backend Unit Testing Report](unit-testing-report.md): Developer-owned unit testing results (`backend/tests/`, 72 tests covering auth, discovery, profiles, communication, OTP verification, email templates, and mentoring rules).
- [API Functional Testing Report](api-testing-report.md): Live functional API validation (`testing/api_functional/`, including `test_m4_communication_calendar_support.py`).
- [End-to-End & Independent Testing Guide](e2e-and-independent-testing.md): Architecture of independent test suites, multi-role fixtures, RBAC matrix, and Postman verification.
- [Scenario-Based Testing Report](scenario-based-testing-report.md): Complete multi-role scenario results (`testing/api_independent/`).
- [Milestones 4.1 & 4.2 Integration & Defect Report](m4-1-and-m4-2-integration-report.md): Integration config, defect closure (`D1–D6`), live E2E evidence, and scope notes.
- [Milestone 4.6 System & End-to-End Testing Report](m4-6-system-testing-report.md): Complete M4.6 task verification, regression runs (`72` unit + `323` live PostgreSQL E2E/functional), and defect closure evidence.
- [Defects & Retest Register](defects-and-retest-records.md): Formal defect log and regression records.

---

## 2. Test Execution Summary

| Test Level / Category | Scope | Owner | Total | Passed | Status |
|---|---|---|---|---|---|
| Backend Unit Tests | `backend/tests/` | Yash Chavan + M4.1–M4.6 Integration | 72 | 72 | **PASS** |
| Functional & Root Independent API Tests | `testing/api_functional/` + `testing/api_independent/test_*.py` | Team Rock Starz | 110 | 110 | **PASS** |
| Independent E2E Scenario Suite | `testing/api_independent/scenarios/` (incl. M4.6 E2E workflows) | Team Rock Starz | 213 | 213 | **PASS** |
| Postman API Collection Assertions | `testing/api_independent/postman_results/` | Lalithya Krishn | 231 (58 req) | 231 | **PASS** |

> **Automated Evidence Outputs:**  
> - Latest live API check sheet: [testing/test_cases.csv](../../testing/test_cases.csv) (`235` logged rows)  
> - Latest E2E scenario summary: [testing/api_independent/scenarios/report/e2e-report.md](../../testing/api_independent/scenarios/report/e2e-report.md) (`213 / 213 passed`, Run ID `a530e12b`)
