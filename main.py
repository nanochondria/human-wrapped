import asyncio
from contextlib import asynccontextmanager
import logging
import os
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from pydantic import BaseModel

from db import (
    DEFAULT_MUSIC_TRACK,
    HARD_CUTOFF_LOCAL_DT,
    INSTANT_UNLOCK_TESTING,
    MUSIC_TRACKS,
    OTP_EXPIRY_MINUTES,
    OTPError,
    claim_and_unlock_wrapped,
    claim_due_pending_unlock_dispatches,
    create_otp_challenge,
    create_reply_letter,
    create_wrapped,
    decrypt_email,
    delete_wrapped,
    finalize_pre_registered_dispatch,
    generate_unique_slug,
    get_demo_wrapped,
    get_reply_by_wrapped_id,
    get_sender_default,
    get_wrapped_by_id,
    get_wrapped_by_slug,
    is_after_hard_cutoff,
    is_recipient_label_taken,
    is_supabase_configured,
    list_wrappeds_with_replies,
    make_pre_registered_otp_hash,
    parse_iso_utc,
    save_pre_countdown_email,
    sha256_hex,
    update_wrapped,
    verify_otp_challenge,
    verify_recipient_code,
    wipe_all_db_rows,
)
from emailer import (
    send_otp_email,
    send_pre_registered_unlock_email,
    send_reply_alert,
    send_unlock_alert,
    smtp_batch_session,
)
_DEFAULT_SEND_PRE_REGISTERED = send_pre_registered_unlock_email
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

@asynccontextmanager
async def _app_lifespan(_app: FastAPI):
    task = None
    if not os.getenv("VERCEL") and os.getenv("DISABLE_LOCAL_DISPATCHER") != "1" and is_supabase_configured():
        async def _local_unlock_loop():
            base_url = os.getenv("PUBLIC_BASE_URL", "").strip().rstrip("/") or "http://127.0.0.1:8000"
            while True:
                await asyncio.sleep(15)
                try:
                    await asyncio.to_thread(_dispatch_due_unlocks, base_url)
                except Exception as exc:
                    logger.warning("Local unlock dispatcher tick failed: %s", exc)

        task = asyncio.create_task(_local_unlock_loop())
    try:
        yield
    finally:
        if task is not None:
            task.cancel()


