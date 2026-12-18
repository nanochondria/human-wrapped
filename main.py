import logging
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from pydantic import BaseModel

from db import (
    HARD_CUTOFF_LOCAL_DT,
    MUSIC_TRACKS,
    OTPError,
    claim_or_verify_wrapped_recipient,
    create_otp_challenge,
    create_wrapped,
    delete_wrapped,
    generate_unique_slug,
    get_demo_wrapped,
    get_sender_default,
    get_wrapped_by_id,
    get_wrapped_by_slug,
    is_after_hard_cutoff,
    is_recipient_label_taken,
    is_supabase_configured,
    list_wrappeds_with_replies,
    sha256_hex,
    update_wrapped,
    verify_otp_challenge,
    wipe_all_db_rows,
)
from emailer import send_otp_email, send_unlock_alert
from storage import create_signed_upload_url, wipe_all_storage_objects

logger = logging.getLogger("human_wrapped")

ADMIN_COOKIE_NAME = "hw_admin_session"
ADMIN_SESSION_MAX_AGE = 7 * 24 * 60 * 60  # 7 days
RECIPIENT_COOKIE_NAME = "hw_recipient_session"
RECIPIENT_SESSION_MAX_AGE = 30 * 24 * 60 * 60  # 30 days
MAX_PHOTO_BYTES = 10 * 1024 * 1024
MAX_VIDEO_BYTES = 48 * 1024 * 1024

ALLOWED_PHOTO_MIME = {"image/webp": "webp", "image/jpeg": "jpg"}
ALLOWED_VIDEO_MIME = {"video/mp4": "mp4", "video/quicktime": "mov"}

app = FastAPI(title="Human Wrapped 2026")
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


class AdminAuthRedirect(Exception):
    pass


@app.exception_handler(AdminAuthRedirect)
async def _admin_auth_redirect_handler(request: Request, exc: AdminAuthRedirect) -> RedirectResponse:
    return RedirectResponse(url="/admin/login", status_code=302)


@app.exception_handler(Exception)
async def _unhandled_exception_handler(request: Request, exc: Exception) -> Any:
    if request.url.path.startswith("/api/"):
        return JSONResponse(status_code=500, content={"detail": f"Server error: {exc}"})
    raise exc


def _get_serializer() -> URLSafeTimedSerializer:
    secret = os.environ.get("SESSION_SECRET", "").strip() or "dev-local-session-secret-change-me"
    return URLSafeTimedSerializer(secret_key=secret, salt="human-wrapped-2026")


def _get_admin_email() -> str:
    return os.environ.get("ADMIN_EMAIL", "").strip()


def _is_https_request(request: Request) -> bool:
    forwarded = request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
    return request.url.scheme == "https" or forwarded == "https"


def _get_authenticated_admin(request: Request) -> dict[str, Any] | None:
    token = request.cookies.get(ADMIN_COOKIE_NAME)
    admin_email = _get_admin_email()
    if not token or not admin_email:
        return None
    try:
        payload = _get_serializer().loads(token, max_age=ADMIN_SESSION_MAX_AGE)
    except (BadSignature, SignatureExpired):
        return None
    if not isinstance(payload, dict) or payload.get("role") != "admin":
        return None
    if payload.get("email_hash") != sha256_hex(admin_email):
        return None
    return payload


def require_admin_page(request: Request) -> dict[str, Any]:
    admin = _get_authenticated_admin(request)
    if admin is None:
        raise AdminAuthRedirect()
    return admin


def require_admin_api(request: Request) -> dict[str, Any]:
    admin = _get_authenticated_admin(request)
    if admin is None:
        raise HTTPException(status_code=401, detail="Admin authentication required.")
    return admin


# ---------------------------------------------------------------------------
# Helpers & Server-Side Invariant Validators
# ---------------------------------------------------------------------------

def _word_count(text: str) -> int:
    return len([part for part in text.strip().split() if part])


