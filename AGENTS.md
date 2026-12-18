# AGENTS.md — Human Wrapped Build & Execution Rules

## 1. Source of Truth & Strict Scope Discipline
* Read `PRD.md`, `TEMPLATES.md`, and `CROPPER.md` completely before creating or modifying any file.
* **Lean & Verified Engineering Rule:** Write 50x optimized and tested code, with 50% less code—eliminate redundant boilerplate, share compact helpers, keep functions concise and fast, and verify every change with automated tests.
* Build **only** what is defined in these four specification files. Do not introduce React, TypeScript, Node/Webpack build pipelines, Resend SDKs, plain-text email columns, server-side ZIP bundlers, cron jobs, auto-advancing slide timers, or hardcoded sender names.

## 2. Tech Stack, Environment & Repository Layout
* **Stack:** Python 3.12+ (`fastapi`, `uvicorn`, `jinja2`, `python-multipart`, `supabase`, `itsdangerous`, standard library `smtplib`/`email`), **Tailwind Standalone CLI** (compiled to `static/css/output.css`), and **Vanilla JS**.
* **Required Environment Variables:**
  * `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_BUCKET`
  * `GMAIL_USER`, `GMAIL_APP_PASSWORD` (Gmail SMTP with 2FA App Password)
  * `ADMIN_EMAIL`, `SENDER_NAME`, `SESSION_SECRET`
* **Flat, Modular File Layout:**
  * `main.py` — FastAPI app, routes (`/admin`, `/admin/preview/{slug}`, `/w/{slug}`, `/api/...`), Jan 15 cutoff middleware, and signed cookie sessions
  * `db.py` — Supabase PostgreSQL queries, `SHA-256` hashing helpers, OTP rate-limiting, and OTP challenge verification
  * `storage.py` — Supabase Signed Upload URL generator (`create_signed_upload_url`) and storage wipe helpers (never proxy media bytes through FastAPI)
  * `emailer.py` — Gmail SMTP email sender (6-digit OTPs + one-time unlock alert + reply alert to `ADMIN_EMAIL`)
  * `templates/` — Jinja2 HTML views (`admin.html`, `desktop_block.html`, `teaser.html`, `viewer.html`, `reply.html`, plus `cards/card_1.html` .. `card_8.html` and `cards/closing_letter.html`)
  * `static/` — Compiled `static/css/output.css`, `static/images/og-preview.png`, built-in MP3 tracks (`static/audio/`), and Vanilla JS (`static/js/cropper_4x5.js`, direct signed-URL uploader, video duration/size validator, `html-to-image` + Web Share PNG exporter)

## 3. Non-Negotiable Security, Mobile & Validation Invariants
1. **Direct-to-Supabase Uploads Only:** Media uploads (`4:5` photos and `30s–120s` videos) must request a short-lived signed upload URL from FastAPI and `PUT` bytes directly from the browser to Supabase Storage. Never route raw media uploads through FastAPI endpoints (Vercel's 4.5 MB limit will reject them).
2. **Zero Plain-Text Emails & Rate Limiting:** Never write a plain-text recipient email to Supabase or server logs. Compute `SHA-256` immediately upon receipt and discard the raw email string right after sending via Gmail SMTP. Enforce max `3` OTP requests per `slug` per `15 minutes`.
3. **First-Claim OTP Lock & Same-User Re-Entry:**
   * If `claimed_email_hash` is `NULL`, the first verified email binds `claimed_email_hash`, sets `status = 'unlocked'` and `unlocked_at = now()`, and triggers the Admin Unlock Alert **once**.
   * If `claimed_email_hash` matches the re-verifying user's `email_hash`, grant a new session cookie without re-sending the Admin Unlock Alert.
   * Reject any OTP attempt from a different `email_hash`.
4. **Server-Validated Smart Local Clock & Jan 15 Cutoff:** Accept client `tz_offset_minutes` on OTP requests and verify against current UTC time (clamped to `UTC-12` .. `UTC+14`) that `unlock_local_dt` has been reached. Enforce the hard cutoff `2027-01-15T23:59:59` on all creation and reply endpoints.
5. **Post-Unlock Immutability Guard:** Reject all `PUT`, `PATCH`, and `DELETE` requests on a Wrapped once `status == 'unlocked'`.
6. **Card & Media Validation Rules:**
   * Enforce `2 <= len(slides) <= 5` and unique `template_id` values (`1`..`7`) per Wrapped.
   * Templates `1, 2, 4, 6, 7`: enforce `word_count(answer_text) <= 10`.
   * Template `3` (`Hail Mary Log 2026`): enforce `2 <= len(log_lines) <= 7` and `len(line) <= 45` characters per line.
   * Template `4` (`Peak Chaos`): static `PEAK CHAOS` badge only (no `badge_label` input).
   * Template `5`: enforce `word_count(answer_text) <= 20`.
   * Templates `2, 4, 6`: require a `4:5` photo (`<= 10 MB` raw) cropped via `static/js/cropper_4x5.js` to `1080 × 1350 px` WebP/JPEG before direct upload.
   * Template `8` (optional video): accept `MP4`/`MOV` (recommend 720p `MP4` H.264/AAC), enforce `30s <= duration <= 120s` and size `<= 48 MB` client-side before upload. Render with `playsinline`, `controls`, `preload="metadata"`, and `?download=human-wrapped-2026.mp4` export link.
   * Act 3 Closing Letter: `<= 2,000` characters; Reply Letter: unlimited characters (`1` reply max per Wrapped).
7. **iOS & Android Compatibility Guardrails:**
   * Apply `env(safe-area-inset-top)` and `env(safe-area-inset-bottom)` across `/w/{slug}`.
   * Isolate horizontal swipe handlers from vertical scrolling (Act 3) and video timeline scrubbing (Act 2).
   * Trigger Act 3 `<audio>.play()` synchronously inside a user tap event and include a minimal mute/unmute toggle.
   * Render PNG exports via `html-to-image` (`crossorigin="anonymous"`, Supabase CORS configured) using Web Share API with `<a download>` fallback.
   * Render desktop QR blocker on non-touch screens `> 1024px` and landscape rotation overlay on mobile/tablets (bypassed only on `/admin/preview/{slug}`).

## 4. Incremental Build & Verification Workflow
* Build in 4 sequential vertical slices and verify locally (`uvicorn main:app --reload`) after each slice:
  1. Project scaffold + Tailwind Standalone CLI setup + Supabase SQL schema & CORS bucket setup + all 9 templates (`card_1.html`..`card_8.html` + `closing_letter.html`) + `/admin/preview/{slug}`.
  2. Gmail SMTP mailer + Admin OTP login + Desktop Admin Wrapped Builder (drafts, template validators, `4:5` interactive cropper, direct signed-URL photo/video uploads, lock/publish, manual Wipe All action).
  3. Mobile/Tablet Viewport & Safe-Area Guards + WhatsApp OG tags + Public Countdown Teaser + Server-Validated Recipient OTP Gate & Re-Entry flow.
  4. Manual Swipe Viewer + iOS/Android PNG Share/Download & MP4 Download + Gesture-Unlocked Tau Ceti Closing Letter + MP3 Loop & Mute Toggle + Reply Letter & Single-Fire Admin Alerts.