app = FastAPI(title="Human Wrapped 2026", lifespan=_app_lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


def asset_url(path: str) -> str:
    """Append file mtime query param to prevent stale browser caching of CSS/JS."""
    local_path = path.lstrip("/")
    try:
        return f"{path}?v={int(os.path.getmtime(local_path))}"
    except OSError:
        return path


templates.env.globals["asset_url"] = asset_url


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

    music_track = DEFAULT_MUSIC_TRACK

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
    track_key = DEFAULT_MUSIC_TRACK
    track_meta = MUSIC_TRACKS[track_key]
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


def _compute_unlock_utc(unlock_local_dt: str, utc_offset_minutes: int) -> datetime:
    if not (-720 <= utc_offset_minutes <= 840):
        raise HTTPException(
            status_code=400,
            detail="Invalid timezone offset (must be between UTC-12 and UTC+14).",
        )
    target_local = datetime.fromisoformat(unlock_local_dt)
    return (target_local - timedelta(minutes=utc_offset_minutes)).replace(tzinfo=timezone.utc)


def _get_public_base_url(request: Request) -> str:
    configured = os.environ.get("PUBLIC_BASE_URL", "").strip().rstrip("/")
    if configured:
        return configured
    scheme = "https" if _is_https_request(request) else request.url.scheme
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc
    return f"{scheme}://{host}".rstrip("/")


def _make_unlock_token(slug: str, email_hash: str) -> str:
    return _get_serializer().dumps({"purpose": "magic_unlock", "slug": slug, "email_hash": email_hash})


def _verify_unlock_token(token: str, slug: str) -> str | None:
    if not token:
        return None
    try:
        payload = _get_serializer().loads(token, max_age=30 * 24 * 60 * 60)
    except (BadSignature, SignatureExpired):
        return None
    if not isinstance(payload, dict) or payload.get("purpose") != "magic_unlock" or payload.get("slug") != slug:
        return None
    email_hash = str(payload.get("email_hash") or "").strip()
    return email_hash or None


def _is_wrapped_time_reached(wrapped: dict[str, Any]) -> bool:
    if INSTANT_UNLOCK_TESTING:
        return True
    unlock_utc_raw = wrapped.get("unlock_utc_at")
    if unlock_utc_raw:
        return datetime.now(timezone.utc) >= parse_iso_utc(str(unlock_utc_raw))
    return wrapped.get("status") == "unlocked"


def _fire_unlock_alert_safe(wrapped: dict[str, Any], slug: str) -> None:
    try:
        send_unlock_alert(
            wrapped["recipient_label"],
            slug,
            str(wrapped.get("unlocked_at") or datetime.now(timezone.utc).isoformat()),
        )
    except Exception as exc:
        logger.warning("Failed to send admin unlock alert for slug=%s: %s", slug, exc)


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


@app.get("/w/{slug}", response_class=HTMLResponse)
async def recipient_wrapped_page(
    request: Request,
    slug: str,
    background_tasks: BackgroundTasks,
    unlock_token: str | None = Query(default=None),
) -> Any:
    wrapped = get_wrapped_by_slug(slug)
    if wrapped is None or wrapped.get("status") == "draft":
        return templates.TemplateResponse(
            request=request,
            name="not_found.html",
            status_code=404,
        )

    verified_slugs = _get_verified_recipient_slugs(request)
    time_reached = _is_wrapped_time_reached(wrapped)

    if unlock_token and time_reached:
        token_email_hash = _verify_unlock_token(unlock_token, slug)
        if token_email_hash:
            try:
                updated_wrapped, first_unlock = claim_and_unlock_wrapped(wrapped, token_email_hash)
            except OTPError:
                updated_wrapped, first_unlock = wrapped, False
            if updated_wrapped.get("status") == "unlocked":
                if first_unlock:
                    background_tasks.add_task(_fire_unlock_alert_safe, updated_wrapped, slug)
                if slug not in verified_slugs:
                    verified_slugs.append(slug)
                resp = RedirectResponse(url=f"/w/{slug}", status_code=302)
                _set_recipient_cookie(resp, request, verified_slugs)
                return resp

    og = _build_og_meta(request, wrapped)
    is_verified = slug in verified_slugs

    if is_verified and time_reached:
        if wrapped.get("status") != "unlocked" and wrapped.get("claimed_email_hash"):
            try:
                wrapped, first_unlock = claim_and_unlock_wrapped(wrapped, wrapped["claimed_email_hash"])
                if first_unlock:
                    background_tasks.add_task(_fire_unlock_alert_safe, wrapped, slug)
            except OTPError:
                pass
        if wrapped.get("status") == "unlocked":
            enriched = _enrich_wrapped(wrapped)
            story_slides = _build_story_slides(enriched)
            existing_reply = get_reply_by_wrapped_id(wrapped["id"])
            music_track_info = {
                "key": enriched["music_track"],
                "label": enriched["music_track_label"],
                "url": enriched["music_track_url"],
            }
            return templates.TemplateResponse(
                request=request,
                name="viewer.html",
                context={
                    "wrapped": enriched,
                    "story_slides": story_slides,
                    "total_slides": len(story_slides),
                    "existing_reply": existing_reply,
                    "music_track_info": music_track_info,
                    "is_after_cutoff": is_after_hard_cutoff(),
                    "is_preview": False,
                    "og": og,
                },
            )

    public_wrapped = {
        "slug": wrapped["slug"],
        "sender_name": wrapped["sender_name"],
        "unlock_local_dt": wrapped["unlock_local_dt"],
        "unlock_utc_at": wrapped.get("unlock_utc_at"),
        "status": wrapped["status"],
        "is_claimed": bool(wrapped.get("claimed_email_hash")),
        "has_pre_registered": bool(wrapped.get("pending_email_enc") or wrapped.get("unlock_email_sent_at")),
        "instant_unlock": INSTANT_UNLOCK_TESTING,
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


def _require_live_wrapped(slug: str) -> dict[str, Any]:
    wrapped = get_wrapped_by_slug(slug)
    if wrapped is None or wrapped.get("status") == "draft":
        raise HTTPException(status_code=404, detail="Transmission not found.")
    return wrapped


def _require_valid_email(email: str) -> str:
    cleaned = email.strip()
    if "@" not in cleaned or len(cleaned) > 254:
        raise HTTPException(status_code=400, detail="Enter a valid personal email address.")
    local, domain = cleaned.rsplit("@", 1)
    if not (bool(local) and "." in domain and not domain.startswith(".") and not domain.endswith(".")):
        raise HTTPException(status_code=400, detail="Enter a valid personal email address.")
    return cleaned


@app.post("/api/w/{slug}/register")
async def api_recipient_pre_register(slug: str, body: RecipientOTPRequestBody) -> JSONResponse:
    wrapped = _require_live_wrapped(slug)
    unlock_utc_at = _compute_unlock_utc(wrapped["unlock_local_dt"], body.utc_offset_minutes)
    submitted_email = _require_valid_email(body.email)

    claimed_hash = wrapped.get("claimed_email_hash")
    if claimed_hash and sha256_hex(submitted_email) != claimed_hash:
        raise HTTPException(
            status_code=403,
            detail="This Wrapped is permanently locked to another email address.",
        )

    if INSTANT_UNLOCK_TESTING or datetime.now(timezone.utc) >= unlock_utc_at:
        return JSONResponse({"ok": True, "already_open": True})

    save_pre_countdown_email(wrapped["id"], submitted_email, unlock_utc_at)
    return JSONResponse(
        {
            "ok": True,
            "already_open": False,
            "unlock_utc_at": unlock_utc_at.isoformat(),
        }
    )


def _prepare_pre_registered_payload(row: dict[str, Any], base_url: str) -> tuple[str, str, str, str]:
    try:
        to_email = decrypt_email(row["pending_email_enc"])
    except Exception:
        finalize_pre_registered_dispatch(row["id"])
        raise

    email_hash = sha256_hex(to_email)
    code = f"{secrets.randbelow(1_000_000):06d}"
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=OTP_EXPIRY_MINUTES)
    finalize_pre_registered_dispatch(
        row["id"],
        otp_hash=make_pre_registered_otp_hash(email_hash, code),
        otp_expires_at=expires_at,
    )
    magic_url = f"{base_url}/w/{row['slug']}?unlock_token={_make_unlock_token(row['slug'], email_hash)}"
    return to_email, row["sender_name"], code, magic_url


def _send_pre_registered_safe(to_email: str, sender_name: str, code: str, magic_url: str, slug: str) -> None:
    try:
        send_pre_registered_unlock_email(to_email, sender_name, code, magic_url)
    except Exception as exc:
        logger.warning("Failed to send pre-registered unlock email for slug=%s: %s", slug, exc)


@app.post("/api/w/{slug}/dispatch-ready")
async def api_recipient_dispatch_ready(
    slug: str,
    request: Request,
    background_tasks: BackgroundTasks,
) -> JSONResponse:
    wrapped = _require_live_wrapped(slug)
    rows = claim_due_pending_unlock_dispatches(wrapped_id=wrapped["id"], skew_seconds=10)
    if not rows:
        return JSONResponse({"ok": True, "dispatched": False})

    try:
        to_email, sender_name, code, magic_url = _prepare_pre_registered_payload(rows[0], _get_public_base_url(request))
    except Exception as exc:
        logger.warning("Failed to prepare dispatch-ready email for slug=%s: %s", slug, exc)
        return JSONResponse({"ok": False, "dispatched": False})

    background_tasks.add_task(_send_pre_registered_safe, to_email, sender_name, code, magic_url, slug)
    return JSONResponse({"ok": True, "dispatched": True})


@app.post("/api/w/{slug}/otp/request")
async def api_recipient_otp_request(slug: str, body: RecipientOTPRequestBody) -> JSONResponse:
    wrapped = _require_live_wrapped(slug)
    unlock_utc_at = _compute_unlock_utc(wrapped["unlock_local_dt"], body.utc_offset_minutes)
    if not INSTANT_UNLOCK_TESTING and datetime.now(timezone.utc) < unlock_utc_at:
        raise HTTPException(
            status_code=403,
            detail="Countdown is still active. Register your email above to receive your code & link at 00:00.",
        )
    submitted_email = _require_valid_email(body.email)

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
            heading=f"Human Wrapped 2026 — Verification Code for {wrapped['sender_name']}'s Wrapped",
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Failed to send OTP email: {exc}") from exc

    return JSONResponse({"ok": True, "expires_in": expires_in, "cooldown_seconds": 30})


@app.post("/api/w/{slug}/otp/verify")
async def api_recipient_otp_verify(
    slug: str,
    request: Request,
    background_tasks: BackgroundTasks,
    body: RecipientOTPVerifyBody,
) -> JSONResponse:
    wrapped = _require_live_wrapped(slug)
    unlock_utc_at = _compute_unlock_utc(wrapped["unlock_local_dt"], body.utc_offset_minutes)
    if not INSTANT_UNLOCK_TESTING and datetime.now(timezone.utc) < unlock_utc_at:
        raise HTTPException(
            status_code=403,
            detail="Countdown has not reached zero yet.",
        )
    submitted_email = _require_valid_email(body.email)

    try:
        email_hash = verify_recipient_code(wrapped, submitted_email, body.code)
        updated_wrapped, first_unlock = claim_and_unlock_wrapped(wrapped, email_hash, unlock_utc_at)
    except OTPError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    if first_unlock:
        background_tasks.add_task(_fire_unlock_alert_safe, updated_wrapped, slug)

    verified_slugs = _get_verified_recipient_slugs(request)
    if slug not in verified_slugs:
        verified_slugs.append(slug)

    resp = JSONResponse({"ok": True, "unlocked": True, "redirect": f"/w/{slug}"})
    _set_recipient_cookie(resp, request, verified_slugs)
    return resp


def _dispatch_due_unlocks(base_url: str) -> tuple[int, int]:
    rows = claim_due_pending_unlock_dispatches()
    if not rows:
        return 0, 0

    def _run_batch() -> tuple[int, int]:
        dispatched, failed = 0, 0
        for row in rows:
            try:
                to_email, sender_name, code, magic_url = _prepare_pre_registered_payload(row, base_url)
                send_pre_registered_unlock_email(to_email, sender_name, code, magic_url)
                dispatched += 1
            except Exception as exc:
                logger.warning("Failed to dispatch unlock email for slug=%s: %s", row.get("slug"), exc)
                failed += 1
        return dispatched, failed

    if len(rows) > 1 and send_pre_registered_unlock_email is _DEFAULT_SEND_PRE_REGISTERED:
        with smtp_batch_session():
            return _run_batch()
    return _run_batch()


@app.api_route("/api/cron/dispatch-unlocks", methods=["GET", "POST"])
async def api_cron_dispatch_unlocks(request: Request) -> JSONResponse:
    expected = os.getenv("CRON_SECRET", "").strip()
    if not expected:
        raise HTTPException(status_code=401, detail="CRON_SECRET is not configured.")

    header_secret = request.headers.get("x-cron-secret", "").strip()
    auth_header = request.headers.get("authorization", "").strip()
    bearer_secret = auth_header[7:].strip() if auth_header.lower().startswith("bearer ") else ""
    provided = header_secret or bearer_secret

    if not provided or not secrets.compare_digest(provided, expected):
        raise HTTPException(status_code=401, detail="Invalid cron secret.")

    dispatched, failed = _dispatch_due_unlocks(_get_public_base_url(request))
    return JSONResponse({"dispatched": dispatched, "failed": failed})


# ---------------------------------------------------------------------------
# Reply Letter Routes (Slice 4)
# ---------------------------------------------------------------------------

class ReplyLetterBody(BaseModel):
    author_name: str
    body: str


@app.get("/w/{slug}/reply", response_class=HTMLResponse)
async def recipient_reply_page(request: Request, slug: str) -> Any:
    wrapped = get_wrapped_by_slug(slug)
    if wrapped is None or wrapped.get("status") == "draft":
        return templates.TemplateResponse(request=request, name="not_found.html", status_code=404)

    if slug not in _get_verified_recipient_slugs(request) or wrapped.get("status") != "unlocked":
        return RedirectResponse(url=f"/w/{slug}", status_code=302)

    existing_reply = get_reply_by_wrapped_id(wrapped["id"])
    return templates.TemplateResponse(
        request=request,
        name="reply.html",
        context={
            "wrapped": _enrich_wrapped(wrapped),
            "existing_reply": existing_reply,
            "is_after_cutoff": is_after_hard_cutoff(),
            "og": _build_og_meta(request, wrapped),
        },
    )


@app.post("/api/w/{slug}/reply")
async def api_recipient_reply_submit(
    slug: str,
    request: Request,
    payload: ReplyLetterBody,
) -> JSONResponse:
    if slug not in _get_verified_recipient_slugs(request):
        raise HTTPException(status_code=401, detail="Recipient verification required.")

    wrapped = _require_live_wrapped(slug)
    if wrapped.get("status") != "unlocked":
        raise HTTPException(status_code=403, detail="Wrapped must be unlocked before replying.")
    if is_after_hard_cutoff():
        raise HTTPException(status_code=403, detail="Reply window closed after January 15, 2027.")

    author_name = payload.author_name.strip()
    body_text = payload.body.strip()
    if not author_name or len(author_name) > 80:
        raise HTTPException(status_code=400, detail="Your sign-off name is required (max 80 characters).")
    if not body_text:
        raise HTTPException(status_code=400, detail="Please write a message before transmitting.")

    try:
        reply = create_reply_letter(wrapped["id"], author_name, body_text)
    except OTPError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    try:
        send_reply_alert(wrapped["recipient_label"], author_name, body_text)
    except Exception as exc:
        logger.warning("Failed to send admin reply alert for slug=%s: %s", slug, exc)

    return JSONResponse({"ok": True, "reply_id": reply.get("id")})
