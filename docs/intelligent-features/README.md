# Intelligent Matching, Resume Analysis, Admin Insights & Announcements

Technical documentation covering the four self-contained intelligent and administrative features implemented across [backend/app/ai_features.py](../../backend/app/ai_features.py), [backend/app/mentors.py](../../backend/app/mentors.py), [backend/app/notifications.py](../../backend/app/notifications.py), and the React frontend.

> **Design Principle:** All algorithms run natively in Python with zero heavyweight ML/LLM model weights and zero external API keys, ensuring deterministic results, sub-10 ms scoring, and safe execution on low-RAM cloud instances (`t3.micro`) and CI runners.

---

## 1. Dual Mentor–Mentee Discovery (`Skill Matching` vs. `Intelligent Matching`)

### Method & Technology
- **Frontend UI:** [Discover.jsx](../../frontend/src/pages/student/Discover.jsx) provides a **Skill Matching / Intelligent Matching** toggle (`match_mode=skill | intelligent`) passed to `GET /api/v1/mentors`. [Cards.jsx](../../frontend/src/components/common/Cards.jsx) displays the resulting match percentage and the rationale banner (`match_reason`).
- **Mode 1 — `Skill Matching` (`match_mode=skill`, default):**
  - Uses SQL guidance-area overlap (`matched_areas / student_area_count`) rounded to `0..100` in [mentors.py](../../backend/app/mentors.py).
- **Mode 2 — `Intelligent Matching` (`match_mode=intelligent`):**
  - Implemented in `score_mentors_intelligent(...)` inside [ai_features.py](../../backend/app/ai_features.py) using **TF-IDF Vectorization + Cosine Similarity**:
    1. Builds a student query document from `guidance_areas`, `skills`, `career_stage`, `career_objective`, `interests`, `goals_summary`, and `education`.
    2. Builds candidate documents for every filtered verified mentor from `areas`, `skills`, `mentor_type`, `industry`, `current_role`, `past_roles`, `education`, and `bio`.
    3. Tokenizes terms (preserving technical symbols such as `c++`, `node.js`), removes common stop words, computes Inverse Document Frequency $\text{IDF}(t) = \ln\left(\frac{N + 1}{\text{df}(t) + 1}\right) + 1$, and computes normalized TF-IDF cosine similarity.
    4. Blends signals into a `1..100` score:
       - **40%** Guidance-area overlap ratio
       - **32%** Best of TF-IDF cosine similarity or exact skill overlap ratio
       - **13%** Exact normalized skill intersection ratio
       - **8%** Live mentor average feedback rating (default `0.72` if unrated)
       - **4%** Mentoring mode preference compatibility (`Online`, `Chat`, `Calls`)
       - **3%** Real-time mentor slot availability bonus
    5. Produces a human-readable `match_reason` string (e.g., `"Intelligent match · shared skills: Python, FastAPI · areas: Data Science · 4.9★ rating"`) and re-sorts results when `sort=relevance`.

---

## 2. Resume Analysis & Skill-Gap Finder (PDF Uploads & External Links)

### Method & Technology
- **Endpoint:** `POST /api/v1/profile/resume/analyze` (Student & Mentor).
- **Frontend:** [ProfileMedia.jsx](../../frontend/src/components/common/ProfileMedia.jsx) enables **Analyze Resume** whenever either an uploaded PDF (`/api/v1/files/...`) or an external link (`https://...`) is entered—even prior to saving the profile—and wires 1-click **`+ Add`** pills straight into the `skills` field on [student/Profile.jsx](../../frontend/src/pages/student/Profile.jsx) and [mentor/Profile.jsx](../../frontend/src/pages/mentor/Profile.jsx).
- **Extraction & Security Pipeline:**
  1. **Uploaded PDF:** Reads the user's latest `RESUME` binary row from `uploaded_files` in PostgreSQL and extracts text from up to 8 pages using **`pypdf`** (`PdfReader`).
  2. **External Resume Links:**
     - Automatically rewrites Google Drive share URLs (`drive.google.com/file/d/<id>` → `uc?export=download`) and Google Docs links (`docs.google.com/document/d/<id>` → `export?format=pdf`).
     - Enforces **SSRF validation** (`_validate_public_http_url`) via `urlparse`, `socket.getaddrinfo`, and Python `ipaddress`: permits only `http`/`https` schemes and rejects `localhost`, `.local`, private (`10.x`, `172.16–31.x`, `192.168.x`), loopback, link-local (`169.254.169.254`), multicast, and reserved IPs.
     - Downloads up to `5 MB` (`timeout=8s`), parsing `%PDF-` streams via `pypdf` or stripping HTML tags/scripts for public web/portfolio resumes (returning HTTP `422` guidance if a Drive link requires sign-in).
  3. **Skill Taxonomy & Target Mentor Benchmarking:**
     - Matches boundary-delimited tokens (`(?<![a-z0-9])skill(?![a-z0-9])`) against a curated technical/domain catalog merged with live skills declared by **verified mentors** in the user's selected `guidance_areas`.
     - Computes `detected_skills`, `profile_skills_to_add` (found in CV, absent from profile), `missing_skills` (high-frequency mentor skills in target areas absent from both CV and profile), and structural quality checks (Projects section, quantified impact metrics, GitHub/LinkedIn/portfolio links, Education, and word-count balance).

