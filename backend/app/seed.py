"""Seed baseline guidance areas and .env-configured administrator accounts."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import DatabaseSettings, Settings
from app.db import create_db_engine
from app.models import GuidanceArea, User, UserRole
from app.security import hash_password

AREAS = [
    ("Placements", "PLACEMENT"),
    ("Higher Studies", "HIGHER_STUDIES"),
    ("Research", "HIGHER_STUDIES"),
    ("Entrepreneurship", "ENTREPRENEURSHIP"),
    ("Career Clarity", "CAREER_CLARITY"),
    ("Presenting an Online Degree", "CAREER_CLARITY"),
]


def ensure_bootstrap_data(
    db: Session,
    *,
    admin_name: str | None = None,
    admin_email: str | None = None,
    admin_password: str | None = None,
    admin_staff_type: str = "PROGRAMME_ADMIN",
    secondary_admin_name: str | None = None,
    secondary_admin_email: str | None = None,
    secondary_admin_password: str | None = None,
    secondary_admin_staff_type: str = "PROGRAMME_COORDINATOR",
) -> dict[str, GuidanceArea]:
    """Ensure baseline guidance areas and configured default admin accounts exist."""
    areas: dict[str, GuidanceArea] = {}
    for name, category in AREAS:
        area = db.scalar(select(GuidanceArea).where(func.lower(GuidanceArea.name) == name.lower()))
        if area is None:
            area = GuidanceArea(name=name, category=category)
            db.add(area)
        areas[name] = area
    db.flush()

    candidates = [
        (admin_name or "Programme Admin", admin_email, admin_password, admin_staff_type),
        (secondary_admin_name or "Programme Coordinator", secondary_admin_email, secondary_admin_password, secondary_admin_staff_type),
    ]
    for raw_name, raw_email, raw_pw, raw_staff in candidates:
        if raw_email and raw_pw and raw_pw != "replace_me" and 8 <= len(raw_pw) <= 128:
            normalized_email = raw_email.strip().lower()
            if db.scalar(select(User.user_id).where(func.lower(User.email) == normalized_email)) is None:
                db.add(
                    User(
                        name=raw_name.strip(),
                        email=normalized_email,
                        role=UserRole.ADMIN,
                        staff_type=(raw_staff or "PROGRAMME_ADMIN").strip(),
                        password_hash=hash_password(raw_pw),
                        email_verified=True,
                    )
                )
                db.flush()
    return areas


def main() -> None:
    settings = Settings()
    admin_pw = settings.default_admin_password.get_secret_value() if settings.default_admin_password else None
    sec_pw = settings.secondary_admin_password.get_secret_value() if settings.secondary_admin_password else None
    engine = create_db_engine(DatabaseSettings())
    with Session(engine) as db:
        ensure_bootstrap_data(
            db,
            admin_name=settings.default_admin_name,
            admin_email=settings.default_admin_email,
            admin_password=admin_pw,
            admin_staff_type=settings.default_admin_staff_type,
            secondary_admin_name=settings.secondary_admin_name,
            secondary_admin_email=settings.secondary_admin_email,
            secondary_admin_password=sec_pw,
            secondary_admin_staff_type=settings.secondary_admin_staff_type,
        )
        db.commit()
    engine.dispose()
    seeded = [e for e, p in ((settings.default_admin_email, admin_pw), (settings.secondary_admin_email, sec_pw)) if e and p and p != "replace_me"]
    print("Seed complete." + (f" Admins: {', '.join(seeded)}" if seeded else ""))


if __name__ == "__main__":
    main()
