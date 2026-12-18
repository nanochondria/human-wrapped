from contextlib import contextmanager
from contextvars import ContextVar
import html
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
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=8) as smtp:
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

    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=8) as smtp:
        smtp.login(gmail_user, gmail_app_password)
        smtp.send_message(msg)


def send_otp_email(to_email: str, code: str, heading: str = "Your Human Wrapped 2026 Verification Code") -> None:
    body = (
        f"{heading}\n\n"
        f"Verification Code: {code}\n\n"
        "This code expires in 10 minutes. Never share this code with anyone."
    )
    _smtp_send(to_email=to_email, subject=heading, body=body)


def send_pre_registered_unlock_email(to_email: str, sender_name: str, code: str, magic_url: str) -> None:
    """Sent at unlock time to pre-registered recipients (includes both 6-digit OTP and 1-click link)."""
    subject = f"{sender_name}'s 2026 Human Wrapped is Ready"
    body = (
        f"{sender_name} made a 2026 Human Wrapped for you — your countdown just hit zero!\n\n"
        f"If the page is still open, enter this 6-digit verification code:\n{code}\n(Expires in 10 minutes)\n\n"
        f"Or open your Wrapped directly with 1 click (no code needed):\n{magic_url}\n"
    )
    safe_sender = html.escape(sender_name)
    safe_code = html.escape(code)
    safe_url = html.escape(magic_url, quote=True)
    html_body = f"""<!DOCTYPE html>
<html>
  <body style="margin:0;padding:24px;background-color:#07080B;color:#F4EFE4;font-family:Inter,Arial,sans-serif;">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:520px;margin:0 auto;background-color:#111318;border:1px solid #F2B84B;border-radius:16px;overflow:hidden;">
      <tr>
        <td style="padding:28px 24px;text-align:center;">
          <p style="margin:0 0 8px 0;font-family:'JetBrains Mono',monospace;font-size:11px;letter-spacing:0.2em;text-transform:uppercase;color:#F2B84B;">
            PRIORITY DISPATCH // TAU CETI ORBIT
          </p>
          <h1 style="margin:0 0 14px 0;font-size:22px;line-height:1.3;color:#FFE299;">
            {safe_sender} made a 2026 Human Wrapped for you
          </h1>
          <p style="margin:0 0 16px 0;font-size:14px;line-height:1.6;color:#F4EFE4;">
            If the countdown page is still open, enter this 6-digit code:
          </p>
          <div style="display:inline-block;padding:12px 24px;margin:0 0 20px 0;background-color:#07080B;border:1px solid #F2B84B;border-radius:12px;font-family:'JetBrains Mono',monospace;font-size:28px;font-weight:800;letter-spacing:0.3em;color:#FFE299;">
            {safe_code}
          </div>
          <p style="margin:0 0 16px 0;font-size:13px;line-height:1.5;color:#F4EFE4;opacity:0.85;">
            Or open it straight away without entering a code:
          </p>
          <a href="{safe_url}" style="display:inline-block;padding:14px 26px;background-color:#F2B84B;color:#07080B;text-decoration:none;font-weight:800;font-size:13px;letter-spacing:0.1em;text-transform:uppercase;border-radius:10px;">
            OPEN YOUR WRAPPED &rarr;
          </a>
        </td>
      </tr>
    </table>
  </body>
</html>"""
    _smtp_send(to_email=to_email, subject=subject, body=body, html_body=html_body)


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
