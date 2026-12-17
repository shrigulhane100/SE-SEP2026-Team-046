# Rock Starz — Student, Mentor & Administrator User Guide

Step-by-step guide to using **Rock Starz** (`https://rockstarz.tech`) across all platform roles.

---

## 1. Student User Guide

### 1.1 Registration, Email Verification & Login
1. Visit [`https://rockstarz.tech`](https://rockstarz.tech) and click **Register**.
2. Select **Student**, enter your **Full Name**, **IITM Roll Number**, **Email**, **Password** (8+ characters), **Career Stage**, and **Primary Career Objective**.
3. Check your email inbox for the **6-digit verification OTP** sent by Rock Starz and enter it on `/verify-email` *(or request a fresh OTP anytime via **Resend code**)*.
4. Sign in on `/login` (use **Forgot password** if you need an OTP password reset).

![Registration and Email OTP Verification](../frontend/images/register-and-email-otp.png)

### 1.2 Managing Your Student Profile & Resume Analyzer
1. Open **My Profile** (`/student/profile`). Partial progress can be saved at any stage.
2. Upload a **Profile Picture** (`PNG`/`JPG`/`WEBP`, max `2 MB`).
3. Select your **Career Stage**, enter one or more **Educational Background** lines (`Degree / Programme, Institution (Year)`), comma-separated **Technical & Domain Skills**, **Interests**, **Goals Summary**, **Preferred Mentoring Mode** (`Online`, `Chat`, or `Calls`), and target **Guidance Areas**.
4. In **Resume & Link Attachments**:
   - Upload a text-based **PDF resume** (max `5 MB`) **or** paste a public external link (e.g., Google Drive *"Anyone with the link can view"* URL, Google Doc, or portfolio page).
   - Click **Analyze Resume** to extract skills, click **`+ Add`** to insert newly found skills into your profile, review mentor-benchmarked skill gaps, and check structural CV suggestions.
   - Add external links (**LinkedIn**, **GitHub**, **Portfolio**, **Google Scholar**) and click **Save profile**.

### 1.3 Mentor Discovery, Intelligent Matching & Shortlisting
1. Open **Discover mentors** (`/student/discover`).
2. Switch between **Skill Matching** (guidance-area overlap score) and **Intelligent Matching** (TF-IDF + profile/skill/rating ranking with explanation banners on cards).
3. Filter by **Guidance Area**, **Industry**, **Mentor Type**, **Mentoring Mode**, **Availability**, **Minimum Experience**, **Minimum Rating**, or keyword search (`q`), or bookmark candidates using the ribbon icon to compare via **Shortlisted**.

![Student Mentor Discovery and Shortlist](../frontend/images/student-discovery-and-shortlist.png)

### 1.4 Sending & Managing Mentoring Requests
1. Click **View Profile** on a verified mentor and choose **Request Mentoring**.
2. Choose **Request Type**:
   - **`LONG_TERM`:** Structured relationship with mentor-managed milestones and shared workspace. Limited to **1 active `LONG_TERM` mentor** at a time.
   - **`ONE_TIME`:** Focused 1-session consultation exempt from `max_mentees` long-term slots; completes automatically when the scheduled session finishes.
3. **Single Pending Rule:** You may hold **at most one `PENDING` request** across all mentors at a time; unanswered requests expire automatically after **48 hours** (or you can withdraw early under **My Requests** → **Cancel**).

### 1.5 Mentoring Workspace, Meets, Calendar & Support
1. Open **My Mentoring** (`/student/mentoring/:id`):
   - **Agenda Chat Popup / Messages:** Exchange live chat messages with your mentor (tag specific scheduled agendas cleanly).
   - **Scheduled Meets & Calls:** Join mentor-scheduled **Jitsi** video/call rooms, open the **1-click Google Calendar** template, download `.ics` calendar invites, and review shared session notes.
   - **Goals & Activities:** View goal progress updated by your mentor and log mentoring activities (`MEETING`, `RESUME_REVIEW`, `MOCK_INTERVIEW`, `CHECK_IN`, `OTHER`).
   - **Pause / Leave Early:** Students may pause/resume or leave an active relationship early (`CLOSED`); only Mentors mark `COMPLETED`.
   - **Feedback & Community Experience:** Submit star ratings (`1–5`) and written feedback after sessions, or share your overall platform experience on the Landing page.
2. **Calendar & Alerts:** Check **Calendar** (`/student/calendar`) for upcoming meets and due dates (click any item to jump to its workspace), and watch the **Notifications** bell for 5-minute pre-session reminders and administrator announcements.
3. **Help & Support:** Open **Help & Support** (`/student/support`) to raise categorized tickets (with optional image/PDF attachments) and chat directly with Programme Admins (`RESOLVED` tickets reopen if you reply; `CLOSED` tickets stay locked).

![Mentoring Workspace, Meets and Agenda Chat](../frontend/images/relationship-chat-and-meet.png)

---

## 2. Mentor User Guide

### 2.1 Registration, Verification & Capacity Control
1. Register as a **Mentor** (`Recent Graduate`, `Industry Professional`, `Research Mentor`, `Entrepreneur`, or `Faculty`) and complete email OTP verification.
2. Complete **My Profile** (`/mentor/profile`): add role, organisation, industry, experience years, multi-degree education, bio, skills, guidance areas, **Preferred Modes**, **Weekly Availability Slots**, avatar, PDF/link resume (with **Analyze Resume**), and social links.
3. Until an administrator approves your profile, your verification status remains `PENDING` and hidden from students.
4. Control workload anytime using **Maximum mentees** (`max_mentees`) and the **Accepting new requests** toggle.

### 2.2 Reviewing Inbox Requests & Leading Sessions
1. Open **Mentoring Requests** (`/mentor/inbox`) to review incoming student profiles, objectives, and 48-hour expiry countdowns, then **Accept** or **Reject** (with an optional reason).
2. Inside **Mentee Workspace** (`/mentor/mentees/:id`):
   - **Schedule Meet / Call:** Propose `VIDEO`, `CALL`, or `CHAT` sessions (mentor-only) — Rock Starz generates a Jitsi room, Google Calendar link, `.ics` invite, and 5-minute notifications automatically.
   - **Goals & Session Notes:** Add/update goal statuses (`TODO`, `IN_PROGRESS`, `DONE`), record shared session notes (optionally auto-creating a Goal), and mark a relationship **`COMPLETED`** when finished.
   - **Mentor Feedback & Calendar:** View aggregated mentee feedback under **Feedback** (`/mentor/feedback`) and manage your full schedule in **Calendar** (`/mentor/calendar`).

![Monthly Session Calendar Agenda](../frontend/images/calendar-monthly-agenda.png)

---

## 3. Administrator User Guide

> **Privacy Guarantee:** Administrators manage approvals, aggregate metrics, support tickets, and system announcements without ever accessing private mentoring chat messages or personal goal notes.

1. **Dashboard & Mentor Verification:** Sign in with your verified Admin account to inspect KPIs and open **Mentor Verification** (`/admin/verification`) to review candidate bios, links, resumes, and **Approve** or **Reject** pending mentors.
2. **User Management & Staff Onboarding:** Under **User Management** (`/admin/users`), click any student/mentor for full profile & attachment details, activate/deactivate accounts, or add verified staff (`PROGRAMME_ADMIN`, `PROGRAMME_COORDINATOR`, `PLACEMENT_TEAM`, `FACULTY_ADVISOR`, `SYSTEM_ADMIN`).
3. **Guidance Areas & Moderation:** Manage guidance categories under **Guidance Areas** (`/admin/guidance`), monitor request/relationship outcomes under **Monitoring**, review flagged conduct reports under **Reports**, and curate platform reviews under **Reports & Insights**.
4. **Programme AI Insights & CSV Exports:** On **Reports & Insights** (`/admin/analytics`), review request charts, **30-day signup growth**, **slot utilization**, **per-area Supply–Demand Pressure Index**, and **Top Student Skills Needing Mentors**, or click **Export Summary** for non-blocking CSV downloads (`users`, `requests`, `relationships`, `queries`).
5. **Broadcast Announcements & Support Triage:**
   - Open **Notifications** (`/admin/notifications`) → **Broadcast Announcement** to publish updates to **All active users**, **Students only**, or **Mentors only** (with optional SMTP email delivery).
   - Open **Issues & Queries** (`/admin/support`) to inspect screenshots/PDF attachments, reply in-thread, and mark tickets `RESOLVED` or `CLOSED`.

![Programme Admin Insights and Support Triage](../frontend/images/admin-insights-and-support.png)

---

## 4. Platform Public Landing Showcase

Authenticated Students and Mentors can also submit star ratings (`1.0–5.0`) and written reviews on the Landing & Explore pages; qualifying reviews appear cleanly in the community showcase while administrators see full public/internal feedback in **Reports & Insights**.

![Landing Page and Community Experiences](../frontend/images/landing-and-experiences.png)
