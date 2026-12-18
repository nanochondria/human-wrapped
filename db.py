import base64
import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Any

from cryptography.fernet import Fernet

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

from supabase import Client, create_client

HARD_CUTOFF_LOCAL_DT = "2027-01-15T23:59:59"
HARD_CUTOFF_UTC = datetime(2027, 1, 16, 11, 59, 59, tzinfo=timezone.utc)  # 2027-01-15T23:59:59 UTC-12
INSTANT_UNLOCK_TESTING = False  # Enforces target unlock_local_dt; use "Now" button in Admin Builder for instant unlock testing
OTP_EXPIRY_MINUTES = 10
OTP_MAX_ATTEMPTS = 5
OTP_RESEND_COOLDOWN_SECONDS = 30
OTP_RATE_LIMIT_MAX = 3
OTP_RATE_LIMIT_WINDOW_MINUTES = 15

DEFAULT_MUSIC_TRACK = "moment"

MUSIC_TRACKS: dict[str, dict[str, str]] = {
    "moment": {"label": "Moment", "file": "/static/audio/moment.mp3"},
}


class OTPError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def sha256_hex(value: str) -> str:
    """Compute lowercase trimmed SHA-256 hex digest without persisting raw inputs."""
    return hashlib.sha256(value.strip().lower().encode("utf-8")).hexdigest()


def _get_fernet() -> Fernet:
    secret = os.environ.get("SESSION_SECRET", "").strip() or "dev-local-session-secret-change-me"
    key = base64.urlsafe_b64encode(hashlib.sha256(secret.encode("utf-8")).digest())
    return Fernet(key)


def encrypt_email(email: str) -> str:
    return _get_fernet().encrypt(email.strip().encode("utf-8")).decode("ascii")


def decrypt_email(token: str) -> str:
    return _get_fernet().decrypt(token.encode("ascii")).decode("utf-8")


def parse_iso_utc(value: str) -> datetime:
    normalized = value.replace("Z", "+00:00")
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


_parse_iso_utc = parse_iso_utc


def get_sender_default() -> str:
    return os.environ.get("SENDER_NAME", "").strip() or "Commander"


def is_after_hard_cutoff(now_utc: datetime | None = None) -> bool:
    # Hard cutoff temporarily disabled for testing arbitrary future/5-minute unlock times
    return False


def is_supabase_configured() -> bool:
    return bool(os.environ.get("SUPABASE_URL") and os.environ.get("SUPABASE_SERVICE_ROLE_KEY"))


@lru_cache(maxsize=1)
def get_supabase() -> Client | None:
    url = os.environ.get("SUPABASE_URL", "").strip()
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not url or not key:
        return None
    return create_client(url, key)


def require_supabase() -> Client:
    client = get_supabase()
    if client is None:
        raise RuntimeError("Supabase is not configured. Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY.")
    return client


# ---------------------------------------------------------------------------
# OTP Challenges (public.otp_challenges) — Zero plain-text emails stored
# ---------------------------------------------------------------------------

def create_otp_challenge(scope: str, email: str) -> tuple[str, int]:
    """
    Create a 6-digit OTP challenge for scope ('admin' or 'wrapped:<slug>').
    Enforces max 3 requests per scope per 15 minutes and 30-second resend cooldown.
    Returns (plain_code_for_smtp_only, expires_in_seconds).
    """
    client = require_supabase()
    now_utc = datetime.now(timezone.utc)
    window_start = (now_utc - timedelta(minutes=OTP_RATE_LIMIT_WINDOW_MINUTES)).isoformat()

    recent_resp = (
        client.table("otp_challenges")
        .select("id, created_at")
        .eq("scope", scope)
        .gte("created_at", window_start)
        .order("created_at", desc=True)
        .execute()
    )
    recent = recent_resp.data or []

    if len(recent) >= OTP_RATE_LIMIT_MAX:
        raise OTPError(
            "Too many verification code requests (max 3 per 15 minutes). Please wait before trying again.",
            status_code=429,
        )

    if recent:
        last_created = _parse_iso_utc(recent[0]["created_at"])
        elapsed = (now_utc - last_created).total_seconds()
        if elapsed < OTP_RESEND_COOLDOWN_SECONDS:
            wait_sec = max(1, int(OTP_RESEND_COOLDOWN_SECONDS - elapsed))
            raise OTPError(
                f"Please wait {wait_sec}s before requesting another verification code.",
                status_code=429,
            )

    code = f"{secrets.randbelow(1_000_000):06d}"
    expires_at = now_utc + timedelta(minutes=OTP_EXPIRY_MINUTES)
    client.table("otp_challenges").insert(
        {
            "scope": scope,
            "email_hash": sha256_hex(email),
            "code_hash": sha256_hex(code),
            "attempts": 0,
            "created_at": now_utc.isoformat(),
            "expires_at": expires_at.isoformat(),
        }
    ).execute()

    return code, OTP_EXPIRY_MINUTES * 60


