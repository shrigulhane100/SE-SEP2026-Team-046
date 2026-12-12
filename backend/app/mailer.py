"""Email delivery and RFC-5545 iCalendar invite generation utilities."""

from __future__ import annotations

import html
import logging
import smtplib
from datetime import UTC, datetime
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path

from fastapi import BackgroundTasks

from app.config import Settings
from app.models import User

logger = logging.getLogger(__name__)
APP_DIR = Path(__file__).resolve().parent
EMAIL_TEMPLATE_PATH = APP_DIR / "templates" / "email.html"
EMAIL_LOGO_PATH = APP_DIR / "assets" / "logo.png"


def _admin_contact_email(settings: Settings) -> str:
    return (settings.default_admin_email or "").strip() or settings.contact_email


def _render_email_html(
    *,
    settings: Settings,
    subject: str,
    greeting: str,
    body_text: str,
    badge: str | None = None,
    heading: str | None = None,
    highlight_label: str | None = None,
    highlight_value: str | None = None,
    highlight_hint: str | None = None,
    cta_label: str | None = None,
    cta_url: str | None = None,
    has_logo: bool = True,
) -> str:
    portal_url = settings.frontend_url.rstrip("/")
    admin_email = _admin_contact_email(settings)
    template = EMAIL_TEMPLATE_PATH.read_text(encoding="utf-8")

    logo_html = (
        '<img src="cid:rockstarz-logo" alt="Rock Starz Mentoring" width="200" '
        'style="display:block;margin:0 auto;max-width:200px;width:100%;height:auto;border:0;" />'
        if has_logo
        else '<span style="font-size:20px;font-weight:800;color:#292447;">Rock Starz</span>'
    )
    badge_html = (
        '<div style="display:inline-block;margin:0 auto 12px auto;padding:5px 14px;'
        'border-radius:999px;background-color:#EAE5FA;color:#6558B8;font-size:11px;'
        f'font-weight:700;letter-spacing:0.7px;text-transform:uppercase;text-align:center;">{html.escape(badge)}</div>'
        if badge
        else ""
    )
    paragraphs = [
        f'<p style="margin:0 0 12px 0;text-align:center;">{html.escape(line).replace("  ", " &nbsp;")}</p>'
        for line in body_text.strip().splitlines()
        if line.strip()
    ]
    highlight_html = ""
    if highlight_value:
        lbl = html.escape(highlight_label or "Details")
        val = html.escape(highlight_value)
        hint = (
            f'<div style="margin-top:6px;font-size:12px;color:#554E82;text-align:center;">{html.escape(highlight_hint)}</div>'
            if highlight_hint
            else ""
        )
        highlight_html = (
            '<div style="margin:18px auto;padding:18px 22px;border-radius:14px;'
            'background-color:#F5F2FD;border:1px solid #C9BEF2;text-align:center;">'
            f'<div style="font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:0.7px;color:#6558B8;margin-bottom:6px;text-align:center;">{lbl}</div>'
            f'<div style="font-size:28px;font-weight:800;letter-spacing:6px;color:#292447;font-family:monospace;text-align:center;">{val}</div>'
            f"{hint}</div>"
        )
    cta_html = ""
    if cta_label and cta_url:
        safe_url = html.escape(cta_url, quote=True)
        safe_lbl = html.escape(cta_label)
        cta_html = (
            '<div style="margin:22px 0 8px 0;text-align:center;">'
            f'<a href="{safe_url}" style="display:inline-block;padding:12px 26px;'
            'border-radius:10px;background-color:#6558B8;color:#FFFFFF;'
            f'font-size:14px;font-weight:700;text-decoration:none;text-align:center;">{safe_lbl}</a>'
            '</div>'
            f'<p style="margin:8px 0 0 0;font-size:12px;color:#6B6593;word-break:break-all;text-align:center;">'
            f'Or open directly: <a href="{safe_url}" style="color:#6558B8;">{safe_url}</a></p>'
        )

    replacements = {
        "__SUBJECT__": html.escape(subject),
        "__LOGO_HTML__": logo_html,
        "__BADGE_HTML__": badge_html,
        "__HEADING__": html.escape(heading or subject),
        "__GREETING__": html.escape(greeting),
        "__BODY_HTML__": "".join(paragraphs),
        "__HIGHLIGHT_HTML__": highlight_html,
        "__CTA_HTML__": cta_html,
        "__ADMIN_EMAIL__": html.escape(admin_email),
        "__PORTAL_URL__": html.escape(portal_url, quote=True),
        "__PORTAL_LABEL__": html.escape(portal_url.removeprefix("https://").removeprefix("http://")),
    }
    rendered = template
    for key, val in replacements.items():
        rendered = rendered.replace(key, val)
    return rendered