def _normalize_unlock_dt(raw_dt: str) -> str:
    cleaned = raw_dt.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", cleaned):
        cleaned = f"{cleaned}:00"
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}", cleaned):
        raise HTTPException(status_code=400, detail="Unlock timestamp must use YYYY-MM-DDTHH:MM(:SS) format.")
    try:
        datetime.fromisoformat(cleaned)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid unlock date/time.") from exc
    return cleaned


def _validate_wrapped_payload(payload: dict[str, Any]) -> dict[str, Any]:
    recipient_label = str(payload.get("recipient_label") or "").strip()
    if not recipient_label or len(recipient_label) > 80:
        raise HTTPException(status_code=400, detail="Recipient label is required (max 80 characters).")

    sender_name = str(payload.get("sender_name") or "").strip()
    if not sender_name or len(sender_name) > 60:
        raise HTTPException(status_code=400, detail="Sender name is required (max 60 characters).")

    unlock_local_dt = _normalize_unlock_dt(str(payload.get("unlock_local_dt") or ""))

    status = str(payload.get("status") or "draft").strip().lower()
    if status not in {"draft", "locked"}:
        raise HTTPException(status_code=400, detail="Status must be 'draft' or 'locked'.")

    raw_slides = payload.get("slides")
    if not isinstance(raw_slides, list) or not (2 <= len(raw_slides) <= 5):
        raise HTTPException(status_code=400, detail="Select between 2 and 5 Act 1 story cards.")

    seen_templates: set[int] = set()
    normalized_slides: list[dict[str, Any]] = []
    for idx, raw_slide in enumerate(raw_slides, start=1):
        if not isinstance(raw_slide, dict):
            raise HTTPException(status_code=400, detail=f"Slide {idx} is malformed.")
        try:
            tid = int(raw_slide.get("template_id"))
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Slide {idx} has an invalid template ID.") from exc
        if tid < 1 or tid > 7:
            raise HTTPException(status_code=400, detail=f"Slide {idx} template ID must be between 1 and 7.")
        if tid in seen_templates:
            raise HTTPException(status_code=400, detail=f"Duplicate Template {tid} is not allowed in the same Wrapped.")
        seen_templates.add(tid)

        if tid == 3:
            raw_lines = raw_slide.get("log_lines") or []
            if not isinstance(raw_lines, list):
                raise HTTPException(status_code=400, detail="Template 3 log_lines must be a list.")
            lines = [str(line).strip() for line in raw_lines if str(line).strip()]
            if not (2 <= len(lines) <= 7):
                raise HTTPException(status_code=400, detail="Template 3 (Hail Mary Log) requires 2 to 7 log lines.")
            for line_idx, line in enumerate(lines, start=1):
                if len(line) > 45:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Template 3 line {line_idx} exceeds 45 characters ({len(line)} chars).",
                    )
            normalized_slides.append({"template_id": 3, "log_lines": lines})
            continue

        answer_text = str(raw_slide.get("answer_text") or "").strip()
        max_words = 20 if tid == 5 else 10
        wc = _word_count(answer_text)
        if wc == 0:
            raise HTTPException(status_code=400, detail=f"Template {tid} requires caption/answer text.")
        if wc > max_words:
            raise HTTPException(
                status_code=400,
                detail=f"Template {tid} text exceeds {max_words} words ({wc} words).",
            )

        slide_obj: dict[str, Any] = {"template_id": tid, "answer_text": answer_text}

        if tid in {2, 4, 6}:
            photo_url = str(raw_slide.get("photo_url") or "").strip()
            if not photo_url or not (photo_url.startswith("https://") or photo_url.startswith("http://")):
                raise HTTPException(status_code=400, detail=f"Template {tid} requires a cropped 4:5 photo upload.")
            slide_obj["photo_url"] = photo_url

        # Template 4 uses static PEAK CHAOS badge only (strip any client-sent badge_label)
        normalized_slides.append(slide_obj)

    video_url_raw = str(payload.get("video_url") or "").strip()
    video_url: str | None = None
    if video_url_raw:
        if not (video_url_raw.startswith("https://") or video_url_raw.startswith("http://")):
            raise HTTPException(status_code=400, detail="Invalid Act 2 video URL.")
        video_url = video_url_raw

    closing_letter = str(payload.get("closing_letter") or "").strip()
    if len(closing_letter) > 2000:
        raise HTTPException(status_code=400, detail="Closing letter cannot exceed 2,000 characters.")
    if status == "locked" and not closing_letter:
        raise HTTPException(status_code=400, detail="Closing letter is required before publishing & locking.")

    music_track = str(payload.get("music_track") or "none").strip()
    if music_track not in MUSIC_TRACKS:
        raise HTTPException(status_code=400, detail="Invalid ambient music track selection.")

    return {
        "recipient_label": recipient_label,
        "sender_name": sender_name,
        "unlock_local_dt": unlock_local_dt,
        "status": status,
        "slides_json": normalized_slides,
        "video_url": video_url,
        "closing_letter": closing_letter,
        "music_track": music_track,
    }


