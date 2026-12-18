# Changelog — Human Wrapped (2026 Edition)

Chronological log of all files, configurations, templates, backend modules, visual updates, and fixes implemented from initial repository specifications (`PRD.md`, `AGENTS.md`, `TEMPLATES.md`, `CROPPER.md`).

---

## [Phase 1] Initial Project Scaffold, Tailwind CLI, Supabase Schema & Story Preview

### 1. Environment, Dependencies & Git Configuration
- **Created `requirements.txt`:** Added Python dependencies (`fastapi>=0.115.0`, `uvicorn[standard]>=0.30.0`, `jinja2>=3.1.4`, `python-multipart>=0.0.12`, `supabase>=2.9.0`, `itsdangerous>=2.2.0`).
- **Created `.venv/`:** Initialized Python 3.14 virtual environment and installed all `requirements.txt` packages.
- **Created `.env.example`:** Documented required environment variables (`SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_BUCKET`, `GMAIL_USER`, `GMAIL_APP_PASSWORD`, `ADMIN_EMAIL`, `SENDER_NAME`, `SESSION_SECRET`).
- **Created `.gitignore`:** Excluded `.venv/`, `__pycache__/`, `*.pyc`, `.env`, `bin/`, and `.DS_Store`.

### 2. Tailwind Standalone CLI Setup & Styles
- **Downloaded Tailwind Standalone CLI:** Placed `tailwindcss-windows-x64.exe` (v3.4.17) at `bin/tailwindcss.exe`.
- **Created `tailwind.config.js`:** Configured content scanning (`./templates/**/*.html`, `./static/js/**/*.js`), brand color tokens (`obsidian`, `hull`, `terminal`, `solar-gold`, `champagne`, `eridian-bronze`, `ivory`, `paper`, `tau-emerald`, `xenonite-blue`, `astrophage`, `orrery`), custom font families (`Unbounded`, `JetBrains Mono`, `Inter`), and shadow utilities (`gold-glow`, `crimson-glow`).
- **Created `static/css/input.css` & compiled `static/css/output.css`:**
  - Base `#07080B` / `#F4EFE4` theme and `--sat` / `--sab` safe-area variables.
  - `.safe-story-shell` safe-area padding (`env(safe-area-inset-top)`, `env(safe-area-inset-bottom)`).
  - Template-specific CSS helpers: `.orbital-rings-bg`, `.serrated-paper` (sawtooth receipt edges), `.star-twinkle` / `.star-twinkle-slow`, `.sunburst-bg`, `.tau-scroll`, and `.is-exporting [data-export-hide="true"]`.

### 3. Supabase PostgreSQL Schema & Storage Configuration
- **Created `schema.sql`:**
  - Enabled `pgcrypto`.
  - Created `public.wrappeds` with unique `slug`, case-insensitive unique index `wrappeds_recipient_label_lower_idx` on `lower(recipient_label)`, `unlock_local_dt <= '2027-01-15T23:59:59'` check, `status IN ('draft', 'locked', 'unlocked')`, `slides_json`, `video_url`, `closing_letter` (`<= 2000` chars check), `music_track`, and `unlocked_at`.
  - Created `public.otp_challenges` with `scope`, `email_hash`, `code_hash`, `attempts` (`0..5` check), `expires_at` (`now() + 10 minutes`), and `otp_challenges_scope_created_idx` index for 15-minute rate-limit checks.
  - Created `public.reply_letters` with unique `wrapped_id` FK (`ON DELETE CASCADE`) enforcing max 1 reply per Wrapped.
  - Enabled Row-Level Security (RLS) on all three tables.
  - Configured `storage.buckets` insert/update (`48 MB` file size limit, allowed MIME types `image/webp`, `image/jpeg`, `video/mp4`, `video/quicktime`) and public-read `SELECT` policy on `storage.objects`.
- **Created `supabase_cors.json`:** Documented CORS rules (`GET`, `PUT`, `HEAD`, `OPTIONS`, `AllowedHeaders: ["*"]`) for browser direct-to-Supabase Signed Upload URLs and `html-to-image` `crossorigin="anonymous"` exports.

