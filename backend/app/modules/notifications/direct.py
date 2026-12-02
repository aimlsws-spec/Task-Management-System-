"""Emails sent straight to a person because of an account change (invitation, added by the Admin, new role, department head,
welcome). They are queued like every other email (retries, log, Admin page) and are never held for working hours.
No password is ever put in an email."""

import logging
from urllib.parse import quote_plus, urlparse

from fastapi import Request
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import get_settings
from app.modules.notifications import mailer, templates
from app.modules.notifications.models import EmailLog

log = logging.getLogger("tms.notifications.direct")


def _base_url(request: Request | None = None) -> str:
    if request:
        origin = request.headers.get("origin")
        if origin and origin.startswith(("http://", "https://")):
            return origin.rstrip("/")
        referer = request.headers.get("referer")
        if referer and referer.startswith(("http://", "https://")):
            p = urlparse(referer)
            return f"{p.scheme}://{p.netloc}".rstrip("/")
    return get_settings().app_base_url.rstrip("/")


def _queue(
    db: Session,
    to_email: str,
    to_user_id: int | None,
    subject: str,
    body: str,
    path: str,
    cta: str,
    request: Request | None = None,
) -> None:
    base = _base_url(request)
    title = subject.removeprefix("[SeaWind] ")
    text, html = templates.email_bodies(title, body, base + path, False, cta)
    row = EmailLog(to_user_id=to_user_id, to_email=to_email, subject=subject[:255], body_text=text, body_html=html, urgent=True,
                    next_attempt_at=clock.utcnow())
    db.add(row)
    db.flush()
    if mailer.real_mail_server() and not mailer.is_reserved_recipient(to_email):
        try:
            b = mailer.send_message(mailer.build_message(row))
            row.backend = (b or "smtp")[:10]
            row.status = "sent"
            row.sent_at = clock.utcnow()
            row.last_error = None
        except Exception as exc:
            log.warning("Immediate direct email delivery to %s failed: %s", to_email, exc)
            row.last_error = f"{type(exc).__name__}: {exc}"[:1000]


def invitation(
    db: Session,
    role_name: str,
    email: str,
    has_account: bool,
    user_id: int | None,
    company_name: str | None = None,
    dept_name: str | None = None,
    request: Request | None = None,
) -> None:
    team_suffix = f" at {company_name}" if company_name else ""
    dept_suffix = f" in the {dept_name} department" if dept_name else ""
    if has_account:
        _queue(
            db,
            email,
            user_id,
            f"[SeaWind] You are now {role_name}{team_suffix} in SeaWind Task Management",
            f"The administrator made you {role_name}{team_suffix}{dept_suffix}. Sign in again to use your new access.",
            "/login",
            "Sign in",
            request=request,
        )
    else:
        _queue(
            db,
            email,
            user_id,
            f"[SeaWind] You are invited to join{team_suffix} as {role_name}",
            f"You have been invited to join{team_suffix} as {role_name}{dept_suffix}. "
            f"Create your account with this email address ({email}) and your profile and access will be set up automatically.",
            f"/signup?email={quote_plus(email)}",
            "Create your account",
            request=request,
        )


def added_by_admin(db: Session, email: str, user_id: int, full_name: str, role_names: list[str], dept_name: str) -> None:
    roles = ", ".join(role_names) or "Employee"
    _queue(db, email, user_id, f"[SeaWind] Your SeaWind Task Management account is ready ({roles})",
           f"Hello {full_name}, the administrator created your account as {roles} in {dept_name}. Sign in with this email address ({email}) "
           "and the temporary password the administrator gave you. You will be asked to choose your own password.", "/login", "Sign in")


def role_changed(db: Session, email: str, user_id: int, role_names: list[str]) -> None:
    roles = ", ".join(role_names) or "Employee"
    _queue(db, email, user_id, f"[SeaWind] Your role is now {roles}",
           f"The administrator changed your role to {roles}. Sign in again to use your new access.", "/login", "Sign in")


def head_named(db: Session, email: str, user_id: int, dept_name: str) -> None:
    _queue(db, email, user_id, f"[SeaWind] You are now the head of {dept_name}",
           f"The administrator made you the head of {dept_name}. Your team will report to you and you will be told about their tasks. "
           "Sign in again to use your new access.", "/login", "Sign in")


def welcome(db: Session, email: str, user_id: int, full_name: str, role_name: str, needs_onboarding: bool = True) -> None:
    if needs_onboarding:
        body = f"Hello {full_name}, your account is created ({role_name}). Sign in to finish setting up: choose your department and designation."
    else:
        body = f"Hello {full_name}, your account is created as {role_name}. Sign in to access your dashboard."
    _queue(db, email, user_id, "[SeaWind] Welcome to SeaWind Task Management", body, "/login", "Sign in")


def join_request(db: Session, email: str, user_id: int, applicant_name: str, applicant_email: str, company_name: str, dept_name: str | None = None) -> None:
    dept_str = f" ({dept_name})" if dept_name else ""
    dept_body = f" in the {dept_name} department" if dept_name else ""
    subject = f"[SeaWind] Join Request: {applicant_name} wants to join {company_name}{dept_str}"
    body = (
        f"{applicant_name} ({applicant_email}) has signed up and requested permission to join the {company_name} team{dept_body}.\n\n"
        "As an authorized CEO / Owner, please review the application and approve or decline access."
    )
    _queue(db, email, user_id, subject, body, "/employees", "Review Join Request")


def join_request_submitted(db: Session, email: str, user_id: int, full_name: str, company_name: str, dept_name: str | None = None) -> None:
    dept_body = f" in the {dept_name} department" if dept_name else ""
    subject = f"[SeaWind] Your request to join {company_name} has been received"
    body = (
        f"Hello {full_name},\n\n"
        f"Thank you for registering. Your request to join {company_name}{dept_body} has been sent to company leadership (CEO & Owner) for approval.\n\n"
        "You will receive an email confirmation as soon as your account is approved."
    )
    _queue(db, email, user_id, subject, body, "/login", "Check Status")


def employee_approved(db: Session, email: str, user_id: int, full_name: str, company_name: str) -> None:
    subject = f"[SeaWind] Congratulations! Your request to join {company_name} was approved"
    body = (
        f"Hello {full_name},\n\n"
        f"Great news! Company leadership has approved your request to join {company_name}.\n\n"
        "Your employee account is now fully active. Sign in to access your tasks, projects, and dashboard."
    )
    _queue(db, email, user_id, subject, body, "/login", "Sign in to Workspace")


def employee_rejected(db: Session, email: str, user_id: int, full_name: str, company_name: str) -> None:
    subject = f"[SeaWind] Update regarding your join request for {company_name}"
    body = (
        f"Hello {full_name},\n\n"
        f"Thank you for your interest in joining {company_name}. Leadership has reviewed your application and was unable to approve it at this time.\n\n"
        "If you believe this is in error, please contact your company administrator."
    )
    _queue(db, email, user_id, subject, body, "/login", "Go to SeaWind")