def _enrich_wrapped(wrapped: dict[str, Any]) -> dict[str, Any]:
    track_key = wrapped.get("music_track") or "none"
    track_meta = MUSIC_TRACKS.get(track_key, MUSIC_TRACKS["none"])
    enriched = dict(wrapped)
    enriched["music_track"] = track_key
    enriched["music_track_label"] = track_meta["label"]
    enriched["music_track_url"] = track_meta["file"]
    return enriched


def _build_story_slides(wrapped: dict[str, Any]) -> list[dict[str, Any]]:
    slides: list[dict[str, Any]] = []
    for raw_slide in wrapped.get("slides_json") or []:
        tid = int(raw_slide.get("template_id", 1))
        if 1 <= tid <= 7:
            slides.append(
                {
                    "template_id": tid,
                    "template_path": f"cards/card_{tid}.html",
                    "data": raw_slide,
                }
            )

    if wrapped.get("video_url") or wrapped.get("include_video_preview"):
        slides.append(
            {
                "template_id": 8,
                "template_path": "cards/card_8.html",
                "data": {"template_id": 8},
            }
        )

    slides.append(
        {
            "template_id": 9,
            "template_path": "cards/closing_letter.html",
            "data": {"template_id": 9},
        }
    )
    return slides


# ---------------------------------------------------------------------------
# Request Models
# ---------------------------------------------------------------------------

class AdminOTPRequestBody(BaseModel):
    email: str


class AdminOTPVerifyBody(BaseModel):
    email: str
    code: str


class SignedUploadRequestBody(BaseModel):
    filename: str
    content_type: str
    size_bytes: int
    kind: str  # 'photo' or 'video'
    slug: str | None = None


class WipeAllRequestBody(BaseModel):
    confirmation: str


# ---------------------------------------------------------------------------
# Public / Root / Health
# ---------------------------------------------------------------------------

@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/")
async def root() -> RedirectResponse:
    return RedirectResponse(url="/admin", status_code=302)


# ---------------------------------------------------------------------------
# Admin OTP Authentication Routes
# ---------------------------------------------------------------------------

@app.get("/admin/login", response_class=HTMLResponse)
async def admin_login_page(request: Request) -> Any:
    if _get_authenticated_admin(request) is not None:
        return RedirectResponse(url="/admin", status_code=302)
    return templates.TemplateResponse(
        request=request,
        name="admin_login.html",
        context={
            "admin_configured": bool(_get_admin_email()) and is_supabase_configured(),
        },
    )