### 4. Backend Modules (`db.py`, `storage.py`, `emailer.py`, `main.py`)
- **Created `db.py`:**
  - `.env` auto-loading via `python-dotenv`.
  - `HARD_CUTOFF_LOCAL_DT = "2027-01-15T23:59:59"` and `MUSIC_TRACKS` registry (`none`, `tau-ceti-drift`, `petrova-glow`, `eridian-chords`, `solar-orbit`).
  - `sha256_hex()`, `get_sender_default()`, `is_supabase_configured()`, `get_supabase()`, `get_wrapped_by_slug()`, and `get_demo_wrapped()` (supporting `?cards=` filtering for local preview verification).
- **Created `storage.py`:**
  - `get_bucket_name()`, `create_signed_upload_url()` (for browser direct `PUT` uploads), and `wipe_all_storage_objects()`.
- **Created `emailer.py`:**
  - Gmail SMTP SSL (`smtp.gmail.com:465`) helpers: `_smtp_send()`, `send_otp_email()`, `send_unlock_alert()`, and `send_reply_alert()`.
- **Created `main.py`:**
  - Mounted `/static` and initialized Jinja2 templates (`templates/`).
  - Implemented `GET /health`, `GET /` (redirects to `/admin/preview/demo`), and `GET /admin/preview/{slug}` (renders all slides + Act 2/Act 3 in `templates/preview.html`, bypassing countdown/OTP/desktop-blocker for QA).

### 5. Base, Preview & All 9 Card/Terminal Templates + Demo Assets
- **Created `templates/base.html`:** Loaded Google Fonts (`Unbounded`, `JetBrains Mono`, `Inter`) and `/static/css/output.css`.
- **Created `templates/cards/_chrome.html`:** Shared `story_top_bar` macro (segmented Solar Gold progress bars, `HUMAN WRAPPED // 2026`, `Save PNG` button with `data-export-hide="true"`, slide counter) and `slide_one_cue` macro (`Tap or swipe →` on Slide 1).
- **Created Act 1 Templates (`templates/cards/card_1.html` .. `card_7.html`):**
  - `card_1.html`: **This Year Defines** (`THIS YEAR DEFINES`, `LOG 01 // TAU CETI TELEMETRY`, `#FFE299` display answer, `PETROVA LINE • 25.984 μm`, concentric gold/emerald rings + radial degree ticks + corner crosshairs).
  - `card_2.html`: **Our Core Memory** (Hull Carbon vinyl sleeve, peeking gold vinyl disc, unobstructed `4:5` photo frame with `crossorigin="anonymous"`, `OUR CORE MEMORY` + caption).
  - `card_3.html`: **Hail Mary Log 2026** (serrated `#F5EFE2` paper printout over Astrophage crimson/gold bokeh, `LOG 01`..`LOG 07` entries, barcode & timestamp footer).
  - `card_4.html`: **Peak Chaos** (double-bordered brushed gold trading card, `SPECIMEN // 2026`, fixed `PEAK CHAOS` badge, `4:5` photo window, caption plaque).
  - `card_5.html`: **Something You Did That Mattered** (top/bottom Solar Gold & Glacier Blue Eridian harmonic waves, `ERIDIAN ACOUSTIC LOG // WHAT MATTERED`, oversized gold quotes).
  - `card_6.html`: **Our Unmatched Vibe** (twinkling 4-point starfield, `-2deg` tilted `4:5` postcard frame, `TAU CETI • 11.9 LY` orbital postmark stamp, `OUR UNMATCHED VIBE` + caption).
  - `card_7.html`: **Your 2026 Superlative** (radial Solar Gold & Obsidian sunburst, `2026 OFFICIAL COMMENDATION`, award title, `CERTIFIED BY {{ wrapped.sender_name | upper }}`).
- **Created Act 2 & Act 3 Templates:**
  - `card_8.html`: **Personal Video Transmission** (Airlock Cinema Viewport with gold corner brackets, `● TRANSMISSION` badge, `9:16` `<video controls playsinline preload="metadata">` with `data-swipe-ignore="true"`, `↓ SAVE VIDEO` link with `?download=human-wrapped-2026.mp4`, and `OPEN FINAL BRIEFING →` button).
  - `closing_letter.html`: **Tau Ceti Deep-Space Crew Briefing Terminal** (double `1px` Solar Gold border, `PRIORITY DISPATCH // TAU CETI ORBIT`, audio track label + `🔊 / 🔇` toggle, isolated scrollable letter body `tau-scroll`, dynamic `— {{ wrapped.sender_name }}` signature, pinned `WRITE A LETTER BACK` button).
