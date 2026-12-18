"""Self-contained analytics and intelligent feature engine.

Implements:
- #1 Intelligent Matching: TF-IDF cosine similarity + skill/area/mode/rating blending
- #3 Resume Analysis & Skill-Gap Finder: PDF uploads + external resume/Drive links
- #4 Programme Admin Insights: Offline supply-demand index, skill gap matrix, and cohort velocity
"""

from __future__ import annotations

import html
import io
import ipaddress
import math
import re
import socket
import urllib.error
import urllib.request
from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any
from urllib.parse import urlparse

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, StringConstraints
from pypdf import PdfReader
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.auth import Database, require_roles
from app.mentoring_capacity import occupied_mentees
from app.models import (
    GuidanceArea,
    MentoringRequest,
    MentorProfile,
    MentorVerification,
    PlatformExperience,
    RequestStatus,
    StudentProfile,
    SupportQuery,
    SupportQueryStatus,
    UploadedFile,
    User,
    UserRole,
    student_guidance_areas,
)
from app.profiles import find_profile

ai_router = APIRouter(tags=["Intelligent Features"])
Participant = Annotated[User, Depends(require_roles(UserRole.STUDENT, UserRole.MENTOR))]
Admin = Annotated[User, Depends(require_roles(UserRole.ADMIN))]

_STOP_WORDS = {
    "and", "the", "for", "with", "from", "that", "this", "have", "into", "your",
    "are", "you", "will", "about", "been", "being", "over", "more", "some", "also",
    "seeking", "looking", "help", "work", "working", "career", "role", "roles",
}

_SKILL_CATALOG = [
    "Python", "SQL", "PostgreSQL", "FastAPI", "Django", "Flask", "React", "TypeScript",
    "JavaScript", "Node.js", "HTML", "CSS", "Tailwind CSS", "Docker", "Kubernetes",
    "AWS", "GCP", "Azure", "Git", "Linux", "CI/CD", "Machine Learning", "Deep Learning",
    "Data Science", "Data Engineering", "Data Analytics", "NLP", "LLMs", "Transformers",
    "PyTorch", "TensorFlow", "Scikit-learn", "Pandas", "NumPy", "Matplotlib",
    "Power BI", "Tableau", "Excel", "Java", "C++", "C", "Go", "REST APIs",
    "System Design", "Microservices", "Data Structures", "Algorithms",
    "Product Management", "UI/UX Design", "Figma", "Financial Modeling",
    "Research", "Academic Writing", "Statistics", "A/B Testing", "Cloud Computing",
]

MAX_EXTERNAL_RESUME_BYTES = 5 * 1024 * 1024


class ResumeAnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume_url: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None