@app.post("/api/admin/otp/request")
async def api_admin_otp_request(body: AdminOTPRequestBody) -> JSONResponse:
    admin_email = _get_admin_email()
    if not admin_email:
        raise HTTPException(status_code=500, detail="ADMIN_EMAIL is not configured on the server.")
    if not is_supabase_configured():
        raise HTTPException(status_code=500, detail="Supabase is not configured on the server.")

    submitted = body.email.strip()
    if submitted.lower() != admin_email.lower():
        raise HTTPException(status_code=403, detail="Email does not match configured ADMIN_EMAIL.")

    try:
        code, expires_in = create_otp_challenge("admin", submitted)
    except OTPError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    try:
        send_otp_email(submitted, code, heading="Human Wrapped 2026 — Admin Login Code")
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Failed to send OTP email: {exc}") from exc

    return JSONResponse({"ok": True, "expires_in": expires_in, "cooldown_seconds": 30})


@app.post("/api/admin/otp/verify")
async def api_admin_otp_verify(request: Request, body: AdminOTPVerifyBody) -> JSONResponse:
    admin_email = _get_admin_email()
    if not admin_email:
        raise HTTPException(status_code=500, detail="ADMIN_EMAIL is not configured on the server.")

    submitted = body.email.strip()
    if submitted.lower() != admin_email.lower():
        raise HTTPException(status_code=403, detail="Email does not match configured ADMIN_EMAIL.")

    try:
        email_hash = verify_otp_challenge("admin", submitted, body.code)
    except OTPError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    token = _get_serializer().dumps({"role": "admin", "email_hash": email_hash})
    resp = JSONResponse({"ok": True, "redirect": "/admin"})
    resp.set_cookie(
        key=ADMIN_COOKIE_NAME,
        value=token,
        max_age=ADMIN_SESSION_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=_is_https_request(request),
        path="/",
    )
    return resp


@app.post("/admin/logout")
async def admin_logout() -> RedirectResponse:
    resp = RedirectResponse(url="/admin/login", status_code=302)
    resp.delete_cookie(key=ADMIN_COOKIE_NAME, path="/")
    return resp


# ---------------------------------------------------------------------------
# Protected Admin Dashboard, Builder & QA Preview
# ---------------------------------------------------------------------------

@app.get("/admin", response_class=HTMLResponse)
async def admin_dashboard(
    request: Request,
    _admin: dict[str, Any] = Depends(require_admin_page),
) -> HTMLResponse:
    wrappeds = list_wrappeds_with_replies() if is_supabase_configured() else []
    return templates.TemplateResponse(
        request=request,
        name="admin.html",
        context={
            "wrappeds": wrappeds,
            "sender_default": get_sender_default(),
            "music_tracks": MUSIC_TRACKS,
            "hard_cutoff_local_dt": HARD_CUTOFF_LOCAL_DT,
            "after_cutoff": is_after_hard_cutoff(),
        },
    )


@app.get("/admin/preview/{slug}", response_class=HTMLResponse)
async def admin_preview(
    request: Request,
    slug: str,
    cards: str | None = Query(default=None),
    _admin: dict[str, Any] = Depends(require_admin_page),
) -> HTMLResponse:
    """
    Admin QA Preview:
    Authenticated route bypassing countdown timer, OTP gate, and desktop blocker.
    """
    wrapped = get_wrapped_by_slug(slug)
    if wrapped is None:
        if slug == "demo":
            wrapped = get_demo_wrapped(cards_param=cards)
        else:
            raise HTTPException(status_code=404, detail=f"Wrapped '{slug}' not found.")

    wrapped = _enrich_wrapped(wrapped)
    story_slides = _build_story_slides(wrapped)
    return templates.TemplateResponse(
        request=request,
        name="preview.html",
        context={
            "wrapped": wrapped,
            "story_slides": story_slides,
            "total_slides": len(story_slides),
            "is_preview": True,
        },
    )


@app.get("/api/admin/wrappeds")
async def api_admin_list_wrappeds(
    _admin: dict[str, Any] = Depends(require_admin_api),
) -> JSONResponse:
    return JSONResponse({"wrappeds": list_wrappeds_with_replies()})


