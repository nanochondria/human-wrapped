import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Any

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

from supabase import Client, create_client

HARD_CUTOFF_LOCAL_DT = "2027-01-15T23:59:59"
HARD_CUTOFF_UTC = datetime(2027, 1, 16, 11, 59, 59, tzinfo=timezone.utc)  # 2027-01-15T23:59:59 UTC-12
OTP_EXPIRY_MINUTES = 10
OTP_MAX_ATTEMPTS = 5
OTP_RESEND_COOLDOWN_SECONDS = 30
OTP_RATE_LIMIT_MAX = 3
OTP_RATE_LIMIT_WINDOW_MINUTES = 15

MUSIC_TRACKS: dict[str, dict[str, str]] = {
    "none": {"label": "No Music", "file": ""},
    "tau-ceti-drift": {"label": "Tau Ceti Drift", "file": "/static/audio/tau-ceti-drift.mp3"},
    "petrova-glow": {"label": "Petrova Glow", "file": "/static/audio/petrova-glow.mp3"},
    "eridian-chords": {"label": "Eridian Chords", "file": "/static/audio/eridian-chords.mp3"},
    "solar-orbit": {"label": "Solar Orbit", "file": "/static/audio/solar-orbit.mp3"},
}


class OTPError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def sha256_hex(value: str) -> str:
    """Compute lowercase trimmed SHA-256 hex digest without persisting raw inputs."""
    return hashlib.sha256(value.strip().lower().encode("utf-8")).hexdigest()


def _parse_iso_utc(value: str) -> datetime:
    normalized = value.replace("Z", "+00:00")
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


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


def claim_or_verify_wrapped_recipient(wrapped_id: str, email_hash: str) -> tuple[dict[str, Any], bool]:
    """
    Atomically bind claimed_email_hash on first unlock, or allow same-user re-entry.
    Returns (wrapped_row, first_unlock).
    Raises OTPError(403) if claimed by a different email_hash.
    """
    client = require_supabase()
    now_iso = datetime.now(timezone.utc).isoformat()

    claim_resp = (
        client.table("wrappeds")
        .update(
            {
                "claimed_email_hash": email_hash,
                "status": "unlocked",
                "unlocked_at": now_iso,
            }
        )
        .eq("id", wrapped_id)
        .is_("claimed_email_hash", "null")
        .execute()
    )
    if claim_resp.data:
        return claim_resp.data[0], True

    existing = get_wrapped_by_id(wrapped_id)
    if existing is None:
        raise OTPError("Wrapped not found.", status_code=404)

    claimed = existing.get("claimed_email_hash")
    if claimed == email_hash:
        if existing.get("status") != "unlocked":
            upd = (
                client.table("wrappeds")
                .update({"status": "unlocked"})
                .eq("id", wrapped_id)
                .execute()
            )
            if upd.data:
                existing = upd.data[0]
        return existing, False

    raise OTPError("This Wrapped is permanently locked to another email address.", status_code=403)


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
    track_key = "tau-ceti-drift"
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