def build_email_message(
    *,
    settings: Settings,
    to_email: str,
    subject: str,
    body_text: str,
    recipient_name: str | None = None,
    badge: str | None = None,
    heading: str | None = None,
    highlight_label: str | None = None,
    highlight_value: str | None = None,
    highlight_hint: str | None = None,
    cta_label: str | None = None,
    cta_url: str | None = None,
    ics_content: str | None = None,
    ics_filename: str = "invite.ics",
) -> EmailMessage:
    admin_email = _admin_contact_email(settings)
    portal_url = settings.frontend_url.rstrip("/")
    plain_footer = (
        f"\n\n--\n"
        f"Need help? Contact the Programme Admin at {admin_email}\n"
        f"Rock Starz Platform: {portal_url}"
    )
    full_text = body_text.rstrip() + plain_footer

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr(("Rock Starz Mentoring", settings.smtp_from))
    msg["To"] = to_email
    if admin_email:
        msg["Reply-To"] = admin_email
    msg.set_content(full_text)

    has_logo = EMAIL_LOGO_PATH.is_file()
    greeting = f"Hi {recipient_name}," if recipient_name else "Hello,"
    html_body = _render_email_html(
        settings=settings,
        subject=subject,
        greeting=greeting,
        body_text=body_text,
        badge=badge,
        heading=heading,
        highlight_label=highlight_label,
        highlight_value=highlight_value,
        highlight_hint=highlight_hint,
        cta_label=cta_label,
        cta_url=cta_url or portal_url,
        has_logo=has_logo,
    )
    msg.add_alternative(html_body, subtype="html")
    if has_logo:
        html_part = msg.get_payload()[-1]
        html_part.add_related(
            EMAIL_LOGO_PATH.read_bytes(),
            maintype="image",
            subtype="png",
            cid="rockstarz-logo",
            filename="rockstarz-logo.png",
        )
    if ics_content:
        msg.add_attachment(
            ics_content.encode("utf-8"),
            maintype="text",
            subtype="calendar",
            filename=ics_filename,
        )
    return msg


def _ics_escape(value: str) -> str:
    return (
        (value or "")
        .replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def build_ics_invite(
    *,
    uid: str,
    title: str,
    description: str,
    starts_at: datetime,
    ends_at: datetime,
    organizer_email: str,
    attendee_emails: list[str],
    location: str = "",
    method: str = "REQUEST",
) -> str:
    """Build a standard RFC-5545 .ics calendar payload for email and download."""
    start_utc = starts_at.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")
    end_utc = ends_at.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")
    stamp_utc = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Rock Starz//Mentoring Platform//EN",
        "CALSCALE:GREGORIAN",
        f"METHOD:{method}",
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{stamp_utc}",
        f"DTSTART:{start_utc}",
        f"DTEND:{end_utc}",
        f"SUMMARY:{_ics_escape(title)}",
        f"DESCRIPTION:{_ics_escape(description)}",
        f"ORGANIZER:mailto:{organizer_email}",
    ]
    if location:
        lines.append(f"LOCATION:{_ics_escape(location)}")
        lines.append(f"URL:{location}")
    for addr in attendee_emails:
        if addr:
            lines.append(
                f"ATTENDEE;CUTYPE=INDIVIDUAL;ROLE=REQ-PARTICIPANT;RSVP=TRUE:mailto:{addr}"
            )
    lines.extend(["STATUS:CONFIRMED" if method == "REQUEST" else "STATUS:CANCELLED", "END:VEVENT", "END:VCALENDAR"])
    return "\r\n".join(lines) + "\r\n"