@app.post("/api/admin/wrappeds", status_code=201)
async def api_admin_create_wrapped(
    request: Request,
    _admin: dict[str, Any] = Depends(require_admin_api),
) -> JSONResponse:
    if is_after_hard_cutoff():
        raise HTTPException(
            status_code=403,
            detail="Creation cutoff passed (2027-01-15T23:59:59 UTC-12). New Wrappeds are disabled.",
        )

    payload = await request.json()
    validated = _validate_wrapped_payload(payload)
    if is_recipient_label_taken(validated["recipient_label"]):
        raise HTTPException(
            status_code=409,
            detail=f"A Wrapped for '{validated['recipient_label']}' already exists (case-insensitive).",
        )

    validated["slug"] = generate_unique_slug()
    created = create_wrapped(validated)
    return JSONResponse({"wrapped": created}, status_code=201)


@app.put("/api/admin/wrappeds/{wrapped_id}")
async def api_admin_update_wrapped(
    wrapped_id: str,
    request: Request,
    _admin: dict[str, Any] = Depends(require_admin_api),
) -> JSONResponse:
    existing = get_wrapped_by_id(wrapped_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="Wrapped not found.")
    if existing.get("status") == "unlocked":
        raise HTTPException(status_code=403, detail="Unlocked Wrappeds are permanently immutable.")

    payload = await request.json()
    validated = _validate_wrapped_payload(payload)
    if is_recipient_label_taken(validated["recipient_label"], exclude_id=wrapped_id):
        raise HTTPException(
            status_code=409,
            detail=f"Another Wrapped already uses '{validated['recipient_label']}' (case-insensitive).",
        )

    updated = update_wrapped(wrapped_id, validated)
    return JSONResponse({"wrapped": updated})


@app.delete("/api/admin/wrappeds/{wrapped_id}")
async def api_admin_delete_wrapped(
    wrapped_id: str,
    _admin: dict[str, Any] = Depends(require_admin_api),
) -> JSONResponse:
    existing = get_wrapped_by_id(wrapped_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="Wrapped not found.")
    if existing.get("status") == "unlocked":
        raise HTTPException(status_code=403, detail="Unlocked Wrappeds cannot be deleted.")

    delete_wrapped(wrapped_id)
    return JSONResponse({"ok": True})


@app.post("/api/admin/uploads/sign")
async def api_admin_sign_upload(
    body: SignedUploadRequestBody,
    _admin: dict[str, Any] = Depends(require_admin_api),
) -> JSONResponse:
    kind = body.kind.strip().lower()
    mime = body.content_type.strip().lower()

    if kind == "photo":
        if mime not in ALLOWED_PHOTO_MIME:
            raise HTTPException(status_code=400, detail="Photo upload must be image/webp or image/jpeg.")
        if body.size_bytes <= 0 or body.size_bytes > MAX_PHOTO_BYTES:
            raise HTTPException(status_code=400, detail="Photo upload must be <= 10 MB.")
        ext = ALLOWED_PHOTO_MIME[mime]
    elif kind == "video":
        if mime not in ALLOWED_VIDEO_MIME:
            raise HTTPException(status_code=400, detail="Video upload must be video/mp4 or video/quicktime.")
        if body.size_bytes <= 0 or body.size_bytes > MAX_VIDEO_BYTES:
            raise HTTPException(status_code=400, detail="Video upload must be <= 48 MB.")
        ext = ALLOWED_VIDEO_MIME[mime]
    else:
        raise HTTPException(status_code=400, detail="Upload kind must be 'photo' or 'video'.")

    prefix = re.sub(r"[^a-zA-Z0-9_-]", "", (body.slug or "draft").strip()) or "draft"
    object_path = f"{prefix}/{kind}/{uuid.uuid4().hex}.{ext}"

    signed = create_signed_upload_url(object_path)
    return JSONResponse(signed)


@app.post("/api/admin/wipe-all")
async def api_admin_wipe_all(
    body: WipeAllRequestBody,
    _admin: dict[str, Any] = Depends(require_admin_api),
) -> JSONResponse:
    if body.confirmation.strip() != "WIPE 2026":
        raise HTTPException(status_code=400, detail='Confirmation text must match "WIPE 2026" exactly.')

    db_counts = wipe_all_db_rows()
    storage_removed = wipe_all_storage_objects()
    return JSONResponse(
        {
            "ok": True,
            "db_deleted": db_counts,
            "storage_removed": storage_removed,
        }
    )