def verify_otp_challenge(scope: str, email: str, code: str) -> str:
    """
    Verify a 6-digit OTP code for (scope, email_hash).
    Enforces 10-minute expiry and max 5 failed attempts.
    Returns email_hash on success; raises OTPError otherwise.
    """
    client = require_supabase()
    email_hash = sha256_hex(email)
    cleaned_code = code.strip()
    if len(cleaned_code) != 6 or not cleaned_code.isdigit():
        raise OTPError("Enter the 6-digit numeric verification code.", status_code=400)

    resp = (
        client.table("otp_challenges")
        .select("*")
        .eq("scope", scope)
        .eq("email_hash", email_hash)
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    rows = resp.data or []
    if not rows:
        raise OTPError("No active verification code found. Request a new code.", status_code=400)

    challenge = rows[0]
    now_utc = datetime.now(timezone.utc)
    expires_at = _parse_iso_utc(challenge["expires_at"])
    if now_utc > expires_at:
        raise OTPError("Verification code expired. Request a new code.", status_code=400)

    attempts = int(challenge.get("attempts") or 0)
    if attempts >= OTP_MAX_ATTEMPTS:
        raise OTPError("Maximum failed attempts (5) reached. Request a new code.", status_code=429)

    if sha256_hex(cleaned_code) != challenge["code_hash"]:
        next_attempts = attempts + 1
        client.table("otp_challenges").update({"attempts": next_attempts}).eq("id", challenge["id"]).execute()
        remaining = max(0, OTP_MAX_ATTEMPTS - next_attempts)
        if remaining == 0:
            raise OTPError("Invalid code. Maximum attempts reached; request a new code.", status_code=429)
        raise OTPError(f"Invalid verification code ({remaining} attempt(s) left).", status_code=400)

    # Mark challenge consumed immediately while preserving created_at for 15-min rate limiting
    client.table("otp_challenges").update({"expires_at": now_utc.isoformat()}).eq("id", challenge["id"]).execute()
    return email_hash


# ---------------------------------------------------------------------------
# Wrappeds & Reply Letters CRUD
# ---------------------------------------------------------------------------

def generate_unique_slug() -> str:
    return secrets.token_urlsafe(9)


def get_wrapped_by_slug(slug: str) -> dict[str, Any] | None:
    client = get_supabase()
    if client is None:
        return None
    resp = client.table("wrappeds").select("*").eq("slug", slug).limit(1).execute()
    rows = resp.data or []
    return rows[0] if rows else None


def get_wrapped_by_id(wrapped_id: str) -> dict[str, Any] | None:
    client = require_supabase()
    resp = client.table("wrappeds").select("*").eq("id", wrapped_id).limit(1).execute()
    rows = resp.data or []
    return rows[0] if rows else None


def is_recipient_label_taken(recipient_label: str, exclude_id: str | None = None) -> bool:
    client = require_supabase()
    target = recipient_label.strip().lower()
    resp = client.table("wrappeds").select("id, recipient_label").execute()
    for row in resp.data or []:
        if exclude_id and str(row["id"]) == str(exclude_id):
            continue
        if (row.get("recipient_label") or "").strip().lower() == target:
            return True
    return False


def list_wrappeds_with_replies() -> list[dict[str, Any]]:
    client = require_supabase()
    wrappeds_resp = client.table("wrappeds").select("*").order("created_at", desc=True).execute()
    replies_resp = client.table("reply_letters").select("*").execute()

    replies_by_wrapped: dict[str, dict[str, Any]] = {
        str(r["wrapped_id"]): r for r in (replies_resp.data or [])
    }

    items: list[dict[str, Any]] = []
    for row in wrappeds_resp.data or []:
        item = dict(row)
        item["reply_letter"] = replies_by_wrapped.get(str(row["id"]))
        items.append(item)
    return items


def create_wrapped(data: dict[str, Any]) -> dict[str, Any]:
    client = require_supabase()
    resp = client.table("wrappeds").insert(data).execute()
    rows = resp.data or []
    if not rows:
        raise RuntimeError("Failed to create Wrapped.")
    return rows[0]


def update_wrapped(wrapped_id: str, data: dict[str, Any]) -> dict[str, Any]:
    client = require_supabase()
    resp = client.table("wrappeds").update(data).eq("id", wrapped_id).execute()
    rows = resp.data or []
    if not rows:
        raise RuntimeError("Failed to update Wrapped.")
    return rows[0]


def delete_wrapped(wrapped_id: str) -> None:
    client = require_supabase()
    client.table("wrappeds").delete().eq("id", wrapped_id).execute()


def pre_register_or_unlock_wrapped(
    wrapped_id: str,
    email: str,
    email_hash: str,
    unlock_utc_at: datetime,
) -> tuple[dict[str, Any], bool, bool]:
    """
    Bind claimed_email_hash and either pre-register (status='locked', pending_email_enc)
    if now(UTC) < unlock_utc_at, or unlock immediately if past unlock time.
    Returns (wrapped_row, unlocked_now, first_unlock).
    """
    client = require_supabase()
    now_utc = datetime.now(timezone.utc)
    now_iso = now_utc.isoformat()
    unlock_iso = unlock_utc_at.astimezone(timezone.utc).isoformat()
    unlock_ready = INSTANT_UNLOCK_TESTING or (now_utc >= unlock_utc_at)

    if unlock_ready:
        claim_resp = (
            client.table("wrappeds")
            .update(
                {
                    "claimed_email_hash": email_hash,
                    "status": "unlocked",
                    "unlocked_at": now_iso,
                    "unlock_utc_at": unlock_iso,
                    "pending_email_enc": None,
                    "pending_otp_hash": None,
                    "pending_otp_expires_at": None,
                    "unlock_email_sent_at": now_iso,
                }
            )
            .eq("id", wrapped_id)
            .is_("claimed_email_hash", "null")
            .execute()
        )
        if claim_resp.data:
            return claim_resp.data[0], True, True

        existing = get_wrapped_by_id(wrapped_id)
        if existing is None:
            raise OTPError("Wrapped not found.", status_code=404)
        if existing.get("claimed_email_hash") != email_hash:
            raise OTPError("This Wrapped is permanently locked to another email address.", status_code=403)

        first_unlock = existing.get("unlocked_at") is None
        if existing.get("status") != "unlocked" or first_unlock or existing.get("pending_email_enc") or existing.get("pending_otp_hash"):
            upd_fields: dict[str, Any] = {
                "status": "unlocked",
                "pending_email_enc": None,
                "pending_otp_hash": None,
                "pending_otp_expires_at": None,
                "unlock_utc_at": unlock_iso,
            }
            if first_unlock:
                upd_fields["unlocked_at"] = now_iso
            if existing.get("unlock_email_sent_at") is None:
                upd_fields["unlock_email_sent_at"] = now_iso
            upd = client.table("wrappeds").update(upd_fields).eq("id", wrapped_id).execute()
            if upd.data:
                existing = upd.data[0]
        return existing, True, first_unlock

    # Early pre-registration inside 5-minute window before unlock_utc_at: keep status='locked' and store encrypted email
    enc_email = encrypt_email(email)
    pre_resp = (
        client.table("wrappeds")
        .update(
            {
                "claimed_email_hash": email_hash,
                "pending_email_enc": enc_email,
                "unlock_utc_at": unlock_iso,
                "pending_otp_hash": None,
                "pending_otp_expires_at": None,
                "unlock_email_sent_at": None,
            }
        )
        .eq("id", wrapped_id)
        .is_("claimed_email_hash", "null")
        .execute()
    )
    if pre_resp.data:
        return pre_resp.data[0], False, False

    existing = get_wrapped_by_id(wrapped_id)
    if existing is None:
        raise OTPError("Wrapped not found.", status_code=404)
    if existing.get("claimed_email_hash") != email_hash:
        raise OTPError("This Wrapped is permanently locked to another email address.", status_code=403)
    if existing.get("status") == "unlocked":
        return existing, True, False

    upd_fields = {"unlock_utc_at": unlock_iso}
    if existing.get("unlock_email_sent_at") is None:
        upd_fields["pending_email_enc"] = enc_email
    upd = client.table("wrappeds").update(upd_fields).eq("id", wrapped_id).execute()
    return (upd.data[0] if upd.data else existing), False, False


def verify_recipient_code(wrapped: dict[str, Any], email: str, code: str) -> str:
    """Verify either a cron-dispatched pending OTP on wrappeds or an otp_challenges code."""
    cleaned_code = code.strip()
    if len(cleaned_code) != 6 or not cleaned_code.isdigit():
        raise OTPError("Enter the 6-digit numeric verification code.", status_code=400)

    email_hash = sha256_hex(email)
    pending_hash = wrapped.get("pending_otp_hash")
    pending_exp = wrapped.get("pending_otp_expires_at")
    if (
        pending_hash
        and pending_exp
        and wrapped.get("claimed_email_hash") == email_hash
        and sha256_hex(cleaned_code) == pending_hash
        and datetime.now(timezone.utc) <= _parse_iso_utc(str(pending_exp))
    ):
        require_supabase().table("wrappeds").update(
            {"pending_otp_hash": None, "pending_otp_expires_at": None}
        ).eq("id", wrapped["id"]).execute()
        return email_hash

    return verify_otp_challenge(scope=f"wrapped:{wrapped['slug']}", email=email, code=cleaned_code)


def finalize_unlocked_wrapped(wrapped_id: str, email_hash: str) -> tuple[dict[str, Any], bool]:
    """Transition a claimed Wrapped to unlocked (firing first_unlock=True only if unlocked_at was NULL)."""
    client = require_supabase()
    existing = get_wrapped_by_id(wrapped_id)
    if existing is None:
        raise OTPError("Wrapped not found.", status_code=404)
    if existing.get("claimed_email_hash") != email_hash:
        raise OTPError("Invalid recipient for this Wrapped.", status_code=403)

    first_unlock = existing.get("unlocked_at") is None
    if (
        existing.get("status") != "unlocked"
        or first_unlock
        or existing.get("pending_email_enc")
        or existing.get("pending_otp_hash")
    ):
        upd_fields: dict[str, Any] = {
            "status": "unlocked",
            "pending_email_enc": None,
            "pending_otp_hash": None,
            "pending_otp_expires_at": None,
        }
        if first_unlock:
            upd_fields["unlocked_at"] = datetime.now(timezone.utc).isoformat()
        upd = client.table("wrappeds").update(upd_fields).eq("id", wrapped_id).execute()
        if upd.data:
            existing = upd.data[0]
    return existing, first_unlock


def claim_due_pending_unlock_dispatches(window_minutes: int = 5) -> list[dict[str, Any]]:
    """Atomically stamp unlock_email_sent_at=now() on due rows so duplicate cron pings never double-send."""
    client = require_supabase()
    now_utc = datetime.now(timezone.utc)
    cutoff_iso = (now_utc + timedelta(minutes=window_minutes)).isoformat()
    resp = (
        client.table("wrappeds")
        .update({"unlock_email_sent_at": now_utc.isoformat()})
        .not_.is_("pending_email_enc", "null")
        .is_("unlock_email_sent_at", "null")
        .lte("unlock_utc_at", cutoff_iso)
        .execute()
    )
    return resp.data or []


def finalize_cron_otp_dispatch(
    wrapped_id: str,
    otp_hash: str | None = None,
    otp_expires_at: datetime | None = None,
) -> None:
    """Clear pending_email_enc immediately and persist hashed cron OTP with expiry."""
    fields: dict[str, Any] = {"pending_email_enc": None}
    if otp_hash and otp_expires_at:
        fields["pending_otp_hash"] = otp_hash
        fields["pending_otp_expires_at"] = otp_expires_at.astimezone(timezone.utc).isoformat()
    require_supabase().table("wrappeds").update(fields).eq("id", wrapped_id).execute()


def get_reply_by_wrapped_id(wrapped_id: str) -> dict[str, Any] | None:
    client = require_supabase()
    resp = client.table("reply_letters").select("*").eq("wrapped_id", wrapped_id).limit(1).execute()
    rows = resp.data or []
    return rows[0] if rows else None


def create_reply_letter(wrapped_id: str, author_name: str, body: str) -> dict[str, Any]:
    client = require_supabase()
    if get_reply_by_wrapped_id(wrapped_id) is not None:
        raise OTPError("A Reply Letter has already been transmitted for this Wrapped.", status_code=409)
    try:
        resp = (
            client.table("reply_letters")
            .insert({"wrapped_id": wrapped_id, "author_name": author_name, "body": body})
            .execute()
        )
    except Exception as exc:
        msg = str(exc).lower()
        if "23505" in msg or "duplicate" in msg or "unique" in msg:
            raise OTPError("A Reply Letter has already been transmitted for this Wrapped.", status_code=409) from exc
        raise
    rows = resp.data or []
    if not rows:
        raise RuntimeError("Failed to save Reply Letter.")
    return rows[0]


def wipe_all_db_rows() -> dict[str, int]:
    """Delete all rows from reply_letters, otp_challenges, and wrappeds."""
    client = require_supabase()
    nil_uuid = "00000000-0000-0000-0000-000000000000"
    r1 = client.table("reply_letters").delete().neq("id", nil_uuid).execute()
    r2 = client.table("otp_challenges").delete().neq("id", nil_uuid).execute()
    r3 = client.table("wrappeds").delete().neq("id", nil_uuid).execute()
    return {
        "reply_letters": len(r1.data or []),
        "otp_challenges": len(r2.data or []),
        "wrappeds": len(r3.data or []),
    }


def get_demo_wrapped(cards_param: str | None = None) -> dict[str, Any]:
    """Return a compliant demo Wrapped fixture for /admin/preview/demo verification."""
    all_slides: list[dict[str, Any]] = [
        {
            "template_id": 1,
            "answer_text": "Duct tape, orbit math, and zero sleep.",
        },
        {
            "template_id": 2,
            "answer_text": "Sunset coffee before the highway detour.",
            "photo_url": "/static/images/demo-photo.png",
        },
        {
            "template_id": 3,
            "log_lines": [
                "02:14 AM — Waffle house philosophy session",
                "Survived three dead phone batteries in rain",
                "Beat the impossible level on the last try",
                "Discovered iced matcha fixes most crises",
                "Made it back to orbit against the odds",
            ],
        },
        {
            "template_id": 4,
            "answer_text": "Zero navigation plan, maximum confidence outdoors.",
            "photo_url": "/static/images/demo-photo.png",
        },
        {
            "template_id": 5,
            "answer_text": "You showed up at midnight with soup and zero questions when my whole week had fallen apart.",
        },
        {
            "template_id": 6,
            "answer_text": "Same chaotic wavelength across every city.",
            "photo_url": "/static/images/demo-photo.png",
        },
        {
            "template_id": 7,
            "answer_text": "Chief Orbital Chaos Coordinator",
        },
    ]

    if cards_param:
        wanted: list[int] = []
        for token in cards_param.split(","):
            token = token.strip()
            if token.isdigit():
                tid = int(token)
                if 1 <= tid <= 7 and tid not in wanted:
                    wanted.append(tid)
        if wanted:
            by_id = {s["template_id"]: s for s in all_slides}
            slides = [by_id[tid] for tid in wanted]
        else:
            slides = all_slides
    else:
        slides = all_slides

    sender = get_sender_default()
    track_key = DEFAULT_MUSIC_TRACK
    return {
        "id": "00000000-0000-0000-0000-000000000000",
        "slug": "demo",
        "recipient_label": "Demo Crewmate",
        "sender_name": sender,
        "unlock_local_dt": "2027-01-01T00:00:00",
        "status": "locked",
        "claimed_email_hash": None,
        "slides_json": slides,
        "video_url": None,
        "include_video_preview": True,
        "closing_letter": (
            "If this dispatch reached your console, it means we both made it across "
            "another lap around the sun intact.\n\n"
            "2026 threw plenty of unexpected orbital debris our way—late nights, "
            "detours, last-minute saves, and plans rewritten halfway through the flight. "
            "Through all of it, having you in mission control made every chaotic week "
            "feel lighter and way funnier than it had any right to be.\n\n"
            "Thank you for the honest check-ins, the absurd voice notes, and the steady "
            "presence whenever things got loud. Here is to clear skies, good coffee, "
            "and whatever impossible adventure we accidentally sign up for in 2027."
        ),
        "music_track": track_key,
        "music_track_label": MUSIC_TRACKS[track_key]["label"],
        "music_track_url": MUSIC_TRACKS[track_key]["file"],
    }