def should_email_user(user: User | None) -> bool:
    """Return True when the user allows notification emails (default True)."""
    if user is None or not isinstance(user.email, str) or not user.email or not user.is_active:
        return False
    settings = user.settings if isinstance(user.settings, dict) else {}
    return bool(settings.get("email_notifications", True))


def _deliver_smtp(
    *,
    settings: Settings,
    to_email: str,
    subject: str,
    body_text: str,
    recipient_name: str | None = None,
    badge: str | None = None,
    heading: str | None = None,
    highlight_label: str | None = None,
    highlight_value: str | None = None,
    highlight_hint: str | None = None,
    cta_label: str | None = None,
    cta_url: str | None = None,
    ics_content: str | None = None,
    ics_filename: str = "invite.ics",
) -> None:
    if not settings.mail_enabled or not settings.smtp_host:
        preview = f"[MAIL PREVIEW] to={to_email} subject={subject!r}\n{body_text}"
        logger.info(preview)
        logging.getLogger("uvicorn.error").info(preview)
        return

    msg = build_email_message(
        settings=settings,
        to_email=to_email,
        subject=subject,
        body_text=body_text,
        recipient_name=recipient_name,
        badge=badge,
        heading=heading,
        highlight_label=highlight_label,
        highlight_value=highlight_value,
        highlight_hint=highlight_hint,
        cta_label=cta_label,
        cta_url=cta_url,
        ics_content=ics_content,
        ics_filename=ics_filename,
    )

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as client:
            if settings.smtp_use_tls:
                client.starttls()
            if settings.smtp_username and settings.smtp_password is not None:
                client.login(
                    settings.smtp_username,
                    settings.smtp_password.get_secret_value(),
                )
            client.send_message(msg)
        ok_msg = f"[MAIL SENT] to={to_email} subject={subject!r}"
        logger.info(ok_msg)
        logging.getLogger("uvicorn.error").info(ok_msg)
    except Exception as exc:
        logger.exception("SMTP dispatch failed for recipient=%s", to_email)
        logging.getLogger("uvicorn.error").error(
            "[MAIL FAILED] to=%s subject=%r error=%s", to_email, subject, exc
        )


def queue_email(
    background_tasks: BackgroundTasks | None,
    *,
    settings: Settings,
    to_email: str,
    subject: str,
    body_text: str,
    recipient_name: str | None = None,
    badge: str | None = None,
    heading: str | None = None,
    highlight_label: str | None = None,
    highlight_value: str | None = None,
    highlight_hint: str | None = None,
    cta_label: str | None = None,
    cta_url: str | None = None,
    ics_content: str | None = None,
    ics_filename: str = "invite.ics",
) -> None:
    """Schedule non-blocking email delivery (or run inline if no BackgroundTasks)."""
    if not to_email:
        return
    kwargs = dict(
        settings=settings,
        to_email=to_email,
        subject=subject,
        body_text=body_text,
        recipient_name=recipient_name,
        badge=badge,
        heading=heading,
        highlight_label=highlight_label,
        highlight_value=highlight_value,
        highlight_hint=highlight_hint,
        cta_label=cta_label,
        cta_url=cta_url,
        ics_content=ics_content,
        ics_filename=ics_filename,
    )
    if background_tasks is not None:
        background_tasks.add_task(_deliver_smtp, **kwargs)
    else:
        _deliver_smtp(**kwargs)