# ---------------------------------------------------------------------------
# Recipient Helpers, Smart Local Clock & /w/{slug} Routes (Slice 3)
# ---------------------------------------------------------------------------

class RecipientOTPRequestBody(BaseModel):
    email: str
    utc_offset_minutes: int


class RecipientOTPVerifyBody(BaseModel):
    email: str
    code: str
    utc_offset_minutes: int


def _validate_recipient_local_unlock(unlock_local_dt: str, utc_offset_minutes: int) -> None:
    if not (-720 <= utc_offset_minutes <= 840):
        raise HTTPException(
            status_code=400,
            detail="Invalid timezone offset (must be between UTC-12 and UTC+14).",
        )
    recipient_local_now = (
        datetime.now(timezone.utc) + timedelta(minutes=utc_offset_minutes)
    ).replace(tzinfo=None)
    target_dt = datetime.fromisoformat(unlock_local_dt)
    if recipient_local_now < target_dt:
        remaining = target_dt - recipient_local_now
        total_seconds = int(remaining.total_seconds())
        days, rem = divmod(total_seconds, 86400)
        hours, rem = divmod(rem, 3600)
        minutes, _ = divmod(rem, 60)
        raise HTTPException(
            status_code=403,
            detail=(
                f"Too early to unlock in your local timezone "
                f"({days}d {hours:02d}h {minutes:02d}m remaining)."
            ),
        )


def _get_verified_recipient_slugs(request: Request) -> list[str]:
    token = request.cookies.get(RECIPIENT_COOKIE_NAME)
    if not token:
        return []
    try:
        payload = _get_serializer().loads(token, max_age=RECIPIENT_SESSION_MAX_AGE)
    except (BadSignature, SignatureExpired):
        return []
    if not isinstance(payload, dict) or payload.get("role") != "recipient":
        return []
    slugs = payload.get("slugs")
    if not isinstance(slugs, list):
        return []
    return [str(s) for s in slugs]


def _set_recipient_cookie(resp: Any, request: Request, slugs: list[str]) -> None:
    token = _get_serializer().dumps({"role": "recipient", "slugs": slugs})
    resp.set_cookie(
        key=RECIPIENT_COOKIE_NAME,
        value=token,
        max_age=RECIPIENT_SESSION_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=_is_https_request(request),
        path="/",
    )


def _build_og_meta(request: Request, wrapped: dict[str, Any]) -> dict[str, str]:
    scheme = "https" if _is_https_request(request) else request.url.scheme
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc
    base = f"{scheme}://{host}".rstrip("/")
    sender_name = wrapped.get("sender_name") or get_sender_default()
    return {
        "title": f"{sender_name} made a 2026 Human Wrapped for you",
        "description": "A private 2026 deep-space story & Tau Ceti dispatch waiting for your local clock.",
        "image": f"{base}/static/images/og-preview.png",
        "url": f"{base}/w/{wrapped['slug']}",
    }


def _is_valid_email_format(email: str) -> bool:
    cleaned = email.strip()
    if "@" not in cleaned or len(cleaned) > 254:
        return False
    local, domain = cleaned.rsplit("@", 1)
    return bool(local) and "." in domain and not domain.startswith(".") and not domain.endswith(".")


