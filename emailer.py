from contextlib import contextmanager
from contextvars import ContextVar
import os
import smtplib
from email.message import EmailMessage
from typing import Iterator

_active_smtp: ContextVar[smtplib.SMTP_SSL | None] = ContextVar("_active_smtp", default=None)


def _smtp_credentials() -> tuple[str, str]:
    gmail_user = os.environ.get("GMAIL_USER", "").strip()
    gmail_app_password = os.environ.get("GMAIL_APP_PASSWORD", "").strip()
    if not gmail_user or not gmail_app_password:
        raise RuntimeError("GMAIL_USER and GMAIL_APP_PASSWORD must be configured.")
    return gmail_user, gmail_app_password


@contextmanager
def smtp_batch_session() -> Iterator[None]:
    """Reuse a single Gmail SMTP_SSL connection across batch email sends."""
    gmail_user, gmail_app_password = _smtp_credentials()
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as smtp:
        smtp.login(gmail_user, gmail_app_password)
        token = _active_smtp.set(smtp)
        try:
            yield
        finally:
            _active_smtp.reset(token)


def _smtp_send(to_email: str, subject: str, body: str, html_body: str | None = None) -> None:
    gmail_user, gmail_app_password = _smtp_credentials()

    msg = EmailMessage()
    msg["From"] = gmail_user
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)
    if html_body:
        msg.add_alternative(html_body, subtype="html")

    existing = _active_smtp.get()
    if existing is not None:
        existing.send_message(msg)
        return

    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as smtp:
        smtp.login(gmail_user, gmail_app_password)
        smtp.send_message(msg)


def send_otp_email(to_email: str, code: str, heading: str = "Your Human Wrapped 2026 Verification Code") -> None:
    body = (
        f"{heading}\n\n"
        f"Verification Code: {code}\n\n"
        "This code expires in 10 minutes. Never share this code with anyone."
    )
    _smtp_send(to_email=to_email, subject=heading, body=body)


def send_unlock_alert(recipient_label: str, slug: str, unlocked_at_iso: str) -> None:
    admin_email = os.environ.get("ADMIN_EMAIL", "").strip()
    if not admin_email:
        return
    subject = f"Human Wrapped Unlocked: {recipient_label}"
    body = (
        f"Your 2026 Human Wrapped for '{recipient_label}' (/w/{slug}) was unlocked for the first time.\n\n"
        f"Unlocked at (UTC): {unlocked_at_iso}\n"
    )
    _smtp_send(to_email=admin_email, subject=subject, body=body)


def send_reply_alert(recipient_label: str, author_name: str, reply_body: str) -> None:
    admin_email = os.environ.get("ADMIN_EMAIL", "").strip()
    if not admin_email:
        return
    subject = f"New Reply Letter from {author_name} ({recipient_label})"
    body = (
        f"{author_name} wrote a Reply Letter on '{recipient_label}'s 2026 Human Wrapped:\n\n"
        f"{reply_body}\n"
    )
    _smtp_send(to_email=admin_email, subject=subject, body=body)