- **Created `templates/preview.html`:** Implemented `390×844` desktop preview frame (full-screen on mobile), Prev/Next controls, quick `01·T1` slide jump buttons, tap/swipe/keyboard navigation with gesture isolation (`data-swipe-ignore="true"`), and gesture-triggered Act 3 `<audio>` playback + mute toggle.
- **Generated static placeholder assets & audio directory:** Created `static/images/demo-photo.png` (`540×675`, `4:5`), `static/images/og-preview.png` (`600×315`), and `static/audio/` directory.

---

## [Phase 2] Viewport Fit & Non-Scrollable Frame Fix
- **Updated `static/css/input.css` (and recompiled `static/css/output.css`):**
  - Changed `.safe-story-shell` from `height: 100dvh` to `height: 100%` so slides never force overflow beyond their parent frame.
  - Added `.story-slide-container` (`container-type: size`), `.photo-frame-4x5` (`width: min(100%, 280px, 35cqh)`), and `.photo-frame-4x5-wide` (`width: min(100%, 296px, 36cqh)`).
- **Updated `templates/base.html`:** Added `{% block body_class %}` so story/preview pages can lock body height and overflow.
- **Updated `templates/preview.html`:**
  - Locked page body and outer layout to `h-[100dvh] overflow-hidden` so nothing outside the closing letter scrolls.
  - Wrapped `#story-viewport` in `#desktop-frame-slot` with `fitDesktopFrame()` scaling (`Math.min(1, availW / 390, availH / 844)`) on `load` and `resize` so the `390×844` frame fits any desktop/laptop viewport without page scrollbars.
  - Added `story-slide-container` and `overflow-hidden` to each `[data-slide-wrapper]`, plus an `OPEN FINAL BRIEFING →` button overlay on the penultimate slide when Template 8 is omitted.
- **Updated `card_2.html`, `card_3.html`, `card_4.html`, `card_6.html`, `card_8.html`:**
  - Applied `.photo-frame-4x5` / `.photo-frame-4x5-wide` to `4:5` photo cards, tightened `LOG 01..07` spacing in `card_3.html`, and fixed `card_8.html` video box sizing (`flex-1 min-h-0 overflow-hidden`, `w-full h-full object-contain`) so every card fits 100% inside the frame without scrolling.

---

## [Phase 3] Template 5, Template 7 & Template 8 Visual Enhancements
- **Updated `templates/cards/card_5.html`:** Added `- ASTRO-NOT` attribution line below the closing quote.
- **Updated `templates/cards/card_7.html`:**
  - Added 5 Solar Gold / Champagne / Eridian Bronze stars arranged in a curved tiara arc above the central award box.
  - Added a row of 5 Eridian musical-language note SVGs (`Xenonite Blue`, `Solar Gold`, `Champagne`) underneath the award box.
- **Updated `templates/cards/card_8.html`, `static/css/input.css`, `static/css/output.css`, and `templates/preview.html`:**
  - Removed the clipped `INCOMING TRANSMISSION //` prefix from the header (kept `FROM {{ wrapped.sender_name | upper }}`).
  - Added a black intro screen (`[data-transmission-intro="true"]`) inside the video viewport displaying `Transmission incoming ...` blinking 3 times via `blinkThreeTimes` keyframes (`2.4s`) before hiding/revealing and starting video playback (also supports tap-to-skip and resets cleanly when revisiting Slide 8).

---

## [Phase 4] Supabase Project & Bucket Alignment
- **Updated `.env.example`, `schema.sql`, `storage.py`, and `supabase_cors.json`:**
  - Renamed all bucket references from `human-wrapped-media` to **`wrapped2026`** and documented Supabase project name **`humanWrapped`** (including `storage.buckets` insert, `Public read wrapped2026` policy, `storage.get_bucket_name()` fallback, and CORS config).

---

## [Phase 5] Workspace Terminal `.env` Auto-Loading
- **Created `.vscode/settings.json`:** Enabled `"python.terminal.useEnvFile": true` so integrated Python terminals automatically load `.env` variables.

---