@app.get("/w/{slug}", response_class=HTMLResponse)
async def recipient_wrapped_page(request: Request, slug: str) -> HTMLResponse:
    wrapped = get_wrapped_by_slug(slug)
    if wrapped is None or wrapped.get("status") == "draft":
        return templates.TemplateResponse(
            request=request,
            name="not_found.html",
            status_code=404,
        )

    og = _build_og_meta(request, wrapped)
    verified_slugs = _get_verified_recipient_slugs(request)
    if slug in verified_slugs and wrapped.get("status") == "unlocked":
        return templates.TemplateResponse(
            request=request,
            name="unlocked_stub.html",
            context={
                "wrapped": wrapped,
                "og": og,
            },
        )

    public_wrapped = {
        "slug": wrapped["slug"],
        "sender_name": wrapped["sender_name"],
        "unlock_local_dt": wrapped["unlock_local_dt"],
        "status": wrapped["status"],
        "is_claimed": bool(wrapped.get("claimed_email_hash")),
    }
    return templates.TemplateResponse(
        request=request,
        name="teaser.html",
        context={
            "wrapped": public_wrapped,
            "og": og,
        },
    )


@app.post("/w/{slug}/logout")
async def recipient_logout(request: Request, slug: str) -> RedirectResponse:
    remaining = [s for s in _get_verified_recipient_slugs(request) if s != slug]
    resp = RedirectResponse(url=f"/w/{slug}", status_code=302)
    if remaining:
        _set_recipient_cookie(resp, request, remaining)
    else:
        resp.delete_cookie(key=RECIPIENT_COOKIE_NAME, path="/")
    return resp


@app.post("/api/w/{slug}/otp/request")
async def api_recipient_otp_request(slug: str, body: RecipientOTPRequestBody) -> JSONResponse:
    wrapped = get_wrapped_by_slug(slug)
    if wrapped is None or wrapped.get("status") == "draft":
        raise HTTPException(status_code=404, detail="Transmission not found.")

    _validate_recipient_local_unlock(wrapped["unlock_local_dt"], body.utc_offset_minutes)

    submitted_email = body.email.strip()
    if not _is_valid_email_format(submitted_email):
        raise HTTPException(status_code=400, detail="Enter a valid personal email address.")

    claimed_hash = wrapped.get("claimed_email_hash")
    if claimed_hash and sha256_hex(submitted_email) != claimed_hash:
        raise HTTPException(
            status_code=403,
            detail="This Wrapped is permanently locked to another email address.",
        )

    try:
        code, expires_in = create_otp_challenge(scope=f"wrapped:{slug}", email=submitted_email)
    except OTPError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    try:
        send_otp_email(
            submitted_email,
            code,
            heading=f"Human Wrapped 2026 — Unlock Code from {wrapped['sender_name']}",
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Failed to send OTP email: {exc}") from exc

    return JSONResponse({"ok": True, "expires_in": expires_in, "cooldown_seconds": 30})


@app.post("/api/w/{slug}/otp/verify")
async def api_recipient_otp_verify(
    slug: str,
    request: Request,
    body: RecipientOTPVerifyBody,
) -> JSONResponse:
    wrapped = get_wrapped_by_slug(slug)
    if wrapped is None or wrapped.get("status") == "draft":
        raise HTTPException(status_code=404, detail="Transmission not found.")

    _validate_recipient_local_unlock(wrapped["unlock_local_dt"], body.utc_offset_minutes)

    submitted_email = body.email.strip()
    if not _is_valid_email_format(submitted_email):
        raise HTTPException(status_code=400, detail="Enter a valid personal email address.")

    try:
        email_hash = verify_otp_challenge(scope=f"wrapped:{slug}", email=submitted_email, code=body.code)
        updated_wrapped, first_unlock = claim_or_verify_wrapped_recipient(wrapped["id"], email_hash)
    except OTPError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    if first_unlock:
        try:
            send_unlock_alert(
                updated_wrapped["recipient_label"],
                slug,
                str(updated_wrapped.get("unlocked_at") or datetime.now(timezone.utc).isoformat()),
            )
        except Exception as exc:
            logger.warning("Failed to send admin unlock alert for slug=%s: %s", slug, exc)

    verified_slugs = _get_verified_recipient_slugs(request)
    if slug not in verified_slugs:
        verified_slugs.append(slug)

    resp = JSONResponse({"ok": True, "redirect": f"/w/{slug}"})
    _set_recipient_cookie(resp, request, verified_slugs)
    return resp