---

## 3. Programme Admin Statistical Insights & Recruitment Advisor

### Method & Technology
- **Endpoint:** `GET /api/v1/admin/insights` (Administrator-only; `403` for Students and Mentors).
- **Frontend:** Rendered inside [Analytics.jsx](../../frontend/src/pages/admin/Analytics.jsx) under **Programme AI Insights & Recruitment Advisor**.
- **Offline Analytical Model (Privacy-Preserving Aggregates Only):**
  - Never reads private mentoring chats or goal notes; operates strictly on profile arrays, request outcomes, capacity counts, support ticket categories, and public/platform ratings:
    1. **Supply–Demand Pressure Index & Gap Tiering:** For each active `GuidanceArea`, sums verified accepting mentor slots (`max_mentees - active_mentees`), compares against student interest + request counts, factors in expiry/rejection risk ($\text{expiry\_risk\_pct} = \frac{\text{expired} + \text{rejected}}{\text{requests}} \times 100$), and ranks bottleneck severity (`HIGH`, `MEDIUM`, `HEALTHY`):
       $$\text{pressure\_index} = \frac{\max(\text{students}, \text{requests})}{\max(1, \text{free\_slots})} \times \left(1 + \frac{\text{expiry\_risk\_pct}}{100}\right)$$
    2. **Skill Coverage Deficit Matrix (`underserved_skills`):** Compares frequency of normalized `StudentProfile.skills` against verified accepting `MentorProfile.skills` to identify exact skill shortages (e.g., `Docker`, `System Design`).
    3. **30-Day Cohort Growth Velocity (`growth_pct_30d`):** Compares non-admin user registrations in the trailing 30 days against the preceding 30-day window (`days 31–60`) plus overall slot utilization percentage (`utilization_pct`).
    4. **Advisory Synthesis:** Emits ranked `recruitment_priorities`, actionable `recommendations` (pending mentor approvals, 48h expiry bottlenecks, top active support categories), and `workshop_ideas`.

---

## 4. Admin Broadcast Announcements (In-App + Optional Email)

### Method & Technology
- **Database Migration (`0012`):** [0012_add_announcement_notifications.py](../../backend/alembic/versions/0012_add_announcement_notifications.py) updates `chk_notification_type` and `chk_notification_reference_type` check constraints on `notifications` to support `ANNOUNCEMENT`.
- **Endpoint:** `POST /api/v1/notifications/broadcast` in [notifications.py](../../backend/app/notifications.py) (Administrator-only).
- **Capabilities:**
  - Targets active users filtered by `target_role`: `ALL`, `STUDENT`, or `MENTOR`.
  - Bulk-inserts `Notification` rows (`type="ANNOUNCEMENT"`, `reference_type="ANNOUNCEMENT"`, `reference_id=admin.user_id`) formatted as `[Title] Message`.
  - When `send_email: true` and `MAIL_ENABLED=true`, dispatches branded HTML announcement emails asynchronously via FastAPI `BackgroundTasks` linking straight to `/{role}/notifications`.
- **Frontend UI:** [Notifications.jsx](../../frontend/src/pages/shared/Notifications.jsx) displays the **Broadcast Announcement** composer exclusively for `ADMIN` users and renders `Announcement` badges on broadcast alerts; [NotificationBell.jsx](../../frontend/src/components/common/NotificationBell.jsx) routes announcement clicks safely to the user's Notifications view.

---

## 5. Verification Coverage

- Automated unit and RBAC coverage lives in [backend/tests/test_ai_features.py](../../backend/tests/test_ai_features.py) (**7 tests**):
  - Intelligent TF-IDF reranking & rationale output (`match_mode=intelligent`)
  - Validation of unsupported `match_mode` values (`422`)
  - Missing resume handling (`404`) and uploaded PDF skill/gap extraction
  - External Google Drive link rewrite & extraction + SSRF private/loopback IP blocking (`422`)
  - Admin insights RBAC (`403` non-admin), pressure/growth/skill-deficit calculations
  - Admin broadcast announcement RBAC (`403` non-admin) and `ANNOUNCEMENT` notification persistence