## [Phase 6] Slice 2 — Admin OTP Auth, Wrapped Builder & Direct `wrapped2026` Uploads
- **Extended `db.py`:**
  - Added OTP challenge helpers (`create_otp_challenge`, `verify_otp_challenge`, `OTPError`) backed by `public.otp_challenges`, generating 6-digit numeric codes, hashing both code and email via `sha256_hex()`, enforcing `10-minute` expiry, max `5` failed attempts, `30-second` resend cooldown, and max `3` requests per scope per `15 minutes`.
  - Added Supabase CRUD helpers (`list_wrappeds_with_replies`, `get_wrapped_by_id`, `is_recipient_label_taken`, `create_wrapped`, `update_wrapped`, `delete_wrapped`, `wipe_all_db_rows`) plus `HARD_CUTOFF_UTC` and `is_after_hard_cutoff()`.
- **Updated `storage.py`:** Updated `create_signed_upload_url()` to handle `signedUrl` from `storage3` while targeting bucket `wrapped2026`.
- **Extended `main.py`:**
  - Implemented `itsdangerous` signed `HttpOnly`, `SameSite=Lax` admin cookie (`hw_admin_session`, `Secure` set dynamically for HTTPS and `False` on local HTTP).
  - Protected `/admin`, `/admin/preview/{slug}`, and `/api/admin/*` behind admin session dependencies (`require_admin_page`, `require_admin_api`), redirecting unauthenticated page requests to `/admin/login` and updating `GET /` to redirect to `/admin`.
  - Added `GET /admin/login`, `POST /api/admin/otp/request`, `POST /api/admin/otp/verify`, `POST /admin/logout`.
  - Added `GET /admin`, `GET /api/admin/wrappeds`, `POST /api/admin/wrappeds`, `PUT /api/admin/wrappeds/{wrapped_id}`, `DELETE /api/admin/wrappeds/{wrapped_id}`, `POST /api/admin/uploads/sign`, and `POST /api/admin/wipe-all`.
  - Enforced server-side invariants: `lower(recipient_label)` uniqueness, `403` immutability guard when `status == 'unlocked'`, `unlock_local_dt <= '2027-01-15T23:59:59'` & post-cutoff block, `2 <= len(slides) <= 5`, unique `template_id` (`1..7`), per-template word/line/char/photo limits, static `PEAK CHAOS` badge on T4, `closing_letter <= 2,000` chars, `MUSIC_TRACKS` validation, and upload MIME/size validation (`<= 10 MB` photos, `<= 48 MB` videos).
- **Created `templates/admin_login.html` & `templates/admin.html`:** Built the Space Black / Hull Carbon / Solar Gold Admin OTP login page, Roster Dashboard (with Reply viewer modal, Preview link, 1-click Copy Link, Edit/Delete immutability states, and `WIPE 2026` confirmation modal), and 3-act Wrapped Builder.
- **Created `static/js/cropper_4x5.js` & `static/js/admin_builder.js`:** Implemented the interactive `300×375` `4:5` crop/pan/zoom modal (`1.0x–3.0x` slider + scroll wheel, clamped drag pan, `1080×1350` WebP `0.88` offscreen canvas bake with JPEG fallback, in-session `Re-adjust Crop` vs. saved-draft `Replace & Re-crop Photo`, direct signed-URL `PUT` upload), client-side Act 2 video validator (`30s–120s`, `<= 48 MB`, `MP4`/`MOV`, direct `PUT` upload with progress bar), and live builder counters.
- **Recompiled `static/css/output.css`:** Compiled updated Tailwind CSS (`532ms`).

---

## [Phase 7] Supabase `service_role` Grants & API JSON Error Surfacing
- **Updated `schema.sql`:** Added `REVOKE ALL ON TABLE public.wrappeds, public.otp_challenges, public.reply_letters FROM anon, authenticated;`, `GRANT USAGE ON SCHEMA public TO service_role;`, and `GRANT ALL PRIVILEGES ON TABLE public.wrappeds, public.otp_challenges, public.reply_letters TO service_role;` to resolve PostgREST `42501 permission denied for table otp_challenges`.
- **Updated `main.py`:** Added `_unhandled_exception_handler` so unexpected exceptions on `/api/*` routes return JSON `{"detail": "Server error: ..."}` instead of plain-text `Internal Server Error`.
- **Updated `templates/admin_login.html`:** Added `safeJson(res)` parsing so non-JSON `500` responses show the server `detail` message instead of misreporting a `"Network error"`.

---

