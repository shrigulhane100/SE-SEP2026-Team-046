"""Seed reference data (and optional demo accounts) for local development.

    python -m app.seed            # guidance areas only (required: the frontend lists them)
    python -m app.seed --demo     # also demo mentors/students/admin (password: Demo#2026pass)

Safe to run more than once.
"""

import argparse

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import DatabaseSettings
from app.db import create_db_engine
from app.models import (
    GuidanceArea, MentorProfile, MentorVerification, StudentProfile, User, UserRole,
)
from app.security import hash_password

AREAS = [("Placements", "PLACEMENT"), ("Higher Studies", "HIGHER_STUDIES"), ("Research", "HIGHER_STUDIES"),
         ("Entrepreneurship", "ENTREPRENEURSHIP"), ("Career Clarity", "CAREER_CLARITY"),
         ("Presenting an Online Degree", "CAREER_CLARITY")]
DEMO_PASSWORD = "Demo#2026pass"
MENTORS = [("Arun Kumar", "arun@rockstarz.dev", "Industry Professional", "Information Technology", "Senior Software Engineer", "Sample Tech Ltd", 6, 3, ["Placements", "Career Clarity"]),
           ("Priya Sharma", "priya@rockstarz.dev", "Research Mentor", "Research", "Research Associate", "Sample Research Lab", 4, 4, ["Research", "Higher Studies"]),
           ("Rahul Menon", "rahul@rockstarz.dev", "Entrepreneur", "Entrepreneurship", "Founder", "Sample Startup", 8, 5, ["Entrepreneurship", "Career Clarity"])]


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed Rock Starz reference data.")
    parser.add_argument("--demo", action="store_true", help="also create demo accounts")
    args = parser.parse_args()
    engine = create_db_engine(DatabaseSettings())
    with Session(engine) as db:
        areas = {}
        for name, category in AREAS:
            area = db.scalar(select(GuidanceArea).where(func.lower(GuidanceArea.name) == name.lower()))
            if area is None:
                area = GuidanceArea(name=name, category=category)
                db.add(area)
            areas[name] = area
        db.flush()
        if args.demo:
            def account(name, email, role):
                user = db.scalar(select(User).where(func.lower(User.email) == email))
                if user is None:
                    user = User(name=name, email=email, role=role, password_hash=hash_password(DEMO_PASSWORD))
                    db.add(user)
                    db.flush()
                    return user, True
                return user, False
            account("Programme Admin", "admin@rockstarz.dev", UserRole.ADMIN)
            for name, email, mtype, industry, role, org, years, cap, areas_ in MENTORS:
                user, new = account(name, email, UserRole.MENTOR)
                if new:
                    db.add(MentorProfile(user_id=user.user_id, mentor_type=mtype, industry=industry, current_role=role, organisation=org,
                                         experience_years=years, bio=f"{role} at {org}. Happy to guide students.", max_mentees=cap, is_accepting=True,
                                         verification_status=MentorVerification.VERIFIED, guidance_areas=[areas[a] for a in areas_]))
            user, new = account("Alex Student", "student@rockstarz.dev", UserRole.STUDENT)
            if new:
                db.add(StudentProfile(user_id=user.user_id, roll_number="24F2000101", career_objective="PLACEMENT",
                                      guidance_areas=[areas["Placements"], areas["Career Clarity"]]))
        db.commit()
    engine.dispose()
    print("Seed complete." + (f" Demo password: {DEMO_PASSWORD}" if args.demo else ""))


if __name__ == "__main__":
    main()