def _tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9][a-z0-9+#./-]{1,30}", (text or "").lower())
    return [t for t in tokens if t not in _STOP_WORDS]


def _tfidf_cosine(query_tokens: list[str], doc_tokens_list: list[list[str]]) -> list[float]:
    if not query_tokens or not doc_tokens_list:
        return [0.0] * len(doc_tokens_list)

    n_docs = len(doc_tokens_list) + 1
    df: Counter[str] = Counter(set(query_tokens))
    for doc in doc_tokens_list:
        df.update(set(doc))

    idf = {term: math.log((n_docs + 1) / (freq + 1)) + 1.0 for term, freq in df.items()}

    def vec(tokens: list[str]) -> tuple[dict[str, float], float]:
        tf = Counter(tokens)
        v = {t: (c / max(len(tokens), 1)) * idf.get(t, 1.0) for t, c in tf.items()}
        norm = math.sqrt(sum(val * val for val in v.values()))
        return v, norm

    q_vec, q_norm = vec(query_tokens)
    if q_norm == 0:
        return [0.0] * len(doc_tokens_list)

    scores: list[float] = []
    for doc in doc_tokens_list:
        d_vec, d_norm = vec(doc)
        if d_norm == 0:
            scores.append(0.0)
            continue
        dot = sum(val * d_vec[t] for t, val in q_vec.items() if t in d_vec)
        scores.append(max(0.0, min(1.0, dot / (q_norm * d_norm))))
    return scores


def score_mentors_intelligent(
    mentors: list[Any],
    student_profile: StudentProfile | None,
    student_areas: list[int],
    sort: str,
) -> list[Any]:
    """Re-score MentorResponse items using TF-IDF similarity, skill overlap, mode, and ratings."""
    if not mentors:
        return mentors

    student_skills = {
        s.strip().lower()
        for s in ((student_profile.skills if student_profile else None) or [])
        if s.strip()
    }
    student_mode = (student_profile.preferred_mode or "").strip().lower() if student_profile else ""
    student_area_names = [a.name for a in (student_profile.guidance_areas if student_profile else [])]
    student_text = " ".join(
        filter(
            None,
            [
                " ".join(student_area_names),
                " ".join((student_profile.skills or []) if student_profile else []),
                student_profile.career_stage if student_profile else "",
                str(getattr(student_profile.career_objective, "value", student_profile.career_objective) or "")
                if student_profile
                else "",
                student_profile.interests if student_profile else "",
                student_profile.goals_summary if student_profile else "",
                student_profile.education if student_profile else "",
            ],
        )
    )
    query_tokens = _tokenize(student_text)

    doc_tokens_list = [
        _tokenize(
            " ".join(
                [
                    " ".join(m.areas or []),
                    " ".join(m.skills or []),
                    m.mentor_type or "",
                    m.industry or "",
                    m.current_role or "",
                    " ".join(m.past_roles or []),
                    m.education or "",
                    m.bio or "",
                ]
            )
        )
        for m in mentors
    ]
    sims = _tfidf_cosine(query_tokens, doc_tokens_list)

    for m, sim in zip(mentors, sims):
        mentor_skills = {s.strip().lower() for s in (m.skills or []) if s.strip()}
        shared_skills = [s for s in (m.skills or []) if s.strip().lower() in student_skills]

        area_score = (
            len(set(student_areas) & set(m.area_ids or [])) / len(student_areas)
            if student_areas
            else 0.5
        )
        skill_ratio = (
            len(shared_skills) / max(1, min(len(student_skills), len(mentor_skills)))
            if student_skills and mentor_skills
            else sim
        )
        mode_ok = (
            1.0
            if (student_mode and any(pm.lower() == student_mode for pm in (m.preferred_modes or [])))
            else 0.4
        )
        rating_signal = (float(m.average_rating) / 5.0) if m.average_rating is not None else 0.72
        avail_bonus = 1.0 if m.available else 0.35

        combined = (
            0.40 * area_score
            + 0.32 * max(sim, skill_ratio)
            + 0.13 * skill_ratio
            + 0.08 * rating_signal
            + 0.04 * mode_ok
            + 0.03 * avail_bonus
        )
        m.match = max(1, min(100, round(combined * 100)))

        reasons: list[str] = []
        if shared_skills:
            reasons.append("shared skills: " + ", ".join(shared_skills[:3]))
        elif sim >= 0.15:
            reasons.append("strong profile & goal alignment")
        matched_areas = [
            name for aid, name in zip(m.area_ids or [], m.areas or []) if aid in set(student_areas)
        ] or [n for n in (m.areas or []) if n in student_area_names]
        if matched_areas:
            reasons.append("areas: " + ", ".join(matched_areas[:2]))
        if m.average_rating is not None:
            reasons.append(f"{float(m.average_rating):.1f}★ rating")
        m.match_reason = "Intelligent match · " + (
            " · ".join(reasons) if reasons else "profile & availability fit"
        )

    if sort == "relevance":
        mentors.sort(
            key=lambda m: (
                m.match if m.match is not None else -1,
                1 if m.available else 0,
                float(m.average_rating) if m.average_rating is not None else 0.0,
                m.experience_years,
            ),
            reverse=True,
        )
    return mentors


def _extract_pdf_text(data: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(data))
        pages = [(page.extract_text() or "").strip() for page in reader.pages[:8]]
        return "\n".join(p for p in pages if p).strip()
    except Exception:
        return ""


def _rewrite_cloud_resume_url(raw_url: str) -> str:
    """Convert common Google Drive/Docs view links into direct PDF/file download links."""
    drive_file = re.search(r"drive\.google\.com/file/d/([a-zA-Z0-9_-]+)", raw_url)
    if drive_file:
        return f"https://drive.google.com/uc?export=download&id={drive_file.group(1)}"
    drive_open = re.search(r"drive\.google\.com/open\?id=([a-zA-Z0-9_-]+)", raw_url)
    if drive_open:
        return f"https://drive.google.com/uc?export=download&id={drive_open.group(1)}"
    gdoc = re.search(r"docs\.google\.com/document/d/([a-zA-Z0-9_-]+)", raw_url)
    if gdoc:
        return f"https://docs.google.com/document/d/{gdoc.group(1)}/export?format=pdf"
    return raw_url


def _validate_public_http_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise HTTPException(422, "Resume link must start with https:// or http://")
    host = parsed.hostname.lower()
    if host in ("localhost", "127.0.0.1", "::1") or host.endswith(".local"):
        raise HTTPException(422, "Resume link must point to a public external URL")
    try:
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80))
    except socket.gaierror:
        raise HTTPException(422, "Could not resolve the resume link host") from None
    for *_, sockaddr in infos:
        ip_str = sockaddr[0].split("%", 1)[0]
        try:
            ip = ipaddress.ip_address(ip_str)
        except ValueError:
            continue
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved:
            raise HTTPException(422, "Resume link must point to a public external address")