## [Phase 8] Slice 3 — Recipient Route `/w/{slug}`, Viewport Guards, Teaser & Server-Validated OTP Gate
- **Extended `db.py`:** Added atomic `claim_or_verify_wrapped_recipient(wrapped_id, email_hash)` using conditional update (`claimed_email_hash IS NULL`) so the first verified email binds `claimed_email_hash`, sets `status = 'unlocked'`, and records `unlocked_at` (`first_unlock=True`); same-user re-entry returns `first_unlock=False` without modifying `unlocked_at`; different email hashes raise `OTPError(403)`.
- **Extended `main.py`:**
  - Added `_validate_recipient_local_unlock()` enforcing `-720 <= utc_offset_minutes <= 840` (`UTC-12` to `UTC+14`) and validating `recipient_local_now >= unlock_local_dt`.
  - Added `itsdangerous` signed `HttpOnly`, `SameSite=Lax` recipient session cookie (`hw_recipient_session`, dynamic `Secure` on HTTPS).
  - Added `GET /w/{slug}` (404 `not_found.html` on missing/draft, full Open Graph metadata with absolute `/static/images/og-preview.png`, authenticated placeholder `unlocked_stub.html` when verified, otherwise `teaser.html`), `POST /w/{slug}/logout`, `POST /api/w/{slug}/otp/request`, and `POST /api/w/{slug}/otp/verify` (with single-fire `send_unlock_alert` on `first_unlock=True` wrapped in non-blocking error handling).
- **Created `templates/partials/viewport_guards.html` & `static/js/qr_code.js`:**
  - Included only on `/w/{slug}` routes (excluded from `/admin` and `/admin/preview/{slug}`).
  - Desktop QR blocker (`navigator.maxTouchPoints === 0 && window.innerWidth > 1024`) with pure-JS client-side `<canvas>` QR generator encoding `window.location.href` (no external API).
  - Landscape rotation lock overlay (`"Rotate back to portrait"`) for mobile/tablet landscape viewports.
  - Dismissible top banner for WhatsApp/Instagram/Facebook/Line in-app webviews (`"Open in Safari or Chrome for best audio & downloads."`), respecting `env(safe-area-inset-top)`.
- **Created `templates/teaser.html`, `templates/not_found.html`, `templates/unlocked_stub.html`, & `static/js/recipient_gate.js`:**
  - Implemented Space Black / Solar Gold teaser with `"{{ wrapped.sender_name }} made a 2026 Human Wrapped for you"`, live `DD : HH : MM : SS` local countdown timer, seamless transition to the Email OTP Gate (`"Use your primary personal email—this Wrapped will permanently lock to it."`), 30s resend cooldown, safe JSON error parsing, and automatic redirect to `/w/{slug}` upon verification.
- **Recompiled `static/css/output.css`:** Compiled updated Tailwind CSS (`515ms`).

---

## [Phase 9] Testing Unlock Window Flexibility & Lean Engineering Rule
- **Updated `AGENTS.md`:** Added the rule to write 50x optimized and tested code with 50% less code (avoiding bloat, sharing compact helpers, and verifying every change with tests).
- **Updated `db.py`, `main.py`, `schema.sql`, `templates/admin.html`, & `static/js/admin_builder.js`:**
  - Removed the `2027-01-15` hard cutoff limit from unlock timestamp validation and creation checks (and added `ALTER TABLE public.wrappeds DROP CONSTRAINT IF EXISTS wrappeds_unlock_local_dt_check;` in `schema.sql`).
  - Replaced the hardcoded `2027-01-01T00:00` default with `local now + 5 minutes` in `openNewBuilder()` and added a **`+5m`** quick-set button next to the unlock datetime picker for fast countdown/OTP testing.
- **Recompiled `static/css/output.css`:** Compiled updated Tailwind CSS (`720ms`).

---

## [Phase 10] Secrets & Sensitive Files `.gitignore` Hardening
- **Updated `.gitignore`:** Added rules for `.env`, `.env.*` (preserving `.env.example`), key/certificate formats (`*.pem`, `*.key`, `*.p12`, `*.pfx`, `*.crt`, `*.secret`), `secrets/`, `*credentials*.json`, `*service-account*.json`, `.venv/`, `__pycache__/`, `*.py[cod]`, `bin/`, `*.exe`, `*.log`, `.vercel/`, and OS files.