def _extract_text_from_external_url(raw_url: str) -> tuple[str, str]:
    target_url = _rewrite_cloud_resume_url(raw_url.strip())
    _validate_public_http_url(target_url)

    req = urllib.request.Request(
        target_url,
        headers={"User-Agent": "RockStarz-ResumeAnalyzer/1.0"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            content_type = (resp.headers.get("Content-Type") or "").lower()
            data = resp.read(MAX_EXTERNAL_RESUME_BYTES + 1)
    except (urllib.error.URLError, TimeoutError, OSError):
        raise HTTPException(
            422,
            "Unable to download that resume link. Ensure it is publicly shared ('Anyone with the link can view') or upload the PDF directly.",
        ) from None

    if len(data) > MAX_EXTERNAL_RESUME_BYTES:
        raise HTTPException(413, "External resume file must be 5 MB or smaller")

    label = urlparse(raw_url).netloc or "External resume link"
    if data.startswith(b"%PDF-") or "application/pdf" in content_type:
        return _extract_pdf_text(data), label

    if "text/plain" in content_type:
        return data.decode("utf-8", errors="ignore").strip(), label

    if "text/html" in content_type or b"<html" in data[:400].lower():
        raw_html = data.decode("utf-8", errors="ignore")
        if "accounts.google.com" in raw_html.lower() or "sign in" in raw_html[:1500].lower():
            raise HTTPException(
                422,
                "This Google Drive/Docs link requires sign-in. Set sharing to 'Anyone with the link can view' or upload the PDF directly.",
            )
        cleaned = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw_html, flags=re.I | re.S)
        cleaned = re.sub(r"<[^>]+>", " ", cleaned)
        cleaned = re.sub(r"\s+", " ", html.unescape(cleaned)).strip()
        return cleaned, label

    return "", label


def _skill_in_text(skill: str, text_lower: str) -> bool:
    escaped = re.escape(skill.lower())
    pattern = rf"(?<![a-z0-9]){escaped}(?![a-z0-9])"
    return re.search(pattern, text_lower) is not None


@ai_router.post("/profile/resume/analyze")
def analyze_my_resume(
    user: Participant,
    db: Database,
    payload: ResumeAnalyzeRequest | None = Body(default=None),
) -> dict[str, Any]:
    """Analyze an uploaded PDF resume or public external resume/Drive link for skills and gaps."""
    profile = find_profile(db, user)
    requested_url = payload.resume_url if payload and payload.resume_url else None
    saved_url = profile.resume_url if profile is not None else None
    effective_url = requested_url or saved_url

    source_label = "Uploaded PDF"
    filename = "resume.pdf"
    text = ""

    if requested_url and not requested_url.startswith("/api/"):
        text, source_label = _extract_text_from_external_url(requested_url)
        filename = source_label
    else:
        record = db.scalar(
            select(UploadedFile)
            .where(UploadedFile.user_id == user.user_id, UploadedFile.kind == "RESUME")
            .order_by(UploadedFile.created_at.desc(), UploadedFile.file_id.desc())
        )
        if record is not None:
            filename = record.filename
            source_label = "Uploaded PDF"
            text = _extract_pdf_text(record.data)
        elif effective_url and not effective_url.startswith("/api/"):
            text, source_label = _extract_text_from_external_url(effective_url)
            filename = source_label
        else:
            raise HTTPException(404, "Upload a PDF resume or paste a public resume link first before running analysis")

    if len(text) < 20:
        raise HTTPException(
            422,
            "Could not extract readable text from this resume. Make sure your PDF is text-based or your external link points to a public PDF/webpage.",
        )

    area_ids = [a.area_id for a in (profile.guidance_areas if profile else [])]
    profile_skills = [s.strip() for s in ((profile.skills if profile else None) or []) if s.strip()]
    profile_skills_lower = {s.lower() for s in profile_skills}

    mentor_rows = list(
        db.scalars(
            select(MentorProfile)
            .options(selectinload(MentorProfile.guidance_areas))
            .where(MentorProfile.verification_status == MentorVerification.VERIFIED)
        )
    )
    skill_freq: Counter[str] = Counter()
    all_catalog: dict[str, str] = {s.lower(): s for s in _SKILL_CATALOG}
    for s in profile_skills:
        all_catalog.setdefault(s.lower(), s)
    for mp in mentor_rows:
        mp_areas = {a.area_id for a in mp.guidance_areas}
        relevant = not area_ids or bool(mp_areas & set(area_ids))
        for sk in mp.skills or []:
            clean = sk.strip()
            if clean:
                all_catalog.setdefault(clean.lower(), clean)
                if relevant:
                    skill_freq[clean.lower()] += 1

    text_lower = text.lower()
    detected_skills = sorted(
        {label for low, label in all_catalog.items() if _skill_in_text(label, text_lower)}
    )
    detected_lower = {s.lower() for s in detected_skills}

    profile_skills_to_add = [s for s in detected_skills if s.lower() not in profile_skills_lower][:12]
    missing_skills = [
        all_catalog[low]
        for low, _ in skill_freq.most_common(20)
        if low not in detected_lower and low not in profile_skills_lower
    ][:8]
    if not missing_skills:
        defaults = ["Python", "SQL", "Git", "Docker", "System Design", "REST APIs"]
        missing_skills = [
            d for d in defaults if d.lower() not in detected_lower and d.lower() not in profile_skills_lower
        ][:5]

    words = len(text.split())
    has_metrics = bool(re.search(r"\b\d+\s*(?:%|x|users|students|requests|ms|hours|projects)\b", text_lower))
    has_projects = "project" in text_lower
    has_links = any(k in text_lower for k in ("github.com", "linkedin.com", "http://", "https://"))
    has_education = any(k in text_lower for k in ("b.s", "bs ", "b.tech", "m.tech", "iitm", "university", "education", "degree"))

    strengths: list[str] = []
    suggestions: list[str] = []
    if detected_skills:
        strengths.append(f"Detected {len(detected_skills)} verifiable skill(s): {', '.join(detected_skills[:6])}.")
    if has_projects:
        strengths.append("Includes project/experience highlights mentors can discuss immediately.")
    else:
        suggestions.append("Add a dedicated Projects section detailing tools used and your individual contribution.")
    if has_metrics:
        strengths.append("Uses quantified impact metrics (numbers/percentages).")
    else:
        suggestions.append("Quantify outcomes in bullet points (e.g. latency reduced, accuracy, or scale handled).")
    if has_links:
        strengths.append("Includes portfolio or repository links for quick verification.")
    else:
        suggestions.append("Include clickable GitHub, LinkedIn, or portfolio links in your resume header.")
    if not has_education:
        suggestions.append("Include a concise Education section listing institution, degree, and expected year.")
    if words < 120:
        suggestions.append("Resume text looks brief—expand project scope, architecture choices, and outcomes.")
    elif words > 900:
        suggestions.append("Consider tightening to 1 page (~350–650 words) focused on your strongest work.")

    summary = (
        f"Analyzed {filename} ({words} words): found {len(detected_skills)} skill(s)"
        + (
            f" and {len(profile_skills_to_add)} new skill(s) ready to add to your profile."
            if profile_skills_to_add
            else "."
        )
    )

    return {
        "filename": filename,
        "source": source_label,
        "word_count": words,
        "summary": summary,
        "detected_skills": detected_skills[:20],
        "profile_skills_to_add": profile_skills_to_add[:12],
        "missing_skills": missing_skills,
        "strengths": strengths,
        "suggestions": suggestions,
    }


@ai_router.get("/admin/insights")
def admin_programme_insights(
    _: Admin,
    db: Database,
) -> dict[str, Any]:
    """Offline statistical supply-demand, skill-gap, and cohort-velocity advisor for Admins."""
    areas = list(
        db.scalars(
            select(GuidanceArea)
            .where(GuidanceArea.is_active.is_(True))
            .order_by(GuidanceArea.area_id)
        )
    )
    accepting_mentors = list(
        db.scalars(
            select(MentorProfile)
            .options(selectinload(MentorProfile.guidance_areas))
            .where(
                MentorProfile.verification_status == MentorVerification.VERIFIED,
                MentorProfile.is_accepting.is_(True),
            )
        )
    )
    mentors_by_area: dict[int, list[MentorProfile]] = {}
    mentor_skill_counts: Counter[str] = Counter()
    skill_labels: dict[str, str] = {}
    for mp in accepting_mentors:
        for area in mp.guidance_areas:
            mentors_by_area.setdefault(area.area_id, []).append(mp)
        for sk in mp.skills or []:
            clean = sk.strip()
            if clean:
                low = clean.lower()
                skill_labels.setdefault(low, clean)
                mentor_skill_counts[low] += 1

    student_area_counts = dict(
        db.execute(
            select(student_guidance_areas.c.area_id, func.count())
            .group_by(student_guidance_areas.c.area_id)
        ).all()
    )
    active_load_rows = dict(
        db.execute(
            select(
                MentorProfile.user_id,
                occupied_mentees(MentorProfile.user_id).label("load"),
            )
        ).all()
    )
    req_rows = db.execute(
        select(MentoringRequest.area_id, MentoringRequest.status, func.count())
        .group_by(MentoringRequest.area_id, MentoringRequest.status)
    ).all()
    req_by_area: dict[int, Counter[str]] = {}
    total_by_status: Counter[str] = Counter()
    for area_id, status, cnt in req_rows:
        st = status.value if hasattr(status, "value") else str(status)
        req_by_area.setdefault(area_id, Counter())[st] += int(cnt)
        total_by_status[st] += int(cnt)

    open_queries_by_cat = dict(
        db.execute(
            select(SupportQuery.category, func.count())
            .where(SupportQuery.status != SupportQueryStatus.CLOSED)
            .group_by(SupportQuery.category)
        ).all()
    )
    student_skill_rows = list(db.scalars(select(StudentProfile.skills)))
    student_skill_counts: Counter[str] = Counter()
    for row_skills in student_skill_rows:
        for sk in row_skills or []:
            clean = str(sk).strip()
            if clean:
                low = clean.lower()
                skill_labels.setdefault(low, clean)
                student_skill_counts[low] += 1

    now = datetime.now(UTC)
    d30 = now - timedelta(days=30)
    d60 = now - timedelta(days=60)
    recent_signups = (
        db.scalar(select(func.count()).select_from(User).where(User.role != UserRole.ADMIN, User.created_at >= d30))
        or 0
    )
    prior_signups = (
        db.scalar(
            select(func.count())
            .select_from(User)
            .where(User.role != UserRole.ADMIN, User.created_at >= d60, User.created_at < d30)
        )
        or 0
    )
    growth_pct = (
        round(((recent_signups - prior_signups) / prior_signups) * 100)
        if prior_signups > 0
        else (100 if recent_signups > 0 else 0)
    )

    exp_avg = db.scalar(select(func.avg(PlatformExperience.rating)))
    exp_count = db.scalar(select(func.count()).select_from(PlatformExperience)) or 0
    pending_verifications = (
        db.scalar(
            select(func.count())
            .select_from(MentorProfile)
            .where(MentorProfile.verification_status == MentorVerification.PENDING)
        )
        or 0
    )

    area_gaps: list[dict[str, Any]] = []
    recruitment_priorities: list[str] = []
    total_free_slots = 0
    total_capacity = 0
    for area in areas:
        verified_accepting = mentors_by_area.get(area.area_id, [])
        area_cap = sum(m.max_mentees for m in verified_accepting)
        free_slots = sum(
            max(0, m.max_mentees - int(active_load_rows.get(m.user_id, 0) or 0))
            for m in verified_accepting
        )
        total_free_slots += free_slots
        total_capacity += area_cap

        student_interest = int(student_area_counts.get(area.area_id, 0) or 0)
        area_reqs = sum(req_by_area.get(area.area_id, Counter()).values())
        unanswered = (
            req_by_area.get(area.area_id, Counter()).get(RequestStatus.EXPIRED.value, 0)
            + req_by_area.get(area.area_id, Counter()).get(RequestStatus.REJECTED.value, 0)
        )
        demand_pressure = max(student_interest, area_reqs)
        expiry_risk_pct = round((unanswered / area_reqs) * 100) if area_reqs > 0 else 0
        pressure_index = round(
            (demand_pressure / max(1, free_slots)) * (1 + expiry_risk_pct / 100),
            2,
        )

        if (free_slots == 0 and demand_pressure > 0) or demand_pressure > free_slots * 2:
            gap_level = "HIGH"
        elif demand_pressure > free_slots or len(verified_accepting) < 2:
            gap_level = "MEDIUM"
        else:
            gap_level = "HEALTHY"

        area_gaps.append(
            {
                "area_id": area.area_id,
                "area": area.name,
                "category": area.category,
                "interested_students": student_interest,
                "total_requests": area_reqs,
                "available_mentors": len(verified_accepting),
                "free_slots": free_slots,
                "expired_or_rejected": unanswered,
                "expiry_risk_pct": expiry_risk_pct,
                "pressure_index": pressure_index,
                "gap_level": gap_level,
            }
        )

    area_gaps.sort(key=lambda g: (0 if g["gap_level"] == "HIGH" else 1 if g["gap_level"] == "MEDIUM" else 2, -g["pressure_index"]))

    for g in area_gaps:
        if g["gap_level"] in ("HIGH", "MEDIUM"):
            recruitment_priorities.append(
                f"{g['area']}: {g['interested_students']} student(s), {g['total_requests']} request(s), "
                f"{g['free_slots']} open slot(s) (pressure index {g['pressure_index']}, {g['gap_level']})."
            )
    if not recruitment_priorities:
        recruitment_priorities.append(
            "Mentor capacity currently covers student demand across all active guidance areas."
        )

    underserved_skills = []
    for low, stu_cnt in student_skill_counts.most_common():
        men_cnt = mentor_skill_counts.get(low, 0)
        if stu_cnt > men_cnt:
            underserved_skills.append(
                {
                    "skill": skill_labels[low],
                    "student_demand": stu_cnt,
                    "mentor_supply": men_cnt,
                    "deficit": stu_cnt - men_cnt,
                }
            )
    underserved_skills.sort(key=lambda x: (-x["deficit"], -x["student_demand"]))
    underserved_skills = underserved_skills[:6]

    recommendations: list[str] = []
    if pending_verifications > 0:
        recommendations.append(
            f"Verify {pending_verifications} pending mentor application(s) to unlock immediate capacity."
        )
    if underserved_skills:
        top_skills = ", ".join(s["skill"] for s in underserved_skills[:3])
        recommendations.append(
            f"Target mentor onboarding for high-demand student skills: {top_skills}."
        )
    expired_cnt = total_by_status.get(RequestStatus.EXPIRED.value, 0)
    if expired_cnt > 0:
        recommendations.append(
            f"{expired_cnt} mentoring request(s) expired after 48h — nudge idle mentors or pause non-responding slots."
        )
    if open_queries_by_cat:
        top_cat, top_n = max(open_queries_by_cat.items(), key=lambda kv: kv[1])
        cat_label = top_cat.value if hasattr(top_cat, "value") else str(top_cat)
        recommendations.append(
            f"Top active support topic is {cat_label} ({top_n} open ticket(s)) — publish a quick help note."
        )
    if growth_pct >= 25:
        recommendations.append(
            f"30-day cohort signups grew +{growth_pct}% ({recent_signups} vs. {prior_signups}) — scale mentor capacity proactively."
        )
    if not recommendations:
        recommendations.append(
            "Demand, mentor capacity, and request turnaround are balanced across active domains."
        )

    high_areas = [g["area"] for g in area_gaps if g["gap_level"] == "HIGH"]
    workshop_ideas = [
        f"Host a group Q&A clinic for {', '.join(high_areas[:2])}"
        if high_areas
        else "Run an introductory career-planning AMA with alumni mentors",
        (
            f"Organize a hands-on workshop on {underserved_skills[0]['skill']} to cover immediate student interest."
            if underserved_skills
            else "Organize a Peer Resume & Portfolio Review session using one-time chat mode."
        ),
    ]

    utilization_pct = (
        round(((total_capacity - total_free_slots) / total_capacity) * 100)
        if total_capacity > 0
        else 0
    )
    summary = (
        f"Statistical model across {len(areas)} area(s): {utilization_pct}% mentor slot utilization, "
        f"{recent_signups} 30-day signup(s) ({'+' if growth_pct > 0 else ''}{growth_pct}% vs prior 30d), "
        f"and {pending_verifications} pending mentor review(s)."
        + (f" Platform rating: {float(exp_avg):.1f}/5 ({exp_count} reviews)." if exp_avg else "")
    )

    return {
        "summary": summary,
        "utilization_pct": utilization_pct,
        "recent_signups_30d": recent_signups,
        "growth_pct_30d": growth_pct,
        "area_gaps": area_gaps,
        "underserved_skills": underserved_skills,
        "recruitment_priorities": recruitment_priorities,
        "recommendations": recommendations,
        "workshop_ideas": workshop_ideas,
        "pending_verifications": pending_verifications,
        "experience_average": round(float(exp_avg), 1) if exp_avg is not None else None,
        "experience_count": int(exp_count),
    }
